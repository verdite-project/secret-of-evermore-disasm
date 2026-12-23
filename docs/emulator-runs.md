# Runs of the game under the emulator

What there is to run, how it is run, and what the runs have proved. The tools are described in the toolkit (`docs/emulator.md` there); the
plug-in for this game is `tools/game/emu.py`, and its first lines say how each action works. Everything below works from the tracked files and the ROM.

## Work RAM that the runs rely on

Addresses are in bank 7E. "Word" is 16 bits.

| place | meaning | evidence |
|---|---|---|
| `$0ADB` | number of the map, 00-7E | script command $22 (8C:DB71) stores its word there and calls the loader 90:8E90; 127 records at 92:8019 and DF:FDE7 are read with it |
| `$0106` | brightness as in INIDISP; $80: blank | 80:85D8 darkens with $8F, the end of each menu writes the target $800F to `$0B83` |
| `$0F42` | the actor the player controls: `$4E89` boy, `$4F37` dog | 8C:F1A7 exchanges the two |
| `$0F3E`, `$0F40` | boy, dog (0 when not there) | expressions $50, $51 |
| `$4E89`, `$4F37` | records of the boy and the dog, $AE bytes apart | |
| actor +$10 | flags; bit $20: a script has the actor, the pad does nothing | 8F:CD78 sets, 8F:CD4D clears (commands $2A and $2B); it is 0 from the first moment of control on |
| actor +$1A, +$1C | place in pixels, x and y | the jobs write them, the actor stands there; the picture follows |
| actor +$22 | looks to: 0 up, 4 right, 8 down, C left | 8C:DF33 |
| actor +$2A | life | HUD |
| actor +$2E | charge of the next attack: $400 full, more while B is held, up to the level of the weapon (table CF:DDB3) | 8C:F1A7, 8F:CC77 |
| actor +$5E | next in the list that begins at `$3DDF`; 29 records of $8E bytes from `$3DE5` | 8F:B1AC |
| actor +$60 | address in bank 8E of its kind (record of $4A bytes, table CE:B55A) | 8F:B0A4 |
| actor +$66, +$68 | script that belongs to it (offset in the table of command $A4) and when it starts; $40: B pressed at it | 8F:AC0E; the jobs talk to people this way |
| `$0A26`, `$0A70` | figures of boy and dog; +$0F most life (`$0A35`, `$0A7F`), +$2A level (`$0A50`) | 8F:8398; status screen |
| `$0ABA` | weapon in use, 2-1A | 8E:99D2 |
| `$2441` | weapon wanted, twice its number (1-13); 8F:9273 puts it in the hand in the next frame. FFFF: all are taken away | 8E:91E8, status screen, action `weapon` |
| `$23BF` | not 0 while the weapons are taken away. With 0 here and no weapon in `$0ABA` the boy has no valid animation, and the program is lost when he strikes | 8F:92EF; a run into it |
| `$0ADE` + 2 n | level of weapon n, 0-3; `$0B08`: of the dog's bite | 8D:86E5, 8D:8704 |
| `$0B0B`, `$0B0F` | up to which level boy and dog load up when the other one is played | action screen, 8F:CC77 |
| `$2363`, `$2443` | shape of the dog, 2-C, and the one it is to take | 8F:9273 and behind it; jobs `dog_*` show the six |
| `$0AD2`-`$0ADA` | formulas carried: 9 bytes, twice the number (0-34), bit 7: none | 8E:9AAB; jobs `formula_*` |
| `$2F98` + 2 n, `$2F52` + 2 n | level of formula n, 0-9, and the part of the next one, of 100 | 91:CCD8 |
| `$143A` | not 0 while a ring menu, or a screen opened from it, is there: its actor | 8E:A0DE sets, 8E:A39E clears |
| `$0095` | list of the ring that is shown: +0 length, +2 place in front, +4 a word for each icon. `$0810` menus, `$07EC` formulas, `$07A4` weapons, `$07C8` things, `$0834` dog, `$0BA1` a shop, `$0CD9` the beings of the call beads | tables CE:9920 and CE:998C; the profile `ring` steers by it |
| `$08EE`, `$08F0` | width and height of the map, in blocks of 16 pixels | 90:9DE8 |
| 7F:0000 on | a word for each block of the map: v; the word at 7F:(v + 4) has its form in bits 0-3 (0 free, F solid, others partly) | 90:9DE8; ways found with it were walked in `hut.inp` |
| `$0ABE`, `$0AC0`, `$0AC2`, `$0AC4` | collar, armour, helmet, arm guard worn (addresses) | 8E:922B |
| `$0AC6` + 3 n | money, 3 bytes for each of the currencies; `$2348`: the one that counts here, times 3 | 8E:8D6C (a shop takes from it) |
| `$2210`, `$2234` | names of boy and dog | the naming screen |
| `$2258` on | variables of the scripts that are saved; flag n is bit n of it | commands $0C, $14, $18; expression 5 |
| flag 048, 049 | no dog, no boy | command $2B for the other one is left out when set |
| `$2258`-`$225C` | formulas known, one bit each | 8E:9AAB opens the ring of formulas when one is set |
| `$22DA`, `$22DB` | weapons owned, from bit 1 of the first on 13 bits | 84:59A4 and 84:59C0: byte and mask for each weapon |
| `$22FF`-`$2314` | ingredients, 22 bytes, at most 99 | common script $3E: things $200-$215 |
| `$2315`-`$231C` | things to use, 8 bytes | things $800-$807 |
| `$231D`-`$2344` | armour, 40 bytes | things $401-$428 |
| `$2345`-`$2347`, `$2349` | the three kinds of shells, the one in use | 8E:9A2F |
| `$238F` | how the player comes into the next map (0-12) | common script $36 |
| `$2391`, `$2395`, `$2461` | thing found, its number, how many more | common scripts $39, $3A |
| `$2834` on | variables of the scripts of this map; empty after each change | 80:8D82 |
| `$28FC` | 20 script records of $4F bytes: +0 next command (3 bytes), +3 state (0 free), +5 what it waits for, +$0B who started it, +$0D its actor, +$0F its own variables | 8C:CF18 |
| `$2F28`, `$86` | list of running scripts (words, 0 at the end), its length in bytes | 8C:CFFD |
| `$1436`, `$143C` | not 0 while the script machine runs; when the boy has fallen | 8C:CFFD, 8E:E45C |
| 30:6000, 30:6001 | in the save RAM: stereo or mono; the place used last. A game is written by 8D:B1D2 | 8D:D411; `story_hut`, `story_defeat` |
| `$1700`-`$1AFF` | used by nothing; the actions of the jobs stand there | no operand in the code, 0 after all runs |

