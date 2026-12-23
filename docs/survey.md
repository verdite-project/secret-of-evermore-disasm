# Survey of the ROM

What lies where in the 3 MB, through which lists the code finds it, and how the code map was completed. Addresses with a bank from $C0 up are those of the database, with $80-$AF those the code runs at.

## The code map

```
python tools/dis/trace.py --check             # code bytes, places that look like code, open jumps
python tools/dis/dispatch.py                  # each open jump
python tools/dis/dispatch.py --untraced       # places outside the map that look like code
python tools/game/survey.py                   # the table below
```

The trace starts at the interrupt vectors and follows calls and branches. What it cannot find by itself comes from these files:

| File | Made by | Holds |
|---|---|---|
| `db/seeds.txt` | hand | the vectors, tables of code addresses with the reason for their length, routines nothing calls, single constants that are addresses |
| `db/modules/anim_data/trace.txt` | `tools/game/anim.py` | the addresses inside the animation programs |
| `db/modules/effect/trace.txt` | `tools/game/effects.py` | the addresses inside the effect scripts |
| `db/modules/item_data/trace.txt` | `tools/game/records.py` | the addresses in the records of weapons, items, formulas, kinds of actors, projectiles and the entries of the rings |
| `db/modules/gfx/trace.txt`, `db/modules/maps/trace.txt` | hand | the lists of tiles and maps, one line for each |

The three tools have `--check`. Each looks at every address it writes: whether it is an entry of the animation directory, a palette on its grid of 32 bytes, the start of a text, a picture. The two that follow byte code also check that the programs use up all
bytes between their first and their last one, so a wrong length of a command does not go unseen. After one of them: `python tools/dis/trace.py`, then `python tools/dis/reloc.py`.

Code is only in the upper halves of C0 and CC to D1. It is all tier 1: reached from a vector, a call, a declared table or a seed with its reason.
Some whole routines are called by nothing and their address stands nowhere in the ROM; `db/seeds.txt` lists them under "routines that nothing calls".

## How much of what

`python tools/game/survey.py` prints this, `--rest` the ranges in the last column, `--check` whether two things overlap. The length of each thing is found the way its reader finds it: an unpacker is followed to its end, a picture has its number of parts.

