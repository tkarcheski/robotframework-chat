# GH.md

How to use the `gh` CLI against `tkarcheski/robotframework-chat`. Auth is already
configured (`gh auth status` shows `tkarcheski`). Run commands from a worktree on
the relevant branch.

## Pull requests

```bash
# List open PRs with branch and review state
gh pr list --state open \
  --json number,title,headRefName,isDraft,reviewDecision

# View the current branch's PR
gh pr view --json number,state,title,reviewDecision,mergeable

# Create a PR from the current branch
gh pr create --base v2.0.0-feature-dev --title "feat(ci): ..." --body "..."

# Read review comments and review state on a PR
gh pr view 732 --json reviews,comments,reviewDecision

# Check out a PR locally
gh pr checkout 732

# Merge (squash) and delete the branch
gh pr merge 732 --squash --delete-branch
```

## Reviews and sign-offs

```bash
# List reviews on a PR (APPROVED / CHANGES_REQUESTED / COMMENTED)
gh pr view 732 --json reviews \
  --jq '.reviews[] | "\(.author.login): \(.state)"'

# Is the PR approved by a human?
gh pr view 732 --json reviewDecision --jq .reviewDecision   # APPROVED | CHANGES_REQUESTED | REVIEW_REQUIRED | ""

# Comment on a PR (e.g. asking for a clearer body)
gh pr comment 732 --body "Body is missing — please add a simplified technical summary."

# Resolve/unresolve a review thread by node id
gh api graphql -f query='mutation { resolveReviewThread(input:{threadId:"THREAD_ID"}) { thread { isResolved } } }'
```

## Issues

```bash
# List open v2 issues
gh issue list --label v2 --state open

# Create an issue
gh issue create --label v2 --title "..." --body "..."

# Comment on / close an issue
gh issue comment 731 --body "..."
gh issue close 731 --comment "Merged in #732."
```

## Artifacts (pre-commit upload target)

The post-push hook (`scripts/upload_results.py`) commits `results/precommit/`
artifacts into `results/<sha>/` on the branch, pushes, and posts a PR comment
with a link to `log.html`. No releases or tags are created.

```bash
# View the artifacts committed for a run
gh api repos/tkarcheski/robotframework-chat/contents/results/<sha>

# View the PR comment the hook posted
gh pr view 732 --json comments --jq '.comments[-1].body'
```

## Repo and CI

```bash
# Repo info
gh repo view tkarcheski/robotframework-chat
```

Aspirational (workflows not yet in place): `gh run list --branch <branch>` and
`gh run watch` once CI workflows exist.
