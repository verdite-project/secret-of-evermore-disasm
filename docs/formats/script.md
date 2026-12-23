# Files of the event scripts

The language is explained in [../script.md](../script.md). This page is about the files and the builder in `tools/formats/script/`.

    python tools/formats/script/cli.py extract | build | verify | stats | name | manifest [--check]

`verify` prints: 133 files, 284,337 bytes: all as in the ROM.

## Files

| File in `assets/script/` | Range | |
|---|---|---|
| `tables.txt` | D2:8000, 7,692 bytes | settings, map records, script table |
| `common.txt` | D2:9E0C | scripts that no single map owns |
| `map_NN.txt` | behind it, up to DB:E385 | scripts of map $NN: those of its areas, those they call, at the end the one that is run on entering |
| `map_NN_part2.txt` | | the rest, where the scripts of a map lie in two places |

The files follow each other in the ROM without a gap. `db/assets/script.txt` has the ranges; it is written by `cli.py manifest`.

**`tables.txt`**: `start_map`, `demo_map`, `start_script`; one `map` line for each map with an unknown word and its script (or `none`);
one line for each entry of the script table, areas first. The place in the list is the number of the script, so a new script goes to the end.

**Names of labels** are made by the extractor from what points to a place: `map_51_step_08` (area to step on 8 of map $51), `map_51_look_02`,
`map_51_enter`, `script_03A` (number in the second part of the table), `map_51_sub_04` (only called), `L12` (only jumped to; local to the
file). They may be changed in the files like in any source, in all files that use them.

**Given names** come from `db/script/` ([../script.md](../script.md#names)) and take the place of the automatic ones; the automatic name of a
script then stands in a comment above it, and in `tables.txt` behind its line. A name belongs to the address of the script in the ROM. The automatic
name would not do as a key: `_sub_` and `L` are counted, so a better cut of the files or a script found later gives other numbers. The address
is that of the original and stays, whatever an edit does to the files. `tools/formats/script/scriptnames.py` reads all these files, `test_names.py` tests it.

    python tools/formats/script/cli.py name LIST      lines `<name now, or address> <new name> [; comment | second line]`

The records of the asset tree cover `db/script/`: a changed name makes the next build extract again, and `tools/assettree.py migrate` carries edits over.

## What the text keeps

The text has to give the same bytes again. Where the makers' compiler had a choice it always took the same one, and the builder does too:

- a number takes the shortest form;
- a jump is 2 bytes, or 1 when it goes back up to 256 bytes;
- `call` uses the number of the script if it has one, else the distance if the script lies before the call in the same file, else the address;
- `start` uses the address.

Only 48 commands do not follow that. They have their number behind the name: `call#A6` 7 times, `call#B3` 34, `sleep#3B` 7.

Pieces that nothing reaches stand behind `; not reached:`. They are built as well.

Behind a command that shows a text stands the beginning of the text as a comment, ` | ` for a new line. It is the text of the ROM; to change it, change the entry
with that number in `assets/text/` ([text.md](text.md)).

## Changing a script

1. `python tools/build.py --build-dir build/x` once, so that `assets/` is there and new.
2. Copy `assets/` to another directory and change the copy.
3. `python tools/build.py --build-dir build/x-mod --mod --assets <copy>`

A script may grow and shrink: all jumps, calls and tables are written from the labels, and the linker puts the files that follow behind it. What
limits it:

- **Room.** The scripts of a bank end where other data begins, with at most 6 free bytes. A file moves to another place by itself, but the
  bank has to hold it. The first room to win is the pieces behind `; not reached:` of the same bank.
- **Six files stay in their place**: `map_0A`, `map_1B`, `map_71` and their second parts (`fixed` in `db/modules.txt`). 41 of their calls
  (`call#A6`, `call#B3`) go over the edge of a bank as a distance, which the linker has no form for. To let such a file grow, write these as `call`
  and take `fixed` away in both lines.
- A saved game holds no script, but it holds the variables. New variables need cells that nothing uses.

The proof that this works, 49 seconds:

    python tools/formats/script/editproof.py

It makes one script longer, builds, runs both ROMs without a window and compares a variable that the added commands set, and the picture.

## Tools

| | |
|---|---|
| `commands.txt` | the table of the commands, for the tools and for `docs/script-commands.md` |
| `docs.py [--check]` | makes that page |
| `handlers.py` | reads the code of each handler in the ROM and compares what it takes from the script with the table |
| `runlog.py --inputs inputs/explore.inp [--b other.sfc]` | the commands that run in the emulator; with `--b` whether another build runs the same ones |
| `editproof.py` | see above |
| `scriptnames.py`, `test_names.py` | the names of `db/script/` |
| `scriptlang.py`, `scriptrom.py`, `scriptplan.py`, `scriptfiles.py` | bytes and text of a command; tables and reachability; the cut into files; reading and writing the files |

Addresses are given to the linker in a form of their own, `ptr24 lin=92`: 24 bits, bank less $92 times $8000 plus address less $8000
(`hooks.py`).
