# REVIEW.md

Review checklist for changes to this repo. Every PR/commit is reviewed against these.

## Manifesto alignment

- [ ] Does the change serve requirement 1 (fine-tuned models, verified results) or
      requirement 2 (text input; audio/video optional)? If neither, reject.
- [ ] Are results actually verified — a passing run recorded in `results/`?

## Code hygiene

- [ ] No placeholders, `NotImplementedError` stubs, fake data, or dead code.
- [ ] Every committed file is reachable from a suite, script, or config that runs.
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
- [ ] Atomic — one logical change per commit.
- [ ] Commit body lists verified tests when suites were run (hook does this automatically).

## Results

- [ ] New run dirs under `results/` are committed (output.xml, log.html, report.html,
      listener.jsonl). `artifacts/` stays gitignored.
- [ ] No secrets, tokens, or personal data in committed files.
