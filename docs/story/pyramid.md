# The pyramid, and the hideout of Tiny

Before: [antiqua_forest.md](antiqua_forest.md). After: the ceremony in [Nobilia](nobilia.md#the-ceremony).

South of the [forest and the camp](antiqua_forest.md). Rimsala keeps one of the two Diamond Eyes here; the other lies in the [Halls of Collosia](halls_of_collosia.md). Beside the pyramid a small cave leads to the hideout in which Tiny sits much later in the story.

| Map | Name | What |
|---|---|---|
| `$06` | `PYRAMID_OUTSIDE` | in front of it, and its steps up to the top |
| `$55` | `PYRAMID_1` | the first part: moat, axe, four gates |
| `$56` | `PYRAMID_2` | the second part: most of the chests, the way to the top |
| `$58` | `PYRAMID_RIMSALA` | Rimsala and six statues |
| `$64` | `SMALL_OGLIN_CAVE` | the way to the hideout |
| `$57` | `OGLIN_HIDEOUT` | the hideout |

```
python tools/game/mapscripts.py flags reunitedInPyramid                         # what waits for the two to be together
python tools/game/mapscripts.py flags dogShutInPyramid
python tools/game/mapscripts.py exits 06
```

## Two players apart

Until `reunitedInPyramid` boy and dog are two players who can be on different maps. `boyPyramidPart` and `dogPyramidPart` say where each is: 0 in front, 1 and 2 in the parts of the pyramid. SELECT goes over to the other one, with a change
of the map if need be (`PyramidOutside_ChangePlayer`, `Pyramid1_ChangePlayer`, `Pyramid2_ChangePlayer`); `boyPlaceKept` and `dogPlaceKept` let each go on where he was left. The one who is elsewhere is hidden outside the picture.

| Place | Event | Needs | Sets |
|---|---|---|---|
| in front | `PyramidOutside_PressGatePlate`: the gate is open while somebody stands on the plate beside it, so only the other one can go in | | `pyramidGateOpen`, `boyHoldsGate` or `dogHoldsGate` |
| in front | the boy steps off while the dog is in the first part: it is shut in. He refuses to walk away without it (`PyramidOutside_RefuseToLeaveDog`) | | `dogShutInPyramid` |
| first part | `Pyramid1_DogJumpsNorth`: only the dog can jump over the moat behind the gate | dog | |
| steps outside | too steep for the dog, says the boy, once | | `steepWayRefused` |
| first part | `Pyramid1_CallAxeGuards`: two Sons of Anhur with 500 hit points each | no Bronze Axe yet | `axeGuardsCalled` |
| first part | `Pyramid1_GetBronzeAxe` | both guards beaten | `axeGuardsBeaten`, `hasBronzeAxe` |
| first part | `Pyramid1_BreakWall4` | the Bronze Axe in hand | `reunitedInPyramid` |

The guards answer one hit in sixteen: one with a Hard Ball, the other with a Laser.

## Walls, stones, plates

**Thin walls.** Five in the first part and one in the second break for good (`pyramidWall1Broken` to `5`, `pyramidThinWallBroken`), and only by the Bronze Axe itself; no better axe counts. A secret wall in the second part opens without it (`pyramidSecretWallOpen`).

**Stones over the moat.** Seven rows, 1 in the west to 7 in the east. A row carries once, in one direction, and sinks behind the players for good (`pyramidStones1Sunk` to `7`). Rows 4 to 7 can be used only by both together.

**The great chamber.** Four plates, four gates. Each gate is open as long as somebody stands on its plate, and the camera shows which one it is (`Pyramid1_PressPlate1` to `4`).

**Cobras.** Seven of the stone cobras beside the ways wake when the plate in front of them is stepped on. The eighth sits in a pot that looks like a find (`Pyramid1_WakeCobra8`).

An old man in the first part saves the game. A chest there holds **Horace's Regenerate** for the Call Beads; it stays shut for those who never had beads from Horace (`callBeadsExplained`).

## Rimsala

At the top are two plates. They work only when the two are together, and the door opens when both are down (`PyramidOutside_OpenTopDoor`).

Six statues stand around Rimsala. A hit puts a statue to sleep (`PyramidRimsala_HitStatue1` to `6`). What this is good for:

- Rimsala stays in its place, where it can be hit, for 3 seconds and 3 more for each statue asleep (`secondsToRoam`). Then it leaves its wrapping for ten seconds, goes about and cannot be hit (`PyramidRimsala_LetRimsalaRoam`).
- Every seven seconds one of the statues casts Atlas, if it is awake (`PyramidRimsala_LetStatueCast`).
- After 18 seconds all statues wake again (`PyramidRimsala_WakeStatues`).

`PyramidRimsala_DefeatRimsala` sets `rimsalaBeaten` and gives a Diamond Eye. The first step outside brings the players from the top down to the gate (`cameDownFromRimsala`). From then on the plate beside the gate does nothing.

Once Aegis is beaten the moat in front of the pyramid is dry, and twelve more enemies are about.

## The hideout

It can be entered once the moat is dry, but not finished: the rock of Tiny lies there only after the return to the earlier worlds (`mungolaBeaten`). Horace tells of it in his [palace](nobilia.md#after-the-return).

1. **The gate.** Boy and dog stand on plates 1 and 2, SELECT changes between them, and Levitate moves the rock to plate 3 (`Hideout_LiftRock`, `hideoutRockOnPlate`). Then the gate opens for good (`hideoutGateOpen`).
2. **Walls.** Any axe breaks the three walls, only the Knight Basher or the Atom Smasher the rubble.
3. **Stones that warp.** Six in three pairs: 1 and 4, 2 and 5, 3 and 6.
4. **Tiny.** He throws Oglins, two for each of four places. Around him lie eight more stones. The right way is 1, 4, 7, 2; any stone that does not belong to it starts the count anew (`rightStones`), and Tiny goes to another place.
5. `Hideout_CatchTiny` (`tinyBeaten`): he gives the two Diamond Eyes back. The [Tinker](ebon_keep.md#the-tinker) needs them for his ship.

## Finds

| Where | What | Flags |
|---|---|---|
| in front, ground | 20 places | `pyramidOutside...Found` |
| first part, north | 3 Dry Ice | `pyramid1DryIceTaken` |
| first part, a row of five | 3 Vinegar, 2 Limestone, Honey, 3 Ash, Root | `pyramid1VinegarTaken` to `pyramid1RootTaken` |
| first part, west | Wings, Call Bead, Nectar, Pixie Dust, 3 Bone, 2 Wax, Biscuit | `pyramid1...Taken` |
| first part, middle and east | Petal, Biscuit, Essence, Call Bead, Horace's Regenerate | the same; `pyramidRegenerateTaken` |
| second part, fifteen in the south | 3 Water, two Essences, 2 Limestone, Nectar, 2 Dry Ice, 3 Ethanol, Wings, Grease, 2 Gunpowder, 3 Clay, 2 Meteorite, Acorn, Biscuit, 4 Feather | `pyramid2...Taken` |
| second part, elsewhere | two Petals, Nectar, Honey, 2 Iron, 2 Call Beads, Mushroom, 3 Limestone | the same |
| hideout | Honey, Essence, Pixie Dust, 3 Ethanol, Wings, Call Bead, Biscuit | `hideout...Taken` |

## Oddities

- The guards of the axe are called once in a game (`axeGuardsCalled`). The script does not call them again when the players leave in the middle of the fight, with SELECT for example, and the Bronze Axe is given nowhere else. So the axe can be lost for good (seen in a run: SELECT to the dog outside and back, and neither guards nor axe came any more).
- In `PyramidRimsala_LetStatueCast` the test for number 1 is missing. As long as statue 2 is awake it takes the turn of all others but the first.
- The hideout has two cells that would keep the partner back at a warp (`warpAlone1`, `warpAlone2`). They are always 0.
- `plate3Down` of the hideout is read but never set.