## Scripts

`tools/game/scripts.py` reads the scripts as far as the jobs need them: the lengths of all 195 commands (table CC:E8BD) and 112 parts of expressions (CC:F041). From the
127 maps it reaches 55,601 commands and meets none that does not exist. `python tools/game/scripts.py entries` prints each place where a
script sends the player to another map: 123 of the 127 maps have one (not 15, 31, 53, 61).

## Input scripts

| file | frames | what happens |
|---|---|---|
| `power_on.inp`, `explore.inp` | | title and first pictures; buttons at random |
| `start.inp` | 13,544 | power-on, name, opening, first moment of control in map 46; saves the state `control` |
| `hut.inp` | 20,817 | from there: walking, the bazooka, a fight with two guards, the landing, the jungle, the raptors, the healer's hut, the game saved in place 1, gourds, the ring menus, a thing used, all six screens of the ring, the dog's ring, the change to the dog and back |
| `play.inp` | 34,370 | `start.inp` and `hut.inp` |
| `load.inp` | 1,680 | from power-on, with a save RAM: the game in place 1 is loaded |

They use the pad only. `python tools/emu/run.py --inputs inputs/play.inp --out build/emu/runs/play` plays them all; the save RAM it leaves
goes to `load.inp` with `--sram`.

## Jobs

`python tools/emu/joblists/make.py` writes the lists; it says what each one is. The start states are made on every ROM:

    python tools/emu/mkstate.py --rom baserom.sfc --states build/cmp/states/base          (1 minute)
    python tools/emu/jobcmp.py run tools/emu/joblists/maps.jsonl build/cmp/maps --states build/cmp/states --workers 6

