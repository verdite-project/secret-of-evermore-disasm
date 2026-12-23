# Effect scripts

What happens when somebody casts a formula, calls a helper, eats something or an enemy casts a spell: pictures over the targets, colours, sounds, waits, and at the right time the
damage or the healing. The third byte code of the game, beside the [event scripts](script.md) and the [animation scripts](animation.md). Codec: `tools/formats/effects/`.

| File in `assets/effects/` | In the ROM |
|---|---|
| `scripts.txt` | D1:8110, 5,678 bytes: 53 scripts, 1,150 commands |

## How a script runs

A script runs in a **slot** (`EffectSlot`): eight of $40 bytes at 7E:3364, and eight of $76 bytes at 7E:3564 (`LongEffectSlot`) for a thing that flies. Who starts an effect finds a free slot (`Effect_FindSlot`, `Effect_FindLongSlot`),
fills in caster, power and the list of targets, and calls `Effect_Start` with 2 * the number of the script; `EffectStarts` (D1:80A6) has the addresses.

`Effect_StepAll` runs once a frame. For each slot in use `Effect_RunCommand` runs commands, until one ends the turn. Commands and nearly all parameters are words; the command is 2 * its number, and `EffectHandlers` (D1:8000) has a routine for each of
the 83. A slot is free when its address of the next command is 0.

A slot begins like an object, so it has an animation of its own; its script is stepped by the commands that draw (`draw`, `fly`, `ring` ...), not by itself. Most commands with a time or a size take it from the
fields $16 to $24 of the slot, which `set` fills before:

    set $16, 30
    wait

| Field | |
|---|---|
| $16 | frames for `wait`, `rain`, `waves_y` |
| $18 | frames for `waves_x`; hit points for `heal_dog` |
| $1A | frames for `fall` |
| $24 | frames for `draw 1, ...` |
| $2A | power: damage or healing for each target |

`start_ring`, `start_spiral`, `start_arc` and `start_float` use the same fields. `clear_work` clears them.

**Targets.** Commands work on all targets of the list, or on the first one alone. `next_target` takes the first off the list and jumps, so a loop can treat them one after the other. `hide_second` and `show_second` leave the first one alone for a while.

**A thing that flies.** `throw` or `throw_wild` starts it at the caster. In each step the angle to the target is computed anew, and the difference between this angle and its heading goes to 0
by a controller with three factors (`Homing_Step`): it swings in. `fly` waits until it is within 8 pixels in x and 16 in y, or until the time of `time_limit` is over. The animation commands `fly` and `fly_facing` move and
draw it. Its record (`Homing`, eight at 7E:3294) is given back by `end_throw`, not by `end`.

**Dark picture.** `wait`, `draw`, `swarm` and `wait_animation` are over at once while the brightness is 5 or less, so an effect does not hold up a change of the map.

## Text

One command in a line, its values with commas between them; `;` begins a comment. Numbers are decimal or `$` hexadecimal. `C4:5816` is an address of the original ROM: an animation or a text; `D0:C3CB` 16 colours. What lies
there may move, the build follows. `none` as an animation keeps the one that runs. `effect_12:` is a label, 12 the place in the list of starts; all 53 must stay, others may be added.

Behind each start stands who uses it: `formula` and `helper` by the numbers of the menus, `item` and `spell` by their place in the lists C4:5A92 and C4:5F97. A few routines name their script themselves (2 * the number as a constant in
CE:8654-8CA0); number 4 also brings a player back to life who has `reviveCharge` (`AnimCommand_Dying`).

A script can grow by what is free: bank $91 is full, and all scripts have to lie in it. `; not reached:` marks 96 bytes that nothing starts; without them there is room.

## Checks

| | |
|---|---|
| `python tools/formats/effects/cli.py verify` | text and back: 5,678 bytes as in the ROM |
| `python tools/formats/effects/cli.py stats` | what is used and what is not |
| `python tools/formats/effects/handlers.py` | reads the code of the 83 routines, 108 paths: each takes the parameters that `commands.txt` says, and ends or goes on as it says |
| `python tools/formats/effects/effectlog.py` | casts the formulas and the spells of enemies in the emulator (58 jobs) and notes each command that runs: 14,433 at 710 different places of 1,150, all of them the beginning of a command in the file. Seen are the 34 scripts of the formulas and 5 of the other 19, and 69 of the 83 commands; it prints the rest |
| `python tools/formats/effects/editproof.py` | a longer script for formula 13, with every other script at a new place: the effect lasts 180 frames longer (355, not 175; the numbers depend on the start state), and its damage is the one of the new power |

