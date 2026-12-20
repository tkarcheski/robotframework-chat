"""AudioLibrary — speech-to-text and text-to-speech keywords (mlx-audio, Apple Silicon).

Backends: Kokoro-82M (TTS), Parakeet TDT 0.6B v2 (STT).
"""

from __future__ import annotations

import base64
import html
import time
import wave
from pathlib import Path

import numpy as np
from robot.api import logger
from robot.api.deco import keyword, library

ROOT = Path(__file__).resolve().parent.parent
ARTIFACTS = ROOT / "artifacts" / "audio"

TTS_MODEL = "mlx-community/Kokoro-82M-bf16"
STT_MODEL = "mlx-community/parakeet-tdt-0.6b-v2"

_tts = None
_stt = None


def _load_tts():
    global _tts
    if _tts is None:
        from mlx_audio.tts.utils import load_model

        _tts = load_model(TTS_MODEL)
    return _tts


def _load_stt():
    global _stt
    if _stt is None:
        from mlx_audio.stt import load_model

        _stt = load_model(STT_MODEL)
    return _stt


def _write_wav(path: Path, audio: np.ndarray, sample_rate: int):
    pcm = (np.clip(audio, -1.0, 1.0) * 32767).astype(np.int16)
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sample_rate)
        w.writeframes(pcm.tobytes())


def _player_html(path: Path, label: str, duration: float) -> str:
    data = base64.b64encode(path.read_bytes()).decode("ascii")
    return (
        f'<div class="v2-audio" data-v2-audio="1" '
        f'data-src="data:audio/wav;base64,{data}" '
        f'data-label="{html.escape(label, quote=True)}" '
        f'data-duration="{duration:.2f}"></div>'
    )


@library(scope="GLOBAL")
class AudioLibrary:
    """Listen, speak, generate audio."""

    def __init__(self):
        self.last_audio = None
        self.last_transcript = None
        self.last_duration = None
        self.last_speak_latency = None

    @keyword("Speak")
    def speak(self, text: str, voice: str = "af_heart", lang_code: str = "a", speed: float = 1.0) -> str:
        """Synthesize speech with Kokoro; saves a wav and embeds a player in the log."""
        model = _load_tts()
        t0 = time.perf_counter()
        chunks = []
        sample_rate = 24000
        for result in model.generate(text=text, voice=voice, lang_code=lang_code, speed=speed):
            chunks.append(np.array(result.audio))
            sample_rate = result.sample_rate
        elapsed = time.perf_counter() - t0
        audio = np.concatenate(chunks) if chunks else np.zeros(0, dtype=np.float32)
        path = ARTIFACTS / f"speak-{int(time.time() * 1000)}.wav"
        _write_wav(path, audio, sample_rate)
        duration = len(audio) / sample_rate
        self.last_audio = str(path)
        self.last_duration = duration
        self.last_speak_latency = elapsed
        logger.info(_player_html(path, f"Speak · {text}", duration), html=True)
        logger.info(f"Wrote {path.name}: {duration:.2f}s in {elapsed:.2f}s")
        return str(path)

    @keyword("Listen")
    def listen(self, source: str | None = None) -> str:
        """Transcribe audio with Parakeet; defaults to the last Speak output."""
        src = source or self.last_audio
        if not src:
            raise RuntimeError("no audio to listen to — call 'Speak' first or pass source=")
        model = _load_stt()
        result = model.generate(src)
        text = (getattr(result, "text", None) or str(result)).strip()
        self.last_transcript = text
        logger.info(f"Transcript: {text}")
        return text

    @keyword("Get Last Speak Latency")
    def get_last_speak_latency(self) -> float:
        return float(self.last_speak_latency or 0.0)

    @keyword("Get Last Duration")
    def get_last_duration(self) -> float:
        return float(self.last_duration or 0.0)
