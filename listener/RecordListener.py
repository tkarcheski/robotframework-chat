"""RecordListener — records every test outcome to JSONL (Postgres later).

Usage:
    robot --listener listener/RecordListener.py:<results-dir> ...

Each run opens with a ``run_meta`` record: model identity (``V2_MODEL``
resolved against config/models.yaml), static host facts, and — when the
model is served by Ollama — server version and model quantization.
"""

from __future__ import annotations

import contextlib
import json
import os
import platform
import sys
import time
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import requests
import yaml

ROOT = Path(__file__).resolve().parent.parent
MODEL_CONFIG = ROOT / "config" / "models.yaml"


def _host_info() -> dict:
    ram = None
    with contextlib.suppress(AttributeError, OSError, ValueError):
        ram = os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE")
    return {
        "os": platform.system(),
        "os_version": platform.release(),
        "arch": platform.machine(),
        "python": platform.python_version(),
        "cpus": os.cpu_count(),
        "ram_bytes": ram,
    }


def _redact_url(url: str | None) -> str | None:
    """Strip userinfo and query string so credentials never reach evidence."""
    if not url:
        return url
    parts = urlsplit(url)
    netloc = parts.netloc.rsplit("@", 1)[-1]
    if netloc == parts.netloc and not parts.query:
        return url
    return urlunsplit((parts.scheme, netloc, parts.path, "", parts.fragment))


def _model_info(model_key: str | None) -> dict:
    info = {"key": model_key, "name": None, "quantization": None, "provider": None, "base_url": None}
    if not model_key or not MODEL_CONFIG.is_file():
        return info
    try:
        cfg = yaml.safe_load(MODEL_CONFIG.read_text())
    except (OSError, yaml.YAMLError):
        return info
    entry = (cfg.get("models") or {}).get(model_key)
    if not entry:
        return info
    info["name"] = entry.get("name")
    info["provider"] = entry.get("server")
    servers = cfg.get("servers") or {}
    info["base_url"] = (servers.get(entry.get("server")) or {}).get("base_url")
    return info


def _ollama_origin(base_url: str) -> str:
    origin = base_url.rstrip("/")
    return origin[: -len("/v1")] if origin.endswith("/v1") else origin


def _ollama_version(origin: str) -> str | None:
    try:
        resp = requests.get(f"{origin}/api/version", timeout=3)
        resp.raise_for_status()
        return resp.json().get("version")
    except (requests.RequestException, ValueError):
        return None


def _ollama_quantization(origin: str, model_name: str | None) -> str | None:
    if not model_name:
        return None
    try:
        resp = requests.post(f"{origin}/api/show", json={"name": model_name}, timeout=5)
        resp.raise_for_status()
        return (resp.json().get("details") or {}).get("quantization_level")
    except (requests.RequestException, ValueError):
        return None


_LIBRARIES = str(Path(__file__).resolve().parent.parent / "libraries")
if _LIBRARIES not in sys.path:
    sys.path.insert(0, _LIBRARIES)

from redact import redact_obj  # noqa: E402


class RecordListener:
    ROBOT_LISTENER_API_VERSION = 3

    def __init__(self, output_dir: str = "results/local"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.path = self.output_dir / "listener.jsonl"
        self._file = self.path.open("a", encoding="utf-8")
        self._start = None
        self._test = None
        self._write(self._run_meta())

    def _write(self, record: dict):
        record["ts"] = time.time()
        self._file.write(json.dumps(redact_obj(record)) + "\n")
        self._file.flush()

    def _run_meta(self) -> dict:
        model = _model_info(os.environ.get("V2_MODEL"))
        meta = {"event": "run_meta", "model": model, "system": _host_info()}
        if model["provider"] == "ollama" and model["base_url"]:
            origin = _ollama_origin(model["base_url"])
            model["quantization"] = _ollama_quantization(origin, model["name"])
            meta["ollama"] = {"version": _ollama_version(origin)}
        model["base_url"] = _redact_url(model["base_url"])
        return meta

    def start_suite(self, data, result):
        self._write({"event": "suite_start", "suite": result.name})

    def end_suite(self, data, result):
        self._write(
            {
                "event": "suite_end",
                "suite": result.name,
                "status": result.status,
                "elapsed": result.elapsed_time.total_seconds(),
            }
        )

    def start_test(self, data, result):
        self._test = result.name
        self._start = time.time()
        self._write({"event": "test_start", "test": result.name, "tags": list(result.tags)})

    def end_test(self, data, result):
        self._write(
            {
                "event": "test_end",
                "test": result.name,
                "status": result.status,
                "message": result.message,
                "elapsed": time.time() - self._start if self._start else None,
                "tags": list(result.tags),
            }
        )

    def close(self):
        self._write({"event": "close"})
        self._file.close()