| Half bank | code | bg tile | sprite 16 | sprite 8 | actor picture | animation | effect script | map | palette | text | list | rest |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| C0:0000 | - | - | - | - | - | - | - | - | - | 29672 | - | 3096 |
| C0:8000 | 20948 | 2803 | - | - | - | - | - | - | - | - | - | 9017 |
| C1:0000 | - | - | - | - | - | - | - | - | - | 31473 | - | 1295 |
| C1:8000 | - | - | - | - | - | - | - | - | - | - | - | 32768 |
| C2:0000 | - | - | - | - | - | - | - | - | - | 31645 | - | 1123 |
| C2:8000 | - | - | - | - | - | - | - | - | - | - | - | 32768 |
| C3:0000 | - | 21003 | - | - | - | - | - | - | - | 11234 | - | 531 |
| C3:8000 | - | - | - | - | - | - | - | - | - | - | - | 32768 |
| C4:0000 | - | 1402 | - | - | - | - | - | - | - | 6000 | 8996 | 16370 |
| C4:8000 | - | - | - | - | - | - | - | - | - | - | - | 32768 |
| C5:0000 | - | 2113 | - | - | - | - | - | - | - | - | - | 30655 |
| C5:8000 | - | - | - | - | - | - | - | - | - | - | - | 32768 |
| C6:0000 | - | 24324 | - | - | - | - | - | - | - | - | - | 8444 |
| C6:8000 | - | - | - | - | - | - | - | - | - | - | - | 32768 |
| C7:0000 | - | 9179 | - | - | - | 23528 | - | - | - | - | 48 | 13 |
| C7:8000 | - | - | - | - | - | - | - | - | - | - | - | 32768 |
| C8:0000 | - | 27089 | - | - | - | 5314 | - | - | - | - | 224 | 141 |
| C8:8000 | - | - | - | - | - | - | - | - | - | - | - | 32768 |
| C9:0000 | - | 8625 | - | - | - | 23684 | - | - | - | - | - | 459 |
| C9:8000 | - | - | - | - | - | - | - | - | - | - | - | 32768 |
| CA:0000 | - | 23 | - | - | 32743 | - | - | - | - | - | - | 2 |
| CA:8000 | - | - | - | - | - | - | - | - | - | - | - | 32768 |
| CB:0000 | - | 3 | - | - | 32765 | - | - | - | - | - | - | - |
| CB:8000 | - | 28833 | - | - | - | - | - | - | - | - | - | 3935 |
| CC:0000 | - | 18 | - | - | 32750 | - | - | - | - | - | - | - |
| CC:8000 | 23378 | 3532 | - | - | - | - | - | - | - | - | - | 5858 |
| CD:0000 | - | - | - | - | 32767 | - | - | - | - | - | - | 1 |
| CD:8000 | 23507 | 7981 | - | - | - | - | - | - | - | - | 39 | 1241 |
| CE:0000 | - | 41 | - | - | 32727 | - | - | - | - | - | - | - |
| CE:8000 | 13304 | 6594 | - | - | - | - | - | - | - | - | 12128 | 742 |
| CF:0000 | - | 37 | - | - | 32731 | - | - | - | - | - | - | - |
| CF:8000 | 21263 | 8345 | - | - | - | - | - | - | - | - | 264 | 2896 |
| D0:0000 | - | 15331 | - | - | 17418 | - | - | - | - | - | - | 19 |
| D0:8000 | 14310 | 8034 | - | - | - | - | - | - | 8608 | - | 568 | 1248 |
| D1:0000 | - | 9800 | - | 22958 | - | - | - | - | - | - | - | 10 |
| D1:8000 | 13647 | 607 | - | - | - | - | 5678 | - | - | - | 12184 | 652 |
| D2:0000 | - | 9284 | - | 23472 | - | - | - | - | - | - | - | 12 |
| D2:8000 | - | 3997 | - | - | - | - | - | - | - | - | - | 28771 |
| D3:0000 | - | 7625 | - | 25124 | - | - | - | - | - | - | - | 19 |
| D3:8000 | - | 4035 | - | - | - | - | - | - | - | - | - | 28733 |
| D4:0000 | - | 8469 | - | 24282 | - | - | - | - | - | - | - | 17 |
| D4:8000 | - | 3939 | - | - | - | - | - | - | - | - | - | 28829 |
| D5:0000 | - | 8868 | - | 23870 | - | - | - | - | - | - | - | 30 |
| D5:8000 | - | 3917 | - | - | - | - | - | - | - | - | - | 28851 |
| D6:0000 | - | 12312 | - | 20412 | - | - | - | - | - | - | - | 44 |
| D6:8000 | - | 3947 | - | - | - | - | - | - | - | - | - | 28821 |
| D7:0000 | - | 29922 | - | 2700 | - | - | - | - | - | - | - | 146 |
| D7:8000 | - | 4087 | - | - | - | - | - | - | - | - | - | 28681 |
| D8:0000 | - | 13917 | - | - | - | - | - | - | - | - | 18795 | 56 |
| D8:8000 | - | 4061 | - | - | - | - | - | - | - | - | - | 28707 |
| D9:0000 | - | 3949 | 28810 | - | - | - | - | - | - | - | - | 9 |
| D9:8000 | - | 3925 | - | - | - | - | - | - | - | - | - | 28843 |
| DA:0000 | - | 6748 | 26002 | - | - | - | - | - | - | - | - | 18 |
| DA:8000 | - | 4002 | - | - | - | - | - | - | - | - | - | 28766 |
| DB:0000 | - | 6200 | 26518 | - | - | - | - | - | - | - | - | 50 |
| DB:8000 | - | 7267 | - | - | - | - | - | - | - | - | - | 25501 |
| DC:0000 | - | 7223 | 25518 | - | - | - | - | - | - | - | - | 27 |
| DC:8000 | - | - | - | - | - | - | - | 21088 | 11680 | - | - | - |
| DD:0000 | - | 6553 | 26198 | - | - | - | - | - | - | - | - | 17 |
| DD:8000 | - | 15 | - | - | - | - | - | 32753 | - | - | - | - |
| DE:0000 | - | 6427 | 26338 | - | - | - | - | - | - | - | - | 3 |
| DE:8000 | - | 71 | - | - | - | - | - | 32695 | - | - | - | 2 |
| DF:0000 | - | 8798 | 23948 | - | - | - | - | - | - | - | - | 22 |
| DF:8000 | - | 28 | - | - | - | - | - | 32231 | - | - | 508 | 1 |
| E0:0000 | - | 6861 | 25904 | - | - | - | - | - | - | - | - | 3 |
| E0:8000 | - | 45 | - | - | - | - | - | 32720 | - | - | - | 3 |
| E1:0000 | - | 6373 | 26382 | - | - | - | - | - | - | - | - | 13 |
| E1:8000 | - | 108 | - | - | - | - | - | 32660 | - | - | - | - |
| E2:0000 | - | 3138 | 29604 | - | - | - | - | - | - | - | - | 26 |
| E2:8000 | - | 356 | - | - | - | - | - | 32412 | - | - | - | - |
| E3:0000 | - | 3245 | 29510 | - | - | - | - | - | - | - | - | 13 |
| E3:8000 | - | 35 | - | - | - | - | - | 32732 | - | - | - | 1 |
| E4:0000 | - | 4487 | 28250 | - | - | - | - | - | - | - | - | 31 |
| E4:8000 | - | 132 | - | - | - | - | - | 32636 | - | - | - | - |
| E5:0000 | - | 4565 | 28190 | - | - | - | - | - | - | - | - | 13 |
| E5:8000 | - | 295 | - | - | - | - | - | 32467 | - | - | - | 6 |
| E6:0000 | - | 5790 | 26960 | - | - | - | - | - | - | - | - | 18 |
| E6:8000 | - | 212 | - | - | - | - | - | 32554 | - | - | - | 2 |
| E7:0000 | - | 3672 | 29092 | - | - | - | - | - | - | - | - | 4 |
| E7:8000 | - | 23 | - | - | - | - | - | 32744 | - | - | - | 1 |
| E8:0000 | - | 4968 | 27778 | - | - | - | - | - | - | - | - | 22 |
| E8:8000 | - | 15 | - | - | - | - | - | 32753 | - | - | - | - |
| E9:0000 | - | 10040 | 22668 | - | - | - | - | - | - | - | - | 60 |
| E9:8000 | - | 393 | - | - | - | - | - | 32373 | - | - | - | 2 |
| EA:0000 | - | 9884 | 22840 | - | - | - | - | - | - | - | - | 44 |
| EA:8000 | - | 118 | - | - | - | - | - | 32648 | - | - | - | 2 |
| EB:0000 | - | 10268 | 22476 | - | - | - | - | - | - | - | - | 24 |
| EB:8000 | - | 556 | - | - | - | - | - | 32210 | - | - | - | 2 |
| EC:0000 | - | 18095 | - | - | - | - | - | - | - | - | 14562 | 111 |
| EC:8000 | - | 63 | - | - | - | - | - | 30431 | - | - | - | 2274 |
| ED:0000 | - | 32669 | - | - | - | - | - | - | - | - | - | 99 |
| ED:8000 | - | 11798 | - | - | - | - | - | 20926 | - | - | - | 44 |
| EE:0000 | - | 12678 | - | - | - | - | - | - | - | - | 20064 | 26 |
| EE:8000 | - | 32685 | - | - | - | - | - | - | - | - | - | 83 |
| EF:0000 | - | 26257 | - | - | - | - | - | - | - | - | - | 6511 |
| EF:8000 | - | 32651 | - | - | - | - | - | - | - | - | - | 117 |
| all | 130357 | 607778 | 502986 | 142818 | 213901 | 52526 | 5678 | 561033 | 20288 | 110024 | 88380 | 709959 |

