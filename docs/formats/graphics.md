# Pictures and palettes

The codec in `tools/formats/gfx/` turns every picture of the game into a PNG or a table and back. The packings are in [packing.md](packing.md), the
frames that sprite pictures are put together to in [anims.md](anims.md), the maps in [maps.md](maps.md).

```
python tools/formats/gfx/cli.py extract | build
python tools/formats/gfx/cli.py verify      # 200 ranges, 1379382 bytes: all as in the ROM
python tools/formats/gfx/cli.py stats       # the table below
```

| list | pictures | packed | bytes | palette known |
|---|---|---|---|---|
| tiles | 6688 | 5469 | 609,800 | 6577 |
| sprites16 | 4854 | 3206 | 502,986 | 3722 |
| sprites8 | 6264 | 4213 | 142,818 | 4971 |

They lie in 152 ranges between other data, with 68 bytes behind the last pictures of the ranges.

## Numbered pictures

| List | Entries | Entry of 3 bytes | Picture |
|---|---|---|---|
| EE:0000 | 6688 | address | background tile, 16 x 16 dots, 16 colours |
| `SpriteTiles16` EC:0000 | 4854 | address (2), bank - $D9; bit 7 = packed | sprite picture 16 x 16 |
| `SpriteTiles8` D8:0000 | 6265 | address (2), bank - $D1; bit 7 = packed | sprite picture 8 x 8; number 6085 has none |

Maps name background tiles by number, frames name sprite pictures by number: nothing else holds the address of a picture. So a picture may lie anywhere, and
may get longer.

A 16 x 16 picture has 128 bytes: the upper two tiles, then the lower two; a tile has 32 bytes, the bit planes 0 and 1 line by line, then 2 and 3.

A background tile is stored in the plain form, or in the coded form when that is shorter. The tiles that a map animates always have the plain form.

`Tiles_Unpack` steps its pointer with `inc` and, when the low byte wraps, a second `inc` (CC:CA22). So a tile that moves by a number of bytes that is no multiple of 256 can take
some cycles more or less, and a map can come one frame earlier or later. In a comparison of a moved ROM (`tools/emu/compare.py`) that is no fault; with `--shift rotate=256` it does not happen.

## Files in `assets/gfx/`

| File | |
|---|---|
| `tiles/NNNN.png` | background tiles from number NNNN on, 128 in a sheet, 16 in a row |
| `sprites16/NNNN.png`, `sprites8/NNNN.png` | sprite pictures, 128 and 256 in a sheet, 16 in a row |
| `*/palettes.txt` | the palettes of each sheet, and the pictures without a known one |
| `palettes/maps.txt` | the 365 palettes at DC:C322, a line each |
| `palettes/sprites.txt` | the 269 palettes from D0:A7EB on; behind them, at D0:C98B, lies a table of 16 addresses in this list, one for each ailment and buff |
| `windows/` | frames, fillings and colours of the windows, status bar |
| `name_entry/` | the screen for the names: tiles with 256 colours, map, colours; `box.png` is the frame that menus draw |
| `flight/` | the flight over the world: `world/` (tiles, colours, map; `view.png` only for looking at), `perspective.csv`, sky, sprites |
| `splash/` | the first screen: tiles, map, colours, the line of text |
| `places.txt` | which picture lies in which range, in the order of the ROM |
| `spare.txt` | old bytes at EF:66DD, which nothing reads |

The PNGs have indexed colours and must keep them. In a sheet of numbered pictures every 16 colours are one palette, and the colour number of a dot modulo 16
is what is stored: the palette is only for looking at. Colour 0 is transparent.

**Which palette.** Nothing in a picture tells it.

- Background tile: the maps that use it say so, by the palette bits of their blocks and their list of palettes. The most frequent one is shown.
- Sprite picture: from the frames that contain it, and the things that show these frames. The records of the kinds (CE:B678), weapons (C4:38E6), shapes of the dog (CF:936D)
  and thrown things (D0:D9A6) name palettes and animations, the animation commands $49 to $4B set another one (`tools/formats/spritecolors.py`).
