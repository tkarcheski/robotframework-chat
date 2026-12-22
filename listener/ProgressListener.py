"""ProgressListener — live test-progress preview served over HTTP.

Usage:
    robot --listener listener/ProgressListener.py[:port] ...

Starts a stdlib ``ThreadingHTTPServer`` when Robot loads the listener and
stops it when the run ends. The preview page polls ``/status`` once per
second and shows the current suite and test, the last test status, elapsed
time, and a progress bar against the run's total test count.

The total comes from the parsed suite tree (``test_count``), so tag
filtering is respected. Port resolution: listener argument, then
``V2_PROGRESS_PORT``, then 8765. If the port is busy, Robot reports the
listener error and continues the run without the preview — there is no
silent port substitution.

Opt-in: add the listener only when you want the preview.
``scripts/run.py --progress`` does this.
"""

from __future__ import annotations

import http.server
import json
import os
import threading
import time

DEFAULT_PORT = 8765

_PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Robot progress</title>
<style>
:root{color-scheme:light dark}
body{font-family:system-ui,-apple-system,sans-serif;margin:0;background:Canvas;color:CanvasText}
main{max-width:680px;margin:10vh auto;padding:0 24px}
h1{font-size:20px;font-weight:600;margin:0 0 20px}
.row{display:flex;align-items:center;gap:12px;margin:8px 0;font-size:15px}
.label{flex:0 0 110px;color:GrayText}
.value{flex:1 1 auto;min-width:0;overflow-wrap:anywhere}
.badge{display:inline-block;padding:2px 12px;border-radius:999px;font-size:13px;font-weight:600;
background:GrayText;color:Canvas}
.badge.PASS{background:#1a7f37;color:#fff}
.badge.FAIL{background:#cf222e;color:#fff}
.bar{height:14px;margin:18px 0 8px;border-radius:7px;background:rgba(128,128,128,.25);overflow:hidden}
.fill{height:100%;width:0;background:#1a7f37;transition:width .5s ease}
.counts{font-size:13px;color:GrayText;font-variant-numeric:tabular-nums}
</style>
</head>
<body>
<main>
<h1>Robot progress</h1>
<div class="row"><span class="label">Suite</span><span class="value" id="suite">waiting...</span></div>
<div class="row"><span class="label">Test</span><span class="value" id="test">waiting...</span></div>
<div class="row"><span class="label">Status</span><span class="badge" id="status">-</span></div>
<div class="row"><span class="label">Elapsed</span><span class="value" id="elapsed">0.0s</span></div>
<div class="bar"><div class="fill" id="fill"></div></div>
<div class="counts" id="counts"></div>
</main>
<script>
"use strict";
function fmtElapsed(s){
  if (s < 60) return s.toFixed(1) + "s";
  return Math.floor(s / 60) + "m " + String(Math.floor(s % 60)).padStart(2, "0") + "s";
}
function tick(){
  fetch("/status").then(function(r){ return r.json(); }).then(function(d){
    document.getElementById("suite").textContent = d.suite || "waiting...";
    document.getElementById("test").textContent = d.test || "waiting...";
    var badge = document.getElementById("status");
    badge.textContent = d.status || "-";
    badge.className = "badge" + (d.status ? " " + d.status : "");
    document.getElementById("elapsed").textContent = fmtElapsed(d.elapsed);
    var done = d.passed + d.failed;
    var counts = d.passed + " passed, " + d.failed + " failed";
    if (d.total) {
      var pct = Math.min(100, Math.round(done / d.total * 100));
      document.getElementById("fill").style.width = pct + "%";
      counts = done + " of " + d.total + " tests (" + pct + "%) - " + counts;
    } else {
      counts = done + " tests done - " + counts;
    }
    document.getElementById("counts").textContent = counts;
  }).catch(function(){
    document.getElementById("counts").textContent = "preview server stopped";
  });
}
setInterval(tick, 1000);
tick();
</script>
</body>
</html>
"""


class _Progress:
    """Run state shared between the Robot thread and HTTP handler threads."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._started = time.time()
        self._suite = ""
        self._test = ""
        self._status: str | None = None
        self._passed = 0
        self._failed = 0
        self._total: int | None = None

    def suite_started(self, full_name: str, total: int | None) -> None:
        with self._lock:
            self._suite = full_name
            if self._total is None and isinstance(total, int):
                self._total = total

    def test_started(self, name: str) -> None:
        with self._lock:
            self._test = name

    def test_finished(self, status: str) -> None:
        with self._lock:
            self._status = status
            if status == "PASS":
                self._passed += 1
            elif status == "FAIL":
                self._failed += 1

    def snapshot(self) -> dict:
        with self._lock:
            return {
                "suite": self._suite,
                "test": self._test,
                "status": self._status,
                "passed": self._passed,
                "failed": self._failed,
                "total": self._total,
                "elapsed": round(time.time() - self._started, 1),
            }


class _PreviewHandler(http.server.BaseHTTPRequestHandler):
    """Serves the preview page at / and the JSON snapshot at /status."""

    def do_GET(self) -> None:
        if self.path == "/":
            self._send(200, "text/html; charset=utf-8", _PAGE.encode("utf-8"))
        elif self.path == "/status":
            body = json.dumps(self.server.progress.snapshot()).encode("utf-8")
            self._send(200, "application/json", body)
        else:
            self._send(404, "text/plain; charset=utf-8", b"not found")

    def _send(self, code: int, content_type: str, body: bytes) -> None:
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt: str, *args) -> None:
        """Silence per-request logs so Robot's console output stays clean."""


def _resolve_port(arg: str | None) -> int:
    raw = arg or os.environ.get("V2_PROGRESS_PORT") or str(DEFAULT_PORT)
    try:
        port = int(raw)
    except ValueError:
        raise RuntimeError(f"ProgressListener: invalid port {raw!r}, expected an integer") from None
    if not 0 < port < 65536:
        raise RuntimeError(f"ProgressListener: port {port} out of range (1-65535)")
    return port


class ProgressListener:
    ROBOT_LISTENER_API_VERSION = 3

    def __init__(self, port: str | None = None) -> None:
        self._progress = _Progress()
        resolved = _resolve_port(port)
        try:
            self._server = http.server.ThreadingHTTPServer(("127.0.0.1", resolved), _PreviewHandler)
        except OSError as exc:
            raise RuntimeError(
                f"ProgressListener: cannot bind 127.0.0.1:{resolved} ({exc}). "
                "Free the port, or pick another with the listener argument or V2_PROGRESS_PORT."
            ) from exc
        self._server.progress = self._progress
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()

    def start_suite(self, data, result):
        self._progress.suite_started(result.full_name, getattr(data, "test_count", None))

    def start_test(self, data, result):
        self._progress.test_started(result.name)

    def end_test(self, data, result):
        self._progress.test_finished(result.status)

    def close(self) -> None:
        self._server.shutdown()
        self._server.server_close()
