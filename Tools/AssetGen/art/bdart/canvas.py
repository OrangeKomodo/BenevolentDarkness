"""Low-resolution pixel canvas + helpers to export at the exact Unity sizes.

Everything is drawn on a small RGBA numpy grid (one cell = one "art pixel")
and then nearest-neighbour upscaled by an integer factor, so the output is
crisp pixel art at the original PNG's exact pixel dimensions.
"""
import math
import os

import numpy as np
from PIL import Image, ImageDraw

from . import palette as P

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", ".."))
FINALS = os.path.join(REPO, "Assets", "Assets", "Finals")
TEMPS = os.path.join(REPO, "Assets", "Assets", "Temps")


def asset_path(rel):
    """Resolve 'Finals/...' or 'Temps/...' to an absolute path inside Assets/Assets."""
    return os.path.join(REPO, "Assets", "Assets", rel)


def rng(seed):
    """Deterministic RNG; seed may be any string."""
    h = 0
    for ch in str(seed):
        h = (h * 131 + ord(ch)) % (2 ** 32)
    return np.random.default_rng(h)


class Canvas:
    def __init__(self, w, h, fill=P.CLEAR):
        self.w, self.h = int(w), int(h)
        self.a = np.zeros((self.h, self.w, 4), np.uint8)
        if fill[3]:
            self.a[:] = fill

    # ---------------------------------------------------------------- masks
    def _yx(self):
        return np.mgrid[0:self.h, 0:self.w].astype(np.float32)

    def paint(self, mask, c):
        if c is None:
            return
        c = np.array(c, np.uint8)
        if c[3] == 255:
            self.a[mask] = c
        else:
            a = c[3] / 255.0
            dst = self.a[mask].astype(np.float32)
            src = c.astype(np.float32)
            out = dst.copy()
            out[:, :3] = dst[:, :3] * (1 - a) + src[:3] * a
            out[:, 3] = dst[:, 3] + (255 - dst[:, 3]) * a
            self.a[mask] = np.clip(out, 0, 255).astype(np.uint8)

    def m_rect(self, x0, y0, x1, y1):
        m = np.zeros((self.h, self.w), bool)
        x0, x1 = sorted((int(round(x0)), int(round(x1))))
        y0, y1 = sorted((int(round(y0)), int(round(y1))))
        m[max(0, y0):max(0, y1 + 1), max(0, x0):max(0, x1 + 1)] = True
        return m

    def m_ellipse(self, cx, cy, rx, ry, ang=0.0):
        y, x = self._yx()
        x = x + 0.5 - cx
        y = y + 0.5 - cy
        if ang:
            ca, sa = math.cos(ang), math.sin(ang)
            x, y = x * ca + y * sa, -x * sa + y * ca
        return (x / max(rx, 1e-3)) ** 2 + (y / max(ry, 1e-3)) ** 2 <= 1.0

    def m_capsule(self, x0, y0, x1, y1, r0, r1=None):
        if r1 is None:
            r1 = r0
        y, x = self._yx()
        x = x + 0.5
        y = y + 0.5
        dx, dy = x1 - x0, y1 - y0
        L2 = dx * dx + dy * dy
        if L2 < 1e-6:
            t = np.zeros_like(x)
        else:
            t = np.clip(((x - x0) * dx + (y - y0) * dy) / L2, 0, 1)
        px, py = x0 + t * dx, y0 + t * dy
        r = r0 + (r1 - r0) * t
        return (x - px) ** 2 + (y - py) ** 2 <= r * r

    def m_poly(self, pts):
        im = Image.new("L", (self.w, self.h), 0)
        ImageDraw.Draw(im).polygon([(float(x), float(y)) for x, y in pts], fill=255)
        return np.array(im) > 0

    def m_line(self, x0, y0, x1, y1):
        """1px Bresenham line mask (pixel coords)."""
        m = np.zeros((self.h, self.w), bool)
        x0, y0, x1, y1 = (int(round(v)) for v in (x0, y0, x1, y1))
        dx, dy = abs(x1 - x0), -abs(y1 - y0)
        sx, sy = (1 if x0 < x1 else -1), (1 if y0 < y1 else -1)
        err = dx + dy
        while True:
            if 0 <= x0 < self.w and 0 <= y0 < self.h:
                m[y0, x0] = True
            if x0 == x1 and y0 == y1:
                break
            e2 = 2 * err
            if e2 >= dy:
                err += dy
                x0 += sx
            if e2 <= dx:
                err += dx
                y0 += sy
        return m

    def opaque(self, thr=0):
        return self.a[..., 3] > thr

    # ------------------------------------------------------------- shortcuts
    def rect(self, x0, y0, x1, y1, c):
        self.paint(self.m_rect(x0, y0, x1, y1), c)

    def ellipse(self, cx, cy, rx, ry, c, ang=0.0):
        self.paint(self.m_ellipse(cx, cy, rx, ry, ang), c)

    def capsule(self, x0, y0, x1, y1, r, c, r1=None):
        self.paint(self.m_capsule(x0, y0, x1, y1, r, r1), c)

    def poly(self, pts, c):
        self.paint(self.m_poly(pts), c)

    def line(self, x0, y0, x1, y1, c):
        self.paint(self.m_line(x0, y0, x1, y1), c)

    def px(self, x, y, c):
        x, y = int(x), int(y)
        if 0 <= x < self.w and 0 <= y < self.h:
            self.paint(self.m_rect(x, y, x, y), c)

    def blit(self, other, ox, oy):
        """Alpha-over another canvas at integer offset."""
        ox, oy = int(ox), int(oy)
        sx0, sy0 = max(0, -ox), max(0, -oy)
        dx0, dy0 = max(0, ox), max(0, oy)
        w = min(other.w - sx0, self.w - dx0)
        h = min(other.h - sy0, self.h - dy0)
        if w <= 0 or h <= 0:
            return
        src = other.a[sy0:sy0 + h, sx0:sx0 + w].astype(np.float32)
        dst = self.a[dy0:dy0 + h, dx0:dx0 + w].astype(np.float32)
        sa = src[..., 3:4] / 255.0
        da = dst[..., 3:4] / 255.0
        oa = sa + da * (1 - sa)
        rgb = np.where(oa > 0, (src[..., :3] * sa + dst[..., :3] * da * (1 - sa)) / np.maximum(oa, 1e-6), 0)
        out = np.concatenate([rgb, oa * 255], -1)
        self.a[dy0:dy0 + h, dx0:dx0 + w] = np.clip(np.round(out), 0, 255).astype(np.uint8)

    # ------------------------------------------------------------ effects
    def outline(self, c=P.INK, diag=False, mask=None):
        """Add a 1px outline around opaque pixels (outside the shape)."""
        op = self.opaque(8) if mask is None else mask
        grow = dilate(op, diag)
        self.paint(grow & ~op, c)

    def directional_shade(self, mask, light, dark, lx=-1, ly=-1):
        """Light the edge of `mask` facing (lx,ly) and darken the opposite edge."""
        if light is not None:
            self.paint(mask & ~shift(mask, -lx, -ly), light)
        if dark is not None:
            self.paint(mask & ~shift(mask, lx, ly), dark)

    def to_image(self, scale=1):
        im = Image.fromarray(self.a, "RGBA")
        if scale != 1:
            im = im.resize((self.w * scale, self.h * scale), Image.NEAREST)
        return im


