# From Antiqua to Gothica: the Oglin cave

Before: [nobilia.md](nobilia.md#the-ceremony). After: [gothica_towns.md](gothica_towns.md).

The way out of Antiqua after Aegis. It begins behind [Horace's camp](antiqua_forest.md) and ends in the well of [Gothica](gothica_towns.md).

| Map | Name | What |
|---|---|---|
| `$6B` | `WATERFALL_CAVE_ENTRANCE` | a short cave with a hole at its end |
| `$4B` | `OGLIN_CAVE` | eight rooms, ways and stones that warp between them |
| `$6D` | `WELL_BOTTOM` | Aquagoth |
| `$6C` | `GOTHICA_WELL` | the well from above |

```
python tools/game/mapscripts.py exits 6B
python tools/game/mapscripts.py scripts 4B                                      # all ways are named by the rooms they join
```

## The order

| Place | Event | Sets |
|---|---|---|
| waterfall cave | `WaterfallCave_JumpDown`: the two jump and bounce down | `fellIntoOglinCave` |
| Oglin cave | they wake (`OglinCave_Enter`), and go through the rooms to `OglinCave_GoToWellBottom` | |
| bottom of the well | `WellBottom_HitAquagoth`, at its death: 5000 jewels, one Honey, and a bucket comes down for the boy | |
| the well | `Well_Arrive`: the boy comes up first; then the owner lets the bucket down for the dog, which has become a poodle | |

There is no way back. After the return to the earlier worlds (`mungolaBeaten`) the two refuse to jump again.

## The Oglin cave

One picture holds eight rooms: 1 to 3 in the north, 4 and 5 in the middle, 6 to 8 in the south. A step from one to another sets the box in which the camera may move. `OglinCave_GoFrom5To2A` leads from room 5 to room 2; letters tell several ways between
the same rooms apart. The stones that warp (`OglinCave_WarpFrom6To7`) belong together in pairs, there and back.

A chest holds 3 Call Beads (`oglinCaveCallBeadTaken`), and 31 things lie on the ground (`oglinCave...Found`).

## Aquagoth

- Four small tentacles are up at a time (`WellBottom_ShowSmallTentacles`). The place where they come up goes round Aquagoth, one of eight fields after the other (`WellBottom_MoveTentacleArea`).
- With less than 1000 hit points it answers one hit in eight with an Oglin through the door, one at a time (`oglinCount`).
- Up to three pieces of wood drift over the water, for the look only (`WellBottom_LetPropDrift`).

It does not come back, because nobody can: the map leads only up.

## The crank

The boy can turn the crank of the well (`Well_TurnCrank`). At the 24th turn an Oglin jumps out and runs off, once in a game (`oglinLeftWell`). It then stands in `DARK_FOREST`.

## Oddities

- `fellIntoOglinCave` is never cleared. Whatever the way into the cave, it begins with the scene of waking up.
- Two scripts that make explosions for Aquagoth lie among those of `SMALL_OGLIN_CAVE` (`WellBottom_ShowSmallExplosion`).
