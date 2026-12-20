"""Synth voices and drums shared by the music and SFX generators.

Each function returns a mono (n,) or stereo (n, 2) float array starting at t=0.
"""
import numpy as np

from dsp import (SR, ns, timeline, cents, saw, sine, triangle, noise, pink, lp, hp, bp,
                 sweep, formant, adsr, expdecay, env_points, fade, softclip)

VOWELS = {
    "a": [(800, 80, 1.0), (1150, 90, 0.50), (2900, 120, 0.25), (3900, 130, 0.10)],
    "o": [(450, 70, 1.0), (800, 80, 0.40), (2830, 100, 0.10), (3500, 120, 0.05)],
    "u": [(325, 50, 1.0), (700, 60, 0.25), (2530, 170, 0.06)],
    "e": [(400, 60, 1.0), (1700, 80, 0.30), (2600, 120, 0.20), (3200, 120, 0.10)],
    "i": [(290, 50, 1.0), (1870, 90, 0.20), (2800, 100, 0.15)],
    # male "grunt"/"uh"
    "uh": [(600, 90, 1.0), (1040, 100, 0.45), (2250, 120, 0.15)],
}


# --------------------------------------------------------------------------- tonal voices

def pluck(f, dur, rng, bright=0.5, decay=1.2, pos=0.17, inharm=2e-4):
    """Additive plucked string (harp / dark dulcimer). Upper partials die faster."""
    n = ns(dur)
    t = timeline(n)
    y = np.zeros(n)
    kmax = int(min(30, 10000 / f))
    for k in range(1, kmax + 1):
        fk = f * k * np.sqrt(1 + inharm * k * k)
        amp = abs(np.sin(np.pi * k * pos)) / k ** (1.6 - bright)
        tau = decay / (1 + 0.45 * (k - 1) * (1.2 - bright))
        y += amp * np.sin(2 * np.pi * fk * t + rng.uniform(0, 2 * np.pi)) * np.exp(-t / tau)
    y += bp(noise(n, rng), f * 2, min(f * 8, 15000)) * expdecay(n, 0.006) * 0.4 * bright
    y *= np.clip(t / 0.0015, 0, 1)
    return fade(y / 3.0, 0, 0.03)


def bell(f, dur, rng, ratio=3.5, index=3.0, decay=2.5, detune=0.6):
    """Two-operator FM bell with an inharmonic secondary partial."""
    n = ns(dur)
    t = timeline(n)
    idx = index * np.exp(-t / (decay * 0.25))
    out = np.zeros(n)
    for d, g in ((0.0, 1.0), (detune, 0.6)):
        fc = f + d
        out += g * np.sin(2 * np.pi * fc * t + idx * np.sin(2 * np.pi * fc * ratio * t))
    out += 0.35 * np.sin(2 * np.pi * f * 2.76 * t) * np.exp(-t / (decay * 0.35))
    out += 0.15 * np.sin(2 * np.pi * f * 5.4 * t) * np.exp(-t / (decay * 0.12))
    out *= np.exp(-t / decay) * np.clip(t / 0.001, 0, 1)
    return fade(out / 2.2, 0, 0.05)


def supersaw(f, n, rng, voices=5, spread=14.0, vib=0.0, vib_rate=5.0):
    y = np.zeros(n)
    t = timeline(n)
    for v in range(voices):
        c = spread * (v / max(voices - 1, 1) * 2 - 1) + rng.uniform(-2, 2)
        fm = f * cents(c) * (1 + vib * np.sin(2 * np.pi * (vib_rate + rng.uniform(-0.5, 0.5)) * t
                                               + rng.uniform(0, 6.28)))
        y += saw(fm, n, rng.uniform())
    return y / np.sqrt(voices)


def pad(f, dur, rng, cutoff=1200.0, attack=1.5, release=2.0, voices=5, spread=14.0, warmth=0.5):
    """Wide detuned saw pad, stereo."""
    n = ns(dur)
    chans = []
    for _ in range(2):
        y = supersaw(f, n, rng, voices, spread)
        y = lp(y, cutoff, 4) * (1 - warmth * 0.5) + warmth * sine(f, n, rng.uniform()) * 0.5
        chans.append(y)
    env = adsr(n, attack, 0.5, 0.85, release)
    return np.stack(chans, axis=1) * env[:, None] * 0.35


