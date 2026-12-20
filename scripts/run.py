#!/usr/bin/env python3
"""Run Robot suites for one or more models.

Usage:
    python scripts/run.py text                  # run text suites for all models
    python scripts/run.py --model qwen3-30b-a3b # run that model's suites
    python scripts/run.py all
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from inject_audio import inject as inject_audio  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SUITES = ROOT / "config" / "suites.yaml"
LISTENER = ROOT / "listener" / "RecordListener.py"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("target", nargs="?", default="text", help="text|audio|all")
    parser.add_argument("--model", default=None, help="run only this model")
    args = parser.parse_args()

    matrix = yaml.safe_load(SUITES.read_text())["matrix"]
    models = [args.model] if args.model else list(matrix)
    run_id = time.strftime("%Y%m%d-%H%M%S")
    rc = 0

    for model in models:
        suites = matrix.get(model, [])
        if args.target not in ("all", ""):
            suites = [s for s in suites if f"/{args.target}/" in f"/{s}"]
        if not suites:
            continue
        outdir = ROOT / "results" / f"{run_id}-{model}"
        env = dict(os.environ, V2_MODEL=model)
        cmd = [
            sys.executable,
            "-m",
            "robot",
            "--outputdir",
            str(outdir),
            "--listener",
            f"{LISTENER}:{outdir}",
            *suites,
        ]
        print(f"[run] {model}: {' '.join(suites)}")
        rc = subprocess.run(cmd, cwd=ROOT, env=env).returncode or rc
        inject_audio(outdir / "log.html")
        inject_audio(outdir / "report.html")
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
