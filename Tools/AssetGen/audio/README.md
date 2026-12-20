# Audio generator

Synthesises every sound effect and music track under `Assets/Audio/Clips/` and
overwrites the `.wav` files in place. It never touches the `.meta` files, so
prefabs and scenes keep their references (they link clips by the GUID in the meta).

Output is 44.1 kHz 16-bit PCM. SFX peak at -3 dBFS. Music is normalised to
-22 dBFS RMS with a soft limiter at -1 dBFS. All randomness is seeded, so
running it twice gives byte-identical files.

## Run

```sh
# one-time: venv OUTSIDE Assets/ (Unity would try to import it)
python3 -m venv ../.venv-assetgen
../.venv-assetgen/bin/pip install numpy scipy

# from the repo root
../.venv-assetgen/bin/python Tools/AssetGen/audio/generate.py              # everything (~1.5 min)
../.venv-assetgen/bin/python Tools/AssetGen/audio/generate.py --only Stasis "Level 3"
../.venv-assetgen/bin/python Tools/AssetGen/audio/generate.py --out /tmp/preview   # don't overwrite
../.venv-assetgen/bin/python Tools/AssetGen/audio/verify.py                # checks + table vs git HEAD
```

## Layout

- `dsp.py`: oscillators, envelopes, filters, reverb/delay, loop-safe (circular) processing, WAV I/O.
- `instruments.py`: voices (pluck, FM bell, pad, drone, choir, flute, bass, strings, brass) and percussion.
- `sfx.py`: one recipe per sound effect, plus the `SFX` table (path, duration, loops).
- `music.py`: the four tracks, which share one leitmotif (`MOTIF`/`ANSWER`), plus the `TRACKS` table.
- `verify.py`: checks format, clipping, DC offset, loop seams and the `.meta` files.

Looping clips (Alarm and all the music) are rendered into circular buffers.
Notes, reverb tails and echoes that run past the end wrap round to the start,
so the loop point has no click.