def drone(f, dur, rng, cutoff=500.0, lfo=0.07, attack=3.0, release=3.0, depth=0.5):
    """Dark breathing drone: detuned saws + sub sine, slowly swept low-pass, stereo."""
    n = ns(dur)
    t = timeline(n)
    chans = []
    for c in range(2):
        y = supersaw(f, n, rng, 4, 9.0) * 0.6 + saw(2 * f * cents(3), n, rng.uniform()) * 0.3
        fc = cutoff * (1 + depth * np.sin(2 * np.pi * lfo * t + c * 1.3 + rng.uniform(0, 6.28)))
        y = sweep(y, fc, 1.2, "lp", 256)
        y += sine(f, n, rng.uniform()) * 0.6
        chans.append(y)
    env = adsr(n, attack, 0.1, 1.0, release)
    return np.stack(chans, axis=1) * env[:, None] * 0.3


def choir(f, dur, rng, vowel="o", voices=4, attack=0.8, release=1.5, breath=0.06, stereo=True):
    """Formant-filtered ensemble of vibrato saws ("ooh"/"aah" choir)."""
    n = ns(dur)
    t = timeline(n)
    chans = []
    for _ in range(2 if stereo else 1):
        src = np.zeros(n)
        for v in range(voices):
            vib = 1 + 0.006 * np.sin(2 * np.pi * rng.uniform(4.6, 5.6) * t + rng.uniform(0, 6.28)) \
                * np.clip(t / 0.6, 0, 1)
            src += saw(f * cents(rng.uniform(-9, 9)) * vib, n, rng.uniform())
        src = lp(src, 5000, 2) + breath * hp(noise(n, rng), 1500)
        chans.append(formant(src, VOWELS[vowel]) * 0.5)
    env = adsr(n, attack, 0.3, 0.9, release)
    y = np.stack(chans, axis=1) if stereo else chans[0][:, None]
    y = y * env[:, None] / np.sqrt(voices)
    return y if stereo else y[:, 0]


def flute(f, dur, rng, vib=0.008, attack=0.12, release=0.4, breath=0.12):
    """Breathy sine lead with delayed vibrato (dark wooden flute)."""
    n = ns(dur)
    t = timeline(n)
    v = 1 + vib * np.sin(2 * np.pi * 5.2 * t) * np.clip((t - 0.25) / 0.4, 0, 1)
    y = sine(f * v, n) + 0.22 * sine(2 * f * v, n) + 0.08 * sine(3 * f * v, n)
    y += breath * bp(noise(n, rng), f * 1.5, f * 4) * (0.5 + 0.5 * expdecay(n, 0.08))
    return y * adsr(n, attack, 0.2, 0.85, release) * 0.5


def bass(f, dur, rng, cutoff=600.0, decay=0.5):
    n = ns(dur)
    env_f = cutoff * (0.4 + 2.0 * np.exp(-timeline(n) / 0.08))
    y = sweep(saw(f, n, rng.uniform()), env_f, 1.0, "lp", 64) * 0.6 + sine(f, n) * 0.7
    return y * adsr(n, 0.004, decay, 0.6, 0.08) * 0.6


def strings(f, dur, rng, cutoff=2200.0, attack=0.01, release=0.08, stereo_spread=0.4):
    """Short bowed staccato, stereo."""
    n = ns(dur)
    t = timeline(n)
    chans = []
    for _ in range(2):
        y = supersaw(f, n, rng, 3, 8.0)
        fc = cutoff * (0.5 + 0.8 * np.exp(-t / 0.05))
        y = sweep(y, fc, 0.8, "lp", 64)
        chans.append(y)
    env = adsr(n, attack, 0.06, 0.7, release)
    return np.stack(chans, axis=1) * env[:, None] * 0.35


def brass(f, dur, rng, cutoff=1800.0, attack=0.04, release=0.15, scoop=-40.0, growl=0.0):
    """Low brass / war-horn: saws with an opening filter and a pitch scoop."""
    n = ns(dur)
    t = timeline(n)
    fm = f * cents(scoop * np.exp(-t / 0.05))
    if growl:
        fm = fm * (1 + growl * np.sin(2 * np.pi * 31 * t))
    y = supersaw(fm, n, rng, 3, 6.0)
    fc = cutoff * (0.25 + 0.75 * np.clip(t / 0.09, 0, 1)) * (1 - 0.25 * np.clip((t - 0.1) / 0.6, 0, 1))
    y = sweep(y, fc, 1.1, "lp", 64)
    return softclip(y * adsr(n, attack, 0.2, 0.8, release), 1.5) * 0.5


