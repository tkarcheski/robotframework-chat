# AGENTS.md

Guidance for AI agents (and humans) working in this repo.

## Manifesto (non-negotiable)

1. The system shall produce **fine-tuned models with verified results**.
2. Models under test shall support **text input**; audio/video input is **optional**.

Control plane is **Robot Framework** — do not substitute another harness.

## Rules of the road

- **No placeholders, no fake data, no dead code.** If a keyword/suite isn't wired, delete it
  until it is. `NotImplementedError` stubs are not allowed in committed code.
- **Only build what is used.** Every committed file must be reachable from a suite, script,
  or config that actually runs.
- **Atomic commits.** One logical change per commit. Conventional Commits enforced by
  `scripts/check_commit_msg.py` (`type(scope)?: subject`, subject ≤ 72 chars).
- **Results are committed.** `results/` holds run records (output.xml, log.html, report.html,
  listener.jsonl). `artifacts/` (media) is gitignored.
- **Python env:** `uv` + `.venv` (Python 3.13). Run tools via `.venv/bin/python`.
  Torch is pinned `<2.10` — do not unpin (2.16 breaks `misaki[en]`).

## Layout

- `config/` — `models.yaml` (servers/models), `suites.yaml` (suite matrix per model), `prompts/`
- `libraries/` — `ChatLibrary` (text), `AudioLibrary` (TTS/STT), `AssertLibrary` (WER, latency, match)
- `resources/` — `tts.resource`, `stt.resource` (thin library imports)
- `suites/` — `audio/roundtrip.robot` (full TTS→STT round trip), `text/smoke.robot`
- `listener/RecordListener.py` — JSONL recorder
- `scripts/` — `run.py` (run suites + inject player), `inject_audio.py` (log.html player),
  `precommit_tests.py` / `record_commit_body.py` / `check_commit_msg.py` (CI hooks)

## Commands

```bash
uv sync                                  # install deps
.venv/bin/python scripts/run.py audio --model local-audio   # run audio suites
pre-commit run --all-files               # run all hooks
```

## Pre-commit / CI contract

See `CI.md`. Key points:

- Commit messages must be Conventional Commits (hook: commit-msg stage).
- The pre-commit hook runs only the suites touched by staged changes and records them in
  `.git/V2_VERIFIED_TESTS`; a prepare-commit-msg hook appends them to the commit body.
- CI may amend commit bodies on PR branches (force-push with lease) but must never rewrite
  merged history on the default branch.

## Known gotchas

- Robot 7.5.1 `log.html` renders content lazily (client-side); the injected player uses a
  MutationObserver — don't "simplify" it away.
- Resource file paths are relative to the resource file's own directory.
- `AudioLibrary` must keep `auto_keywords` enabled (default) so `Speak`/`Listen` are exposed.
- Parakeet normalizes numbers ("two" → "2") — keep transcripts literal when asserting WER.
