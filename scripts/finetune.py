#!/usr/bin/env python3
"""Validate and register a fine-tuned model in the harness.

Pipeline: validate config -> verify the output model is served by the server
-> register the output model in config/models.yaml -> record evidence in
results/<run_id>-finetune/.

v2 is ollama-only (inference); training/fine-tuning backends are out of scope.
This pipeline integrates models that have been fine-tuned elsewhere. It
validates the configuration, verifies the output model is actually served by
the configured server, registers it, and records a reproducible evidence
record. A run is only recorded as ok when both the dataset file and the
served model could be verified.

Usage:
    python scripts/finetune.py --dry-run                # validate config only
    python scripts/finetune.py                          # use config/finetune.yaml
    python scripts/finetune.py --base-model qwen3-30b-a3b --dataset data/x.jsonl --output my-ft

The dataset is a JSONL file with a "text" column. It must exist for a real
run; its sha256 is recorded for provenance. The output model must already be
imported into the server (e.g. `ollama create`/`ollama cp`) before a real run.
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

DEFAULT_SERVER = "ollama"
DEFAULT_HYPERPARAMS = {"epochs": 1, "batch_size": 2, "learning_rate": 2e-4, "lora_rank": 16, "max_seq_length": 2048}
NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")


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
    print("[finetune] dry run — validating config, no writes")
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
        print("[finetune] WARNING: dataset file missing")
    print("[finetune] OK — config is valid")
    return 0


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
            f"import it first (e.g. ollama create/cp), then re-run"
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
        "error": error,
    }
    (evidence_dir / "finetune.json").write_text(json.dumps(record, indent=2) + "\n")
    provenance = {k: cfg[k] for k in ("base_model", "dataset", "output", "server", "hyperparams")}
    (evidence_dir / "config.yaml").write_text(yaml.safe_dump(provenance, sort_keys=False))
    return evidence_dir


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate and register a fine-tuned model in the harness.")
    parser.add_argument("--config", default=None, help="pipeline config (default: config/finetune.yaml)")
    parser.add_argument("--base-model", dest="base_model", default=None, help="base model key in config/models.yaml")
    parser.add_argument("--dataset", default=None, help="JSONL dataset with a 'text' column")
    parser.add_argument("--output", default=None, help="name to register the fine-tuned model as")
    parser.add_argument("--dry-run", action="store_true", help="validate config without registering or writing")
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
        verify_model(cfg)
        register(cfg)
    except Exception as exc:
        record_evidence(cfg, run_id, "failed", started, error=str(exc))
        print(f"[finetune] FAILED: {exc}")
        return 1
    evidence_dir = record_evidence(cfg, run_id, "ok", started)
    print(f"[finetune] done — evidence in {evidence_dir.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
