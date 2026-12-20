# Art generator

Regenerates every sprite under `Assets/Assets/Finals/` (plus the two `Temps/`
placeholders that prefabs still use: `ExtremeForceIcon.png` and `WoodenDoor.png`)
as clean pixel art. Each PNG is written over the old one at the same path and
pixel size. The `.meta` files are never touched, so scene, prefab and animation
references (by GUID), pivots and import settings stay as they are.

## Run

```sh
cd Tools/AssetGen/art
python3 -m venv ../../../../.venv-assetgen          # once; any venv outside Assets/ works
../../../../.venv-assetgen/bin/pip install Pillow numpy
../../../../.venv-assetgen/bin/python generate.py              # everything
../../../../.venv-assetgen/bin/python generate.py characters   # or: icons, ui, levels
```

The output is deterministic: every random choice comes from a seeded RNG.

## Layout

| file | what it draws |
|---|---|
| `bdart/palette.py` | the shared colour ramps (shadow, hood, guard blue, crimson, stone, moss, wood, gold, lights...) |
| `bdart/canvas.py` | low-res numpy canvas, shape masks, outlines, nearest-neighbour export at the exact original size |
| `bdart/rig.py` | the 2D skeleton (joint angles to limbs), shading, ground snapping |
| `bdart/characters.py` | all player and guard frames: one pose table per character, rendered through the rig |
| `bdart/icons.py` | spell icons and markers, mission items, action icons, sentry |
| `bdart/ui.py` | buttons, cursor, title and game logos, menu and mission backgrounds |
| `bdart/levels.py` | level backgrounds, traced from the original images so floors and stairs keep their positions |

Art is drawn at a low resolution and scaled up by an integer factor: 6 for
characters and world props, 5 for icons, and larger for the big backgrounds.

To tweak an animation, edit its pose in `player_poses()` or `guard_poses()`.
Angles are in degrees: 0 points down, +90 points forward. Then rerun
`generate.py characters`. Duplicate frames (for example `Player_Walk01a.png`
and `Player_Walk01a 1.png`) share one pose, so they always match.

`bdart/levels.py` reads the collider geometry from `bdart/level_geometry.json` and
the colour and light layout from `bdart/reference/Level*.png`. Both were baked
from the level prefabs and the 2019 backgrounds by `extract_level_geometry.py`.
Rerun that script only if the level colliders move.
