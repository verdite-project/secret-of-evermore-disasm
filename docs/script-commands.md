# Commands of the event scripts

Made by `python tools/formats/script/docs.py` from `tools/formats/script/commands.txt`. The language is explained in
[script.md](script.md). `python tools/formats/script/handlers.py` compares this table with the code of the interpreter.

"Goes on": `later` means that the script gives up its turn, for a frame or until what it waits for has come; an empty field, that
the next command follows at once.

Types: `expr`, `object`, `addr` are expressions (a value, an object, an address of work RAM), `exprs0` is a
list of them that a constant 0 ends, `args` a count and that many. `byte`, `tile` (units of 8 pixels), `kind8`, `num8`, `near8`, `jump8`
have 1 byte; `word`, `text`, `kind`, `script`, `num16`, `near16`, `jump16` have 2; `money` and `far` 3. `flagS` and `varS` lie in the saved
variables, `flagT` and `varT` in the temporary ones (2 bytes each), `flagL` and `varL` in the record of the script (1 byte).

| No. | In a script file | Bytes behind the number | Goes on | What it does |
|---|---|---|---|---|
| 00 | `end` |  | ends | ends the script; the script that called it goes on |
| 04 | `goto to` | to:jump16 | elsewhere | goes on at another place |
| 05 | `goto to` | to:jump8 | elsewhere | the same, up to 256 bytes back |
| 07 | `start script()` | script:far |  | starts a script that runs beside this one |
| 08 | `if (cond) goto to` | cond:expr to:jump16 |  | jumps when the value is not 0 |
| 09 | `unless (cond) goto to` | cond:expr to:jump16 |  | jumps when the value is 0 |
| 0A | `jump_if_money purse, amount, to` | purse:expr amount:money to:jump16 |  | jumps when there is at least that much in the purse |
| 0B | `jump_unless_money purse, amount, to` | purse:expr amount:money to:jump16 |  | jumps when there is less than that in the purse |
| 0C | `flag = value` | flag:flagS value:expr |  | sets the flag when the value is not 0, else clears it |
| 0D | `flag = value` | flag:flagT value:expr |  | the same, a temporary flag |
| 0E | `flag = value` | flag:flagL value:expr |  | the same, a flag of this script |
| 10 | `var = value` | var:varS.s8 value:expr |  | stores the value |
| 11 | `var = value` | var:varT.s8 value:expr |  |  |
| 12 | `var = value` | var:varL.s8 value:expr |  |  |
| 14 | `var = value` | var:varS.u8 value:expr |  |  |
| 15 | `var = value` | var:varT.u8 value:expr |  |  |
| 16 | `var = value` | var:varL.u8 value:expr |  |  |
| 17 | `var := value` | var:varS.s16 value:word |  | stores a constant |
| 18 | `var = value` | var:varS.s16 value:expr |  |  |
| 19 | `var = value` | var:varT.s16 value:expr |  |  |
| 1A | `var = value` | var:varL.s16 value:expr |  |  |
| 1B | `set_place x, y, px, py` | x:varS.s16 y:varS.s16 px:tile py:tile |  | stores a place in pixels in two variables |
| 1C | `var = value` | var:varS.u16 value:expr |  |  |
| 1D | `var = value` | var:varT.u16 value:expr |  |  |
| 1E | `var = value` | var:varL.u16 value:expr |  |  |
| 20 | `put_players x, y` | x:tile y:tile |  | puts the boy and the dog at a place of this map |
| 21 | `restart_map x, y` | x:tile y:tile | elsewhere | ends all scripts, puts the players at the place and starts the script of this map again |
| 22 | `load_map x, y, map` | x:tile y:tile map:word | elsewhere | the same with another map: loads it first |
| 23 | `set_e6e value` | value:word |  | stores the word in 7E:0E6E |
| 26 | `fade_in` |  |  | starts to fade in to full brightness; when the screen is dark, it is set up around the camera first |
| 27 | `fade_out` |  |  | starts to fade out until the screen is dark |
| 29 | `call script()` | script:far | later | runs another script; this one goes on when that has ended |
| 2A | `stop_object who` | who:object |  | takes its path away and leaves it to the scripts (bit 5 of its flags) |
| 2B | `free_object who` | who:object |  | gives it back to its own behaviour (bit 5 off), ends what the scripts told it |
| 2C | `stop_objects which` | which:byte |  | the same as stop_object: 1 the boy, 2 the dog, 8 the object of this script; or a sum of them |
| 2D | `free_objects which` | which:byte |  | the same as free_object: 1 the boy, 2 the dog, 8 the object of this script; or a sum of them |
| 2E | `wait_for who` | who:object | later | an object: until its walk or its animation is over. 1: until another area to step on has been reached; 2: until the camera stands still; $100 + n: until map object n shows its state |
| 30 | `play_sound sound` | sound:byte |  | plays a sound effect |
| 31 | `play_sound#31 sound` | sound:byte |  | the same handler as $30. Not used |
| 32 | `play_sound#32 sound` | sound:byte |  | the same handler as $30. Not used |
| 33 | `play_music song` | song:byte |  | loads and starts a piece of music |
| 38 | `yield#38` |  | later | the script goes on in the next frame. Not used |
| 39 | `sleep#39 frames` | frames:expr | later | waits that many frames; 0: goes on at once |
| 3A | `yield` |  | later | the script goes on in the next frame |
| 3B | `sleep frames` | frames:expr | later | the same as $39 |
| 3C | `spawn_tile kind, flags, x, y` | kind:kind flags:word x:tile y:tile |  | makes an object of this kind; the new object is `lastSpawned` |
| 3D | `on_talk who, script` | who:object script:script |  | the script that runs when the player talks to the object (event $40, no other) |
| 3F | `on_event who, events, script` | who:object events:word script:script |  | the script of an object and its events: $40 talk, $100 hit, $200 death, $400 at once. `ON_...` instead of an object: see docs/script.md |
| 42 | `teleport_tile who, x, y` | who:object x:tile y:tile |  | puts an object at a place |
| 43 | `teleport who, x, y` | who:object x:expr y:expr |  | the same, in pixels |
| 44 | `open_window window, column, line, width, height` | window:byte column:byte line:byte width:byte height:byte |  | opens a text window, sizes in characters |
| 45 | `open_window#45 window, column, line, width, height` | window:byte column:byte line:byte width:byte height:byte |  | the same handler as $44 |
| 46 | `open_window#46 window, column, line, width, height` | window:byte column:byte line:byte width:byte height:byte |  | the same handler as $44 |
| 47 | `open_plain_window window, column, line, width, height` | window:byte column:byte line:byte width:byte height:byte |  | the same without a frame |
| 48 | `open_message` |  |  | opens the message window at the bottom of the screen, in its usual size |
| 49 | `open_message#49` |  |  | the same handler as $48 |
| 4A | `open_message#4A` |  |  | the same handler as $48 |
| 4B | `open_message#4B` |  |  | the same handler as $48 |
| 4C | `skip unused` | unused:byte |  | does nothing. Not used |
| 4D | `nop` |  |  | does nothing |
| 4E | `set_object who` | who:object |  | makes this object the object of the script (`self`) |
| 50 | `print window, text` | window:byte text:text |  | prints a text in a window of open_window and waits until it is done |
| 51 | `print text` | text:text |  | the same in the message window |
| 52 | `notify text` | text:text |  | puts a text in the queue of the short messages at the bottom of the screen; does not wait |
| 54 | `close_window window` | window:byte |  | closes a window of open_window |
| 55 | `close_message` |  |  | closes the message window; queued short messages go on |
| 58 | `music_fade_in` |  |  | raises the volume of the music by $10 a frame |
| 59 | `music_fade_out` |  |  | lowers the volume of the music by $10 a frame, then stops it |
| 5A | `open_dialogue` |  |  | clears the screen for a dialogue: the lower edge slides in, short messages wait |
| 5B | `close_dialogue` |  |  | ends a dialogue: the lower edge slides out, short messages go on |
| 5C | `set_map_object which, state` | which:expr state:expr |  | gives a map object (door, chest, switch) a state; from bit 7 on it changes at once |
| 5D | `set_map_object_if which, flag` | which:expr flag:flagS |  | state 127, the last one, when the flag is set, else state 0 |
| 5E | `set_map_object_unless which, flag` | which:expr flag:flagS |  | state 127, the last one, when the flag is not set, else state 0 |
| 5F | `add_map_object which, amount` | which:expr amount:word |  | adds to the state of a map object |
| 60 | `next_map_object which` | which:expr |  | adds 1 to the state of a map object |
| 61 | `previous_map_object which` | which:expr |  | takes 1 from the state of a map object |
| 62 | `animate_tiles group, frame, count` | group:byte frame:word count:word |  | animated tiles of the map: starts the group at a frame ($FF: where it is) for so many frames ($FF: for ever) |
| 63 | `choose_formulas` |  |  | the screen on which the player chooses the alchemy formulas to carry |
| 64 | `show_left_face who` | who:object |  | the portrait of the object slides in at the left |
| 65 | `show_left_face_again` |  |  | the last left portrait slides in |
| 66 | `hide_left_face` |  |  | the left portrait slides out |
| 68 | `show_right_face who` | who:object |  | the portrait of the object slides in at the right |
| 69 | `show_right_face_again` |  |  | the last right portrait slides in |
| 6A | `hide_right_face` |  |  | the right portrait slides out |
| 6C | `walk_to_tile who, x, y` | who:object x:tile y:tile |  | the object walks to a place, round what stands in the way |
| 6D | `walk_by who, dx, dy` | who:object dx:expr dy:expr |  | the object walks from where it is, in units of 16 pixels |
| 6E | `move_to_tile who, x, y` | who:object x:tile y:tile |  | the object goes straight to a place, through everything |
| 6F | `move_by who, dx, dy` | who:object dx:expr dy:expr |  | the object goes straight from where it is, in units of 16 pixels |
| 70 | `face who, to` | who:object to:object |  | turns the first object to the second |
| 71 | `face_each_other who, to` | who:object to:object |  | turns two objects to each other |
| 73 | `move_to who, x, y` | who:object x:expr y:expr |  | as $6E, in pixels |
| 74 | `face_up who` | who:object |  | direction 0 |
| 75 | `face_down who` | who:object |  | direction 8 |
| 76 | `face_left who` | who:object |  | direction 12 |
| 77 | `face_right who` | who:object |  | direction 4 |
| 78 | `animate who, animation, mode` | who:object animation:word mode:expr |  | starts an animation: a number, or from $8000 on one of the kind of object. Modes: docs/script.md |
| 79 | `animate_wait who, animation, mode` | who:object animation:word mode:expr | later | the same, and waits until it is over |
| 7A | `poke_word where, value` | where:addr value:expr |  | stores a word in work RAM, mostly in a field of an object |
| 7B | `poke_byte where, value` | where:addr value:expr |  | stores a byte in work RAM |
| 7C | `add_money purse, amount` | purse:expr amount:money |  | puts money in a purse |
| 7D | `take_money purse, amount` | purse:expr amount:money |  | takes money out of a purse; does not check that there is enough |
| 7E | `change_money divisor, from, factor, to` | divisor:expr from:expr factor:expr to:expr |  | changes a purse into another currency: amount * factor / divisor. What does not divide stays |
| 7F | `enter_name which` | which:word |  | the screen for a name: 0 the boy, 3 the dog |
| 80 | `show_notes` |  |  | lets the short messages go on |
| 81 | `hide_notes` |  |  | holds the short messages back |
| 82 | `set_screen` |  |  | sets main and sub screen and colour math from the variables 7E:235B-235E |
| 83 | `reset_screen` |  |  | sets them back to what the map wants |
| 84 | `add_money purse, amount` | purse:expr amount:expr |  | puts money in a purse |
| 85 | `take_money purse, amount` | purse:expr amount:expr |  | takes money out of a purse; does not check that there is enough |
| 86 | `set_music_volume volume` | volume:expr |  |  |
| 87 | `set_sound_volume volume` | volume:expr |  | the volume of the sound effects |
| 88 | `shop_clear` |  |  | empties the list of goods |
| 89 | `shop_add item, price` | item:expr price:expr |  | puts an item and its price in the list of goods |
| 8A | `shop_open who` | who:object |  | opens the ring menu with the goods, around the object |
| 8C | `save_game text` | text:text |  | the screen for saving, with the name of the place |
| 8D | `shake on` | on:byte |  | 1: the screen shakes, 0: it stands still |
| 8E | `jump_if_money purse, amount, to` | purse:expr amount:expr to:jump16 |  | jumps when there is at least that much in the purse |
| 8F | `jump_unless_money purse, amount, to` | purse:expr amount:expr to:jump16 |  | jumps when there is less than that in the purse |
| 90 | `fade_to level` | level:expr |  | as $26, to a brightness of 0 to 15 |
| 91 | `set_brightness level` | level:expr |  | sets the brightness at once |
| 92 | `damage who, amount` | who:object amount:expr |  | hurts the object, with number and hit animation; nothing when it is dead or cannot be hurt |
| 93 | `damage_quietly who, amount` | who:object amount:expr |  | takes hit points away without number and hit animation, also from who cannot be hurt |
| 94 | `heal_shown who, amount` | who:object amount:expr |  | as $95, with the amount as a green number over the object |
| 95 | `heal who, amount` | who:object amount:expr |  | gives hit points, up to the greatest the kind can have, without a number; damage that waits is taken back |
| 96 | `shift_world columns, lines` | columns:expr lines:expr |  | moves the camera and all objects by whole screens' halves (512 pixels a step): for corridors without an end |
| 97 | `tint_colors red, green, blue, mix, color, first, count` | red:expr green:expr blue:expr mix:expr color:expr first:expr count:expr |  | a range of colours: mixes each with one colour (mix 0 to $100), then adds to red, green and blue |
| 98 | `control_player who` | who:object |  | changes the player when it is not this one already |
| 99 | `fly where, a, b, c, d, angle` | where:expr a:expr b:expr c:expr d:expr angle:expr |  | the flight over the world map; when it is over the script goes on with the screen off. The place is in landingPlace (7E:237D) |
| 9A | `set_font font` | font:expr |  | picks the font of the windows: 0 or 2 |
| 9B | `remove who` | who:object |  | takes an object away; ends what waits for it |
| 9C | `release who` | who:object |  | takes back one use of the object, so that the engine may take it away |
| 9D | `walk_to who, x, y` | who:object x:expr y:expr |  | as $6C, in pixels |
| 9E | `cast from, formula, power, targets` | from:object formula:expr power:expr targets:exprs0 |  | casts an alchemy formula at targets |
| 9F | `show_money` |  |  | opens the small window with the money |
| A0 | `update_money` |  |  | prints the money in that window anew |
| A1 | `hide_money` |  |  | closes the window with the money |
| A2 | `spawn kind, flags, x, y` | kind:kind flags:word x:expr y:expr |  | as $3C, in pixels |
| A3 | `call script()` | script:num8 | later |  |
| A4 | `call script()` | script:num16 | later |  |
| A5 | `call script()` | script:near8 | later |  |
| A6 | `call script()` | script:near16 | later |  |
| A7 | `sleep frames` | frames:byte | later | waits that many frames |
| A8 | `sleep frames` | frames:word | later |  |
| A9 | `set_mode who, mode` | who:object mode:expr |  | changes one of the flags of an object. Numbers: docs/script.md |
| AA | `heal_status` |  |  | takes the effect of the variable 7E:23C7 from both players; all effects when that is 0 |
| AB | `reset` |  | ends | starts the game anew, as after switching on |
| AC | `cast_by_dog from, formula, power, targets` | from:object formula:expr power:expr targets:exprs0 |  | as $9E; 7E:3BC1 keeps the dog out of the targets when it has no hit points |
| AD | `set_place x, y, px, py` | x:varT.s16 y:varT.s16 px:tile py:tile |  |  |
| AE | `set_place x, y, px, py` | x:varL.s16 y:varL.s16 px:tile py:tile |  |  |
| AF | `call script(values)` | args:args script:far | later | the same with arguments |
| B0 | `call script(values)` | args:args script:num8 | later |  |
| B1 | `call script(values)` | args:args script:num16 | later |  |
| B2 | `call script(values)` | args:args script:near8 | later |  |
| B3 | `call script(values)` | args:args script:near16 | later |  |
| B4 | `start script(values)` | args:args script:far |  | the same with arguments |
| B5 | `shoot effect, from, x, y, z, toX, toY, speed` | effect:expr from:object x:expr y:expr z:expr toX:expr toY:expr speed:expr |  |  |
| B6 | `cycle_colors palette, first, last, speed` | palette:expr first:expr last:expr speed:expr |  | moves colours of a palette round; a negative speed: the other way |
| B7 | `stop_cycle palette` | palette:expr |  | ends the moving of the colours |
| B9 | `step_by who, dx, dy` | who:object dx:expr dy:expr |  | moves an object by some pixels at once when nothing is in the way; 7E:23E3 tells whether it did |
| BA | `spawn_tile kind, x, y` | kind:kind8 x:tile y:tile |  | as $3C without flags |
| BB | `damage_no_flash who, amount` | who:object amount:expr |  | as $92, with the number but without the hit animation |
| BC | `stop_boy` |  |  | stop_object for the boy |
| BD | `free_boy` |  |  | free_object for the boy |
| BE | `stop_dog` |  |  | stop_object for the dog |
| BF | `free_dog` |  |  | free_object for the dog |
| C0 | `stop_players` |  |  | stop_object for both |
| C1 | `free_players` |  |  | free_object for both |
| C2 | `spawn_later kind, x, y` | kind:kind8 x:tile y:tile |  | puts an object in the list of those that come when their place is near the screen |