# --------------------------------------------------------------------------- percussion

def taiko(rng, f0=120.0, f1=50.0, dur=1.3, skin=0.5):
    n = ns(dur)
    t = timeline(n)
    pitch = f1 + (f0 - f1) * np.exp(-t / 0.035)
    y = sine(pitch, n) * np.exp(-t / 0.32)
    y += 0.3 * sine(pitch * 1.59, n) * np.exp(-t / 0.10)
    y += skin * lp(noise(n, rng), 1200) * np.exp(-t / 0.03)
    y += 0.15 * bp(noise(n, rng), 2000, 6000) * np.exp(-t / 0.006)
    return fade(softclip(y * 1.2, 1.3), 0.0005, 0.05)


def frame_drum(rng, dur=0.7):
    return taiko(rng, 190.0, 95.0, dur, 0.7) * 0.7


def heartbeat(rng, gap=0.22):
    n = ns(0.9)
    t = timeline(n)
    def thump(level):
        p = 38 + 30 * np.exp(-t / 0.03)
        return level * sine(p, n) * np.exp(-t / 0.12) * np.clip(t / 0.004, 0, 1)
    y = thump(1.0)
    y[ns(gap):] += thump(0.7)[:n - ns(gap)]
    return fade(lp(y, 300), 0, 0.05)


def rim(rng, f=1700.0):
    n = ns(0.12)
    t = timeline(n)
    y = bp(noise(n, rng), f * 0.8, f * 1.6) * np.exp(-t / 0.012)
    y += 0.5 * sine(f * 0.47, n) * np.exp(-t / 0.02)
    return fade(y, 0, 0.01)


def shaker(rng, dur=0.14):
    n = ns(dur)
    t = timeline(n)
    env = np.clip(t / 0.012, 0, 1) * np.exp(-np.maximum(t - 0.012, 0) / 0.035)
    return hp(noise(n, rng), 6000, 2) * env * 0.8


def metal(rng, f=420.0, dur=1.2, decay=0.5):
    """Inharmonic struck metal (anvil / chain / gong-ish)."""
    n = ns(dur)
    t = timeline(n)
    y = np.zeros(n)
    for r, g, d in ((1.0, 1.0, 1.0), (2.41, 0.6, 0.6), (3.87, 0.45, 0.45), (5.31, 0.3, 0.3), (6.93, 0.2, 0.2)):
        y += g * np.sin(2 * np.pi * f * r * t + rng.uniform(0, 6.28)) * np.exp(-t / (decay * d))
    y += 0.4 * hp(noise(n, rng), 3000) * np.exp(-t / 0.01)
    return fade(y * np.clip(t / 0.0005, 0, 1) / 2.0, 0, 0.05)


def swell(rng, dur=2.0, lo=800.0, hi=9000.0):
    """Reverse-cymbal style riser."""
    n = ns(dur)
    t = timeline(n)
    x = t / (n / SR)
    y = sweep(noise(n, rng), lo * (hi / lo) ** x, 1.5, "bp", 64)
    y += 0.3 * hp(noise(n, rng), 6000)
    return y * x ** 3 * 0.8


def boom(rng, dur=2.0, f0=70.0, f1=28.0):
    n = ns(dur)
    t = timeline(n)
    p = f1 + (f0 - f1) * np.exp(-t / 0.15)
    y = sine(p, n) * np.exp(-t / 0.6)
    y += 0.6 * lp(noise(n, rng), 400, 2) * np.exp(-t / 0.25)
    return fade(softclip(y * 1.5, 1.2), 0.001, 0.1)


def whoosh(rng, dur, f_start, f_end, q=1.2, shape=None, brown=True):
    """Band-pass swept noise (air / cloth / blade movement)."""
    n = ns(dur)
    t = timeline(n)
    x = t / (n / SR)
    src = pink(n, rng) if brown else noise(n, rng)
    fc = f_start * (f_end / f_start) ** x
    y = sweep(src, fc, q, "bp", 32)
    env = np.sin(np.pi * x) ** 2 if shape is None else shape
    return y * env


def glottal(f, n, rng, jitter=0.01, breath=0.15):
    """Crude voiced source for synthetic grunts/shouts."""
    f = np.broadcast_to(np.asarray(f, dtype=float), (n,))
    jit = 1 + jitter * lp(rng.standard_normal(n), 30) * 8
    src = lp(saw(f * jit, n, rng.uniform()), 3500, 2) + breath * noise(n, rng)
    return src
