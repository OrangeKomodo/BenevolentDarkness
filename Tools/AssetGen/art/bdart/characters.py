"""Player and guard animation frames, generated from the shared rig.

Each canonical frame name maps to a pose.  The same pose is written to every
file that shows that frame (e.g. "Player_Walk01a 1.png" used by the animation
and the older, wider "Player_Walk01a.png" duplicate), placed so the character
stands on the same ground line / centre the original used for that canvas size.
"""
import math

import numpy as np

from . import palette as P
from .canvas import Canvas, dilate, place, save, shift
from .rig import AX, AY, CH, CW, GLYPH_Q, Painter, band, finish, glyph, solve, sphere_levels

S = 6  # output pixels per art pixel

# --------------------------------------------------------------------- rigs
PLAYER_R = dict(thigh=8, shin=8, foot=2.3, torso=11, sh_drop=2.0, neck=1.2, upper=6.5, fore=6.0,
                hrx=8.6, hry=7.3, limb=1.8, torso_r=3.4, hip_r=2.7, shx=1.4, hipx=1.1)
GUARD_R = dict(thigh=8.5, shin=8.5, foot=2.6, torso=13, sh_drop=2.0, neck=1.6, upper=7.0, fore=6.5,
               hrx=6.9, hry=7.0, limb=1.8, torso_r=4.0, hip_r=3.3, shx=2.3, hipx=1.5)

STAND_P = dict(lean=4, tilt=8, fth=4, fsh=2, bth=-3, bsh=-2, fua=-14, fla=-4, bua=14, bla=24)
STAND_G = dict(lean=0, tilt=0, fth=-5, fsh=-3, bth=5, bsh=3, fua=-8, fla=-4, bua=8, bla=6)


def P_(base, **kw):
    d = dict(base)
    d.update(kw)
    return d