"rest" is mainly sound (C1 to CB, upper halves), the scripts (D2 to DB, upper halves), and in C0 to C6 the tables that are described below. In the banks of tiles it is a byte or a few between two packed tiles, which nothing reads.

## Bank by bank

| Bank | Lower half (0000-7FFF) | Upper half (8000-FFFF) |
|---|---|---|
| C0 | packed texts | engine: vectors, NMI, arithmetic, sines (C0:88A3), world map; header |
| C1, C2 | packed texts | sound: programs and songs (C1:9900), samples |
| C3 | packed texts up to 2DB4, background tiles | sound |
| C4 | two fonts, letters and borders of windows, records of weapons and items, animation directory, menu texts, tiles | sound |
| C5 | pictures of the flight: tiles of the sky (from 0000), then world and perspective ([formats/graphics.md](formats/graphics.md)) | sound |
| C6 | title pictures, tiles | sound |
| C7-C9 | animation programs, tiles | sound |
| CA, CB | pictures of actors | sound up to CB:8EF2, then tiles |
| CC-D1 | pictures of actors (CA to D0), sprite tiles 8x8 (from D1) | code and its tables, tiles behind them; D1:D000 directory of the texts and the dictionary |
| D2-D7 | sprite tiles 8x8, tiles | scripts, tiles behind them |
| D8 | list of the sprite tiles 8x8 (0000-496A), tiles | scripts, tiles |
| D9-DB | sprite tiles 16x16, tiles | scripts, tiles |
| DC | sprite tiles 16x16, tiles | maps, palettes of the maps (C322-F0C1) |
| DD, DE | sprite tiles 16x16, tiles | maps |
| DF | sprite tiles 16x16, tiles | maps, list of the maps (FDE7-FFE2) |
| E0-EB | sprite tiles 16x16, tiles | maps, tiles |
| EC | list of the sprite tiles 16x16 (0000-38E1), tiles | names of the maps (8000-88E0, nothing reads them), maps |
| ED | tiles | maps, tiles |
| EE | list of the background tiles (0000-4E5F), tiles | tiles |
| EF | tiles, leftover (66DD-7FFF) | tiles |

