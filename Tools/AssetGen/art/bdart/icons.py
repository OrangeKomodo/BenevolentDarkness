"""Spell icons, spell markers, mission items, action icons and the sentry."""
import math

import numpy as np
from PIL import Image

from . import palette as P
from . import characters as CH
from .canvas import Canvas, dilate, fit_scale, save, shift
from .rig import band

IC = "Finals/Icons_and_Markers/"
S = 5  # 200px icons -> 40x40 art pixels


def shaded(c, mask, ramp3, light=(-1, -1)):
    """Fill mask with base colour, light top-left edge, dark bottom-right edge."""
    dark, base, lite = ramp3
    c.paint(mask, base)
    lx, ly = light
    if lite is not None:
        c.paint(mask & ~shift(mask, lx, ly), lite)
    if dark is not None:
        c.paint(mask & ~shift(mask, -lx, -ly) & shift(mask, lx, ly), dark)


def radial(c, mask, cx, cy, r, ramp, cuts, lx=-0.35, ly=-0.35):
    """Banded spherical shading inside mask, brightest towards (lx,ly)."""
    y, x = np.mgrid[0:c.h, 0:c.w].astype(np.float32) + 0.5
    d = np.sqrt((x - (cx + lx * r)) ** 2 + (y - (cy + ly * r)) ** 2) / (r * 1.45)
    band(c, mask, 1 - np.clip(d, 0, 1), ramp, cuts)


