# AGENTS.md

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
- **Branches and worktrees match the issue.** Work happens in a worktree per issue:
  `git worktree add ../rfc-issue-<N> -b issue-<N>-<slug> origin/v2.0.0-feature-dev`.
  Branch name must contain the issue number. Never work directly on `v2.0.0-feature-dev`.
- **Post-merge cleanup is mandatory.** After an issue's branch merges:
  `git worktree remove ../rfc-issue-<N>`, `git branch -D issue-<N>-<slug>`,
  delete the remote branch, close the issue. No stale worktrees or branches left behind.
- No placeholders, fake data, or dead code. Only build what is used.
- Atomic commits; Conventional Commits enforced by `scripts/check_commit_msg.py`.
- `results/` is committed evidence; `artifacts/` is gitignored.
- Env: `uv` + `.venv` (Python 3.13). Torch pinned `<2.10` — do not unpin.

## Commands

```bash
uv sync
.venv/bin/python scripts/run.py audio --model local-audio
pre-commit run --all-files
```

Hooks: `pre-commit install --hook-type commit-msg --hook-type prepare-commit-msg`.
CI contract: see `CI.md`. Review checklist: see `REVIEW.md`.
