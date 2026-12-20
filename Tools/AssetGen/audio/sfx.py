"""Sound-effect recipes. Each recipe returns a float array (mono or stereo).

Durations follow the original 2019 clips closely so any gameplay timing that was
tuned against them still lines up.
"""
import numpy as np

import instruments as ins
from dsp import (SR, ns, timeline, cents, db, saw, sine, noise, pink, lp, hp, bp, sweep, formant,
                 adsr, expdecay, env_points, fade, softclip, make_ir, reverb, pan, as_stereo,
                 mix_into, circ_add, circ_convolve)


def _fit(x, dur, fout=0.04):
    """Trim/pad to an exact duration and fade the end."""
    n = ns(dur)
    if len(x) < n:
        pad = np.zeros((n - len(x),) + x.shape[1:])
        x = np.concatenate([x, pad])
    return fade(x[:n], 0.0005, fout)


def _room(rng, t60, stereo=True, damp=4000.0):
    return make_ir(rng, t60=t60, predelay=0.01, damp=damp, stereo=stereo)


def _crackle(n, rng, density=120.0, lo=1500.0, hi=7000.0):
    """Sparse random impulses -> fire crackle / ice fracture texture."""
    imp = np.zeros(n)
    k = rng.poisson(density * n / SR)
    imp[rng.integers(0, n, k)] = rng.uniform(-1, 1, k) ** 3 * 4
    return bp(imp, lo, hi)


def _bubbles(n, rng, rate, base_hz, spread=0.5, chirp=1.8):
    """Short upward-chirping sine blips (liquid gurgles)."""
    y = np.zeros(n)
    t = 0.0
    while True:
        t += rng.exponential(1.0 / rate)
        i = ns(t)
        if i >= n:
            break
        bh = base_hz[i] if np.ndim(base_hz) else base_hz
        f = bh * 2 ** rng.uniform(-spread, spread)
        d = ns(rng.uniform(0.02, 0.06))
        tt = timeline(d)
        blip = np.sin(2 * np.pi * np.cumsum(f * (1 + chirp * tt / tt[-1])) / SR) * np.exp(-tt / (d / SR / 3))
        mix_into(y, blip * rng.uniform(0.3, 1.0), i)
    return y


# --------------------------------------------------------------------------- enemies

def alarm():
    """12 s seamless loop: castle war-horn two-tone call + bell clang, 1 call per second."""
    rng = np.random.default_rng(101)
    L = ns(12.0)
    buf = np.zeros((L, 2))
    for k in range(12):
        t0 = ns(k * 1.0)
        lo = ins.brass(392.0, 0.30, rng, cutoff=2600, attack=0.015, release=0.06, scoop=-60, growl=0.004)
        hi = ins.brass(622.3, 0.55, rng, cutoff=3200, attack=0.015, release=0.10, scoop=-80, growl=0.004)
        oct_lo = ins.brass(196.0, 0.30, rng, cutoff=1500, attack=0.02, release=0.06, scoop=-60)
        oct_hi = ins.brass(311.1, 0.55, rng, cutoff=1800, attack=0.02, release=0.10, scoop=-80)
        circ_add(buf, pan(lo + 0.6 * oct_lo, -0.15), t0)
        circ_add(buf, pan(hi + 0.6 * oct_hi, 0.15), t0 + ns(0.27))
        clang = ins.metal(rng, 523.0 if k % 2 == 0 else 466.0, 1.0, 0.35) * 0.55
        circ_add(buf, pan(clang, 0.3 if k % 2 else -0.3), t0)
        circ_add(buf, pan(ins.taiko(rng, 140, 60, 0.6, 0.4) * 0.5, 0.0), t0)
    wet = circ_convolve(buf, _room(rng, 1.3))
    return buf + 0.28 * wet


def guard_hurt():
    rng = np.random.default_rng(102)
    n = ns(0.52)
    t = timeline(n)
    f = 175 * np.exp(-t / 0.6) * (1 + 0.03 * np.sin(2 * np.pi * 7 * t))
    v = formant(ins.glottal(f, n, rng, 0.02, 0.25), ins.VOWELS["uh"])
    v *= env_points([(0, 0), (0.07, 0), (0.12, 1.0), (0.22, 0.8), (0.38, 0.25), (0.5, 0)], n)
    hit = lp(noise(n, rng), 900) * expdecay(n, 0.03) * 1.2
    hit += ins.metal(rng, 1250, 0.52, 0.12)[:n] * 0.25
    hit = np.roll(hit, ns(0.03))
    return softclip(v * 2.2, 1.5) + hit