| list | jobs | what every job has to prove |
|---|---|---|
| `story.jsonl` | 3 | control; the hut reached and the game saved; boy and dog defeated and the saved game loaded |
| `maps.jsonl` | 127 | the map is there and lit |
| `foes.jsonl` | 99 | the kind of object is there; 87 of them lose life |
| `bosses.jsonl` | 20 | the map is there, and the boss on it with life |
| `weapons.jsonl` | 38 | a foe loses life by the weapon, by the dog's bite |
| `spells.jsonl` | 58 | 35 formulas: the ring of formulas was open and the ingredients were taken; 23 of them, all that a script can cast (tables C4:5F97, C4:5FC5): the cast command ran |
| `menu.jsonl` | 29 | the ring was open; the thing was used; the screen was opened |

Nearly all jobs carry `"steady": 12, "lines": 100`. With them a ROM of another speed does the same things in the same order, which the game itself does not:

- What is left of a frame goes to steps that look for ways for the actors (8F:9821), one after the other until the next frame begins. A program that is a
  little faster or slower gives them other ways, asks for other random numbers and plays another fight. `steady` gives every pass of the main loop 12 such steps.
- Much is never reset by a change of maps: the frame counter `$0B19`, the random numbers `$0133`-`$013A`, whose turn it is in half a dozen lists (`LEFT_OVER`
  in the plug-in, with the place in the code for each), the pictures in the 128 + 96 slots for sprites, the counters of the moving tiles (`$4FE6`, `$5018`, `$504A`), the points of
  old ways (`$3BC9`, 6 places of $59 bytes). These get fixed values with the action, in the dark, and when the picture comes back.
- `lines` adds 100 lines without a picture behind the start of the NMI. Without them the NMI ends sometimes in the first line of the picture, or sends a
  picture of a moving tile one frame later.

The plug-in changes this in the emulator only. What the game does without it is told by `story.jsonl` and by the comparison of the input scripts.

A fight does not need the map of the enemy: `spawn` makes any of the kinds beside the boy.

`extra.jsonl` flies over the world map (command $99) with the values that the scripts of the game pass. `saved.jsonl` plays `inputs/menus.inp` with
the save of `python tools/game/saveslot.py example build/example.srm`; a save holds addresses of the ROM that made it, so this one is for the original only.

Four things about maps and scripts that the jobs met:

- Map 15 has an empty record at 92:8019: the script it starts with is number 0, which is no script. What the game does there is undefined, so `map_15` ends as soon as the map is there.
- The script command $9E can cast the formulas 0-22 only. With a higher number it reads behind its tables and the processor stops at a BRK.
- A flight of mode 11 needs the objects of the credits, and a foe of kind 106 on open ground has no animation: the processor comes to a BRK and stops. Two ROMs that have stopped are the same,
  too, so every job but `map_15` has the requirement `runs`.
- A map that is lower than the picture shows, in the lines below it, tiles that an earlier map left in the buffers `$08FA`-`$09F9`.

## Moved ROMs

    python tools/build.py --build-dir build/r256 --shift rotate=256
    python tools/build.py --build-dir build/k256 --shift shuffle=1,keep=256
    python tools/emu/mkstate.py --rom build/r256/evermore.sfc --states build/cmp/states/r256       (the same for k256, and for baserom.sfc with states/base)
    python tools/emu/jobcmp.py run LIST build/cmp/OUT --keep-frames --states build/cmp/states --b r256=build/r256/evermore.sfc --b k256=build/k256/evermore.sfc --workers 6
    python tools/emu/joblists/verdict.py build/cmp/OUT

Both keep the low byte of every address and with it the timing, so every difference is an address that nobody knows ([survey](survey.md), "Moving"). LIST was all lists but `saved.jsonl` in one file.

| | jobs | `rotate=256` identical | `shuffle=1,keep=256` identical |
|---|---|---|---|
| maps, one for each of the 127 | 127 | 127 | 127 |
| foes | 98 | 98 | 98 |
| bosses | 20 | 20 | 20 |
| weapons, and the dog | 38 | 38 | 38 |
| formulas from the ring, spells by a script | 58 | 58 | 58 |
| menus, things, shop, screens | 29 | 29 | 29 |
| flights | 9 | 9 | 9 |
| opening, hut, defeat | 3 | 3 | 3 |

Identical: picture, sound commands and picture memory in every frame (313,961 for each ROM), and on all three ROMs each job did what it says (`require`). `rotate=256` moves 1,347,328 bytes,
`shuffle=1,keep=256` 893,952. The run takes 14 to 18 minutes with 6 workers.

