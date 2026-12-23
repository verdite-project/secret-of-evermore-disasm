# The engine

From the reset to one frame of the game, and the records that all parts share. Names are those of the database; `python tools/show.py <name>` prints a routine with
its header, callers and callees. How the map moves and changes its look: [world.md](world.md).

- [Machine](#machine)
- [From reset to the game](#from-reset-to-the-game)
- [One frame](#one-frame)
- [Interrupts](#interrupts)
- [Queues and transfers](#queues-and-transfers)
- [Coordinates and camera](#coordinates-and-camera)
- [Objects](#objects)
- [Pictures](#pictures)
- [Sprites on the screen](#sprites-on-the-screen)
- [Text windows](#text-windows)
- [The flying machine](#the-flying-machine)
- [Where things are](#where-things-are)

## Machine

Code runs in the banks $80-$BF with FastROM, D = 0, mostly with 16-bit A and index. DB is $80 for the PPU and low RAM or $7E for the objects; low RAM is seen in
both. Only the reset and the vectors run in bank 00, which shows the same bytes C0:8000-FFFF.

There is no memory allocation. Objects, tasks and drawing requests come from fixed arrays with lists; bank $7F is divided by hand:
map cells and blocks from 7F:0000, the LZ ring at 7F:A000, tile pictures of the windows, scratch space from 7F:C300.
A saved game keeps parts of 7E:2258-2532 ([menus.md](menus.md#a-saved-game)); 7E:2834-28FB are script variables of the map.

## From reset to the game

1. `Vector_Reset`, `Reset_Start`: registers, all RAM and VRAM cleared, `randomState` stirred, sound program uploaded, splash screens (`Splash_Show`).
   `System_SoftReset` comes here too, without the upload.
2. `Main_Start`: reads settings from save RAM, `Main_PlayIntro` runs `Intro_Play`: the intro is a map with a script like all others.
3. Start screens: choice of a saved game (`LoadScreen_Run`) or `NameEntry_Run`.
4. `Game_ResetState` starts the first script task (`Task_StartFirst`).
5. `Main_PlayMap` loads the map `mapNumber` (`Map_Load`, [scene.md](scene.md#loading-and-changing)), starts its script (`Task_StartMapScript`) and loops over frames. It comes back when bits 3-5
   of `stateFlags22EA` are all set: Start sets bit 5 while bit 3 is set, which skips the intro. Game over is `Main_GameOver` ([world.md](world.md#game-over)).

A change of the map is a script command: it fades out, loads the next map inside the loop and goes on.

## One frame

`Main_RunFrame` is one frame of the game. Text, menus and fades that make the game wait call it themselves, so frames nest inside a script command.
`Main_RunShortFrame` is a shorter one, in which only camera, objects' pictures and portraits go on.

| Step | Routine | What |
|---|---|---|
| 1 | `Buttons_CheckSequences` | history of the pad, compared with fixed sequences of buttons (table CC:F216); then `frameClock` counts |
| 2 | `Main_GameOver` | if `fallenPlayer` holds the boy |
| 3 | `Task_RunAll`, `LightCircle_Step` | script tasks, in the order of `taskList`; circle of light ([world.md](world.md#weather-light-waves-earthquake)) |
| 4 | `Object_StepAll` | objects: damage, behaviour, animation ([Objects](#objects)); then the step trigger under the controlled object |
| 5 | `Status_StepAll`, `Stats_FlashCharge` | effects that last; attack gauge of the players |
| 6 | `Screen_StepFade` | `screenBrightness` one step towards `brightnessGoal` |
| 7 | `Sound_StepFade` | volume of a sound fade |
| 8 | `StatusBar_Step` | status bars |
| 9 | `Portrait_Draw` | faces of a talk |
| 10 | `Map_StepFrame` | colours of the map, moving parts, animated tiles, cut blocks, earthquake, rain; camera; scroll mode; new columns and rows of the map. Then a step of the money sign (7E:0DEB) if it is shown |
| 11 | `Object_DrawAll` | a DrawRequest for each object |
| 12 | `Effect_StepAll`, `Missile_DrawAll`, `HitNumber_StepAll` | effects, missiles, numbers of damage |
| 13 | `Message_Step` | message window at the bottom |
| 14 | `Sprite_DrawRequests`, `Quake_StepTime`, `Sprite_FinishList` | sprites in the order of depth; time of the earthquake; end of the list |
| 15 | `Path_UseSpareTime` | the rest of the time until the NMI goes to long calculations of the behaviours (six records from 7E:3C12, in slices); then `Sprite_RecycleSlots` |

Steps 3 to 5 are left out while `fallenPlayer` is $FFFF. The ring menus are not in this list: `Main_PlayMap` looks at bits 1 and 2 of `ringResult` between two frames and
runs the menu of the boy or the dog, which has a loop of its own.

A frame that takes longer than 1/60 second simply shows later. `Sprite_FinishList` sets `spritesReady` only when the list is complete, so the NMI never shows half of it.

## Interrupts

**NMI** (`Vector_Nmi`), in this order: brightness; sprite pictures and OAM if `spritesReady`; scroll registers; CGRAM queue; VRAM queue and tile queue; `frameCount`; HDMA; pads;
`nmiHook`. `vramLock` and `cgramLock` keep it off the PPU while a map is loaded. `nextNmiHook` becomes the hook at the end of the NMI in which it is found.

**IRQ** (`Vector_Irq`) calls `irqHook` at the line and dot that `Irq_SetHandler` was given. A handler sets the next one itself. Two users: the
striped scroll mode of maps (`ScrollStripes_Irq`) and the horizon of the flying machine (`Flight_SkyIrq`, `Flight_GroundIrq`). The handlers for a window whose text
scrolls (`Window_SoftEdgeIrq1` to `8`), for the status bar (`StatusBar_ScrollIrq`) and for a curtain of light (`Curtain_InIrqTop`) are there too, but nothing starts them.

**Pads**: `padHeld` is what is down. A bit in `padPressed` stays until somebody takes it with `Pad_UsePresses` or the button goes up.

## Queues and transfers

| Queue | Entries | Filled by | With the screen off |
|---|---|---|---|
| `vramQueue` | 64 VramJob | `Vram_Copy`, `Vram_CopyMode`; new rows and columns of a map, animated tiles | copied at once |
| `cgramQueue` | 32 CgramJob | `Cgram_Copy` | copied at once |
| `tileQueueWords`, `tileQueueAddrs` | 64 words | single cells: moving parts, cut blocks | |
| `smallUploads`, `bigUploads` | sprite pictures of this frame | `Sprite_LoadSmallPicture`, `Sprite_LoadBigPicture` | |

No queue tests whether it is full. The source of a job must stay until the NMI. `uploadBudget` limits the sprite pictures of a frame; a part of a
sprite whose picture does not fit any more is missing for that frame.

## Coordinates and camera

- Map positions are pixels from the upper left corner of the map, 16 bits, y downwards. `Object::xPos` and `yPos` are the middle of the feet.
- A **block** is 16 x 16 pixels, a cell of `mapCells`. `cell = 2 * (y / 16 * mapColumns + x / 16)`. Scripts place objects in units of 8 pixels.
- `zPos` is the height above the ground in 1/16 pixel; it changes only the picture, not the depth.
- `level` is not a height in pixels but the storey ($00 the highest, $10, $20, $30). The blocks carry it too, and an object meets walls of its own level only
  ([attributes](scene.md#attributes-of-a-block)).
- Directions are 0 up, 2 up-right, 4 right .. $E up-left (`Math_Direction8`).
- **Camera** (`Camera_Step`): `cameraX`, `cameraY` follow the `controlledObject` when it leaves an inner window (`cameraMarginLeft` to `cameraMarginBottom`: distances to the edges) and stay inside
  the limits `scrollMinX` to `scrollMaxY`, which a script can narrow. A second object (`secondCameraObject`) is kept in view as well. A script can lead it to a place:
  target `cameraGoalX`, `cameraGoalY` ($FFFF = none), speed `cameraSpeed` in 1/16 pixel. More: [world.md](world.md#camera).
- `screenX = cameraX + shakeX`: the earthquake moves the picture, not the camera. Everything that is drawn subtracts `screenX`, `screenY`.

## Objects

30 records of $8E bytes (`Object`) at 7E:3DE5 for the persons, enemies and things of a map, then the two players with $AE bytes (`Player`): `boy` and `dog`.
The `Player` records follow the array, so a comparison of the address with `boy` tells players from others.

| List | Head | Holds |
|---|---|---|
| active | `firstObject` | objects that act. Off the screen by more than 48 pixels they go to the idle list, if `activeObjects` has reached `activeLimit` |
| idle | `firstIdleObject` | objects of the map that do not act; they come back when they are on the screen (`Object_Activate`) |
| free | `firstFreeObject` | |

`Object::next` links all three. `Object_Allocate` takes a free record (a `brk` stops the machine when there is none), `Object_Create` makes an object of a kind at `xArg`, `yArg`, `Object_Remove` takes it away. A
script may still hold its address: `scriptRefs` counts the tasks, and as long as it is not 0 the record is only marked as dead.

`Object_StepAll` goes over the active list. For each object: attributes of the cell, fall (`zPos`, `zSpeed`), the damage that others have added (`damage`), then the program of
its kind (`Object_Think`, table `ObjectPrograms`) unless an animation holds it, then one step of the animation (`Anim_Run`).

### Flags

`Object::flags`:

| Bit | Meaning |
|---|---|
| $0001 | rests: neither program nor animation. $2000 sets it after one more step |
| $0002 | takes no part in fights |
| $0004 | side: attacks meet objects of the other side only |
| $0008 | dead, but a script still refers to it |
| $0020 | a script leads it: the program stands still |
| $0040 | an animation runs that must come to its end first (`Anim_StartHeld`) |
| $0080, $0400, $0800 | walls: $0800 none at all, $0400 only the edge of the map |
| $0100, $0200 | in the active list; in the idle list |
| $1000 | left out by the pass |
| $4000 | takes no damage |

`Object::flags2`, events and states:

| Bit | Meaning |
|---|---|
| $0001, $0002, $0004 | the step was blocked; the step went along an obstacle; no going along obstacles. Cleared each frame |
| $0008, $0010, $0020 | `damage` has to be taken; it is shown as a number; the hit animation starts |
| $0040 | an attack missed |
| $0100, $0200 | at its end the animation starts again; or the object rests |
| $0400 | the damage waits one frame, and the script of the object hears of it |
| $1000 | stands still |
| $2000 | half the damage |
| $4000, $8000 | the shadow, the picture is not drawn |

Damage from `Damage_Add` (A = amount, Y = object) only adds up here; the pass of the object takes it, so the order of the objects does not matter.

### Kinds

`Object::kind` is the address of an `ObjectKind` record in bank $8E ([scene.md](scene.md#tables)): name, program, flags, palettes, size, fight values and animations. The records of the players
are copied to RAM (`boyKind`, `dogKind`), where level and equipment change them: the same code reads `>$8E00xx,x` in both cases, as low RAM is visible in bank $8E.
The attack value counts by the gauge `charge`: a quarter below $200, half below $400, once to $800, twice to $C00, then four times (`Attack_GetPower`).

### Scripts

A script is a `Task`: 20 records at 7E:28FC, run in the order of `taskList`. `Task_Start` makes one from a number in the script table D2:8000, `Task_StartObjectScript` the
script of an object (`scriptId`) with the reason in `scriptFlags`. Tasks start from a map, a trigger, an object that is talked to, hit or killed, or an item.

## Pictures

**Animation.** An animation descriptor in bank $C4 has 4 bytes: address of the animation script (24 bits) and a flag byte: $40 = the first of 4 descriptors, for up, right, down
and left; $80 = the first of 8, for each direction. `Anim_StartForDirection` takes the one for the direction of an object and starts it unless it is running already, `Anim_Start` starts one in any case.
The script is a row of bytes; a command is a number of 7 bits, and bit 7 marks the last one of this step (table D0:8000):

| Command | Meaning |
|---|---|
| 1-$1E | wait that many steps |
| $1F | wait at random: two bytes, range and least |
| $20 | wait: a byte |
| $22-$2B | picture: a word, the address of the frame; the command gives the bank ($CA + command - $22) |
| $2C | picture of the shadow, 3 bytes |
| $42 | a step ahead by a byte / 4 pixels |
| $4F | a dead object: ends here, with the death animation |
| $50 | offset of the picture, 2 words |
| $53 | end: starts again, rests or gives the object back to its program |
| others | sounds, hits, missiles, palettes: D0:8000 |

**Frame.** Number of parts, box, then parts of 5 bytes, each a picture of 8 x 8 or 16 x 16 pixels: header of `Sprite_DrawFrame`. The pictures are numbers in
the tables D8:0000 and EC:0000 ([packing.md](formats/packing.md#sprite-pictures)).

## Sprites on the screen

1. `Object_DrawAll` writes a `DrawRequest` for the picture and one for the shadow of each object; `Sprite_InsertRequest` puts it into a list by `depth` (y, with
   the level added; larger = in front). 17 marks divide the list into classes of 64 lines, so that the search is short.
2. `Sprite_DrawRequests` goes from the front to the back, as the first sprites in OAM lie on top, and calls `Sprite_DrawFrame`.
3. Each part looks its picture up in the slots of VRAM $6000. If it is in none, it takes the slot that has been unused for the longest time, unpacks the picture
   and notes it for the NMI. There are 128 slots for 8 x 8 pictures and 96 for 16 x 16.
4. A slot is given back only after the frame that showed it is gone (`Sprite_RecycleSlots`): so a picture used in every frame is loaded once.

`Sprite_ReserveSlots` takes slots away when a menu needs their VRAM.

Sprite palettes: slots 6 and 7 belong to the players, the others are given out by address (`Palette_GetSlot`): `paletteSlots` holds which palette is in which slot ([world.md](world.md#sprite-palettes)).

## Text windows

BG3 holds up to eight windows (`Window`, from 7E:034D on). `Window_Open`, `Window_ShowRows` (unrolls it, a row a frame) and `Window_Close` make them, the text printer `Text_Print` draws letters of
varying width into tile pictures in bank $7F. `Message_Add` queues texts for the window at the bottom, which `Message_Step` shows one after the other. Texts are found
by number with `Text_Find` and are packed (`Text_Unpack`).

## The flying machine

`Flight_Run` replaces the loop of the game: Mode 7 seen from the top (`FlightTop_Run`) or towards the horizon (`FlightHorizon_Run`), with own scrolling, sprites and fades. It ends over one of the
`LandingPlaces` with the number of a map: [flight.md](flight.md).

## Where things are

| Range | Module | What |
|---|---|---|
| C0:8000-88A2, 8B66-8DB1 | system | reset, NMI, IRQ, queues; main program |
| C0:8DB2-A87E | sprite | slots, frames, order, pictures |
| C0:88A3-8B65, A87F-B148 | math | tables; roots, products, random below n, directions |
| C0:B149-B393 | strings | text buffers, numbers to text |
| C0:B394-B74B | splash | intro and splash screens |
| C0:BC00-FFAF | flight | flying machine |
| C0:FFB0-FFFF | system | header and vectors, fixed |
| C0:B74C-BBFF, CC:C88C-CCF4 | tiles | background tiles |
| CC:AB10-B5F1, C436-C88B, CCF5-CE29 | window | windows, messages, portraits, texts by number |
| CC:B5F2-C435 | menu | name entry, trade goods and charms |
| CC:CE2A-CE98 | tasks | start of tasks |
| CC:988D-9DAE, D0:8E80-9378 | mapload | unpacking, loading of a map |
| CE:E08B-E631 | main | loop of the game, one frame, fades, game over |
| D0:8000-8E7F, C7-C9 | animation | commands of the animation scripts; the scripts |
| D0:9379-A0B1 | scroll | places on the map, camera, layers |
| D0:A0B2-A7EA | maptiles | animated tiles, moving parts, cut blocks |
| D0:A7EB-D61C | palette | palettes, colour cycles, fades |
| CE:DF85-E08A, D1:8000-AD16, D1:C5AE-C73E | effect | effects of formulas |
| D1:BDC4-C5AD, D1:C73F-CB99 | weather | rain, waves, circle of light |

`db/modules.txt` has the exact cuts and the other modules.