def guard_surprise():
    rng = np.random.default_rng(103)
    n = ns(0.45)
    t = timeline(n)
    f = 135 + 125 * np.clip((t - 0.05) / 0.25, 0, 1) ** 0.6
    src = ins.glottal(f, n, rng, 0.012, 0.3)
    v = formant(src, ins.VOWELS["a"]) * env_points([(0, 0), (0.05, 0), (0.1, 0.7), (0.2, 1.0), (0.33, 0.9), (0.42, 0)], n)
    # a short "!" sting so the alert reads over music
    sting = ins.bell(1046.5, 0.45, rng, ratio=2.0, index=2.0, decay=0.18)[:n] * 0.35
    stab = np.zeros(n)
    stab[:ns(0.3)] = ins.strings(261.6, 0.3, rng, 3500)[:, 0] * 0.6
    return softclip(v * 2.0, 1.4) + sting + stab


def corrupted_guard_death():
    rng = np.random.default_rng(104)
    n = ns(2.04)
    t = timeline(n)
    f = 45 + 75 * np.exp(-t / 0.5)
    src = ins.glottal(f, n, rng, 0.05, 0.5)
    a = formant(src, ins.VOWELS["a"])
    u = formant(src, ins.VOWELS["u"])
    x = np.clip(t / 1.2, 0, 1)
    voice = a * (1 - x) + u * x
    voice = voice * (0.6 + 0.4 * np.sin(2 * np.pi * 33 * t))  # ring-mod growl
    sub = ins.glottal(f / 2, n, rng, 0.05, 0.2) * 0.5
    voice = softclip((voice + lp(sub, 400)) * 3.0, 2.0)
    voice *= env_points([(0, 0), (0.02, 1.0), (0.3, 0.7), (0.9, 0.45), (1.4, 0.15), (1.9, 0)], n)
    # demonic essence dissipating
    ess = ins.whoosh(rng, 2.04, 3000, 250, 2.0, env_points([(0, 0), (0.3, 0.6), (1.0, 0.4), (2.0, 0)], n))
    ess = ess * (0.5 + 0.5 * np.sin(2 * np.pi * 9 * t))
    stereo = pan(voice, 0) + pan(ess * 1.5, -0.4) + pan(np.roll(ess, ns(0.05)) * 1.5, 0.4)
    stereo += pan(ins.boom(rng, 2.04, 90, 35) * 0.5, 0)
    return reverb(stereo, _room(rng, 1.1), 0.3)


# --------------------------------------------------------------------------- items

def door():
    """Heavy iron-banded wooden door: short creak, thud and latch clank."""
    rng = np.random.default_rng(105)
    n = ns(0.49)
    t = timeline(n)
    rate = 55 + 60 * np.sin(np.pi * np.clip(t / 0.26, 0, 1))
    ph = np.cumsum(rate) / SR
    imp = np.diff(np.floor(ph), prepend=0) * rng.uniform(0.5, 1.0, n)
    creak = formant(imp, [(620, 50, 1.0), (1350, 80, 0.7), (2900, 150, 0.3)]) * 6
    creak = creak / np.abs(creak).max() * env_points([(0, 0), (0.02, 0.7), (0.2, 1.0), (0.27, 0)], n)
    thud = np.zeros(n)
    mix_into(thud, ins.taiko(rng, 110, 55, 0.3, 0.9) * 1.1, ns(0.27))
    mix_into(thud, lp(noise(ns(0.15), rng), 700) * expdecay(ns(0.15), 0.03) * 0.8, ns(0.27))
    clank = np.zeros(n)
    mix_into(clank, ins.metal(rng, 780, 0.2, 0.06) * 0.6, ns(0.30))
    mix_into(clank, ins.metal(rng, 1130, 0.15, 0.04) * 0.4, ns(0.335))
    dry = creak * 0.7 + thud + clank
    return reverb(dry, _room(rng, 0.6, stereo=False), 0.2)