`power_on.inp`, `explore.inp`, `play.inp` and `menus.inp` (with `--sram build/example.srm`) give the same on both:
`python tools/emu/compare.py --a baserom.sfc --b build/r256/evermore.sfc --inputs inputs/play.inp --channels video,apu,spc,ppu`.

**A frame at offset 0 is no frame.** `90:81BD`, `90:81D6` and `90:81F0` take a frame address with the low word 0 for "none". The original has an empty frame of one byte, which nothing uses,
at offset 0 of each bank $CA to $D0. When a build moved these blocks, a real frame could come to lie there, and was not drawn: CC:4000 in `formula_19`, CF:4A00 in `formula_34`.
So the first byte of those seven banks is a file of its own that stays where it is (`fixed` in `db/modules.txt`).

**Corrosion** (`formula_04`, `cast_08`) makes rain. While the address of the pictures of the rain, D1:C133, was not known, these two and no other of the 58 sent other bytes to the picture memory on
`rotate=256`. Put back into a moved ROM, the old address gives this again.

**What was found this way** stands in `db/play/trace.txt` and `db/seeds.txt` and, for `tools/emu/faults.py`, in `tools/emu/joblists/faults.tsv`. Three of the faults were tables of records that are read
with one base and a step, and that were moved in pieces: the steps of the numbers over a figure (D0:D657, 4 bytes), the table of what works on a figure for a while (D1:AE31, 8 bytes) and the nine
patterns of the windows (C4:1924, 16 bytes; D0:8CFC takes the first address off to get the number). `rotate` keeps neighbours together and does not see such a fault; `shuffle` does, and only
one that cuts at every distance: these tables are shorter than 256 bytes.

**`shuffle=1` without `keep`** gives the code another speed. There `verdict.py` asks whether pictures, maps and sound commands are the same in the same order and the picture memory the same in the end: so
in 362 of 388 jobs (the lists had 6 jobs more then). The others:

- `story_*` play in real time and get out of step. The flights have a loop of their own, which `steady` does not reach.
- `map_37`, `4B`, `50`, `52` and some more differ in single frames, with the same picture memory. In `map_50` both ROMs write the same 16,357 values to the PPU registers in the same order; the
  time in the line is another. `map_59` and `map_6C` are the same with another number of `lines`.
- `boss_18_132`, `boss_3F_053`, `foe_107`, `map_3F` and `map_71` are not looked into. All are identical on the two ROMs above.

What a start state brings along depends on how long the way to it took. The plug-in gives such cells fixed values with the action (`LEFT_OVER`, `equal`). The counter of the NMI, `$0100`, is
one: the colours of a poisoned figure change in odd frames. `Frame_Wait` compares it with a register, so nothing outside may write it: the program of `steady` does it, in the main loop.

**For every day**: `python tools/emu/movedcheck.py build/moved --sample --layout r256=rotate=256 --layout k256=shuffle=1,keep=256` builds both ROMs and plays the 50 jobs of
`tools/emu/joblists/sample.txt`. It takes a little more than three minutes with 6 workers.

## What runs

    python tools/emu/joblists/coderun.py build/cmp/OUT --missing --routines build/never.txt

All lists, `saved.jsonl` with them, on the original: 111,668 of the 130,362 bytes of code, 85.7 %. 374 of 2,107 routines (code from one name to the next) have not run, 11,745 bytes; `--routines` lists
them by length. All that ran outside the code map is D0:1AD1-1AD8, by `map_15`, where the game itself is lost.

What did not run, the most by module:

| module | ran | what did not |
|---|---|---|
| buff | 38.7 % | the ends of the lasting effects: the jobs are over before an effect wears off; the teleport with its curtain |
| weather | 41.9 % | the light circle, the waves to the side, the fade of the waves, which nothing calls |
| power, item_use | 31.2 %, 53.1 % | power and use of the beads; formulas used from the place of a thing (Lightning Storm, Super Heal) |
| target | 51.7 % | `Target_ShowStats`, choice backwards |
| window | 68.1 % | the colour bar with its interrupts, portraits |
| script | 81.7 % | commands for money, colour cycles and objects of a map |
| ring | 84.9 % | the ring for tests, the ring of shots, three of the beings |
| flight | 92.2 % | the search for a landing place, animated tiles |

The log says which bytes ran. It does not compare register widths and banks with the database; that is what `tools/emu/batch.py` with `coverage.py` is for, and it was not done over these lists.