Not used, the handler stops the processor: 01, 02, 03, 06, 0F, 13, 1F, 24, 25, 28, 2F, 34, 35, 36, 37, 3E, 40, 41, 4F, 53, 56, 57, 67, 6B, 72, 8B, B8.

## Operations of expressions

Bit 7 of the operation ends the expression. The interpreter keeps one value; `push` puts it on the stack as the left side of an
operator that follows.

| No. | In a script file | Bytes behind it | What it does |
|---|---|---|---|
| 01 | a number | 1 (s8) |  |
| 02 | a number | 1 (u8) |  |
| 03 | a number | 2 (s16) | not used: the scripts have such numbers as u16 |
| 04 | a number | 2 (u16) |  |
| 05 | `flag[...]`, saved | 2 | 1 when the flag is set, else 0 |
| 06 | `s8[...]`, saved | 2 |  |
| 07 | `u8[...]`, saved | 2 |  |
| 08 | `s16[...]`, saved | 2 |  |
| 09 | `u16[...]`, saved | 2 |  |
| 0A | `flag[...]`, temporary | 2 |  |
| 0B | `s8[...]`, temporary | 2 |  |
| 0C | `u8[...]`, temporary | 2 |  |
| 0D | `s16[...]`, temporary | 2 |  |
| 0E | `u16[...]`, temporary | 2 |  |
| 0F | `flag[...]`, of this script | 1 |  |
| 10 | `s8[...]`, of this script | 1 |  |
| 11 | `u8[...]`, of this script | 1 |  |
| 12 | `s16[...]`, of this script | 1 |  |
| 13 | `u16[...]`, of this script | 1 |  |
| 14 | `! value` |  | 1 when the value is 0, else 0 |
| 15 | `~ value` |  |  |
| 16 | `- value` |  |  |
| 17 | `left * right` |  |  |
| 18 | `left / right` |  | the divisor is one byte |
| 1A | `left + right` |  |  |
| 1B | `left - right` |  |  |
| 1C | `left << right` |  |  |
| 1D | `left >> right` |  | keeps the sign of a signed value |
| 1E | `left < right` |  |  |
| 1F | `left > right` |  |  |
| 20 | `left <= right` |  |  |
| 21 | `left >= right` |  |  |
| 22 | `left == right` |  |  |
| 23 | `left != right` |  |  |
| 24 | `left & right` |  |  |
| 25 | `left \| right` |  |  |
| 26 | `left ^ right` |  |  |
| 27 | `left \|\| right` |  | both sides are always worked out |
| 28 | `left && right` |  | both sides are always worked out |
| 29 | between the two sides of an operator |  | puts the value on the stack |
| 2A | `randomWord` |  | a random word |
| 2B | `random(value)` |  | a random number from 0 to the value - 1 |
| 2C | `choice(value)` |  | the player chooses one of the marks in the message window; the value is where the hand starts |
| 2D | `lastSpawned` |  | the object made last; it is kept until `release` or `remove` |
| 2E | `self` |  | the object of this script |
| 30-3F | the numbers 0 to 15 | | |
| 40-4F | the numbers -16 to -1 | | |
| 50 | `boy` |  |  |
| 51 | `dog` |  |  |
| 52 | `player` |  | the one the player controls |
| 53 | `partner` |  | the other one, 0 when there is no player |
| 54 | `events` |  | why the script was started (see on_event); $10, $20 after a wait |
| 55 | `word(value)` |  | the word at an address of work RAM |
| 56 | `byte(value)` |  | the byte at an address of work RAM |
| 57 | `dogIsPlayer` |  | 1 when the player controls the dog, else 0 |
| 58 | `frames` |  | counter of the frames, low word |
| 59 | `framesHigh` |  | the same, high word |
| 5A | `shopBuy(value)` |  | the ring menu of the goods around the object: 0, 1, 2 |
| 5B | `shopSell(value)` |  | the ring menu of what can be sold: 0, 1, 2, 3 |
| 5C | `alive(value)` |  | 1 when the object has more hit points than the damage waiting for it, else 0 |
| 60-6F | the numbers 16 to 31 | | |

Not used: 00, 19, 2F, 5D, 5E, 5F. All but 00 stop the game in a loop.