## The lists

All data is found through these lists, or through a constant in the code. Each address in them is typed, so what it names can move.

| List | Entries | Form | Read at | Names |
|---|---|---|---|---|
| DF:FDE7 `Maps` | 127 | 24 bits and a 0 | number * 4, number in 7E:0ADB | maps |
| DC:C322 `MapPalettes` | 365 | 16 colours each | 90:D065, number * 32 | |
| EE:0000 | 6688 | 24 bits | 90:934B | background tiles 16x16, packed |
| EC:0000 | 4854 | 16 bits, then the bank from D9; bit 7: packed | by number in a picture | sprite tiles 16x16 |
| D8:0000 | 6265 | the same, bank from D1 | by number in a picture | sprite tiles 8x8 |
| D1:D000 | 3002 | 15 bits, 8 bits bank from C0, bit 23: packed ([text.md](formats/text.md)) | 8C:CCF5 (`Text_Find`) | texts of the scripts |
| D1:F32E, D1:F3AE | | what the packed texts consist of | 8C:CCF5 and behind | letters, pairs, words |
| C4:3E3A | 1752 | program (24 bits), flags | 90:817B, address of the entry in X | animation programs |
| C4:3C92 | 212 | entry of C4:3E3A | 8C:E13C | animations that scripts name by number |
| CE:B55A | 143 | record | kind * 2 | kinds of actors: two in work RAM, 142 of $4A bytes each from CE:B678 |
| C4:3874 | 57 | record | 8E:A5C9, 8F:81DB | weapons (36 bytes from C4:38E6), armour and items (10 bytes from C4:3B02) |
| CE:8000 | 162 | record | 8E:A3FE | entries of the rings, 8 bytes each from CE:8144: name, picture, palette, number |
| CF:945F | 6 | record | 8F:9477 | shapes of the dog, 40 bytes each from CF:936D |
| D0:A7EB `Palettes` | 269 | 16 colours each | 90:CFB8, address in X | |
| D0:C98B | 16 | palette | 90:CB02-CB62 | colours of an ailment or buff |
| D0:D986 | 16 | record | 90:DC5A; animation command 76 names a record itself | projectiles, 21 of 24 bytes from D0:D9A6 |
| D1:80A6 | 53 | script | 91:9744 | effect scripts, D1:8110-973D |

The palettes of actors are named by address, not by number; so are the entries of the animation directory. A 16-bit constant in the code or in a record can be such an address, and its value alone does not say so: `db/seeds.txt` has a `ptrarg` line for each
routine that takes one.

A map number, a tile number or a text number is no address and stays as it is when data moves.

**Two halves that overlap.** A few places store an address of 24 bits with two stores of 16, the second one byte further on: `LDA #$37AC / STA $4EF7 / LDA #$CC37 / STA $4EF8`. The second constant holds the bank *and* the middle byte again.
`db/modules/{text,save,stats}/operands.txt` writes both from one label. A third constant with this form needs a line there.

## Byte code

| Language | Commands | Table | Programs | Tool |
|---|---|---|---|---|
| animations | 101 | D0:8000 (90:80EC, 90:80FC) | C7 to C9 | `tools/game/anim.py` |
| effect scripts | 83 | D1:8000 (91:9755) | D1:8110-973D | `tools/game/effects.py` |

An animation command is a byte; bit 7 says that it is the last one of its frame. An effect command is a word, number * 2. Two entries of the first table, 101 and 102, lead to a routine that was never finished and to the table itself; no program uses them.
One effect script, D1:8DC2-8E21, is started by nothing.
The commands of the scripts of the maps are not part of this survey; nor are those of the sound programs.

## Tables of code addresses

Each has a line in `db/seeds.txt`; its length has one of three reasons: the first routine starts right behind the table, the index is masked in front of the jump, or every value of the index was followed.