# ------------------------------------------------------------------ player
def player_poses():
    st = STAND_P
    po = {}
    po["Idle00"] = st
    po["Idle01"] = P_(st, tilt=11, fua=14, fla=26, bua=-10, lean=5)
    po["Idle02"] = P_(st, tilt=9, fua=10, fla=18, bua=-14, lean=3, dx=1)
    walk = dict(lean=8, tilt=10)
    po["Walk0"] = P_(st, lean=6)
    po["Walk01a"] = P_(st, **walk, fth=28, fsh=8, bth=-22, bsh=-40, bft=60, fua=-22, fla=-8, bua=24, bla=50)
    po["Walk01b"] = P_(st, **walk, fth=2, fsh=-2, bth=22, bsh=-38, bft=70, fua=-4, fla=12, bua=6, bla=28, lift=0)
    po["Walk02a"] = P_(st, **walk, fth=-22, fsh=-40, fft=60, bth=28, bsh=8, fua=26, fla=55, bua=-22, bla=-8)
    po["Walk02b"] = P_(st, **walk, fth=22, fsh=-38, fft=70, bth=2, bsh=-2, fua=8, fla=32, bua=-6, bla=10)
    run = dict(lean=16, tilt=8)
    po["Run0"] = P_(st, lean=10)
    po["Run01a"] = P_(st, **run, fth=48, fsh=14, bth=-30, bsh=-75, bft=40, fua=-45, fla=30, bua=55, bla=115)
    po["Run01b"] = P_(st, **run, fth=-28, fsh=-85, fft=30, bth=50, bsh=6, fua=55, fla=115, bua=-45, bla=30, lift=2)
    po["Jump0"] = st
    po["Jump1"] = P_(st, lean=18, tilt=14, fth=50, fsh=-30, bth=40, bsh=-38, fua=-40, fla=-20, bua=-50, bla=-30)
    po["Jump2"] = P_(st, lean=10, tilt=4, fth=60, fsh=20, bth=-35, bsh=-70, bft=50,
                     fua=130, fla=150, bua=-120, bla=-150, lift=4, dx=-1)

    def crouch(k, **kw):
        d = P_(st, lean=8 + 24 * k, tilt=6, fth=12 + 62 * k, fsh=-8 - 42 * k, bth=4 + 56 * k, bsh=-18 - 48 * k,
               fua=25 + 25 * k, fla=55 + 25 * k, bua=10 + 20 * k, bla=45 + 25 * k)
        d.update(kw)
        return d

    po["Crouch0"] = crouch(0.55)
    po["Crouch1"] = crouch(0.7, dx=1)
    po["Crouch2"] = crouch(0.85, dx=1)
    cw = crouch(0.6)
    po["CrouchWalk0"] = cw
    po["CrouchWalk01a"] = P_(cw, fth=cw["fth"] + 20, fsh=cw["fsh"] + 15, bth=cw["bth"] - 22, bsh=cw["bsh"] - 15,
                             fua=cw["fua"] - 15, bua=cw["bua"] + 15, dx=1)
    po["CrouchWalk01b"] = P_(cw, bth=cw["bth"] + 12, bsh=cw["bsh"] - 25, fth=cw["fth"] - 8, dx=1)
    po["CrouchWalk02a"] = P_(cw, fth=cw["fth"] - 22, fsh=cw["fsh"] - 15, bth=cw["bth"] + 20, bsh=cw["bsh"] + 15,
                             fua=cw["fua"] + 15, bua=cw["bua"] - 15)
    po["CrouchWalk02b"] = P_(cw, fth=cw["fth"] + 12, fsh=cw["fsh"] - 25, bth=cw["bth"] - 8, dx=1)
    crawl = dict(lean=78, tilt=-62, fft=-90, bft=-90)
    po["Crawl00"] = P_(st, **crawl, fth=18, fsh=-95, bth=-2, bsh=-100, fua=62, fla=-12, bua=40, bla=-22, dx=-2)
    po["Crawl01"] = P_(st, **crawl, fth=-4, fsh=-100, bth=20, bsh=-95, fua=40, fla=-22, bua=62, bla=-12, dx=-3)
    po["Crawl02"] = P_(st, **crawl, fth=10, fsh=-97, bth=8, bsh=-98, fua=52, fla=-16, bua=52, bla=-16, dx=-2)
    po["Death0"] = st
    po["Death1"] = P_(st, lean=-18, tilt=-18, fth=18, fsh=4, bth=-12, bsh=-18,
                      fua=105, fla=140, bua=70, bla=110, lift=1, dx=-1)
    po["Death2"] = P_(st, rot=-50, lean=-6, tilt=-10, fth=30, fsh=0, bth=10, bsh=-25,
                      fua=120, fla=150, bua=80, bla=120, dx=4)
    po["Death3"] = P_(st, rot=-90, lean=0, tilt=-15, fth=18, fsh=-6, bth=6, bsh=-12,
                      fua=-8, fla=6, bua=8, bla=20, dx=7)
    club = dict(weapon="club")
    po["Attack_Club0"] = P_(st, **club, fua=14, fla=70, wang=160)
    po["Attack_Club1"] = P_(st, **club, fua=110, fla=160, wang=190, tilt=4)
    po["Attack_Club2"] = P_(st, **club, lean=-4, tilt=0, fua=150, fla=200, wang=230)
    po["Attack_Club3"] = P_(st, **club, fua=115, fla=150, wang=170, tilt=6)
    po["Attack_Club4"] = P_(st, **club, lean=14, tilt=12, fth=22, fsh=4, bth=-14, bsh=-12,
                            fua=80, fla=88, wang=96, dx=1)
    knife = dict(weapon="knife")
    po["Attack_Knife0"] = P_(st, **knife, fua=18, fla=85, wang=92)
    po["Attack_Knife1"] = P_(st, **knife, lean=8, fua=45, fla=88, wang=92)
    po["Attack_Knife2"] = P_(st, **knife, lean=16, tilt=12, fth=24, fsh=6, bth=-16, bsh=-14,
                             fua=82, fla=90, wang=92, dx=1)
    po["Swipe0"] = st
    po["Swipe1"] = P_(st, fua=60, fla=125, claw=1)
    po["Swipe2"] = P_(st, lean=10, tilt=10, fua=92, fla=80, claw=2, dx=1)
    return po


def _scaled(R, k):
    return {key: v * k for key, v in R.items()}


def draw_player(pose, scale=1.0, snap=True):
    R = _scaled(PLAYER_R, scale)
    pt = Painter(sep=P.INK)
    J = solve(R, pose, (AX + pose.get("dx", 0), AY - 26))
    back = (P.INK, P.SHADOW[0], P.SHADOW[2])
    body = (P.SHADOW[0], P.SHADOW[1], P.SHADOW[3])
    lr = R["limb"]
    # back limbs
    pt.limb(J["bshd"], J["belb"], lr, back)
    pt.limb(J["belb"], J["bhand"], lr * 0.95, back)
    pt.limb(J["bhip"], J["bknee"], lr * 1.1, back)
    pt.limb(J["bknee"], J["bfoot"], lr, back)
    pt.limb(J["bfoot"], J["btoe"], lr * 0.9, back, sep=False)
    # torso: tapered from chest to hip
    pt.limb(J["hip"], J["neck"], R["hip_r"], body, r1=R["torso_r"])
    # front leg
    pt.limb(J["fhip"], J["fknee"], lr * 1.15, body)
    pt.limb(J["fknee"], J["ffoot"], lr, body)
    pt.limb(J["ffoot"], J["ftoe"], lr * 0.9, body, sep=False)
    # head / hood
    draw_hood(pt, J["head"], J["head_ang"], R)
    # weapon behind the front hand
    weapon(pt, J, pose)
    pt.limb(J["fshd"], J["felb"], lr * 1.05, body)
    pt.limb(J["felb"], J["fhand"], lr, body)
    if pose.get("claw"):
        claw(pt, J, pose)
    return finish(pt.c, pose, ground=snap)


