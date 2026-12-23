# Maps

127 maps. What the game does with them is in [../scene.md](../scene.md); the record in the ROM is described there too, under "One map". This page is about the files.

```
python tools/formats/maps/cli.py extract | build
python tools/formats/maps/cli.py views 3B     # paints the pictures of map $3B again from the edited files; without a number all of them
python tools/formats/maps/cli.py verify       # 127 maps in 40 ranges, 567906 bytes: all as in the ROM
python tools/formats/maps/cli.py stats        # the table below
```

| | all maps | most in a map |
|---|---|---|
| cells | 390,584 | 13,250 (map $4B) |
| blocks | 75,203 | 2,131 (map $37) |
| bytes for cells and blocks in memory | | 32,680 (map $65) |
| tiles, animated ones included | 18,523 | 255 (map $08), possible 256 |
| animated tiles | 1,020 | 42 (map $18) |
| palettes | 960 | 14 (map $0D) |
| colour cycles | 136 | 8 (map $53) |
| step triggers | 1,205 | 65 (map $59) |
| action triggers | 1,065 | 58 (map $0A) |
| moving parts | 1,748 | 72 (map $71), possible 80 |
| states of moving parts | 2,836 | 176 (map $4A) |
| blocks that can be cut | 168 | 72 (map $38) |

## Files in `assets/maps/`

| File | |
|---|---|
| `map_3B/map.txt` | origin, screen registers, scrolling, palettes, colour cycles, list of tiles, animated tiles, blocks that can be cut |
| `map_3B/map.tmx` | the cells, walls, heights and triggers, for the map editor Tiled |
| `map_3B/states.tmx` | what the moving parts (doors, chests, bridges) show in each state; only in maps that have some |
| `map_3B/tiles.png` | the tiles of the map with each of its 8 palettes. Tiled needs it; not read by the build |
| `map_3B/view.png` | the whole map as the screen shows it. Not read |
| `map_3B/marks.png` | the same with walls, height borders, triggers, parts and the things that the script places. Not read |
| `attributes.png` | the signs in the layers for walls, heights and so on. Not read |
| `places.txt` | which map lies in which range |
| `names.txt` | 127 names at EC:8000, with their offsets at E1:FE96, by the alphabet and so by the number of the map: name n is that of map n. Nothing reads them. `db/script/maps.txt` has better ones |
| `spare.txt` | old bytes at EF:7000 |

The numbers of the maps are those of the [event scripts](script.md): `map_3B` here is `script/map_3B.txt` there.

## `map.txt`

| Line | In the record | |
|---|---|---|
| `origin x y` | +0, +1 | added to a place on the map before it is compared with a trigger: the maps are pieces of larger ones. The files have all places without it |
| `screens a b c d` | +4 to +7 | TM, TS, CGADSUB, CGWSEL |
| `scroll n` | +8 | how the layers move, 0 to 5 ([scene.md](../scene.md#one-map)) |
| `flags`, `unused` | +9, +$B | only when not 0; they are 0 in all maps |
| `palettes n ...` | | numbers of lines of `gfx/palettes/maps.txt`, from 0. The first seven are the palettes 1 to 7 |
| `cycle first count frames` | | colours that go round; first = palette * 16 + colour; frames below 0: the other way round |
| `tiles n ...` | | numbers of background tiles, `3-7` and `7-3` for rows. The place in this list is the number in `map.tmx` |
| `animated group f:n ...` | | an animated tile: group, then for f frames tile n |
| `cut a b c` | | block a becomes b when it is cut, b becomes c. A block is `BG1 word:BG2 word:attributes` |
| `parts n` | | only when the last moving parts have no state |

## `map.tmx`

Layers from the back to the front: `BG2`, `BG1`, then four that are hidden at first, one for each digit of the attribute word: `solid`, `level`, `special`, `flags`.
The signs show the value; 0 is an empty cell. Their meaning: [scene.md](../scene.md#attributes-of-a-block). A flag of 4 in `flags` is bit 14, "step triggers are tried here", 8 is bit
15, for action triggers.

Tile sets: `tiles`, number = 256 * palette + place in the list of the map, animated tiles from 255 down; `priority`, the same tiles in front of the sprites;
`attributes`. A tile may be mirrored, not turned. An empty cell of BG1 or BG2 is the word $0000, tile 0 without a palette. The black cell with a frame is the word $FFFF, which six maps have.

Object layers: `step` and `look`, a rectangle for each trigger, on the grid, with the property `script`. The value is the name of a script in
`assets/script/tables.txt` (`map_3B_step_01`), or an offset such as `$01B3`. A trigger only works on cells that have the flag.

Exits are step triggers whose script loads another map. **Things that stand on the map** (people, monsters, chests with contents) are no part of the record: the script makes them, with
`spawn_tile` and its relatives; `marks.png` shows those that have fixed places. They are edited in `assets/script/`.

## `states.tmx`

A rectangle in the layer `states` for each state, named `part.state`: part 12 goes from what the map shows (state 0) to `12.1`, `12.2` and back. Properties:
`wait` (frames), `x`, `y` (cell of the map where the upper left corner goes). The cells below the rectangle are the new content. Only those with a sign in the hidden layer
`changed` change; put one there for each further cell.

## What the build works out

These things stand in the record and in no file:

- **Numbers of the blocks.** A cell is a triple of two tile words and attributes; equal cells are one block. First come the blocks that can be cut, in the order of the
  `cut` lines, then the cells row after row, then the blocks after a cut, then those of the moving parts, each by its first appearance.
- **Addresses** in the lists of cuts: 2 * cells + 8 * number of the block.
- **Stamps** of the moving parts: the old and the new address of a cell, XORed, so that the same stamp leads forth and back. Two states of a part share
  one when they exchange the same cells.
- **Lists of the animated tiles**: equal lists are stored once.

All 127 maps come out byte for byte from these rules.

## Editing

- The size: change it in Tiled (map, resize). Columns and rows can be 1 to 255; cells * 2 + blocks * 8 may be 32,680 at most, and the build says when it is more.
  Places in the scripts count in units of 8 dots from the upper left corner: adding at the right and below leaves them right.
- More tiles: add numbers to `tiles` in `map.txt`, run `views`, and paint with them.
- Save with the layer format CSV, not as an infinite map, and leave the three tile sets as they are.
- A map that got longer: when the maps of a range no longer fit, the smallest one that makes enough room goes to the range `spare` (EF:7000, 4,096 bytes), and the build says so. More room:

      python tools/build.py --build-dir build/x --mod --expand 0x400000 --move gfx/bgtiles_ef_lo_2.s=F0

- A new map needs a longer list at DF:FDE7 and is not supported.

`python tools/formats/maps/editproof.py` adds 8 rows to map $46, lets a scene play there, and compares with the original: the camera goes down to 720 instead of 592.
