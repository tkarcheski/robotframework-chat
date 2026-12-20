#!/usr/bin/env python3
"""Check configured model server endpoints.

Usage:
    python scripts/serve.py --check
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import requests
import yaml

ROOT = Path(__file__).resolve().parent.parent
MODELS = ROOT / "config" / "models.yaml"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="health-check all configured servers")
    parser.parse_args()

    cfg = yaml.safe_load(MODELS.read_text())
    ok = True
    for name, server in cfg["servers"].items():
        url = server["base_url"].rstrip("/") + "/models"
        try:
            resp = requests.get(url, timeout=3)
            resp.raise_for_status()
            print(f"[ok]   {name}: {url}")
        except requests.RequestException as exc:
            ok = False
            print(f"[down] {name}: {url} ({exc.__class__.__name__})")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