def draw_hood(pt, c, ang, R):
    rx, ry = R["hrx"], R["hry"]
    u, v = pt.local(c, ang)
    shape = ((u / rx) ** 2 + (v / ry) ** 2 <= 1.0) & (v <= 4.6 - 0.1 * u)
    rim = 0.4 + 0.2 * u
    cap = shape & (v < rim)
    red = shape & (v >= rim) & (v < rim + 2.3)
    face = shape & (v >= rim + 2.3)
    pt.part(shape, (P.INK, P.SHADOW[0], None))
    inten = sphere_levels(u, v, rx, ry)
    band(pt.c, cap, inten, P.HOOD, [0.4, 0.64, 0.83, 0.95, 0.99])
    band(pt.c, red, inten, P.HOOD_RIM, [0.2, 0.45, 0.72])
    pt.c.paint(face, P.SHADOW[0])
    # a soft glint on the front of the visor rim
    glint = red & (np.abs(u - rx * 0.55) < 0.8) & (v < rim + 1.0)
    pt.c.paint(glint, P.HOOD_RIM[3])


def weapon(pt, J, pose):
    w = pose.get("weapon")
    if not w:
        return
    h = J["fhand"]
    a = pose.get("wang", 90) + J["rot"]
    d = (math.sin(math.radians(a)), math.cos(math.radians(a)))
    if w == "club":
        tail = (h[0] - d[0] * 1.5, h[1] - d[1] * 1.5)
        tip = (h[0] + d[0] * 11.5, h[1] + d[1] * 11.5)
        pt.limb(tail, tip, 1.0, (P.WOOD[1], P.WOOD[3], P.WOOD[4]), r1=2.3)
        # iron band near the head of the club
        bandc = (h[0] + d[0] * 8.0, h[1] + d[1] * 8.0)
        m = pt.c.m_capsule(bandc[0] - d[0] * 0.5, bandc[1] - d[1] * 0.5, bandc[0] + d[0] * 0.5,
                           bandc[1] + d[1] * 0.5, 1.75) & pt.c.m_capsule(tail[0], tail[1], tip[0], tip[1], 0.9, 1.9)
        pt.c.paint(m, P.STEEL[1])
    else:
        hilt_end = (h[0] - d[0] * 1.2, h[1] - d[1] * 1.2)
        guard = (h[0] + d[0] * 1.6, h[1] + d[1] * 1.6)
        tip = (h[0] + d[0] * 8.5, h[1] + d[1] * 8.5)
        pt.limb(hilt_end, guard, 0.8, (P.WOOD[0], P.WOOD[2], P.WOOD[3]))
        n = (-d[1], d[0])
        pt.limb((guard[0] - n[0] * 1.3, guard[1] - n[1] * 1.3), (guard[0] + n[0] * 1.3, guard[1] + n[1] * 1.3),
                0.6, (P.GOLD[1], P.GOLD[2], P.GOLD[4]))
        pt.limb(guard, tip, 1.0, (P.STEEL[1], P.STEEL[3], P.STEEL[4]), r1=0.45)


def claw(pt, J, pose):
    """Shadowy talons on the swiping hand (Swipe frames)."""
    h = J["fhand"]
    a = math.radians(pose["fla"] + J["rot"])
    for k, off in enumerate((-35, 0, 35)):
        b = a + math.radians(off)
        L = 2.6 if pose["claw"] == 1 else 3.4
        tip = (h[0] + math.sin(b) * L, h[1] + math.cos(b) * L)
        pt.c.paint(pt.c.m_line(h[0], h[1], tip[0], tip[1]), P.SHADOW[3])


