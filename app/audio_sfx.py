"""Zero-cost local sound design helper (NumPy + stdlib wave, 100% original & copyright-safe).

Synthesizes subtle transition whoosh and opening hook pop cues to mix softly under
Kokoro voiceover so Shorts feel edited and alive without external SFX packs.
"""
from __future__ import annotations

import wave
from pathlib import Path
from typing import List

import numpy as np


def _write_wav(path: Path, samples: np.ndarray, sample_rate: int = 24000) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    clipped = np.clip(samples, -1.0, 1.0)
    pcm = (clipped * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm.tobytes())


def generate_sfx_track(
    transition_times: List[float],
    total_duration: float,
    out_path: Path,
    sample_rate: int = 24000,
) -> Path:
    """Builds a subtle mono SFX WAV track with a soft hook pop and gentle transition whooshes."""
    n = max(1, int(round(total_duration * sample_rate)))
    track = np.zeros(n, dtype=np.float32)
    rng = np.random.default_rng(7)

    # 1. Subtle punchy opening cue (t = 0.02s)
    pop_len = int(0.14 * sample_rate)
    if pop_len < n:
        t = np.linspace(0.0, 0.14, pop_len, dtype=np.float32)
        freq = np.linspace(260.0, 75.0, pop_len, dtype=np.float32)
        phase = 2.0 * np.pi * np.cumsum(freq) / sample_rate
        env = np.exp(-t * 26.0)
        pop = 0.22 * np.sin(phase) * env
        start = int(0.02 * sample_rate)
        end = min(n, start + pop_len)
        track[start:end] += pop[: end - start]

    # 2. Gentle filtered-noise whoosh at each beat cut
    wh_len = int(0.24 * sample_rate)
    t_wh = np.linspace(0.0, 1.0, wh_len, dtype=np.float32)
    env_wh = np.sin(np.pi * t_wh) ** 2
    kernel = np.ones(11, dtype=np.float32) / 11.0
    for ts in transition_times:
        start = int(max(0.0, ts - 0.12) * sample_rate)
        if start >= n:
            continue
        noise = rng.normal(0.0, 1.0, size=wh_len).astype(np.float32)
        smooth = np.convolve(noise, kernel, mode="same")
        whoosh = 0.10 * smooth * env_wh
        end = min(n, start + wh_len)
        track[start:end] += whoosh[: end - start]

    _write_wav(out_path, track, sample_rate=sample_rate)
    return out_path
