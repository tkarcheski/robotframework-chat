#!/usr/bin/env python3
"""Prepare-commit-msg hook: append verified test list to the commit body.

Reads V2_VERIFIED_TESTS from the git dir (written by the robot-tests
pre-commit hook) and appends a "Verified tests:" section to the message.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

MSG_FILE = Path(sys.argv[1])


def verified_file() -> Path:
    out = subprocess.run(["git", "rev-parse", "--git-common-dir"], capture_output=True, text=True, check=True)
    path = Path(out.stdout.strip())
    return (path if path.is_absolute() else Path.cwd() / path) / "V2_VERIFIED_TESTS"


def main() -> int:
    verified = verified_file()
    if not verified.exists():
        return 0
    suites = [line.strip() for line in verified.read_text().splitlines() if line.strip()]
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
