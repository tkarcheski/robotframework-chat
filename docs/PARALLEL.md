# Parallel execution with pabot

`scripts/run.py --parallel` runs suites through [pabot](https://pypi.org/project/robotframework-pabot/)
instead of plain `robot`, splitting execution across N worker processes.

## Usage

```bash
.venv/bin/python scripts/run.py --parallel                     # 4 workers (default)
.venv/bin/python scripts/run.py --parallel --processes 8       # 8 workers
.venv/bin/python scripts/run.py audio --model local-audio --parallel
```

- `--processes N` sets the pabot worker count (default 4).
- Without `--parallel`, behavior is unchanged: sequential `robot` runs per model.

## Results

Each model run still writes to `results/<run_id>-<model>/`. With pabot, results are
recorded per worker: `pabot_results/<n>/` holds one subdirectory per worker that ran
suites, each with its own `output.xml`, plus a combined `output.xml` at the top level.
`RecordListener` output (`listener.jsonl`) is appended to by all workers.

## Multi-host (planned)

True remote execution (distributing suites to other machines) is not wired yet —
`--parallel` currently parallelizes on the local host only. A host-config schema
will be added when remote-host support lands. See issue #726 for status.

## Notes

- pabot splits at suite level by default; a model with a single suite runs on one
  worker regardless of `--processes`. `--testlevelsplit` would split within suites
  (not exposed by run.py yet).
- pabot leaves a `.pabotsuitenames` file in the repo root (gitignored).
- PabotLib (locking/resource distribution between workers) is started automatically.