# ------------------------------------------------------------------- guard
def guard_poses():
    st = STAND_G
    po = {}
    po["Idle00"] = st
    po["Idle01"] = P_(st, tilt=3, fua=8, fla=12, bua=-4, dx=0.6)
    po["Idle02"] = P_(st, tilt=5, fua=10, fla=16, bua=-3, lean=2, dx=1)
    w = dict(lean=4, tilt=2)
    po["Walk0"] = st
    po["Walk01a"] = P_(st, **w, fth=24, fsh=6, bth=-18, bsh=-34, bft=60, fua=-20, fla=-10, bua=20, bla=34, dx=1)
    po["Walk01b"] = P_(st, **w, fth=0, fsh=-2, bth=18, bsh=-32, bft=70, fua=-6, fla=2, bua=8, bla=20, dx=-1)
    po["Walk02a"] = P_(st, **w, fth=-18, fsh=-34, fft=60, bth=24, bsh=6, fua=22, fla=36, bua=-18, bla=-8, dx=-1)
    po["Walk02b"] = P_(st, **w, fth=18, fsh=-32, fft=70, bth=0, bsh=-2, fua=10, fla=22, bua=-6, bla=2, dx=-2)
    r = dict(lean=12, tilt=4)
    po["Run0"] = st
    po["Run01a"] = P_(st, **r, fth=44, fsh=12, bth=-28, bsh=-70, bft=40, fua=-40, fla=25, bua=50, bla=105, dx=1)
    po["Run01b"] = P_(st, **r, fth=-26, fsh=-80, fft=30, bth=46, bsh=4, fua=50, fla=105, bua=-40, bla=25, lift=1,
                      dx=-2)
    po["Attack0"] = st
    po["Attack1"] = P_(st, lean=-3, fua=-35, fla=60, bua=-10)
    po["Attack2"] = P_(st, lean=6, fth=14, bth=-10, fua=88, fla=90, bua=-20, bla=-10)
    po["Attack3"] = P_(st, lean=2, fua=150, fla=165, bua=-15)
    po["Attack4"] = P_(st, lean=8, fth=16, bth=-12, fua=92, fla=95, bua=-22, bla=-12, dx=1)
    po["Attack5"] = P_(st, lean=4, fua=45, fla=70, bua=-12, dx=1)
    po["Confused0"] = st
    po["Confused1"] = P_(st, fua=40, fla=75, face="confused")
    po["Confused2"] = P_(st, fua=85, fla=95, face="confused", tilt=-4)
    po["Confused3"] = P_(st, fua=135, fla=215, face="confused", tilt=-8, dx=1)
    po["Confused4"] = P_(st, fua=150, fla=240, face="confused", tilt=-12, lean=-3, dx=1)
    po["Surprise0"] = st
    po["Surprise1"] = P_(st, fua=-35, fla=-40, bua=35, bla=40, face="surprised", lift=0)
    po["Surprise2"] = P_(st, fua=-85, fla=-95, bua=85, bla=95, face="surprised", lean=-4)
    po["Surprise3"] = P_(st, fua=-150, fla=-165, bua=80, bla=60, face="surprised", lean=-6, tilt=-6)
    po["Dead0"] = st
    po["Dead1"] = P_(st, rot=-14, lean=-6, tilt=-10, fth=20, fsh=10, bth=-6, bsh=-8, fua=40, fla=60, bua=-30,
                     bla=-10, face="x", dx=-1)
    po["Dead2"] = P_(st, rot=-55, lean=-4, tilt=-10, fth=28, fsh=10, bth=8, bsh=-6, fua=90, fla=110, bua=40,
                     bla=60, face="x", dx=6)
    po["Dead3"] = P_(st, rot=-90, lean=0, tilt=-12, fth=6, fsh=2, bth=-4, bsh=-4, fua=10, fla=6, bua=-12, bla=-4,
                     face="x", dx=9)
    sit = dict(lean=-4, tilt=4, fth=88, fsh=92, bth=84, bsh=88, fft=180, bft=180, fua=28, fla=8, bua=-28, bla=-8,
               face="x", dx=-6)
    po["Uncon0"] = P_(sit, qm=0)
    po["Uncon1"] = P_(sit, tilt=10, qm=1)
    po["Uncon2"] = P_(sit, tilt=-2, qm=2)
    po["becomeCursed01"] = P_(st, fua=-20, fla=-25, bua=20, bla=25, skin="purple", face="pain")
    po["becomeCursed02"] = P_(st, fua=-118, fla=-138, bua=118, bla=138, skin="magenta", face="pain", tilt=-8)
    po["becomeCursed03"] = P_(st, fua=-150, fla=-235, bua=150, bla=235, skin="cursed", face="angry", tilt=6,
                              lean=3)
    cr = dict(skin="cursed", face="angry")
    po["Cursed_Run00"] = P_(st, **cr)
    po["Cursed_Run01a"] = P_(st, **cr, lean=10, tilt=6, fth=40, fsh=10, bth=-26, bsh=-66, bft=40, fua=60, fla=95,
                             bua=40, bla=80, dx=-1)
    po["Cursed_Run01b"] = P_(st, **cr, lean=10, tilt=6, fth=-24, fsh=-76, fft=30, bth=42, bsh=4, fua=40, fla=80,
                             bua=60, bla=95, lift=1, dx=-2)
    po["Cursed_Attack01"] = P_(st, **cr, fua=40, fla=50, bua=-30, bla=-40)
    po["Cursed_Attack02"] = P_(st, **cr, fua=-92, fla=-100, bua=92, bla=100, lean=4)
    po["Cursed_Attack03"] = P_(st, **cr, fua=-150, fla=-170, bua=95, bla=110, lean=2, tilt=-6)
    po["Cursed_Attack04"] = P_(st, **cr, fua=-100, fla=-110, bua=100, bla=112, lean=6)
    po["Cursed_Attack05"] = P_(st, **cr, fua=-62, fla=-78, bua=52, bla=60, lean=3)
    po["Cursed_Dead00"] = P_(st, **cr)
    po["Cursed_Dead01"] = P_(st, **cr, melt=1, fua=40, fla=60, bua=-40, bla=-60)
    po["Cursed_Dead02"] = P_(st, **cr, melt=2, fua=70, fla=95, bua=-70, bla=-95)
    po["Cursed_Dead03"] = P_(st, **cr, melt=3)
    return po


