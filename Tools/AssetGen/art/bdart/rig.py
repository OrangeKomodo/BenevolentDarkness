"""A tiny 2D skeletal rig for the side-view humanoids (player and guards).

A pose is a dict of joint angles in degrees.  Limb angles are absolute and
measured from "straight down" (0) towards "forward" (+90, the facing direction),
so 180 is straight up and -90 points backwards.  Keys:

  lean   torso lean from vertical (+ = forward)       tilt  extra head tilt
  fth/fsh, bth/bsh   front/back thigh and shin angles
  fua/fla, bua/bla   front/back upper-arm and forearm angles
  rot    rotate the whole body about the hip (- = falls backwards)
  lift   art pixels above the ground (jumps)           dx    horizontal shift
  weapon 'club' | 'knife' | None, wang = weapon angle

Every frame is rendered by the same code from the same rig dimensions and
palette, so animations stay consistent; the lowest pixel is snapped to the
ground line so feet never jitter.
"""
import math

import numpy as np

from . import palette as P
from .canvas import Canvas, shift, dilate

CW, CH = 100, 76          # working canvas in art pixels
AX, AY = 50, 70           # x of the hip, y of the ground line (feet end at AY-1)


def vec(a, l):
    r = math.radians(a)
    return (math.sin(r) * l, math.cos(r) * l)


def add(p, v):
    return (p[0] + v[0], p[1] + v[1])


def rot_pt(p, c, deg):
    if not deg:
        return p
    r = math.radians(deg)
    x, y = p[0] - c[0], p[1] - c[1]
    return (c[0] + x * math.cos(r) - y * math.sin(r), c[1] + x * math.sin(r) + y * math.cos(r))


def solve(R, pose, origin):
    g = lambda k, d=0.0: pose.get(k, d)
    hip = origin
    lean = g("lean")
    J = {"hip": hip}
    J["neck"] = add(hip, vec(180 - lean, R["torso"]))
    J["sh"] = add(hip, vec(180 - lean, R["torso"] - R["sh_drop"]))
    hang = lean + g("tilt")
    J["head"] = add(J["neck"], vec(180 - hang, R["neck"] + R["hry"] * 0.85))
    # 3/4 view: the near ("f"ront-drawn) limbs attach slightly behind the
    # torso centre-line, the far ("b"ack) limbs slightly in front of it.
    perp = (math.cos(math.radians(lean)), math.sin(math.radians(lean)))
    for s in "bf":
        sgn = 1 if s == "b" else -1
        hp = add(hip, (perp[0] * sgn * R.get("hipx", 0), perp[1] * sgn * R.get("hipx", 0)))
        shp = add(J["sh"], (perp[0] * sgn * R.get("shx", 0), perp[1] * sgn * R.get("shx", 0)))
        J[s + "hip"], J[s + "shd"] = hp, shp
        k = add(hp, vec(g(s + "th"), R["thigh"]))
        f = add(k, vec(g(s + "sh"), R["shin"]))
        J[s + "knee"], J[s + "foot"] = k, f
        J[s + "toe"] = add(f, vec(g(s + "ft", 90), R["foot"]))
        e = add(shp, vec(g(s + "ua"), R["upper"]))
        J[s + "elb"], J[s + "hand"] = e, add(e, vec(g(s + "la"), R["fore"]))
    rot = g("rot")
    for k in list(J):
        J[k] = rot_pt(J[k], hip, rot)
    J["head_ang"] = hang + rot
    J["torso_ang"] = lean + rot
    J["rot"] = rot
    return J


class Painter:
    """Draws parts back-to-front, shading each with a light/base/dark ramp and
    drawing a dark separation line where a front part overlaps a back part."""

    def __init__(self, sep=P.INK, light=(-1, -1)):
        self.c = Canvas(CW, CH)
        self.sep = sep
        self.light = light
        self.yx = np.mgrid[0:CH, 0:CW].astype(np.float32) + 0.5

    def part(self, mask, ramp, sep=True):
        """ramp = (dark, base, light).  The separation line uses `sep` colour
        (or the part's own dark shade when sep is "self")."""
        dark, base, light = ramp
        under = self.c.opaque(8)
        self.c.paint(mask, base)
        lx, ly = self.light
        if light is not None:
            self.c.paint(mask & ~shift(mask, lx, ly), light)
        if dark is not None:
            self.c.paint(mask & ~shift(mask, -lx, -ly) & ~(mask & ~shift(mask, lx, ly)), dark)
        sepc = dark if self.sep == "self" else self.sep
        if sep and sepc is not None:
            edge = mask & ~(shift(mask, 1, 0) & shift(mask, -1, 0) & shift(mask, 0, 1) & shift(mask, 0, -1))
            nb = (shift(under & ~mask, 1, 0) | shift(under & ~mask, -1, 0) |
                  shift(under & ~mask, 0, 1) | shift(under & ~mask, 0, -1))
            self.c.paint(edge & nb, sepc)

    def limb(self, a, b, r, ramp, r1=None, sep=True):
        self.part(self.c.m_capsule(a[0], a[1], b[0], b[1], r, r1), ramp, sep)

    def local(self, center, ang):
        """Head-local coordinates (u forward, v down) for every pixel."""
        y, x = self.yx
        t = math.radians(ang)
        dx, dy = x - center[0], y - center[1]
        u = dx * math.cos(t) + dy * math.sin(t)
        v = -dx * math.sin(t) + dy * math.cos(t)
        return u, v


def sphere_levels(u, v, rx, ry, lightdir=(-0.5, -0.65, 0.58)):
    nx, ny = u / rx, v / ry
    nz = np.sqrt(np.clip(1 - nx * nx - ny * ny, 0, 1))
    L = np.array(lightdir)
    L = L / np.linalg.norm(L)
    return np.clip(nx * L[0] + ny * L[1] + nz * L[2], 0, 1)


def band(c, mask, inten, ramp, cuts):
    """Paint mask with ramp[i] where inten falls in band i (cuts ascending)."""
    idx = np.zeros(inten.shape, int)
    for k in cuts:
        idx += inten > k
    for i, col in enumerate(ramp):
        c.paint(mask & (idx == i), col)


GLYPH_Q = [".###.", "#...#", "....#", "..##.", "..#..", ".....", "..#.."]


def glyph(c, rows, x, y, col, outline=P.INK):
    m = np.zeros((c.h, c.w), bool)
    for j, row in enumerate(rows):
        for i, ch in enumerate(row):
            if ch == "#" and 0 <= y + j < c.h and 0 <= x + i < c.w:
                m[y + j, x + i] = True
    if outline is not None:
        c.paint(dilate(m, True) & ~m, outline)
    c.paint(m, col)


def finish(c, pose, outline=P.INK, ground=True):
    """Outline the sprite then snap its lowest pixel to the ground line.
    Returns the vertical shift applied (in art pixels) as c.snap_dy."""
    c.snap_dy = 0
    c.outline(outline, diag=False)
    op = c.opaque(8)
    rows = np.nonzero(op.any(1))[0]
    if len(rows) and ground:
        bottom = rows.max()
        target = AY - 1 - int(round(pose.get("lift", 0)))
        dy = target - bottom
        c.snap_dy = dy
        c.a = np.roll(c.a, dy, axis=0)
        if dy > 0:
            c.a[:dy] = 0
        elif dy < 0:
            c.a[dy:] = 0
    return c
