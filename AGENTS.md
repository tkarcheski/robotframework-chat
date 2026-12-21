# AGENTS.md

## Identity

Agents working this repo self-identify as `harness:model`. The default for this
setup is `opencode:qwen4`. Use it in commit trailers, PR comments, and any
sign-off so provenance is clear.

## Requirements

1. The system shall produce or enhance AI models with verified results.
2. Models shall support text input; audio and video input are optional.
3. The system shall record each model with reproducible evidence, including model and system performance details.
4. The logs shall redact secrets.
5. The system shall be committed to a mono-repo, configuration files included.
6. The control plane shall be Robot Framework, with multi-host support enabled by pabot.
7. Every commit shall be verified.
8. Results shall be human readable (Robot Framework HTML).
9. Results shall be human interactable (audio playback).

## Rules

- **No issue, no work.** Every change requires a GitHub issue on
  `tkarcheski/robotframework-chat` (label `v2`). If none exists, stop and ask for one.
  Push back on any task that has no issue.
- **One issue per review or push, not per thread.** A batch of review findings on a
  single PR/push is ONE issue that lists all of them. Do not file a separate issue
  for each review thread or comment.
- **Branches and worktrees match the issue.** Work happens in a worktree per issue:
  `git worktree add ../rfc-issue-<N> -b issue-<N>-<slug> origin/v2.0.0-feature-dev`.
  Branch name must contain the issue number. Never work directly on `v2.0.0-feature-dev`.
- **Post-merge cleanup is mandatory.** After an issue's branch merges:
  `git worktree remove ../rfc-issue-<N>`, `git branch -D issue-<N>-<slug>`,
  delete the remote branch, close the issue. No stale worktrees or branches left behind.
- **No unverified commits.** Never commit code you have not tested. If you did not
  run it, do not mark the commit with any sign-off.
- **Mark unverified work as WIP.** A change that has not been verified carries a
  `[wip]` marker in its commit subject (or a `WIP` label on the PR) until it is
  verified. Remove the marker only once the verifying run is recorded.
- **Sign-offs are earned, not assumed.** Add a sign-off trailer only for work you
  actually verified. Sign-offs self-identify as `harness:model` (see Identity).
- No placeholders, fake data, or dead code. Only build what is used.
- Atomic commits; Conventional Commits enforced by `scripts/check_commit_msg.py`.
- `results/` is committed evidence; `artifacts/` is gitignored.
- Env: `uv` + `.venv` (Python 3.13). Torch pinned `<2.10` — do not unpin.
- **Use sub-agents for non-important work.** Post-merge cleanup, tool calls, self-checks,
  dead-code scans, and doc reviews go to sub-agents. Keeps the main thread clean and
  context small. Track work in todo lists.
- **Sub-agents are worktree-isolated.** Every sub-agent works only inside its assigned
  worktree (`../rfc-issue-<N>`). Never in the main worktree or another issue's worktree.
  Feature sub-agents do not touch shared docs. See `skills/swarm-backlog/`.

## Commands

```bash
uv sync
.venv/bin/python scripts/run.py audio --model local-audio
pre-commit run --all-files
```

Hooks: `pre-commit install --hook-type pre-commit --hook-type commit-msg --hook-type prepare-commit-msg`.
CI contract: see `CI.md`. Review checklist: see `REVIEW.md`. gh CLI usage: see `GH.md`.
PR babysitter: see `skills/pr-babysitter/`.
Swarm backlog: see `skills/swarm-backlog/`.