def use_button():
    """Stone pressure-plate / lever: click, clunk, settle."""
    rng = np.random.default_rng(106)
    n = ns(0.24)
    y = np.zeros(n)
    mix_into(y, ins.rim(rng, 2600) * 0.8, 0)
    mix_into(y, ins.metal(rng, 520, 0.12, 0.035) * 0.7, ns(0.05))
    mix_into(y, lp(noise(ns(0.08), rng), 500) * expdecay(ns(0.08), 0.02) * 1.2, ns(0.05))
    mix_into(y, ins.rim(rng, 3300) * 0.35, ns(0.15))
    return reverb(y, _room(rng, 0.4, stereo=False), 0.15)


# --------------------------------------------------------------------------- player

def player_hurt():
    rng = np.random.default_rng(107)
    n = ns(2.05)
    t = timeline(n)
    hit = ins.taiko(rng, 160, 70, 0.5, 1.0)
    crack = hp(noise(ns(0.08), rng), 1500) * expdecay(ns(0.08), 0.012)
    gasp = formant(ins.glottal(220 * np.exp(-timeline(ns(0.25)) / 0.5), ns(0.25), rng, 0.02, 0.9),
                   ins.VOWELS["a"]) * env_points([(0, 0), (0.02, 1), (0.25, 0)], ns(0.25)) * 0.6
    y = np.zeros(n)
    mix_into(y, hit, 0)
    mix_into(y, crack * 0.8, 0)
    mix_into(y, gasp, ns(0.015))
    # the shadow form shivers: a faint dissonant ringing that fades out
    ring = (sine(1480, n) + 0.7 * sine(1568, n)) * 0.05 * env_points([(0, 0), (0.1, 1), (1.9, 0)], n, "lin") ** 2
    y += ring * (0.6 + 0.4 * np.sin(2 * np.pi * 6 * t))
    return reverb(y, _room(rng, 1.0, stereo=False), 0.25)


def player_death():
    rng = np.random.default_rng(108)
    n = ns(2.54)
    t = timeline(n)
    f = 330 * 2 ** (-np.clip(t / 2.2, 0, 1) * 1.0) * (1 + 0.012 * np.sin(2 * np.pi * 5.5 * t))
    wail = np.zeros((n, 2))
    for c, d in ((0, -10), (1, 9)):
        src = ins.glottal(f * cents(d), n, rng, 0.01, 0.3)
        wail[:, c] = formant(src, ins.VOWELS["o"]) + 0.5 * formant(ins.glottal(f * 1.5 * cents(-d), n, rng, 0.01, 0.2), ins.VOWELS["u"])
    wail *= env_points([(0, 0), (0.15, 1.0), (1.0, 0.8), (2.0, 0.35), (2.45, 0)], n)[:, None]
    dissolve = ins.whoosh(rng, 2.54, 5000, 300, 1.4, env_points([(0, 0), (0.4, 1), (2.4, 0)], n))
    y = wail * 1.2 + pan(dissolve * 1.6, -0.3) + pan(np.roll(dissolve, ns(0.07)) * 1.6, 0.3)
    y += pan(ins.boom(rng, 2.54, 80, 30) * 0.9, 0)
    y += pan(ins.bell(196.0, 2.54, rng, 1.41, 2.0, 1.2) * 0.25, 0)
    return reverb(y, _room(rng, 1.6), 0.35)


def swipe():
    rng = np.random.default_rng(109)
    n = ns(0.16)
    t = timeline(n)
    shape = (t / t[-1]) ** 0.7 * np.exp(-((t / t[-1]) / 0.55) ** 3)
    y = ins.whoosh(rng, 0.16, 700, 5000, 1.0, shape / shape.max(), brown=False)
    shing = hp(noise(n, rng), 5000) * env_points([(0, 0), (0.06, 0.3), (0.16, 0)], n)
    return y * 2 + shing


# --------------------------------------------------------------------------- powers

