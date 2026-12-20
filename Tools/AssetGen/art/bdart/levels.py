"""Level backgrounds and level props (tables, trapdoor, wooden door).

How the geometry is kept:
  * Every ledge, stair, wall and platform is painted from the collider shapes
    baked in level_geometry.json (see extract_level_geometry.py).  Those
    colliders were authored on top of the 2019 art, so painting the trim
    exactly over them keeps the art aligned with gameplay.
  * Low-frequency information that is not in the prefabs (the coloured light
    washes, where moss / hedges / sky were) comes from bdart/reference/*.png,
    a one-sample-per-block copy of the original backgrounds.
  * Props (windows, doors, bookshelves, beds...) are placed with bounding boxes
    measured from the original images (source-pixel coordinates below).

Everything is painted on a low-res grid (one cell = SCALE source pixels), lit,
reduced to a limited palette and nearest-neighbour upscaled.
"""
import json
import math
import os

import numpy as np
from PIL import Image, ImageFilter

from . import palette as P
from .canvas import asset_path, rng, save

HERE = os.path.dirname(os.path.abspath(__file__))
GEO = json.load(open(os.path.join(HERE, "level_geometry.json")))
Image.MAX_IMAGE_PIXELS = None

BAYER4 = (np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]], np.float32) + 0.5) / 16 - 0.5


def C(c):
    """palette colour -> float rgb array"""
    return np.array(c[:3], np.float32) / 255.0


def ramp(r):
    return [C(c) for c in r]


