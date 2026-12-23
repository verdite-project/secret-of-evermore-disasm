# Secret of Evermore (SNES, USA): disassembly

A disassembly of *Secret of Evermore* for the Super NES, North American release, as ca65 assembly source. Assembled and
linked from your own copy of the ROM it gives a file that is byte-identical to that ROM. What is known and proved:
[Where it stands](#where-it-stands).

- **You need your own ROM.** This repository contains no ROM and no game data. What is not code is extracted from your ROM
  into the gitignored `assets/` and `build/`.
- **It is assembly, not C.** The game was written in 65816 assembly by hand, so there is no C to recover.
- **It is not a patch, a translation or a port.**
- **Licence:** [MIT](LICENSE) for the project's own work (tools, database, documentation, names and comments). It grants
  no rights to the game.

## Requirements

- `Secret of Evermore (USA)`, headerless, 3,145,728 bytes, SHA-1 `79e7738630fff5699217ef58ecc421bc8fcbcd89`. Other releases are not supported.
- Python 3.11 or newer and a C compiler (`gcc` or `clang`), which builds the assembler once. `make` is optional.
- Only for runs under the emulator: Windows, the .NET 8 desktop runtime, `numpy`, and Mesen, which `python tools/emu/setup.py` fetches.

## Build

The tools are a git submodule, so clone with `--recursive`. GitHub's "Download ZIP" leaves `toolkit/` empty and does not build.

```
git clone --recursive https://github.com/verdite-project/secret-of-evermore-disasm
cd secret-of-evermore-disasm
cp /path/to/your/rom.sfc baserom.sfc
python tools/setup.py                          # once: the pinned assembler and linker
python tools/build.py --build-dir build/x --strict-assets      # must print MATCH
make check                                     # everything that has to stay true
```

When `toolkit/` is empty (a clone without `--recursive`, a new worktree), and after a pull that changed it: `git submodule update --init`.

## How it is made

| Place | Holds |
|---|---|
| `db/` | everything known about the game, as text: module map, names, comments, types |
| `build/` | generated source (`build/x/src`) and ROMs; never committed |
| `assets/` | the decoded data; never committed |
| `docs/` | how the game works |
| `tools/` | the commands, and the codecs and scripts made for this game |
| `toolkit/` | the toolkit [snesdis](https://github.com/verdite-project/snesdis), a git submodule at a fixed commit; not edited here (`python tools/kit.py verify`) |

New to the project: **[docs/tour.md](docs/tour.md)** goes through the real code step by step, with a small change to try at each stop. All pages, by what you want to
do: [docs/README.md](docs/README.md). Words: [docs/glossary.md](docs/glossary.md).

| Read | For |
|---|---|
| [docs/engine.md](docs/engine.md), [docs/scene.md](docs/scene.md) | main loop, objects, maps and how they are loaded |
| [docs/world.md](docs/world.md), [docs/flight.md](docs/flight.md) | how the map moves and changes its look, weather, light; the flight over the world map |
| [docs/script.md](docs/script.md), [docs/script-commands.md](docs/script-commands.md) | the language of the event scripts |
| [docs/formats/](docs/formats/README.md) | the data formats: packings, pictures, maps, frames, sound, scripts, animations, effects of formulas |
| [docs/battle.md](docs/battle.md), [docs/actors.md](docs/actors.md), [docs/alchemy.md](docs/alchemy.md) | fights, players and enemies, formulas |
| [docs/story/](docs/story/README.md) | the story as the scripts tell it: maps, people, events, flags |
| [docs/menus.md](docs/menus.md) | windows, texts on the screen, menus, saving, shops |
| [docs/emulator-runs.md](docs/emulator-runs.md) | runs under the emulator, jobs, what a moved ROM proves |
| [docs/survey.md](docs/survey.md) | what lies in each bank |
| [docs/names.md](docs/names.md) | which word stands for which thing in the names, what the comment above a routine says |

The source is generated from the ROM and `db/`: change `db/`, not the output. `python tools/show.py <address or name>` shows a routine with its
callers, or every use of a RAM address.

To change the game, copy `assets/`, edit the copy and build it with `--mod --assets <copy>`; for the code there is `tools/game/assemble.py`. Both are in the tour.

## Where it stands

| | | Printed by |
|---|---|---|
| ROM | byte-identical | `python tools/build.py --build-dir build/x --strict-assets` |
| Data | 491 ranges (2,904,852 of 3,145,728 bytes of the ROM) rebuilt from decoded files: texts, the numbers of the fights, fonts, pictures, palettes, 127 maps, animation frames, event, animation and effect scripts, sound. The rest is source; nothing is copied from the ROM | the same |
| Code found | 130,362 bytes, sorted into modules | `python tools/dis/trace.py` |
| Descriptions | each of the 1,732 routines and entries has a header: what it does, what goes in and out, what it changes. A script compares the headers with the code | `python tools/headers.py` |
| Names | 5,410 labels, among them every routine, and 3,292 event scripts with their flags and variables. What has no name is mostly the start of an animation, an entry inside a table or a cut in packed data: [names.md](docs/names.md) | `python tools/lint.py` |
| Moved ROM | with 1,347,328 bytes elsewhere, and with 893,952 bytes in another order, the game does the same as the original in every frame: every map that has content, 98 kinds of enemies, 20 bosses, weapons, formulas, menus and flights (382 jobs), and a tour of the menus. What other distances change is timing: [survey.md](docs/survey.md) | [docs/emulator-runs.md](docs/emulator-runs.md) |

Not done or not proved:

- The jobs run about 86 % of the code. The rest, mostly rare cases, was read but never played.
- A build that changes the low bytes of addresses (`rotate`, `shuffle=1` without `keep`) has another timing; five jobs that differ there were not looked into.
- Some flag bits have no name, because their meaning is not certain.

The event scripts have names (`db/script/`), and [pages about the story](docs/story/README.md) tell what they do.
