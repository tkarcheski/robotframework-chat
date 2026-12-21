# CI

## Local (pre-commit)

Hooks are installed via `pre-commit install --hook-type pre-commit --hook-type commit-msg --hook-type prepare-commit-msg`.

| Hook | Stage | What it does |
|------|-------|--------------|
| ruff / ruff-format | pre-commit | lint + format Python |
| end-of-file / whitespace / yaml / large-files / merge-conflict / debug-statements | pre-commit | hygiene |
| robot dry-run | pre-commit | syntax-checks `suites/audio/roundtrip.robot` (triggered when any `suites/*.robot` changes) |
| robot tests (modified suites) | pre-commit | runs only suites touched by staged changes; writes verified list to `$(git rev-parse --git-common-dir)/V2_VERIFIED_TESTS` |
| conventional commit message | commit-msg | enforces `type(scope)?: subject` (see `scripts/check_commit_msg.py`) |
| record verified tests in commit body | prepare-commit-msg | appends `Verified tests:` list from `$(git rev-parse --git-common-dir)/V2_VERIFIED_TESTS` into the commit body |
| upload-results | manual | commits `results/precommit/` artifacts to the branch and posts a PR comment linking to them (`scripts/upload_results.py`) |

## GitHub Actions / GitLab CI

CI can re-validate and **amend the commit message** (add the verified-tests body) — with one caveat:

- **Feature branches (pre-merge):** safe. CI runs `pre-commit run --all-files`, rewrites the
  message via `git commit --amend`, and force-pushes (`--force-with-lease`). SHA changes, which is fine.
- **Merged history (`main`):** not safe. Never rewrite merged commits; CI should only validate
  and fail the pipeline on violations.

So the CI contract is:

1. Validate every commit message against the convention (fail on violation).
2. On PR branches, amend the body to include the verified-tests list if missing, then force-push.
3. Never amend commits already on the default branch.

A workflow implementing this is not yet wired.
