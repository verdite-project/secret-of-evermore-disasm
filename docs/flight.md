# The flight over the world map

`Flight_Run` (C0:BC00) replaces the loop of the game from the first picture of a flight to the last. It has its own scrolling, sprites, fades and pad handling; tasks and objects of the map stand still.
The caller loads a map afterwards. The files of its pictures: [formats/graphics.md](formats/graphics.md).

## Who starts it

- the script command `fly`, with mode, start, end and angle as parameters;
- `Ring_DebugFlight` (CE:983E), a function of the ring menu: mode 1; with L or R pressed mode 2 with a fixed way.

The number of the place where the machine came down is in `landingPlace` ($FFFF = none); the script decides which map that is.

## Modes

| `flightMode` | Begins with the view | |
|---|---|---|
| 0 | from above | the player steers |
| 1 | from above | take-off from the place `landingPlace`: the machine rises and turns by itself; at a `descent` below $1F it goes over to the view with the horizon and the player steers, or, with bit 8 of `scriptState22EE`, the flight ends there |
| 2 | from above | from start to end by itself, with the sound of the machine, but the picture is of the boy and the dog, who fall; $200 frames, at the end it leaves |
| 3, 4 | from above | the second half of such a way: `flightTime` begins at $100. Mode 4 turns faster |
| 5 | horizon | the picture appears during a short descent, then the player steers |
| 10, 11, 20-23 | horizon | without the player: a script of `AutopilotScripts` presses the buttons |

A script of `AutopilotScripts` is a row of words: a number of frames and the buttons for them. $FFFF sets place, descent and angle; $FFFE begins to fade out; 0 ends. At the end the game reads a word at the address $4000, a register that nothing answers, where the
buttons $4000 (Y, leave) were meant.

## Steering

| Button | |
|---|---|
| up, down | speed up, down; below 0 the machine goes backwards. `maxSpeed` $07FF, `minSpeed` -$03FF, a step of $30; $100 = half a pixel a frame |
| left, right | turn, at most `maxTurnSlow` ($100); with X held `maxTurnFast` ($240) |
| A, B | higher, lower |
| L, R | the other view; from above only as long as `descent` is below $80 |
| Start | small map on or off; the picture moves $1C lines aside for it |
| Y | leaves the flight, but the bit is taken out of what the player holds: only the game itself uses it |

Speed and turn run out by themselves when their buttons are up.

`descent` is the height: 0 = highest, $9F = on the ground. Going lower than $7F in the view with the horizon changes to the view from above; going higher than $6F there changes back, if the machine came from it.

**Landing.** At $9F each further step down looks for the machine in `LandingPlaces` (`Flight_FindLandingPlace`): five rectangles, 5 bytes each, in units of 8 pixels. In one of them the flight ends with its number, anywhere else nothing happens. A new place is a new entry in
front of the last one, whose bit 7 ends the list.

## Position

`flightX`, `flightY` are in half pixels, 0 to $7FF: the world is 128 x 128 cells of 8 pixels and repeats. `flightAngle` has the angle in the high byte, $100 = a full turn, growing to the left. `Flight_Move` adds sine and cosine of the angle, times the speed, to `moveX`, `moveY` and takes
the whole part of them to the position.

## View from above

Mode 7 for the whole picture, one matrix for all lines (`Flight_SetMatrix`): rotation by the angle, size from `GroundScales` by `descent`. `FlightTop_Run` writes it in the blank, then runs steering and drawing.

## View with the horizon

Two PPU modes in one picture, changed by IRQ:

1. `Flight_SkyIrq` at line 5: mode 2, the sky on BG1. A table with an offset for each column (BG3) tilts it by `tilt`: 32 steps, 15 = level. `Flight_BuildSkyOffsets` makes it from `SkyOffsets`.
2. `Flight_GroundIrq` at `horizonLine`: mode 7, the ground. Each line has a matrix of its own, by HDMA channels 6 (M7A, M7B) and 7 (M7C, M7D).

`Flight_BuildMatrixTables` makes the matrices without a multiplication: `PackedPerspective` holds sine times size for 65 angles ($00-$40) and 256 depths. Cosine and the other quarters are other rows and signs of the same table. The depth grows by `depthStep` / 256 from line to line.
A strip of 64 sprites with clouds covers the horizon and tilts with the sky. `HorizonLines`, `DepthSteps`, `SkyLifts` and `GroundShifts` give all values that depend on the height.

The table is unpacked to 7F:0000, over the cells of the map: this is why the map has to be loaded again.

## Looks

The world has 256 tiles of 256 colours and 128 x 128 cells, in one packed block each. In the modes 2 and 3 no machine is to be seen: the boy and the dog fall through the picture, the dog as it looks in the time `storyEra` (`FallingDogAnimations`, `FallingDogPalettes`). `secondMachine` chooses the later machine.

## Left over

`Flight_StartTileAnimation` notes an animation of the ground tiles, but what would show it (`Flight_StepTileAnimation`) is never called. The fades in (`FlightTop_FadeIn`, `FlightHorizon_FadeIn`) and `Flight_StepTiltToLevel` are not called either: the brightness has a goal and
steps to it.
`Flight_BuildSkyOffsets` takes a wrong bank for its second row and writes bytes of another table, which the PPU does not show.
