"""Procedurally composed soundtrack: four seamless loops sharing one leitmotif.

Everything is rendered into circular buffers (events, reverb and delay wrap
around the loop point), so the end of each file flows sample-continuously into
its start.
"""
import numpy as np

import instruments as ins
from dsp import (SR, ns, midi_hz, rng_for, pan, as_stereo, circ_add, circ_convolve,
                 circ_delay, circ_eq, make_ir)

MODES = {
    "phrygian": [0, 1, 3, 5, 7, 8, 10],
    "aeolian": [0, 2, 3, 5, 7, 8, 10],
    "phrydom": [0, 1, 4, 5, 7, 8, 10],   # phrygian dominant
    "harmonic": [0, 2, 3, 5, 7, 8, 11],  # harmonic minor
}

# The shadow's theme, as (scale degree, beats). Shared by every track.
MOTIF = [(0, 1), (2, 0.5), (1, 0.5), (0, 1), (4, 1.5), (5, 0.5), (4, 2)]
ANSWER = [(3, 1), (2, 0.5), (1, 0.5), (2, 1), (1, 1), (0, 3)]


def deg(root, mode, d):
    o, i = divmod(d, 7)
    return root + 12 * o + MODES[mode][i]


def triad(root, mode, d, spread=(0, 2, 4)):
    return [deg(root, mode, d + k) for k in spread]


class Song:
    def __init__(self, name, bpm, bars, beats=4):
        self.rng = rng_for(name)
        self.spb = 60.0 / bpm
        self.beats = beats
        self.bars = bars
        self.L = ns(bars * beats * self.spb)
        self.dry = np.zeros((self.L, 2))
        self.verb = np.zeros((self.L, 2))
        self.echo = np.zeros((self.L, 2))
        self._cache = {}

    def secs(self, beats):
        return beats * self.spb

    def at(self, bar, beat=0.0):
        return ns((bar * self.beats + beat) * self.spb)

    def cached(self, key, fn, variants=1):
        """Memoise expensive voices; `variants` alternates between several renders."""
        k = (key, self.rng.integers(variants)) if variants > 1 else key
        if k not in self._cache:
            self._cache[k] = fn()
        return self._cache[k]

    def place(self, sig, bar, beat=0.0, gain=1.0, p=0.0, verb=0.25, echo=0.0):
        s = (pan(sig, p) if sig.ndim == 1 else sig) * gain
        start = self.at(bar, beat)
        circ_add(self.dry, s, start)
        if verb:
            circ_add(self.verb, s * verb, start)
        if echo:
            circ_add(self.echo, s * echo, start)

    def drone(self, midi, gain, cutoff=500.0, overlap=6.0, verb=0.3, depth=0.5):
        """Whole-loop drone whose release crossfades into its own attack at the loop point."""
        f = float(midi_hz(midi))
        lfo = round(self.L / SR / 14.0) / (self.L / SR)  # whole cycles per loop
        sig = ins.drone(f, self.L / SR + overlap, self.rng, cutoff, lfo, overlap, overlap, depth)
        self.place(sig, 0, 0, gain, verb=verb)

    def render(self, t60=3.0, damp=3500.0, echo_beats=0.75, echo_fb=0.4, air_db=4.0):
        ir = make_ir(self.rng, t60=t60, predelay=0.03, damp=damp, stereo=True, early=14)
        out = self.dry + circ_convolve(self.verb, ir)
        if self.echo.any():
            out += circ_delay(self.echo, self.secs(echo_beats), echo_fb, 6, 3000.0)
        shelf = 10 ** (air_db / 20) - 1  # gentle high shelf for a little air
        return circ_eq(out, lambda f: 1 + shelf * f ** 2 / (f ** 2 + 2500.0 ** 2))


def section_gain(bar, table, default=0.0):
    """table = [(first_bar, last_bar_inclusive, gain_start, gain_end), ...]"""
    for a, b, g0, g1 in table:
        if a <= bar <= b:
            return g0 + (g1 - g0) * ((bar - a) / max(b - a, 1))
    return default