GUARD_SKINS = {
    # body, legs, hat/hair, skin, outline-sep
    "normal": (P.GUARD_BLUE, P.GUARD_BLUE, P.SKIN),
    "purple": (P.PURPLE, P.PURPLE, [P.mix(a, b, 0.45) for a, b in zip(P.SKIN, P.PURPLE)]),
    "magenta": (P.MAGENTA, P.PURPLE, [P.mix(a, b, 0.5) for a, b in zip(P.SKIN, P.MAGENTA)]),
    "cursed": (P.CRIMSON, P.CRIMSON, P.CURSE_SKIN),
}


def draw_guard(pose, scale=1.0, snap=True):
    skin_name = pose.get("skin", "normal")
    cloth, legs, skin = GUARD_SKINS[skin_name]
    cursed = skin_name == "cursed"
    melt = pose.get("melt", 0)
    R = _scaled(GUARD_R, scale)
    if melt:
        k = (1.0, 0.72, 0.45, 0.0)[melt]
        for key in ("thigh", "shin", "torso"):
            R[key] *= max(k, 0.05)
    pt = Painter(sep="self")
    if melt == 3:
        return melt_blob(pt, pose)
    J = solve(R, pose, (AX + pose.get("dx", 0), AY - 30))
    lr = R["limb"]
    body = (cloth[1], cloth[2], cloth[3])
    bodyb = (cloth[0], cloth[1], cloth[2])
    if cursed:
        legc = (legs[0], legs[1], legs[2])
        legb = (P.INK, legs[0], legs[1])
    else:
        legc = (legs[0], legs[1], legs[2])
        legb = (P.INK, legs[0], legs[1])
    shoe = (P.INK, P.HAIR[0], P.HAIR[2]) if not cursed else (P.INK, P.CRIMSON[0], P.CRIMSON[1])
    hand = (skin[1], skin[2], skin[3])
    # back limbs
    pt.limb(J["bshd"], J["belb"], lr, bodyb)
    pt.limb(J["belb"], J["bhand"], lr * 0.95, bodyb)
    pt.c.paint(pt.c.m_ellipse(J["bhand"][0], J["bhand"][1], 1.3, 1.3), skin[1])
    pt.limb(J["bhip"], J["bknee"], lr * 1.15, legb)
    pt.limb(J["bknee"], J["bfoot"], lr * 1.05, legb)
    pt.limb(J["bfoot"], J["btoe"], lr * 1.0, shoe, sep=False)
    # torso (tunic) with belt
    pt.limb(J["hip"], J["neck"], R["hip_r"], body, r1=R["torso_r"])
    tl = pt.c.m_capsule(J["hip"][0], J["hip"][1], J["neck"][0], J["neck"][1], R["hip_r"], R["torso_r"])
    bx, by = J["hip"][0] + (J["neck"][0] - J["hip"][0]) * 0.22, J["hip"][1] + (J["neck"][1] - J["hip"][1]) * 0.22
    u, v = pt.local((bx, by), J["torso_ang"])
    belt = tl & (np.abs(v) < 0.75)
    pt.c.paint(belt, P.HAIR[1] if not cursed else P.CRIMSON[0])
    if not cursed and not melt:
        pt.c.paint(belt & (np.abs(u - 1.0) < 0.7), P.GOLD[3])  # buckle
    if cursed:  # ragged, glowing cracks in the tunic
        u2, v2 = pt.local(J["hip"], J["torso_ang"])
        crack = tl & (np.abs(u2 - 0.6 * np.sin(v2 * 1.3)) < 0.45) & (v2 < -3) & (v2 > -10)
        pt.c.paint(crack, P.CRIMSON[5])
    # front leg
    pt.limb(J["fhip"], J["fknee"], lr * 1.2, legc)
    pt.limb(J["fknee"], J["ffoot"], lr * 1.1, legc)
    pt.limb(J["ffoot"], J["ftoe"], lr * 1.0, shoe, sep=False)
    if melt:
        goo(pt, J, melt)
    guard_head(pt, J["head"], J["head_ang"], R, pose, skin, cloth, cursed)
    pt.limb(J["fshd"], J["felb"], lr * 1.05, body)
    pt.limb(J["felb"], J["fhand"], lr, body)
    pt.part(pt.c.m_ellipse(J["fhand"][0], J["fhand"][1], 1.45, 1.45), hand)
    if cursed:  # claws
        for off in (-30, 0, 30):
            a = math.radians(pose.get("fla", 0) + J["rot"] + off)
            pt.c.px(J["fhand"][0] + math.sin(a) * 2.0, J["fhand"][1] + math.cos(a) * 2.0, P.EMBER[0])
    c = finish(pt.c, pose, ground=snap)
    if "qm" in pose:
        question_marks(c, J, pose["qm"], c.snap_dy)
    return c


