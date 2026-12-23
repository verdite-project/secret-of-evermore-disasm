# Names

One thing has one word, in every module, in the comments and on the pages. This is the list for the engine and the data; names in the event scripts follow
[script.md](script.md#names). A cell or a field of an object that both sides use has the same name in both (`python tools/formats/script/cellnames.py`).

| Form | For |
|---|---|
| `Subsystem_VerbNoun` | routines and entries |
| `PascalCase` | tables, texts, structs |
| `lowerCamelCase` | RAM, fields |
| `UPPER_SNAKE` | constants, with the group in front (`OBJ_`, `CHARM_`) |
| `@lowerCase` | labels inside a routine |

Names have the American `color`; the prose has `colour`.

## Who and what

| Word | Means | Not |
|---|---|---|
| player | the boy or the dog, whoever it is: a record `Player` | |
| boy, dog | that one of the two | |
| partner | the player that nobody controls at the moment | companion, follower |
| enemy | a person or beast that fights the players | monster |
| foe | the one that somebody fights with, seen from him (`Object::foe`): an enemy for the boy, the boy for an enemy | |
| object | anything with a record `Object`: person, enemy, chest, player | actor, sprite |
| attack | the act: animation, charge, strength | blow |
| hit | an attack that reaches an object | |
| missile | whatever is thrown or shot and flies by itself | projectile |
| shot | what the bazooka uses up | shell, ammunition |
| formula | what alchemy does | spell |
| spell | only for the second list of the same effects, those that scripts cast for enemies (`SpellEffects`) | |
| helper | who comes when a call bead is used; bead = the thing that is used up | |
| status | an effect that lasts, one of the four in `Object::statuses` | buff, ailment |
| hit points | of an object, `hitPoints` | health, energy |
| money, purse | an amount; the place for one of the four currencies | |
| era | one of the times of the story, `storyEra` (`ERA_` in the scripts) | age |
| stats | attack, defence and the other numbers of a person | figures |
| map | what is loaded at a time | scene, room, area |
| block, cell | 2 x 2 tiles; a place of the map that shows one block | |
| level | which storey something is on, and how far somebody has got | floor, storey |
| kind | a record that describes a sort of things (`ObjectKind`, `MissileKind`), and its number | |
| type | a number that chooses a routine or a packing (`AttackTypes`, `Unpack_Type1`) | |
| picture, frame | one drawing in the ROM; a drawing put together from several with its places | image |
| ring, screen, window | the round menu; a menu that fills the picture; a box with text | |
| sign, mark | a picture on a menu screen that names a button; one that stands on a thing or text | |

`Idle` has two meanings, both older than this list: an object in the idle list is off the screen and does nothing (`OBJ_IDLE`), the idle animation of a
player shows that nobody presses a button (`idleAnim`, `idleTimer`).

## What a routine does

| Verb | Means |
|---|---|
| `Load` | brings data from the ROM to RAM, VRAM or CGRAM |
| `Upload`, `Queue`, `Send` | RAM to VRAM or to the sound processor; the same later, by the NMI; a command to the sound driver |
| `Set` | gives a value to a cell |
| `Init` | first values of a new record, or of a part of the game, once |
| `Reset` | back to nothing, before a map or a game |
| `SetUp` | registers, tiles and colours for a screen |
| `Start`, `Step`, `End`, `Stop` | begins something that takes several frames; one frame of it; what it does when it is over; ends it early. Not `Begin`, `Update`, `Finish` |
| `Run` | a loop that comes back only when the thing is over |
| `Open`, `Close` | windows, menus, shops |
| `Allocate`, `Free` | takes a free record or slot; gives it back. In scripts `Free` gives an object back to its own behaviour |
| `Create`, `Remove` | puts something into the game: record, first values, place; takes it out again |
| `Delete` | takes one out of a list or a text |
| `Clear`, `Erase` | fills cells with zeros; takes a letter out of the picture |
| `Get`, `Find` | works a value out or reads it; searches, and may find nothing |
| `Read`, `Write` | saved games, and the bytes behind a script command |
| `Take` | the thing is gone afterwards where it was |
| `Draw`, `Print`, `Show` | sprites or pixels; text; makes something visible that is there already |
| `Think` | the program of a person for one frame |
| `Next`, `Previous` | also as fields of lists |

A number at the end is a count (`Unpack_Type1`, `AnimCommand_Set16` for 16 bits, `Fighter_Attack4` for four directions) or a place (`Status_Put2`), never
"another one". `Unused` in a name says that nothing leads there.

## Headers

The comment above a routine says what goes in, what comes out, what is lost and how wide the registers are.

- **In**: registers, cells, `16-bit A and index`. *Any widths* means that the routine sets them itself.
- **DB**: `DB = $7E` when it takes objects, slots or script variables with 16-bit addresses, `DB with the PPU registers` for $2100-43FF (`DB = $80` in
  the menus). `Any DB` and nothing at all: at most the low RAM, which shows in every bank that the game puts into DB.
- **Clobbers** lists each of A, X, Y that does not come back as it was, and the scratch cells (7E:0002-005F) that the routine **or one it calls** writes. A number
  there is a word: `7E:0012` is 0012 and 0013, `7E:0002-0006` goes up to 0007. The 24-bit pointers count with a fourth byte, for they are written as two
  words: `sourcePtr` 0026-0029, `textPtr` 0022-0025. *The scratch cells 7E:0002-005F* stands where it is nearly all of them, as in everything that lets
  the game run a frame. What is named after **Out** is not listed again.
- Cells outside of the scratch range are named in the text when they are the purpose of the routine.

**Families.** Routines that one dispatcher calls (commands, kinds, states, places in a menu) have the same registers. The contract stands once: above the table
through which they are called (`ScriptCommands`, `AnimHandlers`, `EffectHandlers`, `AttackTypes`, `StatusKinds`, `RingRoutines`, ...) or, without a table, above
the first of them. What it says about Clobbers is the sum of all members. The header of a member is one line: number, what it does, parameters, and what differs
from the contract. The same holds for the short forms *The same* (the routine above), *As NAME* and *Part of NAME*. A label that is only jumped to or fallen into is a
part of the routine in front of it and needs no contract of its own.

    python tools/headers.py                      every routine and entry has a header, and its clause is what the code does
    python tools/headers.py --report [MODULE]    the list of what is not so
    python tools/headers.py NAME                 header and computed result of one routine

The computation (`tools/flow.py`) follows every branch and every table with symbols for what the registers and cells hold at the entry. What it cannot see is checked
by hand: the hooks `nmiHook` and `irqHook`, a store with an index or through a pointer on the direct page (only its first cell counts), and what a caller gets when
a routine takes return addresses off the stack, as the flight, the rings and the reader of packed maps do. A register that is loaded again from a cell
with the same value (`ldy currentObject`) counts as clobbered, unless the header names it after Out.

## Labels without a name

What a routine reads directly has a name. A label `data_XXXXXX` is a place that only other data point to, or a cut:

| Where | What it is | Its name is |
|---|---|---|
| `AnimStarts` | start of an animation, pointed to by the record of an enemy, a missile, a thing in the ring | the number of the animation: `anim_12` in `assets/animation/` is the entry 12 |
| `RingEntries` | a thing that can stand in the ring menu | its number in `RingEntryList` |
| `Maps`, `MapPalettes`, `SpriteTiles16` and other packed data | where a bank or a source file begins, or a part that a table names | the file in `assets/`, with the number of the map or picture |
| `StatusKinds`, `HitNumberScript` | the addresses of routines in the records of a table | the record |
| the end of each half of a bank | free bytes or the first bytes of the next pack | none |
| in the maps, behind E0:CD23 | what `Flight_BuildSkyOffsets` reads by mistake | none |
