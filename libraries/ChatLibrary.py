"""ChatLibrary — text interaction keywords over OpenAI-compatible endpoints."""

from __future__ import annotations

import json
from pathlib import Path

import requests
import yaml
from redact import redact_obj, redact_text
from robot.api import logger
from robot.api.deco import keyword, library

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "config" / "models.yaml"


def _load_config():
    with CONFIG.open() as fh:
        return yaml.safe_load(fh)


@library(scope="GLOBAL", auto_keywords=False)
class ChatLibrary:
    """Thin client: start a model, ask it things, run harnesses."""

    def __init__(self):
        self._model = None
        self._base_url = None
        self._model_name = None
        self._system_prompt = None

    @keyword("Start Model")
    def start_model(self, model: str, base_url: str | None = None, system_prompt: str | None = None):
        """Resolve a configured model and verify its server answers."""
        cfg = _load_config()
        entry = cfg["models"].get(model)
        if entry is None:
            raise ValueError(f"unknown model '{model}' in config/models.yaml")
        server = cfg["servers"][entry["server"]]
        self._base_url = (base_url or server["base_url"]).rstrip("/")
        self._model_name = entry["name"]
        self._model = model
        self._system_prompt = system_prompt
        self._health_check()
        return model

    @keyword("Stop Model")
    def stop_model(self):
        self._model = None
        self._base_url = None
        self._model_name = None

    @keyword("Ask")
    def ask(self, question: str, temperature: float = 0.0, max_tokens: int = 512) -> str:
        """Send a chat completion request and return the reply text."""
        if not self._base_url:
            raise RuntimeError("no model started — call 'Start Model' first")
        messages = []
        if self._system_prompt:
            messages.append({"role": "system", "content": self._system_prompt})
        messages.append({"role": "user", "content": question})
        payload = {
            "model": self._model_name,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        logger.info(f"chat request: {json.dumps(redact_obj(payload))}")
        resp = requests.post(
            f"{self._base_url}/chat/completions",
            json=payload,
            timeout=120,
        )
        resp.raise_for_status()
        data = resp.json()
        return data["choices"][0]["message"]["content"]

    def _health_check(self):
        try:
            resp = requests.get(f"{self._base_url}/models", timeout=5)
            resp.raise_for_status()
        except requests.RequestException as exc:
            message = f"model server at {self._base_url} is not reachable: {exc}"
            raise RuntimeError(redact_text(message)) from exc
