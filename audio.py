#!/usr/bin/env python3
"""Synthesize an original ambient crystalline winter soundtrack for Ice Flower."""

from __future__ import annotations

import argparse
import wave
from pathlib import Path

import numpy as np


SR = 44100


def _adsr(n: int, attack: float, decay: float, sustain: float, release: float) -> np.ndarray:
    a = min(n, max(1, int(attack * SR)))
    d = min(n - a, max(1, int(decay * SR)))
    r = min(n - a - d, max(1, int(release * SR)))
    s = max(0, n - a - d - r)
    env = np.concatenate([
        np.linspace(0.0, 1.0, a, endpoint=False),
        np.linspace(1.0, sustain, d, endpoint=False),
        np.full(s, sustain),
        np.linspace(sustain, 0.0, r, endpoint=True),
    ])
    return env[:n]


def _ice_chime(freq: float, dur: float, amp: float, rng: np.random.Generator) -> np.ndarray:
    """Delicate FM glass/ice chime with shimmering upper partials."""
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float64) / SR
    mod_freq = freq * 2.0
    mod = np.sin(2 * np.pi * mod_freq * t) * np.exp(-t * 3.8) * 0.45
    carrier = np.sin(2 * np.pi * freq * t + mod)
    sparkle = 0.28 * np.sin(2 * np.pi * freq * 3.003 * t) * np.exp(-t * 6.0)
    air = 0.12 * np.sin(2 * np.pi * freq * 4.01 * t) * np.exp(-t * 9.0)
    env = np.exp(-t * (1.35 + rng.uniform(-0.15, 0.25))) * np.minimum(1.0, t / 0.012)
    return amp * (carrier + sparkle + air) * env


def _pad_chord(freqs: list[float], dur: float, amp: float) -> tuple[np.ndarray, np.ndarray]:
    """Lush detuned stereo arctic pad."""
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float64) / SR
    left = np.zeros(n, dtype=np.float64)
    right = np.zeros(n, dtype=np.float64)
    env = _adsr(n, attack=1.4, decay=0.8, sustain=0.72, release=1.8)
    for i, f in enumerate(freqs):
        detune = 0.004 * (1 if i % 2 == 0 else -1)
        lfo_l = 0.5 + 0.5 * np.sin(2 * np.pi * (0.14 + i * 0.03) * t)
        lfo_r = 0.5 + 0.5 * np.cos(2 * np.pi * (0.12 + i * 0.03) * t)
        tone_l = (
            np.sin(2 * np.pi * f * (1 - detune) * t)
            + 0.26 * np.sin(2 * np.pi * f * 2.0 * (1 + detune * 0.5) * t) * lfo_l
            + 0.10 * np.sin(2 * np.pi * f * 0.5 * t)
        )
        tone_r = (
            np.sin(2 * np.pi * f * (1 + detune) * t)
            + 0.26 * np.sin(2 * np.pi * f * 2.0 * (1 - detune * 0.5) * t) * lfo_r
            + 0.10 * np.sin(2 * np.pi * f * 0.5 * t)
        )
        pan = 0.35 + 0.3 * (i / max(1, len(freqs) - 1))
        left += tone_l * (1.0 - pan * 0.45)
        right += tone_r * (0.55 + pan * 0.45)
    norm = max(1, len(freqs))
    return amp * (left / norm) * env, amp * (right / norm) * env


def _soft_crack(dur: float, rng: np.random.Generator) -> np.ndarray:
    """Subtle crystalline ice-fracture tick."""
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float64) / SR
    noise = rng.standard_normal(n)
    # Simple high-pass via first difference
    hp = np.diff(noise, prepend=0.0)
    ring = np.sin(2 * np.pi * rng.uniform(2200, 4600) * t) * 0.4
    env = np.exp(-t * rng.uniform(24, 52)) * np.minimum(1.0, t / 0.002)
    return (hp * 0.45 + ring) * env


def _schroeder_reverb(sig: np.ndarray, mix: float = 0.38) -> np.ndarray:
    """Simple multi-tap shimmer tail reverb for cavernous frozen-lake feel."""
    out = sig.copy()
    taps = [
        (0.083, 0.36),
        (0.147, 0.29),
        (0.231, 0.22),
        (0.371, 0.16),
        (0.519, 0.12),
        (0.743, 0.08),
    ]
    n = len(sig)
    wet = np.zeros(n, dtype=np.float64)
    for delay_s, gain in taps:
        d = int(delay_s * SR)
        if d < n:
            wet[d:] += sig[:-d] * gain
    # Gentle low-pass smoothing on the tail
    kernel = np.ones(9, dtype=np.float64) / 9.0
    wet = np.convolve(wet, kernel, mode="same")
    return out * (1.0 - mix * 0.35) + wet * mix


