"""Menu / HUD art: buttons, cursor, logos and full-screen backgrounds."""
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from . import palette as P
from .canvas import Canvas, FINALS, dilate, erode, fit_scale, place, rng, save, shift
from .rig import band

UI = "Finals/UI/"
FONT = os.path.join(FINALS, "UI", "segoesc.ttf")


def grid(h, w):
    return np.mgrid[0:h, 0:w].astype(np.float32) + 0.5


def voronoi(w, h, n, seed, jitter=1.0):
    """Nearest / second-nearest distances and labels for n seeded points."""
    r = rng(seed)
    cols = int(np.ceil(np.sqrt(n * w / h)))
    rows = int(np.ceil(n / cols))
    gx, gy = np.meshgrid((np.arange(cols) + 0.5) * w / cols, (np.arange(rows) + 0.5) * h / rows)
    px = (gx + r.uniform(-0.5, 0.5, gx.shape) * jitter * w / cols).ravel()
    py = (gy + r.uniform(-0.5, 0.5, gy.shape) * jitter * h / rows).ravel()
    y, x = grid(h, w)
    d1 = np.full((h, w), 1e9, np.float32)
    d2 = np.full((h, w), 1e9, np.float32)
    lab = np.zeros((h, w), np.int32)
    for i in range(len(px)):
        d = np.sqrt((x - px[i]) ** 2 + (y - py[i]) ** 2)
        closer = d < d1
        d2 = np.where(closer, d1, np.minimum(d2, d))
        lab = np.where(closer, i, lab)
        d1 = np.where(closer, d, d1)
    return lab, d1, d2


def stone_wall(w, h, n, seed, ramp, mortar, moss=None, moss_amt=0.0, light=(-0.6, -0.8)):
    """Cobblestones: each Voronoi cell is a bevelled stone, dark mortar between."""
    c = Canvas(w, h)
    lab, d1, d2 = voronoi(w, h, n, seed)
    edge = d2 - d1
    r = rng(seed + "v")
    tone = r.integers(0, 3, lab.max() + 1)[lab]  # per-stone base tone
    base_idx = 1 + tone  # ramp[1..3]
    # bevel: light on the edge facing the light, dark on the opposite edge
    gy, gx = np.gradient(d1)
    facing = -(gx * light[0] + gy * light[1])
    near = edge < 2.2
    idx = base_idx.copy()
    idx = np.where(near & (facing > 0.25), idx + 1, idx)
    idx = np.where(near & (facing < -0.25), idx - 1, idx)
    idx = np.clip(idx, 0, len(ramp) - 1)
    for i, col in enumerate(ramp):
        c.paint(idx == i, col)
    # subtle ordered-dither speckle inside stones
    y, x = grid(h, w)
    speck = (r.random((h, w)) < 0.025) & ~near
    c.paint(speck, ramp[0])
    c.paint((r.random((h, w)) < 0.012) & ~near & (facing > -0.1), ramp[min(len(ramp) - 1, 4)])
    c.paint(edge < 0.9, mortar)
    if moss is not None and moss_amt > 0:
        # moss grows in mortar and creeps onto the stones near low-frequency blobs
        f = (np.sin(x * 0.07 + 1.3) * np.cos(y * 0.11 + 0.4) + np.sin(x * 0.023 + y * 0.05) * 0.8)
        blob = f > (1.4 - moss_amt * 2.2)
        c.paint(blob & (edge < 2.0), moss[2])
        c.paint(blob & (edge < 1.0), moss[1])
        tuft = blob & (edge >= 1.0) & (edge < 2.6) & (facing > 0.1)
        c.paint(tuft, moss[3])
    return c, lab


def cell_mean(lab, v):
    n = lab.max() + 1
    s = np.bincount(lab.ravel(), v.ravel(), n)
    k = np.bincount(lab.ravel(), None, n)
    return (s / np.maximum(k, 1))[lab]


