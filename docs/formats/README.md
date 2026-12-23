# Formats of the game's data

Each kind of data has a **codec**: a directory in `tools/formats/` that turns it into files a person can edit, and turns these files back into
the bytes of the ROM. The build uses the files; without a change it gives the original.

| Codec | Files in `assets/` | Page |
|---|---|---|
| `script` | event scripts as text, one file for each map | [script.md](script.md), language: [../script.md](../script.md) |
| `text` | all texts and the two fonts | [text.md](text.md) |
| `stats` | the numbers of the fights as text: kinds, weapons, armour, items, levels, formulas, missiles | [stats.md](stats.md) |
| `tables` | prices and other tables of numbers as text | [tables.md](tables.md) |
| `sound` | songs and effects as text, samples as WAV, driver as source | [sound.md](sound.md) |
| `animation` | animation scripts of everything on the map as text, one file for each bank | [animation.md](animation.md) |
| `effects` | effects of formulas, helpers, items and spells as text | [effects.md](effects.md) |
| `frames` | the frames of the animations: sprite pictures put together, as text | [anims.md](anims.md) |
| `gfx` | tiles, sprite pictures, windows, single screens as PNG; palettes as text | [graphics.md](graphics.md) |
| `maps` | the maps, for the map editor Tiled, with pictures of the whole maps | [maps.md](maps.md) |

The packings that several of them share: [packing.md](packing.md).

```
python tools/formats/<codec>/cli.py extract     ROM -> assets/<codec>/
python tools/formats/<codec>/cli.py build       assets/<codec>/ -> build/<codec>/assets/<codec>/*.bin
python tools/formats/<codec>/cli.py verify      both, in a fresh directory, and the comparison with the ROM
python tools/build.py --build-dir build/x --strict-assets      the ROM from the files alone; an error if one is missing
python tools/build.py --build-dir build/x --mod                the ROM from changed files
```

## A new codec

`tools/formats/plugin.py` finds every directory in `tools/formats/` that has a `cli.py`; there is no list to change.

| File | |
|---|---|
| `tools/formats/<codec>/cli.py` | `extract` and `build` as above, with `--rom`, `--assets`, `--build-dir` |
| `tools/formats/<codec>/hooks.py` | optional: any of the functions below |
| `db/assets/<codec>.txt` | the ranges of the ROM it covers, each with the file that is built for it |

| In `hooks.py` | |
|---|---|
| `pointer_fields(rom)` | every address inside the ranges, so that data may move |
| `edited_fields(address, data, tree)` | the same for a range whose files were changed |
| `text_labels(rom, tree)` | the places inside the ranges that others point to |
| `install()` | called once when the tools start, for example to add a form of pointer |
| `padding` | byte that may follow a file which is shorter than its range |
| `whole` | `True`: each range is one object and never shares its end |

- `--assets` must follow the environment variable `EVERMORE_ASSETS` (the directory above that of the codec). `build.py --assets` and `--mod`
  set it; a codec that ignores it builds from the unchanged files.
- Modules of a codec need names that no other codec has (`scriptlang.py`, not `lang.py`): the hooks of all codecs are loaded into one
  process.
- The files in `assets/` hold the game's content and are not tracked. `db/` and `docs/` hold none.
