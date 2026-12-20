#!/usr/bin/env python3
"""Regenerate Benevolent Darkness art in place.

    python generate.py                 # everything
    python generate.py characters      # one or more groups
    python generate.py --list          # show groups

Groups: characters, icons, ui, levels.  Every PNG is overwritten at its existing
path and size; .meta files are never touched, so Unity GUID references stay valid.
"""
import importlib
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

GROUPS = ["characters", "icons", "ui", "levels"]


def main(argv):
    if "--list" in argv:
        print("\n".join(GROUPS))
        return 0
    groups = [a for a in argv if not a.startswith("-")] or GROUPS
    for g in groups:
        if g not in GROUPS:
            print(f"unknown group {g!r}; choose from {GROUPS}")
            return 2
    for g in groups:
        t = time.time()
        mod = importlib.import_module(f"bdart.{g}")
        written = mod.build()
        print(f"[{g}] wrote {len(written)} files in {time.time() - t:.1f}s")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