# =============================================================== the painter
class Scene:
    """Float RGB albedo + emissive layer on a low-res grid."""

    def __init__(self, W, H, s):
        self.W, self.H, self.s = W, H, s
        self.w, self.h = -(-W // s), -(-H // s)
        self.alb = np.zeros((self.h, self.w, 3), np.float32)
        self.emit = np.zeros((self.h, self.w), bool)       # unaffected by lighting
        self.unlit_floor = np.zeros((self.h, self.w), np.float32)  # min light level (props stay readable)
        self.neutral = np.zeros((self.h, self.w), bool)      # lit by light intensity only (keeps prop colours)
        yy, xx = np.mgrid[0:self.h, 0:self.w].astype(np.float32)
        self.xx, self.yy = xx + 0.5, yy + 0.5               # cell centres in art units

    # ------------------------------------------------------------- coords
    def a(self, v):
        """source pixels -> art units"""
        return v / self.s

    def box(self, x0, y0, x1, y1):
        """mask of cells whose centre lies inside the source-pixel box"""
        s = self.s
        return (self.xx * s >= x0) & (self.xx * s < x1) & (self.yy * s >= y0) & (self.yy * s < y1)

    def ibox(self, x0, y0, x1, y1):
        """integer art-cell bounds for a source-pixel box"""
        s = self.s
        return (int(round(x0 / s)), int(round(y0 / s)), int(round(x1 / s)), int(round(y1 / s)))

    def poly(self, pts):
        from PIL import ImageDraw
        im = Image.new("L", (self.w, self.h), 0)
        ImageDraw.Draw(im).polygon([(x / self.s - 0.5, y / self.s - 0.5) for x, y in pts], fill=255)
        return np.array(im) > 0

    def disc(self, cx, cy, r):
        return (self.xx - cx / self.s) ** 2 + (self.yy - cy / self.s) ** 2 <= (r / self.s) ** 2

    def put(self, mask, col, emit=False, floor=None, neutral=None):
        self.alb[mask] = col if not isinstance(col, np.ndarray) or col.ndim == 1 else col[mask]
        if emit:
            self.emit[mask] = True
        else:
            self.emit[mask] = False
        if floor is not None:
            self.unlit_floor[mask] = floor
        if neutral is not None:
            self.neutral[mask] = neutral


def edges(m):
    """(top, bottom, left, right) edge masks of a boolean mask"""
    up = np.zeros_like(m); up[1:] = m[:-1]
    dn = np.zeros_like(m); dn[:-1] = m[1:]
    lf = np.zeros_like(m); lf[:, 1:] = m[:, :-1]
    rt = np.zeros_like(m); rt[:, :-1] = m[:, 1:]
    return m & ~up, m & ~dn, m & ~lf, m & ~rt


def grow(m, n=1):
    for _ in range(n):
        g = m.copy()
        g[1:] |= m[:-1]; g[:-1] |= m[1:]; g[:, 1:] |= m[:, :-1]; g[:, :-1] |= m[:, 1:]
        m = g
    return m


def bevel(sc, m, base, hi, lo, outline=None):
    """flat fill with 1px light top/left edge, dark bottom/right edge"""
    t, b, l, r = edges(m)
    sc.put(m, base)
    sc.put((t | l) & m, hi)
    sc.put((b | r) & m & ~(t | l), lo)
    if outline is not None:
        sc.put(grow(m) & ~m, outline)


# ============================================================ textures
def voronoi_stones(w, h, cell, seed, jitter=0.8):
    """Rough-cut stone wall: returns (stone id, edge mask, distance-to-edge)."""
    R = rng(seed)
    gw, gh = w // cell + 3, h // cell + 3
    px = (np.arange(gw)[None, :] + 0.5 + (R.random((gh, gw)) - 0.5) * jitter) * cell - cell
    py = (np.arange(gh)[:, None] + 0.5 + (R.random((gh, gw)) - 0.5) * jitter) * cell - cell
    py = py * 0.75  # flatter stones
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    gx = ((xx + cell) // cell).astype(int)
    gy = ((yy / 0.75 + cell) // cell).astype(int)
    best = np.full((h, w), 1e9, np.float32)
    second = np.full((h, w), 1e9, np.float32)
    ident = np.zeros((h, w), int)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            cx = np.clip(gx + dx, 0, gw - 1)
            cy = np.clip(gy + dy, 0, gh - 1)
            d = (xx - px[cy, cx]) ** 2 + ((yy - py[cy, cx]) * 1.3) ** 2
            d = np.sqrt(d)
            closer = d < best
            second = np.where(closer, best, np.minimum(second, d))
            ident = np.where(closer, cy * gw + cx, ident)
            best = np.where(closer, d, best)
    gap = second - best
    return ident, gap < 1.15, gap


def bricks(w, h, bw, bh, seed, offset_rows=True):
    """Regular ashlar blocks: returns (block id, mortar mask, top-edge, left-edge)."""
    R = rng(seed)
    yy, xx = np.mgrid[0:h, 0:w]
    row = yy // bh
    shift = np.where(row % 2 == 1, bw // 2, 0) if offset_rows else 0
    # slight per-row variation in block width for a hand-laid look
    col = (xx + shift) // bw
    ident = row * 10007 + col
    mortar = ((yy % bh) == 0) | (((xx + shift) % bw) == 0)
    top = (yy % bh) == 1
    left = ((xx + shift) % bw) == 1
    return ident, mortar, top, left


def hashf(ident, seed):
    """deterministic [0,1) per id"""
    v = (ident.astype(np.int64) * 2654435761 + seed * 97531) % 4294967296
    v = (v ^ (v >> 13)) * 1274126177 % 4294967296
    return (v % 10007) / 10007.0


def sample_ref(name, sc, block, step=1, blur=0):
    """Reference colour map resampled to the scene grid (float rgb)."""
    ref = Image.open(os.path.join(HERE, "reference", name + ".png")).convert("RGB")
    if blur:
        ref = ref.filter(ImageFilter.GaussianBlur(blur))
    a = np.asarray(ref, np.float32) / 255.0
    off = block // 2 - 1
    fx = (sc.xx * sc.s - off) / (block * step)
    fy = (sc.yy * sc.s - off) / (block * step)
    fx = np.clip(fx, 0, a.shape[1] - 1.001)
    fy = np.clip(fy, 0, a.shape[0] - 1.001)
    x0, y0 = fx.astype(int), fy.astype(int)
    tx, ty = (fx - x0)[..., None], (fy - y0)[..., None]
    return (a[y0, x0] * (1 - tx) * (1 - ty) + a[y0, x0 + 1] * tx * (1 - ty)
            + a[y0 + 1, x0] * (1 - tx) * ty + a[y0 + 1, x0 + 1] * tx * ty)


def lum(rgb):
    return rgb[..., 0] * 0.3 + rgb[..., 1] * 0.59 + rgb[..., 2] * 0.11


def posterize_light(light, levels, sc, dither=0.55):
    """Quantise light intensity into bands, with ordered dithering only on band edges."""
    L = np.maximum(lum(light), 1e-4)
    by = BAYER4[(sc.yy.astype(int)) % 4, (sc.xx.astype(int)) % 4]
    q = np.floor(L * levels + 0.5 + by * dither) / levels
    q = np.maximum(q, 0.0)
    return light * (q / L)[..., None]


def quantize(rgb, colors, seed_img=None):
    im = Image.fromarray((np.clip(rgb, 0, 1) * 255 + 0.5).astype(np.uint8), "RGB")
    q = im.quantize(colors=colors, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    return q.convert("RGB")


def finish(sc, light, colors=128):
    grey = np.repeat(lum(light)[..., None], 3, -1)
    light = np.where(sc.neutral[..., None], grey * 0.85 + light * 0.15, light)
    lit = sc.alb * np.maximum(light, sc.unlit_floor[..., None])
    q = np.asarray(quantize(lit, colors), np.float32) / 255.0
    # emissive pixels (glows, sky, flames) keep their exact palette colours
    out = np.where(sc.emit[..., None], sc.alb, q)
    im = Image.fromarray((np.clip(out, 0, 1) * 255 + 0.5).astype(np.uint8), "RGB")
    up = im.resize((sc.w * sc.s, sc.h * sc.s), Image.NEAREST).crop((0, 0, sc.W, sc.H))
    return up


# ================================================================= pieces
WOODR = ramp(P.WOOD)
STONER = ramp(P.STONE)
MOSSR = ramp(P.MOSS)
GOLDR = ramp(P.GOLD)
REDR = ramp(P.RED)
INK = C(P.INK)


def shape_by_name(level, name):
    return [s for s in GEO[level]["shapes"] if s["name"] == name]


def lights_of(level):
    return [i for i in GEO[level]["instances"] if i["prefab"] == "Light Area"]


def plank_beam(sc, m, wood, seam=22, seed=0, horizontal=True):
    """Fill a (thin) mask as a wooden beam: highlight top, shadow bottom, seams."""
    t, b, l, r = edges(m)
    sc.put(m, wood[3])
    # subtle grain: darker rows in the middle
    if horizontal:
        mid = m & ~t & ~b & ~shift_dn(t) & (((sc.yy.astype(int)) % 3) == 0)
        sc.put(mid & ((sc.xx.astype(int) * 7 + seed) % 5 > 1), wood[2])
        sc.put(t, wood[5])
        sc.put(shift_dn(t) & m & ~b, wood[4])
        sc.put(b, wood[1])
        X = sc.xx.astype(int)
        s1 = m & ((X + seed * 5) % seam == 0) & ~t
        sc.put(s1, wood[1])
        sc.put(m & ((X + seed * 5) % seam == 1) & ~t & ~b, wood[4])
        # nail heads
        sc.put(m & ((X + seed * 5) % seam == 3) & shift_dn(shift_dn(t)) & ~b, wood[0])
    else:
        sc.put(l, wood[5])
        sc.put(r, wood[1])
    sc.put(grow(m) & ~m & ~sc._trim, INK)
    sc.neutral[m] = True
    sc.unlit_floor[m] = np.maximum(sc.unlit_floor[m], 0.5)
    sc._trim |= m


def shift_dn(m):
    o = np.zeros_like(m); o[1:] = m[:-1]; return o


def shift_up(m):
    o = np.zeros_like(m); o[:-1] = m[1:]; return o


def stairs(sc, pts, wood, step_h=3):
    """Paint a diagonal stair band as stepped treads + stringer."""
    band = sc.poly(pts)
    if not band.any():
        return
    ys, xs = np.nonzero(band)
    x0, x1 = xs.min(), xs.max()
    top = np.full(sc.w, -1)
    bot = np.full(sc.w, -1)
    for x in range(x0, x1 + 1):
        col = np.nonzero(band[:, x])[0]
        if len(col):
            top[x], bot[x] = col.min(), col.max()
    # direction: which end is higher?
    xs_ok = np.nonzero(top >= 0)[0]
    left_high = top[xs_ok[0]] < top[xs_ok[-1]]
    stair = np.zeros_like(band)
    tread = np.zeros_like(band)
    riser = np.zeros_like(band)
    ymin = top[xs_ok].min()
    for x in xs_ok:
        # quantise the top surface to steps, measured from the highest point
        k = int(math.floor((top[x] - ymin) / step_h + 0.5))
        ty = ymin + k * step_h
        stair[ty:bot[x] + 1, x] = True
        tread[ty, x] = True
    # risers: columns where the tread height changes
    for x in xs_ok[1:]:
        if x - 1 in xs_ok:
            a = np.nonzero(tread[:, x])[0]
            b = np.nonzero(tread[:, x - 1])[0]
            if len(a) and len(b) and a[0] != b[0]:
                xx = x if a[0] > b[0] else x - 1     # riser on the lower side
                lo, hi = sorted((a[0], b[0]))
                riser[lo:hi + 1, xx] = True
    t, b, l, r = edges(stair)
    sc.put(stair, wood[2])
    # stringer grain
    sc.put(stair & (((sc.xx + sc.yy).astype(int) % 4) == 0) & ~t, wood[1])
    sc.put(b, wood[0])
    sc.put(tread | (shift_dn(tread) & stair & ~b), wood[4])
    sc.put(tread, wood[5])
    sc.put(riser & stair & ~tread, wood[3])
    sc.put(grow(stair) & ~stair & ~sc._trim, INK)
    sc.neutral[stair] = True
    sc.unlit_floor[stair] = np.maximum(sc.unlit_floor[stair], 0.5)
    sc._trim |= stair


def glow_orb(sc, cx, cy, r_core, col_ramp, rays=True):
    """Emissive light orb: bright core, banded halo rings, 4-point sparkle."""
    cr = ramp(col_ramp)
    d = np.sqrt((sc.xx - cx / sc.s) ** 2 + (sc.yy - cy / sc.s) ** 2)
    r = r_core / sc.s
    sc.put(d <= r * 1.9, cr[2], emit=True)
    sc.put(d <= r * 1.45, cr[3], emit=True)
    sc.put(d <= r, cr[4], emit=True)
    sc.put(d <= r * 0.5, np.array([1, 1, 1], np.float32), emit=True)
    if rays:
        ax = np.abs(sc.xx - cx / sc.s); ay = np.abs(sc.yy - cy / sc.s)
        ray = ((ax < 0.6) & (ay < r * 3.2)) | ((ay < 0.6) & (ax < r * 3.2))
        sc.put(ray & (d > r * 1.9), cr[3], emit=True)
        diag = (np.abs(ax - ay) < 0.6) & (d < r * 2.4) & (d > r * 1.9)
        sc.put(diag, cr[2], emit=True)


def wash_light(refb, gain, sat, ambient, gamma=0.85):
    """Light map from the original's blurred colour: keeps where and what colour
    the original glowed, with boosted saturation."""
    L = np.maximum(lum(refb), 1e-3)[..., None]
    hue = refb / L
    hue = 1 + (hue - 1) * sat
    hue = np.clip(hue, 0.05, 3.0)
    inten = np.clip(L * gain, 0, 1.4) ** gamma
    return hue * inten + ambient


def light_field(sc, sources, ambient):
    """Sum of coloured radial lights (rgb float), source = (x,y,radius_px,rgb,intensity)."""
    L = np.zeros((sc.h, sc.w, 3), np.float32) + np.asarray(ambient, np.float32)
    for (x, y, rad, col, k) in sources:
        d = np.sqrt((sc.xx - x / sc.s) ** 2 + (sc.yy - y / sc.s) ** 2) / (rad / sc.s)
        f = np.clip(1 - d, 0, 1) ** 1.6 * k
        L += f[..., None] * np.asarray(col, np.float32)
    return L


# =================================================================== LEVEL 1
L1_PROPS = dict(
    window=(95, 100, 530, 575),
    crates=[(650, 512, 830, 659), (829, 421, 1028, 659), (1027, 549, 1168, 659)],
    clock=(1835, 1505, 55),
    vases=[((96, 1490, 196, 1649), P.LIGHTS["violet"]), ((2557, 1800, 2668, 1978), P.MAGENTA),
           ((2810, 1800, 2920, 1978), P.LIGHTS["violet"])],
    doors=[(3110, 1664, 3369, 1978), (3135, 2310, 3369, 2643)],
    table=(1903, 1848, 2200, 1980),
    shelf_big=(694, 2247, 2692, 2643), shelf_l=(536, 2392, 705, 2643), shelf_r=(2671, 2382, 2849, 2643),
    bones=(225, 2525, 465, 2643),
)


def paint_crate(sc, box, seed):
    m = sc.box(*box)
    x0, y0, x1, y1 = sc.ibox(*box)
    W = WOODR
    sc.put(m, W[3])
    X, Y = sc.xx.astype(int), sc.yy.astype(int)
    # horizontal planks
    ph = max(4, (y1 - y0) // 4)
    sc.put(m & ((Y - y0) % ph == 0), W[1])
    sc.put(m & ((Y - y0) % ph == 1), W[4])
    # frame
    fr = m & ((X <= x0 + 1) | (X >= x1 - 2) | (Y <= y0 + 1) | (Y >= y1 - 2))
    sc.put(fr, W[2])
    t, b, l, r = edges(m)
    sc.put(t | l, W[5])
    sc.put(b | r, W[1])
    # diagonal brace
    w, h = x1 - x0, y1 - y0
    t_ = (X - x0) / max(w, 1)
    diag = m & (np.abs((Y - y0) - (1 - t_) * h) < 1.3) & ~fr
    sc.put(diag, W[2])
    sc.put(shift_up(diag) & m & ~fr & ~diag, W[4])
    # corner nails
    for cx, cy in ((x0 + 1, y0 + 1), (x1 - 2, y0 + 1), (x0 + 1, y1 - 2), (x1 - 2, y1 - 2)):
        sc.put((X == cx) & (Y == cy), GOLDR[3])
    sc.put(grow(m) & ~m, INK)


def paint_window_night(sc, box):
    x0, y0, x1, y1 = box
    frame = sc.box(*box)
    inner = sc.box(x0 + 48, y0 + 48, x1 - 48, y1 - 36)
    bevel(sc, frame, STONER[3], STONER[5], STONER[1], outline=INK)
    # night sky with stars + moon
    BN = ramp(P.BLUE_NIGHT)
    Y = sc.yy
    ys = np.nonzero(inner.any(1))[0]
    yt, yb = ys.min(), ys.max()
    tt = (Y - yt) / max(1, yb - yt)
    by = BAYER4[sc.yy.astype(int) % 4, sc.xx.astype(int) % 4]
    band = np.clip((tt * 3 + by * 0.8).astype(int), 0, 3)
    sky = np.stack([BN[3], BN[2], BN[2], BN[1]])[band]
    sc.put(inner, sky, emit=True)
    R = rng("l1stars")
    iy, ix = np.nonzero(inner)
    for k in R.choice(len(iy), 14, replace=False):
        sc.alb[iy[k], ix[k]] = BN[5]
    # moon
    mx, my = x0 + (x1 - x0) * 0.33, y0 + 150
    moon = sc.disc(mx, my, 55) & inner
    sc.put(moon, C(P.hx("#e8ecff")), emit=True)
    sc.put(sc.disc(mx + 18, my - 12, 46) & moon, C(P.hx("#b8c4f0")), emit=True)
    # clouds
    for (cx, cy, rw) in ((x0 + 260, y0 + 300, 90), (x0 + 150, y0 + 330, 60), (x0 + 300, y0 + 380, 70)):
        cl = ((sc.xx - cx / sc.s) ** 2 / (rw / sc.s) ** 2 + (sc.yy - cy / sc.s) ** 2 / (0.35 * rw / sc.s) ** 2 <= 1) & inner
        sc.put(cl, BN[4], emit=True)
        sc.put(cl & ~shift_dn(cl), C(P.hx("#c0d4ff")), emit=True)
    # mullions
    X = sc.xx.astype(int)
    xm = int(round((x0 + x1) / 2 / sc.s))
    ym = int(round((y0 + y1) / 2 / sc.s))
    sc.put(inner & (X == xm), STONER[2], emit=False)
    sc.put(inner & (sc.yy.astype(int) == ym), STONER[2])
    # purple curtains + valance
    PU = ramp(P.PURPLE)
    for side in (0, 1):
        cx0 = x0 + 10 if side == 0 else x1 - 90
        cm = sc.box(cx0, y0 + 30, cx0 + 80, y1 - 10)
        # curtain tapers toward a tie-back
        Yr = (sc.yy * sc.s - y0) / (y1 - y0)
        width = 80 * (0.95 - 0.45 * np.exp(-((Yr - 0.62) / 0.12) ** 2))
        if side == 0:
            cm &= sc.xx * sc.s < x0 + 10 + width
        else:
            cm &= sc.xx * sc.s > x1 - 10 - width
        folds = ((sc.xx.astype(int) + (sc.yy.astype(int) // 6)) % 4)
        cols = np.stack([PU[2], PU[3], PU[2], PU[1]])[folds]
        sc.put(cm, cols)
        sc.put(cm & ~grow(~cm), cols)
        sc.put(grow(cm) & ~cm & ~inner, INK)
        tie = cm & (np.abs(Yr - 0.62) < 0.02)
        sc.put(tie, GOLDR[3])
    val = sc.box(x0 - 10, y0 - 10, x1 + 10, y0 + 45)
    bevel(sc, val, PU[2], PU[4], PU[0], outline=INK)
    sc.put(val & (sc.xx.astype(int) % 3 == 0) & ~edges(val)[0], PU[1])
    sc.put(val & (sc.yy.astype(int) == int(round((y0 + 45) / sc.s)) - 1), GOLDR[3])


def paint_vase(sc, box, col):
    x0, y0, x1, y1 = box
    cr = ramp(col)
    cx = (x0 + x1) / 2
    w = x1 - x0
    Y = (sc.yy * sc.s - y0) / (y1 - y0)
    # profile: neck, shoulder, belly, foot
    prof = np.interp(Y, [0, 0.08, 0.18, 0.3, 0.6, 0.88, 1.0], [0.42, 0.3, 0.28, 0.48, 0.5, 0.3, 0.36]) * w
    m = (np.abs(sc.xx * sc.s - cx) <= prof) & (Y >= 0) & (Y <= 1)
    sc.put(m, cr[2], floor=0.6, neutral=True)
    rel = (sc.xx * sc.s - cx) / np.maximum(prof, 1)
    sc.put(m & (rel < -0.35), cr[3])
    sc.put(m & (rel < -0.55) & (Y > 0.25) & (Y < 0.8), cr[4])
    sc.put(m & (rel > 0.55), cr[1])
    sc.put(m & (np.abs(Y - 0.45) < 0.03), GOLDR[3])
    sc.put(m & (np.abs(Y - 0.1) < 0.03), cr[0])
    sc.put(grow(m) & ~m, INK)
    # glazed pottery keeps its colour (slightly dimmed) instead of taking the wash
    sc.alb[m] *= 0.85
    sc.emit[m] = True


def paint_red_door(sc, box, double=True):
    x0, y0, x1, y1 = box
    m = sc.box(*box)
    R_ = REDR
    sc.put(m, R_[1], neutral=True, floor=0.5)
    bevel(sc, m, R_[1], R_[2], R_[0], outline=INK)
    X, Y = sc.xx * sc.s, sc.yy * sc.s
    pad = (x1 - x0) * 0.12
    n = 2 if double else 1
    for i in range(n):
        lx0 = x0 + pad + i * (x1 - x0 - pad) / n
        lx1 = x0 + (i + 1) * (x1 - x0 - pad) / n
        for (py0, py1) in ((y0 + 0.08 * (y1 - y0), y0 + 0.45 * (y1 - y0)), (y0 + 0.53 * (y1 - y0), y1 - 0.08 * (y1 - y0))):
            pm = sc.box(lx0, py0, lx1, py1)
            t, b, l, r = edges(pm)
            sc.put(pm, R_[2])
            sc.put(t | l, R_[0])
            sc.put((b | r) & ~(t | l), R_[3])
    # iron straps + ring handle
    for fy in (0.2, 0.8):
        st = m & (np.abs(Y - (y0 + fy * (y1 - y0))) < sc.s * 0.6)
        sc.put(st, STONER[2])
        sc.put(st & (sc.xx.astype(int) % 5 == 0), STONER[5])
    if double:
        sc.put(m & (np.abs(X - (x0 + x1) / 2) < sc.s * 0.6), R_[0])
    hx = (x0 + x1) / 2 + (x1 - x0) * (0.12 if double else 0.3)
    sc.put(sc.disc(hx, (y0 + y1) / 2, 14) & ~sc.disc(hx, (y0 + y1) / 2, 7), GOLDR[3], floor=0.6)


def paint_clock(sc, cx, cy, r):
    m = sc.disc(cx, cy, r)
    inner = sc.disc(cx, cy, r * 0.72)
    sc.put(m, GOLDR[2], floor=0.5, neutral=True)
    t, b, l, rr = edges(m)
    sc.put((t | l) & m, GOLDR[4])
    sc.put((b | rr) & m, GOLDR[1])
    sc.put(inner, ramp(P.PAPER)[3])
    sc.put(sc.disc(cx, cy, 6), INK)
    X, Y = sc.xx * sc.s - cx, sc.yy * sc.s - cy
    hand1 = inner & (np.abs(X) < sc.s * 0.55) & (Y < 0) & (Y > -r * 0.6)
    hand2 = inner & (np.abs(Y + X * 0.0) < sc.s * 0.55) & (X > 0) & (X < r * 0.45)
    sc.put(hand1 | hand2, INK)
    for k in range(12):
        a = k / 12 * 2 * math.pi
        sc.put(sc.disc(cx + math.sin(a) * r * 0.58, cy - math.cos(a) * r * 0.58, 4), GOLDR[1])
    sc.put(grow(m) & ~m, INK)


def paint_bookshelf(sc, box, seed, top_shelf=True):
    x0, y0, x1, y1 = box
    m = sc.box(*box)
    W = WOODR
    bevel(sc, m, W[1], W[3], W[0], outline=INK)
    X, Y = sc.xx.astype(int), sc.yy.astype(int)
    ix0, iy0, ix1, iy1 = sc.ibox(*box)
    n_sh = max(2, (iy1 - iy0) // 14)
    sh_h = (iy1 - iy0 - 3) / n_sh
    R = rng("shelf%d" % seed)
    book_cols = [REDR[2], REDR[3], ramp(P.GUARD_BLUE)[2], ramp(P.GUARD_BLUE)[3], MOSSR[2], MOSSR[3],
                 ramp(P.PURPLE)[2], GOLDR[2], ramp(P.PAPER)[2], ramp(P.CRIMSON)[2], ramp(P.CYAN)[1]]
    for k in range(n_sh):
        sy0 = iy0 + 3 + int(round(k * sh_h))
        sy1 = iy0 + 3 + int(round((k + 1) * sh_h)) - 2
        # back
        cav = (X > ix0 + 1) & (X < ix1 - 2) & (Y >= sy0) & (Y < sy1)
        sc.put(cav, W[0])
        # books
        x = ix0 + 2
        while x < ix1 - 3:
            bw = int(R.integers(2, 4))
            bh = int(R.integers(max(3, (sy1 - sy0) - 5), (sy1 - sy0) + 1))
            if R.random() < 0.08:
                x += bw
                continue
            col = book_cols[int(R.integers(len(book_cols)))]
            bm = (X >= x) & (X < min(x + bw, ix1 - 2)) & (Y >= sy1 - bh) & (Y < sy1)
            sc.put(bm, col, floor=0.4, neutral=True)
            sc.put(bm & (X == x), np.minimum(col * 1.35, 1))
            sc.put(bm & (Y == sy1 - bh + 1), GOLDR[3] * 0.85)
            x += bw
        # shelf board
        board = (X > ix0) & (X < ix1 - 1) & (Y >= sy1) & (Y < sy1 + 2)
        sc.put(board, W[3])
        sc.put(board & (Y == sy1), W[4])
    if top_shelf:
        cap = (X >= ix0 - 1) & (X <= ix1) & (Y >= iy0) & (Y < iy0 + 3)
        sc.put(cap, W[3])
        sc.put(cap & (Y == iy0), W[5])
        sc.put(cap & (Y == iy0 + 2), W[1])


def paint_table(sc, box):
    """heavy oak table: thick slab top, two legs (the player hides underneath)."""
    x0, y0, x1, y1 = box
    W = WOODR
    top = sc.box(x0, y0, x1, y0 + 62)
    X, Y = sc.xx * sc.s, sc.yy * sc.s
    bevel(sc, top, W[3], W[5], W[1])
    Yi = sc.yy.astype(int)
    iy0 = int(round(y0 / sc.s))
    sc.put(top & (Yi == iy0 + 1), W[4])
    sc.put(top & ((Yi - iy0) % 4 == 3) & ~edges(top)[1], W[2])          # plank lines
    sc.put(top & (sc.xx.astype(int) % 17 == 0) & (Yi > iy0 + 1), W[2])   # plank joints
    sc.put(top & (np.abs(Y - (y0 + 50)) < 4) & ~edges(top)[1], GOLDR[2])  # brass trim
    legs = sc.box(x0 + 6, y0 + 62, x1 - 6, y1) & ((X < x0 + 54) | (X > x1 - 54))
    sc.put(legs, W[2])
    sc.put(legs & edges(legs)[2], W[4])
    sc.put(legs & edges(legs)[3], W[0])
    feet = legs & (Y > y1 - 14)
    sc.put(feet, W[1])
    m = top | legs
    sc.neutral[m] = True
    sc.unlit_floor[m] = 0.55
    sc.put(grow(m) & ~m, INK)
    return m


def paint_bones(sc, box):
    x0, y0, x1, y1 = box
    bone = ramp(P.PAPER)
    R = rng("bones")
    total = np.zeros((sc.h, sc.w), bool)
    # long bones
    for k in range(6):
        bx = x0 + R.random() * (x1 - x0 - 90)
        by = y1 - 20 - R.random() * 40
        L = 70 + R.random() * 40
        ang = (R.random() - 0.5) * 0.6
        ex, ey = bx + math.cos(ang) * L, by + math.sin(ang) * L
        X, Y = sc.xx * sc.s, sc.yy * sc.s
        t = np.clip(((X - bx) * (ex - bx) + (Y - by) * (ey - by)) / (L * L), 0, 1)
        d = np.hypot(X - (bx + t * (ex - bx)), Y - (by + t * (ey - by)))
        m = d < 7
        m |= sc.disc(bx, by, 12) | sc.disc(ex, ey, 12)
        total |= m
    # skulls
    for (cx, cy, r) in ((x0 + 70, y1 - 48, 40), (x0 + 165, y1 - 40, 34), (x0 + 120, y1 - 82, 32)):
        sk = sc.disc(cx, cy, r) | sc.box(cx - r * 0.55, cy, cx + r * 0.55, cy + r * 1.05)
        total |= sk
    sc.put(total, bone[3], floor=0.45, neutral=True)
    t, b, l, r_ = edges(total)
    sc.put(t | l, bone[4])
    sc.put(b | r_, bone[2])
    for (cx, cy, r) in ((x0 + 70, y1 - 48, 40), (x0 + 165, y1 - 40, 34), (x0 + 120, y1 - 82, 32)):
        for ex in (-0.38, 0.38):
            sc.put(sc.disc(cx + ex * r, cy + 0.1 * r, r * 0.22), INK)
        sc.put(sc.box(cx - 3, cy + 0.42 * r, cx + 4, cy + 0.6 * r), bone[1])
    sc.put(grow(total) & ~total, INK)


def moss_layer(sc, refrgb, thresh, seed, base_mask=None):
    """Moss where the original was green; dithered edge + small leaf clusters."""
    r, g, b = refrgb[..., 0], refrgb[..., 1], refrgb[..., 2]
    greenness = g - np.maximum(r, b)
    by = BAYER4[sc.yy.astype(int) % 4, sc.xx.astype(int) % 4]
    m = greenness + by * 0.03 > thresh
    if base_mask is not None:
        m &= base_mask
    # clean single pixels
    m &= grow(m & shift_dn(m)) & m
    R = rng(seed)
    noise = hashf(((sc.yy.astype(int) // 2) * 4099 + sc.xx.astype(int) // 2), 7)
    t, b_, l, r_ = edges(m)
    sc.put(m, MOSSR[2], floor=0.55)
    sc.put(m & (noise > 0.6), MOSSR[3])
    sc.put(m & (noise > 0.9), MOSSR[4])
    sc.put(t & m, MOSSR[4])
    sc.put(b_ & m, MOSSR[1])
    # hanging tendrils below moss bottoms
    X = sc.xx.astype(int)
    tips = b_ & (hashf(X, 3) > 0.7)
    ys, xs = np.nonzero(tips)
    for y, x in zip(ys, xs):
        L = 2 + int(hashf(np.array([x * 31 + y]), 5)[0] * 6)
        sc.alb[y + 1:min(sc.h, y + 1 + L), x] = MOSSR[2]
        if y + 1 + L < sc.h:
            sc.alb[y + 1 + L, x] = MOSSR[3]
    return m


def build_level1():
    W, H, s = 3506, 2675, 6
    sc = Scene(W, H, s)
    sc._trim = np.zeros((sc.h, sc.w), bool)
    ref = sample_ref("Level1", sc, 11)
    refb = sample_ref("Level1", sc, 11, blur=6)

    # --- rough stone wall (earthy browns)
    ident, edge, gap = voronoi_stones(sc.w, sc.h, 12, "l1wall")
    tone = hashf(ident, 11)
    pal = np.stack([C(P.hx("#2a2019")), C(P.hx("#33271d")), C(P.hx("#3d2f23")), C(P.hx("#2e2a26"))])
    sc.alb[:] = pal[(tone * 4).astype(int).clip(0, 3)]
    # bevel per stone (light from above-left)
    up = np.zeros_like(ident); up[1:] = ident[:-1]
    lf = np.zeros_like(ident); lf[:, 1:] = ident[:, :-1]
    dn = np.zeros_like(ident); dn[:-1] = ident[1:]
    sc.alb[(ident != up) & ~edge] = C(P.hx("#4d3c2c"))
    sc.alb[(ident != lf) & ~edge & (ident == up)] = C(P.hx("#45362a"))
    sc.alb[(ident != dn) & ~edge] = C(P.hx("#1f1712"))
    sc.alb[edge] = C(P.hx("#120d0a"))
    # sparse pits / cracks
    pit = (hashf(sc.yy.astype(int) * 9973 + sc.xx.astype(int), 5) > 0.985) & ~edge
    sc.alb[pit] = C(P.hx("#1a130e"))

    # moss where the original was green (mainly basement ceiling + middle floor)
    moss_layer(sc, sample_ref("Level1", sc, 11, blur=2.5), 0.02, "l1moss")

    # --- outer frame + ledges from colliders
    WD = WOODR
    for name in ("Left Wall", "Right Wall", "Ceiling", "Ground Floor"):
        for shp in shape_by_name("L1", name):
            m = sc.poly(shp["pts"])
            sc.put(m, WD[1])
            sc.put(m & ((sc.xx.astype(int) + sc.yy.astype(int)) % 6 == 0), WD[0])
            sc._trim |= m
    for name in ("Floor 1", "Floor 2", "Floor 3", "Floor 1 Landing", "Floor 2 Landing"):
        for k, shp in enumerate(shape_by_name("L1", name)):
            plank_beam(sc, sc.poly(shp["pts"]), WD, seed=k + len(name))
    for name in ("Floor 1 Stairs", "Floor 2 Stairs", "Floor 2 Affected Stairs", "Floor 3 Affected Stairs"):
        for shp in shape_by_name("L1", name):
            stairs(sc, shp["pts"], WD)

    # --- props
    p = L1_PROPS
    paint_window_night(sc, p["window"])
    for k, b in enumerate(p["crates"]):
        paint_crate(sc, b, k)
    paint_clock(sc, *p["clock"])
    for b, col in p["vases"]:
        paint_vase(sc, b, col)
    for b in p["doors"]:
        paint_red_door(sc, b)
    paint_table(sc, p["table"])
    paint_bookshelf(sc, p["shelf_l"], 1)
    paint_bookshelf(sc, p["shelf_r"], 2)
    paint_bookshelf(sc, p["shelf_big"], 0)
    paint_bones(sc, p["bones"])

    # --- lighting: the original's colour washes (posterised) + orb halos
    light = wash_light(refb, gain=3.2, sat=1.35, ambient=np.array([0.15, 0.15, 0.19], np.float32))
    orbs = []
    for li in lights_of("L1"):
        x, y = li["pos"]
        # colour: average reference hue in a ring around the orb
        d = np.hypot(sc.xx * s - x, sc.yy * s - y)
        ring = (d > 60) & (d < 160)
        col = ref[ring].mean(0)
        col = col / max(col.max(), 1e-3)
        bright = lum(ref[d < 50].mean(0, keepdims=True))[0]
        orbs.append((x, y, col, bright))
        light += light_field(sc, [(x, y, 520, col * 0.9, 0.9 if bright > 0.6 else 0.5)], 0)
    light = posterize_light(light, 6, sc)
    for (x, y, col, bright) in orbs:
        hue = min(P.LIGHTS.items(), key=lambda kv: np.sum((C(kv[1][2]) - col) ** 2))[1]
        glow_orb(sc, x, y, 34 if bright > 0.6 else 22, hue)
    return finish(sc, light)


def build_level1_table():
    W, H, s = 3506, 2675, 6
    sc = Scene(W, H, s)
    sc._trim = np.zeros((sc.h, sc.w), bool)
    m = grow(paint_table(sc, L1_PROPS["table"]))
    rgba = np.zeros((sc.h, sc.w, 4), np.uint8)
    lit = sc.alb * 0.9
    rgba[..., :3] = (np.clip(lit, 0, 1) * 255).astype(np.uint8)
    rgba[..., 3] = np.where(m, 255, 0)
    im = Image.fromarray(rgba, "RGBA")
    return im.resize((sc.w * s, sc.h * s), Image.NEAREST).crop((0, 0, W, H))



# =================================================================== LEVEL 2
ROSE = [P.mix(P.RED[0], P.PAPER[0], 0.35), P.mix(P.RED[1], P.PAPER[1], 0.45), P.mix(P.RED[2], P.PAPER[2], 0.5),
        P.mix(P.RED[3], P.PAPER[3], 0.55), P.mix(P.RED[4], P.PAPER[3], 0.6), P.mix(P.RED[5], P.PAPER[4], 0.6)]
ROSER = ramp(ROSE)
L2_BUILDING = (1334, 419, 4252, 2806)
L2_PROPS = dict(
    nightstand=(1510, 835, 1665, 947),
    bed=(1950, 790, 2265, 947),
    dressers=[(3925, 705, 4125, 947), (3925, 1225, 4125, 1463)],
    fireplace=(3151, 2400, 3695, 2758),
    crates=[(3698, 2566, 3949, 2758), (4093, 2148, 4218, 2241)],
    fountain=(888, 1513, 1126, 1727),
)


def paint_planks_wall(sc, m, seed, ph=6):
    """horizontal plank wall with staggered seams and grain."""
    X, Y = sc.xx.astype(int), sc.yy.astype(int)
    row = Y // ph
    off = (hashf(row, seed) * 90).astype(int)
    plen = 64 + (hashf(row, seed + 1) * 50).astype(int)
    seam = ((X + off) % plen) == 0
    pid = row * 1000 + (X + off) // plen
    tone = hashf(pid, seed + 2)
    cols = np.stack([ROSER[3], ROSER[3], ROSER[3], ROSER[2]])[(tone * 4).astype(int).clip(0, 3)]
    sc.alb[m] = cols[m]
    sc.alb[m & (Y % ph == 0)] = ROSER[1]
    sc.alb[m & (Y % ph == 1) & (tone > 0.4)] = ROSER[4]
    sc.alb[m & seam & (Y % ph != 0)] = ROSER[1]
    # grain streaks
    gr = (hashf(Y * 7919 + (X // 7), seed + 3) > 0.9) & (Y % ph > 1)
    sc.alb[m & gr] = ROSER[2]
    # knots
    kn = (hashf(pid, seed + 4) > 0.93) & (((X + off) % plen) == plen // 2) & (Y % ph == 3)
    sc.alb[m & kn] = ROSER[0]
    sc.emit[m] = False


def paint_bed(sc, box):
    x0, y0, x1, y1 = box
    RR = ramp(P.CRIMSON)
    W = WOODR
    PA = ramp(P.PAPER)
    head = sc.box(x0, y0 - 30, x0 + 42, y1)
    foot = sc.box(x1 - 36, y0 + 40, x1, y1)
    legs = sc.box(x0, y1 - 22, x1, y1) & ((sc.xx * sc.s < x0 + 42) | (sc.xx * sc.s > x1 - 36))
    matt = sc.box(x0 + 42, y0 + 70, x1 - 36, y1 - 22)
    blanket = sc.box(x0 + 100, y0 + 52, x1 - 30, y1 - 30)
    pillow = sc.box(x0 + 46, y0 + 48, x0 + 108, y0 + 92)
    for mm, c in ((head, W[2]), (foot, W[2]), (legs, W[1])):
        bevel(sc, mm, c, W[4], W[0])
    bevel(sc, matt, PA[3], PA[4], PA[1])
    bevel(sc, blanket, RR[3], RR[4], RR[1])
    Xi = sc.xx.astype(int)
    sc.put(blanket & (Xi % 6 == 0) & ~edges(blanket)[0], RR[2])
    sc.put(blanket & (np.abs(sc.yy * sc.s - (y1 - 44)) < 4), GOLDR[3])
    bevel(sc, pillow, PA[4], C(P.WHITE), PA[2])
    knobs = sc.disc(x0 + 21, y0 - 34, 14) | sc.disc(x1 - 18, y0 + 36, 12)
    sc.put(knobs, GOLDR[3])
    # carved panel on headboard
    pan = sc.box(x0 + 10, y0, x0 + 32, y0 + 90)
    sc.put(pan, W[1])
    sc.put(pan & edges(pan)[2], W[3])
    m = head | foot | legs | matt | blanket | pillow | knobs
    sc.neutral[m] = True
    sc.unlit_floor[m] = 0.55
    sc.put(grow(m) & ~m, INK)


def paint_dresser(sc, box, seed):
    x0, y0, x1, y1 = box
    W = WOODR
    m = sc.box(x0, y0, x1, y1 - 12)
    legs = sc.box(x0 + 6, y1 - 12, x0 + 24, y1) | sc.box(x1 - 24, y1 - 12, x1 - 6, y1)
    bevel(sc, m, W[2], W[4], W[0])
    sc.put(legs, W[1])
    n = 3
    for k in range(n):
        dy0 = y0 + 22 + k * (y1 - y0 - 40) / n
        dy1 = dy0 + (y1 - y0 - 40) / n - 8
        d = sc.box(x0 + 14, dy0, x1 - 14, dy1)
        bevel(sc, d, W[3], W[4], W[1])
        cx, cy = (x0 + x1) / 2, (dy0 + dy1) / 2
        sc.put(sc.box(cx - 14, cy - 4, cx + 14, cy + 5), GOLDR[3])
    top = sc.box(x0 - 8, y0, x1 + 8, y0 + 14)
    bevel(sc, top, W[4], W[5], W[2])
    mm = m | legs | top
    sc.neutral[mm] = True
    sc.put(grow(mm) & ~mm, INK)


def paint_nightstand(sc, box):
    x0, y0, x1, y1 = box
    paint_dresser(sc, (x0, y0 + 20, x1, y1), 9)
    # candle-lamp on top
    sc.put(sc.box(x0 + 60, y0 - 10, x0 + 80, y0 + 20), ramp(P.PAPER)[4])


def paint_chandelier(sc, bar_pts, ceiling_y):
    xs = [p[0] for p in bar_pts]; ys = [p[1] for p in bar_pts]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    cx = (x0 + x1) / 2
    G = GOLDR
    X, Y = sc.xx * sc.s, sc.yy * sc.s
    chain = (np.abs(X - cx) < sc.s * 0.6) & (Y > ceiling_y) & (Y < y0)
    sc.put(chain & ((sc.yy.astype(int) % 3) != 0), G[2], neutral=True, floor=0.6)
    sc.put(chain & ((sc.yy.astype(int) % 3) == 0), G[4], neutral=True, floor=0.6)
    bar = sc.box(x0, y0, x1, y1)
    bevel(sc, bar, G[3], G[5], G[1])
    # W-shaped curling arms below the bar
    w = x1 - x0
    arms = np.zeros_like(bar)
    for k, (ax) in enumerate((x0 + 0.12 * w, cx, x1 - 0.12 * w)):
        arms |= (np.abs(np.hypot(X - ax, Y - y1) - 50) < sc.s * 1.3) & (Y > y1)
    arms |= (np.abs(X - cx) < sc.s * 1.3) & (Y > y1) & (Y < y1 + 150)
    sc.put(arms, G[3])
    sc.put(sc.disc(cx, y1 + 150, 18), G[4])
    m = bar | arms | sc.disc(cx, y1 + 150, 18)
    sc.neutral[m | chain] = True
    sc.unlit_floor[m] = 0.7
    sc.put(grow(m) & ~m & ~chain, INK)


def paint_sconce(sc, x, y, flame=P.LIGHTS["gold"]):
    """wall candle: gold dish bracket, short candle, big layered flame."""
    G = GOLDR
    fr = ramp(flame)
    X, Y = sc.xx * sc.s, sc.yy * sc.s
    dish = sc.box(x - 36, y + 24, x + 36, y + 36) & (np.abs(X - x) < 36 - (Y - y - 24) * 1.5)
    arm = sc.box(x - 6, y + 36, x + 6, y + 66)
    plate = sc.box(x - 18, y + 60, x + 18, y + 78)
    br = dish | arm | plate
    sc.put(br, G[3], neutral=True, floor=0.65)
    sc.put(br & edges(br)[0], G[5])
    sc.put(br & edges(br)[1], G[1])
    cand = sc.box(x - 12, y - 6, x + 12, y + 24)
    sc.put(cand, ramp(P.PAPER)[4], emit=True)
    sc.put(cand & edges(cand)[3], ramp(P.PAPER)[2], emit=True)
    sc.put(cand & edges(cand)[0], C(P.WHITE), emit=True)
    fl = ((X - x) ** 2 / 17 ** 2 + (Y - (y - 34)) ** 2 / 34 ** 2) <= 1
    tip = (np.abs(X - x) < sc.s * 0.6) & (Y > y - 84) & (Y < y - 60)
    sc.put(fl | tip, fr[2], emit=True)
    core = ((X - x) ** 2 / 9 ** 2 + (Y - (y - 26)) ** 2 / 18 ** 2) <= 1
    sc.put(core, fr[4], emit=True)
    sc.put(grow(br | cand) & ~(br | cand | fl | tip), INK)


def paint_fireplace(sc, box):
    x0, y0, x1, y1 = box
    st = sc.box(x0, y0 + 30, x1, y1)
    ident, mortar, top, left = bricks(sc.w, sc.h, 8, 4, "fp")
    tone = hashf(ident, 3)
    cols = np.stack([STONER[3], STONER[4], STONER[4], STONER[5]])[(tone * 4).astype(int).clip(0, 3)]
    sc.alb[st] = cols[st]
    sc.alb[st & top] = STONER[5]
    sc.alb[st & mortar] = STONER[1]
    sc.neutral[st] = True
    sc.emit[st] = False
    cx = (x0 + x1) / 2
    w = (x1 - x0) * 0.3
    X, Y = sc.xx * sc.s, sc.yy * sc.s
    open_ = st & (np.abs(X - cx) < w) & (Y > y0 + 150) & ((Y > y0 + 230) | (np.hypot(X - cx, Y - (y0 + 230)) < w))
    sc.put(open_, C(P.hx("#0b0706")))
    arch = grow(open_, 1) & st & ~open_
    sc.put(arch, STONER[2])
    # fire
    FR = ramp(P.FIRE)
    fx = (X - cx) / w
    fy = (y1 - 10 - Y) / 110
    flame = open_ & (fy > 0) & (np.abs(fx) < 0.85) & (fy < 1 - np.abs(fx) * 0.9 + 0.25 * np.sin(fx * 9))
    sc.put(flame, FR[2], emit=True)
    sc.put(flame & (fy < 0.75 - np.abs(fx)), FR[3], emit=True)
    sc.put(flame & (fy < 0.45 - np.abs(fx)), FR[4], emit=True)
    logs = open_ & (Y > y1 - 34)
    sc.put(logs, WOODR[1])
    sc.put(logs & (sc.xx.astype(int) % 4 == 0), FR[3], emit=True)
    # mantel
    man = sc.box(x0 - 12, y0, x1 + 12, y0 + 36)
    bevel(sc, man, WOODR[3], WOODR[5], WOODR[1])
    sc.neutral[man] = True
    mm = st | man
    sc.put(grow(mm) & ~mm, INK)


def paint_fountain(sc, box):
    """two-tier stone fountain with cyan water falling over the bowls."""
    x0, y0, x1, y1 = box
    cx = (x0 + x1) / 2
    Cy = ramp(P.CYAN)
    STn = STONER
    X, Y = sc.xx * sc.s, sc.yy * sc.s
    hw = (x1 - x0) / 2
    bowl = sc.box(x0, y0, x1, y0 + 40) & (np.abs(X - cx) < hw - (Y - y0) * 0.9)
    ped = sc.box(cx - 20, y0 + 40, cx + 20, y1 - 28)
    base = sc.box(cx - 62, y1 - 28, cx + 62, y1)
    top = sc.box(cx - 46, y0 - 70, cx + 46, y0 - 48) & (np.abs(X - cx) < 46 - (Y - (y0 - 70)) * 0.9)
    stem = sc.box(cx - 9, y0 - 48, cx + 9, y0)
    stone = bowl | ped | base | top | stem
    for mm in (bowl, ped, base, top, stem):
        bevel(sc, mm, STn[4], STn[6], STn[2])
    sc.put(bowl & (np.abs(Y - (y0 + 6)) < 3.5), GOLDR[3])
    # water
    jet = sc.box(cx - 6, y0 - 150, cx + 6, y0 - 70)
    crown = sc.disc(cx, y0 - 152, 14)
    pool_t = sc.box(cx - 40, y0 - 78, cx + 40, y0 - 68)
    pool = sc.box(x0 + 6, y0 - 10, x1 - 6, y0 + 2)
    falls = ((np.abs(np.abs(X - cx) - 50) < 6) & (Y > y0 - 66) & (Y < y0 - 8)) | \
            ((np.abs(np.abs(X - cx) - (hw + 4)) < 6) & (Y > y0 + 2) & (Y < y1 - 8))
    water = jet | crown | pool_t | pool | falls
    sc.put(water, Cy[3], emit=True)
    sc.put(water & ((sc.yy.astype(int) + sc.xx.astype(int)) % 3 == 0), Cy[4], emit=True)
    sc.put(pool | pool_t, Cy[2], emit=True)
    sc.put((pool | pool_t) & edges(pool | pool_t)[0], Cy[4], emit=True)
    sc.neutral[stone] = True
    allm = stone | water
    sc.put(grow(allm) & ~allm, INK)


def sky_and_hedge(sc, ref, skyr, hedge_cls, sky_cls, seed, cloud_thresh=0.62, cloud_ref=None):
    """Outdoor scenery: banded sky gradient with pixel clouds, hedge with leaf texture."""
    by = BAYER4[sc.yy.astype(int) % 4, sc.xx.astype(int) % 4]
    t = sc.yy / sc.h
    band = np.clip((t * 1.8 * len(skyr) + by * 0.9).astype(int), 0, len(skyr) - 1)
    sky = np.stack(skyr)[band]
    sc.alb[sky_cls] = sky[sky_cls]
    cl = sky_cls & (lum(cloud_ref if cloud_ref is not None else ref) + by * 0.02 > cloud_thresh)
    sc.alb[cl] = C(P.SKY[3])
    sc.alb[cl & ~shift_dn(cl)] = C(P.SKY[4])
    sc.alb[cl & ~shift_up(cl)] = C(P.SKY[2])
    sc.emit[sky_cls] = True
    # hedge
    X, Y = sc.xx.astype(int), sc.yy.astype(int)
    leaf = hashf((Y // 2) * 7919 + (X // 2) + ((Y // 2) % 2), 13)
    h = hedge_cls
    sc.alb[h] = MOSSR[2]
    sc.alb[h & (leaf > 0.55)] = MOSSR[3]
    sc.alb[h & (leaf > 0.85)] = MOSSR[4]
    sc.alb[h & (leaf < 0.18)] = MOSSR[1]
    tp = h & ~shift_dn(h)
    sc.alb[tp] = MOSSR[4]
    sc.alb[shift_dn(tp) & h & (leaf > 0.4)] = MOSSR[5]
    # darken towards the bottom of the hedge (depth)
    depth = np.zeros(sc.yy.shape, np.float32)
    col_top = np.where(h.any(0), np.argmax(h, 0), 0)
    depth = (sc.yy - col_top[None, :]) / 140.0
    sc.alb[h & (depth > 0.55) & (leaf < 0.6)] = MOSSR[1]
    sc.alb[h & (depth > 0.8)] = MOSSR[0] * 0.5 + MOSSR[1] * 0.5
    sc.emit[h] = True


def classify_outdoor(ref, bld):
    """sky / hedge / ground per column: sky on top, then hedge, then ground.
    Dark pixels of the original's soft building shadow are re-assigned."""
    r, g, b = ref[..., 0], ref[..., 1], ref[..., 2]
    is_sky = (b > r + 0.1) & (b > g - 0.02)
    is_hedge = (g > r + 0.03) & (g >= b - 0.02) & ~is_sky
    h, w = r.shape
    rows = np.arange(h)[:, None]
    big = h + 1
    # last sky row and first/last hedge row per column
    last_sky = np.where(is_sky.any(0), h - 1 - np.argmax(is_sky[::-1], 0), -1)
    first_hedge = np.where(is_hedge.any(0), np.argmax(is_hedge, 0), big)
    last_hedge = np.where(is_hedge.any(0), h - 1 - np.argmax(is_hedge[::-1], 0), -1)
    # smooth boundaries across columns so building-shadow columns don't spike
    def smooth(v, k=9, fn=np.median):
        pad = np.pad(v, k, mode="edge")
        return np.array([fn(pad[i:i + 2 * k + 1]) for i in range(len(v))])
    has_hedge = smooth(is_hedge.any(0).astype(float)) > 0.5
    fh = smooth(np.where(first_hedge == big, last_sky + 1, first_hedge).astype(float))
    lh = smooth(np.maximum(last_hedge, last_sky).astype(float))
    sky = (rows < np.where(has_hedge, fh, lh + 1)[None, :]) & ~bld
    hedge = (rows >= fh[None, :]) & (rows <= lh[None, :]) & has_hedge[None, :] & ~bld
    # keep the hedge's ragged top from the original
    hedge |= is_hedge & ~bld & (rows <= lh[None, :]) & (rows >= fh[None, :] - 6)
    sky &= ~hedge
    ground = ~bld & ~sky & ~hedge
    return sky, hedge, ground


def build_level2():
    W, H, s = 5422, 2834, 6
    sc = Scene(W, H, s)
    sc._trim = np.zeros((sc.h, sc.w), bool)
    ref = sample_ref("Level2", sc, 12, blur=1)
    refb = sample_ref("Level2", sc, 12, blur=7)
    r, g, b = ref[..., 0], ref[..., 1], ref[..., 2]
    bx0, by0, bx1, by1 = L2_BUILDING
    bld = sc.box(bx0, by0, bx1, by1)
    sky, hedge, ground = classify_outdoor(ref, bld)

    sky_and_hedge(sc, ref, [C(P.SKY[0]), C(P.SKY[1]), C(P.SKY[2]), C(P.SKY[3])],
                  hedge, sky, "l2", cloud_thresh=0.66, cloud_ref=sample_ref("Level2", sc, 12, blur=4))
    # dark earth below the lawn
    X, Y = sc.xx.astype(int), sc.yy.astype(int)
    stones = hashf((Y // 3) * 7919 + X // 4 + (Y // 3) % 2 * 2, 21)
    sc.alb[ground] = C(P.hx("#0b0908"))
    sc.alb[ground & (stones > 0.93)] = C(P.hx("#1a1512"))
    sc.emit[ground] = True
    # building drop-shadow on the outside (stepped)
    for k, f in ((5, 0.8), (3, 0.62), (1, 0.45)):
        sh = grow(bld, k) & ~bld & ~ground
        sc.alb[sh] = sc.alb[sh] * f

    # interior plank wall
    paint_planks_wall(sc, bld, 5)
    # secret room partition (darker planks)
    for shp in shape_by_name("L2", "Center Wall Secret"):
        m = sc.poly(shp["pts"])
        sc.alb[m] = sc.alb[m] * 0.55

    WD = WOODR
    beams_h = ["Ceiling", "Floor 5", "Floor 4", "Floor 3", "Floor 2", "Floor 1", "Floor 1 Secret", "Basement",
               "Basement Landing", "Windowsill", "Wall Flap", "Trapdoor", "Shelf", "Box"]
    beams_v = ["Left Wall Upstairs", "Left Wall Foyer", "Left Wall Basement", "Right Wall",
               "Center Wall Upstairs", "Center Wall Basement"]
    for name in beams_v:
        for shp in shape_by_name("L2", name):
            m = sc.poly(shp["pts"])
            plank_beam(sc, m, WD, horizontal=False)
    for name in beams_h:
        for k, shp in enumerate(shape_by_name("L2", name)):
            m = sc.poly(shp["pts"])
            if name == "Floor 3":
                out = m & ~bld
                m = m & bld
                # outdoor part of the ground line: a grassy earth edge
                sc.put(out, C(P.hx("#2a1c12")), emit=True)
                sc.put(out & ~shift_dn(out), MOSSR[4], emit=True)
                sc.put(shift_dn(out & ~shift_dn(out)) & out, MOSSR[2], emit=True)
                sc._trim |= out
            if name in ("Shelf", "Box"):
                continue
            plank_beam(sc, m, WD, seed=k + len(name))
    for shp in shape_by_name("L2", "Center Wall Secret"):
        m = sc.poly(shp["pts"])
        t, b_, l, r_ = edges(m)
        for e in (l, r_):
            plank_beam(sc, grow(e, 0) | (e & m), WD, horizontal=False)
    for name in ("Floor 1 Stairs", "Floor 2 Stairs", "Floor 3 Stairs", "Basement Stairs", "Basement Landing Stairs"):
        for shp in shape_by_name("L2", name):
            stairs(sc, shp["pts"], WD)

    p = L2_PROPS
    paint_nightstand(sc, p["nightstand"])
    paint_bed(sc, p["bed"])
    for k, d in enumerate(p["dressers"]):
        paint_dresser(sc, d, k)
    paint_fireplace(sc, p["fireplace"])
    for k, c in enumerate(p["crates"]):
        paint_crate(sc, c, k + 5)
    paint_fountain(sc, p["fountain"])
    ceil_y = 983
    for name in ("Chandelier 1", "Chandelier 2"):
        for shp in shape_by_name("L2", name):
            paint_chandelier(sc, shp["pts"], ceil_y)

    # lighting: interior wash relative to the plain wall colour
    interior = bld
    med = np.median(refb[interior], 0)
    rel = refb / np.maximum(med, 0.05)
    Lr = np.maximum(lum(rel), 1e-3)[..., None]
    hue = 1 + (rel / Lr - 1) * 2.0
    hue[..., 0] = np.maximum(hue[..., 0], 0.78 * np.maximum(hue[..., 1], hue[..., 2]))  # no cold/cyan casts
    light = np.clip(hue, 0.1, 3) * (np.clip(Lr, 0, 2.2) ** 0.9) * 0.66 + 0.06
    srcs = []
    for li in lights_of("L2"):
        x, y = li["pos"]
        srcs.append((x, y - 20, 170, C(P.LIGHTS["gold"][3]), 0.55))
    light += light_field(sc, srcs, 0)
    # vignette toward the building's outer walls (the original darkens its edges)
    ex = np.minimum(np.minimum(sc.xx * s - bx0, bx1 - sc.xx * s), np.minimum(sc.yy * s - by0, by1 - sc.yy * s))
    light *= np.clip(0.55 + ex / 500, 0.55, 1.0)[..., None]
    light = posterize_light(light, 7, sc)
    light[~bld] = 1.0
    for li in lights_of("L2"):
        paint_sconce(sc, *li["pos"])
    return finish(sc, light)


# =================================================================== LEVEL 3
TEAL = [P.hx("#081419"), P.hx("#163440"), P.hx("#25586a"), P.hx("#3f8296"), P.hx("#7cc0cc"), P.hx("#bfeef0")]
TEALR = ramp(TEAL)
L3_TOWERS = [(1476, 1723, 4069, 5172), (6500, 1723, 9090, 5172)]
L3_COURTYARD = (4069, 2650, 6500, 5172)
L3_HUT = (7458, 873, 8090, 1463)
L3_ORANGE_ROOM = (7596, 1752, 8712, 2244)
L3_DOORS = [(7655, 1127, 7895, 1451), (3623, 1979, 3897, 2244), (6667, 1902, 6976, 2244), (8714, 1930, 8964, 2244),
            (3635, 2711, 3899, 3035), (6631, 2700, 6952, 3035), (1643, 4295, 1871, 4615), (8627, 4295, 8891, 4615),
            (1643, 4823, 1931, 5137), (8603, 4823, 8903, 5137)]
L3_ALCOVES = ([(1623, 1914, 2051, 2244), (2218, 1914, 2694, 2244), (2801, 1914, 3337, 2244),
               (2373, 2724, 2801, 3035), (2885, 2724, 3313, 3035), (2540, 3200, 2950, 3560),
               (7226, 2700, 7690, 3035), (7928, 2700, 8274, 3035), (7619, 3200, 8024, 3560)]
              + [(2447 + 792 * k - 200, 4790, 2447 + 792 * k + 200, 5137) for k in range(8)])
L3_ROPE = ((9350, 981), (10612, 1591))
L3_HEDGE_Y = (3730, 4400)


def paint_alcove(sc, box, seed):
    """dark barred recess with a cot inside (the original's black 'cells')."""
    x0, y0, x1, y1 = box
    X, Y = sc.xx * sc.s, sc.yy * sc.s
    rec = sc.box(x0, y0, x1, y1)
    frame = grow(rec, 2) & ~rec & sc.box(x0 - 40, y0 - 40, x1 + 40, y1)
    bevel(sc, frame, STONER[4], STONER[5], STONER[2])
    sc.put(rec, C(P.hx("#07080c")), neutral=True)
    sc.put(rec & edges(rec)[0], STONER[0])
    # cot: wooden frame + grey blanket
    cot = sc.box(x0 + 30, y1 - 90, x1 - 30, y1 - 50)
    sc.put(cot, ramp(P.STEEL)[1])
    sc.put(cot & edges(cot)[0], ramp(P.STEEL)[2])
    legs = sc.box(x0 + 30, y1 - 50, x1 - 30, y1) & ((X < x0 + 50) | (X > x1 - 50))
    sc.put(legs, WOODR[1])
    sc.put(sc.box(x0 + 40, y1 - 115, x0 + 110, y1 - 90), ramp(P.PAPER)[1])
    # iron grille in the upper part
    gy0, gy1 = y0 + 40, y0 + 120
    bars = sc.box(x0 + 60, gy0, x1 - 60, gy1) & (sc.xx.astype(int) % 4 == 0)
    sc.put(bars, STONER[3])
    sc.put(sc.box(x0 + 50, gy0 - 10, x1 - 50, gy0) | sc.box(x0 + 50, gy1, x1 - 50, gy1 + 10), STONER[4])
    m = rec | frame
    sc.unlit_floor[rec] = 0.6
    sc.put(grow(m) & ~m, INK)


def paint_torch(sc, x, y):
    X, Y = sc.xx * sc.s, sc.yy * sc.s
    FR = ramp(P.FIRE)
    handle = sc.box(x - 9, y + 20, x + 9, y + 110)
    cup = sc.box(x - 24, y + 4, x + 24, y + 26) & (np.abs(X - x) < 24 - (Y - y - 4) * 0.6)
    sc.put(handle, WOODR[2], neutral=True, floor=0.6)
    sc.put(handle & edges(handle)[2], WOODR[4])
    sc.put(cup, STONER[3], neutral=True, floor=0.6)
    sc.put(cup & edges(cup)[0], STONER[5])
    fl = ((X - x) ** 2 / 22 ** 2 + (Y - (y - 18)) ** 2 / 36 ** 2) <= 1
    tip = ((X - x - 4) ** 2 / 10 ** 2 + (Y - (y - 60)) ** 2 / 18 ** 2) <= 1
    sc.put(fl | tip, FR[3], emit=True)
    sc.put(((X - x) ** 2 / 13 ** 2 + (Y - (y - 10)) ** 2 / 22 ** 2) <= 1, FR[4], emit=True)
    sc.put(((X - x) ** 2 / 6 ** 2 + (Y - (y - 4)) ** 2 / 10 ** 2) <= 1, FR[5], emit=True)
    m = handle | cup
    sc.put(grow(m) & ~(m | fl | tip), INK)


def paint_arch(sc, plat_pts):
    xs = [p[0] for p in plat_pts]; ys = [p[1] for p in plat_pts]
    x0, x1, y0 = min(xs), max(xs), min(ys)
    cx = (x0 + x1) / 2
    r = (x1 - x0) / 2 + 20
    X, Y = sc.xx * sc.s, sc.yy * sc.s
    d = np.hypot(X - cx, Y - y0)
    rec = (d < r - 34) & (Y < y0)
    rim = (d < r) & (Y < y0) & ~rec
    sc.put(rec, C(P.hx("#0a0c12")))
    # voussoirs on the rim
    ang = np.arctan2(Y - y0, X - cx)
    vs = ((ang * 9 / math.pi).astype(int) % 2 == 0)
    sc.put(rim, STONER[4])
    sc.put(rim & vs, STONER[5])
    sc.put(rim & (np.abs(d - (r - 34)) < sc.s * 0.6), STONER[1])
    sc.put(grow(rim | rec) & ~(rim | rec) & (Y < y0), INK)


def build_level3(variant="redo"):
    W, H, s = 10612, 5576, 10
    sc = Scene(W, H, s)
    sc._trim = np.zeros((sc.h, sc.w), bool)
    ref = sample_ref("Level3", sc, 12, step=2, blur=0.5)
    refb = sample_ref("Level3", sc, 12, step=2, blur=4)
    X, Y = sc.xx.astype(int), sc.yy.astype(int)
    by = BAYER4[Y % 4, X % 4]

    # ---------------- night sky with banded clouds
    BN = ramp(P.BLUE_NIGHT)
    t = sc.yy / sc.h
    skyp = [C(P.hx("#0b0c11")), C(P.hx("#101219")), C(P.hx("#151821")), C(P.hx("#1a1e29"))]
    skyc = np.stack(skyp)[np.clip((t * 4.5 + by * 0.8).astype(int), 0, 3)]
    sc.alb[:] = skyc
    # wispy clouds: the original's cloud brightness, broken into horizontal streaks
    cl = lum(refb) + by * 0.02
    c1 = cl > 0.125
    c2 = cl > 0.16
    sc.alb[c1] = C(P.hx("#1f232e"))
    sc.alb[c2] = C(P.hx("#282d3a"))
    sc.alb[c2 & ~shift_dn(c2)] = C(P.hx("#353b4b"))
    sc.emit[:] = True
    stars = (hashf(Y * 7919 + X, 77) > 0.9975) & ~c1 & (sc.yy * s < 3000)
    sc.alb[stars] = BN[5]

    # ---------------- outdoor ground: hedges with yellow flowers, dark fence, dirt
    hy0, hy1 = L3_HEDGE_Y
    outside = np.ones((sc.h, sc.w), bool)
    for b_ in L3_TOWERS + [L3_COURTYARD]:
        outside &= ~sc.box(*b_)
    hedge = outside & (sc.yy * s >= hy0) & (sc.yy * s < hy1)
    leaf = hashf((Y // 2) * 7919 + (X // 2) + ((Y // 2) % 2), 13)
    hedge_top = hedge & ~shift_dn(hedge)
    bump = hashf(X // 3, 5) > 0.5
    hedge &= ~(hedge_top & bump)
    sc.alb[hedge] = C(P.hx("#0d1a10"))
    sc.alb[hedge & (leaf > 0.6)] = C(P.hx("#173020"))
    sc.alb[hedge & (leaf > 0.9)] = C(P.hx("#24442a"))
    sc.alb[hedge & ~shift_dn(hedge)] = C(P.hx("#2c5232"))
    fl = hedge & (hashf((Y // 4) * 104729 + X // 4, 31) > 0.93) & (Y % 4 == 1) & (X % 4 == 1)
    fl2 = fl | shift_dn(fl) | np.roll(fl, 1, 1)
    sc.alb[fl2 & hedge] = GOLDR[3]
    sc.alb[fl] = GOLDR[5]
    sc.alb[shift_dn(shift_dn(fl)) & hedge] = MOSSR[2]
    fence = outside & (sc.yy * s >= hy1) & (sc.yy * s < 5172)
    plank = (X // 9) % 2
    sc.alb[fence] = np.where(plank[fence, None] == 0, C(P.hx("#15110f")), C(P.hx("#1b1613")))
    sc.alb[fence & (X % 9 == 0)] = C(P.hx("#0a0807"))
    sc.alb[fence & ((Y - int(hy1 / s)) % 30 == 4)] = C(P.hx("#241d18"))
    dirt = sc.yy * s >= 5172
    dn = hashf((Y // 2) * 7919 + X // 2, 41)
    sc.alb[dirt] = C(P.hx("#120d0a"))
    sc.alb[dirt & (dn > 0.7)] = C(P.hx("#1d1510"))
    leaves = dirt & (hashf((Y // 3) * 15485863 + X // 3, 9) > 0.975)
    sc.alb[leaves & (dn > 0.5)] = C(P.hx("#3a2112"))
    sc.alb[leaves & (dn <= 0.5)] = C(P.hx("#59311a"))
    sc.alb[dirt & ~shift_dn(dirt)] = C(P.hx("#2a1d14"))

    # ---------------- castle masonry
    bld = np.zeros((sc.h, sc.w), bool)
    for b_ in L3_TOWERS + [L3_HUT]:
        bld |= sc.box(*b_)
    for nm in ("West Tower Top", "East Tower Top"):
        for shp in shape_by_name("L3", nm):
            bld |= sc.poly(shp["pts"])
    court = sc.box(*L3_COURTYARD)
    ident, mortar, top, left = bricks(sc.w, sc.h, 14, 6, "l3")
    tone = hashf(ident, 3)
    pal = np.stack([C(P.hx("#252a36")), C(P.hx("#2c3240")), C(P.hx("#333a4a")), C(P.hx("#2a2f3b"))])
    wall = pal[(tone * 4).astype(int).clip(0, 3)]
    sc.alb[bld] = wall[bld]
    sc.alb[bld & top] = C(P.hx("#3d4558"))
    sc.alb[bld & left & ~top] = C(P.hx("#363d4e"))
    sc.alb[bld & mortar] = C(P.hx("#15181f"))
    chip = (hashf(ident * 31 + X % 14, 7) > 0.97) & bld & ~mortar
    sc.alb[chip] = C(P.hx("#1c2029"))
    # courtyard: large flagstones with a carved diamond motif
    ident2, mortar2, top2, left2 = bricks(sc.w, sc.h, 28, 20, "l3c", offset_rows=False)
    tone2 = hashf(ident2, 5)
    pal2 = np.stack([C(P.hx("#1c2029")), C(P.hx("#20252f")), C(P.hx("#232935"))])
    sc.alb[court] = pal2[(tone2 * 3).astype(int).clip(0, 2)][court]
    lx, ly = X % 28 - 14, Y % 20 - 10
    diamond = (np.abs(lx) / 14 + np.abs(ly) / 10 > 0.62) & (np.abs(lx) / 14 + np.abs(ly) / 10 < 0.72)
    sc.alb[court & diamond] = C(P.hx("#2c3342"))
    sc.alb[court & mortar2] = C(P.hx("#101218"))
    sc.alb[court & top2] = C(P.hx("#2a303d"))
    # the orange-lit room: warm sandstone
    orr0 = sc.box(*L3_ORANGE_ROOM)
    warm = np.stack([WOODR[2], WOODR[3], WOODR[3], WOODR[2] * 0.9])[(tone * 4).astype(int).clip(0, 3)]
    sc.alb[orr0] = warm[orr0]
    sc.alb[orr0 & top] = WOODR[4]
    sc.alb[orr0 & mortar] = WOODR[1]
    bld_all = bld | court
    sc.emit[bld_all] = False
    # silhouette edge
    sc.put(grow(bld_all) & ~bld_all & ~dirt, INK, emit=True)

    # ---------------- trims (teal) from colliders
    skip = {"Left Boundry Wall", "Right Boundry Wall"}
    blocks = {"West Tower Top", "East Tower Top"}
    for shp in GEO["L3"]["shapes"]:
        nm = shp["name"]
        if nm in skip or shp["trigger"]:
            continue
        m = sc.poly(shp["pts"])
        if nm in blocks:
            # battlement blocks: masonry with a teal border
            t_, b_, l_, r_ = edges(m)
            border = (t_ | b_ | l_ | r_)
            sc.put(border, TEALR[2], neutral=True)
            sc.put(t_, TEALR[4])
            sc._trim |= border
            continue
        if "Stairs" in nm and len(shp["pts"]) >= 4:
            stairs(sc, shp["pts"], TEALR)
            continue
        xs = [p[0] for p in shp["pts"]]; ys = [p[1] for p in shp["pts"]]
        horiz = (max(xs) - min(xs)) >= (max(ys) - min(ys))
        plank_beam(sc, m, [TEALR[0], TEALR[1], TEALR[2], TEALR[3], TEALR[4], TEALR[5]], seam=30, horizontal=horiz)

    # ---------------- props
    sc_or = sc.box(*L3_ORANGE_ROOM)
    if variant == "redo":
        for shp in GEO["L3"]["shapes"]:
            if "Upper Platform" in shp["name"]:
                paint_arch(sc, shp["pts"])
        # re-draw the platforms over the arch bases
        for shp in GEO["L3"]["shapes"]:
            if "Upper Platform" in shp["name"]:
                sc._trim &= ~sc.poly(shp["pts"])
                plank_beam(sc, sc.poly(shp["pts"]), TEALR, seam=30)
    for k, b_ in enumerate(L3_ALCOVES):
        paint_alcove(sc, b_, k)
    for b_ in L3_DOORS:
        paint_red_door(sc, b_)
    # rope + pole for the exit
    (rx0, ry0), (rx1, ry1) = L3_ROPE
    pole = sc.box(rx0 - 10, ry0, rx0 + 10, 1190)
    sc.put(pole, WOODR[2], emit=True)
    sc.put(pole & edges(pole)[2], WOODR[4], emit=True)
    rope = np.zeros_like(pole)
    n = 400
    for k in range(n + 1):
        tt = k / n
        px_ = rx0 + (rx1 - rx0) * tt
        py_ = ry0 + (ry1 - ry0) * tt + math.sin(tt * math.pi) * 60
        ix, iy = int(px_ / s), int(py_ / s)
        if 0 <= ix < sc.w and 0 <= iy < sc.h:
            rope[iy, ix] = True
    sc.put(rope, ramp(P.PAPER)[1], emit=True)

    # ---------------- lighting: cold moonlit ambient, warm torch pools, orange room
    amb = np.array([0.66, 0.69, 0.8], np.float32)
    mod = np.clip(0.75 + (lum(refb) - 0.12) * 2.2, 0.7, 1.25)[..., None]
    light = np.zeros((sc.h, sc.w, 3), np.float32) + amb * mod
    torches = [li["pos"] for li in lights_of("L3")]
    light += light_field(sc, [(x, y, 330, C(P.LIGHTS["orange"][3]), 0.75) for x, y in torches], 0)
    orr = sc.box(*L3_ORANGE_ROOM)
    light[orr] = light[orr] * 0.3 + C(P.LIGHTS["orange"][3]) * 0.85
    light = posterize_light(light, 6, sc)
    # bake the orange room (keeps its exact warm colours through quantisation)
    bake = orr & ~sc.emit & ~sc.neutral
    sc.alb[bake] = np.clip(sc.alb[bake] * light[bake], 0, 1)
    sc.emit[bake] = True
    for (x, y) in torches:
        paint_torch(sc, x, y)
    return finish(sc, light)


def build_level3_redo():
    return build_level3("redo")


def build_level3_old():
    return build_level3("old")


# =================================================================== small props
def build_trapdoor():
    W, H, s = 314, 72, 6
    sc = Scene(W, H, s)
    x0, y0, x1, y1 = 21, 26, 279, 45   # + 1 art-px outline = original footprint (15,20)-(284,50)
    m = sc.box(x0, y0, x1, y1)
    WD = WOODR
    bevel(sc, m, WD[3], WD[5], WD[1])
    X = sc.xx.astype(int)
    sc.put(m & (X % 9 == 0) & ~edges(m)[0], WD[1])            # plank seams
    sc.put(m & (X % 9 == 1) & ~edges(m)[0] & ~edges(m)[1], WD[4])
    band = m & ((np.abs(sc.xx * s - (x0 + 45)) < 8) | (np.abs(sc.xx * s - (x1 - 45)) < 8))
    sc.put(band, STONER[3])
    sc.put(band & edges(m)[0], STONER[5])
    ring = sc.box((x0 + x1) / 2 - 12, y0 + 6, (x0 + x1) / 2 + 12, y1 - 6)
    sc.put(ring, GOLDR[3])
    sc.put(ring & edges(ring)[1], GOLDR[1])
    rgba = np.zeros((sc.h, sc.w, 4), np.uint8)
    rgba[..., :3] = (np.clip(sc.alb, 0, 1) * 255).astype(np.uint8)
    o = grow(m) & ~m
    rgba[o, :3] = np.array(P.INK[:3])
    rgba[..., 3] = np.where(m | o, 255, 0)
    im = Image.fromarray(rgba, "RGBA")
    return im.resize((sc.w * s, sc.h * s), Image.NEAREST).crop((0, 0, W, H))


def build_wooden_door():
    """panelled brown door (fully opaque, as the original), matching level wood."""
    W, H, s = 500, 600, 6
    sc = Scene(W, H, s)
    WD = WOODR
    full = sc.box(0, 0, W, H)
    bevel(sc, full, WD[1], WD[2], WD[0])
    door = sc.box(24, 24, W - 24, H)
    sc.put(grow(door) & ~door, INK)
    # vertical planks
    X, Y = sc.xx.astype(int), sc.yy.astype(int)
    sc.put(door, WD[2])
    sc.put(door & (X % 7 == 0), WD[1])
    sc.put(door & (X % 7 == 1), WD[3])
    grain = door & (hashf(X * 131 + Y // 5, 4) > 0.85)
    sc.put(grain, WD[1])
    sc.put(door & edges(door)[0], WD[4])
    for (px0, py0, px1, py1) in ((70, 70, 230, 250), (270, 70, 430, 250), (70, 330, 430, 540)):
        pn = sc.box(px0, py0, px1, py1)
        t, b, l, r = edges(pn)
        sc.put(pn, WD[3])
        sc.put(pn & (hashf(X * 31 + Y // 6, 8) > 0.88), WD[2])
        sc.put(t | l, WD[0])
        sc.put((b | r) & ~(t | l), WD[4])
        inner = sc.box(px0 + 24, py0 + 24, px1 - 24, py1 - 24)
        sc.put(inner & edges(inner)[0], WD[5])
    # iron hinges + gold knob
    for hy in (110, 470):
        hg = sc.box(24, hy, 120, hy + 24)
        sc.put(hg, STONER[2])
        sc.put(hg & edges(hg)[0], STONER[4])
    sc.put(sc.disc(410, 300, 20), GOLDR[3])
    sc.put(sc.disc(405, 295, 9), GOLDR[5])
    sc.put(grow(sc.disc(410, 300, 20)) & ~sc.disc(410, 300, 20), INK)
    im = Image.fromarray((np.clip(sc.alb, 0, 1) * 255).astype(np.uint8), "RGB")
    return im.resize((sc.w * s, sc.h * s), Image.NEAREST).crop((0, 0, W, H))


# =================================================================== build
def build():
    out = []
    jobs = [
        ("Finals/Levels/Level 1/Level1_Background.png", build_level1),
        ("Finals/Levels/Level 1/Level1_Table.png", build_level1_table),
        ("Finals/Levels/Level 2/Level2_Background.png", build_level2),
        ("Finals/Levels/Level 2/TrapDoor.png", build_trapdoor),
        ("Finals/Levels/Level 3/Level3_Background_REDO.png", build_level3_redo),
        ("Finals/Levels/Level 3/Level3_Background.png", build_level3_old),
        ("Temps/WoodenDoor.png", build_wooden_door),
    ]
    for rel, fn in jobs:
        im = fn()
        save(im, rel)
        out.append(rel)
    return out