def guard_head(pt, c, ang, R, pose, skin, cloth, cursed):
    rx, ry = R["hrx"], R["hry"]
    u, v = pt.local(c, ang)
    head = (u / rx) ** 2 + (v / ry) ** 2 <= 1.0
    # neck
    pt.c.paint(pt.c.m_capsule(c[0], c[1], c[0] - math.sin(math.radians(ang)) * ry,
                              c[1] + math.cos(math.radians(ang)) * ry, 1.6) & ~head, skin[1])
    pt.part(head, (skin[0], skin[2], None))
    band(pt.c, head, sphere_levels(u, v, rx, ry, (0.35, -0.6, 0.72)), skin[:5], [0.12, 0.35, 0.6, 0.86])
    face = pose.get("face", "neutral")
    hair = P.HAIR if not cursed else [P.CRIMSON[0], P.CRIMSON[1], P.CRIMSON[2]]
    # hair at the back of the head
    pt.c.paint(head & (u < -3.4) & (v > -4.0) & (v < 1.2 - 0.4 * (u + 3.4)), hair[1])
    # ear
    pt.c.paint((np.abs(u + 1.6) < 0.8) & (np.abs(v - 0.3) < 1.1), skin[1])
    if not cursed:
        # blue cap with a brim and a little bobble on top
        capm = (((u + 0.6) / (rx + 1.2)) ** 2 + ((v + 1.0) / (ry + 0.8)) ** 2 <= 1.0) & (v < -3.0 + 0.1 * u)
        bob = (((u + 1.0) / 1.4) ** 2 + ((v + ry + 1.4) / 1.2) ** 2) <= 1.0
        pt.part(capm | bob, (cloth[0], cloth[2], cloth[3]), sep=False)
        brim = (np.abs(v - (-2.6 + 0.1 * u)) < 0.6) & (u > 1.0) & (u < rx + 2.2)
        pt.c.paint(brim, cloth[0])
        pt.c.paint(brim & (np.abs(u - 2.5) < 0.6), P.GOLD[3])  # badge
    else:
        # spiky crimson hair and two small horns
        spikes = head & (v < -3.2 + 0.9 * np.abs(np.sin(u * 1.3)))
        pt.c.paint(spikes, hair[1])
        for hu in (-2.6, 2.6):
            horn = pt.c.m_poly(_local_poly(c, ang, [(hu - 1.1, -ry + 1.6), (hu + 1.1, -ry + 1.6),
                                                    (hu + np.sign(hu) * 1.9, -ry - 1.4)]))
            pt.part(horn, (P.STONE[1], P.STONE[4], P.STONE[6]), sep=False)
    # face features (facing right / +u)
    e1, e2, ev = 2.0, 4.9, -0.4

    def at(uu, vv, w=0.55, h=0.55):
        return (np.abs(u - uu) < w) & (np.abs(v - vv) < h)

    dark = P.INK
    if face in ("neutral", "confused", "surprised", "pain"):
        tall = 1.3 if face == "surprised" else 0.95
        pt.c.paint(at(e1, ev, 0.5, tall) | at(e2, ev, 0.5, tall), dark)
    if face == "x" or face == "pain":
        for e in (e1, e2):
            m = (np.abs(np.abs(u - e) - np.abs(v - ev)) < 0.5) & (np.abs(u - e) < 1.3) & (np.abs(v - ev) < 1.3)
            pt.c.paint(m, dark)
    if face == "angry":
        pt.c.paint(at(e1, ev, 0.55, 0.5) | at(e2, ev, 0.55, 0.5), P.EMBER[0])
        pt.c.paint(at(e2 + 0.1, ev, 0.3, 0.3), P.EMBER[1])
        brow = (np.abs(v - (ev - 1.6 + 0.35 * (u - e1))) < 0.5) & (u > e1 - 1.2) & (u < e2 + 1.0)
        pt.c.paint(brow & ~at(e1, ev, 0.55, 0.5) & ~at(e2, ev, 0.55, 0.5), hair[0])
    if face == "confused":
        pt.c.paint((np.abs(v - (ev - 2.0)) < 0.45) & (np.abs(u - e2) < 1.0), hair[0])
    # moustache
    mu = (np.abs(v - (2.2 + 0.3 * np.abs(u - 3.6))) < 0.8) & (u > 0.8) & (u < 6.6)
    pt.c.paint(mu & head, hair[0] if not cursed else P.INK)
    # mouth
    if face == "surprised":
        pt.c.paint(at(3.8, 4.4, 0.7, 0.9), dark)
    elif face in ("angry", "pain"):
        frown = (np.abs(v - (4.6 - 0.35 * (2.5 - np.abs(u - 3.2)))) < 0.45) & (np.abs(u - 3.2) < 1.6)
        pt.c.paint(frown & head, dark)
    elif face != "x":
        pt.c.paint((np.abs(v - 4.3) < 0.45) & (u > 2.6) & (u < 5.0) & head, skin[0])


