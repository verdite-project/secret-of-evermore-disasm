# Ebon Keep and the Tinker

Before: [dark_forest.md](dark_forest.md). After: the second visit to [Ivor Tower](ivor_tower.md#the-second-visit), then [omnitopia.md](omnitopia.md).

The keep of the true queen: what it holds, how the players come to the Tinker, and how they leave Evermore. The town in front of it and the dungeon under it are shared with Ivor Tower; the end of the game is in [ending.md](ending.md).

| Map | Name | What |
|---|---|---|
| `$5D` | `EBON_KEEP_GATE` | the court, three doors |
| `$5E` | `EBON_KEEP_ENTRANCE` | entrance hall, Verminator |
| `$5F` | `EBON_KEEP_DARK` | two dark passages beside it |
| `$60` | `EBON_KEEP_STORE` | store with three chests |
| `$0D` | `EBON_KEEP_HALL` | the hall with the crossing stairs |
| `$0E`, `$0F` | `EBON_KEEP_DINING_ROOM`, `EBON_KEEP_ROOMS` | dining room; the rooms with Naris |
| `$11` | `EBON_KEEP_THRONE_ROOM` | Camellia and the king |
| `$10` | `EBON_KEEP_GLASS_HALL` | five windows, six foes |
| `$14` | `TINKERS_WORKSHOP` | the Tinker |
| `$39` | `IVOR_TOWER_LANDING` | the landing place on the roof of the workshop |
| `$12`, `$13` | `EBON_KEEP_SEWER`, `EBON_KEEP_SEWER_EXIT` | rubble, and the way to the swamp |

```
python tools/game/mapscripts.py scripts 5D                                      # the scripts of a map
python tools/game/mapscripts.py who 5D                                          # who stands there
python tools/game/mapscripts.py exits 0D                                        # where a map leads
python tools/game/mapscripts.py flags atEbonKeep                                # who sets, clears and tests a flag
```

## Which town is it

Ebon Keep and Ivor Tower use the same maps for their houses and for the dungeon. `atEbonKeep` says which of the two is meant.

| Set | Cleared |
|---|---|
| `KeepGate_GoToTown`, `SewerExit_GoToSewer`, and the way from the chessboard to the rooms of the keep | the way from the chessboard to the wings of Ivor Tower, and the exit of the sewer of Ivor Tower |

## The way in

| Place | Event | Needs | Sets |
|---|---|---|---|
| gate | the doors open for two seconds in front of a player (`KeepGate_OpenMainDoor`, `KeepGate_OpenLeftDoor`, `KeepGate_OpenRightDoor`) | | |
| entrance hall | `KeepEntrance_MeetVerminator` shuts the way and starts the fight | not `verminatorBeaten` | |
| entrance hall | `KeepEntrance_DefeatVerminator` | | `verminatorBeaten`, the reward |
| hall | `KeepHall_MeetTinker`: the Tinker stops the two and climbs the stairs with them (`KeepHall_FollowTinker`) | not `metCamellia` | |
| throne room | `KeepThrone_MeetCamellia`: the queen tells who sits in Ivor Tower. Call Beads are filled up to 6 | | `metCamellia`, `camelliaTalkDone` |
| glass hall | `GlassHall_FightWindows` | not `windowFoesBeaten` | `windowFoesBeaten` |
| workshop | `Workshop_MeetTinker`, telescope, `Workshop_AfterTelescope` | `tinkerStage` 0 | `tinkerStage` 1 |

**Verminator** casts one of four formulas every 256 to 511 frames (`KeepEntrance_VerminatorCasts`). The reward is the Bazooka with 10 Thunderballs. With a Bazooka already in the bag it is the Shining Armor, and with that too 5,000 Gold.

**The hall.** On both floors of the stairs two flights cross. A script at each right landing (`KeepHall_GoDownLowerStairs` and the three beside it) calls the partner to the same flight and draws that one in front.

**The windows.** Mad Monk, Viper and two Dancin' Fools, then Viper and Mad Monk again: six foes out of five windows, because the middle one holds two. The next comes after 1100 frames or as soon as one is dead. Both doors stay shut until the end.

## The Tinker

`tinkerStage` is his whole story:

| Value | Meaning | Set by |
|---|---|---|
| 0 | the players have not met him | |
| 1 | he sends them back to Ivor Tower, against the imposter | `Workshop_AfterTelescope` |
| 2 | the imposter is gone; he lands with the Windwalker, lends it and asks for three parts | `TowerLanding_TinkerLands` |
| 3 | all parts are there, the ship gets ready | `Workshop_BringLastParts`, `Workshop_Enter` |
| 4 | the ship is launched | `TowerLanding_Enter` |

- Stage 1 becomes 2 when the players come back to the workshop with `mungolaBeaten` set (the imposter is beaten): `Workshop_ShowShip`, then the scene on the roof.
- The parts are Gauge, Wheel and Diamond Eyes (`gaugeGiven`, `wheelGiven`, `diamondEyesGiven`). They can be brought one by one: `Workshop_GiveParts` takes what is there, `Workshop_PrintMissingParts` names the rest. With all three in the bag at stage 2 the scene of the last parts starts at the door.
- `TowerLanding_LaunchShip`: farewell, a countdown from 11, smoke (`TowerLanding_ShowCloud`), and the ship goes up (`TowerLanding_RaiseShip`). It sets `shipArriving`; the next map is `OMNITOPIA_TUNNELS`, where it crashes. See [omnitopia.md](omnitopia.md).
- He sells ingredients and offers to save at the end of every talk.

`flyingMachine` tells which machine waits on the roof: 1 the Windwalker, 2 the pod of the professor. The pod asks first whether it shall fly to Omnitopia; otherwise both ask for a landing place.

## Finds

| Where | What | Flag |
|---|---|---|
| store | Feather, Brimstone, Acorn | `keepStoreFeatherTaken`, `keepStoreBrimstoneTaken`, `keepStoreAcornTaken` |
| dining room | Call Bead | `keepDiningCallBeadTaken` |
| rooms | Oil, 500 Gold | `keepRoomsOilTaken`, `keepRoomsGoldTaken` |
| rooms | Super Heal, from Naris | |
| sewer | Acorn, Water, Ethanol, Ash, Pixie Dust | `sewerAcornTaken` to `sewerPixieDustTaken` |
| workshop | Explosion; after the meeting with the professor Nitro at the same place | |
| workshop | Slow Burn | |
| workshop | Knight Basher; after the meeting with the professor the Atom Smasher | |

**Naris** plays a guessing game with two answers; the right one teaches Super Heal. After a try he waits 10,000 frames (`narisPlayedAt`). He stands there as a boy and as a grown man by turns, once for each visit (`narisVisitOdd`, `narisGrownUp`).

**The sewer** is full of rubble that only the Knight Basher breaks. The eight heaps in `EBON_KEEP_SEWER` stand again on the next visit; the one at the exit stays broken (`sewerExitOpen`) and opens the way to `LITTLE_SWAMP`. The other way out leads to the clearing of the dark forest.

Rats live in the entrance hall, the dark passages, the store and the rooms, mosquitoes in the rooms, and Blue Goo in the sewer (`python tools/game/mapscripts.py who 5F`).

## Oddities

- Whoever comes for the Knight Basher only after the meeting with the professor gets the Atom Smasher and never sees the Knight Basher.
- Nitro appears only when Explosion is known: the place first hands out the missing formula.
- `camelliaTalkDone` is set after the talk of the queen and read by nothing; `metCamellia` does its work.
- `KeepEntrance_ShowExplosion` and `TowerLanding_RaiseShip` each have an older version behind them that nothing reaches.
