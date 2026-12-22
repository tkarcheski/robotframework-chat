#!/usr/bin/env python3
"""Prepare-commit-msg hook: append verified test list to the commit body.

Reads .git/V2_VERIFIED_TESTS (written by the robot-tests pre-commit hook)
and appends a "Verified tests:" section to the commit message.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path


def _default_verified_file() -> Path:
    git_dir = subprocess.run(
        ["git", "rev-parse", "--absolute-git-dir"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    return Path(git_dir) / "V2_VERIFIED_TESTS"


VERIFIED_FILE = Path(sys.argv[2]) if len(sys.argv) > 2 else _default_verified_file()
MSG_FILE = Path(sys.argv[1])


def main() -> int:
    if not VERIFIED_FILE.exists():
        return 0
    suites = [line.strip() for line in VERIFIED_FILE.read_text().splitlines() if line.strip()]
    if not suites:
        return 0

    msg = MSG_FILE.read_text(encoding="utf-8")
    if "Verified tests:" in msg:
        return 0

    body = "\n\nVerified tests:\n" + "\n".join(f"- {s}" for s in suites) + "\n"
    MSG_FILE.write_text(msg.rstrip("\n") + body, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
