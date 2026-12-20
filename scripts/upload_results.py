#!/usr/bin/env python3
"""Post-push hook: publish pre-commit test results to the branch's pull request.

Commits the results/precommit/ artifacts (log.html, report.html, output.xml,
listener.jsonl) into results/ on the branch, pushes, and posts a PR comment
linking to them. No release and no gist is created; the artifacts live in the
repo as committed evidence.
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


def git_dir() -> Path:
    out = run("git", "rev-parse", "--git-common-dir").stdout.strip()
    path = Path(out)
    return path if path.is_absolute() else ROOT / path


def stamp_matches(head: str) -> bool:
    """True only if the robot-tests hook ran for this exact commit."""
    stamp = git_dir() / "V2_VERIFIED_STAMP"
    if not stamp.exists():
        return False
    return stamp.read_text().strip() == head


def current_branch() -> str:
    return run("git", "rev-parse", "--abbrev-ref", "HEAD").stdout.strip()


def find_pr(branch: str) -> dict | None:
    proc = run("gh", "pr", "view", branch, "--json", "number,url", check=False)
    if proc.returncode != 0:
        return None
    return json.loads(proc.stdout)


def repo_slug() -> str:
    url = run("git", "remote", "get-url", "origin").stdout.strip()
    # SSH form: git@github.com:owner/repo.git
    if "github.com:" in url:
        return url.split("github.com:")[-1].removesuffix(".git")
    # HTTPS form: https://github.com/owner/repo.git
    if "github.com/" in url:
        return url.split("github.com/")[-1].removesuffix(".git")
    return url.removesuffix(".git")


def commit_artifacts(sha: str) -> str | None:
    """Copy results/precommit/ artifacts into results/<sha>/ and commit+push.

    Returns the relative path of the committed artifacts, or None if there was
    nothing to commit.
    """
    files = [RESULTS / name for name in ARTIFACTS if (RESULTS / name).exists()]
    if not files:
        return None
    dest = ROOT / "results" / sha[:8]
    dest.mkdir(parents=True, exist_ok=True)
    for path in files:
        (dest / path.name).write_bytes(path.read_bytes())
    run("git", "add", str(dest.relative_to(ROOT)))
    committed = run(
        "git",
        "commit",
        "-m",
        f"chore(results): record pre-commit run {sha[:8]}",
        check=False,
    )
    if committed.returncode != 0:
        print(f"[post-push] commit failed: {committed.stderr.strip()}")
        return None
    pushed = run("git", "push", check=False)
    if pushed.returncode != 0:
        print(f"[post-push] push failed: {pushed.stderr.strip()}")
    return str(dest.relative_to(ROOT))


def comment(pr_number: int, sha: str, path: str | None) -> None:
    lines = [f"Pre-commit test results for `{sha[:8]}`."]
    if path:
        lines.append(f"Artifacts committed to `{path}/` (log.html, report.html, output.xml, listener.jsonl).")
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
    if not stamp_matches(sha):
        print("[post-push] no test run recorded for this commit — skipping upload")
        return 0
    path = commit_artifacts(sha)
    comment(pr["number"], sha, path)
    print(f"[post-push] published results to PR #{pr['number']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