def _local_poly(c, ang, pts):
    t = math.radians(ang)
    out = []
    for uu, vv in pts:
        out.append((c[0] + uu * math.cos(t) - vv * math.sin(t), c[1] + uu * math.sin(t) + vv * math.cos(t)))
    return out


def goo(pt, J, melt):
    """A puddle of crimson ooze under a melting cursed guard."""
    gx = AX + 0.0
    gy = max(J["bfoot"][1], J["ffoot"][1]) + 1.0
    rx = (5, 8, 11)[melt - 1] if melt < 3 else 12
    m = pt.c.m_ellipse(gx, gy, rx, 1.8 + melt * 0.4)
    pt.part(m, (P.CRIMSON[1], P.CRIMSON[2], P.CRIMSON[3]), sep=False)


def melt_blob(pt, pose):
    gx, gy = AX, AY - 2
    m = pt.c.m_ellipse(gx, gy, 12, 3.2) | pt.c.m_ellipse(gx - 1, gy - 3.5, 7, 4.5) | pt.c.m_ellipse(gx + 1,
                                                                                                     gy - 7, 3.6, 3)
    pt.part(m, (P.CRIMSON[1], P.CRIMSON[2], P.CRIMSON[3]), sep=False)
    # glossy highlight, fading ember eyes, bubbles
    pt.c.paint(pt.c.m_ellipse(gx - 3, gy - 6, 1.4, 0.8), P.CRIMSON[4])
    for ex in (gx + 1, gx + 4):
        pt.c.px(ex, gy - 4, P.EMBER[0])
    for bx, by, r in ((gx - 9, gy - 5, 1.0), (gx + 8, gy - 7, 0.8), (gx + 3, gy - 12, 0.7)):
        pt.c.paint(pt.c.m_ellipse(bx, by, r + 0.5, r + 0.5) & ~pt.c.m_ellipse(bx, by, r - 0.3, r - 0.3),
                   P.CRIMSON[3])
    return finish(pt.c, pose)


def question_marks(c, J, phase, dy=0):
    hx, hy = J["head"]
    hy += dy
    spots = [((-8, -17), (2, -19)), ((-7, -18), (3, -17)), ((-9, -16), (1, -18))][phase]
    for (ox, oy) in spots:
        glyph(c, GLYPH_Q, int(round(hx + ox)), int(round(hy + oy)), P.WHITE)


# --------------------------------------------------------- mimic smoke cloud
def draw_mimic(i):
    c = Canvas(CW, CH)
    rnd = np.random.default_rng(40 + i)
    cx = AX
    if i == 0:
        puffs = [(-10, -30, 2.2), (6, -40, 1.8), (-14, -12, 2.0), (12, -14, 1.6), (2, -22, 1.2)]
        alpha = 150
    elif i == 1:
        puffs = [(-9, -32, 4.0), (8, -40, 3.4), (-11, -14, 5.0), (9, -12, 3.8), (2, -24, 2.4)]
        alpha = 185
    elif i == 2:
        puffs = [(-4, -40, 5.0), (4, -38, 4.5), (-8, -28, 5.0), (6, -28, 3.6), (-6, -16, 6.0), (3, -10, 5.5),
                 (0, -22, 4.0)]
        alpha = 215
    else:
        puffs = [(0, -42, 6.0), (-3, -34, 6.5), (3, -27, 6.5), (-2, -19, 7.0), (1, -10, 7.5), (-3, -4, 6.5),
                 (3, -5, 6.0)]
        alpha = 255
    m = np.zeros((CH, CW), bool)
    light = np.zeros((CH, CW), np.float32)
    yx = np.mgrid[0:CH, 0:CW].astype(np.float32) + 0.5
    for (px, py, r) in puffs:
        for k in range(5 if r > 3 else 3):  # each puff is a bumpy cluster of circles
            a = rnd.uniform(0, 2 * math.pi)
            d = r * 0.45 * (k > 0)
            bx, by, br = cx + px + math.cos(a) * d, AY + py + math.sin(a) * d, r * (0.75 if k else 1.0)
            dist = np.sqrt((yx[1] - bx) ** 2 + (yx[0] - by) ** 2)
            inside = dist <= br
            m |= inside
            li = np.clip(1 - np.sqrt((yx[1] - (bx - br * 0.35)) ** 2 + (yx[0] - (by - br * 0.4)) ** 2) / (br * 1.3),
                         0, 1)
            light = np.where(inside, np.maximum(light, li), light)
    ramp = [P.GOLD[1], P.GOLD[2], P.GOLD[3], P.GOLD[4], P.GOLD[5]]
    band(c, m, light, ramp, [0.12, 0.35, 0.6, 0.85])
    c.outline(P.GOLD[0])
    c.a[..., 3] = np.where(c.a[..., 3] > 0, alpha, 0).astype(np.uint8)
    return c


