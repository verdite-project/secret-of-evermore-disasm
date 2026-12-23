# The map on the screen

How a map comes and goes, how it moves, and what changes its look: colours, moving parts, weather, light, waves. The record of a map and its tables: [scene.md](scene.md). The place of all this in a
frame: [engine.md](engine.md#one-frame). `python tools/show.py <name>` prints each routine named here.

- [From map to map](#from-map-to-map)
- [Camera](#camera)
- [New edges](#new-edges)
- [Layers that move by themselves](#layers-that-move-by-themselves)
- [Moving parts, animated tiles, cut blocks](#moving-parts-animated-tiles-cut-blocks)
- [Colours of the background](#colours-of-the-background)
- [Sprite palettes](#sprite-palettes)
- [Brightness](#brightness)
- [Weather, light, waves, earthquake](#weather-light-waves-earthquake)
- [Game over](#game-over)

## From map to map

`Main_PlayMap` loads `mapNumber` with `Map_Load`, starts the script of the map (`Task_StartMapScript`) and runs one `Main_RunFrame` after the other. A change of the map happens inside this loop: the
script command `load_map` fades out, loads and starts the new script itself. The loop ends only when bits 3 to 5 of `stateFlags22EA` are all set.

`Map_Load` works with the screen off and the queues of the NMI locked. What it sets back to a start value:

- the script variables of camera and layers (margins, limits, speed, `freeLayer` and its factors), and the looks of the two players;
- objects (`Object_ResetForMap`), sprites, windows, status bars;
- colour cycles, palettes of sprites, tile queue, moving parts (state 0).

The bank $7F is used twice: the list of tiles is unpacked to 7F:C300, its tiles go to VRAM; then the same place takes the packed planes of the blocks. The three planes become records of 8 bytes by a trip through VRAM: written
plane by plane, read back with another step.

After a menu that needed VRAM for itself, `Map_Restore` brings palettes, tiles and layers back. Cells, blocks and objects have stayed in memory.

## Camera

`Camera_Step` once a frame:

1. The goal is `cameraGoalX`, `cameraGoalY`; when they are negative, the place where `controlledObject` is not nearer to an edge of the screen than `cameraMarginLeft`, `Right`, `Top`, `Bottom`. Then the same for `secondCameraObject`.
2. It stays between `scrollMinX`, `scrollMinY` and `scrollMaxX`, `scrollMaxY`. `Map_Load` sets them to the whole map, a script may narrow them.
3. The way is at most `cameraSpeed` / 16 pixels; what is left of a pixel stays in `cameraFraction`, and a layer with a speed of its own uses it.
4. `screenX`, `screenY` = camera + earthquake. `cameraLeft` to `cameraBottom` tell the scripts what is on the screen.

`Camera_Place` jumps there and draws the layers anew; `fade_in`, `fade_to` and `set_brightness` do this when the screen was dark. `Camera_JumpAll` (script command `shift_world`) moves the camera and all active objects by multiples of 512
pixels. The maps of the layers in VRAM repeat after 512 pixels, so nobody sees it: a corridor without an end.

## New edges

The map of a layer in VRAM has 32 x 32 cells of 16 pixels. `Map_QueueNewEdges` compares the scroll values of each layer with the range that is there (`layer1Top` .. `layer2Right`) and gives at most one row and one column of each layer to
`vramQueue`, from the buffers `rowBuffer1`, `columnBuffer1` and so on.

A single changed cell takes another way: the tile queue, 10 words a frame (`tileQueueRoom`), only when it is on the screen.

## Layers that move by themselves

`scrollMode` is the byte 8 of the map; tables `ScrollStarts` and `ScrollSteps`. The step makes the scroll values of BG1 and BG2 from `screenX`, `screenY`.

| Mode | Maps | |
|---|---|---|
| 0 | 118 | both with the camera |
| 1 | 1 | BG2 with the camera; BG1 against the player inside of the map, with a mosaic that changes by chance: a reflection |
| 2 | 6 | BG1 is the free layer, at 20/16 of the speed: nearer than the ground |
| 3 | 0 | BG2 is the free layer, at 12/16: farther away |
| 4 | 1 | stripes from line 832 of the map on, each with a speed of its own for BG1 and BG2 |
| 5 | 1 | three stripes, the first one drifts by itself |

Place of a **free layer** (`freeLayer`): `(screenX - scrollOriginX) * scrollFactorX / 16 + scrollShiftX`, the same for y. The origin and the shift are script variables; the factors come from the start routine
of the mode.

**Stripes**: `ScrollStripes_Step` writes lines and scroll values into the buffer that is not shown. `ScrollStripes_Irq` runs at the end of each stripe, sets x of both layers for the next one and orders the IRQ for its end. With stripes
`shownColumns` is $1C or $20, not $11: more of each layer is kept in VRAM.

## Moving parts, animated tiles, cut blocks

- **Moving parts** (doors, chests, bridges): `MapObject_SetGoal` sends a part to a state. Step by step, `MapObjects_Step` waits the time of the record and draws the stamp between two states; one stamp is in work at a time. With bit 15 of the state, or
  with the screen off, it changes at once. `mapObjectsBusy` tells a script when all are done. The stamp is XORed with the cells, so the same one leads there and back.
- **Animated tiles**: `TileAnim_Step` counts for each tile and gives the next picture to `vramQueue`, at most 10 in a frame; the others are a frame late. `TileAnim_Start` lets a script stop a group or run it a number of times.
- **Cut blocks**: an attack animation sets `cutAttackList` (places around the attacker). `Cut_StepAttack` takes the next of them, `Cut_Step` moves four of up to 24 cells a frame to the next block of their lists.

## Colours of the background

`cgramCopy` holds the colours as they were loaded. Cycles and fades work from it and write to CGRAM only, so stopping them brings the old colours back.

- **Palette sets**: a map can have more than seven palettes. `mapPaletteSet` (script variable) is where the seven begin in its list; `Palette_StepMap` loads them when it has changed. 20 of the files with scripts use it.
- **Colour cycles**: up to two for each of the 16 palettes. The row is sent in two parts, turned. Bit 0 of `stateFlags22EB` stops all of them.
- **Fade of the whole map** (`MapFade_Start`): every palette is mixed with one row of 16 colours by a share of 0 to $100. Started by the animation command and by the effect command `fade_map`.
- `Palette_DarkenMap` halves all colours, in `cgramCopy` too: only loading brings them back.
- `ColorFade_Start` fades one palette to a colour and back. Nothing calls it.

## Sprite palettes

A sprite palette has $20 bytes at D0:A7EB and is known by its address in bank $90; `paletteSlots` says which one is in which of the eight slots.

| Slot | |
|---|---|
| 0, 1 | reserved for a kind with a second palette (`paletteB`), else given out |
| 2 | of an effect: `Palette_GetSlot2` first gives all objects that show it their own palettes back |
| 3 | of missiles and effects; nobody asks who else uses it |
| 4, 5 | given out first |
| 6, 7 | boy, dog |

`Palette_GetSlot` finds the slot of a palette or loads it into a free one; when there is none, it takes slot 2. So the fifth palette of a map stands in a slot that the next effect takes away. `Palette_FreeUnused` frees the slots that
no object owns.

The colours of a player flash while an effect lasts (`Player::colorStates`, a bit for each reason): `ColorState_StepAll` replaces the last two colours of the palette, every second frame, by the next ones of the row for this bit. With several bits the rows take turns.

## Brightness

`screenBrightness` goes one step a frame to `brightnessGoal` (low byte, bit 15 = there is a goal): `Screen_StepFade`, inside the frame, so the game goes on. `Screen_FadeOut` and `Screen_FadeOutMusic` wait instead: each step is a frame in which the game stands
still. Bit 7 of `screenBrightness` is the forced blank; no fade works on it.

## Weather, light, waves, earthquake

| What | Ordered by | How |
|---|---|---|
| **Rain** | script variable `weatherState`: 1 starts, 2 runs, below 0 ends; effect command `rain` | 64 drops as sprites, 32 of them in each frame, moved by the wind and by the camera. The wind changes by chance, and with it one of four pictures with another slant. Takes sprite slots away while it lasts |
| **Circle of light** | script variables `lightX`, `lightY`, `lightRadius`, `lightGrowth`, `lightState`; effect `teleport` | window 1 for each line by HDMA channel 5, two tables in turn. The radius moves by the speed until the circle is all open or closed |
| **Waves** sideways | effect command `waves_x` | scroll values for each line from the sine table, HDMA channels 3 and 4 |
| **Waves** up and down | effect command `waves_y` | the same for y, channels 5 and 6 |
| **Earthquake** | `quakeOn`, `quakeTime`, `shakeWidth`, `shakeHeight`; effect command `quake` | `shakeX`, `shakeY` by chance each frame. Only the picture moves, not the camera |

The circle of light and the waves up and down share HDMA channel 5: they cannot run together. No script of an effect uses `start_waves_x` and `waves_x`, and nothing calls the fade with waves (`WaveFade_Step`).

What a formula adds to the picture: [formats/effects.md](formats/effects.md).

## Game over

A dead boy whom nothing revives is written to `fallenPlayer` by the animation command `dying`, and the next frame calls `Main_GameOver`. It sets the cell to $FFFF, with which `Main_RunFrame` leaves out tasks and objects, stops all effects, fades the background and all other objects to black, shows a text, plays a song, and starts
the machine again with `System_SoftReset`; with bit 6 of `stateFlags22EA` it lets `Main_PlayMap` come back instead. The dog does not end the game.
