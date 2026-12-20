"""Shared dark-fantasy palette for every generated Benevolent Darkness sprite.

Colours are grouped into short ramps (dark -> light).  Every generator picks
from these ramps instead of inventing colours, which keeps the characters,
icons, UI and levels looking like one cohesive set.
"""


def hx(s, a=255):
    s = s.lstrip("#")
    return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16), a)


CLEAR = (0, 0, 0, 0)
INK = hx("#07060b")          # universal outline colour
INK_SOFT = hx("#120f1a")

# The player: a living shadow.  Near-black body, cool violet rim light.
SHADOW = [hx("#0d0b13"), hx("#17131f"), hx("#231d30"), hx("#352b4a"), hx("#54467a")]
# The player's hood: dark leather with a brown-gold sheen and a red rim.
HOOD = [hx("#1c130b"), hx("#33220f"), hx("#5a3e17"), hx("#8a6524"), hx("#c49a3e"), hx("#f0d27a")]
HOOD_RIM = [hx("#3d080d"), hx("#6e1018"), hx("#a51d22"), hx("#d9443a")]

# Guards: blue uniform, brown skin, dark hair/moustache.
GUARD_BLUE = [hx("#0b1233"), hx("#142261"), hx("#1f3a9e"), hx("#3157d6"), hx("#6f8ff2")]
SKIN = [hx("#2b190c"), hx("#4a2e16"), hx("#6e4824"), hx("#966a36"), hx("#bf9154")]
HAIR = [hx("#0d0805"), hx("#1e140c"), hx("#33241a")]
# Cursed / corrupted guards: deep crimson with ember highlights.
CRIMSON = [hx("#1c0306"), hx("#3d070c"), hx("#6b0f15"), hx("#a3191d"), hx("#d6362c"), hx("#ff7a4a")]
CURSE_SKIN = [hx("#2a080a"), hx("#4d1215"), hx("#7a2422"), hx("#a8413a"), hx("#cf6a58")]
PURPLE = [hx("#1a0a26"), hx("#33134d"), hx("#56207a"), hx("#7e34a8"), hx("#b062d6")]
MAGENTA = [hx("#2a0620"), hx("#520c3d"), hx("#8a1866"), hx("#c22a8f"), hx("#f060c0")]
EMBER = [hx("#ffd34a"), hx("#fff2a8")]

# Materials.
STONE = [hx("#0e0f13"), hx("#1a1c23"), hx("#272a33"), hx("#363b47"), hx("#4b5261"), hx("#68717f"), hx("#8d96a3")]
MOSS = [hx("#0f1a0c"), hx("#1d3214"), hx("#2f4f1c"), hx("#4a7428"), hx("#76a23a"), hx("#a8cc5a")]
WOOD = [hx("#1e0f07"), hx("#3a1d0c"), hx("#5e3213"), hx("#8a4d1d"), hx("#b8702c"), hx("#e09a48")]
GOLD = [hx("#3a2508"), hx("#6b4510"), hx("#a8701a"), hx("#dca52c"), hx("#f7d45a"), hx("#fff4b0")]
STEEL = [hx("#1b1e26"), hx("#363c4a"), hx("#5d6678"), hx("#9aa3b5"), hx("#dfe5ee")]
PAPER = [hx("#3b2a18"), hx("#6e5634"), hx("#a88a5a"), hx("#d8c08a"), hx("#f3e6bf")]
RED = [hx("#2b0508"), hx("#5a0b10"), hx("#8e1418"), hx("#c42420"), hx("#ee4a32"), hx("#ff9a6a")]
GREEN = [hx("#062010"), hx("#0d4220"), hx("#178036"), hx("#2fc455"), hx("#8affa0")]
CYAN = [hx("#04202e"), hx("#0a4a66"), hx("#1286a8"), hx("#2fc8e6"), hx("#a8f6ff")]
FIRE = [hx("#3d0604"), hx("#8c1406"), hx("#d63a0e"), hx("#ff7a1a"), hx("#ffc23a"), hx("#fff4b0")]
BLUE_NIGHT = [hx("#05070f"), hx("#0b1226"), hx("#15224a"), hx("#253a78"), hx("#4a6bb0"), hx("#9ab8ff")]
SKY = [hx("#2a5f9e"), hx("#3b7cc0"), hx("#5a9ad6"), hx("#8cc0ea"), hx("#d0ecff")]
WHITE = hx("#f2eee6")

# Light-orb colours used for glowing lamps in the levels.
LIGHTS = {
    "gold": [hx("#6b3a08"), hx("#c27412"), hx("#ffb52e"), hx("#ffe9a0"), hx("#fffbea")],
    "orange": [hx("#5e1d06"), hx("#b8460e"), hx("#ff7f24"), hx("#ffc27a"), hx("#fff1e0")],
    "yellow": [hx("#4d4206"), hx("#a8920c"), hx("#f5e23a"), hx("#fff7a0"), hx("#fffff0")],
    "magenta": [hx("#4a0838"), hx("#9a1677"), hx("#f03cc4"), hx("#ffa6e8"), hx("#fff0fb")],
    "violet": [hx("#22094d"), hx("#4c1a9e"), hx("#8a52ff"), hx("#c9adff"), hx("#f4eeff")],
    "green": [hx("#0d3d0a"), hx("#2a8a1c"), hx("#7ee03a"), hx("#d4ffa0"), hx("#f8fff0")],
}


def shade(c, k):
    """Multiply rgb by k (k<1 darkens, >1 lightens, clamped)."""
    return tuple(max(0, min(255, int(round(v * k)))) for v in c[:3]) + (c[3],)


def mix(a, b, t):
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(4))
