#!/usr/bin/env python3
"""Post-push hook: upload pre-commit test results to the branch's pull request.

Finds the open PR for the current branch via gh, then attaches the latest
results/precommit/ artifacts (log.html, report.html, output.xml, listener.jsonl)
as a PR comment with download links from a per-branch release.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "results" / "precommit"
ARTIFACTS = ["log.html", "report.html", "output.xml", "listener.jsonl"]


def run(*args: str, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(args, cwd=ROOT, capture_output=True, text=True, check=check)


def current_branch() -> str:
    return run("git", "rev-parse", "--abbrev-ref", "HEAD").stdout.strip()


def find_pr(branch: str) -> dict | None:
    proc = run("gh", "pr", "view", branch, "--json", "number,url", check=False)
    if proc.returncode != 0:
        return None
    return json.loads(proc.stdout)


def upload_release(branch: str, sha: str) -> str | None:
    """Create (or reuse) a per-branch release and attach the artifacts."""
    tag = f"precommit-{branch.replace('/', '-')}-{sha[:8]}"
    files = [str(RESULTS / name) for name in ARTIFACTS if (RESULTS / name).exists()]
    if not files:
        return None
    existing = run("gh", "release", "view", tag, check=False)
    if existing.returncode != 0:
        run(
            "gh",
            "release",
            "create",
            tag,
            "--target",
            sha,
            "--title",
            f"Pre-commit results ({branch})",
            "--notes",
            "Uploaded by post-push hook.",
            check=False,
        )
    run("gh", "release", "upload", tag, *files, "--clobber", check=False)
    return f"https://github.com/{repo_slug()}/releases/tag/{tag}"


def repo_slug() -> str:
    url = run("git", "remote", "get-url", "origin").stdout.strip()
    return url.split("github.com:")[-1].removesuffix(".git")


def comment(pr_number: int, release_url: str | None, sha: str) -> None:
    lines = [f"Pre-commit test results for `{sha[:8]}`."]
    if release_url:
        lines.append(f"Artifacts (log.html, report.html, output.xml, listener.jsonl): {release_url}")
    else:
        lines.append("No results/precommit/ artifacts found — run `pre-commit run robot-tests` first.")
    body = "\n".join(lines)
    run("gh", "pr", "comment", str(pr_number), "--body", body, check=False)


def main() -> int:
    branch = current_branch()
    sha = run("git", "rev-parse", "HEAD").stdout.strip()
    pr = find_pr(branch)
    if pr is None:
        print("[post-push] no open PR for this branch — skipping upload")
        return 0
    release_url = upload_release(branch, sha)
    comment(pr["number"], release_url, sha)
    print(f"[post-push] uploaded results to PR #{pr['number']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