The last two need the emulator plug-in of the game (`tools/game/emu.py`), the job list `tools/emu/joblists/spells.jsonl` and the start state `field`:
`python tools/emu/mkstate.py --rom baserom.sfc --states build/emu/states`. The helpers' powers and the items (scripts 34, 37 to 39, 41 to 44, 46, 48 to 52) have been read and
checked against the handlers, but not seen running.

## Faults of the game

- `take_status` has a number behind it and does not look at it: it takes all bad lasting effects.
- `float` ends the time in the air by writing the stage to 7E:001E, not into its slot. It works all the same, because the time stays over.
- The third factor of `throw` was meant for the change of the error. `Homing_Step` never notes the last error, so the factor adds to the first one.
- When all eight records are in use, `throw` takes a ninth behind them, which is the first effect slot.

## Commands

Types: `u16`, `s16` (with sign), `u8`; `field`, a place in the slot; `anim`, an entry of the table at C4:3E3A; `colors`, 16 colours in bank $D0; `text`, a text in bank $C4; `jump`, a place in the scripts. All are words but `u8`.

Turn: `turn` = the next command comes a frame later, `wait` = the command is called again in each frame until it is done, `end` = the slot is free. `again` = may run twice in a frame; with `?`: in some cases only.

<!-- commands: python tools/formats/effects/cli.py docs -->
| No. | In a file | Types | Turn | What it does |
|---|---|---|---|---|
| 0 | `animation anim` | anim:anim |  | goes over to another animation |
| 1 | `begin anim` | anim:anim | turn | starts an animation from the beginning, without a picture yet |
| 2 | `throw_wild speed, sum, error, change, anim` | speed:u16 sum:u16 error:u16 change:u16 anim:anim | turn | long slot: an animation flies from the caster to the first target; its first direction strays by chance, the three factors / 256 say how it finds the way (Homing_Step) |
| 3 | `time_limit frames, to` | frames:u16 to:jump |  | long slot: after so many frames `fly` goes on there |
| 4 | `throw speed, sum, error, change, anim` | speed:u16 sum:u16 error:u16 change:u16 anim:anim | turn | long slot: the same with the first direction straight at the target |
| 5 | `start_ring turn, radius, angle` | turn:u16 radius:u16 angle:u16 | turn | values for `ring`: angle added each time, radius, first angle |
| 6 | `start_spiral anim, copies, spacing, rise, turn, widen` | anim:anim copies:u16 spacing:u16 rise:u16 turn:u16 widen:u16 | turn | values for the four spirals, and begins the animation: pictures, angle between them, height, angle and radius for each frame |
| 7 | `start_swarm frames, count, shifts, anglesX, anglesY, speeds, steps` | frames:u16 count:u16 shifts:u8x2 anglesX:u8x4 anglesY:u8x4 speeds:u8x8 steps:u8x8 | wait | values for `swarm`, angles in 128 parts of a turn; waits while another swarm is there |
| 8 | `clear_work` |  |  | clears the fields $16 to $24 of the slot |
| 9 | `palette colors` | colors:colors |  | palette of the pictures of the effect |
| 10 | `palette_targets colors` | colors:colors |  | the same, and all targets have it too |
| 11 | `restore_palettes` |  | turn | the targets have their own palettes again |
| 12 | `cycle_colors first, count, speed` | first:u16 count:u16 speed:u16 | turn | colours of the palette that change places |
| 13 | `stop_cycle` |  |  | ends that |
| 14 | `fade_map colors, share, goal, step` | colors:colors share:u16 goal:u16 step:u16 | turn | the colours of the map go toward these; share now, share at the end, and by how much a frame |
| 15 | `damage` |  | turn | damage for all targets by the power; the power becomes the sum |
| 16 | `draw frames_from_field, at_feet` | frames_from_field:u16 at_feet:u16 | wait | runs the animation and draws it over every target: 0 until it ends, else for as many frames as field $24 says; at the body or 1 at the feet |
| 17 | `end` |  | end turn | the slot is free |
| 18 | `end_throw` |  | end turn | the same after `throw` |
| 19 | `next_target to` | to:jump |  | takes the first target off the list and goes there, if there is one more |
| 20 | `wait` |  | wait turn | waits, field $16 has the frames |
| 21 | `wait_animation` |  | wait | runs the animation to its end without a picture |
| 22 | `freeze` |  |  | the targets stand still |
| 23 | `unfreeze` |  |  | they can move again |
| 24 | `freeze_caster` |  |  | the caster stands still |
| 25 | `unfreeze_caster` |  |  | can move again |
| 26 | `wait_caster` |  | wait turn | until the animation of the caster allows it (bit $0100 of its field $16) |
| 27 | `sound effect` | effect:u16 |  | sound effect, twice its number |
| 28 | `heal_caster` |  |  | the caster gets the power as hit points |
| 29 | `give_status status` | status:u16 |  | the targets get a lasting effect |
| 30 | `take_status status` | status:u16 |  | takes the bad lasting effects from the targets; the number is not used |
| 31 | `set field, value` | field:field value:u16 |  | field of the slot = value |
| 32 | `palette_of_target` |  |  | the effect has the palette of the first target |
| 33 | `stop_flashing` |  |  | the palettes of players among the targets do not flash |
| 34 | `resume_flashing` |  |  | they do again |
| 35 | `need_script` |  | end? | goes on only if the map has a script for this formula, else a message and the end |
| 36 | `toggle_untouchable` |  |  | nothing can happen to the targets, or can again |
| 37 | `goto_unless_level formula, least, most, to` | formula:u16 least:u16 most:u16 to:jump |  | goes there if the level of a formula is outside of these limits; formula: twice its number |
| 38 | `clear_conditions` |  |  | takes slow, stop, confusion from the targets |
| 39 | `hide_second` |  |  | puts the second target aside |
| 40 | `show_second` |  |  | takes it back |
| 41 | `reflect` |  |  | targets with Reflect are replaced by the caster |
| 42 | `spiral_out` |  | wait turn | a screw of pictures grows out of each target, one after the other |
| 43 | `spiral_in` |  | wait turn | it goes down into the caster |
| 44 | `double_spiral_out` |  | wait turn | the same with two screws |
| 45 | `double_spiral_in` |  | wait turn | the same with two screws |
| 46 | `fly` |  | wait turn | long slot: flies until it hits or the time is over |
| 47 | `ring` |  | wait turn | the pictures close in on the targets from outside, again and again |
| 48 | `swarm centre_of_screen, dx, dy` | centre_of_screen:u16 dx:s16 dy:s16 | wait | draws the swarm around the first target, or the middle of the screen, until its time is over |
| 49 | `rain` |  | wait turn | field $16 has the frames |
| 50 | `quake width, height, frames` | width:u16 height:u16 frames:u16 |  | the picture shakes |
| 51 | `stop_quake` |  |  | no more |
| 52 | `start_waves_y` |  |  | makes ready for `waves_y` |
| 53 | `waves_y` |  | wait turn | the lines of the picture move up and down; field $16 has the frames |
| 54 | `start_waves_x` |  |  | makes ready for `waves_x` |
| 55 | `waves_x` |  | wait turn | the lines move sideways; field $18 has the frames |
| 56 | `start_rain` |  | turn | makes ready for `rain` |
| 57 | `stop_waves_x` |  |  | no HDMA any more |
| 58 | `stop_waves_y` |  |  | the same |
| 59 | `lock_ring` |  | turn? | the boy cannot open his ring, if he is the caster |
| 60 | `unlock_ring` |  | turn? | he can again |
| 61 | `message text` | text:text |  | a text at the bottom of the screen |
| 62 | `hold_messages` |  |  | it stays there |
| 63 | `clear_messages` |  |  | it goes away |
| 64 | `resume_messages` |  |  | messages come and go again |
| 65 | `boy_stronger` |  | turn | an animation of the boy, and a message |
| 66 | `give_call_bead` |  | end turn | one call bead more, and a message |
| 67 | `start_arc` |  |  | notes the place of the caster |
| 68 | `arc` |  | wait | the pictures go in an arc from there to the targets, 81 frames |
| 69 | `heal` |  | turn | the targets get the power as hit points; the power becomes the sum |
| 70 | `teleport` |  | turn | the light circle around the players |
| 71 | `start_float` |  |  | first values of `float` |
| 72 | `run_script_2` |  |  | the map's script for the second kind of formula, at the first target |
| 73 | `float` |  | wait turn | the first target goes up, hangs in the air and comes down |
| 74 | `heal_dog` |  |  | the dog gets field $18 as hit points |
| 75 | `heal_players` |  | end turn | boy and dog get all hit points |
| 76 | `heal_full` |  |  | the first target gets all hit points |
| 77 | `run_script_1` |  |  | the map's script for the first kind, at the first target |
| 78 | `fall` |  | wait again | the picture falls onto the targets from the upper left; field $1A has the frames |
| 79 | `undo_damage` |  |  | the targets get back what the last hit took |
| 80 | `lightning` |  | wait turn | flashes from above the boy to the targets |
| 81 | `run_script_4` |  | turn | the map's script for the fourth kind, at the first target |
| 82 | `heal_dog_100` |  |  | the dog gets 100 hit points |