def vignette(c, lab, strength, col=(0, 0, 0, 255), bands=4, centre=(0.5, 0.5), inner=0.55, outer=1.25):
    """Darken whole stones by their distance from the centre, so the vignette
    follows the masonry instead of drawing smooth rings."""
    y, x = grid(c.h, c.w)
    d = np.sqrt(((x - c.w * centre[0]) / (c.w / 2)) ** 2 + ((y - c.h * centre[1]) / (c.h / 2)) ** 2)
    d = cell_mean(lab, d)
    t = np.clip((d - inner) / (outer - inner), 0, 1)
    lvl = np.floor(t * bands)
    for k in range(1, bands + 1):
        c.paint(lvl >= k, col[:3] + (int(strength / bands),))


# ------------------------------------------------------------------ buttons
def button(kind):
    w, h = 123, 24
    if kind == "generic":
        c, _ = stone_wall(w, h, 26, "btn-generic", P.STONE[2:7], P.STONE[1], P.MOSS, 0.35)
    elif kind == "level1":
        c, _ = stone_wall(w, h, 30, "btn-l1", [P.WOOD[0], P.WOOD[1], P.mix(P.WOOD[1], P.STONE[3], 0.5), P.WOOD[2],
                                                 P.WOOD[3]], P.INK, P.MOSS, 0.55)
        glow(c, 104, 12, 14, P.LIGHTS["orange"])
        glow(c, 16, 10, 10, P.LIGHTS["violet"])
    elif kind == "level2":
        c = planks(w, h, "btn-l2", [P.hx("#5a2a2a"), P.hx("#8a4a3a"), P.hx("#b8704a"), P.hx("#dca050"),
                                    P.hx("#f3c86a")])
        glow(c, 20, 12, 12, P.LIGHTS["gold"])
        glow(c, 100, 12, 12, P.LIGHTS["magenta"])
    else:
        c, _ = stone_wall(w, h, 28, "btn-l3", [P.BLUE_NIGHT[0], P.BLUE_NIGHT[1], P.STONE[2], P.STONE[3],
                                                 P.STONE[4]], P.INK, P.MOSS, 0.2)
        glow(c, 60, 12, 10, P.LIGHTS["gold"])
    y, x = grid(h, w)
    # darken centre band a little so the overlaid label reads
    c.paint((np.abs(y - h / 2) < 6) & (np.abs(x - w / 2) < 40), (0, 0, 0, 60))
    # bevelled frame
    frame = (x < 2) | (x > w - 2) | (y < 2) | (y > h - 2)
    c.paint(frame, P.STONE[2])
    c.paint(((x < 1.5) | (y < 1.5)) & frame, P.STONE[5])
    c.paint(((x > w - 1.5) | (y > h - 1.5)) & frame, P.STONE[0])
    c.paint(((np.abs(x - 2.5) < 0.5) & (y > 2) & (y < h - 2)) | ((np.abs(y - 2.5) < 0.5) & (x > 2) & (x < w - 2)),
            P.STONE[0])
    for cx, cy in ((4, 4), (w - 5, 4), (4, h - 5), (w - 5, h - 5)):  # rivets
        c.px(cx, cy, P.GOLD[3])
        c.px(cx + 1, cy + 1, P.GOLD[1])
    # outline + chamfered (transparent) corners
    edge = (x < 1) | (x > w - 1) | (y < 1) | (y > h - 1)
    c.paint(edge, P.INK)
    corner = ((x + y) < 2.5) | ((w - x + y) < 2.5) | ((x + h - y) < 2.5) | ((w - x + h - y) < 2.5)
    c.a[corner] = 0
    c.paint((((x + y) >= 2.5) & ((x + y) < 3.5)) | (((w - x + y) >= 2.5) & ((w - x + y) < 3.5)) |
            (((x + h - y) >= 2.5) & ((x + h - y) < 3.5)) | (((w - x + h - y) >= 2.5) & ((w - x + h - y) < 3.5)),
            P.INK)
    return c


