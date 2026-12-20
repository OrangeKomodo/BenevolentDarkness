"""Render every Benevolent Darkness sound effect and music track.

Usage (from the repo root):
    ../.venv-assetgen/bin/python Tools/AssetGen/audio/generate.py            # everything
    ../.venv-assetgen/bin/python Tools/AssetGen/audio/generate.py --only Alarm "Level 3"
    ../.venv-assetgen/bin/python Tools/AssetGen/audio/generate.py --out /tmp/preview

Overwrites the .wav files in place; never touches the .meta files (Unity GUIDs).
"""
import argparse
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import dsp  # noqa: E402
import music  # noqa: E402
import sfx  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
CLIPS = os.path.join(ROOT, "Assets", "Audio", "Clips")

SFX_PEAK_DB = -3.0
MUSIC_RMS_DB = -22.0
MUSIC_CEIL_DB = -1.0


def finish_sfx(x, dur, loops):
    if loops:  # loop-safe processing only: circular DC removal and linear gain
        x = dsp.circ_highpass(dsp.as_stereo(x), 25.0)
        return dsp.normalise_peak(x, SFX_PEAK_DB)
    n = dsp.ns(dur)
    if len(x) < n:
        x = np.concatenate([x, np.zeros((n - len(x),) + x.shape[1:])])
    x = dsp.remove_dc(x[:n])
    x = dsp.fade(x, 0.0005, min(0.03, dur * 0.15))
    return dsp.normalise_peak(x, SFX_PEAK_DB)


def finish_music(x):
    x = dsp.circ_highpass(x, 28.0)
    x = x * (dsp.db(MUSIC_RMS_DB) / dsp.rms(x))
    x = dsp.soft_limit(x, dsp.db(MUSIC_CEIL_DB), 0.75)
    return x - x.mean(axis=0)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=CLIPS, help="output root (default: Assets/Audio/Clips)")
    ap.add_argument("--only", nargs="*", help="substrings of clip paths to render")
    args = ap.parse_args()

    jobs = [(p, "sfx", spec) for p, spec in sfx.SFX.items()] + [(p, "music", spec) for p, spec in music.TRACKS.items()]
    if args.only:
        jobs = [j for j in jobs if any(s.lower() in j[0].lower() for s in args.only)]
    for path, kind, spec in jobs:
        t0 = time.time()
        if kind == "sfx":
            fn, dur, loops = spec
            x = finish_sfx(fn(), dur, loops)
        else:
            x = finish_music(spec())
        dst = os.path.join(args.out, path)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        dsp.write_wav(dst, x, seed=len(path))
        ch = 1 if x.ndim == 1 else x.shape[1]
        print(f"{path:36s} {len(x) / dsp.SR:7.3f}s {ch}ch  peak {20 * np.log10(dsp.peak(x)):6.1f} dBFS"
              f"  rms {20 * np.log10(dsp.rms(x)):6.1f} dBFS  ({time.time() - t0:.1f}s)")


if __name__ == "__main__":
    main()
