#!/usr/bin/env python3
"""Inject an audio player (play/pause, volume, waveform) into Robot log.html/report.html.

Usage:
    python scripts/inject_audio.py results/local
    python scripts/inject_audio.py results/local/log.html results/local/report.html
"""

from __future__ import annotations

import sys
from pathlib import Path

MARKER = "<!-- v2-audio-player -->"

SNIPPET = (
    MARKER
    + r"""
<style>
.v2-player{margin:8px 0;padding:10px 12px;border:1px solid #dee2e6;border-radius:10px;background:#f8f9fa;max-width:680px;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;color:#212529}
.v2-title{font-size:12px;font-weight:600;color:#495057;margin-bottom:6px}
.v2-row{display:flex;align-items:center;gap:10px}
.v2-btn{flex:0 0 auto;min-width:76px;padding:6px 10px;border:1px solid #ced4da;border-radius:6px;background:#fff;color:#212529;font-size:12px;font-weight:600;cursor:pointer}
.v2-btn:hover{background:#e9ecef}
.v2-wave{flex:1 1 auto;height:56px;min-width:140px;cursor:pointer;background:#fff;border:1px solid #e9ecef;border-radius:6px}
.v2-vol{flex:0 0 80px;width:80px;accent-color:#e8590c}
.v2-time{flex:0 0 auto;font-size:11px;color:#495057;font-variant-numeric:tabular-nums;white-space:nowrap}
body[data-theme="dark"] .v2-player{background:#1c2026;border-color:#3a4048;color:#e6edf3}
body[data-theme="dark"] .v2-title,body[data-theme="dark"] .v2-time{color:#aab2bd}
body[data-theme="dark"] .v2-btn{background:#2b3138;border-color:#4a515a;color:#e6edf3}
body[data-theme="dark"] .v2-btn:hover{background:#363d45}
body[data-theme="dark"] .v2-wave{background:#12151a;border-color:#30363d}
</style>
<script>
(function () {
  'use strict';
  var AC = window.AudioContext || window.webkitAudioContext;
  var audioCtx = null;
  function getCtx() {
    if (!audioCtx && AC) audioCtx = new AC();
    return audioCtx;
  }
  function fmt(t) {
    if (!isFinite(t) || t < 0) return '0:00';
    var m = Math.floor(t / 60), s = Math.floor(t % 60);
    return m + ':' + (s < 10 ? '0' : '') + s;
  }
  function drawWave(canvas, buffer, progress) {
    var dpr = window.devicePixelRatio || 1;
    var w = Math.max(140, canvas.clientWidth || 480);
    var h = canvas.clientHeight || 56;
    if (canvas.width !== Math.round(w * dpr) || canvas.height !== Math.round(h * dpr)) {
      canvas.width = Math.round(w * dpr);
      canvas.height = Math.round(h * dpr);
    }
    var g = canvas.getContext('2d');
    g.setTransform(dpr, 0, 0, dpr, 0, 0);
    g.clearRect(0, 0, w, h);
    if (!buffer) return;
    var data = buffer.getChannelData(0);
    var step = Math.max(1, Math.floor(data.length / w));
    var amp = h / 2;
    for (var x = 0; x < w; x++) {
      var min = 1, max = -1;
      var start = x * step, end = Math.min(data.length, start + step);
      for (var i = start; i < end; i++) {
        var v = data[i];
        if (v < min) min = v;
        if (v > max) max = v;
      }
      if (min > max) { min = 0; max = 0; }
      g.fillStyle = (x / w) <= progress ? '#e8590c' : '#adb5bd';
      var y1 = (1 - max) * amp, y2 = (1 - min) * amp;
      g.fillRect(x, y1, 1, Math.max(1, y2 - y1));
    }
  }
  function build(el) {
    var src = el.getAttribute('data-src');
    if (!src || el.getAttribute('data-v2-built')) return;
    el.setAttribute('data-v2-built', '1');
    var label = el.getAttribute('data-label') || 'audio';
    var audio = new Audio(src);
    audio.preload = 'auto';
    var buffer = null;

    var wrap = document.createElement('div'); wrap.className = 'v2-player';
    var title = document.createElement('div'); title.className = 'v2-title'; title.textContent = label;
    var row = document.createElement('div'); row.className = 'v2-row';
    var btn = document.createElement('button'); btn.type = 'button'; btn.className = 'v2-btn'; btn.textContent = '▶ Play';
    var canvas = document.createElement('canvas'); canvas.className = 'v2-wave';
    var vol = document.createElement('input'); vol.type = 'range'; vol.min = '0'; vol.max = '100'; vol.value = '100'; vol.className = 'v2-vol'; vol.title = 'Volume'; vol.setAttribute('aria-label', 'Volume');
    var time = document.createElement('span'); time.className = 'v2-time'; time.textContent = '0:00 / 0:00';
    row.appendChild(btn); row.appendChild(canvas); row.appendChild(vol); row.appendChild(time);
    wrap.appendChild(title); wrap.appendChild(row);
    el.replaceWith(wrap);

    function refresh() {
      var dur = isFinite(audio.duration) && audio.duration > 0 ? audio.duration : (buffer ? buffer.duration : 0);
      time.textContent = fmt(audio.currentTime) + ' / ' + fmt(dur);
      drawWave(canvas, buffer, dur > 0 ? audio.currentTime / dur : 0);
    }
    btn.addEventListener('click', function () {
      if (audio.paused) { audio.play().catch(function () {}); } else { audio.pause(); }
    });
    audio.addEventListener('play', function () { btn.textContent = '⏸ Pause'; });
    audio.addEventListener('pause', function () { btn.textContent = '▶ Play'; });
    audio.addEventListener('ended', function () { btn.textContent = '▶ Play'; audio.currentTime = 0; refresh(); });
    audio.addEventListener('timeupdate', refresh);
    audio.addEventListener('loadedmetadata', refresh);
    vol.addEventListener('input', function () { audio.volume = Math.max(0, Math.min(1, vol.value / 100)); });
    canvas.addEventListener('click', function (ev) {
      var dur = isFinite(audio.duration) && audio.duration > 0 ? audio.duration : (buffer ? buffer.duration : 0);
      if (!dur) return;
      var r = canvas.getBoundingClientRect();
      audio.currentTime = Math.max(0, Math.min(dur, ((ev.clientX - r.left) / r.width) * dur));
      refresh();
    });
    window.addEventListener('resize', refresh);

    if (AC) {
      fetch(src).then(function (r) { return r.arrayBuffer(); })
        .then(function (ab) { return getCtx().decodeAudioData(ab); })
        .then(function (buf) { buffer = buf; refresh(); })
        .catch(function () { refresh(); });
    }
    refresh();
  }
  function init(root) {
    var scope = root || document;
    var els = scope.querySelectorAll('.v2-audio[data-v2-audio]');
    for (var i = 0; i < els.length; i++) build(els[i]);
    if (root && root.matches && root.matches('.v2-audio[data-v2-audio]')) build(root);
  }
  function start() {
    init();
    // Robot's log renders test content lazily (on expand), so watch for new nodes.
    if (window.MutationObserver) {
      var obs = new MutationObserver(function (muts) {
        for (var i = 0; i < muts.length; i++) {
          var added = muts[i].addedNodes;
          for (var j = 0; j < added.length; j++) {
            if (added[j].nodeType === 1) init(added[j]);
          }
        }
      });
      obs.observe(document.body, { childList: true, subtree: true });
    }
  }
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', start);
  } else {
    start();
  }
})();
</script>
"""
)


def inject(path: Path) -> bool:
    if not path.exists():
        return False
    text = path.read_text(encoding="utf-8")
    if MARKER in text:
        return False
    idx = text.rfind("</body>")
    if idx == -1:
        return False
    path.write_text(text[:idx] + SNIPPET + "\n" + text[idx:], encoding="utf-8")
    return True


def main() -> int:
    targets = [Path(p) for p in sys.argv[1:]]
    if not targets:
        print("usage: inject_audio.py <run-dir|log.html|report.html> ...")
        return 2
    files = []
    for t in targets:
        if t.is_dir():
            files += [t / "log.html", t / "report.html"]
        else:
            files.append(t)
    for f in files:
        if inject(f):
            print(f"[inject] {f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