def synthesize(duration: float, out_path: Path, seed: int = 13) -> None:
    rng = np.random.default_rng(seed)
    n = int(duration * SR)
    left = np.zeros(n, dtype=np.float64)
    right = np.zeros(n, dtype=np.float64)
    t_all = np.arange(n, dtype=np.float64) / SR

    # 1. Soft arctic wind bed (band-limited drifting noise)
    raw_wind = rng.standard_normal(n)
    k = np.hanning(321)
    k /= k.sum()
    wind = np.convolve(raw_wind, k, mode="same")
    wind_env = 0.045 * (0.6 + 0.4 * np.sin(2 * np.pi * 0.08 * t_all + 0.4))
    left += wind * wind_env * (0.85 + 0.15 * np.sin(2 * np.pi * 0.11 * t_all))
    right += np.roll(wind, 2400) * wind_env * (0.85 + 0.15 * np.cos(2 * np.pi * 0.11 * t_all))

    # 2. Evolving ambient chord progression synchronized to the 5 visual acts
    # Key: D major 9 / B minor 9 (luminous, wistful, frozen-night feel)
    chords = [
        (0.0, 4.4, [146.83, 220.00, 293.66, 369.99], 0.16),          # D add5 (Awakening)
        (2.8, 5.2, [123.47, 185.00, 293.66, 369.99, 440.00], 0.19),  # Bm7 (Hero bloom)
        (6.1, 5.4, [98.00, 196.00, 246.94, 293.66, 369.99], 0.22),   # Gmaj7 (Lake & aurora)
        (10.0, 4.6, [110.00, 220.00, 261.63, 329.63, 440.00], 0.20), # Am/A sus swirl
        (13.2, 3.6, [146.83, 220.00, 293.66, 329.63], 0.15),         # D add9 (Heal & close)
    ]
    for start, dur, freqs, amp in chords:
        s = int(start * SR)
        if s >= n:
            continue
        cl, cr = _pad_chord(freqs, min(dur, duration - start), amp)
        e = min(n, s + len(cl))
        left[s:e] += cl[: e - s]
        right[s:e] += cr[: e - s]

    # 3. Delicate ice-crack ticks during Act I (0.2s - 2.3s)
    for t_c in [0.18, 0.42, 0.71, 1.05, 1.38, 1.72, 2.15]:
        s = int(t_c * SR)
        if s >= n:
            continue
        tick = _soft_crack(0.16, rng) * 0.10
        e = min(n, s + len(tick))
        pan = rng.uniform(0.25, 0.75)
        left[s:e] += tick[: e - s] * (1.0 - pan)
        right[s:e] += tick[: e - s] * pan

    # 4. Crystalline harp/ice-chime arpeggio across the film
    scale = [587.33, 659.25, 739.99, 880.00, 987.77, 1174.66, 1318.51, 1479.98]
    notes = [
        (0.55, 0, 0.08), (1.15, 2, 0.07), (1.85, 3, 0.09), (2.40, 5, 0.08),
        (3.05, 2, 0.10), (3.55, 3, 0.10), (4.10, 4, 0.09), (4.65, 5, 0.11),
        (5.25, 6, 0.09), (5.80, 7, 0.10),
        (6.40, 4, 0.09), (6.95, 5, 0.10), (7.50, 2, 0.09), (8.05, 6, 0.11),
        (8.60, 7, 0.10), (9.20, 5, 0.09), (9.75, 4, 0.08),
        # Rapid sparkling cascade during snowflake galaxy swirl
        (10.50, 7, 0.09), (10.72, 6, 0.08), (10.95, 5, 0.09), (11.18, 4, 0.08),
        (11.42, 6, 0.09), (11.66, 3, 0.08), (11.92, 5, 0.09), (12.20, 7, 0.10),
        (12.50, 4, 0.08), (12.82, 2, 0.08), (13.18, 3, 0.08),
        # Closing resonant shimmer
        (14.05, 5, 0.10), (14.65, 3, 0.08), (15.20, 0, 0.09),
    ]
    for t_n, idx, amp in notes:
        s = int(t_n * SR)
        if s >= n:
            continue
        chime = _ice_chime(scale[idx], min(2.8, duration - t_n), amp, rng)
        e = min(n, s + len(chime))
        pan = 0.25 + 0.5 * ((idx % 5) / 4.0)
        left[s:e] += chime[: e - s] * (1.0 - pan * 0.6)
        right[s:e] += chime[: e - s] * (0.4 + pan * 0.6)

    # 5. Subtle low sub-swell as the lake awakens (6.0s - 10.5s)
    swell_env = np.exp(-((t_all - 8.2) / 2.2) ** 2)
    sub = np.sin(2 * np.pi * 73.42 * t_all) * 0.11 * swell_env
    left += sub
    right += sub

    # 6. Stereo reverb + smooth master fade-in/out + soft limiter
    left = _schroeder_reverb(left, mix=0.42)
    right = _schroeder_reverb(right, mix=0.42)

    fade_in = int(0.6 * SR)
    fade_out = int(1.3 * SR)
    left[:fade_in] *= np.linspace(0.0, 1.0, fade_in)
    right[:fade_in] *= np.linspace(0.0, 1.0, fade_in)
    left[-fade_out:] *= np.linspace(1.0, 0.0, fade_out)
    right[-fade_out:] *= np.linspace(1.0, 0.0, fade_out)

    stereo = np.stack([left, right], axis=-1)
    stereo = np.tanh(stereo * 1.45) * 0.88
    pcm = np.clip(stereo * 32767.0, -32768, 32767).astype(np.int16)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(out_path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--duration", type=float, default=16.5)
    parser.add_argument("--out", type=Path, default=Path("out/ice_flower_audio.wav"))
    parser.add_argument("--seed", type=int, default=13)
    args = parser.parse_args()
    synthesize(args.duration, args.out, args.seed)
    print(f"Synthesized {args.duration:.2f}s stereo audio -> {args.out}")


if __name__ == "__main__":
    main()
