# Animation scripts

Everything that has a picture on the map runs an animation script: people, monsters, thrown things, doors, letters. It is a byte code of its own,
apart from the [event scripts](../script.md), and lies in banks $C7 to $C9. The codec in `tools/formats/animation/` turns it into text and back.

    python tools/formats/animation/cli.py extract | build | verify | stats | docs [--check]

`verify` prints: 3 files, 53240 bytes: all as in the ROM. `stats` prints: 1752 starts in the table, 1595 different scripts; 28994 commands
(52132 bytes) that are reached, 272 bytes in 2 lists of pictures, 836 bytes that nothing reaches.

## Files

| File in `assets/animation/` | Range |
|---|---|
| `bank_C7.txt` | C7:0000, 23,578 bytes |
| `bank_C8.txt` | C8:0000, 5,539 bytes |
| `bank_C9.txt` | C9:0000, 24,123 bytes |

## How a script runs

The interpreter is at D0:80D2, the addresses of the 101 handlers at D0:8000. Once a frame it runs the script of a thing until a command that has
bit 7 set, and that one too: a **round**. In the files such a command has a `!` behind it.

`wait n` does not stop the round. It says that the rest of the round is done n times, once each frame, and that the script goes on behind it
afterwards. So

    frame CA:1234
    wait 8
    walk !
    again

shows a picture, walks for 8 frames and starts over. Commands before `wait` are done once.

The state of a script is the start of the record of the thing:

| Offset | |
|---|---|
| +0, 2 bytes | where the script goes on |
| +2 | its bank |
| +3, 2 bytes | where `again` goes: the start, or behind the last `loop` |
| +5 | rounds left of the last `wait` |
| +6, 3 bytes | the picture |
| +9, 3 bytes | the shadow |
| +$0C | palette |
| +$0E, 2 bytes | counts the rounds |

**Starting one.** D0:817B starts the script whose entry of the table at C4:3E3A is in X: 4 bytes each, the address and a byte. D0:8139 does so only when the
thing runs another script. With D0:8124 bit 6 of the byte adds one of 4 entries by direction, bit 7 one of 8. Command $78 of the event scripts names an
animation by its offset in the list C4:3C92, whose words are places in that table; the files have this offset behind the label (`; number $01E`).

**Fields.** `set8`, `set16`, `repeat` and the like work on the record of the thing, by offset.

## Text

One command in a line, its values with commas between them; `;` begins a comment. Numbers are decimal or `$` hexadecimal. `CA:1234` is an address of the
original ROM; what lies there may move, the build follows it. `anim_12:` is a label, 12 the place in the table of starts; all labels
of that kind must stay, others may be added. `L1:` can only be used in its file. A jump cannot leave its bank.

The number of a command stands behind the name where the name alone gives another: `wait#20 8` is the form with a parameter for a number that fits
the short one, `nop#21` the second `nop`. `.byte` and `.far` give bytes and addresses that are no commands.

A script may grow where its bank has room, and the banks are full. Either take out what stands behind `; not reached:`, or move the file to a new bank:

    python tools/build.py --build-dir build/x --mod --assets <copy> --expand 0x400000 --move animation/data/bank_c7.s=F0

`python tools/formats/animation/editproof.py` does this with all three files, gives each script a command more, and compares the pictures of
4,084 frames.

`python tools/formats/animation/animlog.py --inputs inputs/explore.inp` notes the commands that run in the emulator: 99,626 of them at 762
places, all of them commands in the files.

## Faults of the game

- `goto_if_hit $0075` in banks $C8 and $C9 was written for bank $C7, where $0075 has the script for it. In bank $C8 the address is in the middle of
  a command, so the text keeps the number; in bank $C9 it is a label in a script that has nothing to do with it.
- `sound`, `sound_often`, `sound_charged` and `sound_pitch` do nothing for a thing with bit $20 set in field $14, and leave their parameters: these
  are run as commands. `sound 22` then waits 22 frames. It happens once in `explore.inp`.
- C7:009A holds a byte that is no command. The script has ended before it.

## Commands

Types: `u8`, `s8` (with sign), `u16`; `field`, an offset in the record, 1 byte; `frame`, 2 bytes, the bank comes from the number of the command; `frame24` and
`ram`, 3 bytes; `jump`, 2 bytes in the same bank; `d0`, 2 bytes in bank $D0.

