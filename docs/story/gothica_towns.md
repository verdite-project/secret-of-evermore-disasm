# Gothica: the well, the path and the two towns

Before: [oglin_cave.md](oglin_cave.md). After: [ivor_tower.md](ivor_tower.md).

The players come out of the [Oglin cave](oglin_cave.md) in front of Ivor Tower. The town under the tower and the town of Ebon Keep are built alike, and the game has one set of maps for both. What lies behind the gates: Ivor Tower, and [Ebon Keep](ebon_keep.md).

| Map | Name | What |
|---|---|---|
| `$6C` | `GOTHICA_WELL` | the well; see [oglin_cave.md](oglin_cave.md#the-crank) for its crank |
| `$76` | `IVOR_TOWER_PATH` | from the well to the town |
| `$7B` | `GOTHICA_TOWN_LOWER` | seven stalls, the houses 1 to 4, the way down to the dungeon and to the bazaar |
| `$7C` | `GOTHICA_TOWN_UPPER` | inn and shop (5), the houses 6 to 9, the gate |
| `$7D` | `GOTHICA_HOUSES` | the inside of all of them |

```
python tools/game/mapscripts.py exits 7C                                        # which door leads where
python tools/game/mapscripts.py flags atEbonKeep                                # which of the two towns it is
python tools/game/mapscripts.py who 7D                                          # who lives in the houses
```

## Two towns, one map

`atEbonKeep` says which town it is, `mungolaBeaten` whether the return to the earlier worlds has begun. The two together decide who is there:

| | before the return | after it |
|---|---|---|
| town of Ivor Tower | people, no fighting | empty, monsters |
| town of Ebon Keep | empty, monsters | people, no fighting |

So the scripts ask whether both flags are equal. The inn and the shop stay open in the empty towns, and Cecil and the alchemist never leave Ebon Keep. The same people live in both towns, most of them with another text in each. `entrance` holds the number of the house, and one room serves several: that of the houses 1 to 4, that of 6 and 7, and the
room upstairs of 6, 7 and 8. The map of the upper town leads to `EBON_KEEP_GATE` or to `IVOR_TOWER_HALL` (`UpperTown_GoToKeepOrTower`).

The people of a town belong to the map before it: the scripts of the lower town stand in the file of the path, those of the upper town in that of the lower town.

## The gates

| Gate | Opens | Flag |
|---|---|---|
| Ivor Tower | after the pig race (`pigRaceWon`): the winner is brought to it (`UpperTown_LetWinnerIn`, `entrance` 137), or by a talk to the guard | `towerGateOpen` |
| Ebon Keep | when somebody walks up to it (`UpperTown_OpenKeepGate`) | `ebonGateOpen` |

## The lower town

| Stall | Price |
|---|---|
| beads | 15 gold each |
| spice | 12 gold a jar |
| perfume | two jars of spice a bottle, three at most at a time |
| Thug's Cloak | 8 perfume, 6 beads |
| Oracle Bone | a Golden Jackal and a Jeweled Scarab, both from the [market of Nobilia](market.md) |
| ticket for the exhibition | an Amulet of Annihilation; after the return this stall sells Thunderballs for 10 gold instead |
| exchange | other money for gold |

The owner of a pig takes the dog for a pig, too (`LowerTown_TalkToPigOwner`).

## Houses and people

| House | Who, and what for |
|---|---|
| 5, Ivor Tower | inn, 40 gold a night (`Houses_SleepInIvorTower`); the shop beside it sells armor and goods and changes money |
| 5, Ebon Keep | Cecil. His inn takes 50 gold, but only those who have met him in his shop (`metCecil`) |
| 7, upstairs | Lance teaches **Lance** and sells ingredients (`Houses_MeetLance`) |
| 8 | a man who believes he is the king, and his wife |
| 8, Ebon Keep | an alchemist teaches **Regrowth** and sells ingredients (`Houses_TalkToAlchemist`) |

**Cecil** asks at the first visit whether the players have heard of his adventures, up to three times. The answer decides about his prices, this once:

| Answer | Goods | Dragon's Claw |
|---|---|---|
| yes, to the first | `goodsList` 11 | 850 |
| yes, to the second or third | 9 | 950 |
| never | 10 | 1100 |

Later the list is always 9. To a customer who bought a Defender Collar, a Dragon's Claw, a Shining Armor or a Knight's Helm he gives the **Bazooka** with one Thunderball, once (`Houses_GetBazooka`, `gotCecilsBazooka`).

## The path

A chest holds **Horace's Aura** for the Call Beads (`TowerPath_OpenAuraChest`). The others: Amulet of Annihilation, 5 Ash, Atlas Amulet. On the ground lie 16 things (`towerPath...Found`).

## The chests in the houses

Each chest stands in both towns with another content and another flag (`ivorHouse...Taken`, `ebonHouse...Taken`, `ivorInn...`, `ebonInn...`).

| House | Ivor Tower | Ebon Keep |
|---|---|---|
| 1 | 20 gold, 2 Acorn | Acorn, Honey |
| 2 | 2 Bone, 4 Ethanol | 2 Ethanol, 4 Wax |
| 3 | 3 Ethanol, Brimstone | 10 Crystal, Atlas Amulet |
| 4 | 4 Clay, Mushroom | 7 Root, 2 Bone |
| 5 | 3 Brimstone | 3 Call Beads, 2 Honey |
| 6 | 6 Water, 4 Vinegar, 2 Petal | 3 Wax, 8 Ash, 5 Iron |
| 7 | Gold-Plated Vest, Amulet of Annihilation, 4 Nectar | 2 Brimstone, Nectar, 3 Ethanol |
| 8 | 6 Ash, Biscuit, Amulet of Annihilation, 3 Ethanol, 6 Ash, Limestone | 3 Ethanol, 3 Vinegar, 2 Limestone, 6 Vinegar, 6 Water, Crystal, Water |
| 9 | Amulet of Annihilation, 100 gold, 3 Acorn | 50 gold, Feather, 3 Limestone |

## Oddities

- House 4: the chest with the Bone in Ebon Keep uses the flag of the Mushroom in Ivor Tower (`house4MushroomTaken`). Only one of the two gives anything. The flag that was meant (`ebonHouse4BoneTaken`) is read but never set, so the chest in Ebon Keep looks shut and gives nothing (seen in a run).
- The stall with the spice tests the room for beads. With 99 beads nobody can buy spice, and spice can go over 99 (both seen in a run: 101 jars).
- The stalls do not ask whether anybody stands behind them: they trade in the empty town, too.
- The finds on the path have the fault with `giftExtra`; see the [forest](antiqua_forest.md#oddities).
