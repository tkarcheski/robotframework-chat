# REVIEW.md

Review checklist for changes to this repo. Every PR/commit is reviewed against these.

## Evidence refresh cadence

Every 10 merged PRs, run the evidence-gathering step below and update this file.

**How to gather evidence:**
1. Use the GitHub MCP server (or `gh api`) to pull review comments from the last 10 merged PRs:
   `gh api repos/tkarcheski/robotframework-chat/pulls/<N>/comments`
2. Extract recurring finding patterns (file, line, body) across PRs.
3. Add new checklist items below that would have caught those findings.
4. Remove items that no longer map to real failures.

**Last refresh:** PR 732 (2026-12-21). Next refresh: after PR 742.

## Requirements alignment

- [ ] Does the change serve requirement 1 (fine-tuned models, verified results) or
      requirement 2 (text input; audio/video optional)? If neither, reject.
- [ ] Are results actually verified — a passing run recorded in `results/`?

## Code hygiene

- [ ] No placeholders, `NotImplementedError` stubs, fake data, or dead code.
- [ ] Every committed file is reachable from a suite, script, or config that runs.
- [ ] No unused keywords, imports, or functions. Use a sub-agent to scan for dead code
      (the sub-agent runs in its own worktree, never the main one).
- [ ] No new dependencies without justification; `torch<2.10` pin preserved.
- [ ] Python passes `ruff` and `ruff-format` (run `pre-commit run --all-files`).

## Robot Framework specifics

- [ ] Suites pass (`robot --dryrun` at minimum; full run for behavioral changes).
- [ ] Resource/library paths are correct relative to the importing file.
- [ ] `AudioLibrary` keeps `auto_keywords` enabled (else `Speak`/`Listen` vanish).
- [ ] Transcripts stay literal — Parakeet normalizes numbers, which breaks WER asserts.
- [ ] `log.html`/`report.html` player injection still works (MutationObserver intact).

## Commits

- [ ] Conventional Commits format (`type(scope)?: subject`, ≤ 72 chars, no trailing period).
- [ ] Atomic — one logical change per commit. Split anything that mixes concerns.
- [ ] Body is present and written in simplified technical English: short sentences,
      one idea per sentence, no jargon stacking. A reviewer should grasp the change
      in one read.
- [ ] If the body is missing or unclear, post a comment on the GitHub PR asking for a
      clearer body (do not silently merge past it).
- [ ] Commit body lists verified tests when suites were run (hook does this automatically).
- [ ] No sign-off on unverified work; unverified work is marked `[wip]` (see AGENTS.md).

## Results

- [ ] New run dirs under `results/` are committed (output.xml, log.html, report.html,
      listener.jsonl). `artifacts/` stays gitignored.
- [ ] No secrets, tokens, or personal data in committed files.

## Learned from PR history (auto-generated, refresh every 10 PRs)

- [ ] Machine-specific paths (absolute symlinks, hardcoded user dirs) are never committed.
      `.venv` symlink was committed in PR 732 and broke fresh clones.
- [ ] Hook install commands must list every stage the repo uses. `--hook-type` overrides
      the default; omitting `--hook-type pre-commit` silently disables all pre-commit hooks.
      Found in PR 732 (AGENTS.md + CI.md).
- [ ] Upload/publish hooks must run after the commit reaches GitHub, not before.
      `post-commit` fires before `git push`; artifacts tagged with a local SHA that GitHub
      has never seen. Found in PR 732.
- [ ] Stamp/gate values must be matchable after the commit is finalized. Recording `HEAD`
      in a `pre-commit` stage hook captures the parent SHA, not the new commit. Found in PR 732.
- [ ] Only upload artifacts generated for the current commit. Stale `results/precommit/`
      from an earlier run can be misattributed to a new SHA. Found in PR 732.
- [ ] Parse both SSH and HTTPS origin URLs before building repo links. `git@github.com:owner/repo.git`
      and `https://github.com/owner/repo.git` split differently. Found in PR 732.
- [ ] Track inline review comments (reviewThreads), not just PR issue comments. The babysitter
      missed new feedback because it only scanned `comments`. Found in PR 732.
- [ ] PRs with no review threads are fully resolved. Empty thread list ≠ unresolved. Found in PR 732.
- [ ] Runtime configuration (engine, RoPE, KV-cache dtype, weights format, context window)
      must be held fixed when comparing model runs. Found in PR 714.
- [ ] Wrapper/proxy providers must proxy attribute writes, not just reads. Setting `seed` or
      `num_ctx` on a wrapper that only proxies `__getattr__` silently drops the parameter. Found in PR 714.
- [ ] Fail-closed gates must require complete, matching data before returning eligible.
      Missing check maps or absent metadata must fail, not default to pass. Found in PR 714.
- [ ] Makefile targets that run graded suites must set the required mode env var and attach
      listeners/provenance metadata. Targets that skip the suite or bypass listeners produce
      unattributable results. Found in PR 703.
- [ ] Tag matching must normalize case. Robot matches tags case-insensitively; raw string
      comparison in checkers misses variants. Found in PR 703.
- [ ] Documented make invocations must actually run. `make robot -- --include` fails because
      `--` is not a valid separator for options after targets. Found in PR 703.
- [ ] Docs that reference executables must include the installation step. CLUSTER_SETUP.md
      enabled an Unsloth service without documenting how to install Unsloth. Found in PR 720.
- [ ] Shell commands in docs must load the environment they depend on. `.env` is not exported
      to the invoking shell; `psql` with an empty `DATABASE_URL` connects to local defaults. Found in PR 720.