| Jump | Entries of its table | Index |
|---|---|---|
| 90:80EC, 90:80FC (table 90:8000) | 101 | animation command |
| 91:9755 (table 91:8000) | 83; the 53 words behind it are the list of the effect scripts | effect command |
| 8C:9E5F, 8C:9F8C, 8C:A1C8, 8C:A3C4 | 42 each, some empty (0) | string commands $80-$A9, one table for each pass over the string |
| 8C:989E, 8C:9BF0 | 8 | number & 7 |
| 8F:9ECA | 8 | direction |
| 91:B80A, 91:BC2F (table D1:AE31) | 20 records of 8 bytes: two routines, a mask, a class | buff or ailment |
| 90:D7FD (table D0:D65B) | 13 of 4 bytes: routine, frames | step of a damage number |

One jump stays open. 8C:CC71 pushes an address into a loop of `LDA / STA` pairs, computed from the number of words to copy, and returns to it. All of the loop is in the map (through seeds).
The routine keeps D in Y (`TDC / TAY` ... `TYA / TCD`), which `reloc.py` does not follow: with an `ijump` line it would no longer know D behind any call of 8C:CC62.

## Numbers that look like addresses

- C4:0000-0C81, the first font, keeps its place (`fixed`). Readers of records use its first bytes as offsets, `LDA $C40010,x` with the address of the record in X, and a value from $10 up at a place that has a label is always taken for an address.
- D1:B509 `LDX #$B4E6`: a number of a class of buffs, though a routine starts there.
- `$2FF4` with a bank set nearby is a buffer in work RAM.
- Ten commands of animations name C8:0075, the middle of a command. The original shows the same.
- The first two words of CE:B55A name 7E:0A26 and 7E:0A70, the records of the two players.

## What nothing reads

The developers' names of the maps (EC:8000), a leftover (EF:66DD), some pictures of actors between the ones that programs name, one entry of D8:0000 without a tile, a list of four pictures at CD:E077 whose values the code also has as constants.
No list, constant or program leads to them. The survey counts the pictures by their form; they start where the one in front ends.

## Moving

`python tools/build.py --build-dir build/sh1 --shift shuffle=1` puts the blocks of each bank in another order; `shuffle=1,labels` cuts at every name in untyped data as well. What stays in its place is marked `fixed` in `db/modules.txt`: the first font, the header, sound data, some scripts, and the packed texts, whose directory counts from C0:0000 (the [codec](formats/text.md) writes both).

**What must stay in one piece** has a `unit` line with its reason in `db/seeds.txt`:

- tables whose columns have names of their own: the values by level (CC:8BCD to CC:988D), the tile numbers of the horizon (C0:EA93), the offsets of the sky (E0:E293), the wave of the splash screen (C0:B531), the sine with the cosine 64 words further on (C0:88A3), the entries of the rings (CE:8144), three bytes per picture at CD:E00B;
- the nine backgrounds of a window (C4:1924): the choice steps from one to the next by 16;
- transfers that run over the next name: C5:0000 ($2000 bytes), C5:6BBB ($800), the colours of the splash screen (C6:0000, 512 bytes of which 256 are colours), the frames of the windows (C4:19B4, $A0 bytes sent of $70);
- a palette of which the colours behind the first are sent on their own (D0:AD0B, D0:C24B).

**What differs without being a fault.** Three pointers are stepped byte by byte, `inc lo / bne / inc hi`, so the time depends on where the low byte wraps: `$06` in the unpackers (8C:C3CE, 8C:CA26), `$5D` in the animation programs (90:80F7) and `$82` in the scripts (8C:EA55). When packed pictures, animation programs or scripts move by an odd distance, an interrupt falls into another instruction, the wait for the sound processor (8C:8214) takes another number of rounds, and from there on some frames are drawn earlier or later. Two kinds of build were compared for it, on `inputs/power_on.inp`, `inputs/explore.inp` (20,000 frames each) and `inputs/menus.inp` (12,200):

- `rotate=256` and `shuffle=1,keep=256` keep every low byte. Picture, sound and transfers are those of the original.
- `shuffle=1,labels` over the banks 80, 81 and 8C to 91, with the packed pictures in them marked `fixed` for the test: code and tables move by any distance, and nothing differs either.

The first kind moves about three quarters of the data bytes these inputs read; for the rest (parts of CB, CD, E6, E8, EA, EC to EE and others) no cuts a multiple of 256 apart exist. There the evidence is `audit.py --moved`, which finds no read that reaches another byte.

A saved game holds addresses in C4 ([menus](menus.md)); one made by the original goes with a ROM in which C4 stays.
