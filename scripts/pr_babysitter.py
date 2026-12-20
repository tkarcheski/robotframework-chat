#!/usr/bin/env python3
"""PR babysitter: poll all open PRs for human sign-offs and unresolved review threads.

For every open PR on the repo it reports:
  - review decision (APPROVED / CHANGES_REQUESTED / REVIEW_REQUIRED / none)
  - whether every review thread is resolved
  - any review comments or issue comments posted since the last run

A PR is "done" when all of its review threads are resolved AND a human has
approved it (reviewDecision == APPROVED). State is kept in
.git/pr-babysitter-state.json so each run only surfaces new activity.

Exit code is always 0; the summary is printed to stdout for the scheduler to
deliver (Discord, log, etc.).
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STATE_FILE = ROOT / ".git" / "pr-babysitter-state.json"


def _git_dir() -> Path:
    out = subprocess.run(["git", "rev-parse", "--git-common-dir"], cwd=ROOT, capture_output=True, text=True, check=True)
    path = Path(out.stdout.strip())
    return path if path.is_absolute() else ROOT / path


STATE_FILE = _git_dir() / "pr-babysitter-state.json"

OPEN_PRS_QUERY = """
query {
  repository(owner: "tkarcheski", name: "robotframework-chat") {
    pullRequests(states: OPEN, first: 50) {
      nodes {
        number
        title
        headRefName
        isDraft
        reviewDecision
        url
        comments(first: 20) {
          nodes {
            databaseId
            author { login }
            body
            createdAt
          }
        }
        reviewThreads(first: 50) {
          nodes {
            isResolved
            comments(first: 20) {
              nodes {
                databaseId
                author { login }
                body
              }
            }
          }
        }
      }
    }
  }
}
"""


def gh_graphql(query: str) -> dict:
    proc = subprocess.run(
        ["gh", "api", "graphql", "-f", f"query={query}"],
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(proc.stdout)


def load_state() -> dict:
    if STATE_FILE.exists():
        try:
            return json.loads(STATE_FILE.read_text())
        except json.JSONDecodeError:
            pass
    return {"seen_comment_ids": [], "last_run": None}


def save_state(state: dict) -> None:
    STATE_FILE.write_text(json.dumps(state, indent=2))


def main() -> int:
    data = gh_graphql(OPEN_PRS_QUERY)
    prs = data["data"]["repository"]["pullRequests"]["nodes"]
    state = load_state()
    seen = set(state.get("seen_comment_ids", []))
    new_comment_ids: list[int] = []

    lines = ["PR babysitter report", ""]
    if not prs:
        lines.append("No open PRs.")
    done_prs: list[int] = []

    for pr in prs:
        number = pr["number"]
        title = pr["title"]
        branch = pr["headRefName"]
        draft = pr["isDraft"]
        decision = pr.get("reviewDecision") or "none"
        threads = pr.get("reviewThreads", {}).get("nodes", [])
        unresolved = [t for t in threads if not t["isResolved"]]
        resolved_all = not unresolved

        # Collect new (unseen) comments, including inline review-thread comments.
        new_comments = []
        for c in pr.get("comments", {}).get("nodes", []):
            cid = c["databaseId"]
            if cid not in seen:
                new_comments.append(c)
                new_comment_ids.append(cid)
        for t in threads:
            for c in t.get("comments", {}).get("nodes", []):
                cid = c.get("databaseId")
                if cid is not None and cid not in seen:
                    new_comments.append(c)
                    new_comment_ids.append(cid)

        approved = decision == "APPROVED"
        is_done = resolved_all and approved and not draft

        status_bits = []
        if draft:
            status_bits.append("DRAFT")
        status_bits.append(f"review={decision}")
        status_bits.append(f"threads={len(threads) - len(unresolved)}/{len(threads)} resolved")
        if is_done:
            status_bits.append("DONE")
            done_prs.append(number)

        lines.append(f"#{number} [{branch}] {' '.join(status_bits)}")
        lines.append(f"    {title}")
        for c in new_comments:
            author = (c.get("author") or {}).get("login", "?")
            body = (c.get("body") or "").strip().replace("\n", " ")
            if len(body) > 160:
                body = body[:157] + "..."
            lines.append(f"    new comment ({author}): {body}")
        for t in unresolved[:5]:
            first = (t.get("comments", {}).get("nodes") or [{}])[0]
            author = (first.get("author") or {}).get("login", "?")
            lines.append(f"    unresolved thread ({author})")
        lines.append("")

    if done_prs:
        lines.append("Done (all threads resolved + approved): " + ", ".join(f"#{n}" for n in done_prs))
    else:
        lines.append("No PR is done yet (needs all threads resolved + human approval).")

    state["seen_comment_ids"] = sorted(set(state.get("seen_comment_ids", []) + new_comment_ids))
    save_state(state)

    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
