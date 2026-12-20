"""Low-level DSP helpers: oscillators, envelopes, filters, effects, WAV I/O.

Everything works on float64 numpy arrays at SR. Mono signals are shape (n,),
stereo signals are shape (n, 2).
"""
import struct
import zlib

import numpy as np
from scipy import signal

SR = 44100


# --------------------------------------------------------------------------- basics

def rng_for(name):
    """Deterministic RNG per sound/instrument name."""
    return np.random.default_rng(zlib.crc32(name.encode("utf-8")))


def ns(seconds):
    return int(round(seconds * SR))


def timeline(seconds_or_n):
    n = seconds_or_n if isinstance(seconds_or_n, (int, np.integer)) else ns(seconds_or_n)
    return np.arange(n) / SR


def db(x):
    return 10 ** (x / 20.0)


def midi_hz(m):
    return 440.0 * 2 ** ((np.asarray(m, dtype=float) - 69) / 12.0)


def cents(c):
    return 2 ** (c / 1200.0)


def as_stereo(x):
    return x if x.ndim == 2 else np.stack([x, x], axis=1)


def pan(x, p):
    """Equal-power pan of a mono signal, p in [-1, 1]."""
    a = (p + 1) * np.pi / 4
    return np.stack([x * np.cos(a), x * np.sin(a)], axis=1)


def mix_into(dst, src, start=0, gain=1.0):
    """Add src into dst at sample offset start (truncating at the end)."""
    if start >= len(dst):
        return dst
    n = min(len(src), len(dst) - start)
    if dst.ndim == 2 and src.ndim == 1:
        src = as_stereo(src)
    dst[start:start + n] += src[:n] * gain
    return dst


# --------------------------------------------------------------------------- oscillators

def phase(freq, n, phase0=0.0):
    """Phase in cycles for a (possibly time-varying) frequency."""
    f = np.broadcast_to(np.asarray(freq, dtype=float), (n,))
    return phase0 + np.concatenate([[0.0], np.cumsum(f[:-1])]) / SR


def sine(freq, n, phase0=0.0):
    return np.sin(2 * np.pi * phase(freq, n, phase0))


def _polyblep(t, dt):
    out = np.zeros_like(t)
    m = t < dt
    x = t[m] / dt[m]
    out[m] = x + x - x * x - 1.0
    m = t > 1.0 - dt
    x = (t[m] - 1.0) / dt[m]
    out[m] = x * x + x + x + 1.0
    return out


def saw(freq, n, phase0=0.0):
    """Band-limited (polyBLEP) sawtooth."""
    f = np.broadcast_to(np.asarray(freq, dtype=float), (n,))
    t = phase(f, n, phase0) % 1.0
    dt = np.clip(f / SR, 1e-6, 0.5)
    return 2.0 * t - 1.0 - _polyblep(t, dt)


def square(freq, n, phase0=0.0, width=0.5):
    return 0.5 * (saw(freq, n, phase0) - saw(freq, n, phase0 + width))


def triangle(freq, n, phase0=0.0):
    t = phase(freq, n, phase0 + 0.25) % 1.0
    return 2.0 * np.abs(2.0 * t - 1.0) - 1.0


def noise(n, rng):
    return rng.standard_normal(n) * 0.5


def pink(n, rng):
    b = [0.049922035, -0.095993537, 0.050612699, -0.004408786]
    a = [1, -2.494956002, 2.017265875, -0.522189400]
    return signal.lfilter(b, a, rng.standard_normal(n)) * 3.0


# --------------------------------------------------------------------------- envelopes

def adsr(n, a=0.01, d=0.1, s=0.7, r=0.2, hold=None):
    """ADSR over n samples. Release starts at `hold` seconds (default: n - r)."""
    t = timeline(n)
    rel_start = (n / SR - r) if hold is None else hold
    env = np.where(t < a, t / max(a, 1e-6),
                   np.where(t < a + d, 1 - (1 - s) * (t - a) / max(d, 1e-6), s))
    lvl_at_rel = np.interp(rel_start, t, env) if n else 0
    rel = lvl_at_rel * np.clip(1 - (t - rel_start) / max(r, 1e-6), 0, 1)
    env = np.where(t >= rel_start, rel, env)
    return env


