"""VideoLibrary — video input for multimodal models.

Frames are sampled from a video file with ffmpeg and sent as base64-encoded
JPEG images (OpenAI-style ``image_url`` content parts) to an
OpenAI-compatible ``/chat/completions`` endpoint such as Ollama.

Requirement: ffmpeg must be on PATH (macOS: ``brew install ffmpeg``).
Frames are written under ``artifacts/video/`` which is gitignored.
"""

from __future__ import annotations

import base64
import shutil
import subprocess
import time
from pathlib import Path

import requests
import yaml
from robot.api import logger
from robot.api.deco import keyword, library

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "config" / "models.yaml"
ARTIFACTS = ROOT / "artifacts" / "video"

FFMPEG_MISSING = (
    "ffmpeg not found on PATH — video input requires ffmpeg " "(install on macOS with: brew install ffmpeg)"
)


def _load_config():
    with CONFIG.open() as fh:
        return yaml.safe_load(fh)


def _resolve_model(model: str | None) -> tuple[str, dict, dict]:
    """Return (key, entry, server) for a configured model key, or the first image model."""
    cfg = _load_config()
    if model is not None:
        entry = cfg["models"].get(model)
        if entry is None:
            raise ValueError(f"unknown model '{model}' in config/models.yaml")
        return model, entry, cfg["servers"][entry["server"]]
    for key, entry in cfg["models"].items():
        if "image" in entry.get("modalities", []):
            return key, entry, cfg["servers"][entry["server"]]
    raise ValueError("no multimodal model in config/models.yaml (modalities must include 'image')")


def _require_multimodal(key: str, entry: dict):
    modalities = entry.get("modalities") or []
    if modalities and "image" not in modalities:
        raise ValueError(
            f"model '{key}' is not multimodal per config/models.yaml "
            f"(modalities: {modalities}) — video input needs a model that accepts images"
        )


def _served_models(resp: requests.Response) -> set[str]:
    """Model names from a ``/models`` response: OpenAI-style ``data[].id``,
    also tolerating the Ollama-native ``models[].name`` shape."""
    try:
        payload = resp.json()
    except ValueError:
        return set()
    if not isinstance(payload, dict):
        return set()
    names: set[str] = set()
    for item in payload.get("data") or []:
        if isinstance(item, dict) and isinstance(item.get("id"), str):
            names.add(item["id"])
    for item in payload.get("models") or []:
        if isinstance(item, dict) and isinstance(item.get("name"), str):
            names.add(item["name"])
    return names


def _ffmpeg() -> str:
    exe = shutil.which("ffmpeg")
    if exe is None:
        raise RuntimeError(FFMPEG_MISSING)
    return exe


def _probe_duration(video: Path) -> float | None:
    ffprobe = shutil.which("ffprobe")
    if ffprobe is None:
        return None
    try:
        proc = subprocess.run(
            [ffprobe, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(video)],
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
    except (subprocess.SubprocessError, OSError):
        return None
    try:
        return float(proc.stdout.strip())
    except ValueError:
        return None


def _extract_frames(video: Path, max_frames: int) -> list[Path]:
    """Sample up to max_frames evenly spaced JPEG frames; returns their paths."""
    ffmpeg = _ffmpeg()
    duration = _probe_duration(video)
    if not duration or duration <= 0:
        stamps = [0.0]
    else:
        stamps = [duration * (2 * i + 1) / (2 * max_frames) for i in range(max_frames)]
    outdir = ARTIFACTS / f"frames-{int(time.time() * 1000)}"
    outdir.mkdir(parents=True, exist_ok=True)
    frames = []
    for i, t in enumerate(stamps):
        out = outdir / f"frame-{i:02d}.jpg"
        cmd = [
            ffmpeg,
            "-y",
            "-ss",
            f"{t:.3f}",
            "-i",
            str(video),
            "-frames:v",
            "1",
            "-q:v",
            "3",
            "-vf",
            "scale=min(1280\\,iw):-2",
            str(out),
        ]
        try:
            proc = subprocess.run(cmd, capture_output=True, timeout=120, check=False)
        except (subprocess.SubprocessError, OSError) as exc:
            raise RuntimeError(f"ffmpeg failed on {video.name}: {exc}") from exc
        if proc.returncode != 0 or not out.is_file():
            detail = proc.stderr.decode(errors="replace").strip()[-400:]
            raise RuntimeError(f"ffmpeg failed on {video.name}: {detail}")
        frames.append(out)
    return frames


def _data_uri(path: Path) -> str:
    return "data:image/jpeg;base64," + base64.b64encode(path.read_bytes()).decode("ascii")


@library(scope="GLOBAL", auto_keywords=False)
class VideoLibrary:
    """Send video clips to multimodal models as extracted frames."""

    @keyword("Send Video")
    def send_video(
        self,
        path: str,
        question: str = "Describe this video in one sentence.",
        model: str | None = None,
        max_frames: int = 4,
        temperature: float = 0.0,
        max_tokens: int = 512,
    ) -> str:
        """Sample frames from a video with ffmpeg and ask a multimodal model about them."""
        video = Path(path)
        if not video.is_file():
            raise RuntimeError(f"video file not found: {video}")
        key, entry, server = _resolve_model(model)
        _require_multimodal(key, entry)
        max_frames = max(1, int(max_frames))
        frames = _extract_frames(video, max_frames)
        content = [{"type": "text", "text": question}]
        content += [{"type": "image_url", "image_url": {"url": _data_uri(f)}} for f in frames]
        base_url = server["base_url"].rstrip("/")
        payload = {
            "model": entry["name"],
            "messages": [{"role": "user", "content": content}],
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        logger.info(f"Send Video: {len(frames)} frame(s) from {video.name} to {entry['name']}")
        resp = requests.post(f"{base_url}/chat/completions", json=payload, timeout=300)
        resp.raise_for_status()
        reply = resp.json()["choices"][0]["message"]["content"]
        if reply is None:
            raise RuntimeError(f"model {entry['name']} returned no content for the video")
        return reply

    @keyword("Video Input Ready")
    def video_input_ready(self, model: str | None = None, video: str | None = None) -> bool:
        """True when all video-input prerequisites are met: model, server serving it, ffmpeg, file."""
        try:
            key, entry, server = _resolve_model(model)
            _require_multimodal(key, entry)
        except ValueError as exc:
            logger.info(f"video input not ready: {exc}")
            return False
        base_url = server["base_url"].rstrip("/")
        try:
            resp = requests.get(f"{base_url}/models", timeout=5)
            resp.raise_for_status()
        except requests.RequestException as exc:
            logger.info(f"video input not ready: server at {base_url} unreachable: {exc}")
            return False
        served = _served_models(resp)
        if entry["name"] not in served:
            logger.info(
                f"video input not ready: model {entry['name']} is not served at {base_url} "
                f"(served: {', '.join(sorted(served)) or 'none'})"
            )
            return False
        if shutil.which("ffmpeg") is None:
            logger.info(f"video input not ready: {FFMPEG_MISSING}")
            return False
        if video is not None and not Path(video).is_file():
            logger.info(f"video input not ready: video file not found: {video}")
            return False
        logger.info(f"video input ready: model {entry['name']} at {base_url}, video {video}")
        return True