def extreme_force():
    rng = np.random.default_rng(110)
    n = ns(2.05)
    t = timeline(n)
    inhale = ins.whoosh(rng, 0.2, 300, 2500, 1.5, env_points([(0, 0), (0.18, 1), (0.2, 0)], ns(0.2)))
    blast_env = env_points([(0, 0), (0.18, 0), (0.2, 1), (0.9, 0.8), (1.4, 0.15), (2.0, 0)], n)
    wind = sweep(pink(n, rng), 2500 * (0.08) ** np.clip((t - 0.2) / 1.4, 0, 1), 0.9, "lp", 64)
    wind = softclip(wind * 1.5, 1.2) * blast_env
    roar = sweep(noise(n, rng), 1200 * 2 ** (-np.clip(t - 0.2, 0, 2) * 1.5), 3.0, "bp", 64) * blast_env
    y = np.zeros((n, 2))
    mix_into(y, pan(inhale * 0.8, 0), 0)
    mix_into(y, pan(ins.boom(rng, 1.8, 110, 30) * 1.3, 0), ns(0.19))
    y += pan(wind * 0.9, -0.5) + pan(np.roll(wind, ns(0.013)) * 0.9, 0.5) + pan(roar * 0.6, 0)
    mix_into(y, pan(hp(noise(ns(0.1), rng), 800) * expdecay(ns(0.1), 0.02), 0), ns(0.19))
    return reverb(y, _room(rng, 1.2), 0.25)


def _fire_layer(rng, n, env, roar_fc=900.0):
    t = timeline(n)
    roar = lp(pink(n, rng), roar_fc, 2) * 1.5
    roar = roar * (0.7 + 0.3 * lp(np.abs(noise(n, rng)), 18) * 4)
    return (softclip(roar, 1.5) + _crackle(n, rng, 160) * 0.6) * env


def hellfire_blast_short():
    """Used in-game (asset 'Hellfire Blast1'): immediate fireball detonation, ~1.2 s."""
    rng = np.random.default_rng(111)
    n = ns(1.205)
    t = timeline(n)
    y = np.zeros((n, 2))
    whoomph = ins.whoosh(rng, 0.5, 180, 1800, 1.2, env_points([(0, 0), (0.05, 1), (0.5, 0)], ns(0.5)))
    mix_into(y, pan(whoomph * 1.4, 0), 0)
    mix_into(y, pan(ins.boom(rng, 1.2, 95, 30) * 1.3, 0), ns(0.03))
    mix_into(y, pan(hp(noise(ns(0.12), rng), 1200) * expdecay(ns(0.12), 0.02) * 1.2, 0), ns(0.03))
    env = env_points([(0, 0), (0.05, 1), (0.3, 0.7), (0.8, 0.15), (1.2, 0)], n)
    y += pan(_fire_layer(rng, n, env), -0.4) + pan(_fire_layer(rng, n, env), 0.4)
    return reverb(y, _room(rng, 0.9), 0.25)


def hellfire_blast_long():
    """Unused variant (asset 'Hellfire Blast'): conjured charge-up then detonation, ~2.0 s."""
    rng = np.random.default_rng(112)
    n = ns(2.0)
    t = timeline(n)
    charge = env_points([(0, 0), (0.75, 1), (0.82, 0)], n)
    rise = sweep(pink(n, rng), 150 * 2 ** (np.clip(t / 0.8, 0, 1) * 4), 2.0, "bp", 64) * charge
    rise = rise / np.abs(rise).max() * 0.5
    crack = _crackle(n, rng, 150) * charge ** 2
    crack = crack / np.abs(crack).max() * 0.35
    rumble = lp(pink(n, rng), 120, 2) * charge
    rumble = rumble / np.abs(rumble).max() * 0.4
    y = pan(rise, -0.2) + pan(np.roll(rise, ns(0.01)), 0.2) + pan(crack + rumble, 0.0)
    det = hellfire_blast_short()
    mix_into(y, det[:n - ns(0.8)] / np.abs(det).max(), ns(0.8))
    return y