def env_points(points, n, curve="lin"):
    """Piecewise envelope from [(time, value), ...]. curve='exp' interpolates in dB."""
    ts = np.array([p[0] for p in points], dtype=float)
    vs = np.array([p[1] for p in points], dtype=float)
    t = timeline(n)
    if curve == "exp":
        lv = 20 * np.log10(np.maximum(vs, 1e-5))
        e = db(np.interp(t, ts, lv))
        e[e <= 1.2e-5] = 0.0
        return e
    return np.interp(t, ts, vs)


def expdecay(n, tau, attack=0.002):
    t = timeline(n)
    return np.exp(-t / tau) * np.clip(t / max(attack, 1e-6), 0, 1)


def fade(x, fin=0.002, fout=0.01):
    x = x.copy()
    a, b = ns(fin), ns(fout)
    if a:
        r = 0.5 - 0.5 * np.cos(np.linspace(0, np.pi, a))
        x[:a] *= r if x.ndim == 1 else r[:, None]
    if b:
        r = 0.5 + 0.5 * np.cos(np.linspace(0, np.pi, b))
        x[-b:] *= r if x.ndim == 1 else r[:, None]
    return x


# --------------------------------------------------------------------------- filters

def _sos(kind, fc, order=2, fc2=None):
    nyq = SR / 2
    if kind == "bp":
        lo, hi = max(fc, 10) / nyq, min(fc2, nyq * 0.95) / nyq
        return signal.butter(order, [lo, hi], btype="bandpass", output="sos")
    return signal.butter(order, min(max(fc, 5), nyq * 0.95) / nyq,
                         btype={"lp": "lowpass", "hp": "highpass"}[kind], output="sos")


def lp(x, fc, order=2):
    return signal.sosfilt(_sos("lp", fc, order), x, axis=0)


def hp(x, fc, order=2):
    return signal.sosfilt(_sos("hp", fc, order), x, axis=0)


def bp(x, lo, hi, order=2):
    return signal.sosfilt(_sos("bp", lo, order, hi), x, axis=0)


def _biquad(kind, fc, q):
    w = 2 * np.pi * fc / SR
    cw, sw = np.cos(w), np.sin(w)
    al = sw / (2 * q)
    if kind == "lp":
        b = [(1 - cw) / 2, 1 - cw, (1 - cw) / 2]
    elif kind == "hp":
        b = [(1 + cw) / 2, -(1 + cw), (1 + cw) / 2]
    elif kind == "bp":
        b = [al, 0.0, -al]
    else:
        raise ValueError(kind)
    a = [1 + al, -2 * cw, 1 - al]
    return np.array(b) / a[0], np.array(a) / a[0]


def sweep(x, fc, q=0.707, kind="lp", block=64):
    """Time-varying RBJ biquad; fc can be a per-sample array."""
    if x.ndim == 2:
        return np.stack([sweep(x[:, c], fc, q, kind, block) for c in range(x.shape[1])], axis=1)
    n = len(x)
    fcs = np.clip(np.broadcast_to(np.asarray(fc, dtype=float), (n,)), 20, SR * 0.45)
    y = np.empty(n)
    zi = np.zeros(2)
    for i in range(0, n, block):
        b, a = _biquad(kind, fcs[i], q)
        y[i:i + block], zi = signal.lfilter(b, a, x[i:i + block], zi=zi)
    return y


def formant(x, formants, q_scale=1.0):
    """Parallel band-pass formant bank; formants = [(freq, bandwidth, gain), ...]."""
    y = np.zeros_like(x)
    for f, bw, g in formants:
        b, a = _biquad("bp", f, f / (bw * q_scale))
        y += g * signal.lfilter(b, a, x, axis=0)
    return y


