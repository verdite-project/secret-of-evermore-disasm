# A tour of the source

Six walks through the real code: from the reset to the title, one frame, one map, one enemy, one script, one formula. You need to know a programming language, but not
the 65816. Each walk ends with a small change that you make, build and look at. Words such as *task*, *block* or *charge* are explained in the
[glossary](glossary.md).

- [Before you start](#before-you-start)
- [Ten things about the processor](#ten-things-about-the-processor)
- [1. From the reset to the title](#1-from-the-reset-to-the-title)
- [2. One frame](#2-one-frame)
- [3. One map](#3-one-map)
- [4. One enemy](#4-one-enemy)
- [5. One script](#5-one-script)
- [6. One formula](#6-one-formula)
- [Where to go from here](#where-to-go-from-here)

## Before you start

Build the original once, as the [README](../README.md#build) says. After it the source is in `build/x/src` and the data in `assets/`. All paths of source files below
start at `build/x/src`. To read one routine, use its name:

    python tools/show.py Main_RunFrame

It prints the comment, who calls it, and the code with addresses.

For the changes, make a copy of the data. Your own copy stays yours; the next build does not write over it.

    cp -r assets build/edit

This command makes a changed game, `build/x-mod/evermore.sfc`, from the copy. It ends with `MOD BUILD OK`:

    python tools/build.py --build-dir build/x-mod --mod --assets build/edit

Walks 3 to 6 begin with a new copy. The game takes its random numbers from everything that has happened since the start, so with an older change still in it the enemies would go other ways than
the text says. For your own work the changes may stay together.

You can play that file in any emulator. The walks use the emulator of the project, because it plays the same buttons each time and saves pictures (only Windows;
`python tools/emu/setup.py` once). Walks 2 to 6 begin at a saved game. These commands make two of them: one in a clearing in the jungle, one on the
path to the swamp.

    python tools/game/saveslot.py example build/clearing.srm
    python tools/game/saveslot.py set build/clearing.srm 1 variables234A=6300000000000000000000000000000000
    python tools/game/saveslot.py example build/path.srm
    python tools/game/saveslot.py set build/path.srm 1 'mapNumber=$66' setFormulas=1EFFFFFFFFFFFFFFFF

(The first `set` lets the boy carry more of the thing that he will find. The second one gives the map, and puts one formula on the ring.) Now play both with the
original:

    python tools/emu/run.py --rom baserom.sfc --inputs inputs/tour_clearing.inp --sram build/clearing.srm --name clearing --shot-every 20
    python tools/emu/run.py --rom baserom.sfc --inputs inputs/tour_path.inp --sram build/path.srm --name path --shot-every 20

The pictures are in `build/emu/runs/clearing/shots` and `build/emu/runs/path/shots`; `f001900.png` is frame 1900. Keep them, to compare.

## Ten things about the processor

1. **Three registers.** `A` is for arithmetic, `X` and `Y` are for indexes. There are no others for data, so nearly everything lives in memory. A comment above each routine
   says what comes in and goes out, and which registers and cells it *clobbers*, which means: they hold something else afterwards.
2. **Register widths.** `A` has 8 or 16 bits, and so have `X` and `Y` together. `rep #$20` makes `A` 16 bits wide, `sep #$20` 8 bits; `$10` is for `X` and `Y`, `$30` for
   all. The same instruction then reads one byte or two. `.a16`, `.a8`, `.i16`, `.i8` tell the assembler which width is on; they make no code. Most of this game
   runs with 16 bits.
3. **Banks.** An address has 24 bits: a bank (8 bits) and a place in it (16 bits). `CE:E41E` is the place $E41E in bank $CE. The work RAM is the banks $7E and $7F. The ROM is
   seen in the banks $C0 to $EF, and its upper halves once more in $80 to $AF. The code runs there.
4. **DB**, the data bank register, says in which bank a 16-bit address lies. The three instructions `phb`, `phk`, `plb` at the start of a routine mean: keep the old DB, and use the bank
   of this code. `pea $7E7E`, `plb`, `plb` sets it to the work RAM. The low 8 KB of the work RAM are also seen in the banks $80 to $AF.
5. **Direct page.** The first 256 bytes of RAM can be reached with an address of one byte, which is shorter and faster. The game uses them like more registers: for
   arguments, and as scratch cells.
6. **`z:`, `a:`, `f:`** before an address say how long it is: one byte (direct page), two bytes (in DB), three bytes (with its bank).
7. **Pointers.** `lda [scriptPtr],y` reads through a pointer of three bytes that lies in the direct page, at a distance of `Y`.
   `lda a:Object::hitPoints,y` reads a field of a record: `Y` is the address of the record, the name is the distance of the field.
8. **Calls.** `jsr` and `rts` stay in the bank, `jsl` and `rtl` go anywhere. `jmp (Table,x)` jumps through a table; this is the `switch` of the time.
9. **Carry** is a flag of one bit that `cmp`, `adc` and `sbc` set. Many routines give their answer in it: yes or no. `bcc` branches when it is 0, `bcs` when it is 1.
10. **Multiply and divide** are not instructions of the processor. They are done by writing to hardware registers (`WRMPYA`, `WRDIVL`) and reading the result a little later (`RDMPYL`, `RDDIVL`).
    That is why you find a `bra` to the next line and a `nop` in front of the read: they only wait.

## 1. From the reset to the title

| Step | File | What it does |
|---|---|---|
| `Vector_Reset` | `system/boot.s` | the first instruction. The processor starts as an old 8-bit 6502; `clc`, `xce` make it a 65816. A jump goes to the same code in bank $80, where the ROM is read faster. The stack begins at $1FFF |
| `Reset_Start` | `system/boot.s` | sets the hardware registers, fills video RAM and work RAM with zeros by DMA (a copy made by the hardware). Then it sends the sound program to the sound CPU (`Sound_UploadLoader`, `Sound_StartDriver`), and shows the first screen (`Splash_Show`). At the end it switches on the interrupt of the vertical blank |
| `Main_Start` | `system/main.s` | the main program. Looks for saved games (`SaveSlot_FindValid`) |
| `Intro_Play` | `splash/splash.s` | sets all variables to the start of a game (`Game_ResetState`), writes a number to `mapNumber`, and calls `Main_PlayMap` |
| `Main_PlayMap` | `main/main_loop.s` | plays that map until a script says that it is over: walks 2 and 3 |

So the title is no program of its own. **It is a map like the others**, with the number $61. What you see (the slow way up the building, the flashes, the name) is
the script `Title_Enter` in `assets/script/map_61.txt`. The number comes from the line `demo_map` in `assets/script/tables.txt`; `start_map` beside it is the map where a new game begins.
When `Intro_Play` comes back, `Main_PlayIntro` shows the screen for the name or the list of the saved games, and calls `Main_PlayMap` again with the first map of the game.

*To know here:* `Vector_Reset` begins in emulation mode with 8-bit registers, so `rep #$30` comes early. `jml $800000 | (label)` means: the same place, seen in bank $80.

### Change: a faster way to the title

`Title_Enter` moves the camera with `cameraSpeed = 16`. The unit is 1/16 pixel a frame.

    sed -i 's/cameraSpeed = 16$/cameraSpeed = 31/' build/edit/script/map_61.txt
    python tools/build.py --build-dir build/x-mod --mod --assets build/edit
    python tools/emu/run.py --rom build/x-mod/evermore.sfc --frames 2400 --name title --shot-every 100

**What you see:** the camera goes nearly twice as fast. The name is complete at frame 1300; in the original the camera is still on its way then, and the name is there at 1800.

Why 31, and not 64? A script stores a number up to 31 in one byte, a larger one in two or three. The bank of this script is full to the last byte, and with 64 the build says
`area BANK_92 has no room`. [formats/script.md](formats/script.md#changing-a-script) tells how to win room.

## 2. One frame

`Main_PlayMap` loads the map, starts its script, and then repeats: open the ring menu if somebody asked for it, call `Main_RunFrame`, and look at `stateFlags22EA` to see
whether the script has ended the map.

`Main_RunFrame` (`main/main_loop.s`) is the best place to begin reading. It is a list of calls. The most important ones, in their order:

| Call | File | What it does |
|---|---|---|
| `Buttons_CheckSequences` | `system/` | looks for secret orders of buttons |
| `Task_RunAll` | `script/scheduler.s` | lets each running script go on until it waits: walk 5 |
| `Object_StepAll` | `actor/actor_list.s` | moves each person, enemy and thing: walk 4 |
| `Screen_StepFade`, `StatusBar_Step` | | brightness; the bars with the hit points |
| `Map_StepFrame` | `map/` | camera, new edges of the map, moving parts, colours |
| `Object_DrawAll` | `actor/` | writes the pictures of all objects to the list of sprites |
| `Effect_StepAll`, `Missile_DrawAll`, `HitNumber_StepAll`, `Message_Step` | | formulas, thrown things, the numbers of a hit, short messages |
| `Sprite_FinishList` | `sprite/` | the list is ready: sets `spritesReady` |
| `Path_UseSpareTime` | `actor/path.s` | waits for the end of the frame. While it waits, it looks for the ways of the enemies |

This code only writes to RAM. The picture itself may be changed only in the **vertical blank**, the short time in which the television draws nothing. The hardware then interrupts the program and
calls `Vector_Nmi` (`system/boot.s`). It copies what the frame has prepared: sprites and their pictures, scroll positions, the queues of colours (`cgramQueue`) and of video data
(`vramQueue`). It also reads the pads. 60 times a second.

*To know here:* an interrupt can come between any two instructions, so `Vector_Nmi` first keeps all registers. `spritesReady` and `vramLock` are the agreement between both sides: a list that is
not finished is not copied.

### Change: everything moves twice as fast

This is a change of the **code**, so `assets/` does not help. `build/x/src` is written again by each build, therefore you work on a copy of it:

    python tools/game/assemble.py copy build/x build/code
    sed -i 's/jsl LightCircle_Step$/jsl Object_StepAll/' build/code/src/main/main_loop.s
    python tools/game/assemble.py build build/code
    python tools/emu/run.py --rom build/code/evermore.sfc --inputs inputs/tour_clearing.inp --sram build/clearing.srm --name fast --shot-every 20

The call of `LightCircle_Step` (the light in dark places) becomes a second call of `Object_StepAll`. Both take four bytes. This matters: the bank is full, so
code that you add has to replace other code of the same bank. The tool says that 7 bytes differ from the original: three of the address, four of the checksum.

**What you see:** with the same buttons the boy goes twice as far. At frame 2020 he has passed the dog, where he only comes near it in the original. At frame 2140 he is in the
village; in the original the screen is still black then. The message at frame 1720 stays as long as before, because `Message_Step` is called once.

## 3. One map

In `inputs/tour_clearing.inp` the boy leaves the clearing (map $26) to the right and comes to the village (map $25).

| Step | File | In and out |
|---|---|---|
| `Trigger_Step` | `actor/walk.s` | at the end of `Object_StepAll`. In: the place of the boy. It takes the list `stepTriggers` of the map |
| `Trigger_Find` | `actor/walk.s` | pixels / 16 = blocks. Looks through rectangles of 6 bytes (y, x, y, x, script) for one that holds the place. Out: `X` = the script |
| `Task_Start` | `tasks/start.s` | makes a task for this script |
| `HiddenClearing_GoToVillage` | `assets/script/map_26.txt` | next frame: the boy walks out of the picture, then `load_map 1, 47, MAP_FIRE_EYES_VILLAGE`: place in units of 8 pixels, and the map |
| `Script_LoadMap` | `script/commands.s` | the code of this command. Screen off, tasks and objects of the old map away, number to `mapNumber`, `Map_Load`, both players to their place (`Player_PlaceBoth`), `Task_StartMapScript` |
| `Map_Load` | `map/load.s` | the pointer from the table `Maps` goes to `mapHeader`. From this record come: size and scrolling, triggers, colours (`Palette_LoadMap`), cells and blocks (`Data_Unpack`, to bank $7F), pictures of the tiles (`Map_UploadTiles`), animated tiles (`TileAnim_Load`) |
| `Village_Enter` | `assets/script/map_25.txt` | puts the persons and things on the map, starts the music, `fade_in` |
| `Map_StepFrame` | `map/` | from now on, in each frame: moves the camera and draws the rows and columns that come into the picture |

A map is made of **blocks** of 16 x 16 pixels. A cell of the map holds the address of a block, and a block holds the tile in front, the tile behind, and a word with wall, height and flags. So one
read answers both "what is drawn here" and "can one stand here".

*To know here:* `lda [mapHeader],y` reads the record in another bank, while DB stays where the variables are. The record for blocks has 6 bytes in the ROM and 8 in RAM; that is the division by 3 with `WRDIVL`
and `WRDIVB`. During all this `Vector_Nmi` keeps away from the video RAM, because `vramLock` is set.

### Change: another ground for the village

`assets/maps/map_25/map.txt` holds the line `palettes`: which seven sets of 16 colours the tiles use. Its second number is the ground. Give it the colours of the fourth:

    rm -rf build/edit; cp -r assets build/edit
    sed -i 's/^palettes  144 32 /palettes  144 146 /' build/edit/maps/map_25/map.txt
    python tools/build.py --build-dir build/x-mod --mod --assets build/edit
    python tools/emu/run.py --rom build/x-mod/evermore.sfc --inputs inputs/tour_clearing.inp --sram build/clearing.srm --name village --shot-every 20

**What you see:** from frame 2180 the ground of the village shines in yellow, white and blue. Trees, huts and persons are as before.

To change the map itself, open `build/edit/maps/map_25/map.tmx` in the map editor [Tiled](https://www.mapeditor.org). Change `BG1` and `BG2` for the picture, and `solid` for the walls. The boy comes in at the left
edge, in row 23. A piece that is copied in all six layers keeps its walls. More: [formats/maps.md](formats/maps.md#editing).

## 4. One enemy

`SwampPath_Enter` in `assets/script/map_66.txt` puts frogs of the kind `KIND_FRIPPO` on the path to the swamp. In `inputs/tour_path.inp` one of them comes to the boy, who strikes at it.

Each thing on the map is a record `Object` in RAM. Its fields are in `include/structs.inc`. What all frogs have in common (hit points, attack, speed, animations) is a record `ObjectKind` in the ROM; `Object::kind` points to it.

**It walks:**

| Step | File | What it does |
|---|---|---|
| `Object_StepAll` | `actor/actor_list.s` | for each active object: falling, damage, then the next two lines |
| `Object_Think` | `player/control.s` | fills the charge, then jumps through the table `ObjectPrograms`. The kind says which program; the players have two of their own |
| `Enemy_Think` | `ai/enemy.s` | the program of most enemies. Too far from home: go back. No foe: look for one (`Enemy_ChoosePlayer`). Else `Enemy_Fight` |
| `Enemy_Fight` | `ai/enemy.s` | charge not full: keep away (`Fighter_BackOff`). Foe in reach (`Fighter_InReach`, answer in the carry): strike. Else go to it (`Fighter_Approach`), along a path from `actor/path.s` |
| `Anim_Run` | `actor/animation.s` | plays the animation that the program has chosen: a small script with pictures, times and steps |
| `AnimCommand_WalkBy` | `actor/animation.s` | the command `walk_by` in it: a step. `Walk_Test` (`actor/walk.s`) looks at the block in front |

The program only **decides**; the animation **moves**. A frog hops because its walking animation has steps between pictures of a jump.

**It is hit:**

| Step | File | What it does |
|---|---|---|
| `Player_ControlBoy` | `player/control.s` | button B: talk to somebody? look at something? If neither, the animation of the weapon |
| `AnimCommand_Hit` | `actor/animation.s` | the command `hit` in that animation: now the weapon is at its farthest point |
| `Attack_HitWithType` | `battle/damage.s` | looks for targets in the area of the weapon |
| `Attack_Test` | `battle/damage.s` | hit or miss, by the hit rate of the attacker, the evade value of the target and a random number. Out: carry = hit |
| `Damage_FromAttacker` | `battle/damage.s` | attack of the weapon by its charge, less a quarter of the defence of the target |
| `Damage_Spread` | `battle/damage.s` | makes it a little random; at least 1 |
| `Damage_Add` | `battle/damage.s` | In: `A` = damage, `Y` = object. Adds it to `Object::damage`; nothing is lost yet |
| `Object_TakeDamage` | `battle/apply_damage.s` | in one of the next frames: subtracts it from `Object::hitPoints`, starts the number (`HitNumber_Show`) and the animation `hit`, or `death` |

*To know here:* the program of the frog gets `Y` = its own record. `Y` is an address of 16 bits, so DB must be $7E, and it is. The record of the kind is in another bank: `lda f:$8E0000+ObjectKind::attackRange,x`.

### Change: a frog without defence

`assets/stats/kinds.txt` has a paragraph for each kind. Take the defence away from this one:

    rm -rf build/edit; cp -r assets build/edit
    sed -i '/^record 99 /,/^$/ s/ defense=[0-9]*/ defense=0/' build/edit/stats/kinds.txt
    python tools/build.py --build-dir build/x-mod --mod --assets build/edit
    python tools/emu/run.py --rom build/x-mod/evermore.sfc --inputs inputs/tour_path.inp --sram build/path.srm --name frog --shot-every 20

**What you see:** at frame 1940 the number over the frog is 16. In the original it is 2. With `--watch 7E4163:2` the run also writes the hit points of this frog for each frame, to
`build/emu/runs/frog/watch.tsv`.

## 5. One script

In the clearing the boy stands before a gourd, you press B, and a message says what he has found.

| Step | File | What it does |
|---|---|---|
| `Player_ControlBoy` | `player/control.s` | B is pressed, nobody to talk to; the block in front has the flag for look triggers |
| `Trigger_Look`, `Trigger_Find` | `actor/walk.s` | as in walk 3, but with the list `lookTriggers` and the place in front of the boy |
| `Task_Start` | `tasks/start.s` | In: `X` = number of the script * 3, `Y` = object or 0. Reads the address of the script from `ScriptTables`, takes a free record `Task`, and puts it at the end of `taskList` |
| `Task_RunAll`, `Task_Run` | `script/scheduler.s` | in the next frame: the interpreter |
| `HiddenClearing_OpenCharmChest` | `assets/script/map_26.txt` | the script. It says what is in the gourd (`giftItem`) and which part of the map the gourd is (`giftObject`), and calls the next one |
| `Gift_OpenChest` | `assets/script/common.txt` | the same for all gourds and chests: stop the boy, open the thing, count the item (`Gift_Add`), tell it (`Gift_PrintFound`) |
| `Script_Notify` | `script/commands.s` | the command `notify`: number of a text |
| `Text_FindForQueue` | `window/text_lookup.s` | In: `A` = number of the text * 3. Finds it in `TextDirectory` and unpacks it. Out: `textPtr` |
| `Message_Add` | `window/messages.s` | puts `textPtr` into `messageQueue` |
| `Message_Step` | `window/messages.s` | later in the same frame, from `Main_RunFrame`: opens `messageWindow` at the bottom of the screen, prints the text (`Text_Print`), and closes it after 120 frames, or 60 when more texts wait |

The interpreter is only a few lines. `Task_Run` reads one byte at `scriptPtr`, doubles it, and calls the routine in the table `ScriptCommands`. That routine reads its own parameters. It comes back with the carry set for
"go on with the next command", or clear for "enough for this frame". This is how twenty scripts can run side by side without threads.

*To know here:* a byte is read with 16-bit registers, so two bytes come; `and #$00FF` takes the second one away. You will see this pair everywhere.

### Change: something else in the gourd

    rm -rf build/edit; cp -r assets build/edit
    sed -i '/^HiddenClearing_OpenCharmChest/,/^L6/ s/ITEM_CALL_BEAD/ITEM_CLAY/' build/edit/script/map_26.txt
    python tools/build.py --build-dir build/x-mod --mod --assets build/edit
    python tools/emu/run.py --rom build/x-mod/evermore.sfc --inputs inputs/tour_clearing.inp --sram build/clearing.srm --name gourd --shot-every 20

**What you see:** at frame 1720 the message names clay, and the boy has it: look at the ingredients in the ring. The names of all items are in `db/script/constants.txt`. The words of the message are in `assets/text/`; the number behind
`notify` leads to them ([formats/text.md](formats/text.md)).

## 6. One formula

At the end of `inputs/tour_path.inp` the boy opens the ring (Y), chooses the ring of the formulas, and casts Flash at a flower.

| Step | File | What it does |
|---|---|---|
| `Ring_Run` | `ring/ring.s` | the ring menu. `Main_PlayMap` opens it between two frames; the game stands still until it is closed |
| `Formula_UseFlash` | `item/use_on_target.s` | found through the table `FormulaRoutines`. Most formulas share `Formula_UseOnFoes` or `Formula_UseOnFriends` |
| `Formula_CountCasts` | `item/alchemy.s` | In: `A` = 2 * number of the formula. Out: `A` = how often the ingredients suffice. Two divisions; the smaller result counts |
| `Target_Choose` | `target/target.s` | you choose. Out: carry clear, and a list of targets in the record of the effect |
| `Formula_Cast` | `item/alchemy.s` | works out the power, gives progress to the formula, takes the ingredients |
| `Effect_Start` | `effect/` | starts the script of the effect; its text is in `assets/effects/scripts.txt` |
| `Effect_StepAll` | `effect/slots.s` | from now on in each frame: the ball flies, the flash, the sound |
| `EffectCommand_Damage` | `effect/slots.s` | the command for the damage in that script. For an enemy: power * (64 - magic defence) / 64. Then `Damage_Add`, and all goes on as in walk 4 |

The formula in `Formula_Cast`, in other words:

    q     = power of the level * power of the formula / (number of targets + 1)
    power = q / 2 + a random number from 0 to q / 2

With one target the divisor is 2, with three it is 4. So the whole effect grows with the number of targets, but each target gets less.

*To know here:* the multiplication is one of two single bytes. `Formula_Cast` puts both into one word (`xba` exchanges the two bytes of `A`, `ora` adds the second one) and writes the word to `WRMPYA`: the low byte goes there, the high byte to
`WRMPYB` behind it, which starts the multiplication.

### Change: a stronger Flash

    rm -rf build/edit; cp -r assets build/edit
    sed -i '/^formula 15 /,/^$/ s/ power=[0-9]*/ power=100/' build/edit/stats/formulas.txt
    python tools/build.py --build-dir build/x-mod --mod --assets build/edit
    python tools/emu/run.py --rom build/x-mod/evermore.sfc --inputs inputs/tour_path.inp --sram build/path.srm --name flash --shot-every 20

**What you see:** the ball flies as before and bursts at frame 2220. At frame 2300 the number is about four times as large as in the original, more than the flower has. At frame 2340 the flower is gone.

## Where to go from here

[README.md](README.md) lists all pages, by what you want to do. To throw your changes away, delete `build/edit`, `build/x-mod` and `build/code`; nothing of the project was changed.