def shift(m, dx, dy):
    """out[y,x] = m[y+dy, x+dx]  (False outside)."""
    out = np.zeros_like(m)
    h, w = m.shape
    ys = slice(max(0, -dy), min(h, h - dy))
    xs = slice(max(0, -dx), min(w, w - dx))
    yd = slice(max(0, dy), min(h, h + dy))
    xd = slice(max(0, dx), min(w, w + dx))
    out[ys, xs] = m[yd, xd]
    return out


def dilate(m, diag=False, n=1):
    for _ in range(n):
        g = m | shift(m, 1, 0) | shift(m, -1, 0) | shift(m, 0, 1) | shift(m, 0, -1)
        if diag:
            g |= shift(m, 1, 1) | shift(m, -1, -1) | shift(m, 1, -1) | shift(m, -1, 1)
        m = g
    return m


def erode(m, diag=False, n=1):
    return ~dilate(~m, diag, n)


# ------------------------------------------------------------------ export
def place(img_lowres, size, scale, anchor_low=None, anchor_out=None):
    """Upscale a low-res RGBA PIL image by `scale` (nearest) and place it on a
    transparent canvas of exactly `size`.  anchor_low (x,y) in low-res pixels
    lands on anchor_out (x,y) in output pixels; default centres it."""
    W, H = size
    up = img_lowres.resize((img_lowres.width * scale, img_lowres.height * scale), Image.NEAREST)
    if anchor_low is None:
        ox, oy = (W - up.width) // 2, (H - up.height) // 2
    else:
        ox = int(round(anchor_out[0] - anchor_low[0] * scale))
        oy = int(round(anchor_out[1] - anchor_low[1] * scale))
    out = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    out.paste(up, (ox, oy))  # plain copy keeps exact alpha
    return out


def fit_scale(img_lowres, size, scale):
    """Upscale a canvas whose low-res size is ceil(size/scale) and crop to size."""
    up = img_lowres.resize((img_lowres.width * scale, img_lowres.height * scale), Image.NEAREST)
    return up.crop((0, 0, size[0], size[1]))


def save(im, rel):
    """Save a PIL image over Assets/Assets/<rel>.  The size must equal the existing
    file's size, and the colour mode follows the existing file (RGB stays RGB,
    RGBA stays RGBA).  The .meta next to it is never touched."""
    path = asset_path(rel)
    with Image.open(path) as orig:
        osize = orig.size
        alpha = orig.mode in ("RGBA", "LA") or "transparency" in orig.info
    if im.size != osize:
        raise ValueError(f"{rel}: size {im.size} != original {osize}")
    im.convert("RGBA" if alpha else "RGB").save(path, optimize=True)
    return path