# --------------------------------------------------------------------------- effects

def make_ir(rng, t60=2.0, predelay=0.015, damp=3500.0, stereo=True, early=10):
    """Synthetic room/hall impulse response, energy-normalised."""
    n = ns(t60 * 1.3 + predelay)
    t = timeline(n)
    chans = []
    for _ in range(2 if stereo else 1):
        z = rng.standard_normal(n)
        tail = lp(z, damp, 2) * np.exp(-6.9 * t / t60) + 0.5 * hp(z, damp, 2) * np.exp(-6.9 * t / (t60 * 0.4))
        tail *= 1 - np.exp(-t / 0.02)
        for _k in range(early):
            p = rng.uniform(0.004, 0.07)
            tail[ns(p)] += rng.choice([-1, 1]) * rng.uniform(0.3, 1.0) * np.exp(-p / 0.04) * 6
        tail = np.concatenate([np.zeros(ns(predelay)), tail])[:n]
        chans.append(tail)
    ir = np.stack(chans, axis=1) if stereo else chans[0]
    return ir / np.sqrt((ir ** 2).sum(axis=0).mean())


def reverb(x, ir, wet=0.3, dry=1.0):
    """Linear (non-circular) convolution reverb; output is longer than x."""
    x2 = as_stereo(x) if ir.ndim == 2 else x
    if ir.ndim == 2:
        w = np.stack([signal.fftconvolve(x2[:, c], ir[:, c]) for c in range(2)], axis=1)
    else:
        w = signal.fftconvolve(x2, ir)
    out = w * wet
    out[:len(x2)] += x2 * dry
    return out


def delay(x, seconds, feedback=0.4, taps=5, damp=3000.0, pingpong=True):
    """Feed-forward approximation of a damped feedback (ping-pong) delay."""
    x2 = as_stereo(x)
    d = ns(seconds)
    out = np.zeros((len(x2) + d * taps, 2))
    tap = x2.copy()
    for k in range(1, taps + 1):
        tap = lp(tap, damp, 1) * feedback
        if pingpong:
            tap = tap[:, ::-1]
        out[k * d:k * d + len(tap)] += tap
    return out


def softclip(x, drive=1.0):
    return np.tanh(x * drive) / np.tanh(drive)


def soft_limit(x, ceiling=0.89, knee=0.7):
    """Memoryless soft-knee limiter (safe for loops)."""
    thr = ceiling * knee
    a = np.abs(x)
    over = a > thr
    y = x.copy()
    y[over] = np.sign(x[over]) * (thr + (ceiling - thr) * np.tanh((a[over] - thr) / (ceiling - thr)))
    return y


def remove_dc(x, fc=25.0):
    y = signal.sosfiltfilt(_sos("hp", fc, 2), x, axis=0)
    return y - y.mean(axis=0)


def peak(x):
    return float(np.abs(x).max())


def rms(x):
    return float(np.sqrt(np.mean(x ** 2)))


def normalise_peak(x, dbfs=-3.0):
    return x * (db(dbfs) / max(peak(x), 1e-9))


# --------------------------------------------------------------------------- circular (loop-safe) processing

def circ_add(buf, sig, start):
    """Add sig into buf at start, wrapping around the end (for seamless loops)."""
    L = len(buf)
    if buf.ndim == 2 and sig.ndim == 1:
        sig = as_stereo(sig)
    s, pos, n = start % L, 0, len(sig)
    while pos < n:
        k = min(n - pos, L - s)
        buf[s:s + k] += sig[pos:pos + k]
        pos += k
        s = 0


