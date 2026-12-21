"""RecordListener — records every test outcome to JSONL (Postgres later).

Usage:
    robot --listener listener/RecordListener.py:<results-dir> ...
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

_LIBRARIES = str(Path(__file__).resolve().parent.parent / "libraries")
if _LIBRARIES not in sys.path:
    sys.path.insert(0, _LIBRARIES)

from redact import redact_obj  # noqa: E402


class RecordListener:
    ROBOT_LISTENER_API_VERSION = 3

    def __init__(self, output_dir: str = "results/local"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.path = self.output_dir / "listener.jsonl"
        self._file = self.path.open("a", encoding="utf-8")
        self._start = None
        self._test = None

    def _write(self, record: dict):
        record["ts"] = time.time()
        self._file.write(json.dumps(redact_obj(record)) + "\n")
        self._file.flush()

    def start_suite(self, data, result):
        self._write({"event": "suite_start", "suite": result.name})

    def end_suite(self, data, result):
        self._write(
            {
                "event": "suite_end",
                "suite": result.name,
                "status": result.status,
                "elapsed": result.elapsed_time.total_seconds(),
            }
        )

    def start_test(self, data, result):
        self._test = result.name
        self._start = time.time()
        self._write({"event": "test_start", "test": result.name, "tags": list(result.tags)})

    def end_test(self, data, result):
        self._write(
            {
                "event": "test_end",
                "test": result.name,
                "status": result.status,
                "message": result.message,
                "elapsed": time.time() - self._start if self._start else None,
                "tags": list(result.tags),
            }
        )

    def close(self):
        self._write({"event": "close"})
        self._file.close()