# ------------------------------------------------------------------- export
PLAYER_DIR = "Finals/Player_ArtAssets/Player_Imports/"
GUARD_DIR = "Finals/Guard_ArtAssets/Guard_Imports/"

# Where the original art stood on each canvas size: (centre-x of the idle
# silhouette, ground line y).  Measured from the 2019 PNGs.
PLAYER_ANCHOR = {(297, 354): (154.5, 318), (600, 400): (372.5, 364)}
GUARD_ANCHOR = {(335, 336): (162.0, 309), (463, 336): (338.0, 309)}

# canonical frame -> files that show it  (size, filename)
PLAYER_FILES = {
    # name: list of filenames
}


def _player_files():
    small, big = (297, 354), (600, 400)
    out = {}

    def add(name, fn, size):
        out.setdefault(name, []).append((fn, size))

    for i in range(3):
        add(f"Idle0{i}", f"Player_Idle0{i}.png", small)
    for anim, n in (("Attack_Club", 5), ("Attack_Knife", 3), ("Crouch", 3), ("Death", 4), ("Jump", 3),
                    ("Swipe", 3)):
        for i in range(n):
            add(f"{anim}{i}", f"Player_{anim}{i}.png", small)
            add(f"{anim}{i}", f"Player_{anim}0{i}.png", big)
    for anim, frames in (("Walk", ["01a", "01b", "02a", "02b"]), ("Run", ["01a", "01b"]),
                         ("CrouchWalk", ["01a", "01b", "02a", "02b"])):
        add(f"{anim}0", f"Player_{anim}0.png", small)
        add(f"{anim}0", f"Player_{anim}00.png", big)
        for f in frames:
            add(f"{anim}{f}", f"Player_{anim}{f} 1.png", small)
            add(f"{anim}{f}", f"Player_{anim}{f}.png", big)
    for i in range(3):
        add(f"Crawl0{i}", f"Player_Crawl0{i}.png", small)
    return out


def _guard_files():
    small, big = (335, 336), (463, 336)
    out = {}

    def add(name, fn, size):
        out.setdefault(name, []).append((fn, size))

    for i in range(3):
        add(f"Idle0{i}", f"Guard_Idle0{i}.png", small)
    for anim, n in (("Attack", 6), ("Confused", 5), ("Dead", 4), ("Surprise", 4), ("Uncon", 3)):
        for i in range(n):
            add(f"{anim}{i}", f"Guard_{anim}{i}.png", small)
            add(f"{anim}{i}", f"Guard_{anim}0{i}.png", big)
    for anim, frames in (("Walk", ["01a", "01b", "02a", "02b"]), ("Run", ["01a", "01b"])):
        add(f"{anim}0", f"Guard_{anim}0.png", small)
        add(f"{anim}0", f"Guard_{anim}00.png", big)
        for f in frames:
            add(f"{anim}{f}", f"Guard_{anim}{f} 1.png", small)
            add(f"{anim}{f}", f"Guard_{anim}{f}.png", big)
    for i in (1, 2, 3):
        add(f"becomeCursed0{i}", f"Guard_becomeCursed0{i}.png", small)
    for f in ("00", "01a", "01b"):
        add(f"Cursed_Run{f}", f"Guard_Cursed_Run{f}.png", small)
    for i in range(1, 6):
        add(f"Cursed_Attack0{i}", f"Guard_Cursed_Attack0{i}.png", small)
    for i in range(4):
        add(f"Cursed_Dead0{i}", f"Guard_Cursed_Dead0{i}.png", small)
    return out


def _bbox_cx(c):
    op = c.opaque(8)
    xs = np.nonzero(op.any(0))[0]
    return (xs.min() + xs.max() + 1) / 2.0


def render_set(poses, draw, files, anchors, folder):
    written = []
    ref = draw(poses["Idle00"])
    cx_ref = _bbox_cx(ref)  # align the idle silhouette centre with the original
    for name, targets in files.items():
        c = draw(poses[name])
        if poses[name].get("rot"):  # fallen bodies: keep them centred on the idle silhouette
            dx = int(round(cx_ref - _bbox_cx(c)))
            c.a = np.roll(c.a, dx, axis=1)
        im = c.to_image()
        for fn, size in targets:
            ax, gy = anchors[size]
            out = place(im, size, S, anchor_low=(cx_ref, AY), anchor_out=(ax, gy))
            written.append(save(out, folder + fn))
    return written


def build():
    written = []
    written += render_set(player_poses(), draw_player, _player_files(), PLAYER_ANCHOR, PLAYER_DIR)
    written += render_set(guard_poses(), draw_guard, _guard_files(), GUARD_ANCHOR, GUARD_DIR)
    for i in range(4):
        im = draw_mimic(i).to_image()
        out = place(im, (297, 354), S, anchor_low=(AX, AY), anchor_out=PLAYER_ANCHOR[(297, 354)])
        written.append(save(out, PLAYER_DIR + f"Mimic_Anim0{i}.png"))
    return written