- Otherwise the picture is grey, and `palettes.txt` names it. These are pictures of menus, of frames that only scripts for a special scene show, and what no frame contains.

A palette has 16 words: red in bits 0-4, green 5-9, blue 10-14. In the files each colour is `R,G,B` from 0 to 31.

**Portraits** are no pictures of their own kind: a portrait is a frame of sprite pictures (`Object::portrait`), see [anims.md](anims.md).

## Single pictures

| Place | Bytes | What | File |
|---|---|---|---|
| C4:1904 | 32 | 16 colours without a reader | `windows/unused_colors.txt` |
| C4:1924 | 144 | 9 fillings, a tile of 4 colours each; the last is the first choice at the start | `windows/fills.png` |
| C4:19B4 | 1,232 | 11 frames of 7 tiles: corners and edges | `windows/frames.png` |
| C4:1E84 | 112 | colours: 4 for each of 4 windows, `TextColors`, menus, name screen | `windows/colors.txt` |
| C4:1EF4 | 128 | 8 tiles, the frame of a box | `name_entry/box.png` |
| C4:1F74 | 4,096 | 64 tiles with 256 colours; the colours in them start at $20 | `name_entry/tiles.png` |
| C4:2F74, C4:2FF4 | 128, 1,792 | 64 colours; map of 32 x 28 cells | `name_entry/` |
| C4:3704, C4:3864 | 352, 16 | 22 tiles of the status bar, two times 4 colours | `windows/status_bar*` |
| C4:781D | 64 | 2 palettes of the sprites in flight | `flight/sprite_colors.txt` |
| C4:785D, C4:7A5D | 512, 32 | sky: 32 x 8 cells; 16 colours | `flight/sky_map.csv`, `sky_colors.txt` |
| C5:0000 | 6,144 | sky: 192 tiles | `flight/sky_tiles.png` |
| C5:1800 | 8,154 packed | 65 rows, one for each angle from 0 to $40, of 256 words, one for each depth | `flight/perspective.csv` |
| C5:37DA | 13,281 packed | world: 256 tiles of 256 colours, colours, 128 x 128 cells | `flight/world/` |
| C5:6BBB, C5:6FBB | 1,024, 2,048 | sprites of the flight | `flight/sprites.png` |
| C6:0000 to C6:20B2 | 8,371 | first screen | `splash/` |

The two fonts at C4:0000 and C4:0C82 are files of the text codec: [text.md](text.md).

Several of the loaders copy more than there is: $2000 bytes for the sky, $800 for the first part of the flight sprites, $200 for the colours of the first
screen. What follows goes to memory too and is not used. These ranges stay together with what follows them (`unit` lines in `db/modules/gfx/trace.txt`).

## Editing

- A picture is packed again by the build and may get longer. When the pictures of a range no longer fit, those at its end go to the range `spare` (EF:66DD, 2,339
  bytes; the build says so) and the list gets their new addresses. More room: `--mod --expand 0x400000 --move gfx/bgtiles_ef_lo_2.s=F0`, which sends a file with
  tiles out of the bank.
- The packed single files (`flight/perspective.csv`, `flight/world/`, `splash/tiles.png`, `splash/map.csv`, `splash/text_tiles.png`) have no room to grow:
  an edit whose packed bytes are longer than before is refused by the build, which says by how much.
- A new picture has no number: the lists end where they end. Pictures that nothing uses can be painted over; `palettes.txt` names those without a palette,
  which contain them.
- Count and order of the palettes stay.

`python tools/formats/gfx/editproof.py` edits every kind of file here (6 numbered pictures and the 25 single files), reads all of them back from the built game and
plays it beside the original: 3,121 of the 4,084 frames of the opening look different. `python tools/formats/maps/editproof.py` makes a background tile and six sprite pictures longer, enlarges a map, and plays the result.
