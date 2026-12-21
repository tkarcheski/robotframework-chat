# swarm-backlog

Swarm-dispatch skill for the robotframework-chat backlog. The main agent surveys
open issues and PRs, then fans out work to sub-agents — one issue per sub-agent.

## When to use

- User says "swarm the backlog", "dispatch issues", "start working the queue",
  or "get PRs ready to merge".
- Periodic backlog triage (cron or manual).

## Workflow

### 1. Survey

Run these in parallel via sub-agents or directly:

```bash
gh issue list --repo tkarcheski/robotframework-chat --label v2 --state open --json number,title,labels
gh pr list --repo tkarcheski/robotframework-chat --state open --json number,title,headRefName,reviewDecision,isDraft
```

Classify each open PR:
- **Has unresolved review feedback** → dispatch a sub-agent to address it.
- **Approved, no feedback, not draft** → dispatch a sub-agent to verify and merge.
- **Draft or blocked** → report to user, ask for direction.

Classify each open issue:
- **Has a branch/worktree already** → dispatch a sub-agent to continue.
- **No branch** → dispatch a sub-agent to create worktree + implement.

### 2. Dispatch

For each item, spawn a sub-agent with:
- The issue/PR number and title.
- The worktree path (create if needed: `../rfc-issue-<N>`).
- The specific task (address feedback / implement / review / merge).
- A reference to AGENTS.md rules (no issue no work, atomic commits, sign-offs).

Each sub-agent closes exactly one issue or PR. Do not batch multiple issues
into one sub-agent.

**Worktree isolation is mandatory.** Every sub-agent prompt must include:
- Work ONLY inside your assigned worktree (`/Users/mini2/rfc-issue-<N>`).
- Never run git commands in the main worktree or another issue's worktree.
- Never touch shared docs (AGENTS.md, REVIEW.md, CI.md, GH.md) — doc changes
  belong on the de-slop branch, not feature branches.
- Branch from `origin/v2.0.0-feature-dev`; base PRs on the same branch.
- If the worktree already exists, reuse it; do not re-create or reset it.

### 3. Check in

After dispatching, report to the user:
- What was dispatched (issue number, task, sub-agent ID).
- What is blocked and needs user direction.
- Any PRs that are ready to merge but need approval.

The main agent checks in with the user for general direction but does NOT take
random inputs as direct orders to pivot unless the user is clearly asking for a
pivot.

### 4. Track

Use a todo list to track dispatch state:
- `pending` — not yet dispatched.
- `dispatched` — sub-agent running.
- `blocked` — needs user input.
- `done` — issue closed / PR merged.

## Rules

- One sub-agent per issue. No batching.
- Sub-agents follow AGENTS.md rules (identity, sign-offs, atomic commits).
- Every sub-agent works in its own git worktree. No sub-agent ever operates
  outside its assigned worktree. This prevents cross-branch conflicts.
- Main agent stays lean: survey, dispatch, track, check in. No heavy lifting.
- If a sub-agent fails or stalls, report to user before retrying.
- Post-merge cleanup (worktree remove, branch delete, issue close) goes to a
  sub-agent, not the main thread.