def play_line(song, line, root, mode, bar, beat, voice, gain, p=0.0, verb=0.35, echo=0.0, octave=0):
    """Play a (degree, beats) line with a voice(midi, seconds) -> signal callable."""
    b = beat
    for d, length in line:
        m = deg(root, mode, d) + 12 * octave
        song.place(voice(m, song.secs(length)), bar, b, gain, p, verb, echo)
        b += length


# =========================================================================== Main Menu

def main_menu():
    """A phrygian, 66 bpm. Warm and inviting: harp, choir and a breathy flute theme."""
    s = Song("Main Menu", 66, 32)
    R, M = 45, "phrygian"  # A2
    cycle = [0, 0, 1, 1, 5, 3, 6, 0]
    rng = s.rng

    s.drone(33, 0.55, cutoff=420, depth=0.35)
    s.drone(40, 0.25, cutoff=700, depth=0.3)

    for bar in range(32):
        ch = cycle[bar % 8]
        notes = triad(R + 12, M, ch)
        # pad: always present, a little brighter mid-loop
        pg = section_gain(bar, [(0, 7, 0.55, 0.7), (8, 23, 0.75, 0.85), (24, 31, 0.7, 0.55)])
        for m in notes:
            sig = s.cached(("pad", m), lambda m=m: ins.pad(midi_hz(m), s.secs(4) + 2.0, rng, 1500, 1.2, 1.8, warmth=0.6))
            s.place(sig, bar, 0, pg * 0.6, verb=0.5)
        # choir "ooh" in the middle sections
        cg = section_gain(bar, [(8, 15, 0.35, 0.6), (16, 23, 0.7, 0.7)])
        if cg:
            for m in triad(R + 12, M, ch, (0, 4, 9)):
                sig = s.cached(("choir", m), lambda m=m: ins.choir(midi_hz(m), s.secs(4) + 1.5, rng, "o", 4, 1.0, 1.6))
                s.place(sig, bar, 0, cg * 0.9, verb=0.6)
        # harp arpeggio in eighths
        hg = section_gain(bar, [(0, 3, 0.3, 0.5), (4, 23, 0.6, 0.6), (24, 31, 0.5, 0.25)])
        if hg and not (bar >= 26 and bar % 2):
            tones = [deg(R + 12, M, ch + k) for k in (0, 2, 4, 7, 9, 7, 4, 2)]
            for i, m in enumerate(tones):
                sig = s.cached(("harp", m), lambda m=m: ins.pluck(midi_hz(m), 2.5, rng, 0.45, 1.6))
                s.place(sig, bar, i * 0.5, hg * (1.0 if i % 4 == 0 else 0.7), p=-0.3 + 0.08 * i, verb=0.45, echo=0.12)
        # bass and soft frame drum when the theme enters
        bg = section_gain(bar, [(8, 27, 0.8, 0.8)])
        if bg:
            r = deg(R - 12, M, ch)
            s.place(s.cached(("bass", r), lambda r=r: ins.bass(midi_hz(r), s.secs(2.5), rng, 380, 0.9)), bar, 0, bg * 0.9, verb=0.15)
            s.place(s.cached("fd", lambda: ins.frame_drum(rng), 3), bar, 0, bg * 0.7, verb=0.35)
            s.place(s.cached("fd", lambda: ins.frame_drum(rng), 3), bar, 2.5, bg * 0.35, p=0.2, verb=0.35)
        if 16 <= bar <= 23:
            s.place(s.cached("fd", lambda: ins.frame_drum(rng), 3), bar, 1.5, 0.25, p=-0.2, verb=0.3)
            for e in range(8):
                s.place(s.cached("sh", lambda: ins.shaker(rng), 4), bar, e * 0.5, 0.12 if e % 2 else 0.2, p=0.4, verb=0.2)

    flute = lambda m, d: ins.flute(midi_hz(m), d + 0.3, rng)
    bellv = lambda m, d: ins.bell(midi_hz(m), max(d, 1.5) + 1.0, rng, 3.5, 2.0, 2.0)
    for start in (8, 12):
        play_line(s, MOTIF, R + 24, M, start, 0, flute, 0.75, 0.1, 0.5, 0.2)
        play_line(s, ANSWER, R + 24, M, start + 2, 0, flute, 0.7, 0.1, 0.5, 0.2)
    for start in (16, 20):
        play_line(s, MOTIF, R + 24, M, start, 0, flute, 0.8, -0.1, 0.5, 0.2)
        play_line(s, MOTIF, R + 36, M, start, 0, bellv, 0.3, 0.3, 0.5, 0.25)
        play_line(s, ANSWER, R + 24, M, start + 2, 0, flute, 0.75, -0.1, 0.5, 0.2)
    for start in (2, 26, 30):  # distant bell fragments
        play_line(s, MOTIF[:4], R + 36, M, start, 0, bellv, 0.25, 0.4, 0.7, 0.3)

    for b in (15, 23):
        s.place(ins.swell(rng, s.secs(4), 600, 7000), b, 0, 0.18, verb=0.4)
    s.place(ins.taiko(rng, 110, 45, 1.6), 16, 0, 0.6, verb=0.5)
    s.place(ins.metal(rng, 98.0, 4.0, 1.6), 16, 0, 0.18, verb=0.6)
    return s.render(t60=3.2, echo_beats=0.75, echo_fb=0.35)