def circ_convolve(x, ir):
    """Circular convolution of a loop buffer with an IR (stereo x stereo)."""
    L = len(x)
    out = np.empty_like(x)
    for c in range(x.shape[1]):
        h = ir[:, c] if ir.ndim == 2 else ir
        if len(h) > L:  # fold the IR onto the loop length
            h = np.pad(h, (0, (-len(h)) % L)).reshape(-1, L).sum(axis=0)
        out[:, c] = np.fft.irfft(np.fft.rfft(x[:, c]) * np.fft.rfft(h, L), L)
    return out


def circ_delay(x, seconds, feedback=0.35, taps=6, damp=3500.0, pingpong=True):
    d = ns(seconds)
    out = np.zeros_like(x)
    tap = x.copy()
    for k in range(1, taps + 1):
        tap = circ_eq(tap, lambda f: 1 / np.sqrt(1 + (f / damp) ** 2)) * feedback
        if pingpong:
            tap = tap[:, ::-1]
        out += np.roll(tap, d * k, axis=0)
    return out


def circ_eq(x, response):
    """Zero-phase circular EQ; response(freqs_hz) -> gain."""
    L = len(x)
    f = np.fft.rfftfreq(L, 1 / SR)
    g = response(f)
    return np.fft.irfft(np.fft.rfft(x, axis=0) * g[:, None], L, axis=0)


def circ_highpass(x, fc=30.0, order=2):
    return circ_eq(x, lambda f: 1 / np.sqrt(1 + (fc / np.maximum(f, 1e-3)) ** (2 * order)) * (f > 0))


# --------------------------------------------------------------------------- WAV I/O

def write_wav(path, x, seed=0):
    """Write 16-bit PCM WAV (mono or stereo) with TPDF dither."""
    x = np.asarray(x, dtype=float)
    ch = 1 if x.ndim == 1 else x.shape[1]
    r = np.random.default_rng(seed)
    d = (r.random(x.shape) - r.random(x.shape)) / 32768.0
    q = np.clip(np.round((x + d) * 32767.0), -32768, 32767).astype("<i2")
    data = q.tobytes()
    hdr = b"RIFF" + struct.pack("<I", 36 + len(data)) + b"WAVE"
    hdr += b"fmt " + struct.pack("<IHHIIHH", 16, 1, ch, SR, SR * ch * 2, ch * 2, 16)
    hdr += b"data" + struct.pack("<I", len(data))
    with open(path, "wb") as fh:
        fh.write(hdr + data)


def read_wav(data):
    """Parse WAV bytes (PCM 8/16/24/32 or float32). Returns (info dict, float array (n, ch))."""
    assert data[:4] == b"RIFF" and data[8:12] == b"WAVE", "not a RIFF/WAVE file"
    i, fmt, body = 12, None, None
    while i + 8 <= len(data):
        cid = data[i:i + 4]
        size = struct.unpack("<I", data[i + 4:i + 8])[0]
        if cid == b"fmt ":
            fmt = struct.unpack("<HHIIHH", data[i + 8:i + 24])
        elif cid == b"data":
            body = data[i + 8:i + 8 + size]
        i += 8 + size + (size & 1)
    tag, ch, sr, _, _, bits = fmt
    if tag == 3:
        x = np.frombuffer(body[:len(body) // 4 * 4], "<f4").astype(float)
    elif bits == 16:
        x = np.frombuffer(body[:len(body) // 2 * 2], "<i2") / 32768.0
    elif bits == 24:
        b = np.frombuffer(body[:len(body) // 3 * 3], np.uint8).reshape(-1, 3).astype(np.int32)
        v = b[:, 0] | (b[:, 1] << 8) | (b[:, 2] << 16)
        x = np.where(v >= 1 << 23, v - (1 << 24), v) / 2 ** 23
    elif bits == 32:
        x = np.frombuffer(body[:len(body) // 4 * 4], "<i4") / 2 ** 31
    else:
        x = (np.frombuffer(body, np.uint8) - 128) / 128.0
    x = x[:len(x) // ch * ch].reshape(-1, ch)
    return {"format": tag, "channels": ch, "rate": sr, "bits": bits}, x