def out(c, size, rel):
    im = fit_scale(c.to_image(), size, size[0] // c.w if size[0] % c.w == 0 else S)
    return save(im, rel)


def grid(c):
    return np.mgrid[0:c.h, 0:c.w].astype(np.float32) + 0.5


# ------------------------------------------------------------------- items
def key():
    c = Canvas(40, 40)
    ring = c.m_ellipse(20, 8, 7.2, 7.2) & ~c.m_ellipse(20, 8, 3.6, 3.6)
    shaft = c.m_rect(18, 14, 21, 37)
    collar = c.m_rect(16, 15, 23, 17) | c.m_rect(17, 19, 22, 20)
    teeth = c.m_rect(22, 28, 27, 30) | c.m_rect(22, 33, 26, 37) | c.m_rect(25, 31, 27, 32)
    m = ring | shaft | collar | teeth
    shaded(c, m, (P.GOLD[1], P.GOLD[3], P.GOLD[4]))
    # engraved ring detail + glints
    c.paint(c.m_ellipse(20, 8, 5.6, 5.6) & ~c.m_ellipse(20, 8, 4.6, 4.6) & ring, P.GOLD[2])
    for (x, y) in ((15, 4), (16, 3), (19, 16), (19, 22)):
        c.px(x, y, P.GOLD[5])
    c.outline(P.INK)
    return c


def chalice():
    c = Canvas(40, 40)
    y, x = grid(c)
    bowl = (((x - 20) / 16.5) ** 2 + ((y - 3) / 15.5) ** 2 <= 1) & (y >= 3)
    stem = c.m_rect(18, 18, 21, 31) | c.m_ellipse(20, 24, 3.4, 1.8)
    foot = c.m_ellipse(20, 35, 9.5, 2.8) | c.m_rect(15, 31, 24, 34) & c.m_ellipse(20, 33, 6, 4)
    m = bowl | stem | foot
    radial(c, m, 15, 10, 16, P.GOLD[1:6], [0.15, 0.4, 0.68, 0.9])
    # rim + dark wine interior
    c.paint(c.m_ellipse(20, 3.5, 16.5, 2.4), P.GOLD[4])
    c.paint(c.m_ellipse(20, 3.5, 14.8, 1.4), P.RED[1])
    # band and gems (blue, red, green as in the original)
    c.paint(bowl & (np.abs(y - 11.5) < 0.6), P.GOLD[2])
    for gx, gy, ramp in ((11, 9, P.GUARD_BLUE), (20, 10, P.RED), (29, 9, P.GREEN)):
        g = c.m_ellipse(gx, gy, 2.4, 2.4)
        c.paint(g, ramp[2])
        c.paint(g & ~shift(g, 1, 1), ramp[1])
        c.px(gx - 1, gy - 1, ramp[4] if len(ramp) > 4 else P.WHITE)
        c.paint(dilate(g) & ~g, P.GOLD[1])
    c.outline(P.INK)
    return c


def ledger():
    c = Canvas(40, 40)
    back = c.m_poly([(12, 4), (31, 2), (32, 36), (13, 38)])
    pages = c.m_poly([(12, 3), (29, 2), (30, 35), (12, 37)])
    cover = c.m_poly([(9, 4), (27, 3), (27, 37), (9, 38)])
    spine = c.m_rect(9, 4, 11, 38) & cover
    shaded(c, back, (P.WOOD[0], P.WOOD[1], P.WOOD[2]))
    shaded(c, pages & ~cover, (P.PAPER[1], P.PAPER[3], P.PAPER[4]))
    y, x = grid(c)
    c.paint(pages & ~cover & (np.round(y) % 2 == 0), P.PAPER[2])
    shaded(c, cover, (P.RED[0], P.RED[1], P.RED[2]))
    c.paint(spine, P.RED[0])
    for yy in (8, 33):
        c.paint(c.m_rect(9, yy, 11, yy + 1), P.GOLD[3])
    # tooled border, gold corners and a gold seal
    border = cover & ~dilate(~cover, n=2) & dilate(~cover, n=3) & ~spine
    c.paint(border, P.RED[3])
    for (cx, cy) in ((13, 6), (25, 5), (13, 35), (25, 35)):
        c.paint(c.m_rect(cx - 1, cy - 1, cx + 1, cy + 1) & cover, P.GOLD[3])
    seal = c.m_ellipse(19, 20, 4.2, 4.2)
    c.paint(seal, P.GOLD[3])
    c.paint(seal & ~shift(seal, 1, 1), P.GOLD[2])
    c.paint(c.m_ellipse(19, 20, 2.0, 2.0), P.GOLD[1])
    c.px(18, 18, P.GOLD[5])
    # strap
    c.paint(c.m_rect(25, 17, 29, 22), P.WOOD[1])
    c.paint(c.m_rect(27, 18, 28, 21), P.GOLD[3])
    c.outline(P.INK)
    return c


def wall_button(pressed):
    c = Canvas(40, 40)
    wall_w = 26
    wall = c.m_rect(0, 0, wall_w - 1, 39)
    c.paint(wall, P.STONE[2])
    # brick courses
    for row in range(0, 40, 6):
        c.paint(c.m_rect(0, row, wall_w - 1, row), P.STONE[0])
        off = 0 if (row // 6) % 2 == 0 else 6
        for bx in range(off, wall_w, 12):
            c.paint(c.m_rect(bx, row, bx, row + 5), P.STONE[0])
            c.paint(c.m_rect(bx + 1, row + 1, min(bx + 10, wall_w - 2), row + 1), P.STONE[3])
    rnd = np.random.default_rng(7)
    for _ in range(18):
        x, y = rnd.integers(1, wall_w - 2), rnd.integers(1, 39)
        c.px(x, y, P.STONE[1])
    # wall face edge (the button sticks out of the right side)
    c.paint(c.m_rect(wall_w - 2, 0, wall_w - 1, 39), P.STONE[1])
    c.paint(c.m_rect(wall_w - 3, 0, wall_w - 3, 39), P.STONE[4])
    # mounting plate
    plate = c.m_rect(wall_w - 1, 4, wall_w + 1, 35)
    shaded(c, plate, (P.STEEL[0], P.STEEL[1], P.STEEL[2]))
    ext = 4 if pressed else 10
    y, x = grid(c)
    x0 = wall_w + 2
    body = (x >= x0) & (x <= x0 + ext) & (np.abs(y - 20) <= 14 - np.clip(x - (x0 + ext - 3), 0, 3) * 1.5)
    face = (x >= x0 + ext - 1) & (x <= x0 + ext) & (np.abs(y - 20) <= 10)
    shaded(c, body, (P.RED[1], P.RED[3], P.RED[4]))
    c.paint(face, P.RED[4] if not pressed else P.RED[3])
    c.paint(body & (np.abs(y - 11) < 1.2) & (x < x0 + ext - 1), P.RED[5] if not pressed else P.RED[4])
    edge = c.opaque() & ~wall
    c.outline(P.INK, mask=edge | wall)
    return c


# ------------------------------------------------------------------ spells
def flame_poly(cx, base, w, h, tongues):
    """Outer outline of a flame: list of points."""
    pts = []
    n = 40
    for i in range(n + 1):
        t = i / n  # 0 left base -> 1 right base, around the top
        a = math.pi * (1 - t)
        r = 1.0 + sum(amp * math.sin(freq * a + ph) for amp, freq, ph in tongues)
        x = cx + math.cos(a) * w * r * (0.9 + 0.1 * math.sin(a))
        y = base - math.sin(a) ** 0.8 * h * r
        pts.append((x, y))
    # rounded bottom
    for i in range(1, 12):
        a = math.pi * i / 12
        pts.append((cx + math.cos(a) * w, base + math.sin(a) * w * 0.55))
    return pts


def hellfire_icon():
    c = Canvas(40, 40)
    layers = [(1.0, P.FIRE[1]), (0.78, P.FIRE[2]), (0.58, P.FIRE[3]), (0.38, P.FIRE[4]), (0.2, P.FIRE[5])]
    for k, col in layers:
        pts = flame_poly(20, 31, 14 * k + 1, 28 * k, [(0.18, 5, 0.3), (0.08, 9, 1.0)])
        c.poly(pts, col)
    # licks of flame breaking off
    c.poly([(8, 16), (5, 6), (11, 13)], P.FIRE[2])
    c.poly([(30, 12), (34, 3), (33, 15)], P.FIRE[2])
    c.outline(P.FIRE[0])
    c.outline(P.INK)
    return c


def fireball(frame):
    c = Canvas(40, 40)
    y, x = grid(c)
    hx, hy, hr = 29, 20, 7.5 + (frame == 2) * 0.5
    wav = [0.0, 1.2, 2.4][frame]
    # tail: tapering wedge from head to the left with wavy edges, split in frame 2
    t = np.clip((hx - x) / 27.0, 0, 1)
    half = hr * (1 - t) ** 0.9 + 0.3
    centre = hy + np.sin(t * 7 + wav) * 1.6 * t
    tail = (x < hx) & (x > 1) & (np.abs(y - centre) < half)
    if frame == 2:
        tail |= (x < hx) & (x > 6) & (np.abs(y - (centre - 7 * t)) < half * 0.6)
        tail |= (x < hx) & (x > 6) & (np.abs(y - (centre + 7 * t)) < half * 0.6)
    head = c.m_ellipse(hx, hy, hr, hr)
    m = tail | head
    # heat bands: distance from the head centre (elongated along the tail)
    d = np.sqrt(((x - hx) / 2.6) ** 2 + (y - hy) ** 2) / hr
    inten = np.clip(1.05 - d + 0.12 * np.sin(x * 0.9 + wav * 2), 0, 1)
    band(c, m, inten, [P.FIRE[1], P.FIRE[2], P.FIRE[3], P.FIRE[4], P.FIRE[5]], [0.12, 0.35, 0.6, 0.82])
    c.outline(P.FIRE[0])
    return c


def extreme_force():
    c = Canvas(40, 40)
    # a dark, rim-lit figure thrown backwards by the blast
    parts = [
        ((34, 27), (36, 33), 1.6), ((36, 33), (38, 38), 1.5),      # back leg
        ((33, 13), (27, 14), 1.4), ((27, 14), (23, 10), 1.3),      # back arm flung forward
        ((32, 25), (29, 31), 1.8), ((29, 31), (25, 34), 1.6),      # front leg kicked up
        ((32, 26), (30, 15), 2.6),                                 # torso
        ((31, 15), (26, 19), 1.5), ((26, 19), (22, 18), 1.4),      # front arm
    ]
    m = np.zeros((40, 40), bool)
    for a, b, r in parts:
        m |= c.m_capsule(a[0], a[1], b[0], b[1], r)
    head = c.m_ellipse(31.5, 8.5, 4.6, 4.3)
    m |= head
    shaded(c, m, (P.SHADOW[0], P.SHADOW[1], P.SHADOW[4]), light=(1, -1))
    c.paint(head & (c.m_ellipse(31.5, 8.5, 4.6, 4.3) & ~shift(head, 1, -1)), P.SHADOW[4])
    c.outline(P.INK)
    # red force arrow with speed lines
    arrow = c.m_rect(2, 17, 14, 22) | c.m_poly([(13, 11), (23, 19.5), (13, 28)])
    shaded(c, arrow, (P.RED[2], P.RED[3], P.RED[5]))
    c.paint(dilate(arrow) & ~arrow, P.INK)
    for (x0, x1, yy) in ((1, 8, 12), (3, 10, 27), (0, 5, 31), (2, 7, 8)):
        c.paint(c.m_rect(x0, yy, x1, yy), P.RED[4])
    # impact sparks
    for (x, y) in ((24, 14), (25, 24), (21, 9), (26, 27)):
        c.px(x, y, P.FIRE[4])
    return c


def shadow_sink():
    c = Canvas(40, 40)
    fig = CH.draw_player(dict(CH.STAND_P), scale=0.78, snap=False)
    op = fig.opaque(8)
    ys, xs = np.nonzero(op)
    sub = fig.a[ys.min():ys.max() + 1, xs.min():xs.max() + 1].copy()
    # recolour the figure as a pale ghostly shade
    lum = sub[..., :3].astype(np.float32).mean(-1, keepdims=True) / 255.0
    lo, hi = np.array(P.STONE[3][:3], np.float32), np.array(P.STONE[6][:3], np.float32)
    rgb = lo + (hi - lo) * np.clip(lum * 3.2, 0, 1)
    sub[..., :3] = rgb.astype(np.uint8)
    tmp = Canvas(sub.shape[1], sub.shape[0])
    tmp.a = sub
    ox = 20 - tmp.w // 2
    c.blit(tmp, ox, 2)
    # the lower body sinks into a pool of shadow: fade with a dither
    y, x = grid(c)
    pool_y = 33
    fade = (y > pool_y - 6) & (((x.astype(int) + y.astype(int)) % 2 == 0) | (y > pool_y - 2))
    c.a[fade & (y < pool_y + 1)] = 0
    pool = c.m_ellipse(20, pool_y + 1.5, 13, 3.2)
    c.paint(pool, P.SHADOW[1])
    c.paint(c.m_ellipse(20, pool_y + 1, 10, 1.8), P.SHADOW[0])
    c.paint(pool & ~shift(pool, 0, -1), P.SHADOW[3])
    for (wx, wy) in ((10, 27), (29, 25), (13, 22), (27, 30)):
        c.px(wx, wy, P.SHADOW[4])
    c.outline(P.INK)
    return c


def stasis_icon():
    c = Canvas(40, 40)
    ring = c.m_ellipse(20, 20, 19.5, 19.5)
    c.paint(ring, P.INK)
    inner = c.m_ellipse(20, 20, 17.5, 17.5)
    radial(c, inner, 20, 20, 18, [P.BLUE_NIGHT[0], P.BLUE_NIGHT[1], P.BLUE_NIGHT[2]], [0.3, 0.6])
    c.paint(ring & ~c.m_ellipse(20, 20, 18.5, 18.5), P.STEEL[2])
    y, x = grid(c)
    glass = (np.abs(x - 20) <= 1.4 + 0.1 * (y - 20) ** 2) & (np.abs(y - 20) <= 11)
    c.paint(glass, P.CYAN[1])
    c.paint(glass & ~shift(glass, -1, 0), P.CYAN[3])
    c.paint(glass & ~shift(glass, 1, 0), P.CYAN[2])
    sand_top = glass & (y > 13) & (y < 20)
    sand_bot = glass & (y > 26)
    stream = (np.abs(x - 20) < 0.6) & (y >= 19) & (y <= 27)
    c.paint(sand_top | sand_bot | stream, P.GOLD[3])
    c.paint((sand_top | sand_bot) & ~shift(sand_top | sand_bot, 0, -1), P.GOLD[4])
    for yy in (7, 31):
        cap = c.m_rect(9, yy, 30, yy + 2)
        shaded(c, cap, (P.GREEN[1], P.GREEN[2], P.GREEN[3]))
        c.paint(dilate(cap) & ~cap & inner, P.INK)
    c.px(12, 9, P.GREEN[4])
    return c


def stasis_bubble():
    """White-based bubble (the prefab tints it pale yellow, ~25% alpha)."""
    c = Canvas(80, 80)
    y, x = grid(c)
    r = np.sqrt((x - 40) ** 2 + (y - 40) ** 2)
    disk = r <= 40
    c.paint(disk, P.hx("#f4f6f8"))
    c.paint(disk & (r > 34), P.hx("#e6ecf2"))
    c.paint(disk & (r > 38), P.hx("#d4dde8"))
    c.paint(disk & (r > 39.2), P.hx("#c4cfdc"))
    ang = np.degrees(np.arctan2(y - 40, x - 40))
    hl = disk & (np.abs(r - 31) < 1.6) & (ang > -160) & (ang < -110)
    c.paint(hl, P.hx("#ffffff"))
    c.paint(c.m_ellipse(22, 22, 3, 3), P.hx("#ffffff"))
    c.paint(disk & (np.abs(r - 33) < 1) & (ang > 20) & (ang < 70), P.hx("#dde5ee"))
    return c


def traitor_icon():
    c = Canvas(40, 40)
    g = CH.draw_guard(dict(CH.STAND_G), scale=0.8, snap=False)
    cursed = CH.draw_guard(dict(CH.STAND_G, skin="cursed", face="angry", fua=-100, fla=-95, bua=95, bla=110),
                           scale=0.8, snap=False)
    # crop to the drawn area and put the corrupted guard behind, pointing
    for fig, ox, oy, flip in ((cursed, -2, -1, False), (g, 17, 9, False)):
        op = fig.opaque(8)
        ys, xs = np.nonzero(op)
        sub = fig.a[ys.min():ys.max() + 1, xs.min():xs.max() + 1].copy()
        if fig is cursed:
            sub = sub[:, ::-1]  # face the blue guard
        tmp = Canvas(sub.shape[1], sub.shape[0])
        tmp.a = sub
        c.blit(tmp, ox, oy)
    return c


def traitor_marker():
    c = Canvas(40, 40)
    pts = []
    for i in range(160):
        t = i / 159
        a = t * 3.1 * math.pi
        r = 13 * (1 - t) + 1.5
        pts.append((20 + math.cos(a + 0.3) * r, 12 + math.sin(a + 0.3) * r * 0.7 + 0 * t))
    # tail curling down
    for i in range(1, 40):
        t = i / 39
        pts.insert(0, (20 + 13 * math.cos(0.3) - math.sin(t * 3.5) * 5 * t - 2 * t,
                       12 + 13 * 0.7 * math.sin(0.3) + t * 26))
    m = np.zeros((40, 40), bool)
    for i in range(len(pts) - 1):
        k = i / len(pts)
        rr = 2.6 * (1 - k) + 0.8
        m |= c.m_capsule(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], rr)
    shaded(c, m, (P.RED[1], P.RED[2], P.RED[4]))
    inner = m & ~dilate(~m, n=1)
    c.paint(inner & ~shift(m, 1, 1), P.RED[3])
    c.outline(P.RED[0])
    return c


def arrow_mask(c, x0, x1, yc, shaft, head):
    return c.m_rect(x0, yc - shaft, x1 - head, yc + shaft) | c.m_poly(
        [(x1 - head - 0.5, yc - head), (x1 + 0.5, yc + 0.5), (x1 - head - 0.5, yc + head + 1)])


def translocation_icon():
    c = Canvas(40, 40)
    big = arrow_mask(c, 2, 30, 19.5, 1.5, 8)
    small1 = arrow_mask(c, 20, 37, 7, 1, 5)
    small2 = arrow_mask(c, 20, 37, 32, 1, 5)
    for m in (small1, small2, big):
        shaded(c, m, (P.CYAN[1], P.CYAN[3], P.CYAN[4]))
        c.paint(dilate(m) & ~m, P.CYAN[0])
    # streaks behind the arrows
    for (x0, x1, yy) in ((10, 17, 7), (9, 17, 32), (0, 1, 19)):
        c.paint(c.m_rect(x0, yy, x1, yy), P.CYAN[2])
    c.outline(P.INK)
    return c


def translocation_marker():
    c = Canvas(40, 40)
    y, x = grid(c)
    dx, dy = x - 20, y - 20
    r = np.sqrt(dx * dx + dy * dy)
    th = np.arctan2(dy, dx)
    arms = 4
    phase = (th * arms / (2 * math.pi) + r / 9.0) % 1.0
    width = 0.42 * np.clip(1 - r / 21, 0, 1) + 0.06
    m = (phase < width) & (r < 20.5) & (r > 1.5) | (r < 4)
    inten = np.clip(1 - r / 20, 0, 1) * 0.8 + (phase < width * 0.4) * 0.25
    band(c, m, inten, [P.CYAN[1], P.CYAN[2], P.CYAN[3], P.CYAN[4]], [0.25, 0.5, 0.78])
    c.paint(c.m_ellipse(20, 20, 2, 2), P.WHITE)
    c.outline(P.CYAN[0])
    return c


def mimic_icon():
    c = Canvas(40, 40)
    y, x = grid(c)
    u, v = x - 20, y - 21
    head = (u / 18.5) ** 2 + (v / 16.5) ** 2 <= 1
    from .rig import sphere_levels
    inten = sphere_levels(u, v, 18.5, 16.5)
    rim = 6.0 + 0.0 * u
    cap = head & (v < rim - 2)
    red = head & (v >= rim - 2) & (v < rim + 3)
    face = head & (v >= rim + 3)
    band(c, cap, inten, P.HOOD, [0.3, 0.55, 0.75, 0.9, 0.97])
    band(c, red, inten, P.HOOD_RIM, [0.2, 0.45, 0.72])
    c.paint(face, P.SHADOW[0])
    # blue domino mask across the hood
    mask = (np.abs(v + 3 - 0.012 * u * u) < 4.5) & (np.abs(u) < 19) & head | \
           (np.abs(v + 3) < 3.5) & (np.abs(u) < 20.5) & (np.abs(u) > 16)
    band(c, mask, inten, [P.GUARD_BLUE[1], P.GUARD_BLUE[2], P.GUARD_BLUE[3], P.GUARD_BLUE[4]], [0.3, 0.6, 0.85])
    for ex in (-8, 8):
        eye = ((u - ex) / 4.2) ** 2 + ((v + 3) / 2.4) ** 2 <= 1
        c.paint(eye, P.INK)
        c.paint(eye & ((u - ex) / 4.2 < -0.2) & (v + 3 < 0), P.SHADOW[1])
    c.paint(dilate(mask) & ~mask & head, P.GUARD_BLUE[0])
    c.outline(P.INK)
    return c


def mimic_marker():
    c = Canvas(40, 40)
    rnd = np.random.default_rng(11)
    y, x = grid(c)
    m = np.zeros((40, 40), bool)
    light = np.zeros((40, 40), np.float32)
    for (px, py, r) in ((9, 22, 6.5), (17, 17, 7.5), (26, 18, 7), (32, 23, 5.5), (20, 25, 7), (12, 28, 4.5),
                        (29, 28, 4.5)):
        inside = (x - px) ** 2 + (y - py) ** 2 <= r * r
        m |= inside
        li = np.clip(1 - np.sqrt((x - (px - r * 0.35)) ** 2 + (y - (py - r * 0.45)) ** 2) / (r * 1.3), 0, 1)
        light = np.where(inside, np.maximum(light, li), light)
    band(c, m, light, [P.GOLD[1], P.GOLD[2], P.GOLD[3], P.GOLD[4], P.GOLD[5]], [0.12, 0.35, 0.6, 0.85])
    c.outline(P.GOLD[0])
    return c


# ------------------------------------------------------------ action icons
def action_icon(kind):
    c = Canvas(40, 40)
    y, x = grid(c)
    # parchment tile (the originals were drawn on white) with an inked frame
    c.paint(np.ones((40, 40), bool), P.PAPER[3])
    vign = np.sqrt((x - 20) ** 2 + (y - 20) ** 2)
    c.paint(vign > 19, P.PAPER[2])
    c.paint(vign > 23, P.PAPER[1])
    c.paint(((x.astype(int) * 7 + y.astype(int) * 13) % 23 == 0) & (vign < 19), P.PAPER[4])
    pose = {
        "club": dict(CH.STAND_P, weapon="club", fua=115, fla=150, wang=175, lean=4, tilt=6),
        "stab": dict(CH.STAND_P, weapon="knife", fua=70, fla=88, wang=92, lean=10, tilt=10),
        "swipe": dict(CH.STAND_P, fua=80, fla=110, claw=2, lean=8, tilt=10),
    }[kind]
    fig = CH.draw_player(pose, scale=1.0, snap=False)
    op = fig.opaque(8)
    ys, xs = np.nonzero(op)
    top = ys.min()
    cx = (xs.min() + xs.max()) // 2
    sub = fig.a[top:top + 38, cx - 19:cx + 19].copy()
    tmp = Canvas(sub.shape[1], sub.shape[0])
    tmp.a = sub
    figm = np.zeros((40, 40), bool)
    sub = sub[:37]
    tmp.a = sub
    figm[3:3 + sub.shape[0], 1:1 + sub.shape[1]] = sub[..., 3] > 8
    c.blit(tmp, 1, 3)
    if kind == "swipe":  # three claw-slash trails
        for i, col in enumerate((P.PURPLE[3], P.PURPLE[3], P.PURPLE[2])):
            rr = np.sqrt((x - 12) ** 2 + (y - 8) ** 2)
            arc = (np.abs(rr - (22 + i * 3)) < 0.75) & (x > 26) & (y > 12) & (y < 36)
            c.paint(arc & ~figm, col)
    frame = (x < 1.2) | (x > 38.8) | (y < 1.2) | (y > 38.8)
    c.paint(frame, P.INK)
    c.paint(((x > 1) & (x < 2)) | ((y > 1) & (y < 2)), P.WOOD[3])
    c.paint(((x > 38) & (x < 39)) | ((y > 38) & (y < 39)), P.WOOD[1])
    return c


# ------------------------------------------------------------------ sentry
def sentry(state):
    W, H = 69, 35
    c = Canvas(W, H)
    y, x = grid(c)
    tint = {"green": (P.MOSS, P.GREEN), "grey": (P.STONE, P.STEEL), "red": ([P.mix(s, r, 0.35) for s, r in zip(
        P.STONE, P.RED + [P.RED[-1]])], P.RED)}[state]
    stone, glow = tint
    if state == "green":
        stone = [P.mix(s, m, 0.45) for s, m in zip(P.STONE, P.MOSS + [P.MOSS[-1]])]
    # pedestal
    ped = c.m_poly([(28, 20), (41, 20), (38, 30), (31, 30)]) | c.m_rect(26, 29, 43, 31)
    shaded(c, ped, (stone[1], stone[2], stone[3]))
    c.paint(c.m_rect(26, 31, 43, 31), stone[1])
    # stone saucer body
    body = c.m_ellipse(34.5, 12, 29, 9)
    band(c, body, np.clip(1 - np.sqrt(((x - 26) / 34) ** 2 + ((y - 6) / 14) ** 2), 0, 1),
         [stone[1], stone[2], stone[3], stone[4], stone[5]], [0.12, 0.3, 0.5, 0.7])
    # carved band + runes
    groove = body & (np.abs(y - (12 + 0.002 * (x - 34.5) ** 2)) < 0.6)
    c.paint(groove, stone[1])
    for rx in range(12, 60, 6):
        c.paint(c.m_rect(rx, 14, rx, 15) & body, stone[1])
        c.paint(c.m_rect(rx + 1, 16, rx + 2, 16) & body, stone[1])
    rnd = np.random.default_rng(3)
    for _ in range(40):
        px_, py_ = rnd.integers(6, 63), rnd.integers(4, 20)
        if body[py_, px_]:
            c.px(px_, py_, stone[rnd.integers(1, 4)])
    # lens eye in the top-right
    gx, gy = 49, 7
    eye = c.m_ellipse(gx, gy, 3.6, 3.0)
    c.paint(dilate(eye) & body, stone[0])
    c.paint(eye, glow[2])
    c.paint(c.m_ellipse(gx, gy, 2.0, 1.6), glow[3])
    c.px(gx - 1, gy - 1, glow[4])
    c.outline(P.INK)
    return c


def build():
    w = []
    w.append(save(fit_scale(key().to_image(), (200, 200), S), IC + "IconItem_Key.png"))
    w.append(save(fit_scale(chalice().to_image(), (200, 200), S), IC + "IconsItem_Chalice.png"))
    w.append(save(fit_scale(ledger().to_image(), (200, 200), S), IC + "IconItem_Ledger.png"))
    w.append(save(fit_scale(wall_button(True).to_image(), (200, 200), S), IC + "IconItem_Button_Pressed.png"))
    w.append(save(fit_scale(wall_button(False).to_image(), (200, 200), S), IC + "IconItem_Button_Unpressed.png"))
    w.append(save(fit_scale(hellfire_icon().to_image(), (200, 200), S), IC + "HellfireBlast_Icon.png"))
    for i in range(3):
        w.append(save(fit_scale(fireball(i).to_image(), (200, 200), S), IC + f"HellfireBlast_Marker0{i}.png"))
    ef = extreme_force().to_image()
    w.append(save(fit_scale(ef, (200, 200), S), IC + "ExtremeForce_Icon.png"))
    w.append(save(fit_scale(ef, (400, 400), 10), "Temps/ExtremeForceIcon.png"))
    w.append(save(fit_scale(shadow_sink().to_image(), (200, 200), S), IC + "ShadowSink_Icon.png"))
    w.append(save(fit_scale(stasis_icon().to_image(), (200, 200), S), IC + "Stasis_Icon.png"))
    w.append(save(fit_scale(stasis_bubble().to_image(), (400, 400), S), IC + "StasisBubble.png"))
    w.append(save(fit_scale(traitor_icon().to_image(), (200, 200), S), IC + "Traitor_Icon.png"))
    w.append(save(fit_scale(traitor_marker().to_image(), (200, 200), S), IC + "Traitor_Marker.png"))
    w.append(save(fit_scale(translocation_icon().to_image(), (200, 200), S), IC + "Translocation_Icon.png"))
    w.append(save(fit_scale(translocation_marker().to_image(), (200, 200), S), IC + "Translocation_Marker.png"))
    w.append(save(fit_scale(mimic_icon().to_image(), (200, 200), S), IC + "Mimic_Icon.png"))
    w.append(save(fit_scale(mimic_marker().to_image(), (200, 200), S), IC + "Mimic_Marker.png"))
    for kind, fn in (("club", "Club"), ("stab", "Stab"), ("swipe", "Swipe")):
        w.append(save(fit_scale(action_icon(kind).to_image(), (200, 200), S), IC + f"ActionIcon_{fn}.png"))
    for st, fn in (("green", "Green"), ("grey", "Grey"), ("red", "Red")):
        w.append(save(fit_scale(sentry(st).to_image(), (414, 210), 6), f"Finals/Sentry_ArtAssets/Sentry_{fn}.png"))
    return w