def _morph_voice(rng, n, f, seq, stereo_detune=8.0):
    """Glottal voice whose formants glide through a vowel sequence."""
    t = timeline(n)
    keys = np.linspace(0, n - 1, len(seq))
    out = np.zeros((n, 2))
    for c, d in ((0, -stereo_detune), (1, stereo_detune)):
        src = ins.glottal(f * cents(d), n, rng, 0.015, 0.25)
        y = np.zeros(n)
        for fi in range(3):
            fc = np.interp(np.arange(n), keys, [ins.VOWELS[v][fi][0] for v in seq])
            g = np.interp(np.arange(n), keys, [ins.VOWELS[v][fi][2] for v in seq])
            y += sweep(src, fc, 6.0 if fi == 0 else 9.0, "bp", 32) * g
        out[:, c] = y
    return out


def _mimic(seed, dur, env_pts):
    rng = np.random.default_rng(seed)
    n = ns(dur)
    t = timeline(n)
    f = 150 * 2 ** (0.12 * np.sin(2 * np.pi * 1.3 * t) + 0.5 * np.sin(np.pi * t / dur))
    voice = _morph_voice(rng, n, f, ["a", "o", "e", "u", "i", "a", "o"])
    voice = softclip(voice * 2.5, 1.2)
    sparkle = np.zeros(n)
    for _ in range(int(14 * dur)):
        i = rng.integers(0, n - ns(0.4))
        sparkle[i:i + ns(0.4)] += ins.bell(rng.choice([880, 932.3, 1174.7, 1396.9, 1760]), 0.4, rng, 1.5, 1.5, 0.25) \
            * rng.uniform(0.2, 0.6)
    flesh = _bubbles(n, rng, 30, 400, 1.0, 1.0)
    env = env_points(env_pts, n)
    y = voice * env[:, None] + pan(lp(flesh, 2500) * env * 0.4, -0.3) + pan(sparkle * env * 0.35, 0.35)
    y += pan(ins.whoosh(rng, dur, 400, 3000, 1.0, env) * 0.7, 0)
    return reverb(y, _room(rng, 1.4), 0.3)


def mimic_short():
    """Used in-game (asset 'Mimic1'), ~2.7 s."""
    return _mimic(113, 2.66, [(0, 0), (0.08, 0.8), (0.6, 1.0), (1.2, 0.8), (1.5, 0.3), (2.3, 0)])


def mimic_long():
    """Unused variant (asset 'Mimic'), slower build, ~4.6 s."""
    return _mimic(114, 4.6, [(0, 0), (1.0, 0.4), (2.4, 1.0), (3.1, 0.7), (3.5, 0.15), (4.3, 0)])


def shadow_sink():
    rng = np.random.default_rng(115)
    n = ns(2.745)
    t = timeline(n)
    env = env_points([(0, 0), (0.25, 0.4), (0.8, 1.0), (1.2, 0.9), (1.7, 0.3), (2.6, 0)], n)
    f = 220 * 2 ** (-np.clip(t / 1.6, 0, 1) * 2.2)
    sink = sweep(ins.supersaw(f, n, rng, 5, 25), 1800 * 2 ** (-np.clip(t / 1.5, 0, 1) * 3), 1.5, "lp", 64)
    sink = sink + 0.7 * sine(f / 2, n)
    goo = lp(_bubbles(n, rng, 22, 500 * 2 ** (-np.clip(t / 1.8, 0, 1) * 2), 0.4, 2.5), 1800)
    air = ins.whoosh(rng, 2.745, 1800, 120, 1.3, env)
    y = pan(sink * env * 0.7, 0) + pan(goo * env * 0.6, -0.3) + pan(np.roll(goo, ns(0.11)) * env * 0.5, 0.3)
    y += pan(air, -0.4) + pan(np.roll(air, ns(0.02)), 0.4)
    mix_into(y, pan(ins.boom(rng, 1.5, 60, 25) * 0.8, 0), ns(1.05))
    wet = reverb(y, _room(rng, 1.6, damp=1200), 0.45)
    return lp(wet, 4000, 2)