<!-- commands: python tools/formats/animation/cli.py docs -->
| No. | In a file | Bytes behind the number | What it does |
|---|---|---|---|
| 00 | `nop` |  | nothing; ends a round |
| 01-1E | `wait n` |  | the rest of this round is done n times, once each frame; then the script goes on behind it. n is the number of the command |
| 1F | `wait_random range, least` | range:u8 least:u8 | the same with a random number of frames, from least up to least + range - 1 |
| 20 | `wait n` | n:u8 | the same with a number up to 255 |
| 21 | `nop#21` |  | nothing |
| 22-2B | `frame picture` | picture:frame | shows a picture; bank $CA for 22 up to $D3 for 2B |
| 2C | `shadow picture` | picture:frame24 | shows a second picture with the thing, its shadow |
| 2D | `again` |  | goes on at the start of the script, or behind the last `loop` |
| 2E | `sound n` | n:u8 | sound effect |
| 2F | `sound_often n` | n:u8 | sound effect, 3 times of 4 |
| 30 | `loop` |  | from now on `again` comes back to here |
| 31 | `set8 field, value` | field:field value:u8 | field = value |
| 32 | `set16 field, value` | field:field value:u16 | field = value |
| 33 | `set24 field, value` | field:field value:u24 | field = value |
| 34 | `set_ram cell, value` | cell:ram value:u16 | cell of work RAM = value |
| 35 | `add8 field, value` | field:field value:u8 | field += value |
| 36 | `add16 field, value` | field:field value:u16 | field += value |
| 37 | `clear16 field` | field:field | field = 0 |
| 38 | `clear24 field` | field:field | field = 0, 3 bytes |
| 39 | `repeat field, to` | field:field to:jump | field -= 1, 2 bytes; jumps while it is not 0 |
| 3A | `jump_if_positive field, to` | field:field to:jump | jumps when the field, 2 bytes, is above 0 |
| 3B | `goto to` | to:jump | jumps |
| 3C | `fade palette, colors, goal, count` | palette:u16 colors:d0 goal:d0 count:u16 | mixes colours toward others, a step for each call, and sends them to the palette |
| 3D | `colors palette, colors` | palette:u16 colors:d0 | sends 15 colours, from the second on, to a palette |
| 3E | `fill colors, a, b, c` | colors:d0 a:u16 b:u16 c:u16 | asks for colours to be written during the next blanking; a, b, c are handed on |
| 3F | `sound_charged on` | on:u16 | 0: nothing; else a sound whose pitch follows the charge of the boy's weapon |
| 40 | `sound_pitch pitch` | pitch:u16 | the same sound with this pitch, 0: nothing |
| 41 | `walk` |  | moves in the direction it faces with the speed of the thing |
| 42 | `walk_by speed` | speed:s8 | moves in the direction it faces, or back when below 0 |
| 43 | `wait_ground` |  | the script waits while the thing is above the ground or moves up |
| 44 | `wait_low` |  | the script waits while the thing is higher than 7E:0E96 |
| 45 | `jump_up speed` | speed:u16 | speed upward; 0 instead when the thing is $640 or more above the ground |
| 46 | `jump_up_maybe speed` | speed:u16 | the same on the ground, 1 time of 2 |
| 47 | `hit dx, dy, width, height` | dx:s8 dy:s8 width:u8 height:u8 | hits what is in this box, seen from the place of the thing |
| 48 | `check_step` |  | looks at the ground under the picture; may start another animation |
| 49 | `palette6 colors` | colors:d0 | palette 6 gets these 16 colours, the thing uses it |
| 4A | `palette4 colors` | colors:d0 | the same with palette 4 |
| 4B | `palette colors` | colors:d0 | the thing gets a palette with these 16 colours |
| 4C | `sprite kind, dx, dy, dz` | kind:d0 dx:s8 dy:s8 dz:s8 | makes a sprite of this kind beside the thing |
| 4D | `state bits` | bits:u16 | field $16 = bits: what the thing does and allows |
| 4E | `free` |  | gives up its target, clears $0200 in field $14 |
| 4F | `dying` |  | with no health left: death, or the end of a fight; may start another animation |
| 50 | `offset x, z` | x:u16 z:u16 | fields $42 and $44: place of the hit or of the picture |
| 51 | `boy_done` |  | for the boy only: CF:B28D |
| 52 | `begin` |  | clears state, offset, pictures and target; an animation begins with it |
| 53 | `end` |  | the animation is over: wakes the script that waits, then as the kind of thing wants it |
| 54 | `goto_if_hit to` | to:jump | jumps when the target of the thing is in state $0040 |
| 55 | `shake` |  | every 64 frames: a random 3 to 6 added to field $76 |
| 56 | `dim_if_short formula` | formula:u16 | palette $A8EB of bank $D0 when the ingredients in store do not suffice for this entry of C4:601F and 7E:0B27 is 0 |
| 57 | `parts count, pictures` | count:u8 pictures:parts | pictures of the parts of a chain: (how many, picture) until count parts have one |
| 58 | `parts_move` |  | moves the parts one step toward their goals |
| 59 | `part_goal part, kind, framesX, framesY, dx, dy` | part:field kind:u8 framesX:u8 framesY:u8 dx:s8 dy:s8 | byte 3 of a part, and where it moves: to dx, dy in so many frames; part is its place in the list, $04 and $0E more for each |
| 5A | `draw n` | n:u8 | field $82, the way it is drawn |
| 5B | `look_ahead` |  | hands a list of places before the thing, by direction, to D0:A650 |
| 5C | `to_owner` |  | goes to the place of its owner |
| 5D | `behind` |  | sets bit $0200 in the word $26 |
| 5E | `big_facing pictures` | pictures:frame24x8 | shows one of 8 big pictures, by direction |
| 5F | `big picture` | picture:frame24 | shows a big picture |
| 60 | `big_16 pictures` | pictures:frame24x16 | big pictures of a thing made of many |
| 61 | `big_4 pictures` | pictures:frame24x4 | the same with 4 |
| 62 | `big_9 pictures` | pictures:frame24x9 | the same with 9 |
| 63 | `big_4b pictures` | pictures:frame24x4 | the same with 4, at other places |
| 64 | `big_17 pictures` | pictures:frame24x17 | the same with 17 |

## Another byte code

The effects of formulas have a third one: interpreter D1:973E, handlers of the 84 commands at D1:8000, 52 starts in
the table D1:80A8 (number 0 is not used), scripts between D1:8110 and D1:973E with code among them. Commands and parameters are words. No codec
covers it.
