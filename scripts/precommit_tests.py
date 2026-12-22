#!/usr/bin/env python3
"""Pre-commit hook: run the robot suites affected by staged changes.

Maps changed files to suites via config/suites.yaml, runs those suites,
and writes the verified suite list to .git/V2_VERIFIED_TESTS for the
prepare-commit-msg hook to embed in the commit body.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
SUITES_YAML = ROOT / "config" / "suites.yaml"
LISTENER = ROOT / "listener" / "RecordListener.py"


def git_dir() -> Path:
    out = subprocess.run(["git", "rev-parse", "--git-common-dir"], cwd=ROOT, capture_output=True, text=True, check=True)
    path = Path(out.stdout.strip())
    return path if path.is_absolute() else ROOT / path


LIBRARY_TRIGGERS = {
    "libraries/AudioLibrary.py": "audio",
    "libraries/ChatLibrary.py": "text",
    "resources/tts.resource": "audio",
    "resources/stt.resource": "audio",
}

# Files that must run one specific suite, not a whole matrix group.
DIRECT_SUITE_TRIGGERS = {
    "libraries/redact.py": "suites/text/redaction.robot",
}


def staged_files() -> list[str]:
    out = subprocess.run(
        ["git", "diff", "--cached", "--name-only", "--diff-filter=ACMR"],
        capture_output=True,
        text=True,
        check=True,
    )
    return [line for line in out.stdout.splitlines() if line]


def map_to_suites(files: list[str], matrix: dict) -> set[str]:
    suites: set[str] = set()
    all_suites = {s for group in matrix.values() for s in group}
    for f in files:
        if f.startswith("suites/") and f.endswith(".robot"):
            suites.add(f)
        elif f in DIRECT_SUITE_TRIGGERS:
            suites.add(DIRECT_SUITE_TRIGGERS[f])
        elif f in LIBRARY_TRIGGERS:
            target = LIBRARY_TRIGGERS[f]
            suites |= {s for s in all_suites if f"/{target}/" in s}
    return suites


def suite_model(suites: set[str], matrix: dict) -> dict[str, str]:
    """Map each suite to the model it belongs to in the matrix."""
    return {s: model for model, group in matrix.items() for s in group if s in suites}


def main() -> int:
    files = staged_files()
    matrix = yaml.safe_load(SUITES_YAML.read_text())["matrix"]
    suites = sorted(map_to_suites(files, matrix))

    verified = git_dir() / "V2_VERIFIED_TESTS"
    stamp = git_dir() / "V2_VERIFIED_STAMP"
    verified.write_text("")
    stamp.write_text("")
    if not suites:
        return 0

    print(f"[precommit] running suites: {', '.join(suites)}")
    models = suite_model(set(suites), matrix)
    by_model: dict[str, list[str]] = {}
    for s in suites:
        by_model.setdefault(models.get(s, "local-audio"), []).append(s)
    for model, group in by_model.items():
        out_dir = ROOT / "results" / "precommit" / model
        env = dict(os.environ, V2_MODEL=model)
        cmd = [
            str(ROOT / ".venv" / "bin" / "python"),
            "-m",
            "robot",
            "--outputdir",
            str(out_dir),
            "--listener",
            f"{LISTENER}:{out_dir}",
            *group,
        ]
        rc = subprocess.run(cmd, cwd=ROOT, env=env).returncode
        if rc != 0:
            print("[precommit] suite(s) failed — commit blocked")
            return rc

    verified.write_text("\n".join(suites) + "\n")
    head = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True
    ).stdout.strip()
    stamp.write_text(head + "\n")
    print(f"[precommit] verified: {', '.join(suites)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
