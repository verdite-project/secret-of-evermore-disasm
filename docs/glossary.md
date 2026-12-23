# Glossary

Words that the pages, the comments and the names use. A name in `code letters` can be looked up: `python tools/show.py <name>` for routines, tables and variables,
`build/x/src/include/structs.inc` for records and their fields.

## The machine

| Word | Meaning |
|---|---|
| 65816 | the main processor. What one has to know about it: [tour.md](tour.md#ten-things-about-the-processor) |
| bank | 64 KB of addresses; the upper 8 of the 24 bits. `CE:E41E` = bank $CE, place $E41E |
| DB | the bank that a 16-bit address means |
| direct page, `z:` | the first 256 bytes of RAM, which short instructions reach |
| work RAM | 128 KB: the banks $7E and $7F |
| battery RAM | 8 KB in the cartridge that keep the saved games |
| VRAM, CGRAM, OAM | memory of the picture chip: tiles and tile maps; 256 colours; the list of sprites. The program reaches it only through registers |
| NMI, vertical blank | the time between two pictures, and the interrupt at its beginning. Only then may the memory of the picture chip change, or while the screen is off |
| IRQ | here: an interrupt at a chosen line of the picture |
| DMA, HDMA | copying by the hardware: a block at once, or a few bytes before each line of the picture |
| BG1, BG2, BG3 | layers of the picture behind and between the sprites |
| sprite | a small picture that the hardware can place anywhere |
| palette | 16 colours; a tile uses one of them |
| SPC700 | the sound CPU. It has its own memory and program |

## The game

| Word | Meaning |
|---|---|
| frame | 1. a sixtieth of a second, one turn of `Main_RunFrame`. 2. in animations: one picture, put together from sprites ([formats/anims.md](formats/anims.md)) |
| object | a person, monster or thing on the map: a record `Object` in RAM |
| kind | what objects of the same sort have in common: a record `ObjectKind` in the ROM |
| program | the routine that decides for an object what it does next (`ObjectPrograms`) |
| player | the boy or the dog; both have a longer record, `Player`. The **controlled** one listens to the pad, the **partner** goes by itself |
| foe | whom an object fights: for a monster, one of the players |
| charge | rises after each attack; $0400 is 100 %. Shown in the status bar |
| territory | how far a monster goes from the place where it began |
| level | 1. of a person, weapon or formula: how far it is trained. 2. `Object::level`: the height on which it stands, which goes with bridges and stairs |
| tile | a piece of a picture. Hardware tiles have 8 x 8 pixels; the tiles of the maps have 16 x 16 |
| block | 16 x 16 pixels of a map: front tile, back tile, and attributes (wall, height, flags) |
| cell | one place of the map; it names a block |
| moving part, map object | cells that a script can exchange: a door, a chest, a bridge. It is no `Object` |
| step trigger, look trigger | a rectangle on the map that starts a script when the player steps on it, or when he presses B in front of it |
| script | without another word: an event script, the text files in `assets/script/`. Animations and effects have their own languages |
| task | a script that runs; up to 20 at the same time |
| turn | what a task does in one frame. A command such as `yield` or `sleep` ends it |
| saved, temporary, local variable | kept in the saved game; cleared with each map; belongs to one task |
| flag | a variable of one bit |
| arrival, leaving | the short scenes in which the players walk into a map or out of it |
| ring | the menu around the boy or the dog |
| formula | a spell of alchemy. It needs two **ingredients** |
| call bead, helper | a thing that calls one of the helpers of the story, and what this one does |
| effect | what formulas, helpers, items and spells show and do; each has a place in RAM, an **effect slot** |
| missile | a thing in flight: a thrown spear, a shot |
| message | a short line at the bottom of the screen (`notify`). A **text** in a window is something else (`print`) |

## The project

| Word | Meaning |
|---|---|
| database | the text files in `db/`: names, comments, types. The source is made from them and the ROM |
| generated source | `build/x/src`. Written again by each build: do not edit it there |
| `MATCH` | the built ROM is the original, byte for byte |
| asset | a decoded file in `assets/`: a picture, a map, a table. Never committed |
| codec | a tool that turns bytes of the ROM into assets and back ([formats/README.md](formats/README.md)) |
| range | a piece of the ROM that a codec or a source file covers |
| area | a part of a bank that the linker fills; when it is full, nothing in it may grow |
| module | a part of the code: a directory in `db/modules/` |
| seed | an address in `db/seeds.txt` from which the search for code starts |
| mod | a changed game, built with `--mod` from a changed copy of the assets |
| run | the game played by the tools without a window, with an input script from `inputs/` |
| `loc_`, `data_`, `ram_` and an address | a name that the tools gave: nobody has named this place yet |
