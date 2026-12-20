# robotframework-chat-v2 — Session Notes & Next Steps

## Manifesto (locked)
1. The system shall produce **fine-tuned models with verified results**.
2. Models under test shall support **text input**; audio/video input is **optional**.

Control plane: **Robot Framework** (fixed). Libraries: Chat, Audio, Voice, Assert.
Listener records to JSONL now, Postgres later.

## Where we left off (this session)
- Audio round-trip **verified end-to-end**: Kokoro TTS (`speak`) → Parakeet STT (`listen`) → WER + latency asserts.
  - Suite: `suites/audio/roundtrip.robot`
  - Verified run: `results/20261220-135720-local-audio/` (log.html + report.html)
  - Current demo audio is short: *"Hello world, this is an audio round trip test."* (~3.5s)
- Measured: TTS ~2.13s (incl. model load) for 3.5s audio; ASR ~0.67s.
- **Audio player** (`scripts/inject_audio.py`) injected into `log.html` + `report.html`:
  play/pause, waveform, volume, seek. Robot 7.5.1 logs are client-side rendered, so it uses a
  MutationObserver + `body[data-theme="dark"]` overrides. Verified in headless Chrome:
  play, seek, volume, waveform all work; dark theme applies.
- Backend facts:
  - TTS: `mlx_audio.tts.utils.load_model("mlx-community/Kokoro-82M-bf16")`;
    `generate(text=..., voice="af_heart", lang_code="a", speed=1.0)` → `.audio` float32 mono @ 24kHz.
  - STT: `mlx_audio.stt.load_model("mlx-community/parakeet-tdt-0.6b-v2")`;
    `generate(path)` → `.text`. ASR normalizes numbers ("two" → "2") — pick literal-transcribing phrases.
  - Torch pinned `torch<2.10` (2.16 broke `misaki[en]` / `curated_transformers`). Do not unpin.

## MVP decisions (locked this session)
- **Content:** weird-al — a deep-sea submarine's log to its mother.
- **Structure:** single continuous ~30s clip. No sections (waste of code).
- **Scope:** waveform + playback ONLY. Drop `Listen`/STT/WER/latency from the demo suite.
- **Suite:** extend `roundtrip.robot` with the text as a `${VARIABLE}`.

## MVP build steps
1. Rewrite `suites/audio/roundtrip.robot`: one `${TRANSCRIPT}` variable with the ~30s
   submarine monologue (~75–85 words, literal wording), single `Speak` call. No Listen/asserts.
2. Run `python scripts/run.py audio --model local-audio`.
3. Verify duration ≈ 30s (log line + player time readout). Adjust text length if off.
4. Confirm waveform + playback render in log.html (headless Chrome check).
5. Commit once green.