def planks(w, h, seed, ramp):
    c = Canvas(w, h, ramp[2])
    y, x = grid(h, w)
    r = rng(seed)
    ph = 6
    row = (y // ph).astype(int)
    offs = r.integers(0, 40, 64)
    seam = ((x + offs[row % 64]) % 37) < 1
    grain = np.sin(x * 0.35 + row * 1.7 + np.sin(x * 0.05 + row) * 2.0)
    c.paint(grain > 0.55, ramp[3])
    c.paint(grain < -0.7, ramp[1])
    c.paint((y % ph) < 1, ramp[0])
    c.paint((y % ph >= 1) & (y % ph < 2), ramp[4])
    c.paint(seam, ramp[0])
    return c


def glow(c, gx, gy, r, ramp):
    """Posterised light orb with stepped falloff."""
    y, x = grid(c.h, c.w)
    d = np.sqrt((x - gx) ** 2 + (y - gy) ** 2) / r
    dith = ((x.astype(int) + y.astype(int)) % 2 == 0)
    c.paint((d < 1.0) & dith, ramp[1][:3] + (70,))
    c.paint(d < 0.7, ramp[1][:3] + (90,))
    c.paint(d < 0.45, ramp[2][:3] + (150,))
    c.paint(d < 0.25, ramp[3])
    c.paint(d < 0.12, ramp[4])


# ------------------------------------------------------------------- cursor
def cursor():
    c = Canvas(40, 40)
    pts = [(0, 0), (0, 31), (7, 25), (12, 37), (16, 35), (11, 24), (20, 23)]
    m = c.m_poly(pts) | c.m_rect(0, 0, 0, 31)
    inner = erode(m)
    c.paint(m, P.INK)
    c.paint(inner, P.STEEL[2])
    c.paint(inner & ~shift(inner, -1, 0), P.STEEL[4])
    c.paint(inner & ~shift(inner, 1, 1), P.STEEL[1])
    # violet gem inlay
    gem = c.m_poly([(3, 9), (3, 18), (8, 16)]) & erode(inner)
    c.paint(gem, P.PURPLE[3])
    c.paint(gem & ~shift(gem, -1, -1), P.PURPLE[4])
    c.px(0, 0, P.WHITE)
    return c


# -------------------------------------------------------------------- logos
def text_mask(text_lines, font_px, size, centers, spacing=0):
    """Hard-edged (non anti-aliased) text mask from the game's own font."""
    w, h = size
    im = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(im)
    d.fontmode = "1"
    f = ImageFont.truetype(FONT, font_px)
    for line, (cx, cy) in zip(text_lines, centers):
        bb = d.textbbox((0, 0), line, font=f)
        d.text((cx - (bb[0] + bb[2]) / 2, cy - (bb[1] + bb[3]) / 2), line, font=f, fill=255)
    return np.array(im) > 127


def title_logo():
    w, h = 200, 100
    c = Canvas(w, h)
    m = text_mask(["Benevolent", "Darkness"], 31, (w, h), [(100, 32), (100, 66)])
    m = m | (dilate(m) & shift(m, 0, 1) & shift(m, 0, -1))  # thicken thin hairlines a bit
    y, x = grid(h, w)
    # drop shadow + dark violet outline
    sh = shift(dilate(m, True), -2, -2) & ~dilate(m, True)
    c.paint(sh, P.PURPLE[1])
    c.paint(dilate(m, True) & ~m, P.PURPLE[0])
    # letters: ivory with a cool violet underside per line
    line1 = y < 50
    t = np.where(line1, (y - 18) / 26, (y - 54) / 26)
    band(c, m, 1 - np.clip(t, 0, 1), [P.hx("#9b86c9"), P.hx("#cbbde6"), P.hx("#ece6f5"), P.hx("#fbf8f0")],
         [0.25, 0.5, 0.78])
    c.paint(m & ~shift(m, 0, -1) & (t < 0.6), P.WHITE)
    return c


def game_logo():
    w = h = 128
    c, lab = stone_wall(w, h, 46, "logo", [P.mix(s, P.BLUE_NIGHT[2], 0.3) for s in P.STONE[1:6]], P.INK, P.MOSS,
                        0.5)
    vignette(c, lab, 220, bands=4, inner=0.4, outer=1.3)
    m = text_mask(["B"], 86, (w, h), [(46, 48)]) | text_mask(["D"], 86, (w, h), [(82, 82)])
    m = dilate(m)
    c.paint(shift(dilate(m, True, 2), -3, -3) & ~m, (0, 0, 0, 150))
    c.paint(dilate(m, True) & ~m, P.INK)
    y, x = grid(h, w)
    band(c, m, 1 - np.clip((y - 10) / 110 + (x - 10) / 400, 0, 1), P.PURPLE[1:5] + [P.MAGENTA[4]],
         [0.3, 0.5, 0.68, 0.85])
    c.paint(m & ~shift(m, -1, -1), P.MAGENTA[4])
    c.paint(m & ~shift(m, 1, 1), P.PURPLE[0])
    return c


# -------------------------------------------------------------- backgrounds
def level_select_bg():
    w, h = 270, 152
    c, lab = stone_wall(w, h, 150, "levelselect", [P.mix(s, P.BLUE_NIGHT[2], 0.25) for s in P.STONE[0:6]],
                        P.INK, [P.MOSS[0], P.MOSS[0], P.MOSS[1], P.MOSS[2]], 0.45)
    vignette(c, lab, 200, bands=4)
    return c


def mission_bg(kind):
    w, h = 421, 238
    c, lab = stone_wall(w, h, 70, "mission-rock", [P.STONE[0], P.STONE[1], P.STONE[2], P.STONE[3], P.STONE[4],
                                                   P.STONE[5]], P.INK)
    # long cracks across the slabs
    r = rng("cracks")
    for _ in range(14):
        x0, y0 = r.uniform(0, w), r.uniform(0, h)
        a = r.uniform(0, 2 * np.pi)
        for _ in range(int(r.uniform(15, 45))):
            x1, y1 = x0 + np.cos(a) * 3, y0 + np.sin(a) * 3
            c.line(x0, y0, x1, y1, P.INK)
            x0, y0, a = x1, y1, a + r.uniform(-0.5, 0.5)
    tint = P.LIGHTS["gold"] if kind == "complete" else RED_GLOW
    y, x = grid(h, w)
    d = cell_mean(lab, np.sqrt(((x - w / 2) / (w * 0.5)) ** 2 + ((y - h / 2) / (h * 0.5)) ** 2))
    c.paint(d < 0.8, tint[1][:3] + (22,))
    c.paint(d < 0.5, tint[2][:3] + (22,))
    vignette(c, lab, 200, bands=4)
    return c


RED_GLOW = P.LIGHTS["orange"][:1] + [P.RED[2], P.RED[3]]


def build():
    w = []
    for kind, fn, size in (("generic", "Button_Generic.png", (615, 118)), ("level1", "Button_Level1.png", (615, 117)),
                           ("level2", "Button_Level2.png", (615, 117)), ("level3", "Button_Level3.png", (615, 117))):
        w.append(save(place(button(kind).to_image(), size, 5), UI + fn))
    w.append(save(fit_scale(cursor().to_image(), (200, 200), 5), UI + "Cursor.png"))
    w.append(save(place(title_logo().to_image(), (800, 400), 4), UI + "TitleLogo.png"))
    w.append(save(fit_scale(game_logo().to_image(), (512, 512), 4), UI + "GameLogo.png"))
    w.append(save(place(level_select_bg().to_image(), (1615, 911), 6), UI + "LevelSelection_Background.png"))
    for kind, fn in (("complete", "MissionComplete_Background.png"), ("failed", "MissionFailed_Background.png")):
        w.append(save(place(mission_bg(kind).to_image(), (5046, 2846), 12), UI + fn))
    return w