def stasis():
    """Time-freeze bubble: crystalline strike, frozen shimmer, a clock ticking to a halt."""
    rng = np.random.default_rng(116)
    n = ns(2.243)
    t = timeline(n)
    env = env_points([(0, 0), (0.01, 1.0), (0.3, 0.85), (1.6, 0.75), (1.95, 0.0)], n)
    strike = sum(ins.bell(f, 2.243, rng, 2.0, 2.5, 1.8) * g
                 for f, g in ((880.0, 1.0), (1318.5, 0.7), (1864.7, 0.5), (2637.0, 0.35)))
    shimmer = np.zeros(n)
    for k, f in enumerate((1760.0, 2217.5, 2793.8, 3520.0, 4186.0)):
        shimmer += sine(f * cents(rng.uniform(-6, 6)), n, rng.uniform()) * (0.5 + 0.5 * np.sin(2 * np.pi * (3 + k * 1.7) * t))
    shimmer = shimmer / 5 * env
    hum_f = 220 * 2 ** (-np.clip((t - 0.1) / 1.6, 0, 1) * 1.0)  # "tape stop" of the world
    hum = lp(saw(hum_f, n), 900) * 0.5 * env
    ice = _crackle(n, rng, 70, 4000, 12000) * env * 0.4
    ticks = np.zeros(n)
    tt, gap = 0.05, 0.11
    while tt < 1.6:
        mix_into(ticks, ins.rim(rng, 2400) * (1 - tt / 1.8), ns(tt))
        tt += gap
        gap *= 1.28
    y = pan(strike * 0.8, 0) + pan(shimmer, -0.5) + pan(np.roll(shimmer, ns(0.017)), 0.5)
    y += pan(hum, 0) + pan(ice, 0.2) + pan(ticks * 0.6, -0.15)
    mix_into(y, pan(ins.swell(rng, 0.3, 2000, 12000)[::-1] * 0.6, 0), 0)
    y *= np.where(t > 1.6, np.clip(1 - (t - 1.6) / 0.6, 0, 1), 1.0)[:, None]
    return reverb(y, _room(rng, 0.9), 0.25)


def traitor():
    """Mind-control curse: whispering voices, demonic chord swell, heartbeat, growl."""
    rng = np.random.default_rng(117)
    n = ns(5.537)
    t = timeline(n)
    env = env_points([(0, 0), (0.15, 0.6), (0.5, 1.0), (1.1, 0.9), (1.8, 0.35), (2.6, 0.05), (3.0, 0)], n)
    whisper = np.zeros((n, 2))
    for k in range(5):
        seq = list(rng.choice(["a", "e", "i", "o", "u"], 9))
        w = noise(n, rng)
        keys = np.linspace(0, n - 1, len(seq))
        y = np.zeros(n)
        for fi in range(3):
            fc = np.interp(np.arange(n), keys, [ins.VOWELS[v][fi][0] * 1.15 for v in seq])
            y += sweep(w, fc, 8.0, "bp", 32) * ins.VOWELS[seq[0]][fi][2]
        syl = 0.5 + 0.5 * np.sin(2 * np.pi * rng.uniform(3, 6) * t + rng.uniform(0, 6.28))
        whisper += pan(hp(y, 900) * syl ** 2, rng.uniform(-0.9, 0.9))
    chord = sum(ins.choir(f, 3.0, rng, "a", 4, 0.4, 1.6, 0.1) for f in (55.0, 58.27, 77.78, 110.0))
    chord = np.concatenate([chord, np.zeros((n - len(chord), 2))])
    growl = formant(ins.glottal(48 + 10 * np.sin(2 * np.pi * 0.7 * t), n, rng, 0.08, 0.6), ins.VOWELS["o"])
    growl = softclip(growl * (0.6 + 0.4 * np.sin(2 * np.pi * 29 * t)) * 3, 2.0)
    y = whisper * 1.5 * env[:, None] + chord * 1.2 + pan(growl * env * 0.6, 0)
    for s in (0.0, 0.9, 1.75):
        mix_into(y, pan(ins.heartbeat(rng) * 1.6, 0), ns(s))
    mix_into(y, pan(ins.bell(146.8, 3.0, rng, 1.41, 4.0, 1.5) * 0.6, 0.1), ns(0.05))
    y = y * np.clip((3.0 - t) / 0.4, 0, 1)[:, None]
    return reverb(y, _room(rng, 2.2), 0.35)


