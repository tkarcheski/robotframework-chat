# robotframework-chat-v2

Robot Framework test harness for models that accept text — and optionally audio, video, and realtime voice.

## Layout

- `config/` — models, suites matrix, prompt sets
- `libraries/` — Chat, Audio, Voice, Assert keyword libraries
- `listener/` — result recorder (JSONL now, Postgres later)
- `resources/` — shared Robot resources
- `suites/` — text, audio, voice, video suites
- `results/` — committed run records (summaries, output.xml, logs)
- `artifacts/` — media, transcripts, trajectories (gitignored)
- `scripts/` — run and serve helpers

## Quickstart

```bash
uv sync
uv run python scripts/serve.py --check      # verify model server endpoints
uv run python scripts/run.py text           # run the text suite
```

## Run manually

```bash
uv run robot --outputdir results/local \
  --listener listener/RecordListener.py \
  suites/text/smoke.robot
```
