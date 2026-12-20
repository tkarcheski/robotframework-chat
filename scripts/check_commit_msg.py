#!/usr/bin/env python3
"""Validate a commit message against Conventional Commits.

Usage: check_commit_msg.py <path-to-commit-msg-file>
Rules: type(scope)?: subject, subject 1-72 chars, no trailing period.
"""

from __future__ import annotations

import re
import sys

PATTERN = re.compile(
    r"^(?P<type>feat|fix|chore|docs|style|refactor|test|perf|ci|build|revert)"
    r"(?:\((?P<scope>[a-z0-9][a-z0-9./-]*)\))?"
    r"(?P<breaking>!)?: (?P<subject>\S(?:.{0,70}\S)?)$"
)


def main() -> int:
    path = sys.argv[1]
    with open(path, encoding="utf-8") as fh:
        subject = fh.readline().strip()

    if subject.startswith(("Merge ", "Revert ", "fixup! ", "squash! ")):
        return 0

    match = PATTERN.match(subject)
    if not match:
        print(f"invalid commit message: {subject!r}")
        print("expected: type(scope)?: subject")
        print("types: feat fix chore docs style refactor test perf ci build revert")
        print("example: fix(audio): raise latency ceiling for long transcripts")
        return 1

    if subject.endswith("."):
        print(f"invalid commit message: subject must not end with a period: {subject!r}")
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