# =========================================================================== Level 1

def level_1():
    """G# phrygian, 72 bpm. Sparse and sneaking: drone, heartbeat, low pizzicato, distant bells."""
    s = Song("Level 1", 72, 28)
    R, M = 44, "phrygian"  # G#2
    rng = s.rng
    s.drone(32, 0.6, cutoff=380, depth=0.5)
    s.drone(39, 0.1, cutoff=600, depth=0.4)

    pizz_a = [(0, 0), (0.75, 0), (1.5, 1), (3, -3)]
    pizz_b = [(0, 0), (1.5, 2), (2.5, 1), (3.25, 0)]
    chords = [0, 1, 0, 6]
    for bar in range(28):
        hb = section_gain(bar, [(0, 11, 0.45, 0.6), (12, 23, 0.65, 0.95), (24, 27, 0.6, 0.45)])
        s.place(s.cached("hb", lambda: ins.heartbeat(rng), 2), bar, 0, hb, verb=0.2)
        pg = section_gain(bar, [(4, 11, 0.55, 0.7), (12, 23, 0.75, 0.85), (24, 27, 0.6, 0.4)])
        if pg:
            for beat, d in (pizz_a if bar % 2 == 0 else pizz_b):
                m = deg(R, M, d)
                sig = s.cached(("pz", m), lambda m=m: ins.pluck(midi_hz(m), 1.0, rng, 0.25, 0.45, 0.12))
                s.place(sig, bar, beat, pg, p=-0.25, verb=0.35, echo=0.15)
        if 12 <= bar <= 23:  # creeping footsteps
            for e in range(8):
                g = 0.10 + 0.012 * (bar - 12)
                s.place(s.cached("rim", lambda: ins.rim(rng, 1500), 4), bar, e * 0.5 + 0.02 * (e % 2), g * (1.3 if e % 2 == 0 else 0.7),
                        p=0.5 if e % 2 else -0.5, verb=0.3)
            ch = chords[(bar // 2) % 4]
            if bar % 2 == 0:
                for m in triad(R + 12, M, ch):
                    sig = s.cached(("ch", m), lambda m=m: ins.choir(midi_hz(m), s.secs(8) + 1.0, rng, "u", 4, 1.8, 2.0, 0.08))
                    s.place(sig, bar, 0, 0.55 + 0.03 * (bar - 12), verb=0.7)
        if 16 <= bar <= 23:  # pulsing low strings tighten the tension
            r = deg(R - 12, M, chords[(bar // 2) % 4])
            for e in range(8):
                sig = s.cached(("st", r), lambda r=r: ins.strings(midi_hz(r), s.secs(0.45), rng, 900))
                s.place(sig, bar, e * 0.5, 0.25 + 0.05 * (bar - 16) * (1.2 if e % 4 == 0 else 0.8), verb=0.25)
    bellv = lambda m, d: ins.bell(midi_hz(m), max(d, 1.5) + 2.0, rng, 3.5, 2.5, 2.4)
    play_line(s, MOTIF, R + 36, M, 8, 0, bellv, 0.35, 0.3, 0.7, 0.35)
    play_line(s, MOTIF, R + 36, M, 20, 0, bellv, 0.35, -0.3, 0.7, 0.35)
    play_line(s, ANSWER, R + 36, M, 22, 0, bellv, 0.3, -0.3, 0.7, 0.35)
    for b in (1, 5, 26):
        play_line(s, MOTIF[:3], R + 36, M, b, 1, bellv, 0.22, 0.5, 0.8, 0.4)
    s.place(ins.swell(rng, s.secs(4), 500, 6000), 23, 0, 0.2, verb=0.4)
    s.place(ins.boom(rng, 3.0, 60, 25), 24, 0, 0.6, verb=0.5)
    s.place(ins.metal(rng, 77.8, 4.0, 1.8), 24, 0, 0.15, verb=0.7)
    return s.render(t60=3.5, damp=2800, echo_beats=0.75, echo_fb=0.45)


# =========================================================================== Level 2

def level_2():
    """G harmonic minor / phrygian, 88 bpm. A restless pluck ostinato over frame drums and choir."""
    s = Song("Level 2", 88, 40)
    R = 43  # G2
    rng = s.rng
    s.drone(31, 0.4, cutoff=450, depth=0.45)
    # (root offset, chord tones) every two bars: Gm, Eb, Cm, D
    prog = [(0, (0, 3, 7)), (-4, (0, 4, 7)), (5, (0, 3, 7)), (7, (0, 4, 7))]
    for bar in range(40):
        ro, tones = prog[(bar // 2) % 4]
        r = R + ro
        og = section_gain(bar, [(0, 7, 0.45, 0.65), (8, 31, 0.7, 0.8), (32, 39, 0.65, 0.4)])
        pat = [0, 7, 12, 7, tones[1], 7, 12, 12 + tones[1]]
        for e, off in enumerate(pat):
            m = r + 12 + off
            sig = s.cached(("os", m), lambda m=m: ins.pluck(midi_hz(m), 1.4, rng, 0.55, 0.7, 0.2))
            s.place(sig, bar, e * 0.5, og * (1.0 if e % 4 == 0 else 0.65), p=0.3 if e % 2 else -0.1, verb=0.3, echo=0.1)
        if 8 <= bar <= 35:
            for beat, dur in ((0, 1.25), (1.5, 1.0), (3, 0.8)):
                sig = s.cached(("bs", r, dur), lambda r=r, dur=dur: ins.bass(midi_hz(r - 12), s.secs(dur), rng, 500, 0.4))
                s.place(sig, bar, beat, 0.6, verb=0.1)
        dg = section_gain(bar, [(4, 7, 0.3, 0.5), (8, 31, 0.7, 0.85), (32, 35, 0.6, 0.4)])
        if dg:
            s.place(s.cached("fd", lambda: ins.frame_drum(rng), 3), bar, 0, dg, verb=0.3)
            s.place(s.cached("fd", lambda: ins.frame_drum(rng), 3), bar, 2.5, dg * 0.6, p=0.15, verb=0.3)
            s.place(s.cached("fd", lambda: ins.frame_drum(rng), 3), bar, 3.5, dg * 0.35, p=-0.15, verb=0.3)
            for b in (1, 3):
                s.place(s.cached("rim", lambda: ins.rim(rng, 1900), 4), bar, b, dg * 0.35, p=0.3, verb=0.3)
        if 8 <= bar <= 31:
            for e in range(8):
                s.place(s.cached("sh", lambda: ins.shaker(rng), 4), bar, e * 0.5, 0.18 if e % 2 else 0.1, p=-0.45, verb=0.15)
        if 24 <= bar <= 31:
            s.place(s.cached("tk", lambda: ins.taiko(rng), 3), bar, 0, 0.75, verb=0.4)
            s.place(s.cached("tk", lambda: ins.taiko(rng), 3), bar, 2, 0.55, verb=0.4)
        cg = section_gain(bar, [(8, 15, 0.4, 0.6), (16, 31, 0.7, 0.8)])
        if cg and bar % 2 == 0:
            for off in tones:
                m = r + 12 + off
                sig = s.cached(("ch", m), lambda m=m: ins.choir(midi_hz(m), s.secs(8) + 1.2, rng, "a", 4, 1.2, 1.8))
                s.place(sig, bar, 0, cg * 0.75, verb=0.6)
        if 24 <= bar <= 31 and bar % 2 == 0:
            for off in (0, 7, 12):
                sig = s.cached(("br", r + off), lambda m=r + off: ins.brass(midi_hz(m), s.secs(1.5), rng, 1200))
                s.place(sig, bar, 0, 0.55, verb=0.4)
    bellv = lambda m, d: ins.bell(midi_hz(m), max(d, 1.5) + 1.5, rng, 3.5, 2.5, 2.0)
    flute = lambda m, d: ins.flute(midi_hz(m), d + 0.3, rng, breath=0.18)
    for b in (16, 20):
        play_line(s, MOTIF, R + 24, "phrygian", b, 0, bellv, 0.4, 0.25, 0.55, 0.25)
        play_line(s, ANSWER, R + 24, "harmonic", b + 2, 0, bellv, 0.35, 0.25, 0.55, 0.25)
    for b in (24, 28):
        play_line(s, MOTIF, R + 36, "phrygian", b, 0, bellv, 0.3, -0.3, 0.5, 0.2)
        play_line(s, MOTIF, R + 24, "phrygian", b, 0, flute, 0.6, 0.1, 0.5, 0.2)
        play_line(s, ANSWER, R + 24, "harmonic", b + 2, 0, flute, 0.55, 0.1, 0.5, 0.2)
    for b in (7, 15, 23):
        s.place(ins.swell(rng, s.secs(4), 700, 8000), b, 0, 0.18, verb=0.4)
    s.place(ins.boom(rng, 3.0, 70, 28), 24, 0, 0.7, verb=0.5)
    s.place(ins.metal(rng, 98.0, 4.0, 1.6), 24, 0, 0.15, verb=0.6)
    return s.render(t60=2.8, damp=3200, echo_beats=0.75, echo_fb=0.35)


# =========================================================================== Level 3

def level_3():
    """C phrygian dominant, 116 bpm. Driving taiko, 16th-note strings, brass and full choir."""
    s = Song("Level 3", 116, 56)
    R, M = 36, "phrydom"  # C2
    rng = s.rng
    s.drone(36, 0.5, cutoff=420, depth=0.5)
    prog = [(0, (0, 4, 7)), (1, (0, 4, 7)), (-2, (0, 3, 7)), (0, (0, 4, 7)),   # C Db Bbm C
            (-4, (0, 4, 7)), (-5, (0, 4, 7)), (1, (0, 4, 7)), (0, (0, 4, 7))]  # Ab G Db C
    ost = [0, 0, 12, 0, 1, 0, 12, 0, 0, 0, 7, 0, 1, 0, 8, 7]
    full = [(8, 31, 1.0, 1.0), (40, 51, 1.0, 1.0)]
    for bar in range(56):
        ro, tones = prog[(bar // 2) % 8 if bar < 32 or bar >= 40 else (bar // 2) % 4]
        r = R + ro
        sg = section_gain(bar, [(0, 7, 0.45, 0.8), (8, 31, 0.85, 0.9), (32, 39, 0.0, 0.0), (40, 51, 0.95, 1.0), (52, 55, 0.7, 0.45)])
        sixteenth = 8 <= bar <= 31 or 40 <= bar <= 51 or 4 <= bar <= 7
        if sg:
            step = 0.25 if sixteenth else 0.5
            for i in range(int(4 / step)):
                off = ost[i % 16] if sixteenth else ost[(2 * i) % 16]
                for octv in ((12, 24) if 40 <= bar <= 51 else (12,)):
                    m = r + octv + off
                    sig = s.cached(("st", m), lambda m=m: ins.strings(midi_hz(m), s.secs(0.22), rng, 2600))
                    acc = 1.0 if i % 16 in (0, 6, 12) else (0.8 if i % 4 == 0 else 0.55)
                    s.place(sig, bar, i * step, 1.5 * sg * acc * (0.7 if octv == 24 else 1.0), p=-0.25 if octv == 12 else 0.35, verb=0.22)
        tg = section_gain(bar, [(0, 3, 0.4, 0.5), (4, 7, 0.6, 0.8), (8, 31, 0.9, 0.9), (32, 39, 0.5, 0.6), (40, 51, 1.0, 1.0), (52, 55, 0.7, 0.4)])
        hits = [(0, 1.0), (2, 0.7)] if bar < 4 or 32 <= bar <= 39 or bar >= 54 else \
            [(0, 1.0), (1.5, 0.45), (2, 0.8), (2.75, 0.4), (3.5, 0.6)]
        for beat, g in hits:
            s.place(s.cached("tk", lambda: ins.taiko(rng, 125, 48, 1.2), 4), bar, beat, tg * g * 0.7, p=0.1 * (beat - 2), verb=0.35)
        if section_gain(bar, full):
            for e in range(8):
                s.place(s.cached("rim", lambda: ins.rim(rng, 2100), 4), bar, e * 0.5, 0.22 if e % 2 else 0.12, p=0.4, verb=0.2)
            for e in range(8):
                m = r
                sig = s.cached(("bs", m), lambda m=m: ins.bass(midi_hz(m), s.secs(0.45), rng, 520, 0.25))
                s.place(sig, bar, e * 0.5, 0.55 if e % 2 == 0 else 0.4, verb=0.08)
            if bar % 2 == 0:
                for off in (0, 7, 12):
                    sig = s.cached(("br", r + off), lambda m=r + off: ins.brass(midi_hz(m), s.secs(1.75), rng, 1500, growl=0.003))
                    s.place(sig, bar, 0, 0.55, verb=0.35)
                    s.place(sig, bar, 2.5, 0.35, verb=0.35)
        cg = section_gain(bar, [(16, 31, 0.65, 0.85), (32, 39, 0.5, 0.7), (40, 51, 0.85, 0.95)])
        if cg and bar % 2 == 0:
            vowel = "u" if 32 <= bar <= 39 else "a"
            for off in tuple(tones) + (12,):
                m = r + 12 + off
                sig = s.cached(("ch", m, vowel), lambda m=m, v=vowel: ins.choir(midi_hz(m), s.secs(8) + 1.0, rng, v, 4, 0.6, 1.4))
                s.place(sig, bar, 0, cg * 0.8, verb=0.55)
        if 32 <= bar <= 39:
            s.place(s.cached("hb", lambda: ins.heartbeat(rng, 0.18), 2), bar, 0, 0.9, verb=0.2)
            s.place(s.cached("hb", lambda: ins.heartbeat(rng, 0.18), 2), bar, 2, 0.7, verb=0.2)
            if bar % 2 == 0:
                for i, d in enumerate((0, 4, 7, 4)):
                    m = r + 24 + d
                    sig = s.cached(("pz", m), lambda m=m: ins.pluck(midi_hz(m), 1.2, rng, 0.4, 0.6))
                    s.place(sig, bar, i, 0.6, p=0.2, verb=0.4, echo=0.2)
        if bar % 4 == 0 and (8 <= bar <= 31 or 40 <= bar <= 51):
            s.place(s.cached("boom", lambda: ins.boom(rng, 2.5, 80, 28)), bar, 0, 0.35, verb=0.3)
    bellv = lambda m, d: ins.bell(midi_hz(m), max(d, 1.0) + 1.2, rng, 3.5, 3.0, 1.6)
    for b in (24, 28, 44, 48):
        play_line(s, MOTIF, R + 36, M, b, 0, bellv, 0.4, 0.3, 0.45, 0.2)
        play_line(s, ANSWER, R + 36, M, b + 2, 0, bellv, 0.35, 0.3, 0.45, 0.2)
    for b in (34, 36):
        play_line(s, MOTIF, R + 24, M, b, 0, lambda m, d: ins.flute(midi_hz(m), d + 0.3, rng, breath=0.2), 0.6, -0.2, 0.6, 0.25)
    for b in (7, 15, 31, 39, 51):
        s.place(ins.swell(rng, s.secs(4), 600, 9000), b, 0, 0.25, verb=0.4)
    for b in (8, 40):
        s.place(ins.metal(rng, 65.4, 4.0, 1.8), b, 0, 0.2, verb=0.6)
    return s.render(t60=2.4, damp=3600, echo_beats=0.5, echo_fb=0.3)


# path (relative to Assets/Audio/Clips) -> renderer
TRACKS = {
    "Music/Main Menu.wav": main_menu,
    "Music/Level 1.wav": level_1,
    "Music/Level 2.WAV": level_2,
    "Music/Level 3.wav": level_3,
}
