# The Halls of Collosia

Before: [antiqua_forest.md](antiqua_forest.md). After: [pyramid.md](pyramid.md); the two can be done in either order.

One of the two Diamond Eyes lies here, with Megataur. The way in is in the north of the [forest](antiqua_forest.md). The other eye is in the [pyramid](pyramid.md).

| Map | Name | What |
|---|---|---|
| `$29` | `HALLS_MAIN` | the main hall: a great pit, four side doors, the door to Megataur |
| `$24` | `HALLS_DARK_MAZE` | first side door: dark passages, a bridge that goes back |
| `$2C` | `HALLS_PILLARS` | second: the Mini-Taur |
| `$23` | `HALLS_DARK_SMALL` | third: three gates and three plates |
| `$28` | `HALLS_LOWER` | under it: six plates, slimes, the floor that breaks |
| `$2D` | `HALLS_MAZE` | fourth: Madronius' brother, the Bronze Spear |
| `$2A` | `HALLS_MEGATAUR` | Megataur |

```
python tools/game/mapscripts.py exits 29                                        # the doors of the main hall
python tools/game/mapscripts.py flags hallsMazeDoorOpen                         # the switch and the door that belong together
python tools/game/mapscripts.py scripts 28
```

## The way through

Each side door of the main hall is opened by a switch that lies behind the door before it, and stays open.

| Place | Event | Needs | Sets |
|---|---|---|---|
| main hall | invisible paths over the pit (`HallsMain_RevealPath`) | Revealer | |
| main hall, beyond the pit | `HallsMain_PressDoorSwitch` | | `hallsDarkDoorOpen` |
| dark maze | `HallsDark_PressDoorSwitch` | the fall into the passage, see below | `hallsPillarsDoorOpen` |
| pillars | Mini-Taur, then `HallsPillars_PressDoorSwitch` | | `miniTaurBeaten`, `hallsSmallDoorOpen` |
| small dark hall | three plates in the right order open the way down | | |
| lower hall | plate, slimes, floor, `HallsLower_PressDoorSwitch` | | `hallsMazeDoorOpen` |
| maze | the brother and the Mad Monk | `knowsRevealer` for the brother | `knowsFireball`, `hasBronzeSpear` |
| main hall | `HallsMain_ThrowSpear`, `HallsMain_ExtendBridge` | a spear of bronze or better | |
| Megataur | `HallsMegataur_DefeatMegataur` | | `megataurBeaten`, a Diamond Eye |

The bridge over the great pit is not kept: on each visit the spear has to hit the switch again (`spearSwitchHit`).

A fall costs nothing but the way. `HallsMain_FallIntoPit` ends in a small room under the pit, from which a door leads back. After each of the first three falls in one visit somebody has a line about it, and after the
thirteenth there is one for the person at the controls (`HallsMain_CommentFall`). A woman beyond the pit saves the game.

## The side halls

**The dark maze.** A fall into its pit ends in one of two places: at the south edge in the room under the main hall (`HallsDark_FallToHallsMain`), everywhere else in a passage of its own (`HallsDark_FallIntoPassage`). The second fall is the way on. The bridge
`HallsDark_ExtendTimedBridge` goes back by itself: after two seconds the first time, and two seconds later after each further try, up to 13 seconds (`hallsBridgeDelay`).

**The pillars.** The Mini-Taur stomps again and again (`HallsPillars_LetMiniTaurStomp`): for a second nobody can move, then both lose 50. A hit in the half second before prevents it (`stompPrevented`).

**The small dark hall.** All three gates are open when the players come in, and in front of each lies a plate that works once for each visit. The way down is behind the third gate. It is open only after the plates 1, 2, 3 in this order.

| Plate | Opens | Shuts |
|---|---|---|
| `HallsSmall_PressPlate1` | gate 2 | gates 1 and 3 |
| `HallsSmall_PressPlate2` | gate 1 | gates 2 and 3 |
| `HallsSmall_PressPlate3`, as the third of the right order | gate 3 | |
| the same, in any other order | | all three |

**The lower hall.** One of six plates opens a door (`HallsLower_OpenEastDoor`), five do nothing. The slime room shuts behind the two until both slimes are dead. Then the floor: fifteen strips from west to east. A strip breaks ten frames after the first
step on it, and who steps there again falls to the room below; the floor is whole again after that (`HallsLower_ResetFloor`). So it is crossed once, without a stop.

**The maze.** The walls beside the room of the brother are drawn anew with the side from which the players come, so that a passage shows only to those who stand in it (`HallsMaze_LookFromWest` and three others). Madronius' brother teaches
**Fireball** (`HallsMaze_MeetBrother`) and gives the dog a Spiky Collar. The Mad Monk with 1000 hit points leaves the **Bronze Spear**. With it a second switch behind a pit answers (`HallsMaze_ThrowSpear`).

## Megataur

`HallsMegataur_Fight` lets it jump from place to place. In `HallsMegataur_Attack` it stamps one time in four (10 damage to each, the dog left with nothing at worst), else it casts Barrier, Call Up or Explosion, on the boy, the dog or both. After its defeat the
players stand in front of the Halls.

## Finds

| Where | What | Flags |
|---|---|---|
| main hall | Nectar, 2 Vinegar | `hallsMainNectarTaken`, `hallsMainVinegarTaken` |
| dark maze | Pixie Dust, Call Bead, 3 Brimstone, 2 Ash | `hallsDark...Taken` |
| small dark hall | Wings, Nectar, 3 Brimstone | `hallsSmall...Taken` |
| lower hall | 3 Honey | `hallsLowerHoneyTaken` |
| maze | 4 Wax, 6 Ash, 4 Brimstone, 5 Wax | `hallsMaze...Taken` |

## Oddities

- Two plates of the small hall note the wrong gate. Plate 1 shuts gate 3 but notes it as open; plate 3 writes `gate1Shut` where gate 2 is meant. The way still works out as in the table.
- `HallsPillars_PressDoorSwitch` does not ask whether the Mini-Taur is dead.
- `hallsSmallGateMoved` is set at the first plate and never cleared. It decides only which sounds the plates make.
- Behind the scripts of the lower hall lies `Ceremony_FadeIn`, which belongs to the ceremony of [Nobilia](nobilia.md).