def translocation():
    rng = np.random.default_rng(118)
    n = ns(1.282)
    y = np.zeros((n, 2))
    inward = ins.whoosh(rng, 0.25, 250, 4500, 1.5, env_points([(0, 0.4), (0.23, 1), (0.25, 0)], ns(0.25)))
    mix_into(y, pan(inward * 1.2, -0.6), 0)
    zn = ns(0.12)
    zt = timeline(zn)
    zap = sine(2200 * 2 ** (-zt / 0.02), zn) * np.exp(-zt / 0.05)
    mix_into(y, pan(zap * 0.8, 0), ns(0.24))
    mix_into(y, pan(ins.boom(rng, 0.8, 120, 40) * 1.0, 0), ns(0.24))
    on = ns(1.0)
    out = ins.whoosh(rng, 1.0, 3500, 200, 1.6, env_points([(0, 1), (0.3, 0.6), (1.0, 0)], on, "lin"))
    ot = timeline(on)
    dly = (ns(0.002) + ns(0.0015) * (1 + np.sin(2 * np.pi * 1.7 * ot))).astype(int)
    idx = np.clip(np.arange(on) - dly, 0, on - 1)
    phaser = out + out[idx]
    mix_into(y, pan(phaser * 0.9, 0.6), ns(0.25))
    mix_into(y, pan(ins.bell(311.1, 1.0, rng, 1.0, 1.5, 0.5) * 0.25, 0.3), ns(0.24))
    return reverb(y, _room(rng, 0.9), 0.3)


# --------------------------------------------------------------------------- UI

def select():
    rng = np.random.default_rng(119)
    n = ns(0.12)
    y = ins.bell(659.3, 0.12, rng, 2.0, 1.2, 0.05) * 0.8 + ins.bell(987.8, 0.12, rng, 2.0, 1.0, 0.04) * 0.4
    y = y + ins.rim(rng, 3000)[:n] * 0.4
    return y[:n]


def swish_short():
    """Used in-game (asset 'Swish1'): menu cursor move, ~0.1 s."""
    rng = np.random.default_rng(120)
    n = ns(0.11)
    t = timeline(n)
    return ins.whoosh(rng, 0.11, 1400, 5500, 1.2, np.sin(np.pi * t / t[-1]) ** 1.5, brown=False)


def swish_long():
    """Unused variant (asset 'Swish'): longer cloak sweep, ~0.4 s."""
    rng = np.random.default_rng(121)
    n = ns(0.4)
    t = timeline(n)
    sh = np.sin(np.pi * t / t[-1]) ** 2
    a = ins.whoosh(rng, 0.4, 600, 3500, 1.0, sh)
    return a + 0.3 * ins.whoosh(rng, 0.4, 3000, 9000, 2.0, sh, brown=False)


# path (relative to Assets/Audio/Clips) -> (recipe, duration seconds, loops)
SFX = {
    "Enemies/Alarm.wav": (alarm, 12.0, True),
    "Enemies/Corrupted Guard Death.wav": (corrupted_guard_death, 2.044, False),
    "Enemies/Guard Hurt.wav": (guard_hurt, 0.524, False),
    "Enemies/Guard Surprise.wav": (guard_surprise, 0.454, False),
    "Items/Door.wav": (door, 0.494, False),
    "Items/Use Button.wav": (use_button, 0.241, False),
    "Player/Player Death.wav": (player_death, 2.542, False),
    "Player/Player Hurt.wav": (player_hurt, 2.053, False),
    "Player/Swipe.wav": (swipe, 0.160, False),
    "Powers/Extreme Force.wav": (extreme_force, 2.046, False),
    "Powers/Hellfire Blast.wav": (hellfire_blast_long, 1.997, False),
    "Powers/Hellfire Blast1.wav": (hellfire_blast_short, 1.205, False),
    "Powers/Mimic.wav": (mimic_long, 4.595, False),
    "Powers/Mimic1.wav": (mimic_short, 2.664, False),
    "Powers/Shadow Sink.wav": (shadow_sink, 2.745, False),
    "Powers/Stasis.wav": (stasis, 2.243, False),
    "Powers/Traitor.wav": (traitor, 5.537, False),
    "Powers/Translocation.wav": (translocation, 1.282, False),
    "UI/Select.wav": (select, 0.12, False),
    "UI/Swish.wav": (swish_long, 0.40, False),
    "UI/Swish1.wav": (swish_short, 0.11, False),
}
