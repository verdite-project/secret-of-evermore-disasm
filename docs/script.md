# Event scripts

What happens on a map (doors, talks, chests, cutscenes, traps, shops, the start of a fight) is written in a language of its own: 3,288
scripts, 276,645 bytes. The interpreter is the module `script` (CC:CE99-CC:F220, `db/modules/script/`). It runs up to 20 scripts side by
side, as **tasks**.

- [A script file](#a-script-file)
- [What starts a script](#what-starts-a-script)
- [Tasks: turns and waiting](#tasks-turns-and-waiting)
- [Variables and flags](#variables-and-flags)
- [Names](#names)
- [Expressions](#expressions)
- [Jumps, calls, arguments](#jumps-calls-arguments)
- [Objects](#objects)
- [Map objects, camera, screen](#map-objects-camera-screen)
- [Things that are found](#things-that-are-found)
- [Record of a task](#record-of-a-task)
- [Bytes](#bytes)

The commands one by one: [script-commands.md](script-commands.md). The files, how they are built, and what limits an edit:
[formats/script.md](formats/script.md). The numbers in this text come from

    python tools/formats/script/cli.py stats
    python tools/formats/script/handlers.py       the table of the commands against the code of the interpreter

## A script file

`python tools/formats/script/cli.py extract` writes `assets/script/`: one file for each map, `common.txt` for the scripts of all maps,
`tables.txt` for the tables. A made-up example:

```
; a chest: nothing the second time
Zoo_OpenChest:
    if (flag[$2270.0]) goto L1
    giftItem = ITEM_WATER
    giftObject := 4
    call Gift_OpenChest()
    unless (giftTaken) goto L1
    flag[$2270.0] = 1
    start Zoo_StareAt(boy, 30)
L1:
    end

Zoo_StareAt:
    s16[local+$04] = 0
L2:
    sleep s16[local+$02]
    face self, s16[local+$00]
    s16[local+$04] = s16[local+$04] + 1
    if (s16[local+$04] < 10) goto L2
    end
```

A line is a label, a command, or both parts of a jump. A command is a name and its parameters with commas between them; the commands for
jumps, calls and storing have their own form. Numbers are decimal or `$` and hexadecimal. A semicolon starts a comment.

## What starts a script

| | Where | Start |
|---|---|---|
| start of the game | `start_script` in `tables.txt` | `Task_StartFirst` |
| a map is entered | `map` line in `tables.txt`; belongs to the player's object | `Task_StartMapScript` |
| the player steps on an area | list of the map, `..._step_NN` | `Task_Start` |
| the player presses B in front of an area | list of the map, `..._look_NN` | `Task_Start` |
| something happens to an object | `on_talk`, `on_event` | `Task_StartObjectScript` |
| something the engine does | `on_event` with `ON_LOOT` to `ON_ESCAPE` in place of an object | `Task_Start` |
| another script | `start`, `call` | `Task_Create` |

2,471 places start a script, each a different one; 817 more are only called by their address.

**Areas.** The header of a map (address in the table at DF:FDE7, 4 bytes for each map) has from byte 13 on two lists: the areas to step on
and the areas to look at. Each is a word with the length in bytes, then 6 bytes for each area: y1, x1, y2, x2 (cells of 16 pixels; y2 and x2
are the first ones outside), and the place of its script in the script table. The script of an area to step on runs once: `stepArea` keeps
its place in the table, and only another area starts something again. Of the 1,917 scripts of areas 910 are for steps, 1,007 for looking.

**Events of an object.** `on_event who, events, script`; `on_talk` is the same with 64.

| Bit | Event |
|---|---|
| 64 `$40` | the player talks to it |
| 256 `$100` | it is hit |
| 512 `$200` | its hit points are gone |
| 1024 `$400` | now: the script is started by the command itself |

In the script `events` is the bit that started it, `self` the object.

**Events of the engine.** `on_event ON_ESCAPE, 1, script`; with 0 instead of 1 the script is taken away. `ON_LOOT` takes the events of an object.

| | n | Runs |
|---|---|---|
| `ON_LOOT` | 1 | script and events for the objects that the engine makes itself: what a dead enemy leaves behind, with a chance that depends on its kind (D0:855A) |
| `ON_REVEAL`, `ON_LEVITATE`, `ON_ESCAPE` | 2, 3, 5 | when the effects of these formulas end (D1:A7B2, D1:9FCF, D1:9D4C); `self` is the object they were aimed at |
| `ON_SELECT` | 4 | Select is pressed, once, instead of the change between boy and dog |

Each new map takes away 2 to 5.

## Tasks: turns and waiting

`Task_RunAll` runs once a frame and gives each task its turn, in the order of `taskList`. In its turn a task runs commands until one of them
ends the turn. A script that never does that stops the game: a loop needs a `sleep`.

| Command | The script goes on |
|---|---|
| `yield` | in the next frame |
| `sleep n` | after n frames; 0: at once |
| `wait_for who` | when the object has ended the walk that this script gave it, or its animation. If it does neither: in the next frame |
| `wait_for 1` | when another area to step on has been reached (`stepArea` changes) |
| `wait_for 2` | when the camera stands still |
| `wait_for 256 + n` | when map object n shows the state it was given |
| `animate_wait` | when the animation is over |
| `call` | when the other script has ended; that one runs in the same turn |

A walk, an animation, a fade and the message queue go on by themselves; the commands that start them do not wait. `choice`, `shopBuy`,
`shopSell` and the screens of `enter_name`, `choose_formulas`, `save_game` and `fly` stop the whole game until the player is done.

`load_map` and `restart_map` end all tasks, also their own. Nothing behind them runs.

With 20 tasks there is no free record left, and a 21st destroys memory (`Task_Create` does not test for it).

## Variables and flags

| In a file | Bytes | Lives |
|---|---|---|
| `s16[$2258]` to `$2833` | saved | until the end of the game; the save file has only `$2258-$22E9`, `$22FF-$235A`, `$2361-$238C` and `$2513-$2532` ([menus.md](menus.md#a-saved-game)) |
| `s16[$2834]` to `$28FB` | temporary | until the next map |
| `s16[local+$00]` to `$3F` | in the task | until the script ends |

A variable is a word (`s16`, `u16`) or a byte (`s8`, `u8`); s and u say how it is compared and divided. `flag[$22EA.0]` is bit 0 of a
byte. Variables that the engine reads or writes stand in `db/script/names.txt` first; those marked "for the next ..." are set back by the command they
change.

## Names

The names in the script files stand in `db/script/`. Change them there: after the next build all files have the new name, edited ones after
`python tools/assettree.py migrate`.

| File in `db/script/` | |
|---|---|
| `names.txt` | variables, flags and fields that all worlds use |
| `names/things.txt` | what the players own and know: a cell for each ingredient, weapon, charm, formula |
| `names/<region>.txt` | variables and flags of one part of the story. Behind a line `[map_3B map_3C]` they are valid only in the files of these maps, for the cells from $2834 on that each map uses in its own way. `map_0A` means its second part as well |
| `labels/<file>.txt` | scripts: `D4:8123 Village_TalkToFireEyes`; lines with `;` in front of it stand above the script |
| `maps.txt` | the maps, with the region and what is there; in scripts `MAP_FIRE_EYES_VILLAGE` |
| `constants.txt` | numbers in the commands that take them: `KIND_`, `ITEM_`, `GOOD_`, `FORMULA_`, `PURSE_`, `SOUND_`, `ERA_`, `WEAPON_`, `ARRIVE_`, `ON_`, `EVENT_`, `OBJ_`, `SET_`, `FACE_`, `PLAY_` |

Songs have the names of `tools/formats/sound/songs.txt` (`SONG_DEFEAT`). A script may have the number or the name of a constant; the bytes are the
same. A variable that the engine reads or writes has the name of the engine (`db/modules/*/ram.txt`; `tools/formats/script/cellnames.py` compares them). A name used twice, a cell, number or script named twice, a line that cannot be read and a name for a place that is no script are errors
with file and line.

**Style.** Names are English and say what a thing does in the story, not how.

- **Scripts** are `Place_VerbNoun`. The place is short and the same for all scripts of a map (`Village_`, `Graveyard_`), or it is a person or thing
  in scripts that several maps use (`Gift_OpenChest`). The same verb for the same act: `_Enter` runs when the map is entered, `_GoToSwamp` leaves for
  another map, `_TalkTo...` belongs to a person, `_Find...` is a thing on the ground, `_Open...Chest` a chest, `_Defeat...` runs when
  an enemy dies. Several of one sort get a number at the end, in the order of the file: `Village_FindWater2`.
- **Flags** are a statement that is true when they are set: `thraxxBeaten`, `villageWater2Found`, `villageWaxTaken` (from a chest), `metStrongHeart`.
- **Variables** are a noun: `shopkeeper`, `lightRadius`.
- **Constants** are `GROUP_NAME`.
- A comment tells what the name does not: a condition, an order, an oddity. It quotes no text of the game.
- What is not clear keeps its number.

Tools for this work:

    python tools/game/proposenames.py 38 Jungle   names for the scripts of map $38 that only enter, leave, find or open, and for their flags
    python tools/game/mapscripts.py               its commands: maps, way, scripts, who, exits, text, flags, calls, unnamed
    python tools/formats/script/cli.py name LIST  puts lines `<name now> <new name> ; comment` into the right files of labels/

## Expressions

As in C, from the weakest to the strongest: `||`, `&&`, `|`, `^`, `&`, `==` `!=`, `<` `<=` `>` `>=`, `<<` `>>`, `+` `-`, `*` `/`, then `!`
`~` `-` in front of a value, and brackets. Differences to C:

- All values are 16 bits, and each remembers whether it is signed. A signed and an unsigned value compare as the numbers they are.
- `/` takes only the low byte of the divisor.
- `x << 0` and `x >> 0` are 0.
- `&&` and `||` always work out both sides.
- An assignment is a command, not a value.

| Value | |
|---|---|
| `self` | object the script belongs to |
| `boy`, `dog` | |
| `player`, `partner` | the one the player moves, and the other one |
| `lastSpawned` | object that the last `spawn` made. It stays until `release` or `remove` |
| `events` | see above |
| `dogIsPlayer` | 1 or 0 |
| `frames`, `framesHigh` | clock of the game, 32 bits |
| `randomWord`, `random(n)` | 0-65535; 0 to n-1 |
| `alive(who)` | 1 or 0 |
| `choice(n)` | the player picks one of the marks `{choice}` of the text in the message window: 0 for the first; the hand starts at mark n |
| `shopBuy(who)`, `shopSell(who)` | ring menu around an object; how it was left: 0, 1, 2 (3) |
| `word(a)`, `byte(a)` | work RAM. With an object: `word(boy + .xPos)` |

In the bytes an expression is a stack machine: a value, `push`, the other value, an operation. The operands of a chain of additions can only
stand in one order, so the text gives back the same bytes.

## Jumps, calls, arguments

`goto`, `if (...) goto`, `unless (...) goto` reach any place of the 276 KB, so scripts can share their ends; the files have a label at such a
place. `call name(1, boy)` runs a script and waits for it, `start name(1, boy)` lets it run beside this one. Up to ten arguments
arrive as `local+$00`, `$02`, ... A script has no result; the scripts of the game use variables for that. Both kinds of new
task belong to the same object as this one.

A script has a number when it stands in the script table: 1,917 scripts of areas and 427 numbered ones (`script_000` to `script_1AA` as long as they have no better name).
`on_talk` and `on_event` can only name those. For `call` the builder picks the shortest of eight encodings, as the makers of the game did.

## Objects

An object is a person, an enemy, a chest: 30 records, `Object` in `db/global/structs.txt`. `spawn_tile kind, flags, x, y` makes one, `on_talk
lastSpawned, script` gives it a script. An object that a script holds has bit $20 of its flags set:

| | |
|---|---|
| `stop_object who` | takes it away from the player or its own behaviour |
| `free_object who` | gives it back |
| `walk_...` | goes round obstacles |
| `move_...` | goes straight on, through everything |
| `teleport` | puts it there; `teleportLevel` before it for another height |
| `step_by` | some pixels at once; `stepDone` tells whether there was room |

`_to` is followed by a place, `_by` by a distance; `_tile` places are numbers of 8-pixel tiles.

Directions: 0 up, 4 right, 8 down, 12 left.

**Modes of `animate`** (`ScriptAnimateModes`, by the third parameter):

| Mode | Effect |
|---|---|
| 0 | bits of the other modes cleared; an animation that runs already is not started again |
| 2 | bit $200 of `flags2` |
| 4 | bit $100 of `flags2` |
| 6 | bit $2000 of `flags` |
| 8 | starts it again even if it runs |
| 10 | bit $0001 of `flags` |

Animations have a script language of their own: [formats/animation.md](formats/animation.md). When one ends (D0:83AC) the object keeps the last picture with $200, begins anew with $100, and goes back to its own behaviour with
neither.

**Modes of `set_mode`** (`ScriptModes`): 0-14 are the eight directions; then pairs that set and clear one bit:

| Set | Clear | Bit | Set | Clear | Bit |
|---|---|---|---|---|---|
| 18 | 16 | `flags` $4000 | 40 | 42 | `flags2` $C000 |
| 20 | 22 | `flags` $0002 | 44 | 46 | `flags3` $0020 |
| 26 | 24 | `flags2` $1000 | 48 | 50 | `flags3` $0040 |
| 28 | 30 | `flags2` $4000 | 52 | 54 | `flags3` $0800 |
| 32 | 34 | `flags` $0400 | 36 | 38 | `flags` $0080 |

18 and 20 also forget the damage that waits.

## Map objects, camera, screen

**Map objects** are parts of the map with several looks: doors, chests, switches. `set_map_object n, state` gives number n of this map a
state; a number that is too large means the last one, so 99 or 127 is "open". The engine changes the picture bit by bit
(`mapObjectGoal`, `mapObjectState`).

**Camera.** It follows the player as long as `cameraGoalX` is negative. A script moves it with `cameraGoalX`, `cameraGoalY` and
`cameraSpeed`, then `wait_for 2`. `scrollMinX` to `scrollMaxY` are the part of the map it may show.

**Texts.** The number behind `print` and `notify` is that of the text. `print` writes into a window that `open_message` or
`open_window` has opened. `notify` puts a text into the queue of the short messages, which opens its own window when no other is there.

## Things that are found

Chests, gifts and the loot of enemies go through the scripts `Gift_...` and `Loot_...` in `common.txt`. Before the call: `giftItem`, and `giftExtra` for
more than one piece or `giftAmount` for money. After it `giftTaken` tells whether there was room.

| `giftItem` | Counter |
|---|---|
| 0, 1 | nothing, money into the purse `purse` |
| $0101 | flag $2261.6 |
| $0200-$0215 | 7E:22FF-7E:2314 |
| $0401-$0428 | 7E:231D-7E:2344 |
| $0800-$0807 | 7E:2315-7E:231C |

`Loot_Choose` picks one of three things by `lootChance1` to `lootChance3`.

## Record of a task

20 records of 79 bytes at 7E:28FC (`tasks`, struct `ScriptTask`). `taskList` (7E:2F28) holds their addresses in the order of their turns.

| Offset | Size | |
|---|---|---|
| +$00 | 3 | next command |
| +$03 | 2 | state |
| +$05 | 4 | what the state waits for |
| +$09 | 2 | `events` |
| +$0B | 2 | task that called this one, 0 = none |
| +$0D | 2 | `self` |
| +$0F | 64 | `local+$00` to `$3F`; the arguments first |

| State | Handler | Goes on when |
|---|---|---|
| 0 | | the record is free |
| 2 | `Task_Run` | at once |
| 4 | `Task_WaitTime` | `frameClock` has reached the time |
| 6 | `Task_WaitReason` | an event of the mask has come: $10 the walk is over, $20 the animation |
| 8 | `Task_WaitStepArea` | `stepArea` is another one |
| $A | `Task_WaitMapObject` | the map object shows its state |
| $C | `Task_WaitCamera` | the camera stands still |

A task that calls another one leaves `taskList`; the new one gets its place, and gives it back when it ends. Each object counts the tasks that
refer to it (`Object::scriptRefs`): the engine does not reuse the record of an object before the count is 0.

## Bytes

A script starts at any byte. Each command is its number (0-$C2) and its parameters; the address of a script is one number of 24 bits, v,
that means bank $92 + v / $8000, address $8000 + v % $8000. So the scripts fill the upper halves of the banks D2 to DB without a gap, and a
script can run over the edge of a bank.

| Address | |
|---|---|
| D2:8000 | place of the script table (word), map at the start of the game, a word nothing reads, map of the demo |
| D2:8008 | place of the numbered scripts in the table, place of the map records |
| D2:800C | address of the script at the start of the game; behind it 10 bytes nothing reads |
| D2:8019 | 127 map records of 5 bytes: a word (0-4), address of the script. `Task_StartMapScript` reads the address |
| D2:8294 | script table: 2,344 addresses. A place in it is 3 * number |
| D2:9E0C | scripts, up to DB:E385 |

An expression is a row of operations; bit 7 marks the last one. $30-$3F are the numbers 0 to 15, $40-$4F -16 to -1, $60-$6F 16 to 31,
the others are in `tools/formats/script/commands.txt`.

Of the 276,645 bytes 274,247 are in 64,839 commands that can be reached. The other 2,398: 623 times an `end` and 32 times a `goto` behind a
command that never goes on, and 34 pieces with commands (1,679 bytes) that no script, table or map names. In the files they stand
behind `; not reached:`. 136 of the 168 commands are in use.
