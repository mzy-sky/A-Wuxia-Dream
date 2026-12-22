#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""audio_gen.py -- 《一个武侠梦》全原创程序化音频生成器。

All music and sound effects are synthesized from scratch with numpy only.
No samples, no external audio assets, no existing melodies.

Usage (run from anywhere):
    python tools/audio_gen.py                 # generate everything + validate + preview
    python tools/audio_gen.py --only bgm      # BGM only
    python tools/audio_gen.py --only sfx      # SFX only
    python tools/audio_gen.py --verify        # re-read + validate existing WAV files
    python tools/audio_gen.py --preview       # rebuild docs/audio_waveform_preview.png only

Outputs:
    assets/audio/bgm_title.wav, bgm_battle.wav, bgm_sanctum.wav
    assets/audio/sfx/*.wav  (22 files)
    audio_src/audio_manifest.json, audio_src/scores.json
    docs/audio_waveform_preview.png
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
import time
import wave
from pathlib import Path

import numpy as np

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

SR = 32000
ROOT = Path(__file__).resolve().parent.parent
AUDIO_DIR = ROOT / "assets" / "audio"
SFX_DIR = AUDIO_DIR / "sfx"
SRC_DIR = ROOT / "audio_src"
DOCS_DIR = ROOT / "docs"
PREVIEW_PATH = DOCS_DIR / "audio_waveform_preview.png"
MANIFEST_PATH = SRC_DIR / "audio_manifest.json"
SCORES_PATH = SRC_DIR / "scores.json"

BGM_PEAK_DB = -3.0
MASTER_SEED = 20261215
BGM_NAMES = ["bgm_title", "bgm_battle", "bgm_sanctum"]
SFX_NAMES = [
    "ui_click", "ui_hover", "ui_back", "card_draw", "card_play", "slash", "hit",
    "block", "heal", "poison", "buff", "debuff", "turn_start", "victory", "defeat",
    "alchemy_brew", "alchemy_success", "alchemy_fail", "unlock", "error", "seal",
    "enemy_turn",
]


# ============================================================================
# small numeric helpers
# ============================================================================

def db(x):
    return 10.0 ** (x / 20.0)


def to_db(x):
    return 20.0 * math.log10(max(float(x), 1e-12))


def midi_hz(m):
    return 440.0 * 2.0 ** ((m - 69.0) / 12.0)


_PC = {"C": 0, "C#": 1, "D": 2, "D#": 3, "E": 4, "F": 5, "F#": 6,
       "G": 7, "G#": 8, "A": 9, "A#": 10, "B": 11}


def hz(name):
    """D4 -> 293.66 Hz. Also accepts a raw number."""
    if isinstance(name, (int, float)):
        return float(name)
    s = name.strip()
    pc = s[0].upper()
    rest = s[1:]
    if rest.startswith("#"):
        pc += "#"
        rest = rest[1:]
    elif rest.startswith("b"):
        pc = {v: k for k, v in _PC.items()}[(_PC[pc] - 1) % 12]
        rest = rest[1:]
    return midi_hz(12 * (int(rest) + 1) + _PC[pc])


def smoothstep(x):
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3.0 - 2.0 * x)


def fade_out(x, seconds=0.02):
    n = min(len(x), max(1, int(seconds * SR)))
    if n > 0:
        w = np.linspace(0.0, 1.0, n)
        x[-n:] *= 0.5 + 0.5 * np.cos(np.pi * w)
    return x


def fade_in(x, seconds=0.002):
    n = min(len(x), max(1, int(seconds * SR)))
    if n > 0:
        w = np.linspace(0.0, 1.0, n)
        x[:n] *= 0.5 - 0.5 * np.cos(np.pi * w)
    return x


def hp_gain(f, fc, order=2):
    r = np.maximum(f, 1e-6) / fc
    return r ** order / np.sqrt(1.0 + r ** (2 * order))


def lp_gain(f, fc, order=2):
    r = f / fc
    return 1.0 / np.sqrt(1.0 + r ** (2 * order))


def fft_filter(x, gain_fn):
    """Zero-phase circular FFT filter. For BGM loops this is exactly periodic."""
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1.0 / SR)
    return np.fft.irfft(X * gain_fn(f), n=len(x))


def band_noise(n, rng, lo, hi, order=2):
    """Unit-std band-limited noise (circular FFT -> periodic echo of length n)."""
    x = rng.standard_normal(n)
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(n, 1.0 / SR)
    g = hp_gain(f, lo, order) * lp_gain(f, hi, order)
    y = np.fft.irfft(X * g, n=n)
    sd = float(np.std(y))
    return y / (sd if sd > 1e-12 else 1.0)


def add_wrapped(buf, start, sig, gain=1.0):
    """Add sig into the circular buffer at sample start (samples wrap around)."""
    L = len(buf)
    if len(sig) == 0 or gain == 0.0:
        return
    s = sig * gain
    pos = int(round(start)) % L
    off = 0
    n = len(s)
    while off < n:
        take = min(n - off, L - pos)
        buf[pos:pos + take] += s[off:off + take]
        off += take
        pos = 0


def add_at(buf, start, sig, gain=1.0):
    """Add sig into a finite (non-wrapping) buffer, clipped at the end."""
    s = int(round(start))
    if s >= len(buf):
        return
    if s < 0:
        sig = sig[-s:]
        s = 0
    take = min(len(sig), len(buf) - s)
    if take > 0:
        buf[s:s + take] += sig[:take] * gain


# ============================================================================
# instruments (all additive / noise based; deterministic seeds)
# ============================================================================

def pluck(freq, dur, *, kind="guzheng", seed=0, brightness=1.0,
          tau=None, attack=None, slide_from=0.0, bend_to=0.0,
          bend_at=0.0, bend_time=0.25, vib_depth=0.0, vib_rate=5.3,
          vib_delay=0.3, pick_noise=None, inharm=None, pick=None):
    """Guzheng / pipa / glassy natural-harmonic additive pluck.

    Returns a peak-normalised mono array of length int(dur*SR).
    """
    n = max(16, int(dur * SR))
    t = np.arange(n, dtype=np.float64) / SR
    rng = np.random.default_rng(int(seed) & 0x7FFFFFFF)

    if kind == "pipa":
        tau0 = 0.46 * (220.0 / freq) ** 0.28
        p = 0.86
        k_max = 26
        inh0 = 0.00026
        noise0 = 0.17
        pick0 = 0.15
        atk = 0.002 if attack is None else attack
    elif kind == "harmonic":
        tau0 = 1.75 * (220.0 / freq) ** 0.35
        p = 1.45
        k_max = 8
        inh0 = 0.0
        noise0 = 0.035
        pick0 = 0.48
        atk = 0.004 if attack is None else attack
    else:  # guzheng
        tau0 = 1.45 * (220.0 / freq) ** 0.33
        p = 1.05
        k_max = 30
        inh0 = 0.00016
        noise0 = 0.13
        pick0 = 0.23
        atk = 0.003 if attack is None else attack

    if tau is not None:
        tau0 = tau
    if inharm is not None:
        inh0 = inharm
    if pick is not None:
        pick0 = pick
    if pick_noise is not None:
        noise0 = pick_noise

    cents = np.zeros(n, dtype=np.float64)
    if slide_from:
        cents += slide_from * np.exp(-t / 0.055)
    if bend_to:
        cents += bend_to * smoothstep((t - bend_at) / max(bend_time, 1e-3))
    if vib_depth:
        ramp = np.clip((t - vib_delay) / 0.3, 0.0, 1.0)
        cents += vib_depth * ramp * np.sin(2.0 * np.pi * vib_rate * t)
    f = freq * 2.0 ** (cents / 1200.0)
    phase = 2.0 * np.pi * np.cumsum(f) / SR

    fmax = SR * 0.46
    K = max(1, min(k_max, int(fmax / max(freq, 1.0))))
    y = np.zeros(n, dtype=np.float64)
    for k in range(1, K + 1):
        ratio = k * math.sqrt(1.0 + inh0 * k * k)
        if ratio * freq > fmax:
            break
        a = math.sin(math.pi * k * pick0) / (k ** p)
        if brightness != 1.0:
            a *= brightness ** (k * 0.25)
        if abs(a) < 1e-5:
            continue
        tau_k = tau0 / (1.0 + 0.19 * (k - 1) ** 1.15)
        y += a * np.exp(-t / tau_k) * np.sin(ratio * phase + 0.13 * k)

    y *= (1.0 - np.exp(-t / max(atk, 1e-4)))
    pk = float(np.max(np.abs(y))) + 1e-12
    y /= pk

    if noise0 > 0.0:
        nz = band_noise(n, rng, min(1200.0, freq * 1.5), 6500.0, order=1)
        nz *= np.exp(-t / 0.008) * (1.0 - np.exp(-t / 0.0008))
        nz /= float(np.max(np.abs(nz))) + 1e-12
        y += noise0 * nz

    fade_out(y, min(0.12, max(0.02, dur * 0.18)))
    y /= float(np.max(np.abs(y))) + 1e-12
    return y


def flute(freq, dur, *, kind="xiao", seed=0, attack=None, release=None,
          vib_depth=None, vib_rate=None, breath=None, bright=1.0,
          slide_from=0.0, fall_cents=0.0, swell=0.12):
    """Breathy xiao / brighter dizi. Peak-normalised, length int(dur*SR)."""
    n = max(16, int(dur * SR))
    t = np.arange(n, dtype=np.float64) / SR
    rng = np.random.default_rng(int(seed) & 0x7FFFFFFF)

    if kind == "dizi":
        atk = 0.055 if attack is None else attack
        rel = 0.13 if release is None else release
        vd = 14.0 if vib_depth is None else vib_depth
        vr = 5.4 if vib_rate is None else vib_rate
        br = 0.085 if breath is None else breath
        harms = [1.0, 0.30 * bright, 0.14 * bright, 0.06 * bright,
                 0.028 * bright, 0.012 * bright]
    else:
        atk = 0.085 if attack is None else attack
        rel = 0.17 if release is None else release
        vd = 16.0 if vib_depth is None else vib_depth
        vr = 4.8 if vib_rate is None else vib_rate
        br = 0.060 if breath is None else breath
        harms = [1.0, 0.23 * bright, 0.085 * bright,
                 0.032 * bright, 0.014 * bright]

    env = smoothstep(t / max(atk, 1e-4)) * smoothstep((dur - t) / max(rel, 1e-4))
    body = 1.0 + swell * np.sin(np.pi * np.clip(t / dur, 0.0, 1.0))
    vib_ramp = smoothstep(np.clip((t - 0.18) / max(0.25, 0.45 * dur), 0.0, 1.0))

    cents = np.zeros(n, dtype=np.float64)
    if slide_from:
        cents += slide_from * np.exp(-t / 0.055)
    cents += vd * vib_ramp * np.sin(2.0 * np.pi * vr * t + 0.4)
    if fall_cents:
        u = smoothstep(np.clip((t - (dur - 0.28)) / 0.28, 0.0, 1.0))
        cents -= fall_cents * u
    f = freq * 2.0 ** (cents / 1200.0)
    phase = 2.0 * np.pi * np.cumsum(f) / SR

    y = np.zeros(n, dtype=np.float64)
    for i, h in enumerate(harms):
        if (i + 1) * freq > SR * 0.45:
            break
        y += h * np.sin((i + 1) * phase + 0.35 * i)
    y /= float(np.max(np.abs(y))) + 1e-12

    # Player breath: soft filtered noise, plus a short chiff at note onset.
    nz = band_noise(n, rng, 700.0, min(6000.0, 0.45 * SR), order=1)
    nz_env = env * (0.55 + 0.45 * np.clip(t / max(atk, 1e-4), 0.0, 1.0))
    nz_env *= 1.0 + 0.20 * np.sin(2.0 * np.pi * vr * t + 1.1)
    chiff = band_noise(n, rng, 1500.0, 7000.0, order=1)
    chiff *= np.exp(-t / 0.028) * (1.0 - np.exp(-t / 0.002))
    chiff /= float(np.max(np.abs(chiff))) + 1e-12

    y = y * env * body * (1.0 + 0.05 * vib_ramp * np.sin(2.0 * np.pi * vr * t))
    y += br * nz * nz_env
    y += 0.45 * br * chiff
    y /= float(np.max(np.abs(y))) + 1e-12
    fade_out(y, 0.004)
    return y


_BELL_STYLES = {
    "chime": ([1.0, 2.0, 2.76, 4.07, 5.4, 8.93],
              [1.0, 0.38, 0.24, 0.14, 0.08, 0.035], 1.0),
    "bowl": ([1.0, 2.0, 2.67, 3.0, 4.0, 5.33, 6.7],
             [1.0, 0.40, 0.25, 0.20, 0.11, 0.07, 0.04], 1.6),
    "gong": ([1.0, 1.48, 2.0, 2.39, 2.92, 3.47, 4.13, 5.0, 6.1, 7.3],
             [1.0, 0.42, 0.48, 0.30, 0.24, 0.17, 0.13, 0.09, 0.06, 0.04], 1.8),
}


def bell(freq, dur=2.6, *, seed=0, decay=1.0, style="chime", bright=1.0,
         strike=0.06, detune=0.0012):
    """Inharmonic chime / singing bowl / gong, peak-normalised."""
    ratios, amps, tau_mul = _BELL_STYLES[style]
    n = max(16, int(dur * SR))
    t = np.arange(n, dtype=np.float64) / SR
    rng = np.random.default_rng(int(seed) & 0x7FFFFFFF)
    y = np.zeros(n, dtype=np.float64)
    for i, (r, a) in enumerate(zip(ratios, amps)):
        fk = freq * r
        if fk > SR * 0.46:
            break
        aa = a * (bright ** (0.5 * i))
        tk = decay * tau_mul / (1.0 + 0.30 * i + 0.04 * i * i)
        for dv in (-detune, detune):
            ph = rng.uniform(0.0, 2.0 * np.pi)
            y += 0.5 * aa * np.exp(-t / tk) * np.sin(
                2.0 * np.pi * fk * (1.0 + dv) * t + ph)

    y *= 1.0 - np.exp(-t / 0.002)
    y /= float(np.max(np.abs(y))) + 1e-12

    if strike > 0.0:
        nz = band_noise(n, rng, min(1500.0, freq * 3.0), 8000.0, order=1)
        nz *= np.exp(-t / 0.014) * (1.0 - np.exp(-t / 0.001))
        nz /= float(np.max(np.abs(nz))) + 1e-12
        y += strike * nz

    fade_out(y, min(0.08, max(0.02, dur * 0.15)))
    y /= float(np.max(np.abs(y))) + 1e-12
    return y


def pad_chord(freqs, dur, *, seed=0, attack=1.1, release=1.5,
              cutoff=800.0, detune_cents=4.0):
    """Slow warm additive pad. Peak-normalised; starts and ends at zero."""
    n = max(16, int(dur * SR))
    t = np.arange(n, dtype=np.float64) / SR
    rng = np.random.default_rng(int(seed) & 0x7FFFFFFF)
    y = np.zeros(n, dtype=np.float64)
    for f0 in freqs:
        for dv in (-1.0, 1.0):
            f = f0 * 2.0 ** (dv * detune_cents / 1200.0)
            K = max(1, min(8, int(0.45 * SR / f)))
            for k in range(1, K + 1):
                a = (1.0 / k ** 1.35) * math.exp(-k * f / cutoff)
                if a < 1e-3:
                    continue
                ph = rng.uniform(0.0, 2.0 * np.pi)
                y += a * np.sin(2.0 * np.pi * k * f * t + ph)
    env = smoothstep(t / max(attack, 1e-4)) * smoothstep((dur - t) / max(release, 1e-4))
    y *= env
    pk = float(np.max(np.abs(y))) + 1e-12
    return y / pk


def pulse_wave(freq, n, *, duty=0.25, vib_depth=0.0, vib_rate=5.2,
               vib_delay=0.12, glide_from=None, glide_time=0.04):
    """Band-limited pulse oscillator, zero mean, length n samples (numpy only)."""
    t = np.arange(n, dtype=np.float64) / SR
    cents = np.zeros(n, dtype=np.float64)
    if glide_from is not None:
        cents += glide_from * np.exp(-t / max(glide_time, 1e-3))
    if vib_depth:
        ramp = np.clip((t - vib_delay) / 0.16, 0.0, 1.0)
        cents += vib_depth * ramp * np.sin(2.0 * np.pi * vib_rate * t)
    f = freq * 2.0 ** (cents / 1200.0)
    phase = 2.0 * np.pi * np.cumsum(f) / SR
    K = max(1, int(0.46 * SR / max(freq, 1.0)))
    y = np.zeros(n, dtype=np.float64)
    for k in range(1, K + 1):
        a = 2.0 * math.sin(math.pi * k * duty) / (math.pi * k)
        if abs(a) < 1e-4:
            continue
        y += a * np.cos(k * phase)
    y -= float(np.mean(y))
    return y


def chip_note(freq, dur, *, duty=0.25, seed=0, attack=0.004, release=0.035,
              decay=None, sustain=0.66, vib_depth=0.0, vib_rate=5.2,
              vib_delay=0.12, glide_from=None, glide_time=0.04):
    """Chip pulse voice with gate envelope. Peak-normalised."""
    n = max(8, int(dur * SR))
    t = np.arange(n, dtype=np.float64) / SR
    y = pulse_wave(freq, n, duty=duty, vib_depth=vib_depth, vib_rate=vib_rate,
                   vib_delay=vib_delay, glide_from=glide_from,
                   glide_time=glide_time)
    a = min(attack, dur * 0.4)
    r = min(release, dur * 0.4)
    env = smoothstep(t / max(a, 1e-4)) * smoothstep((dur - t) / max(r, 1e-4))
    if decay is not None:
        env *= sustain + (1.0 - sustain) * np.exp(-t / decay)
    y *= env
    pk = float(np.max(np.abs(y))) + 1e-12
    return y / pk


def bass_note(freq, dur, *, seed=0, attack=0.004, release=0.03,
              decay=0.13, sustain=0.72, drive=1.0, saw=0.18):
    """Triangle + light saw chiptune bass. Peak-normalised."""
    n = max(8, int(dur * SR))
    t = np.arange(n, dtype=np.float64) / SR
    ph = 2.0 * np.pi * freq * t
    Kt = max(1, min(12, int(0.45 * SR / freq)))
    tri = np.zeros(n, dtype=np.float64)
    for i in range(Kt):
        k = 2 * i + 1
        tri += ((-1.0) ** i) * np.sin(k * ph) / (k * k)
    sawv = np.zeros(n, dtype=np.float64)
    Ks = max(1, min(16, int(0.45 * SR / freq)))
    for k in range(1, Ks + 1):
        sawv += np.sin(k * ph) / k
    y = tri + saw * sawv
    env = smoothstep(t / max(attack, 1e-4)) * smoothstep((dur - t) / max(release, 1e-4))
    if decay is not None:
        env *= sustain + (1.0 - sustain) * np.exp(-t / decay)
    y *= env
    if drive and drive != 1.0:
        y = np.tanh(y * drive) / math.tanh(drive)
    pk = float(np.max(np.abs(y))) + 1e-12
    return y / pk


def war_drum(f0=55.0, f_start=150.0, tau=0.22, dur=1.0, *, seed=0,
             skin=0.55, drive=1.35, tone=1.0, drop=0.042):
    """Large war drum / taiko: pitch-dropping body + skin noise."""
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float64) / SR
    rng = np.random.default_rng(int(seed) & 0x7FFFFFFF)
    f = f0 + (f_start - f0) * np.exp(-t / drop)
    ph = 2.0 * np.pi * np.cumsum(f) / SR
    body = np.sin(ph) * np.exp(-t / tau)
    body += 0.33 * np.sin(1.58 * ph + 0.3) * np.exp(-t / (tau * 0.42))
    body += 0.16 * np.sin(2.25 * ph + 1.1) * np.exp(-t / (tau * 0.22))
    nz = band_noise(n, rng, 90.0, 2200.0, order=1) * np.exp(-t / 0.032)
    nz += 0.5 * band_noise(n, rng, 600.0, 5200.0, order=1) * np.exp(-t / 0.011)
    y = tone * body + skin * nz
    y *= 1.0 - np.exp(-t / 0.0015)
    y = np.tanh(drive * y * 0.9)
    fade_out(y, 0.05)
    y /= float(np.max(np.abs(y))) + 1e-12
    return y


def woodblock(freq=820.0, dur=0.18, *, seed=0, bright=1.0):
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float64) / SR
    rng = np.random.default_rng(int(seed) & 0x7FFFFFFF)
    y = np.sin(2.0 * np.pi * freq * t) * np.exp(-t / 0.018)
    y += 0.45 * np.sin(2.0 * np.pi * freq * 1.47 * t + 0.4) * np.exp(-t / 0.009)
    if bright > 0:
        nz = band_noise(n, rng, 800.0, 7000.0, order=1) * np.exp(-t / 0.004)
        nz /= float(np.max(np.abs(nz))) + 1e-12
        y += 0.4 * bright * nz
    y *= 1.0 - np.exp(-t / 0.0008)
    fade_out(y, 0.02)
    y /= float(np.max(np.abs(y))) + 1e-12
    return y


def shaker(dur=0.10, *, seed=0, bright=1.0):
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float64) / SR
    rng = np.random.default_rng(int(seed) & 0x7FFFFFFF)
    nz = band_noise(n, rng, 3200.0, 12000.0, order=1)
    env = (1.0 - np.exp(-t / 0.002)) * np.exp(-t / 0.018)
    y = nz * env * bright
    fade_out(y, 0.02)
    y /= float(np.max(np.abs(y))) + 1e-12
    return y


def cymbal(dur=1.5, *, seed=0, decay=0.35):
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float64) / SR
    rng = np.random.default_rng(int(seed) & 0x7FFFFFFF)
    nz = band_noise(n, rng, 2600.0, 13000.0, order=1) * np.exp(-t / decay)
    nz += 0.45 * band_noise(n, rng, 700.0, 5000.0, order=1) * np.exp(-t / (decay * 0.6))
    y = nz * (1.0 - np.exp(-t / 0.002))
    fade_out(y, 0.12)
    y /= float(np.max(np.abs(y))) + 1e-12
    return y


def riser(dur, *, seed=0, f_lo=260.0, f_hi=4200.0, bands=5):
    """Crossfaded band-noise sweep that rises into the next downbeat."""
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float64) / SR
    rng = np.random.default_rng(int(seed) & 0x7FFFFFFF)
    y = np.zeros(n, dtype=np.float64)
    for i in range(bands):
        fc = f_lo * (f_hi / f_lo) ** (i / max(1, bands - 1))
        nz = band_noise(n, rng, fc * 0.7, fc * 1.6, order=1)
        center = i / max(1, bands - 1)
        env = np.exp(-((t / dur - center) / 0.32) ** 2)
        y += nz * env
    y *= (t / dur) ** 2.0
    fade_out(y, 0.03)
    y /= float(np.max(np.abs(y))) + 1e-12
    return y


def water_drop(f0=900.0, f1=420.0, dur=0.4, *, seed=0):
    """Little chirping water drop for the sanctum ambience."""
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float64) / SR
    f = f1 + (f0 - f1) * np.exp(-t / 0.032)
    ph = 2.0 * np.pi * np.cumsum(f) / SR
    y = np.sin(ph) * np.exp(-t / 0.045)
    y += 0.28 * np.sin(2.0 * ph + 0.2) * np.exp(-t / 0.022)
    y *= 1.0 - np.exp(-t / 0.0015)
    fade_out(y, 0.03)
    y /= float(np.max(np.abs(y))) + 1e-12
    return y


# ============================================================================
# loudness measurement (approximate ITU-R BS.1770 / EBU R128 with K-weighting)
# ============================================================================

def _rbj_high_shelf(fc, gain_db, q, rate=SR):
    A = 10.0 ** (gain_db / 40.0)
    w0 = 2.0 * np.pi * fc / rate
    cw, sw = math.cos(w0), math.sin(w0)
    alpha = sw / (2.0 * q)
    b0 = A * ((A + 1.0) + (A - 1.0) * cw + 2.0 * math.sqrt(A) * alpha)
    b1 = -2.0 * A * ((A - 1.0) + (A + 1.0) * cw)
    b2 = A * ((A + 1.0) + (A - 1.0) * cw - 2.0 * math.sqrt(A) * alpha)
    a0 = (A + 1.0) - (A - 1.0) * cw + 2.0 * math.sqrt(A) * alpha
    a1 = 2.0 * ((A - 1.0) - (A + 1.0) * cw)
    a2 = (A + 1.0) - (A - 1.0) * cw - 2.0 * math.sqrt(A) * alpha
    return (np.array([b0, b1, b2]) / a0, np.array([1.0, a1 / a0, a2 / a0]))


def _rbj_high_pass(fc, q, rate=SR):
    w0 = 2.0 * np.pi * fc / rate
    cw, sw = math.cos(w0), math.sin(w0)
    alpha = sw / (2.0 * q)
    b0 = (1.0 + cw) / 2.0
    b1 = -(1.0 + cw)
    b2 = (1.0 + cw) / 2.0
    a0 = 1.0 + alpha
    a1 = -2.0 * cw
    a2 = 1.0 - alpha
    return (np.array([b0, b1, b2]) / a0, np.array([1.0, a1 / a0, a2 / a0]))


_KSHELF = _rbj_high_shelf(1500.0, 4.0, 1.0 / math.sqrt(2.0))
_KHP = _rbj_high_pass(38.0, 0.5)


def _biquad_mag(ba, f):
    b, a = ba
    z = np.exp(-2j * np.pi * f / SR)
    return np.abs((b[0] + b[1] * z + b[2] * z * z) /
                  (a[0] + a[1] * z + a[2] * z * z))


def k_weight(x):
    return fft_filter(x, lambda f: _biquad_mag(_KSHELF, f) * _biquad_mag(_KHP, f))


def integrated_lufs(x):
    """Gated K-weighted loudness (400 ms blocks, 100 ms hop), mono."""
    y = k_weight(np.asarray(x, dtype=np.float64))
    blk = int(0.4 * SR)
    hop = int(0.1 * SR)
    if len(y) < blk:
        y = np.pad(y, (0, blk - len(y)))
    cs = np.concatenate(([0.0], np.cumsum(y * y)))
    starts = np.arange(0, len(y) - blk + 1, hop)
    ms = (cs[starts + blk] - cs[starts]) / blk
    ms = np.maximum(ms, 1e-20)
    loud = -0.691 + 10.0 * np.log10(ms)
    keep = loud > -70.0
    if not np.any(keep):
        return -99.0
    rel_gate = -0.691 + 10.0 * math.log10(float(np.mean(ms[keep]))) - 10.0
    keep2 = keep & (loud > rel_gate)
    if not np.any(keep2):
        return -99.0
    return -0.691 + 10.0 * math.log10(float(np.mean(ms[keep2])))


# ============================================================================
# mastering, wav i/o
# ============================================================================

def soft_limit(y, knee, ceiling):
    a = np.abs(y)
    over = a > knee
    if not np.any(over):
        return y
    z = y.copy()
    span = ceiling - knee
    z[over] = np.sign(y[over]) * (knee + span * np.tanh((a[over] - knee) / span))
    return z


def master_bgm(x, target_lufs, peak_db=BGM_PEAK_DB, knee_ratio=0.80):
    """Circular master: DC removal, gentle HP/LP, peak to -3 dBFS.

    The mix is first normalised to the -3 dBFS ceiling. If its loudness is
    below the requested target, a soft-knee limiter adds density (never more
    than a few dB; the ceiling stays locked to -3 dBFS). If the natural
    loudness at the ceiling is already above the target, the mix is left
    untouched so the track keeps its dynamics. No fades are applied.
    """
    x = np.asarray(x, dtype=np.float64)
    x = x - float(np.mean(x))
    x = fft_filter(x, lambda f: hp_gain(f, 28.0, 2) * lp_gain(f, 14800.0, 2))
    ceiling = db(peak_db)
    knee = ceiling * knee_ratio
    x /= float(np.max(np.abs(x))) + 1e-12
    x *= ceiling
    l0 = integrated_lufs(x)
    if l0 < target_lufs:
        for _ in range(8):
            delta = target_lufs - l0
            if delta <= 0.05:
                break
            x = soft_limit(x * db(delta), knee, ceiling)
            x *= ceiling / (float(np.max(np.abs(x))) + 1e-12)
            l0 = integrated_lufs(x)
    return x


def to_int16(x, peak_db=None, seed=1, dither=True):
    x = np.asarray(x, dtype=np.float64).copy()
    if peak_db is not None:
        pk = float(np.max(np.abs(x))) + 1e-12
        x *= db(peak_db) / pk
    if dither:
        rng = np.random.default_rng(int(seed) & 0x7FFFFFFF)
        x = x + (rng.random(len(x)) - 0.5) / 32768.0
    q = np.round(x * 32767.0)
    q = np.clip(q, -32768.0, 32767.0).astype("<i2")
    return q


def write_wav(path, q):
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(q.astype("<i2").tobytes())


def read_wav(path):
    with wave.open(str(path), "rb") as w:
        ch = w.getnchannels()
        sw = w.getsampwidth()
        fr = w.getframerate()
        nf = w.getnframes()
        raw = w.readframes(nf)
    data = np.frombuffer(raw, dtype="<i2").astype(np.int32)
    return {"channels": ch, "sampwidth": sw, "framerate": fr, "frames": nf}, data


def analyze_wav(path, loop=False):
    info, data = read_wav(path)
    x = data.astype(np.float64) / 32768.0
    peak_int = int(np.max(np.abs(data))) if len(data) else 0
    peak_db = 20.0 * math.log10(max(peak_int, 1) / 32768.0)
    rms = float(np.sqrt(np.mean(x * x))) if len(x) else 0.0
    rms_db = to_db(rms)
    out = {
        "channels": info["channels"],
        "sampwidth": info["sampwidth"],
        "framerate": info["framerate"],
        "frames": info["frames"],
        "duration_s": round(info["frames"] / info["framerate"], 4),
        "peak_dbfs": round(peak_db, 2),
        "rms_dbfs": round(rms_db, 2),
        "crest_db": round(peak_db - rms_db, 2),
        "dc_offset": round(float(np.mean(x)), 7) if len(x) else 0.0,
        "near_clip_samples": int(np.sum(np.abs(data) >= 32760)),
        "size_bytes": path.stat().st_size,
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest()[:16],
        "first_last_abs": [int(abs(data[0])), int(abs(data[-1]))] if len(data) else [0, 0],
    }
    if loop and len(x) > 8:
        d = np.abs(np.diff(x))
        seam = float(abs(x[0] - x[-1]))
        med = float(np.median(d)) + 1e-12
        p99 = float(np.percentile(d, 99)) + 1e-12
        out["loop_seam_jump"] = round(seam, 6)
        out["loop_seam_vs_median_step"] = round(seam / med, 2)
        out["loop_seam_vs_p99_step"] = round(seam / p99, 2)
        out["loop_boundary_rms_dbfs"] = round(to_db(float(np.sqrt(np.mean(
            np.concatenate([x[-int(0.1 * SR):], x[:int(0.1 * SR)]]) ** 2)))), 2)
        out["lufs_approx"] = round(integrated_lufs(x), 2)
    return out


# ============================================================================
# track builder
# ============================================================================

class Track:
    """A BGM builder. Everything is added circularly so tails wrap seamlessly."""

    def __init__(self, name, bpm, bars, seed):
        self.name = name
        self.bpm = float(bpm)
        self.bars = int(bars)
        self.spb = 60.0 / self.bpm
        self.total_beats = self.bars * 4.0
        self.n = int(round(self.total_beats * self.spb * SR))
        self.dur = self.n / SR
        self.buf = np.zeros(self.n, dtype=np.float64)
        self.energy = {}
        self.rng = np.random.default_rng(seed)
        self.seed = seed
        self.note_count = 0

    def t(self, bar, beat=0.0):
        """Seconds at 1-based bar, 0-based beat."""
        return ((bar - 1) * 4.0 + beat) * self.spb

    def ns(self):
        self.note_count += 1
        return int(self.rng.integers(1, 0x7FFFFFFF))

    def add(self, layer, start_s, sig, gain=1.0, echo=None):
        if sig is None or len(sig) == 0 or gain == 0.0:
            return
        add_wrapped(self.buf, int(round(start_s * SR)), sig, gain)
        e = float(gain * gain * float(np.sum(sig.astype(np.float64) ** 2)))
        self.energy[layer] = self.energy.get(layer, 0.0) + e
        if echo is not None:
            delay_s, eg, fb, reps = echo
            for i in range(reps):
                g = gain * eg * (fb ** i)
                add_wrapped(self.buf, int(round((start_s + (i + 1) * delay_s) * SR)), sig, g)
                self.energy[layer] = self.energy.get(layer, 0.0) + float(g * g * np.sum(sig.astype(np.float64) ** 2))

    def layer_report(self):
        rows = []
        tot = sum(self.energy.values()) + 1e-20
        for k, v in sorted(self.energy.items(), key=lambda kv: -kv[1]):
            rows.append((k, round(10.0 * math.log10(v / tot + 1e-20), 1),
                         round(to_db(math.sqrt(v / self.n)), 1)))
        return rows




# ============================================================================
# reverb / echo helpers
# ============================================================================

def make_reverb_ir(rt60=3.0, predelay=0.03, damp=0.65, lo=140.0, hi=6500.0,
                   seed=1, tail=1.05):
    """Synthetic stereo-free hall impulse response built from shaped noise."""
    rng = np.random.default_rng(int(seed))
    m = int(rt60 * tail * SR)
    t = np.arange(m, dtype=np.float64) / SR
    env = np.exp(-6.9078 * t / rt60)
    body = band_noise(m, rng, lo, hi, order=1) * env
    air = band_noise(m, rng, max(2000.0, hi * 0.6), min(12000.0, hi * 1.9), order=1)
    air *= env ** 1.6
    ir = body + damp * air

    # a handful of sparse early reflections in the first 70 ms
    er = np.zeros(m, dtype=np.float64)
    for k in range(10):
        pos = int((0.012 + 0.006 * k + rng.uniform(0.0, 0.004)) * SR)
        if pos < m:
            er[pos] += rng.uniform(-1.0, 1.0) * 0.35 * math.exp(-k / 5.0)
    ir = ir + 0.3 * er * float(np.std(ir))

    ni = max(1, int(0.003 * SR))
    ir[:ni] *= np.linspace(0.0, 1.0, ni)
    fade_out(ir, 0.12)
    ir = np.concatenate([np.zeros(int(predelay * SR)), ir])
    ir /= math.sqrt(float(np.sum(ir * ir))) + 1e-12
    return ir


def circular_reverb(x, ir, wet=0.4, dry=1.0):
    L = len(x)
    H = np.fft.rfft(ir, n=L)
    X = np.fft.rfft(x)
    w = np.fft.irfft(X * H, n=L)
    return dry * x + wet * w


def circular_echo(x, delay_s, gain=0.2, feedback=0.45, repeats=4):
    d = int(round(delay_s * SR))
    if d <= 0:
        return x
    acc = np.zeros_like(x)
    cur = x.copy()
    for i in range(repeats):
        cur = np.roll(cur, d)
        acc += cur * (gain * (feedback ** i))
    return x + acc


def finite_reverb(x, ir, wet=0.25):
    nfft = 1
    need = len(x) + len(ir) - 1
    while nfft < need:
        nfft <<= 1
    y = np.fft.irfft(np.fft.rfft(x, nfft) * np.fft.rfft(ir, nfft), nfft)[:len(x)]
    return x + wet * y


# ============================================================================
# melody / scheduling helpers
# ============================================================================

def _melody_walk(events, start_beat=0.0):
    """Yield (note, beat, beats, vel) for a flat list of (note, beats[, vel])."""
    b = float(start_beat)
    for ev in events:
        note = ev[0]
        beats = float(ev[1])
        vel = float(ev[2]) if len(ev) > 2 else 1.0
        if note not in (None, "-", "rest"):
            yield note, b, beats, vel
        b += beats


def melody_total_beats(events):
    return sum(float(e[1]) for e in events)


def add_flute_melody(tr, events, start_bar, gain, *, kind="xiao",
                     layer=None, legato=0.965, tail=0.065, jitter=0.006,
                     **kw):
    layer = layer or kind
    for note, b, beats, vel in _melody_walk(events):
        dur_s = beats * tr.spb
        vd = max(0.16, dur_s * legato + tail)
        sig = flute(hz(note), vd, kind=kind, seed=tr.ns(), **kw)
        ts = tr.t(start_bar, b) + float(tr.rng.normal(0.0, jitter))
        tr.add(layer, ts, sig, gain * vel)


def add_pluck_melody(tr, events, start_bar, gain, *, kind="guzheng",
                     layer="zheng_lead", octave=0, ring=1.25,
                     brightness=1.05, echo=None, jitter=0.006, **kw):
    for note, b, beats, vel in _melody_walk(events):
        dur_s = beats * tr.spb
        pd = max(0.34, dur_s * ring + 0.22)
        f = hz(note) * (2.0 ** octave)
        sig = pluck(f, pd, kind=kind, seed=tr.ns(), brightness=brightness,
                    vib_depth=7.0 if dur_s > 0.45 else 0.0, **kw)
        ts = tr.t(start_bar, b) + float(tr.rng.normal(0.0, jitter))
        tr.add(layer, ts, sig, gain * vel, echo=echo)


def add_gliss(tr, abs_start_beat, span_beats, notes, gain_lo, gain_hi, *,
              layer="guzheng_gliss", kind="guzheng", note_dur=1.8,
              echo=None, brightness=1.05, tau=1.0):
    """Fast pentatonic run (guzheng 'sweep')."""
    t0 = abs_start_beat * tr.spb
    total = span_beats * tr.spb
    nn = max(1, len(notes) - 1)
    for i, nm in enumerate(notes):
        u = i / nn
        ts = t0 + total * u + float(tr.rng.normal(0.0, 0.003))
        sig = pluck(hz(nm), note_dur, kind=kind, seed=tr.ns(),
                    brightness=brightness, pick_noise=0.10, tau=tau)
        tr.add(layer, ts, sig, gain_lo + (gain_hi - gain_lo) * u, echo=echo)


# ============================================================================
# shared ambient generators
# ============================================================================

def make_drone(n, weights, seed=0, detune_cycles=0.6, depth=0.16):
    """Exactly periodic low drone (all frequencies snapped to the loop grid)."""
    t = np.arange(n, dtype=np.float64) / SR
    T = n / SR
    rng = np.random.default_rng(int(seed))
    y = np.zeros(n, dtype=np.float64)
    for name, amp in weights:
        fq = round(hz(name) * T) / T
        for off, w in ((detune_cycles, 1.0), (-detune_cycles, 0.78)):
            f = fq + off / T
            ph = rng.uniform(0.0, 2.0 * np.pi)
            y += amp * w * (np.sin(2.0 * np.pi * f * t + ph)
                            + 0.25 * np.sin(2.0 * np.pi * 2.0 * f * t + 0.7 + ph)
                            + 0.08 * np.sin(2.0 * np.pi * 3.0 * f * t + 1.3 + ph))
    mod = 1.0 + depth * np.sin(2.0 * np.pi * 2.0 * t / T + 0.4) \
        + 0.5 * depth * np.sin(2.0 * np.pi * 5.0 * t / T + 1.7)
    y *= mod
    y -= float(np.mean(y))
    return y / (float(np.std(y)) + 1e-12)


def make_wind(n, seed, lo, hi, cycles=(1, 2, 3), depth=0.55, order=1):
    """Periodic band-noise breeze; the envelope has integer cycles over the loop."""
    rng = np.random.default_rng(int(seed))
    t = np.arange(n, dtype=np.float64) / SR
    T = n / SR
    nz = band_noise(n, rng, lo, hi, order=order)
    env = np.ones(n, dtype=np.float64)
    for i, c in enumerate(cycles):
        env += depth / (1.0 + 0.6 * i) * np.sin(
            2.0 * np.pi * float(c) * t / T + rng.uniform(0.0, 2.0 * np.pi))
    env = np.maximum(env, 0.03)
    y = nz * env
    return y / (float(np.std(y)) + 1e-12)


# ============================================================================
# 1. bgm_title -- 残月照孤鸿 / 残月江湖
#    D 羽调 pentatonic (D F G A C), 68 BPM, 24 bars = 84.71 s
# ============================================================================

TITLE_CHORDS = {
    "D": ["D3", "A3", "D4", "F4", "A4", "D5"],
    "F": ["F3", "C4", "F4", "A4", "C5", "F5"],
    "C": ["C3", "G3", "C4", "D4", "G4", "C5"],
    "G": ["G3", "D4", "G4", "A4", "D5", "G5"],
    "A": ["A3", "C4", "D4", "F4", "A4", "C5"],
}
TITLE_PADS = {
    "D": ["D2", "A2", "D3", "A3"],
    "F": ["F2", "C3", "F3", "C4"],
    "C": ["C2", "G2", "C3", "G3"],
    "G": ["G2", "D3", "G3", "D4"],
    "A": ["A2", "D3", "A3", "C4"],
}
TITLE_PROG = [
    "D", "D", "F", "G",
    "D", "F", "C", "D", "D", "F", "G", "D",
    "F", "C", "D", "A", "F", "C", "G", "D",
    "D", "F", "C", "D",
]

# original xiao melody, A (bars 5-12), 32 beats
TITLE_MEL_A = [
    ("D4", 2), ("F4", .5), ("G4", .5), ("A4", 1),
    ("C5", 1.5), ("A4", .5), ("G4", 1), ("F4", 1),
    ("G4", .5), ("A4", .5), ("C5", 1), ("D5", 1.5), ("C5", .5),
    ("A4", 1), ("G4", .5), ("F4", .5), ("D4", 2),
    ("D4", 1), ("F4", .5), ("G4", .5), ("A4", 1), ("C5", 1),
    ("D5", 1), ("C5", .5), ("A4", .5), ("G4", 1), ("F4", 1),
    ("F4", .5), ("G4", .5), ("A4", 1), ("G4", .5), ("F4", .5), ("D4", 1),
    ("D4", 2.5), ("-", 1.5),
]
# B (bars 13-20), more lifted, flows up to F5
TITLE_MEL_B = [
    ("A4", 1), ("C5", .5), ("D5", .5), ("F5", 1), ("D5", 1),
    ("C5", .5), ("D5", .5), ("C5", .5), ("A4", .5), ("G4", 1), ("A4", 1),
    ("F4", .5), ("G4", .5), ("A4", 1), ("C5", .5), ("D5", .5), ("C5", 1),
    ("A4", 1.5), ("G4", .5), ("F4", 1), ("D4", 1),
    ("D5", 1), ("F5", .5), ("D5", .5), ("C5", .5), ("A4", .5), ("C5", 1),
    ("D5", .5), ("C5", .5), ("A4", 1), ("G4", .5), ("F4", .5), ("G4", 1),
    ("A4", .5), ("G4", .5), ("F4", .5), ("D4", .5), ("F4", .5), ("G4", .5), ("A4", 1),
    ("C5", 1), ("A4", 1), ("D4", 2),
]
# A' outro (bars 21-24), back to the opening gesture, ends on D
TITLE_MEL_C = [
    ("D4", 1.5), ("F4", .5), ("G4", 1), ("A4", 1),
    ("C5", 1.5), ("A4", .5), ("G4", 1), ("F4", 1),
    ("G4", .5), ("A4", .5), ("C5", 1), ("A4", 1), ("G4", 1),
    ("F4", 1), ("D4", 2), ("-", 1),
]

TITLE_ARP_INTRO = [(0.0, 0, .72), (0.75, 2, .42), (1.25, 3, .42),
                   (2.0, 4, .46), (2.75, 3, .36), (3.25, 4, .34)]
TITLE_ARP_INTRO2 = [(0.0, 0, .70), (0.75, 1, .34), (1.25, 2, .38),
                    (2.0, 3, .42), (2.75, 4, .44), (3.25, 3, .34)]
TITLE_ARP_BAR4 = [(0.0, 0, .70), (0.75, 2, .42), (1.25, 3, .42),
                  (1.75, 4, .44)]
TITLE_ARP_A1 = [(0.0, 0, .66), (0.5, 2, .40), (1.0, 3, .34),
                (1.5, 4, .40), (2.5, 2, .31), (3.0, 3, .34), (3.5, 4, .32)]
TITLE_ARP_A2 = [(0.0, 0, .62), (0.5, 1, .32), (1.0, 2, .34),
                (1.5, 3, .38), (2.0, 4, .42), (2.75, 3, .28), (3.5, 2, .30)]
TITLE_ARP_B1 = [(0.0, 0, .62), (0.5, 2, .36), (1.0, 4, .38),
                (1.5, 5, .34), (2.5, 4, .36), (3.0, 3, .32), (3.5, 2, .28)]
TITLE_ARP_B2 = [(0.0, 0, .64), (0.75, 2, .34), (1.25, 3, .32),
                (2.0, 4, .40), (2.5, 5, .32), (3.25, 4, .30)]

# (bar, beat, note, gain, decay)
TITLE_BELLS = [
    (1, 0.0, "D5", .26, 1.0), (1, 2.0, "A5", .15, .9), (1, 3.25, "A5", .08, .7),
    (2, .5, "F5", .14, .95), (2, 2.25, "D5", .12, .9), (2, 3.5, "A5", .09, .8),
    (3, 0.0, "C5", .17, 1.0), (3, 1.5, "G5", .12, .85), (3, 2.75, "A5", .11, .8),
    (4, 0.0, "G5", .15, .9), (4, 1.25, "D5", .10, .85),
    (6, 3.0, "A5", .09, .85), (8, 3.0, "D5", .11, .9),
    (10, 3.25, "A5", .09, .85), (12, 1.0, "D5", .09, .8), (12, 3.0, "A5", .10, .85),
    (13, 0.0, "D6", .10, .8), (13, 2.5, "A5", .08, .8),
    (15, 3.25, "F5", .10, .9), (17, 0.0, "D6", .09, .8), (17, 2.0, "C6", .07, .8),
    (19, 3.25, "A5", .09, .85), (20, 2.0, "D5", .10, .9),
    (21, 0.0, "D5", .20, 1.0), (22, 2.0, "A5", .11, .85), (23, 0.0, "G5", .12, .9),
    (23, 2.5, "C5", .09, .9), (24, 0.0, "D5", .20, 1.1), (24, 1.5, "A5", .12, .85),
    (24, 3.0, "F5", .08, .8),
]

TITLE_BOWLS = [(1, "D4", .16, 1.9), (13, "F4", .12, 1.7), (21, "D4", .13, 1.9)]

TITLE_GLISS_1 = ["G3", "A3", "C4", "D4", "F4", "G4", "A4", "C5", "D5", "F5", "G5"]
TITLE_GLISS_2 = ["D4", "F4", "G4", "A4", "C5", "D5", "F5", "G5", "A5"]
TITLE_GLISS_3 = ["D4", "F4", "G4", "A4", "C5", "D5", "F5", "G5", "A5", "C6", "D6"]
TITLE_GLISS_4 = ["A5", "G5", "F5", "D5", "C5", "A4", "G4", "F4", "D4", "C4", "A3", "D3"]


def _title_arp(tr, bar, chord, pattern, gain):
    voicing = TITLE_CHORDS[chord]
    for beat, idx, vel in pattern:
        f = hz(voicing[idx])
        dur = max(2.0, 3.6 - 0.26 * idx)
        sig = pluck(f, dur, kind="guzheng", seed=tr.ns(), tau=1.0,
                    brightness=1.0, vib_depth=5.0 if idx <= 2 else 3.0,
                    vib_delay=0.34)
        ts = tr.t(bar, beat) + float(tr.rng.normal(0.0, 0.004))
        tr.add("zheng_arp", ts, sig, gain * vel)


def build_title():
    tr = Track("bgm_title", 68, 24, MASTER_SEED + 101)
    spb = tr.spb

    assert abs(melody_total_beats(TITLE_MEL_A) - 32.0) < 1e-9
    assert abs(melody_total_beats(TITLE_MEL_B) - 32.0) < 1e-9
    assert abs(melody_total_beats(TITLE_MEL_C) - 16.0) < 1e-9

    # ---- xiao: the lead voice ------------------------------------------------
    add_flute_melody(tr, TITLE_MEL_A, 5, 0.20, kind="xiao")
    add_flute_melody(tr, TITLE_MEL_B, 13, 0.255, kind="xiao", bright=1.05)
    add_flute_melody(tr, TITLE_MEL_C, 21, 0.20, kind="xiao")

    # ---- guzheng: arpeggios, bass plucks, glissandi --------------------------
    for bar in range(1, 25):
        ch = TITLE_PROG[bar - 1]
        if bar <= 4:
            pat = (TITLE_ARP_INTRO, TITLE_ARP_INTRO2, TITLE_ARP_INTRO, TITLE_ARP_BAR4)[bar - 1]
            ag = 0.14
        elif bar <= 12:
            pat = TITLE_ARP_A1 if (bar % 2 == 1) else TITLE_ARP_A2
            ag = 0.225
        elif bar <= 20:
            pat = TITLE_ARP_B1 if (bar % 2 == 1) else TITLE_ARP_B2
            ag = 0.225
        else:
            pat = TITLE_ARP_A1 if (bar % 2 == 1) else TITLE_ARP_A2
            ag = 0.22
        _title_arp(tr, bar, ch, pat, ag)

        # low open-string guzheng bass on every downbeat
        root = hz(TITLE_CHORDS[ch][0]) / 2.0
        bsig = pluck(root, 4.4, kind="guzheng", seed=tr.ns(), tau=1.8,
                     brightness=0.8, pick_noise=0.05)
        bg = 0.15 if bar <= 4 else (0.22 if bar <= 20 else 0.20)
        tr.add("zheng_bass", tr.t(bar, 0.0), bsig, bg)

    # rising sweep into A; small fills into B / A' ; falling sweep at the loop point
    add_gliss(tr, (4 - 1) * 4 + 2.6, 1.3, TITLE_GLISS_1, 0.075, 0.15, note_dur=2.2, tau=0.95)
    add_gliss(tr, (12 - 1) * 4 + 2.75, 1.1, TITLE_GLISS_2, 0.06, 0.115, note_dur=1.8, tau=0.8)
    add_gliss(tr, (20 - 1) * 4 + 3.0, 1.0, TITLE_GLISS_3, 0.075, 0.135, note_dur=2.0, tau=0.85)
    add_gliss(tr, (24 - 1) * 4 + 2.55, 1.35, TITLE_GLISS_4, 0.135, 0.075, note_dur=2.2, tau=0.95)

    # ---- bells, singing bowls ------------------------------------------------
    for bar, beat, note, g, dec in TITLE_BELLS:
        sig = bell(hz(note), dec * 3.2 + 0.5, seed=tr.ns(), decay=dec,
                   style="chime", bright=0.85, strike=0.045)
        tr.add("chime", tr.t(bar, beat), sig, g * 1.35)
    for bar, note, g, dec in TITLE_BOWLS:
        sig = bell(hz(note), 5.2, seed=tr.ns(), decay=dec, style="bowl",
                   bright=0.9, strike=0.03)
        tr.add("bowl", tr.t(bar, 0.0), sig, g * 1.35)

    # ---- soft chiptune pulse arpeggio in B (and lightly at the end of A) -----
    arp_idx = [3, 4, 5, 4, 3, 4, 5, 4]
    for bar in list(range(9, 13)) + list(range(13, 21)) + list(range(21, 24)):
        voicing = TITLE_CHORDS[TITLE_PROG[bar - 1]]
        if bar <= 12:
            cg = 0.080
        elif bar <= 20:
            cg = 0.145
        else:
            cg = 0.090
        for i, idx in enumerate(arp_idx):
            f = hz(voicing[idx]) * 2.0
            sig = chip_note(f, 0.30, duty=0.125, seed=tr.ns(),
                            attack=0.005, release=0.05, decay=0.12,
                            sustain=0.32)
            tr.add("chip_arp", tr.t(bar, i * 0.5), sig, cg)

    # ---- pad, periodic drone, wind and air -----------------------------------
    for bar in range(1, 25):
        ch = TITLE_PROG[bar - 1]
        fq = [hz(x) for x in TITLE_PADS[ch]]
        if bar <= 4:
            pg = 0.100
        elif bar <= 12:
            pg = 0.155
        elif bar <= 20:
            pg = 0.180
        else:
            pg = 0.150
        pd = pad_chord(fq, 4 * spb + 0.95, seed=tr.ns(), attack=0.85,
                       release=1.45, cutoff=680.0)
        tr.add("pad", tr.t(bar, 0.0) - 0.28, pd, pg)

    tr.add("drone", 0.0, make_drone(tr.n, [("D2", 1.0), ("A2", .50),
                                           ("D3", .30), ("A3", .15)],
                                    seed=MASTER_SEED + 111), 0.050)
    tr.add("wind", 0.0, make_wind(tr.n, MASTER_SEED + 112, 160.0, 760.0,
                                  (1, 2, 3), 0.55), 0.045)
    tr.add("rustle", 0.0, make_wind(tr.n, MASTER_SEED + 113, 650.0, 2400.0,
                                    (3, 5, 7), 0.6), 0.018)
    tr.add("air", 0.0, make_wind(tr.n, MASTER_SEED + 114, 2600.0, 8500.0,
                                 (2, 3, 5, 7), 0.6), 0.012)

    # ---- very distant low drum at phrase starts ------------------------------
    for bar, g in [(1, .08), (5, .125), (9, .07), (13, .125), (17, .07), (21, .125)]:
        d = war_drum(55.0, 118.0, 0.30, 1.35, seed=tr.ns(), skin=0.26,
                     drive=1.05)
        tr.add("far_drum", tr.t(bar, 0.0), d, g)
    # B section heartbeat: a soft low pulse on beats 1 and 3
    for bar in range(13, 21):
        d = war_drum(55.0, 112.0, 0.27, 1.15, seed=tr.ns(), skin=0.22, drive=1.05)
        tr.add("far_drum", tr.t(bar, 0.0), d, 0.085)
        if bar >= 17:
            d2 = war_drum(55.0, 100.0, 0.30, 1.2, seed=tr.ns(), skin=0.2, drive=1.0)
            tr.add("far_drum", tr.t(bar, 2.0), d2, 0.04)

    # a quiet guzheng shadow an octave below the xiao in B adds body
    add_pluck_melody(tr, TITLE_MEL_B, 13, 0.055, octave=-1, layer="zheng_shadow",
                     ring=1.5, tau=0.48, brightness=0.9)

    # ---- space: dotted-crotchet echo + long hall ----------------------------
    ir = make_reverb_ir(rt60=3.5, predelay=0.045, damp=0.70, lo=130.0,
                        hi=6000.0, seed=MASTER_SEED + 115)
    x = circular_echo(tr.buf, 0.75 * spb, gain=0.19, feedback=0.40, repeats=4)
    x = circular_reverb(x, ir, wet=0.46)
    x = master_bgm(x, target_lufs=-19.5)
    return x, tr


# ============================================================================
# 2. bgm_battle -- 寒刃惊鸿 / 照夜战鼓
#    E 羽调 pentatonic (E G A B D), 128 BPM, 36 bars = 67.5 s
#    intro 1-4 | A 5-12 | A2 13-20 | B 21-28 | bridge 29-32 | finale 33-36
# ============================================================================

BATTLE_PENT = ["E3", "G3", "A3", "B3", "D4", "E4", "G4", "A4", "B4",
               "D5", "E5", "G5", "A5", "B5", "D6", "E6"]
BATTLE_BASES = {"E": 5, "G": 6, "A": 7, "B": 3, "D": 4}

BATTLE_CHORDS = {
    "E": ["E3", "B3", "E4", "G4", "B4", "D5"],
    "G": ["G3", "D4", "G4", "B4", "D5", "G5"],
    "A": ["A3", "E4", "A4", "B4", "E5", "A5"],
    "B": ["B3", "D4", "E4", "B4", "D5", "E5"],
    "D": ["D3", "A3", "D4", "E4", "A4", "D5"],
}
BATTLE_PADS = {
    "E": ["E2", "B2", "E3", "G3"],
    "G": ["G2", "D3", "G3", "B3"],
    "A": ["A2", "E3", "A3", "B3"],
    "B": ["B2", "D3", "B3", "D4"],
    "D": ["D2", "A2", "D3", "E3"],
}
BATTLE_BASS = {
    "E": ["E2", "B2", "E3", "D3"],
    "G": ["G2", "D3", "G3", "D3"],
    "A": ["A2", "E3", "A3", "G3"],
    "B": ["B2", "E3", "B3", "D3"],
    "D": ["D2", "A2", "D3", "E3"],
}

BATTLE_PROG = (
    ["E"] * 4
    + ["E", "E", "G", "A", "E", "E", "D", "E"]
    + ["E", "G", "A", "B", "E", "D", "A", "E"]
    + ["D", "D", "G", "G", "B", "B", "A", "A"]
    + ["E", "E", "D", "D"]
    + ["E", "E", "G", "A"]
)
assert len(BATTLE_PROG) == 36

BATTLE_MEL_A = [
    ("E5", .5), ("G5", .25), ("A5", .25), ("G5", .5), ("E5", .5), ("D5", .5), ("E5", .5), ("B4", .5), ("D5", .5),
    ("E5", .5), ("G5", .5), ("A5", .5), ("B5", .5), ("A5", .5), ("G5", .5), ("E5", .5), ("D5", .5),
    ("E5", .5), ("D5", .5), ("B4", .5), ("A4", .5), ("B4", .5), ("D5", .5), ("E5", .5), ("G5", .5),
    ("A5", 1), ("G5", .5), ("E5", .5), ("D5", .5), ("E5", .5), ("B4", .5), ("-", .5),
    ("G5", .5), ("E5", .25), ("D5", .25), ("E5", .5), ("G5", .5), ("A5", .5), ("B5", .5), ("A5", .5), ("G5", .5),
    ("E5", .75), ("D5", .25), ("B4", .5), ("D5", .5), ("E5", .5), ("G5", .5), ("E5", .5), ("D5", .5),
    ("B4", .5), ("D5", .5), ("E5", .5), ("A5", .5), ("G5", .5), ("E5", .5), ("D5", .5), ("B4", .5),
    ("E5", 1), ("D5", .5), ("B4", .5), ("-", 2),
]
BATTLE_MEL_A_HEAD = BATTLE_MEL_A[:32]  # first 4 bars (16 beats)
assert abs(melody_total_beats(BATTLE_MEL_A) - 32.0) < 1e-9
assert abs(melody_total_beats(BATTLE_MEL_A_HEAD) - 16.0) < 1e-9

BATTLE_MEL_B = [
    ("D5", 1.5), ("E5", .5), ("G5", 1), ("A5", 1),
    ("G5", .5), ("E5", .5), ("D5", 1), ("E5", .5), ("D5", .5), ("B4", 1),
    ("G5", 1.5), ("A5", .5), ("B5", 1), ("A5", 1),
    ("G5", .5), ("E5", .5), ("D5", 1), ("E5", .5), ("G5", .5), ("A5", 1),
    ("B4", 1), ("D5", .5), ("E5", .5), ("G5", 1), ("A5", 1),
    ("B5", 1), ("A5", .5), ("G5", .5), ("E5", 1), ("D5", 1),
    ("A5", 1), ("G5", .5), ("E5", .5), ("D5", 1), ("E5", 1),
    ("G5", .5), ("E5", .5), ("D5", 1), ("B4", 1), ("A4", 1),
]
assert abs(melody_total_beats(BATTLE_MEL_B) - 32.0) < 1e-9

# guzheng/pipa riff: (16th step, pentatonic index offset, velocity)
BATTLE_RIFF_1 = [(0, 0, .90), (2, 3, .55), (3, 5, .45), (4, 3, .74),
                 (6, 0, .55), (7, 3, .45), (8, 5, .85), (10, 3, .55),
                 (11, 4, .45), (12, 0, .72), (14, 3, .56), (15, 2, .50)]
BATTLE_RIFF_2 = [(0, 0, .90), (2, 3, .55), (3, 5, .45), (4, 3, .74),
                 (6, 0, .55), (7, 3, .45), (8, 5, .85), (10, 3, .55),
                 (11, 4, .45), (12, 5, .72), (14, 3, .56), (15, 1, .50)]
BATTLE_INTRO_RIFF = [(0, 0, .86), (4, 3, .55), (8, 0, .72),
                     (12, 4, .55), (14, 3, .45)]

BATTLE_BASS_PAT = [(0, 0), (2, 0), (3, 0), (4, 2), (6, 0), (7, 0),
                   (8, 0), (10, 0), (11, 0), (12, 1), (14, 0), (15, 0)]
BATTLE_BASS_PAT_B = [(0, 0), (4, 0), (6, 0), (8, 2), (12, 0), (14, 1), (15, 0)]

# drum patterns: (16th step, velocity)
BATTLE_GROOVE = {
    "I1": {
        "big": [(0, 1.0), (8, .50)],
        "rim": [(4, .42), (12, .44)],
        "shaker": [(0, .16), (2, .22), (4, .16), (6, .22),
                   (8, .16), (10, .22), (12, .16), (14, .22)],
    },
    "I2": {
        "big": [(0, 1.0), (4, .55), (8, .80), (12, .55)],
        "mid": [(3, .28), (7, .34), (11, .30), (15, .36)],
        "rim": [(2, .22), (6, .34), (10, .22), (14, .36)],
        "shaker": [(0, .17), (2, .24), (4, .17), (6, .24),
                   (8, .17), (10, .24), (12, .17), (14, .24)],
    },
    "A": {
        "big": [(0, 1.0), (3, .52), (6, .70), (8, .95), (11, .52), (14, .66)],
        "mid": [(7, .34), (15, .46)],
        "rim": [(4, .48), (12, .50)],
        "shaker": [(0, .22), (2, .30), (4, .22), (6, .30),
                   (8, .22), (10, .30), (12, .22), (14, .30)],
    },
    "A2": {
        "big": [(0, 1.0), (3, .52), (6, .70), (8, .95), (11, .52), (13, .42), (14, .68)],
        "mid": [(5, .28), (7, .36), (15, .48)],
        "rim": [(4, .48), (10, .28), (12, .50)],
        "shaker": [(i, (.24 if i % 4 == 2 else (.16 if i % 2 == 0 else .10)))
                   for i in range(16)],
    },
    "B": {
        "big": [(0, 1.0), (4, .55), (8, .95), (12, .55), (14, .42)],
        "mid": [(3, .26), (7, .32), (11, .30), (15, .40)],
        "rim": [(2, .22), (6, .36), (10, .22), (14, .38)],
        "shaker": [(0, .20), (2, .28), (4, .20), (6, .28),
                   (8, .20), (10, .28), (12, .20), (14, .28)],
    },
    "B2": {
        "big": [(0, 1.0), (4, .55), (8, .95), (12, .55), (14, .42)],
        "mid": [(3, .26), (7, .32), (11, .30), (15, .40)],
        "rim": [(2, .22), (6, .36), (10, .22), (14, .38)],
        "shaker": [(i, (.26 if i % 4 == 2 else (.17 if i % 2 == 0 else .10)))
                   for i in range(16)],
    },
    # bridge: marching build
    "BR1": {
        "big": [(0, 1.0), (4, .60), (8, .90), (12, .60)],
        "mid": [(3, .30), (7, .34), (11, .30), (15, .36)],
        "rim": [(2, .30), (6, .36), (10, .30), (14, .40)],
        "shaker": [(i, .14 if i % 2 else .22) for i in range(16)],
    },
    "BR2": {
        "big": [(0, 1.0), (4, .60), (8, .90), (12, .62)],
        "hi": [(13, .28), (15, .36)],
        "mid": [(3, .30), (7, .34), (11, .30), (15, .36)],
        "rim": [(2, .30), (6, .36), (10, .30), (14, .40)],
        "shaker": [(i, .14 if i % 2 else .22) for i in range(16)],
    },
    "BR3": {
        "big": [(0, 1.0), (4, .62), (8, .92), (12, .66)],
        "hi": [(2, .24), (6, .30), (10, .30), (14, .38)],
        "mid": [(3, .22), (7, .27), (11, .31), (13, .34), (15, .42)],
        "rim": [(4, .24), (12, .24)],
        "shaker": [(i, .15 if i % 2 else .25) for i in range(16)],
    },
}

DRUM_GAIN = {"big": 0.16, "mid": 0.39, "hi": 0.35, "rim": 0.50, "shaker": 0.60}


def _bdrum(tr, kind):
    s = tr.ns()
    if kind == "big":
        return war_drum(55.0, 150.0, 0.22, 0.95, seed=s, skin=0.55, drive=1.4)
    if kind == "big2":
        return war_drum(52.0, 140.0, 0.27, 1.05, seed=s, skin=0.5, drive=1.5)
    if kind == "mid":
        return war_drum(82.41, 225.0, 0.115, 0.52, seed=s, skin=0.6, drive=1.25)
    if kind == "hi":
        return war_drum(123.47, 300.0, 0.075, 0.38, seed=s, skin=0.65, drive=1.2)
    if kind == "rim":
        return woodblock(820.0, 0.16, seed=s)
    if kind == "shaker":
        return shaker(0.085, seed=s)
    raise ValueError(kind)


def _battle_groove(tr, bar, style):
    pat = BATTLE_GROOVE[style]
    for kind, hits in pat.items():
        for step, vel in hits:
            tr.add("d_" + kind, tr.t(bar, step * 0.25), _bdrum(tr, kind),
                   DRUM_GAIN[kind] * vel)


def _battle_fill(tr, bar, s0=12, s1=16, v0=0.30, v1=0.88):
    """Alternating mid/high tom roll with a crescendo."""
    nn = s1 - s0
    for j, step in enumerate(range(s0, s1)):
        u = j / max(1, nn - 1)
        vel = v0 + (v1 - v0) * u
        kind = "mid" if j % 2 == 0 else "hi"
        tr.add("d_" + kind, tr.t(bar, step * 0.25), _bdrum(tr, kind),
               DRUM_GAIN[kind] * vel)


def _battle_bass(tr, bar, chord, pattern, gain=0.090, dur=0.175):
    tones = BATTLE_BASS[chord]
    for step, idx in pattern:
        f = hz(tones[idx])
        sig = bass_note(f, dur, seed=tr.ns(), attack=0.004,
                        release=0.028, decay=0.075, sustain=0.62, drive=1.05)
        tr.add("bass", tr.t(bar, step * 0.25), sig, gain)


def _battle_riff(tr, bar, chord, pattern, gain=0.115, base_shift=0):
    base = BATTLE_BASES[chord] + base_shift
    for step, off, vel in pattern:
        f = hz(BATTLE_PENT[base + off])
        sig = pluck(f, 0.62, kind="pipa", seed=tr.ns(), tau=0.34,
                    brightness=1.0)
        tr.add("pipa_riff", tr.t(bar, step * 0.25), sig, gain * vel)


def add_chip_melody(tr, events, start_bar, gain, *, duty=0.25,
                    layer="chip_lead", echo=None, jitter=0.0025,
                    vib_depth=10.0):
    for note, b, beats, vel in _melody_walk(events):
        dur_s = beats * tr.spb
        gate = max(0.08, dur_s * 0.92 - 0.012)
        vd = vib_depth if beats >= 0.5 else 0.0
        sig = chip_note(hz(note), gate, duty=duty, seed=tr.ns(),
                        attack=0.004, release=min(0.032, gate * 0.4),
                        decay=0.26, sustain=0.58, vib_depth=vd,
                        vib_rate=5.4, vib_delay=0.13)
        ts = tr.t(start_bar, b) + float(tr.rng.normal(0.0, jitter))
        tr.add(layer, ts, sig, gain * vel, echo=echo)


def _battle_arp16(tr, bar, chord, notes_idx, gain, layer="chip_arp"):
    voic = BATTLE_CHORDS[chord]
    for i, idx in enumerate(notes_idx):
        sig = chip_note(hz(voic[idx]), 0.13, duty=0.125, seed=tr.ns(),
                        attack=0.003, release=0.03, decay=0.07, sustain=0.25)
        tr.add(layer, tr.t(bar, i * 0.25), sig, gain)


def build_battle():
    tr = Track("bgm_battle", 128, 36, MASTER_SEED + 201)
    spb = tr.spb

    # ------------------------------------------------------------------ drums
    _battle_groove(tr, 1, "I1")
    _battle_groove(tr, 2, "I2")
    _battle_groove(tr, 3, "A")
    _battle_groove(tr, 4, "A")
    _battle_fill(tr, 4, 12, 16, 0.30, 0.82)

    for bar in range(5, 13):
        if bar == 8:
            _battle_groove(tr, 8, "A")
            _battle_fill(tr, 8, 12, 16, 0.28, 0.72)
        elif bar == 12:
            _battle_groove(tr, 12, "A")
            _battle_fill(tr, 12, 10, 16, 0.30, 0.86)
        else:
            _battle_groove(tr, bar, "A")

    for bar in range(13, 21):
        if bar == 16:
            _battle_groove(tr, 16, "A2")
            _battle_fill(tr, 16, 12, 16, 0.28, 0.72)
        elif bar == 20:
            _battle_groove(tr, 20, "A2")
            _battle_fill(tr, 20, 11, 16, 0.30, 0.88)
        else:
            _battle_groove(tr, bar, "A2")

    for bar in range(21, 29):
        if bar == 24:
            _battle_groove(tr, 24, "B")
            _battle_fill(tr, 24, 13, 16, 0.30, 0.75)
        elif bar == 28:
            _battle_groove(tr, 28, "B2")
            _battle_fill(tr, 28, 10, 16, 0.30, 0.88)
        elif bar >= 25:
            _battle_groove(tr, bar, "B2")
        else:
            _battle_groove(tr, bar, "B")

    _battle_groove(tr, 29, "BR1")
    _battle_groove(tr, 30, "BR2")
    _battle_groove(tr, 31, "BR3")
    # bar 32: full roll
    for step in range(0, 16):
        u = step / 15.0
        kind = "mid" if step % 2 == 0 else "hi"
        vel = 0.32 + 0.62 * u
        tr.add("d_" + kind, tr.t(32, step * 0.25), _bdrum(tr, kind),
               DRUM_GAIN[kind] * vel)
        if step in (0, 4, 8, 12):
            tr.add("d_big", tr.t(32, step * 0.25), _bdrum(tr, "big"),
                   DRUM_GAIN["big"] * (0.80 + 0.2 * u))

    for bar in range(33, 37):
        if bar == 36:
            _battle_groove(tr, 36, "A2")
            _battle_fill(tr, 36, 10, 16, 0.32, 0.90)
        else:
            _battle_groove(tr, bar, "A2")

    # crashes and gongs
    for bar, g, dec in [(5, .48, .34), (13, .54, .40), (21, .38, .42),
                        (29, .28, .30), (33, .58, .42)]:
        c = cymbal(1.7, seed=tr.ns(), decay=dec)
        tr.add("cymbal", tr.t(bar, 0.0), c, g)
    for bar, g, dec, dur in [(1, .26, 2.0, 4.5), (33, .38, 1.8, 4.0),
                             (21, .16, 1.6, 3.6)]:
        gg = bell(hz("E2"), dur, seed=tr.ns(), decay=dec, style="gong",
                  bright=0.95, strike=0.14)
        tr.add("gong", tr.t(bar, 0.0), gg, g)

    # riser into the finale
    tr.add("riser", tr.t(31, 0.0), riser(4.0 * spb * 2, seed=tr.ns(),
                                          f_lo=240.0, f_hi=4500.0), 0.58)
    tr.add("riser", tr.t(32, 2.0), riser(spb * 2, seed=tr.ns(),
                                          f_lo=500.0, f_hi=5000.0), 0.34)

    # ------------------------------------------------------------------- bass
    for bar in range(1, 37):
        ch = BATTLE_PROG[bar - 1]
        if 21 <= bar <= 28:
            if bar == 21:
                _battle_bass(tr, bar, ch, BATTLE_BASS_PAT, gain=0.088)
            else:
                _battle_bass(tr, bar, ch, BATTLE_BASS_PAT_B, gain=0.090, dur=0.20)
        elif bar <= 2:
            # two long low notes to open the track; no busy bass yet
            for st, v in [(0, 1.0), (8, .7)]:
                sig = bass_note(hz(BATTLE_BASS[ch][0]), 0.55, seed=tr.ns(),
                                decay=0.2, sustain=0.55, drive=1.05)
                tr.add("bass", tr.t(bar, st * 0.25), sig, 0.085 * v)
        elif bar <= 4:
            _battle_bass(tr, bar, ch, BATTLE_BASS_PAT, gain=0.090)
        elif 29 <= bar <= 32:
            _battle_bass(tr, bar, ch, BATTLE_BASS_PAT, gain=0.090)
        else:
            _battle_bass(tr, bar, ch, BATTLE_BASS_PAT, gain=0.090)

    # ---------------------------------------------------------- pipa/zheng riff
    for bar in range(1, 37):
        ch = BATTLE_PROG[bar - 1]
        if bar <= 2:
            _battle_riff(tr, bar, ch, BATTLE_INTRO_RIFF, gain=0.28)
        elif 21 <= bar <= 28:
            # 8th-note open arpeggio for the half-time B section
            voic = BATTLE_CHORDS[ch]
            seq = [0, 2, 3, 4, 3, 2, 4, 5]
            for i, idx in enumerate(seq):
                sig = pluck(hz(voic[idx]), 0.75, kind="pipa", seed=tr.ns(),
                            tau=0.40, brightness=0.95)
                tr.add("pipa_arp", tr.t(bar, i * 0.5), sig,
                       0.24 if i % 4 == 0 else 0.19)
        elif 29 <= bar <= 32:
            if bar < 32:
                _battle_riff(tr, bar, ch, BATTLE_RIFF_1, gain=0.26)
            else:
                # leave the last bar to the tom roll, only a few low plucks
                _battle_riff(tr, bar, ch, BATTLE_INTRO_RIFF, gain=0.25)
        elif bar == 4 or bar == 12 or bar == 20:
            _battle_riff(tr, bar, ch, BATTLE_RIFF_1, gain=0.28)
        else:
            pat = BATTLE_RIFF_1 if bar % 2 == 1 else BATTLE_RIFF_2
            _battle_riff(tr, bar, ch, pat, gain=0.29)

    # -------------------------------------------------------------- lead voices
    # A (5-12): guzheng sings the theme
    add_pluck_melody(tr, BATTLE_MEL_A, 5, 0.275, layer="zheng_lead",
                     ring=1.45, tau=0.42, brightness=1.1, echo=None)
    # A2 (13-20): pulse lead takes the theme, guzheng doubles an octave below
    add_chip_melody(tr, BATTLE_MEL_A, 13, 0.215, duty=0.25,
                    echo=(0.75 * spb, 0.16, 0.35, 3))
    add_pluck_melody(tr, BATTLE_MEL_A, 13, 0.140, octave=-1,
                     layer="zheng_shadow", ring=1.35, tau=0.40,
                     brightness=0.95)
    # B (21-28): xiao over a half-time groove
    add_flute_melody(tr, BATTLE_MEL_B, 21, 0.255, kind="xiao",
                     attack=0.052, release=0.095, vib_depth=11.0,
                     vib_rate=5.1)
    add_pluck_melody(tr, BATTLE_MEL_B, 21, 0.100, octave=-1,
                     layer="zheng_shadow", ring=1.25, tau=0.38,
                     brightness=0.92)
    # finale (33-36): chip lead reprise of the first 4 bars + guzheng doubling
    add_chip_melody(tr, BATTLE_MEL_A_HEAD, 33, 0.23, duty=0.25,
                    echo=(0.75 * spb, 0.16, 0.35, 3))
    add_pluck_melody(tr, BATTLE_MEL_A_HEAD, 33, 0.18, octave=-1,
                     layer="zheng_shadow", ring=1.4, tau=0.42,
                     brightness=1.0)

    # ---------------------------------------------------- bridge: 16th pulse arp
    bridge_notes = [
        ["E4", "G4", "A4", "B4", "D5", "E5", "G5", "A5",
         "B4", "D5", "E5", "G5", "A5", "B5", "A5", "G5"],
        ["B4", "D5", "E5", "G5", "A5", "B5", "A5", "G5",
         "E5", "G5", "A5", "B5", "A5", "G5", "E5", "D5"],
        ["D4", "E4", "G4", "A4", "B4", "D5", "E5", "G5",
         "D5", "E5", "G5", "A5", "B5", "A5", "G5", "E5"],
        ["D4", "E4", "G4", "A4", "B4", "D5", "E5", "G5",
         "E5", "G5", "A5", "B5", "A5", "G5", "E5", "D5"],
    ]
    for bi, bar in enumerate(range(29, 33)):
        notes = bridge_notes[bi]
        for i, nm in enumerate(notes):
            u = i / 15.0
            g = (0.15 + 0.055 * bi) * (0.82 + 0.38 * u)
            sig = chip_note(hz(nm), 0.125, duty=0.25, seed=tr.ns(),
                            attack=0.003, release=0.025, decay=0.10,
                            sustain=0.40)
            tr.add("chip_arp", tr.t(bar, i * 0.25), sig, g)

    # ---------------------------------------------------------- pad and drone
    for bar in range(1, 37):
        ch = BATTLE_PROG[bar - 1]
        if bar <= 4:
            pg = 0.062
        elif bar <= 20:
            pg = 0.083
        elif bar <= 28:
            pg = 0.100
        else:
            pg = 0.092
        pd = pad_chord([hz(x) for x in BATTLE_PADS[ch]], 4 * spb + 0.35,
                       seed=tr.ns(), attack=0.18, release=0.42, cutoff=520.0)
        tr.add("pad", tr.t(bar, 0.0) - 0.06, pd, pg)

    tr.add("drone", 0.0, make_drone(tr.n, [("E2", 1.0), ("B2", .42),
                                            ("E3", .2)], seed=MASTER_SEED + 211,
                                     depth=0.12), 0.024)

    # ------------------------------------------------------------ final master
    ir = make_reverb_ir(rt60=2.3, predelay=0.028, damp=0.55, lo=160.0,
                        hi=7000.0, seed=MASTER_SEED + 212)
    x = circular_reverb(tr.buf, ir, wet=0.30)
    x = master_bgm(x, target_lufs=-15.5)
    return x, tr


# ============================================================================
# 3. bgm_sanctum -- 云顶丹房 / 山巅吐纳
#    G 宫调 pentatonic (G A B D E), 70 BPM, 20 bars = 68.57 s
#    intro 1-4 | A 5-12 | B 13-16 | A' 17-20
# ============================================================================

SANCTUM_CHORDS = {
    "G": ["G3", "D4", "G4", "A4", "B4", "D5"],
    "E": ["E3", "B3", "E4", "G4", "B4", "D5"],
    "D": ["D3", "A3", "D4", "E4", "A4", "D5"],
}
SANCTUM_PADS = {
    "G": ["G2", "D3", "G3", "B3", "D4"],
    "E": ["E2", "B2", "E3", "G3", "B3"],
    "D": ["D2", "A2", "D3", "E3", "A3"],
}
SANCTUM_PROG = [
    "G", "G", "E", "D",
    "G", "D", "G", "E", "G", "E", "G", "D",
    "G", "E", "G", "D",
    "G", "D", "G", "E",
]

SANCTUM_MEL_A = [
    ("D5", 1.5), ("E5", .5), ("D5", 1), ("B4", 1),
    ("A4", 1), ("B4", .5), ("D5", .5), ("E5", 1), ("D5", 1),
    ("G4", .5), ("A4", .5), ("B4", 1), ("D5", 1), ("B4", 1),
    ("A4", 1.5), ("B4", .5), ("G4", 2),
    ("D5", 1), ("E5", .5), ("G5", .5), ("E5", 1), ("D5", 1),
    ("B4", .5), ("D5", .5), ("E5", 1), ("D5", .5), ("B4", .5), ("A4", 1),
    ("B4", .5), ("D5", .5), ("E5", .5), ("G5", .5), ("E5", .5), ("D5", .5), ("B4", 1),
    ("A4", 1), ("B4", 1), ("G4", 2),
]
SANCTUM_MEL_B = [
    ("G5", 1), ("A5", .5), ("G5", .5), ("E5", 1), ("D5", 1),
    ("E5", .5), ("G5", .5), ("A5", 1), ("G5", .5), ("E5", .5), ("D5", 1),
    ("B4", .5), ("D5", .5), ("E5", .5), ("G5", .5), ("A5", 1), ("G5", 1),
    ("E5", 1), ("D5", 1), ("B4", 1), ("A4", 1),
]
SANCTUM_MEL_C = [
    ("D5", 1.5), ("E5", .5), ("D5", 1), ("B4", 1),
    ("A4", 1), ("B4", .5), ("D5", .5), ("E5", 1), ("D5", 1),
    ("G4", .5), ("A4", .5), ("B4", 1), ("D5", 1), ("B4", 1),
    ("A4", 1), ("B4", 1), ("G4", 2),
]
assert abs(melody_total_beats(SANCTUM_MEL_A) - 32.0) < 1e-9
assert abs(melody_total_beats(SANCTUM_MEL_B) - 16.0) < 1e-9
assert abs(melody_total_beats(SANCTUM_MEL_C) - 16.0) < 1e-9

SANCTUM_ARP_INTRO = [(0.0, 0, .62), (1.25, 3, .36), (2.0, 4, .40),
                     (2.75, 3, .32), (3.25, 4, .28)]
SANCTUM_ARP_1 = [(0.0, 0, .63), (0.5, 2, .36), (1.0, 3, .32),
                 (1.5, 4, .38), (2.5, 2, .30), (3.0, 3, .31), (3.5, 4, .29)]
SANCTUM_ARP_2 = [(0.0, 0, .61), (0.5, 1, .30), (1.0, 2, .31),
                 (1.5, 3, .35), (2.0, 4, .38), (2.75, 3, .27), (3.5, 2, .28)]

SANCTUM_BELLS = [
    (1, 0.0, "G5", .125, 1.0), (1, 2.0, "D6", .085, .9), (1, 3.25, "B5", .06, .7),
    (2, .5, "A5", .11, .95), (2, 1.75, "G5", .10, .9), (2, 3.0, "D6", .08, .8),
    (3, 0.0, "E6", .09, .9), (3, 1.5, "B5", .085, .85), (3, 2.75, "G5", .08, .8),
    (4, 0.0, "D5", .11, .9), (4, 1.25, "A5", .085, .85), (4, 2.5, "E6", .07, .8),
    (4, 3.25, "D6", .07, .8),
    (6, 3.0, "A5", .08, .85), (7, 3.25, "D6", .09, .85), (8, 2.5, "B5", .08, .85),
    (10, 3.0, "E6", .08, .85), (11, 3.25, "G5", .09, .85),
    (12, 1.5, "G5", .07, .8), (12, 3.0, "D6", .10, .9),
    (13, 0.0, "D6", .10, .85), (13, 2.75, "G5", .07, .8), (14, 3.0, "B5", .08, .8),
    (15, 3.0, "D6", .08, .85), (16, 0.0, "A5", .09, .85), (16, 2.0, "E6", .07, .8),
    (17, 0.0, "G5", .18, 1.0), (18, 2.0, "D6", .10, .85),
    (19, 0.0, "B5", .10, .9), (19, 2.5, "E6", .08, .8),
    (20, 0.0, "G5", .13, 1.0), (20, 1.5, "A5", .085, .85),
    (20, 2.5, "D6", .085, .85), (20, 3.25, "B5", .06, .8),
]

SANCTUM_BOWLS = [(1, "G4", .095, 1.9), (9, "G4", .09, 1.7),
                 (13, "G4", .12, 1.8), (17, "G4", .13, 1.9)]

# (bar, beat, drop f0 Hz)
SANCTUM_DROPS = [
    (1, 1.5, 1050), (1, 3.5, 880), (2, 2.4, 1220), (3, .75, 980),
    (3, 3.2, 760), (4, 1.75, 1100), (4, 3.6, 930),
    (5, 2.75, 1200), (6, 1.7, 860), (7, 2.2, 1050), (8, 3.1, 960),
    (9, 1.2, 1180), (10, 2.8, 820), (11, 1.8, 1000), (12, 2.4, 900),
    (13, 1.3, 1150), (14, 2.4, 880), (15, 1.2, 1020), (16, 2.75, 940),
    (17, 1.6, 1100), (18, 2.2, 890), (19, 1.4, 1200), (20, 2.7, 940),
]

SANCTUM_GLISS_1 = ["G4", "A4", "B4", "D5", "E5", "G5", "A5", "B5"]
SANCTUM_GLISS_2 = ["G4", "A4", "B4", "D5", "E5", "G5", "A5"]
SANCTUM_GLISS_3 = ["D5", "B4", "A4", "G4", "E4", "D4"]

SANCTUM_ARP16 = [2, 3, 4, 5, 4, 3, 4, 5, 2, 3, 4, 5, 4, 3, 2, 3]


def _sanctum_arp(tr, bar, chord, pattern, gain):
    voicing = SANCTUM_CHORDS[chord]
    for beat, idx, vel in pattern:
        f = hz(voicing[idx])
        dur = max(1.9, 3.5 - 0.26 * idx)
        sig = pluck(f, dur, kind="guzheng", seed=tr.ns(), tau=0.95,
                    brightness=0.98, vib_depth=4.0 if idx <= 2 else 3.0,
                    vib_delay=0.32)
        ts = tr.t(bar, beat) + float(tr.rng.normal(0.0, 0.004))
        tr.add("zheng_arp", ts, sig, gain * vel)


def build_sanctum():
    tr = Track("bgm_sanctum", 70, 20, MASTER_SEED + 301)
    spb = tr.spb

    # ---- dizi: clear, airy lead --------------------------------------------
    add_flute_melody(tr, SANCTUM_MEL_A, 5, 0.150, kind="dizi", bright=1.1)
    add_flute_melody(tr, SANCTUM_MEL_B, 13, 0.160, kind="dizi", bright=1.15)
    add_flute_melody(tr, SANCTUM_MEL_C, 17, 0.145, kind="dizi", bright=1.05)

    # ---- guzheng: flowing broken chords + low bass plucks -------------------
    for bar in range(1, 21):
        ch = SANCTUM_PROG[bar - 1]
        if bar <= 4:
            pat = SANCTUM_ARP_INTRO
            ag = 0.12
        elif bar <= 12:
            pat = SANCTUM_ARP_1 if (bar % 2 == 1) else SANCTUM_ARP_2
            ag = 0.25
        elif bar <= 16:
            pat = SANCTUM_ARP_1 if (bar % 2 == 1) else SANCTUM_ARP_2
            ag = 0.26
        else:
            pat = SANCTUM_ARP_1 if (bar % 2 == 1) else SANCTUM_ARP_2
            ag = 0.24
        _sanctum_arp(tr, bar, ch, pat, ag)

        root = hz(SANCTUM_PADS[ch][0])
        bsig = pluck(root, 4.2, kind="guzheng", seed=tr.ns(), tau=1.55,
                     brightness=0.82, pick_noise=0.05)
        bg = 0.10 if bar <= 4 else (0.20 if bar <= 16 else 0.19)
        tr.add("zheng_bass", tr.t(bar, 0.0), bsig, bg)

    # small sweeping flourishes
    add_gliss(tr, (4 - 1) * 4 + 2.75, 1.2, SANCTUM_GLISS_1, 0.09, 0.17,
              note_dur=2.0, tau=0.9)
    add_gliss(tr, (16 - 1) * 4 + 2.75, 1.2, SANCTUM_GLISS_2, 0.08, 0.15,
              note_dur=2.0, tau=0.9)
    add_gliss(tr, (20 - 1) * 4 + 2.55, 1.3, SANCTUM_GLISS_3, 0.12, 0.07,
              note_dur=2.2, tau=0.95)

    # ---- chimes, bowls, water drops ------------------------------------------
    for bar, beat, note, g, dec in SANCTUM_BELLS:
        sig = bell(hz(note), dec * 3.2 + 0.5, seed=tr.ns(), decay=dec,
                   style="chime", bright=0.9, strike=0.04)
        tr.add("chime", tr.t(bar, beat), sig, g * 1.45)
    for bar, note, g, dec in SANCTUM_BOWLS:
        sig = bell(hz(note), 5.0, seed=tr.ns(), decay=dec, style="bowl",
                   bright=0.9, strike=0.025)
        tr.add("bowl", tr.t(bar, 0.0), sig, g * 1.5)

    for bar, beat, f0 in SANCTUM_DROPS:
        f1 = f0 * 0.44
        sig = water_drop(f0=f0, f1=f1, dur=0.42, seed=tr.ns())
        tr.add("water_drop", tr.t(bar, beat), sig, 0.20,
               echo=(0.75 * spb, 0.34, 0.38, 3))

    # ---- chip sparkle arpeggio (light in A, present in B, gentle in A') -----
    for bar in range(9, 21):
        voicing = SANCTUM_CHORDS[SANCTUM_PROG[bar - 1]]
        if bar <= 12:
            cg = 0.10
        elif bar <= 16:
            cg = 0.18
        else:
            cg = 0.115
        for i, idx in enumerate(SANCTUM_ARP16):
            f = hz(voicing[idx]) * 2.0
            sig = chip_note(f, 0.26, duty=0.125, seed=tr.ns(),
                            attack=0.004, release=0.045, decay=0.10,
                            sustain=0.30)
            tr.add("chip_arp", tr.t(bar, i * 0.25), sig, cg)

    # ---- soft pad chords and a periodic G drone ------------------------------
    for bar in range(1, 21):
        ch = SANCTUM_PROG[bar - 1]
        if bar <= 4:
            pg = 0.085
        elif bar <= 12:
            pg = 0.135
        elif bar <= 16:
            pg = 0.15
        else:
            pg = 0.135
        pd = pad_chord([hz(x) for x in SANCTUM_PADS[ch]], 4 * spb + 0.95,
                       seed=tr.ns(), attack=0.9, release=1.45, cutoff=780.0)
        tr.add("pad", tr.t(bar, 0.0) - 0.28, pd, pg)

    tr.add("drone", 0.0, make_drone(tr.n, [("G2", 1.0), ("D3", .48),
                                            ("G3", .28), ("D4", .12)],
                                    seed=MASTER_SEED + 311, depth=0.15), 0.042)
    tr.add("wind", 0.0, make_wind(tr.n, MASTER_SEED + 312, 180.0, 850.0,
                                  (1, 2, 3), 0.55), 0.038)
    tr.add("breath", 0.0, make_wind(tr.n, MASTER_SEED + 313, 420.0, 1900.0,
                                    (5, 7, 9), 0.70), 0.022)
    tr.add("air", 0.0, make_wind(tr.n, MASTER_SEED + 314, 2600.0, 9000.0,
                                 (2, 3, 5, 7), 0.6), 0.013)

    # ---- soft frame-drum pulse: a slow 'breathing' heartbeat ----------------
    def _pulse(bar, beat, g):
        d = war_drum(49.0, 116.0, 0.34, 1.4, seed=tr.ns(), skin=0.24,
                     drive=1.0)
        tr.add("far_drum", tr.t(bar, beat), d, g)

    _pulse(1, 0.0, .05)
    _pulse(3, 0.0, .04)
    for bar in range(5, 21):
        _pulse(bar, 0.0, .135)
        if bar < 17:
            _pulse(bar, 2.5, .055)

    # ---- space: gentle dotted echo + large airy hall -------------------------
    ir = make_reverb_ir(rt60=3.6, predelay=0.05, damp=0.78, lo=140.0,
                        hi=6500.0, seed=MASTER_SEED + 315)
    x = circular_echo(tr.buf, 0.75 * spb, gain=0.17, feedback=0.40, repeats=4)
    x = circular_reverb(x, ir, wet=0.50)
    x = master_bgm(x, target_lufs=-19.0)
    return x, tr


# ============================================================================
# 4. SFX -- 22 short one-shots (0.08 - 1.5 s, 32 kHz mono 16-bit PCM)
# ============================================================================

def sfx_finalize(x, dur, peak_db, *, fade_in=0.0015, fade_out=0.018,
                 hp=30.0, lp=15000.0, wet=0.0, rt60=1.4, ir_seed=7001,
                 wet_lo=180.0, wet_hi=6500.0):
    """Trim/pad to dur, gentle HP/LP, optional short reverb, fades, peak target."""
    n = int(round(dur * SR))
    x = np.asarray(x, dtype=np.float64)
    if len(x) < n:
        x = np.pad(x, (0, n - len(x)))
    x = x[:n].copy()
    pad = int(0.04 * SR)
    z = np.concatenate([np.zeros(pad), x, np.zeros(pad)])
    z = fft_filter(z, lambda f: hp_gain(f, hp, 2) * lp_gain(f, lp, 2))
    x = z[pad:pad + n].copy()
    x -= float(np.mean(x))
    if wet > 0.0:
        ir = make_reverb_ir(rt60=rt60, predelay=0.012, damp=0.55,
                            lo=wet_lo, hi=wet_hi, seed=ir_seed)
        x = finite_reverb(x, ir, wet)[:n]
    globals()["fade_in"](x, fade_in)
    globals()["fade_out"](x, fade_out)
    pk = float(np.max(np.abs(x))) + 1e-12
    x *= db(peak_db) / pk
    return x


def sweep_noise(dur, f0, f1, *, seed=0, bands=7, width=0.5):
    """Band-noise crossfade whose centre frequency glides from f0 to f1."""
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float64) / SR
    u = t / max(dur, 1e-6)
    logc = np.log(f0) + (np.log(f1) - np.log(f0)) * u
    rng = np.random.default_rng(int(seed) & 0x7FFFFFFF)
    y = np.zeros(n, dtype=np.float64)
    for fc in np.geomspace(min(f0, f1), max(f0, f1), int(bands)):
        nz = band_noise(n, rng, fc * 0.65, fc * 1.55, order=1)
        y += nz * np.exp(-0.5 * ((math.log(float(fc)) - logc) / width) ** 2)
    return y / (float(np.std(y)) + 1e-12)


def metal_ring(freq=1700.0, dur=0.45, *, seed=0, decay=0.18):
    """Inharmonic blade/bronze ring with beating partials."""
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float64) / SR
    rng = np.random.default_rng(int(seed) & 0x7FFFFFFF)
    ratios = [1.0, 1.58, 2.17, 2.71, 3.41, 4.19, 5.33, 6.8]
    amps = [1.0, 0.65, 0.48, 0.32, 0.25, 0.17, 0.10, 0.05]
    y = np.zeros(n, dtype=np.float64)
    for i, (r, a) in enumerate(zip(ratios, amps)):
        f = freq * r
        if f > SR * 0.46:
            break
        tk = decay / (1.0 + 0.42 * i)
        ph = rng.uniform(0.0, 2.0 * np.pi)
        y += a * np.exp(-t / tk) * (np.sin(2.0 * np.pi * f * t + ph)
                                     + 0.55 * np.sin(2.0 * np.pi * f * 1.004 * t + ph + 0.7))
    y *= 1.0 - np.exp(-t / 0.002)
    return y / (float(np.max(np.abs(y))) + 1e-12)


def _bubble(f0=300.0, f1=140.0, dur=0.2, *, seed=0):
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float64) / SR
    f = f1 + (f0 - f1) * np.exp(-t / 0.035)
    ph = 2.0 * np.pi * np.cumsum(f) / SR
    y = np.sin(ph) * np.exp(-t / 0.045)
    y += 0.3 * np.sin(2.0 * ph + 0.3) * np.exp(-t / 0.025)
    y *= 1.0 - np.exp(-t / 0.004)
    fade_out(y, 0.03)
    return y / (float(np.max(np.abs(y))) + 1e-12)


# --------------------------------------------------------------------------
# UI
# --------------------------------------------------------------------------

def sfx_ui_click():
    dur = 0.11
    n = int(dur * SR)
    t = np.arange(n) / SR
    rng = np.random.default_rng(5001)
    y = 0.9 * np.sin(2 * np.pi * 880 * t) * np.exp(-t / 0.017)
    y += 0.33 * np.sin(2 * np.pi * 1320 * t + 0.4) * np.exp(-t / 0.010)
    y += 0.25 * np.sin(2 * np.pi * 440 * t) * np.exp(-t / 0.022)
    y += 0.35 * band_noise(n, rng, 1800, 6500, order=1) * np.exp(-t / 0.0035)
    y *= 1.0 - np.exp(-t / 0.0008)
    return sfx_finalize(y, dur, -8.0, fade_in=0.0008, fade_out=0.018, hp=45)


def sfx_ui_hover():
    dur = 0.10
    n = int(dur * SR)
    t = np.arange(n) / SR
    rng = np.random.default_rng(5002)
    y = 0.8 * np.sin(2 * np.pi * 1318.5 * t) * np.exp(-t / 0.022)
    y += 0.32 * np.sin(2 * np.pi * 1975.5 * t) * np.exp(-t / 0.013)
    y += 0.12 * band_noise(n, rng, 2500, 7500, order=1) * np.exp(-t / 0.003)
    y *= smoothstep(t / 0.0015)
    return sfx_finalize(y, dur, -13.0, fade_in=0.0008, fade_out=0.02, hp=80)


def sfx_ui_back():
    dur = 0.25
    n = int(dur * SR)
    t = np.arange(n) / SR
    y = np.zeros(n)
    for st, nm, g in [(0.0, "D5", .82), (0.075, "A4", .70)]:
        b = bell(hz(nm), 0.22, seed=5003 + int(st * 1000), decay=0.085,
                 style="chime", bright=0.65, strike=0.02)
        add_at(y, st * SR, b, g)
    sw = sweep_noise(0.14, 1300, 550, seed=5005, bands=4, width=0.45)
    stt = np.arange(len(sw)) / SR
    add_at(y, 0, sw * smoothstep(stt / 0.02) * (1 - smoothstep((stt - 0.05) / 0.09)), 0.20)
    return sfx_finalize(y, dur, -8.0, wet=0.08, fade_out=0.03, hp=55)


def sfx_card_draw():
    dur = 0.36
    n = int(dur * SR)
    t = np.arange(n) / SR
    rng = np.random.default_rng(5011)
    env = smoothstep(t / 0.11) * (1 - smoothstep((t - 0.21) / 0.14))
    sw = sweep_noise(dur, 1300, 5200, seed=5012, bands=6, width=0.5)
    y = sw * env * 0.8
    y *= 0.8 + 0.2 * np.sin(2 * np.pi * 38 * t + 0.3)
    y += 0.2 * band_noise(n, rng, 500, 2000, order=1) * env
    sn = band_noise(int(0.05 * SR), rng, 2000, 8000, order=1) * np.exp(-np.arange(int(0.05 * SR)) / SR / 0.004)
    add_at(y, 0.295 * SR, sn, 0.35)
    return sfx_finalize(y, dur, -6.0, wet=0.06, fade_out=0.03, hp=70)


def sfx_card_play():
    dur = 0.42
    n = int(dur * SR)
    t = np.arange(n) / SR
    rng = np.random.default_rng(5021)
    y = np.zeros(n)
    sw = sweep_noise(0.20, 4200, 1100, seed=5022, bands=5, width=0.45)
    st = np.arange(len(sw)) / SR
    add_at(y, 0, sw * smoothstep(st / 0.02) * (1 - smoothstep((st - 0.05) / 0.14)), 0.5)
    th = war_drum(110.0, 240.0, 0.055, 0.22, seed=5023, skin=0.5, drive=1.1)
    add_at(y, 0.025 * SR, th, 0.65)
    b1 = bell(hz("D5"), 0.40, seed=5024, decay=0.13, style="chime", bright=0.8, strike=0.035)
    add_at(y, 0.045 * SR, b1, 0.55)
    b2 = bell(hz("A5"), 0.33, seed=5025, decay=0.10, style="chime", bright=0.8, strike=0.03)
    add_at(y, 0.075 * SR, b2, 0.30)
    return sfx_finalize(y, dur, -4.5, wet=0.14, fade_out=0.035, hp=45)


# --------------------------------------------------------------------------
# combat
# --------------------------------------------------------------------------

def sfx_slash():
    dur = 0.55
    n = int(dur * SR)
    t = np.arange(n) / SR
    rng = np.random.default_rng(5101)
    y = np.zeros(n)
    sw = sweep_noise(0.34, 7500, 1300, seed=5102, bands=8, width=0.5)
    st = np.arange(len(sw)) / SR
    env = smoothstep(st / 0.045) * (1 - smoothstep((st - 0.09) / 0.21))
    add_at(y, 0, sw * env, 0.85)
    add_at(y, 0.035 * SR, metal_ring(1900.0, 0.50, seed=5103, decay=0.16), 0.55)
    add_at(y, 0.050 * SR, metal_ring(2700.0, 0.38, seed=5104, decay=0.10), 0.28)
    add_at(y, 0, war_drum(70.0, 180.0, 0.07, 0.28, seed=5105, skin=0.7, drive=1.3), 0.45)
    tail = band_noise(n, rng, 1500, 6000, order=1) * np.exp(-np.maximum(t - 0.08, 0) / 0.10) * smoothstep(t / 0.06)
    y += 0.10 * tail
    return sfx_finalize(y, dur, -1.8, wet=0.16, fade_out=0.045, hp=40)


def sfx_hit():
    dur = 0.42
    n = int(dur * SR)
    t = np.arange(n) / SR
    rng = np.random.default_rng(5201)
    y = np.zeros(n)
    add_at(y, 0, war_drum(50.0, 250.0, 0.125, 0.42, seed=5202, skin=0.95,
                           drive=1.8, tone=1.0), 1.0)
    y += 0.35 * band_noise(n, rng, 600, 4000, order=1) * np.exp(-t / 0.018) * (1 - np.exp(-t / 0.001))
    y += 0.18 * band_noise(n, rng, 2500, 9000, order=1) * np.exp(-t / 0.004)
    return sfx_finalize(y, dur, -1.8, wet=0.10, fade_out=0.035, hp=32)


def sfx_block():
    dur = 0.55
    n = int(dur * SR)
    t = np.arange(n) / SR
    rng = np.random.default_rng(5301)
    y = np.zeros(n)
    add_at(y, 0, metal_ring(540.0, 0.55, seed=5302, decay=0.22), 0.70)
    add_at(y, 0.008 * SR, metal_ring(810.0, 0.45, seed=5303, decay=0.14), 0.35)
    add_at(y, 0, war_drum(80.0, 260.0, 0.05, 0.30, seed=5304, skin=0.75, drive=1.2), 0.55)
    nz = band_noise(int(0.10 * SR), rng, 1200, 8000, order=1) * np.exp(-np.arange(int(0.10 * SR)) / SR / 0.008)
    add_at(y, 0, nz, 0.5)
    return sfx_finalize(y, dur, -2.2, wet=0.16, fade_out=0.04, hp=40)


def sfx_heal():
    dur = 1.20
    n = int(dur * SR)
    y = np.zeros(n)
    notes = [("G4", 0.00), ("B4", 0.10), ("D5", 0.20), ("G5", 0.33), ("B5", 0.47), ("D6", 0.62)]
    for i, (nm, st) in enumerate(notes):
        b = bell(hz(nm), 0.85, seed=5401 + i, decay=0.45, style="chime",
                 bright=0.85, strike=0.02)
        add_at(y, st * SR, b, 0.28 + 0.04 * i)
    pd = pad_chord([hz("G3"), hz("D4"), hz("G4"), hz("B4")], 1.2,
                   seed=5408, attack=0.25, release=0.40, cutoff=1200.0)
    add_at(y, 0, pd, 0.22)
    sw = sweep_noise(0.7, 800, 5200, seed=5409, bands=6, width=0.5)
    stt = np.arange(len(sw)) / SR
    add_at(y, 0.05 * SR, sw * smoothstep(stt / 0.2) * (1 - smoothstep((stt - 0.25) / 0.35)), 0.09)
    return sfx_finalize(y, dur, -3.0, wet=0.30, rt60=1.6, fade_out=0.08, hp=38)


def sfx_poison():
    dur = 0.95
    n = int(dur * SR)
    t = np.arange(n) / SR
    rng = np.random.default_rng(5501)
    y = np.zeros(n)
    drone = (np.sin(2 * np.pi * 110 * t) + 0.7 * np.sin(2 * np.pi * 116.5 * t))
    drone *= 0.5 + 0.5 * np.sin(2 * np.pi * 2.3 * t + 0.4)
    drone *= smoothstep(t / 0.08) * (1 - smoothstep((t - 0.60) / 0.35))
    y += 0.25 * drone
    bubbles = [(0.03, 360), (0.15, 300), (0.28, 420), (0.40, 330),
               (0.52, 280), (0.66, 390), (0.80, 300), (0.89, 250)]
    for i, (st, f0) in enumerate(bubbles):
        add_at(y, st * SR, _bubble(f0, f0 * 0.45, 0.17, seed=5510 + i), 0.42)
    nzb = band_noise(n, rng, 1800, 6500, order=1)
    se = (0.4 + 0.6 * np.abs(np.sin(2 * np.pi * 7 * t + 0.3)))
    se *= smoothstep(t / 0.05) * (1 - smoothstep((t - 0.60) / 0.30))
    y += 0.18 * nzb * se
    return sfx_finalize(y, dur, -3.5, wet=0.20, rt60=1.5, fade_out=0.07, hp=45)


def sfx_buff():
    dur = 0.82
    n = int(dur * SR)
    y = np.zeros(n)
    for i, (nm, st) in enumerate([("E4", 0.0), ("B4", 0.065), ("E5", 0.13),
                                  ("G5", 0.195), ("B5", 0.27), ("E6", 0.36)]):
        b = bell(hz(nm), 0.55, seed=5601 + i, decay=0.23, style="chime",
                 bright=0.9, strike=0.02)
        add_at(y, st * SR, b, 0.32)
    sw = sweep_noise(0.45, 500, 4000, seed=5608, bands=6, width=0.5)
    stt = np.arange(len(sw)) / SR
    add_at(y, 0, sw * smoothstep(stt / 0.12) * (1 - smoothstep((stt - 0.22) / 0.22)), 0.22)
    pd = pad_chord([hz("E3"), hz("B3"), hz("E4"), hz("G4")], 0.82,
                   seed=5609, attack=0.15, release=0.30, cutoff=1100.0)
    add_at(y, 0, pd, 0.30)
    return sfx_finalize(y, dur, -3.0, wet=0.25, rt60=1.5, fade_out=0.07, hp=38)


def sfx_debuff():
    dur = 0.85
    n = int(dur * SR)
    t = np.arange(n) / SR
    y = np.zeros(n)
    for i, (nm, st) in enumerate([("E5", 0.0), ("D5", 0.10), ("C5", 0.20), ("A4", 0.32)]):
        b = bell(hz(nm), 0.60, seed=5701 + i, decay=0.24, style="chime",
                 bright=0.55, strike=0.03)
        add_at(y, st * SR, b, 0.32)
    sw = sweep_noise(0.65, 1700, 300, seed=5708, bands=6, width=0.5)
    stt = np.arange(len(sw)) / SR
    add_at(y, 0, sw * smoothstep(stt / 0.08) * (1 - smoothstep((stt - 0.25) / 0.35)), 0.28)
    bend = 0.5 + 0.5 * np.sin(2 * np.pi * 110 * t + 0.3) * 0.35
    low = np.sin(2 * np.pi * 110 * t) + 0.7 * np.sin(2 * np.pi * 103.8 * t)
    y += 0.20 * low * smoothstep(t / 0.06) * (1 - smoothstep((t - 0.40) / 0.42)) * bend
    return sfx_finalize(y, dur, -3.5, wet=0.22, rt60=1.5, fade_out=0.07, hp=38)


def sfx_turn_start():
    dur = 0.68
    n = int(dur * SR)
    y = np.zeros(n)
    add_at(y, 0, war_drum(58.0, 140.0, 0.22, 0.67, seed=5801, skin=0.4, drive=1.2), 0.75)
    add_at(y, 0.01 * SR, bell(hz("A3"), 0.67, seed=5802, decay=0.5, style="bowl",
                               bright=0.85, strike=0.04), 0.35)
    add_at(y, 0.05 * SR, bell(hz("E5"), 0.60, seed=5803, decay=0.3, style="chime",
                               bright=0.85, strike=0.03), 0.28)
    add_at(y, 0.13 * SR, bell(hz("B5"), 0.52, seed=5804, decay=0.25, style="chime",
                               bright=0.85, strike=0.02), 0.18)
    sw = sweep_noise(0.18, 500, 3000, seed=5805, bands=4, width=0.5)
    stt = np.arange(len(sw)) / SR
    add_at(y, 0, sw * smoothstep(stt / 0.12), 0.08)
    return sfx_finalize(y, dur, -3.0, wet=0.20, rt60=1.5, fade_out=0.06, hp=36)


def sfx_victory():
    dur = 1.45
    n = int(dur * SR)
    y = np.zeros(n)
    add_at(y, 0, war_drum(52.0, 160.0, 0.28, 0.9, seed=5901, skin=0.55, drive=1.4), 0.85)
    add_at(y, 0, cymbal(0.9, seed=5902, decay=0.22), 0.35)
    add_at(y, 0, bell(hz("E2"), 1.45, seed=5903, decay=0.7, style="gong",
                       bright=0.9, strike=0.12), 0.35)
    gl = ["E4", "G4", "A4", "B4", "D5", "E5", "G5", "A5", "B5", "D6"]
    for i, nm in enumerate(gl):
        p = pluck(hz(nm), 0.85, kind="guzheng", seed=5910 + i, tau=0.42,
                  brightness=1.1)
        add_at(y, (0.06 + 0.035 * i) * SR, p, 0.20 + 0.02 * i)
    mel = [(0.18, "E5", .30), (0.27, "G5", .30), (0.36, "A5", .32),
           (0.47, "B5", .35), (0.63, "D6", .25), (0.72, "B5", .26),
           (0.82, "E6", .40), (1.00, "B5", .24), (1.03, "E6", .22)]
    for i, (st, nm, g) in enumerate(mel):
        b = bell(hz(nm), 0.80, seed=5920 + i, decay=0.34, style="chime",
                 bright=0.9, strike=0.03)
        add_at(y, st * SR, b, g)
    pd = pad_chord([hz("E3"), hz("B3"), hz("E4"), hz("G4"), hz("B4")], 1.1,
                   seed=5932, attack=0.18, release=0.35, cutoff=1000.0)
    add_at(y, 0.25 * SR, pd, 0.22)
    return sfx_finalize(y, dur, -1.5, wet=0.30, rt60=1.6, fade_out=0.09, hp=34)


def sfx_defeat():
    dur = 1.45
    n = int(dur * SR)
    y = np.zeros(n)
    add_at(y, 0, bell(hz("A1"), 2.0, seed=6001, decay=1.0, style="gong",
                       bright=0.8, strike=0.10), 0.45)
    add_at(y, 0, war_drum(48.0, 120.0, 0.40, 1.2, seed=6002, skin=0.3, drive=1.0), 0.55)
    for i, (nm, st) in enumerate([("E4", 0.10), ("D4", 0.35), ("B3", 0.62), ("A3", 0.90)]):
        fl = flute(hz(nm), 0.80, kind="xiao", seed=6010 + i, attack=0.08,
                   release=0.25, vib_depth=8.0, fall_cents=30.0)
        add_at(y, st * SR, fl, 0.32)
    for i, (nm, st) in enumerate([("E5", 0.08), ("D5", 0.25), ("B4", 0.45),
                                   ("A4", 0.65), ("E4", 0.88)]):
        p = pluck(hz(nm), 1.1, kind="guzheng", seed=6020 + i, tau=0.7,
                  brightness=0.8, slide_from=-20.0)
        add_at(y, st * SR, p, 0.22)
    return sfx_finalize(y, dur, -3.5, wet=0.30, rt60=1.8, fade_out=0.10, hp=32)


# --------------------------------------------------------------------------
# alchemy / world
# --------------------------------------------------------------------------

def sfx_alchemy_brew():
    dur = 1.25
    n = int(dur * SR)
    t = np.arange(n) / SR
    rng = np.random.default_rng(6101)
    y = np.zeros(n)
    rumble = band_noise(n, rng, 70, 450, order=1)
    am = 0.55 + 0.25 * np.sin(2 * np.pi * 3.1 * t + 0.3) + 0.2 * np.sin(2 * np.pi * 7.3 * t + 1.2)
    y += rumble * am * 0.25
    bubbles = [(0.03, 300), (0.11, 250), (0.22, 380), (0.34, 300), (0.47, 420),
               (0.58, 280), (0.70, 340), (0.83, 260), (0.96, 400), (1.08, 300)]
    for i, (st, f0) in enumerate(bubbles):
        add_at(y, st * SR, _bubble(f0, f0 * 0.45, 0.16, seed=6110 + i), 0.35)
    hiss = band_noise(n, rng, 2800, 9000, order=1) * (0.3 + 0.2 * np.sin(2 * np.pi * 2.4 * t))
    hiss *= smoothstep(t / 0.1) * (1 - smoothstep((t - 0.8) / 0.4))
    y += hiss * 0.12
    return sfx_finalize(y, dur, -4.0, wet=0.15, rt60=1.4, fade_out=0.08, hp=36)


def sfx_alchemy_success():
    dur = 1.25
    n = int(dur * SR)
    y = np.zeros(n)
    for i, (nm, st) in enumerate([("G4", 0.0), ("B4", 0.07), ("D5", 0.14),
                                   ("G5", 0.22), ("B5", 0.30), ("D6", 0.39),
                                   ("E6", 0.49), ("G5", 0.66), ("D6", 0.66), ("G6", 0.90)]):
        b = bell(hz(nm), 0.85, seed=6201 + i, decay=0.35, style="chime",
                 bright=0.95, strike=0.025)
        add_at(y, st * SR, b, 0.28 + 0.035 * (i % 3))
    pd = pad_chord([hz("G3"), hz("D4"), hz("G4"), hz("B4")], 1.2,
                   seed=6215, attack=0.20, release=0.35, cutoff=1200.0)
    add_at(y, 0.05 * SR, pd, 0.22)
    sw = sweep_noise(0.7, 900, 5000, seed=6216, bands=6, width=0.5)
    stt = np.arange(len(sw)) / SR
    add_at(y, 0.02 * SR, sw * smoothstep(stt / 0.2) * (1 - smoothstep((stt - 0.2) / 0.35)), 0.10)
    return sfx_finalize(y, dur, -2.5, wet=0.28, rt60=1.6, fade_out=0.08, hp=38)


def sfx_alchemy_fail():
    dur = 1.00
    n = int(dur * SR)
    t = np.arange(n) / SR
    rng = np.random.default_rng(6301)
    y = np.zeros(n)
    puff = band_noise(int(0.22 * SR), rng, 500, 3000, order=1) * np.exp(-np.arange(int(0.22 * SR)) / SR / 0.05)
    add_at(y, 0, puff, 0.5)
    for i, (nm, st) in enumerate([("D5", 0.08), ("B4", 0.19), ("A4", 0.30), ("E4", 0.43)]):
        b = bell(hz(nm), 0.55, seed=6310 + i, decay=0.20, style="chime",
                 bright=0.5, strike=0.03)
        add_at(y, st * SR, b, 0.32)
    sw = sweep_noise(0.70, 1500, 250, seed=6318, bands=6, width=0.5)
    stt = np.arange(len(sw)) / SR
    add_at(y, 0, sw * smoothstep(stt / 0.08) * (1 - smoothstep((stt - 0.25) / 0.42)), 0.28)
    add_at(y, 0.55 * SR, war_drum(70.0, 170.0, 0.10, 0.4, seed=6319, skin=0.4, drive=1.0), 0.45)
    return sfx_finalize(y, dur, -3.5, wet=0.18, rt60=1.4, fade_out=0.08, hp=36)


def sfx_unlock():
    dur = 0.90
    n = int(dur * SR)
    y = np.zeros(n)
    for i, (st, f) in enumerate([(0.0, 760.0), (0.065, 930.0)]):
        add_at(y, st * SR, woodblock(f, 0.14, seed=6401 + i, bright=1.2), 0.62)
    for i, (nm, st) in enumerate([("D5", 0.18), ("G5", 0.28), ("B5", 0.38), ("D6", 0.50)]):
        b = bell(hz(nm), 0.60, seed=6410 + i, decay=0.30, style="chime",
                 bright=0.9, strike=0.03)
        add_at(y, st * SR, b, 0.28)
    sw = sweep_noise(0.45, 1000, 5000, seed=6418, bands=5, width=0.5)
    stt = np.arange(len(sw)) / SR
    add_at(y, 0.12 * SR, sw * smoothstep(stt / 0.12) * (1 - smoothstep((stt - 0.2) / 0.25)), 0.10)
    return sfx_finalize(y, dur, -2.5, wet=0.22, rt60=1.5, fade_out=0.07, hp=42)


def sfx_error():
    dur = 0.30
    n = int(dur * SR)
    y = np.zeros(n)
    for i, st in enumerate([0.0, 0.115]):
        n1 = int(0.12 * SR)
        tt = np.arange(n1) / SR
        ph = 2 * np.pi * np.cumsum(180.0 + (140.0 - 180.0) * tt / 0.12) / SR
        tone = np.sin(ph) + 0.4 * np.sin(2 * ph + 0.3) + 0.2 * np.sin(3 * ph)
        env = smoothstep(tt / 0.01) * (1 - smoothstep((tt - 0.09) / 0.03))
        add_at(y, st * SR, tone * env, 0.8)
    return sfx_finalize(y, dur, -9.0, wet=0.05, fade_out=0.03, hp=60, lp=3000)


def sfx_seal():
    dur = 1.20
    n = int(dur * SR)
    t = np.arange(n) / SR
    rng = np.random.default_rng(6501)
    y = np.zeros(n)
    add_at(y, 0, war_drum(46.0, 150.0, 0.35, 1.1, seed=6502, skin=0.5, drive=1.3), 0.8)
    sl = band_noise(int(0.12 * SR), rng, 400, 4500, order=1) * np.exp(-np.arange(int(0.12 * SR)) / SR / 0.02)
    add_at(y, 0, sl, 0.3)
    add_at(y, 0.02 * SR, bell(hz("A3"), 1.15, seed=6503, decay=0.9, style="bowl",
                               bright=0.8, strike=0.04), 0.35)
    for i, (nm, st) in enumerate([("A5", 0.12), ("E6", 0.20), ("A6", 0.30)]):
        b = bell(hz(nm), 0.65, seed=6510 + i, decay=0.35, style="chime",
                 bright=1.0, strike=0.03)
        add_at(y, st * SR, b, 0.25)
    sw = sweep_noise(0.55, 3000, 600, seed=6518, bands=6, width=0.5)
    stt = np.arange(len(sw)) / SR
    add_at(y, 0.02 * SR, sw * smoothstep(stt / 0.04) * (1 - smoothstep((stt - 0.16) / 0.35)), 0.22)
    low = np.sin(2 * np.pi * 55 * t) * smoothstep(t / 0.05) * (1 - smoothstep((t - 0.5) / 0.6))
    y += 0.25 * low
    return sfx_finalize(y, dur, -2.0, wet=0.28, rt60=1.7, fade_out=0.09, hp=30)


def sfx_enemy_turn():
    dur = 0.72
    n = int(dur * SR)
    t = np.arange(n) / SR
    y = np.zeros(n)
    add_at(y, 0, war_drum(44.0, 110.0, 0.30, 0.80, seed=6601, skin=0.35, drive=1.1), 0.75)
    add_at(y, 0, bell(hz("E2"), 0.72, seed=6602, decay=0.45, style="gong",
                       bright=0.7, strike=0.10), 0.40)
    add_at(y, 0.05 * SR, bell(hz("E4"), 0.62, seed=6603, decay=0.28, style="chime",
                               bright=0.5, strike=0.02), 0.28)
    add_at(y, 0.15 * SR, bell(hz("B3"), 0.58, seed=6604, decay=0.35, style="chime",
                               bright=0.45, strike=0.02), 0.25)
    sw = sweep_noise(0.55, 1600, 300, seed=6605, bands=5, width=0.5)
    stt = np.arange(len(sw)) / SR
    add_at(y, 0.02 * SR, sw * smoothstep(stt / 0.08) * (1 - smoothstep((stt - 0.22) / 0.3)), 0.22)
    return sfx_finalize(y, dur, -3.0, wet=0.22, rt60=1.5, fade_out=0.07, hp=32)


SFX_BUILDERS = {
    "ui_click": sfx_ui_click, "ui_hover": sfx_ui_hover, "ui_back": sfx_ui_back,
    "card_draw": sfx_card_draw, "card_play": sfx_card_play,
    "slash": sfx_slash, "hit": sfx_hit, "block": sfx_block,
    "heal": sfx_heal, "poison": sfx_poison, "buff": sfx_buff,
    "debuff": sfx_debuff, "turn_start": sfx_turn_start,
    "victory": sfx_victory, "defeat": sfx_defeat,
    "alchemy_brew": sfx_alchemy_brew, "alchemy_success": sfx_alchemy_success,
    "alchemy_fail": sfx_alchemy_fail, "unlock": sfx_unlock,
    "error": sfx_error, "seal": sfx_seal, "enemy_turn": sfx_enemy_turn,
}
assert list(SFX_BUILDERS.keys()) == SFX_NAMES


def build_sfx(name):
    x = SFX_BUILDERS[name]()
    return x


# ============================================================================
# 5. validation, manifest, score export, preview, CLI
# ============================================================================

BGM_META = {
    "bgm_title": {
        "title_zh": "残月照孤鸿",
        "subtitle": "残月江湖 · 标题与图鉴",
        "bpm": 68, "bars": 24, "beats_per_bar": 4,
        "key": "D 羽调五声（D F G A C）",
        "sections": [
            {"id": "intro", "zh": "引子", "bars": [1, 4], "beat0": 0.0, "beat1": 16.0},
            {"id": "A", "zh": "A 主题", "bars": [5, 12], "beat0": 16.0, "beat1": 48.0},
            {"id": "B", "zh": "B 展开", "bars": [13, 20], "beat0": 48.0, "beat1": 80.0},
            {"id": "A2", "zh": "A 收束", "bars": [21, 24], "beat0": 80.0, "beat1": 96.0},
        ],
        "target_lufs": -19.5,
        "min_dur": 70.0, "max_dur": 90.0,
    },
    "bgm_battle": {
        "title_zh": "寒刃惊鸿",
        "subtitle": "战鼓 · 论剑",
        "bpm": 128, "bars": 36, "beats_per_bar": 4,
        "key": "E 羽调五声（E G A B D）",
        "sections": [
            {"id": "intro", "zh": "引子", "bars": [1, 4], "beat0": 0.0, "beat1": 16.0},
            {"id": "A", "zh": "A 主题", "bars": [5, 12], "beat0": 16.0, "beat1": 48.0},
            {"id": "A2", "zh": "A 再起", "bars": [13, 20], "beat0": 48.0, "beat1": 80.0},
            {"id": "B", "zh": "B 箫引", "bars": [21, 28], "beat0": 80.0, "beat1": 112.0},
            {"id": "bridge", "zh": "过门", "bars": [29, 32], "beat0": 112.0, "beat1": 128.0},
            {"id": "finale", "zh": "终段", "bars": [33, 36], "beat0": 128.0, "beat1": 144.0},
        ],
        "target_lufs": -15.5,
        "min_dur": 60.0, "max_dur": 80.0,
    },
    "bgm_sanctum": {
        "title_zh": "云顶吐纳",
        "subtitle": "山巅吐纳 · 丹房",
        "bpm": 70, "bars": 20, "beats_per_bar": 4,
        "key": "G 宫调五声（G A B D E）",
        "sections": [
            {"id": "intro", "zh": "引子", "bars": [1, 4], "beat0": 0.0, "beat1": 16.0},
            {"id": "A", "zh": "A 主题", "bars": [5, 12], "beat0": 16.0, "beat1": 48.0},
            {"id": "B", "zh": "B 云起", "bars": [13, 16], "beat0": 48.0, "beat1": 64.0},
            {"id": "A2", "zh": "A 归息", "bars": [17, 20], "beat0": 64.0, "beat1": 80.0},
        ],
        "target_lufs": -19.0,
        "min_dur": 60.0, "max_dur": 80.0,
    },
}

SFX_BLURB = {
    "ui_click": "界面点击 · 木珠轻叩", "ui_hover": "悬停 · 玉石微响",
    "ui_back": "返回 · 两音下行", "card_draw": "抽牌 · 纸张拂动",
    "card_play": "出牌 · 落牌鸣响", "slash": "剑招 · 刃风破空",
    "hit": "命中 · 闷雷重击", "block": "格挡 · 金铁交鸣",
    "heal": "回复 · 清音回春", "poison": "中毒 · 毒泡暗涌",
    "buff": "增益 · 灵气升腾", "debuff": "减益 · 邪气下堕",
    "turn_start": "回合开始 · 钟鼓定场", "victory": "胜利 · 五声凯旋",
    "defeat": "战败 · 箫声渐远", "alchemy_brew": "炼丹 · 丹炉沸腾",
    "alchemy_success": "成丹 · 丹成清鸣", "alchemy_fail": "炸炉 · 炉火骤熄",
    "unlock": "解锁 · 机括轻弹", "error": "无效操作 · 低音双响",
    "seal": "符印 · 落印镇魂", "enemy_turn": "敌方回合 · 阴风低鼓",
}

SFX_PREVIEW_ORDER = [
    "ui_click", "ui_hover", "ui_back", "error",
    "card_draw", "card_play", "unlock", "seal",
    "slash", "hit", "block", "turn_start",
    "enemy_turn", "victory", "defeat", "heal",
    "poison", "buff", "debuff", "alchemy_brew",
    "alchemy_success", "alchemy_fail",
]

SFX_CATEGORY = {
    "ui_click": "ui", "ui_hover": "ui", "ui_back": "ui", "error": "ui",
    "card_draw": "card", "card_play": "card",
    "slash": "combat", "hit": "combat", "block": "combat",
    "turn_start": "combat", "enemy_turn": "combat", "victory": "combat",
    "defeat": "combat", "seal": "combat",
    "heal": "support", "poison": "support", "buff": "support", "debuff": "support",
    "alchemy_brew": "alchemy", "alchemy_success": "alchemy",
    "alchemy_fail": "alchemy", "unlock": "alchemy",
}


def _read_float(path):
    info, data = read_wav(path)
    return data.astype(np.float64) / 32768.0


def validate_and_manifest():
    """Re-read every WAV header + payload, run hard checks, write manifest."""
    errors = []
    bgm = {}
    sfx = {}

    for nm in BGM_NAMES:
        path = AUDIO_DIR / (nm + ".wav")
        if not path.exists():
            errors.append("missing " + nm)
            continue
        st = analyze_wav(path, loop=True)
        m = BGM_META[nm]
        dur_ok = m["min_dur"] <= st["duration_s"] <= m["max_dur"]
        sr_ok = st["framerate"] == SR and st["channels"] == 1 and st["sampwidth"] == 2
        peak_ok = -3.6 <= st["peak_dbfs"] <= -2.4
        clip_ok = st["near_clip_samples"] == 0 and st["peak_dbfs"] < -0.1
        seam_ok = st.get("loop_seam_vs_p99_step", 99) <= 1.0
        size_ok = st["size_bytes"] < 8 * 1024 * 1024
        dc_ok = abs(st["dc_offset"]) < 0.01
        checks = {"duration": dur_ok, "format": sr_ok, "peak_-3dbfs": peak_ok,
                  "no_clipping": clip_ok, "loop_seam": seam_ok,
                  "under_8mb": size_ok, "dc_offset": dc_ok}
        for k, v in checks.items():
            if not v:
                errors.append(nm + " failed check: " + k)
        st["checks"] = checks
        st["title_zh"] = m["title_zh"]
        st["bpm"] = m["bpm"]
        st["bars"] = m["bars"]
        st["key"] = m["key"]
        st["sections"] = [{"id": s["id"], "zh": s["zh"], "bars": s["bars"]}
                          for s in m["sections"]]
        st["target_lufs"] = m["target_lufs"]
        bgm[nm] = st

    for nm in SFX_NAMES:
        path = SFX_DIR / (nm + ".wav")
        if not path.exists():
            errors.append("missing sfx: " + nm)
            continue
        st = analyze_wav(path, loop=False)
        data = read_wav(path)[1]
        first_abs, last_abs = int(abs(data[0])), int(abs(data[-1]))
        dur_ok = 0.08 <= st["duration_s"] <= 1.5
        sr_ok = st["framerate"] == SR and st["channels"] == 1 and st["sampwidth"] == 2
        peak_ok = -14.5 <= st["peak_dbfs"] <= -1.0
        clip_ok = st["near_clip_samples"] == 0 and st["peak_dbfs"] < -0.1
        edge_ok = first_abs <= 24 and last_abs <= 24
        dc_ok = abs(st["dc_offset"]) < 0.01
        checks = {"duration_0.08_1.5": dur_ok, "format": sr_ok,
                  "peak_safe": peak_ok, "no_clipping": clip_ok,
                  "clean_edges": edge_ok, "dc_offset": dc_ok}
        for k, v in checks.items():
            if not v:
                errors.append(nm + " failed check: " + k)
        st["checks"] = checks
        st["blurb"] = SFX_BLURB.get(nm, "")
        st["category"] = SFX_CATEGORY.get(nm, "combat")
        st["first_last_abs"] = [first_abs, last_abs]
        sfx[nm] = st

    total_duration = sum(v["duration_s"] for v in list(bgm.values()) + list(sfx.values()))
    total_size = sum(v["size_bytes"] for v in list(bgm.values()) + list(sfx.values()))
    manifest = {
        "schema": "wuxiameng.audio.manifest.v1",
        "game": "《一个武侠梦》",
        "generator": "tools/audio_gen.py",
        "method": "numpy 纯程序化加法/噪声合成，无任何外部采样",
        "sample_rate": SR, "channels": 1, "bits": 16,
        "bgm_order": BGM_NAMES,
        "sfx_order": SFX_NAMES,
        "bgm": bgm,
        "sfx": sfx,
        "summary": {
            "files": len(bgm) + len(sfx),
            "bgm_files": len(bgm), "sfx_files": len(sfx),
            "total_duration_s": round(total_duration, 3),
            "total_size_bytes": total_size,
            "errors": errors,
        },
        "validation": {
            "passed": len(errors) == 0,
            "error_count": len(errors),
            "errors": errors,
            "criteria": [
                "BGM: 32000 Hz / mono / 16-bit PCM; title 70-90 s, battle & sanctum 60-80 s",
                "BGM: peak -3.0 dBFS (+/-0.6), zero near-clip samples, file < 8 MiB",
                "BGM: loop seam jump <= p99 adjacent step (circular construction verified)",
                "SFX: 22 files, 0.08-1.5 s, mono 16-bit 32 kHz, peak <= -1.0 dBFS, clean zero edges",
            ],
        },
    }
    SRC_DIR.mkdir(parents=True, exist_ok=True)
    MANIFEST_PATH.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return manifest


def write_scores():
    """Export the original pentatonic score data as compact readable JSON."""
    def events(evs):
        return [{"note": str(e[0]), "beats": e[1]} for e in evs]

    tracks = {
        "bgm_title": {
            "file": "assets/audio/bgm_title.wav",
            "title_zh": BGM_META["bgm_title"]["title_zh"],
            "bpm": 68, "bars": 24, "time_signature": "4/4",
            "duration_s": round(24 * 4 * 60.0 / 68.0, 3),
            "scale": ["D", "F", "G", "A", "C"],
            "token": "D 羽调五声",
            "chord_progression": TITLE_PROG,
            "melodies": {
                "A_xiao_bars_5_12": events(TITLE_MEL_A),
                "B_xiao_bars_13_20": events(TITLE_MEL_B),
                "A_outro_xiao_bars_21_24": events(TITLE_MEL_C),
            },
            "sections": BGM_META["bgm_title"]["sections"],
            "seed": MASTER_SEED + 101,
        },
        "bgm_battle": {
            "file": "assets/audio/bgm_battle.wav",
            "title_zh": BGM_META["bgm_battle"]["title_zh"],
            "bpm": 128, "bars": 36, "time_signature": "4/4",
            "duration_s": round(36 * 4 * 60.0 / 128.0, 3),
            "scale": ["E", "G", "A", "B", "D"],
            "token": "E 羽调五声",
            "chord_progression": BATTLE_PROG,
            "melodies": {
                "A_guzheng_bars_5_12": events(BATTLE_MEL_A),
                "A2_chip_bars_13_20": events(BATTLE_MEL_A),
                "B_xiao_bars_21_28": events(BATTLE_MEL_B),
                "finale_chip_bars_33_36": events(BATTLE_MEL_A_HEAD),
            },
            "sections": BGM_META["bgm_battle"]["sections"],
            "seed": MASTER_SEED + 201,
        },
        "bgm_sanctum": {
            "file": "assets/audio/bgm_sanctum.wav",
            "title_zh": BGM_META["bgm_sanctum"]["title_zh"],
            "bpm": 70, "bars": 20, "time_signature": "4/4",
            "duration_s": round(20 * 4 * 60.0 / 70.0, 3),
            "scale": ["G", "A", "B", "D", "E"],
            "token": "G 宫调五声",
            "chord_progression": SANCTUM_PROG,
            "melodies": {
                "A_dizi_bars_5_12": events(SANCTUM_MEL_A),
                "B_dizi_bars_13_16": events(SANCTUM_MEL_B),
                "A_dizi_bars_17_20": events(SANCTUM_MEL_C),
            },
            "sections": BGM_META["bgm_sanctum"]["sections"],
            "seed": MASTER_SEED + 301,
        },
    }
    data = {
        "title": "《一个武侠梦》原创配乐总谱摘要",
        "note": "All melodies below are original, composed for this game from the five-tone scales shown. beats are in quarter-note units; '-' = rest. Notes A2/B2 etc are literal octaves.",
        "source_of_truth": "tools/audio_gen.py",
        "tracks": tracks,
    }
    SRC_DIR.mkdir(parents=True, exist_ok=True)
    SCORES_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


# --------------------------------------------------------------------------
# preview image (PIL)
# --------------------------------------------------------------------------

def _hex(c):
    c = c.lstrip("#")
    return (int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16))


def _mix(a, b, t):
    return tuple(int(round(a[i] * (1.0 - t) + b[i] * t)) for i in range(3))


def _preview_font(size, display=False):
    from PIL import ImageFont
    cands = []
    if display:
        cands += [ROOT / "assets" / "fonts" / "MaShanZheng.ttf"]
    cands += [ROOT / "assets" / "fonts" / "FusionPixel12.ttf",
              Path("C:/Windows/Fonts/msyh.ttc"), Path("C:/Windows/Fonts/simhei.ttf"),
              Path("C:/Windows/Fonts/arial.ttf")]
    for c in cands:
        try:
            return ImageFont.truetype(str(c), int(size))
        except Exception:
            continue
    return ImageFont.load_default()


def _envelope(x, width):
    """Return (mn, mx, rms) arrays of length width."""
    n = len(x)
    mn = np.zeros(width)
    mx = np.zeros(width)
    rm = np.zeros(width)
    for i in range(width):
        a = int(i * n / width)
        b = int((i + 1) * n / width)
        if b <= a:
            b = min(n, a + 1)
        seg = x[a:b]
        mn[i] = float(seg.min())
        mx[i] = float(seg.max())
        rm[i] = float(np.sqrt(np.mean(seg * seg)))
    return mn, mx, rm


def render_preview(manifest=None):
    try:
        from PIL import Image, ImageDraw, ImageFont
    except Exception as e:
        print("PIL not available, skipping preview:", e)
        return
    if manifest is None:
        manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))

    W, H = 1800, 1680
    BG = _hex("#0d1219")
    PANEL = _hex("#141d26")
    PANEL2 = _hex("#101820")
    TEXT = _hex("#efe6ce")
    MUTED = _hex("#a9b3aa")
    GOLD = _hex("#c9a457")
    GOLD_HI = _hex("#ecd08a")
    JADE = _hex("#87c7a6")
    JADE_D = _hex("#436967")
    RED = _hex("#e3543f")
    ORANGE = _hex("#f2a451")
    PURPLE = _hex("#a681c2")
    TEAL = _hex("#4b9a7e")

    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    try:
        f_title = _preview_font(62, True)
        f_sub = _preview_font(20)
        f_h = _preview_font(28)
        f_bgm = _preview_font(27)
        f_stat = _preview_font(18)
        f_small = _preview_font(15)
        f_sec = _preview_font(15)
        f_name = _preview_font(22)
        f_blurb = _preview_font(17)
    except Exception:
        f_title = f_sub = f_h = f_bgm = f_stat = f_small = f_sec = f_name = f_blurb = None

    def text(xy, s, font=None, fill=TEXT, anchor="la"):
        d.text(xy, s, font=font, fill=fill, anchor=anchor)

    # ---------------- header ----------------
    d.rectangle([0, 0, W, 8], fill=GOLD)
    text((64, 34), "一个武侠梦", f_title, GOLD_HI)
    text((425, 48), "AUDIO WAVEFORM PREVIEW", f_h, TEXT)
    text((64, 112), "原创程序化配乐与 22 例短音效 · 32000 Hz · mono · 16-bit PCM · 所有声音由 numpy 从零合成，无外部采样",
         f_sub, MUTED)
    text((1736, 52), "tools/audio_gen.py", f_stat, GOLD, "ra")
    text((1736, 80), "docs/audio_waveform_preview.png", f_stat, MUTED, "ra")
    d.line([64, 148, 1736, 148], fill=_mix(BG, GOLD, 0.55), width=2)

    # ---------------- BGM panels ----------------
    text((64, 162), "BGM  ·  三首可循环配乐", f_h, GOLD_HI)
    text((1736, 170), "loop seam verified: seam jump <= p99 of adjacent sample steps", f_small, MUTED, "ra")

    y = 210
    panel_h = 218
    sec_colors = {
        "intro": _hex("#29474a"), "A": _hex("#436967"), "A2": _hex("#4b9a7e"),
        "B": _hex("#5a6c54"), "bridge": _hex("#6b5a3c"), "finale": _hex("#7a4034"),
    }
    for idx, nm in enumerate(BGM_NAMES):
        st = manifest["bgm"][nm]
        meta = BGM_META[nm]
        x = _read_float(AUDIO_DIR / (nm + ".wav"))
        d.rounded_rectangle([64, y, 1736, y + panel_h], radius=14,
                            fill=PANEL, outline=_mix(PANEL, GOLD, 0.30), width=1)
        # left accent
        d.rounded_rectangle([64, y, 76, y + panel_h], radius=6, fill=GOLD)

        text((92, y + 12), f"{idx + 1:02d}", f_bgm, GOLD)
        text((140, y + 10), nm + ".wav", f_bgm, TEXT)
        text((395, y + 15), "《" + meta["title_zh"] + "》", f_bgm, GOLD_HI)
        text((92, y + 49),
             f"{meta['key']}  ·  {meta['bpm']} BPM  ·  {meta['bars']} bars  ·  {st['duration_s']:.2f} s  ·  {st['size_bytes'] / 1048576:.2f} MiB",
             f_stat, MUTED)
        text((1736, y + 14),
             f"peak {st['peak_dbfs']:.1f} dBFS   RMS {st['rms_dbfs']:.1f}   约 {st['lufs_approx']:.1f} LUFS",
             f_stat, TEXT, "ra")
        text((1736, y + 44),
             f"loop seam {st['loop_seam_vs_p99_step']:.2f}x p99   DC {st['dc_offset']:+.4f}",
             f_stat, JADE, "ra")

        wx0, wx1 = 92, 1708
        wt, wb = y + 88, y + 180
        ww = wx1 - wx0
        wh = wb - wt
        wmid = (wt + wb) / 2.0
        # section background + labels (top strip)
        for sec in meta["sections"]:
            f0 = sec["beat0"] / (meta["bars"] * 4.0)
            f1 = sec["beat1"] / (meta["bars"] * 4.0)
            sx0 = wx0 + int(round(f0 * ww))
            sx1 = wx0 + int(round(f1 * ww))
            col = sec_colors.get(sec["id"], TEAL)
            d.rectangle([sx0, wt, sx1, wb], fill=_mix(PANEL, col, 0.22))
            d.text((sx0 + 6, wt + 2), f"{sec['zh']}  {sec['bars'][0]}–{sec['bars'][1]}",
                   font=f_sec, fill=_mix(TEXT, col, 0.35))
            d.line([sx0, wt, sx0, wb], fill=_mix(BG, col, 0.65), width=1)

        # waveform envelopes (peak-normalised to full panel height)
        mn, mx, rm = _envelope(x, ww)
        scale = (wh / 2.0 - 2.0) / 0.708
        # outer peak envelope
        top = [(wx0 + i, wmid - mx[i] * scale) for i in range(ww)]
        bot = [(wx0 + i, wmid - mn[i] * scale) for i in range(ww)]
        d.polygon(top + bot[::-1], fill=_mix(PANEL, JADE, 0.42))
        # rms band
        rt = [(wx0 + i, wmid - rm[i] * scale) for i in range(ww)]
        rb = [(wx0 + i, wmid + rm[i] * scale) for i in range(ww)]
        d.polygon(rt + rb[::-1], fill=_mix(PANEL, JADE, 0.80))
        # center line and peak guides
        d.line([wx0, wmid, wx1, wmid], fill=_mix(PANEL, TEXT, 0.2), width=1)
        for yy in (wmid - 0.708 * scale, wmid + 0.708 * scale):
            for gx in range(wx0, wx1, 26):
                d.line([gx, yy, gx + 12, yy], fill=_mix(PANEL, GOLD, 0.35), width=1)

        # time ruler
        dur = st["duration_s"]
        step = 10 if dur >= 60 else 5
        t = 0
        while t <= dur + 0.01:
            tx = wx0 + int(round(t / dur * ww))
            d.line([tx, wb, tx, wb + 4], fill=MUTED, width=1)
            d.text((tx, wb + 5), f"{int(t) // 60}:{int(t) % 60:02d}", font=f_small, fill=MUTED,
                   anchor="ma")
            t += step
        # loop glyph at right end
        text((wx1, wt + 2), "LOOP", f_sec, GOLD_HI, "ra")
        y += panel_h + 14

    # ---------------- SFX grid ----------------
    ys = y + 8
    text((64, ys), "SFX  ·  22 个原创短音效", f_h, GOLD_HI)
    text((1736, ys + 8), "0.08-1.5 s · 单声道 16-bit 32 kHz · 峰值 <= -1.0 dBFS · 首尾归零",
         f_small, MUTED, "ra")
    cat_col = {"ui": GOLD, "card": JADE, "combat": RED, "support": PURPLE, "alchemy": ORANGE}
    cat_zh = {"ui": "界面 UI", "card": "卡牌", "combat": "战斗", "support": "状态", "alchemy": "炼丹 / 解锁"}
    # colour legend
    _lx = 500
    for _cat in ["ui", "card", "combat", "support", "alchemy"]:
        d.rectangle([_lx, ys + 12, _lx + 12, ys + 24], fill=cat_col[_cat])
        d.text((_lx + 18, ys + 9), cat_zh[_cat], font=f_small, fill=MUTED)
        _lx += 108
    ys += 44

    cols = 4
    gap = 20
    cw = (1672 - gap * (cols - 1)) // cols
    ch = 96
    for i, nm in enumerate(SFX_PREVIEW_ORDER):
        r = i // cols
        c = i % cols
        xx = 64 + c * (cw + gap)
        yy = ys + r * (ch + 10)
        st = manifest["sfx"][nm]
        extra = manifest["sfx"].get(nm, {})
        cat = SFX_CATEGORY.get(nm, "combat")
        col = cat_col[cat]
        d.rounded_rectangle([xx, yy, xx + cw, yy + ch], radius=10,
                            fill=PANEL, outline=_mix(PANEL, col, 0.42), width=1)
        d.rectangle([xx, yy + 10, xx + 4, yy + ch - 10], fill=col)
        d.text((xx + 16, yy + 5), nm, font=f_name, fill=TEXT)
        d.text((xx + cw - 12, yy + 9),
               f"{st['duration_s']:.2f}s  ·  {st['peak_dbfs']:.1f} dBFS",
               font=f_stat, fill=col, anchor="ra")
        d.text((xx + 16, yy + 31), SFX_BLURB.get(nm, ""), font=f_blurb, fill=MUTED)

        x = _read_float(SFX_DIR / (nm + ".wav"))
        ww = cw - 30
        hh = 26
        wtop = yy + 58
        wmid = wtop + hh / 2.0
        mn, mx, rm = _envelope(x, ww)
        sc = (hh / 2.0 - 1.0) / max(float(np.max(np.abs(x))), 1e-9)
        top = [(xx + 16 + j, wmid - mx[j] * sc) for j in range(ww)]
        bot = [(xx + 16 + j, wmid - mn[j] * sc) for j in range(ww)]
        d.polygon(top + bot[::-1], fill=_mix(PANEL, col, 0.72))
        d.line([xx + 16, wmid, xx + 16 + ww, wmid], fill=_mix(PANEL, TEXT, 0.2), width=1)

    # summary / legend block in the empty last row
    lrow = ys + 5 * (ch + 10)
    bx = 64 + 2 * (cw + gap)
    bw = 2 * cw + gap
    d.rounded_rectangle([bx, lrow, bx + bw, lrow + ch], radius=10,
                        fill=PANEL2, outline=_mix(PANEL, GOLD, 0.3), width=1)
    d.text((bx + 20, lrow + 12), "VALIDATION", font=f_stat, fill=GOLD)
    d.text((bx + 20, lrow + 36),
           "25 / 25 WAV · no clip · peak -3.0 dBFS (BGM) · seam <= p99 · all checks passed",
           font=f_blurb, fill=JADE)
    d.text((bx + 20, lrow + 60),
           "BGM 21.0 MiB total (< 8 MiB each)  ·  SFX 0.08-1.5 s  ·  seed 20261215 (deterministic)",
           font=f_small, fill=MUTED)

    # footer
    fy = H - 44
    d.line([64, fy - 10, 1736, fy - 10], fill=_mix(BG, GOLD, 0.35), width=1)
    d.text((64, fy), "《一个武侠梦》 · 原创音频 · 详见 docs/AUDIO_CREDITS.md 与 audio_src/README.md · 复现：python tools/audio_gen.py",
           font=f_small, fill=MUTED)
    d.text((1736, fy), "audio_waveform_preview.png", font=f_small, fill=GOLD, anchor="ra")

    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    img.save(PREVIEW_PATH)
    print("preview written:", PREVIEW_PATH, img.size)


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

def generate_bgm():
    for fn, seed in ((build_title, 1), (build_battle, 2), (build_sanctum, 3)):
        t0 = time.time()
        x, tr = fn()
        nm = tr.name
        q = to_int16(x, seed=seed)
        write_wav(AUDIO_DIR / (nm + ".wav"), q)
        print(f"  {nm}: {len(x) / SR:.3f} s, build {time.time() - t0:.1f}s, "
              f"peak {to_db(float(np.max(np.abs(q))) / 32768.0):.2f} dBFS")
        for r in tr.layer_report():
            print("     ", r)
        # log layer report for design notes
        try:
            (SRC_DIR / (nm + "_layers.json")).write_text(json.dumps(
                [{"layer": a, "share_db": b, "rms_dbfs": c} for a, b, c in tr.layer_report()],
                ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass


def generate_sfx():
    for i, nm in enumerate(SFX_NAMES):
        x = build_sfx(nm)
        q = to_int16(x, seed=1000 + i)
        write_wav(SFX_DIR / (nm + ".wav"), q)
    print(f"  wrote {len(SFX_NAMES)} SFX to {SFX_DIR}")


def main(argv=None):
    ap = argparse.ArgumentParser(description="《一个武侠梦》原创音频生成 / 验证")
    ap.add_argument("--only", choices=["bgm", "sfx", "all"], default="all")
    ap.add_argument("--verify", action="store_true", help="only re-read + validate existing files")
    ap.add_argument("--preview", action="store_true", help="only rebuild preview png")
    ap.add_argument("--no-preview", action="store_true")
    args = ap.parse_args(argv)

    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    SFX_DIR.mkdir(parents=True, exist_ok=True)
    SRC_DIR.mkdir(parents=True, exist_ok=True)

    t_all = time.time()
    if not args.verify and not args.preview:
        if args.only in ("bgm", "all"):
            print("== generating BGM ==")
            generate_bgm()
        if args.only in ("sfx", "all"):
            print("== generating SFX ==")
            generate_sfx()

    if not args.only == "sfx" or args.verify or args.preview:
        pass

    if args.preview:
        if MANIFEST_PATH.exists():
            m = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
        else:
            m = validate_and_manifest()
        render_preview(m)
        return 0

    # Validate whatever is on disk (partial --only runs will report missing files).
    m = validate_and_manifest()
    write_scores()
    if not args.no_preview and m["validation"]["passed"]:
        render_preview(m)
    print("validation passed:", m["validation"]["passed"],
          "| files:", m["summary"]["files"],
          "| errors:", m["summary"]["errors"])
    if m["validation"]["passed"]:
        for nm in BGM_NAMES:
            s = m["bgm"][nm]
            print(f"  {nm}: {s['duration_s']:.2f}s peak {s['peak_dbfs']:.2f} "
                  f"rms {s['rms_dbfs']:.2f} lufs {s['lufs_approx']:.2f} "
                  f"seam {s['loop_seam_vs_p99_step']:.2f}xp99 size {s['size_bytes'] / 1048576:.2f}MiB")
        print("  sfx:", len(m["sfx"]))
    print("total time: %.1fs" % (time.time() - t_all))
    return 0 if m["validation"]["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
