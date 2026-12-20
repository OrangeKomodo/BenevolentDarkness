"""Check the generated clips and compare them with the originals in git (HEAD by default).

Usage (from the repo root):
    ../.venv-assetgen/bin/python Tools/AssetGen/audio/verify.py [--ref HEAD]
"""
import argparse
import os
import subprocess
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from dsp import read_wav  # noqa: E402
from generate import CLIPS, ROOT  # noqa: E402
import music  # noqa: E402
import sfx  # noqa: E402

LOOPING = {p for p, (_, _, loops) in sfx.SFX.items() if loops} | set(music.TRACKS)


def stats(x, sr):
    pk = np.abs(x).max()
    return len(x) / sr, 20 * np.log10(max(pk, 1e-9)), 20 * np.log10(max(np.sqrt(np.mean(x ** 2)), 1e-9))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ref", default="HEAD", help="git revision holding the original clips")
    args = ap.parse_args()
    ok = True
    print("| clip | loop | orig s | new s | orig pk/rms dB | new pk/rms dB | ch | seam/p99 |")
    print("|---|---|---|---|---|---|---|---|")
    for rel in list(sfx.SFX) + list(music.TRACKS):
        path = os.path.join(CLIPS, rel)
        with open(path, "rb") as fh:
            info, x = read_wav(fh.read())
        problems = []
        if info["format"] != 1 or info["bits"] != 16 or info["rate"] != 44100:
            problems.append(f"format {info}")
        dur, pk, rm = stats(x, info["rate"])
        if pk >= 0.0:
            problems.append("clipping")
        dc = np.abs(x.mean(axis=0)).max()
        if dc > 1e-3:
            problems.append(f"DC {dc:.4f}")
        seam = ""
        if rel in LOOPING:
            jump = np.abs(x[0] - x[-1]).max()
            p99 = np.percentile(np.abs(np.diff(x, axis=0)), 99)
            seam = f"{jump / p99:.2f}"
            if jump > p99:
                problems.append(f"loop seam jump {jump:.4f} > p99 step {p99:.4f}")
        if not os.path.exists(path + ".meta"):
            problems.append("missing .meta")
        try:
            git_path = os.path.relpath(path, ROOT).replace(os.sep, "/")
            orig = subprocess.run(["git", "-C", ROOT, "show", f"{args.ref}:{git_path}"],
                                  capture_output=True, check=True).stdout
            oi, ox = read_wav(orig)
            od, opk, orm = stats(ox, oi["rate"])
            o = (f"{od:.2f}", f"{opk:.1f}/{orm:.1f}")
        except Exception:  # noqa: BLE001 - original not in git
            o = ("-", "-")
        ok &= not problems
        print(f"| {rel} | {'yes' if rel in LOOPING else ''} | {o[0]} | {dur:.2f} | {o[1]} | {pk:.1f}/{rm:.1f} | "
              f"{info['channels']} | {seam} |" + (f" **{'; '.join(problems)}**" if problems else ""))
    print("\nALL OK" if ok else "\nPROBLEMS FOUND")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
