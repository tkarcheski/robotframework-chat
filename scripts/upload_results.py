#!/usr/bin/env python3
"""Post-push hook: publish pre-commit test results to the branch's pull request.

Commits the results/precommit/<model>/ artifacts (log.html, report.html,
output.xml, listener.jsonl) into results/<sha>/<model>/ on the branch, pushes,
and posts a PR comment linking to them. No release and no gist is created;
the artifacts live in the repo as committed evidence.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "results" / "precommit"
ARTIFACTS = ["log.html", "report.html", "output.xml", "listener.jsonl"]
KEEP_RUNS = 3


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


def prune_old_runs(keep: int = KEEP_RUNS) -> None:
    """Remove the oldest results/<run>/ dirs, keeping only the newest `keep`.

    Run dirs are named by commit sha (8 hex chars) or timestamp. We sort by
    directory name and drop everything older than the newest `keep` entries.
    """
    results_root = ROOT / "results"
    if not results_root.exists():
        return
    run_dirs = sorted(
        (d for d in results_root.iterdir() if d.is_dir() and d.name != "precommit"),
        key=lambda d: d.name,
    )
    for old in run_dirs[:-keep] if keep > 0 else run_dirs:
        run("git", "rm", "-r", "--quiet", str(old.relative_to(ROOT)), check=False)
        print(f"[post-push] pruned old run: {old.name}")


def commit_artifacts(sha: str) -> list[str] | None:
    """Copy results/precommit/<model>/ artifacts into results/<sha>/<model>/ and commit+push.

    Returns the list of committed model directories, or None if there was
    nothing to commit.
    """
    dest_root = ROOT / "results" / sha[:8]
    models: list[str] = []
    if RESULTS.is_dir():
        for model_dir in sorted(d for d in RESULTS.iterdir() if d.is_dir()):
            copied = False
            for name in ARTIFACTS:
                src = model_dir / name
                if src.exists():
                    dest = dest_root / model_dir.name
                    dest.mkdir(parents=True, exist_ok=True)
                    (dest / name).write_bytes(src.read_bytes())
                    copied = True
            if copied:
                models.append(model_dir.name)
    if not models:
        return None
    run("git", "add", str(dest_root.relative_to(ROOT)))
    prune_old_runs()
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
    return models


def comment(pr_number: int, sha: str, models: list[str] | None) -> None:
    lines = [f"Pre-commit test results for `{sha[:8]}`."]
    if models:
        lines.append(f"Artifacts committed to `results/{sha[:8]}/` (one subdirectory per model).")
        for model in models:
            log_url = f"https://github.com/{repo_slug()}/blob/{current_branch()}/results/{sha[:8]}/{model}/log.html"
            lines.append(f"[{model}: log.html]({log_url})")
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
    models = commit_artifacts(sha)
    comment(pr["number"], sha, models)
    print(f"[post-push] published results to PR #{pr['number']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
