"""Sound effects for the finish (MOT-184), synthesised locally: no library to download, no credits.

Each kind is a short mono 48 kHz sound built from noise and tones with numpy and scipy (both already used by
the audio analysis). They are meant to sit under the music, not to be foley-perfect: a splash that lands with
the picture, a clink on the glass, a whoosh on a fast move.
"""

from pathlib import Path

import numpy as np
import soundfile as sf
from scipy import signal

SR = 48000


def _env(n: int, attack: float, decay: float) -> np.ndarray:
    t = np.arange(n) / SR
    a = np.clip(t / max(attack, 1e-4), 0, 1)
    return a * np.exp(-np.maximum(t - attack, 0) / max(decay, 1e-4))


def _band(x: np.ndarray, lo: float | None, hi: float | None) -> np.ndarray:
    if lo and hi:
        sos = signal.butter(4, [lo, hi], btype="bandpass", fs=SR, output="sos")
    elif lo:
        sos = signal.butter(4, lo, btype="highpass", fs=SR, output="sos")
    else:
        sos = signal.butter(4, hi, btype="lowpass", fs=SR, output="sos")
    return signal.sosfilt(sos, x)


def _tones(freqs: list[float], dur: float, decay: float, rng) -> np.ndarray:
    n = int(dur * SR)
    t = np.arange(n) / SR
    out = sum(np.sin(2 * np.pi * f * t + rng.uniform(0, 6.28)) / (i + 1) for i, f in enumerate(freqs))
    return out * _env(n, 0.002, decay)


def synth(kind: str, seed: int = 7) -> np.ndarray:
    rng = np.random.default_rng(seed)
    noise = lambda d: rng.standard_normal(int(d * SR))  # noqa: E731
    if kind == "splash":
        body = _band(noise(0.9), 300, 6000) * _env(int(0.9 * SR), 0.004, 0.18)
        drops = np.zeros_like(body)
        for _ in range(9):
            at = int(rng.uniform(0.05, 0.6) * SR)
            d = _tones([rng.uniform(900, 2400)], 0.08, 0.02, rng)
            drops[at:at + len(d)] += d[: len(drops) - at] * 0.5
        x = body + drops
    elif kind == "pour":
        n = int(1.4 * SR)
        gurgle = 1 + 0.5 * np.sin(2 * np.pi * 7 * np.arange(n) / SR)
        x = _band(noise(1.4), 500, 3500) * gurgle * _env(n, 0.08, 1.2)
    elif kind == "clink":
        x = _tones([2093, 3402, 5230, 7040], 1.0, 0.25, rng)
    elif kind == "whoosh":
        n = int(0.8 * SR)
        t = np.arange(n) / n
        x = _band(noise(0.8), 200, 4000) * np.sin(np.pi * t) ** 2
    elif kind == "pop":
        n = int(0.15 * SR)
        t = np.arange(n) / SR
        x = np.sin(2 * np.pi * (420 - 1800 * t) * t) * _env(n, 0.001, 0.03)
    elif kind == "thud":
        x = _tones([58, 87], 0.4, 0.09, rng) + _band(noise(0.4), None, 400) * _env(int(0.4 * SR), 0.001, 0.03)
    elif kind == "chime":
        x = _tones([880, 1320, 1760, 2640], 2.0, 0.6, rng)
    elif kind == "sizzle":
        n = int(1.5 * SR)
        x = _band(noise(1.5), 3000, 12000) * _env(n, 0.05, 1.0) * (0.6 + 0.4 * rng.random(n))
    elif kind == "rumble":
        n = int(2.0 * SR)
        x = _band(noise(2.0), None, 140) * _env(n, 0.3, 1.2)
    elif kind == "wind":
        n = int(2.5 * SR)
        swell = 0.6 + 0.4 * np.sin(2 * np.pi * 0.4 * np.arange(n) / SR)
        x = _band(noise(2.5), 150, 1200) * swell * np.sin(np.pi * np.arange(n) / n)
    else:
        raise ValueError(f"unknown sound '{kind}'")
    peak = float(np.max(np.abs(x))) or 1.0
    return (x / peak * 0.9).astype(np.float32)


def render(kind: str, out: Path) -> Path:
    out.parent.mkdir(parents=True, exist_ok=True)
    sf.write(out, synth(kind), SR, subtype="PCM_16")
    return out


def cues(shots: list[dict], workdir: Path) -> list[tuple[Path, float, float]]:
    """(file, seconds into the cut, gain dB) for every sound placed in the board."""
    import json

    out = []
    for s in shots:
        raw = s.get("sound") or "[]"
        for c in json.loads(raw) if isinstance(raw, str) else raw:
            at = float(s["start"]) + float(c.get("at", 0))
            if at >= float(s["end"]) + 0.01:
                continue  # a cue placed past its own shot is ignored; the report names it
            out.append((render(c["kind"], workdir / f"{c['kind']}.wav"), round(at, 3), float(c.get("gain_db", -6))))
    return out
