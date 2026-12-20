#!/usr/bin/env python3
"""Bake level collider geometry into bdart/level_geometry.json.

The level background art must line up with the colliders that were authored
against the original 2019 backgrounds in Assets/Prefabs/Levels/Level N.prefab.
This script reads every BoxCollider2D / PolygonCollider2D / EdgeCollider2D and
every nested prefab instance (Light Area, Door, ...) in a level prefab, resolves
the transform hierarchy, and converts the shapes into the background sprite's
pixel space (origin top-left, y down; sprite pivot centre, 100 px per unit).

The result is checked in so art generation never depends on the prefabs; rerun
this only if the level layout changes:   python extract_level_geometry.py
It also (re)writes the small reference colour maps in bdart/reference/.
"""
import glob
import json
import math
import os
import re

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))

LEVELS = {
    "L1": ("Assets/Prefabs/Levels/Level 1.prefab", (3506, 2675)),
    "L2": ("Assets/Prefabs/Levels/Level 2.prefab", (5422, 2834)),
    "L3": ("Assets/Prefabs/Levels/Level 3.prefab", (10612, 5576)),
}


def _vec(s):
    return {k: float(v) for k, v in re.findall(r"(\w+): ([-\d.e]+)", s)}


def _guid_names():
    d = {}
    for p in glob.glob(os.path.join(REPO, "Assets", "**", "*.prefab.meta"), recursive=True):
        m = re.search(r"^guid: (\w+)", open(p, errors="ignore").read(), re.M)
        if m:
            d[m.group(1)] = os.path.basename(p)[: -len(".prefab.meta")]
    return d


def extract(prefab, size):
    txt = open(os.path.join(REPO, prefab)).read()
    parts = re.split(r"^--- !u!(\d+) &(\d+)(?: stripped)?\n", txt, flags=re.M)
    objs = {parts[i + 1]: (int(parts[i]), parts[i + 2]) for i in range(1, len(parts), 3)}
    names = {f: (re.search(r"m_Name: (.*)", b).group(1).strip()) for f, (t, b) in objs.items() if t == 1}
    tr = {}
    for f, (t, b) in objs.items():
        if t == 4 and "m_LocalPosition" in b:
            q = _vec(re.search(r"m_LocalRotation: ({[^}]*})", b).group(1))
            tr[f] = dict(p=_vec(re.search(r"m_LocalPosition: ({[^}]*})", b).group(1)),
                         s=_vec(re.search(r"m_LocalScale: ({[^}]*})", b).group(1)),
                         r=2 * math.atan2(q.get("z", 0), q.get("w", 1)),
                         father=re.search(r"m_Father: {fileID: (\d+)", b).group(1),
                         go=re.search(r"m_GameObject: {fileID: (\d+)", b).group(1))

    def world(f):
        if f not in tr:
            return np.eye(3)
        t = tr[f]
        c, s = math.cos(t["r"]), math.sin(t["r"])
        L = np.array([[c * t["s"]["x"], -s * t["s"]["y"], t["p"]["x"]],
                      [s * t["s"]["x"], c * t["s"]["y"], t["p"]["y"]], [0, 0, 1]])
        return world(t["father"]) @ L

    bg = [f for f, t in tr.items() if names.get(t["go"]) == "Background"][0]
    inv = np.linalg.inv(world(bg))
    W, H = size

    def px(M, x, y):
        lx, ly, _ = inv @ M @ np.array([x, y, 1.0])
        return [round(lx * 100 + W / 2, 1), round(H / 2 - ly * 100, 1)]

    go2tr = {t["go"]: f for f, t in tr.items()}
    shapes = []
    for f, (t, b) in objs.items():
        if t not in (60, 61, 68) or "m_GameObject" not in b:
            continue
        go = re.search(r"m_GameObject: {fileID: (\d+)", b).group(1)
        if go not in go2tr or names.get(go) == "Background":
            continue
        M = world(go2tr[go])
        off = _vec(re.search(r"m_Offset: ({[^}]*})", b).group(1))
        if t == 61:
            sz = _vec(re.search(r"m_Size: ({[^}]*})", b).group(1))
            hx, hy = sz["x"] / 2, sz["y"] / 2
            pts = [(-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy)]
        else:
            seg = b[b.index("m_Points" if t == 68 else "m_Paths"):]
            pts = [(float(x), float(y)) for x, y in re.findall(r"- {x: ([-\d.e]+), y: ([-\d.e]+)}", seg)]
        shapes.append(dict(name=names.get(go, ""), trigger="m_IsTrigger: 1" in b,
                           pts=[px(M, x + off["x"], y + off["y"]) for x, y in pts]))
    gn = _guid_names()
    insts = []
    for f, (t, b) in objs.items():
        if t != 1001:
            continue
        parent = re.search(r"m_TransformParent: {fileID: (\d+)", b).group(1)
        pos = []
        for ax in "xy":
            m = re.search(r"propertyPath: m_LocalPosition\.%s\n\s+value: ([-\d.e]+)" % ax, b)
            pos.append(float(m.group(1)) if m else 0.0)
        nm = re.search(r"propertyPath: m_Name\n\s+value: (.*)", b)
        src = re.search(r"m_SourcePrefab: {fileID: \d+, guid: (\w+)", b).group(1)
        insts.append(dict(name=nm.group(1).strip() if nm else "", prefab=gn.get(src, src),
                          pos=px(world(parent), pos[0], pos[1])))
    shapes.sort(key=lambda s: s["name"])
    insts.sort(key=lambda s: (s["prefab"], s["name"], s["pos"]))
    return dict(size=list(size), shapes=shapes, instances=insts)


def main():
    out = {k: extract(p, s) for k, (p, s) in LEVELS.items()}
    path = os.path.join(HERE, "bdart", "level_geometry.json")
    with open(path, "w") as fh:
        json.dump(out, fh, indent=0)
    print("wrote", path, {k: len(v["shapes"]) for k, v in out.items()})




# --------------------------------------------------------------------------
# Reference colour maps.  The 2019 backgrounds were drawn at low resolution and
# block-upscaled (11 px blocks for Level 1, 12 px for Levels 2/3).  We keep one
# sample per block of the ORIGINAL art (pinned commit) as a small reference
# image; levels.py uses it only for low-frequency information: the coloured
# light washes and where moss / hedges / sky were.
ORIGINAL_COMMIT = "f8581e2"
REFS = {
    "Level1": ("Assets/Assets/Finals/Levels/Level 1/Level1_Background.png", 11, 1),
    "Level2": ("Assets/Assets/Finals/Levels/Level 2/Level2_Background.png", 12, 1),
    "Level3": ("Assets/Assets/Finals/Levels/Level 3/Level3_Background_REDO.png", 12, 2),
}


def extract_references():
    import io
    import subprocess
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = None
    os.makedirs(os.path.join(HERE, "bdart", "reference"), exist_ok=True)
    for name, (path, block, step) in REFS.items():
        data = subprocess.run(["git", "show", f"{ORIGINAL_COMMIT}:{path}"], cwd=REPO,
                              capture_output=True, check=True).stdout
        a = np.array(Image.open(io.BytesIO(data)).convert("RGB"))
        ys = np.arange(block // 2 - 1, a.shape[0], block * step)
        xs = np.arange(block // 2 - 1, a.shape[1], block * step)
        out = os.path.join(HERE, "bdart", "reference", name + ".png")
        Image.fromarray(a[ys][:, xs]).save(out, optimize=True)
        print("wrote", out, (len(xs), len(ys)))


if __name__ == "__main__":
    main()
    extract_references()
