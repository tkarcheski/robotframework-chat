#!/usr/bin/env python3
"""Fine-tune a model with Unsloth and register it in the harness.

Pipeline: validate config -> train LoRA adapter (Unsloth) -> save under
artifacts/ -> verify the output model is served -> register in
config/models.yaml -> record evidence in results/<run_id>-finetune/.

Unsloth does the training; the configured server serves the fine-tuned
model. A run is only recorded as ok when the dataset file exists and the
served model could be verified.

Usage:
    python scripts/finetune.py --dry-run                # validate config only
    python scripts/finetune.py                          # use config/finetune.yaml
    python scripts/finetune.py --base-model qwen3-30b-a3b --dataset data/x.jsonl --output my-ft

Unsloth is not a project dependency (it pins its own torch). Install it into
the venv before a real run:  uv pip install unsloth
The dataset is a JSONL file with a "text" column. It must exist for a real
run; its sha256 is recorded for provenance.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import time
from pathlib import Path

import requests
import yaml

ROOT = Path(__file__).resolve().parent.parent
MODELS_YAML = ROOT / "config" / "models.yaml"
FINETUNE_YAML = ROOT / "config" / "finetune.yaml"
RESULTS = ROOT / "results"
ARTIFACTS = ROOT / "artifacts"

DEFAULT_SERVER = "vllm"
DEFAULT_HYPERPARAMS = {"epochs": 1, "batch_size": 2, "learning_rate": 2e-4, "lora_rank": 16, "max_seq_length": 2048}
NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
TARGET_MODULES = ["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"]


def load_models() -> dict:
    return yaml.safe_load(MODELS_YAML.read_text())


def resolve_config(args: argparse.Namespace) -> dict:
    cfg = {"server": DEFAULT_SERVER}
    path = Path(args.config) if args.config else FINETUNE_YAML
    if path.exists():
        cfg.update(yaml.safe_load(path.read_text()) or {})
    for key in ("base_model", "dataset", "output"):
        value = getattr(args, key)
        if value:
            cfg[key] = value
    cfg["hyperparams"] = {**DEFAULT_HYPERPARAMS, **(cfg.get("hyperparams") or {})}
    cfg["config_path"] = str(path)
    return cfg


def validate(cfg: dict) -> list[str]:
    errors = []
    models = load_models()
    registered = models.get("models", {})

    for key in ("base_model", "dataset", "output"):
        if not cfg.get(key):
            errors.append(f"missing required key '{key}'")
    if errors:
        return errors

    if cfg["base_model"] not in registered:
        errors.append(f"base_model '{cfg['base_model']}' is not registered in config/models.yaml")
    if cfg["output"] in registered:
        errors.append(f"output '{cfg['output']}' is already registered in config/models.yaml")
    if not NAME_RE.match(cfg["output"]):
        errors.append(f"output '{cfg['output']}' is not a valid model name")
    if cfg["server"] not in models.get("servers", {}):
        errors.append(f"server '{cfg['server']}' is not registered in config/models.yaml")
    for key, value in cfg["hyperparams"].items():
        if isinstance(value, bool) or not isinstance(value, int | float):
            errors.append(f"hyperparam '{key}' must be a number, got {value!r}")
        elif value <= 0:
            errors.append(f"hyperparam '{key}' must be positive, got {value}")
    return errors


def dataset_path(cfg: dict) -> Path:
    path = Path(cfg["dataset"])
    return path if path.is_absolute() else ROOT / path


def dataset_sha256(path: Path) -> str | None:
    if not path.exists():
        return None
    return hashlib.sha256(path.read_bytes()).hexdigest()


def dry_run(cfg: dict) -> int:
    hp = cfg["hyperparams"]
    data = dataset_path(cfg)
    print("[finetune] dry run — validating config, no training, no writes")
    print(f"[finetune] config:      {cfg['config_path']}")
    print(f"[finetune] base_model:  {cfg['base_model']}")
    print(f"[finetune] dataset:     {data}")
    print(f"[finetune] output:      {cfg['output']} -> server '{cfg['server']}'")
    print(
        f"[finetune] hyperparams: epochs={hp['epochs']} batch_size={hp['batch_size']} "
        f"learning_rate={hp['learning_rate']} lora_rank={hp['lora_rank']} max_seq_length={hp['max_seq_length']}"
    )
    if data.exists():
        print(f"[finetune] dataset file exists (sha256 {dataset_sha256(data)})")
    else:
        print("[finetune] WARNING: dataset file missing — required for a real run")
    print("[finetune] OK — config is valid")
    return 0


def train(cfg: dict) -> Path:
    try:
        from datasets import load_dataset
        from trl import SFTConfig, SFTTrainer
        from unsloth import FastLanguageModel
    except ImportError as exc:
        raise SystemExit(f"training dependency missing ({exc}) — run: uv pip install unsloth") from exc

    hp = cfg["hyperparams"]
    model_name = cfg.get("hf_model") or load_models()["models"][cfg["base_model"]]["name"]
    max_seq = hp["max_seq_length"]

    model, tokenizer = FastLanguageModel.from_pretrained(
        model_name=model_name,
        max_seq_length=max_seq,
        load_in_4bit=True,
    )
    model = FastLanguageModel.get_peft_model(
        model,
        r=hp["lora_rank"],
        target_modules=TARGET_MODULES,
        lora_alpha=hp["lora_rank"],
        lora_dropout=0,
        bias="none",
        use_gradient_checkpointing="unsloth",
        random_state=3407,
    )

    dataset = load_dataset("json", data_files=str(dataset_path(cfg)), split="train")
    model_dir = ARTIFACTS / "finetune" / cfg["output"]
    trainer = SFTTrainer(
        model=model,
        train_dataset=dataset,
        tokenizer=tokenizer,
        args=SFTConfig(
            dataset_text_field="text",
            max_seq_length=max_seq,
            num_train_epochs=hp["epochs"],
            per_device_train_batch_size=hp["batch_size"],
            learning_rate=hp["learning_rate"],
            logging_steps=1,
            output_dir=str(model_dir),
            optim="adamw_8bit",
            seed=3407,
            report_to="none",
        ),
    )
    trainer.train()
    model.save_pretrained(str(model_dir))
    tokenizer.save_pretrained(str(model_dir))
    return model_dir


def verify_model(cfg: dict) -> None:
    server = load_models()["servers"][cfg["server"]]
    base_url = server["base_url"].rstrip("/")
    name = cfg["output"]
    try:
        resp = requests.get(f"{base_url}/models", timeout=5)
        resp.raise_for_status()
    except requests.RequestException as exc:
        raise RuntimeError(f"server '{cfg['server']}' at {base_url} is not reachable: {exc}") from exc
    ids = [m.get("id", "") for m in resp.json().get("data", [])]
    if not any(i == name or i.split(":")[0] == name for i in ids):
        raise RuntimeError(
            f"output model '{name}' is not served by '{cfg['server']}' — "
            f"serve the fine-tuned model first (e.g. vllm serve with "
            f"--enable-lora --lora-modules {name}=<adapter dir>), then re-run"
        )
    print(f"[finetune] verified '{name}' is served by '{cfg['server']}'")


def register(cfg: dict) -> None:
    registered = load_models().get("models", {})
    if cfg["output"] in registered:
        raise RuntimeError(f"'{cfg['output']}' is already registered in config/models.yaml")
    text = MODELS_YAML.read_text()
    if not text.endswith("\n"):
        text += "\n"
    block = f"  {cfg['output']}:\n    server: {cfg['server']}\n    name: {cfg['output']}\n    modalities: [text]\n"
    MODELS_YAML.write_text(text + block)
    registered = yaml.safe_load(MODELS_YAML.read_text()).get("models", {})
    if cfg["output"] not in registered:
        raise RuntimeError(f"failed to register '{cfg['output']}' in config/models.yaml")
    print(f"[finetune] registered model '{cfg['output']}' (server: {cfg['server']})")


def record_evidence(
    cfg: dict,
    run_id: str,
    status: str,
    started: str,
    model_dir: Path | None = None,
    error: str | None = None,
) -> Path:
    evidence_dir = RESULTS / f"{run_id}-finetune"
    evidence_dir.mkdir(parents=True, exist_ok=True)
    data = dataset_path(cfg)
    record = {
        "run_id": run_id,
        "status": status,
        "started": started,
        "finished": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "base_model": cfg["base_model"],
        "hf_model": cfg.get("hf_model") or load_models()["models"][cfg["base_model"]]["name"],
        "dataset": str(data),
        "dataset_sha256": dataset_sha256(data),
        "hyperparams": cfg["hyperparams"],
        "output": cfg["output"],
        "server": cfg["server"],
        "model_dir": str(model_dir) if model_dir else None,
        "error": error,
    }
    (evidence_dir / "finetune.json").write_text(json.dumps(record, indent=2) + "\n")
    provenance = {k: cfg[k] for k in ("base_model", "dataset", "output", "server", "hyperparams")}
    (evidence_dir / "config.yaml").write_text(yaml.safe_dump(provenance, sort_keys=False))
    return evidence_dir


def main() -> int:
    parser = argparse.ArgumentParser(description="Fine-tune a model with Unsloth and register it in the harness.")
    parser.add_argument("--config", default=None, help="pipeline config (default: config/finetune.yaml)")
    parser.add_argument("--base-model", dest="base_model", default=None, help="base model key in config/models.yaml")
    parser.add_argument("--dataset", default=None, help="JSONL dataset with a 'text' column")
    parser.add_argument("--output", default=None, help="name to register the fine-tuned model as")
    parser.add_argument("--dry-run", action="store_true", help="validate config without training or writing")
    args = parser.parse_args()

    cfg = resolve_config(args)
    errors = validate(cfg)
    if errors:
        for err in errors:
            print(f"[finetune] ERROR: {err}")
        return 1

    if args.dry_run:
        return dry_run(cfg)

    run_id = time.strftime("%Y%m%d-%H%M%S")
    started = time.strftime("%Y-%m-%dT%H:%M:%S")
    print(f"[finetune] run {run_id}: {cfg['base_model']} -> {cfg['output']}")
    data = dataset_path(cfg)
    if not data.exists():
        record_evidence(cfg, run_id, "failed", started, error=f"dataset file not found: {data}")
        print(f"[finetune] FAILED: dataset file not found: {data}")
        return 1
    try:
        model_dir = train(cfg)
        verify_model(cfg)
        register(cfg)
    except Exception as exc:
        record_evidence(cfg, run_id, "failed", started, error=str(exc))
        print(f"[finetune] FAILED: {exc}")
        return 1
    evidence_dir = record_evidence(cfg, run_id, "ok", started, model_dir=model_dir)
    print(f"[finetune] done — evidence in {evidence_dir.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
