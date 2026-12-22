#!/usr/bin/env python3
"""Run Robot suites for one or more models.

Usage:
    python scripts/run.py text                  # run text suites for all models
    python scripts/run.py --model qwen3-30b-a3b # run that model's suites
    python scripts/run.py all
    python scripts/run.py --parallel            # run via pabot, 4 workers
    python scripts/run.py --parallel --processes 8
    python scripts/run.py text --progress       # live progress preview on :8765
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
PROGRESS_LISTENER = ROOT / "listener" / "ProgressListener.py"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("target", nargs="?", default="text", help="text|audio|all")
    parser.add_argument("--model", default=None, help="run only this model")
    parser.add_argument(
        "--parallel",
        action="store_true",
        help="run via pabot with parallel workers instead of robot",
    )
    parser.add_argument(
        "--processes",
        type=int,
        default=4,
        help="number of pabot workers (default: 4, used with --parallel)",
    )
    parser.add_argument(
        "--progress",
        action="store_true",
        help="serve a live progress preview at http://127.0.0.1:8765 (port via V2_PROGRESS_PORT)",
    )
    args = parser.parse_args()

    if args.progress and args.parallel:
        parser.error("--progress cannot be combined with --parallel: pabot workers would collide on one port")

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
        if args.parallel:
            # pabot spawns `robot` from PATH; ensure the active venv's bin dir is found
            bindir = str(Path(sys.executable).parent)
            env["PATH"] = f"{bindir}{os.pathsep}{env.get('PATH', '')}"
            cmd = [
                str(Path(sys.executable).parent / "pabot"),
                "--processes",
                str(args.processes),
                "--outputdir",
                str(outdir),
                "--listener",
                f"{LISTENER}:{outdir}",
                *suites,
            ]
        else:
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
        if args.progress:
            cmd += ["--listener", str(PROGRESS_LISTENER)]
        mode = f"pabot x{args.processes}" if args.parallel else "robot"
        print(f"[run] {model} ({mode}): {' '.join(suites)}")
        rc = subprocess.run(cmd, cwd=ROOT, env=env).returncode or rc
        inject_audio(outdir / "log.html")
        inject_audio(outdir / "report.html")
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
