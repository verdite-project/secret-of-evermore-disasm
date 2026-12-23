# Ivor Tower

Before: [gothica_towns.md](gothica_towns.md). After: [dark_forest.md](dark_forest.md).

The castle of the false queen, in two visits. The first one ends with her order to go to Ebon Keep, the second one with her end. What lies between them is in [dark_forest.md](dark_forest.md) and [ebon_keep.md](ebon_keep.md).

| Map | Name | What |
|---|---|---|
| `$4E` | `IVOR_TOWER_BAZAAR` | the market beside the town, and the course of the pig race |
| `$62`, `$63` | `SIDE_SHOW`, `SIDE_SHOW_INTERIOR` | the show of oddities; the exhibition and the wagons from inside |
| `$6E` | `IVOR_TOWER_HALL` | entrance hall with the crossing stairs |
| `$6F` | `IVOR_TOWER_DINING_ROOM` | the banquet |
| `$70` | `IVOR_TOWER_BALCONY` | two balconies, west and east |
| `$71`, `$72` | `IVOR_TOWER_ROOMS`, `IVOR_TOWER_WINGS` | rooms with locked doors, and the kitchen; the west and the east wing |
| `$73` | `IVOR_TOWER_VENTS` | the shafts between them, for the dog |
| `$74`, `$75` | `IVOR_TOWER_DUNGEON`, `IVOR_TOWER_DUNGEON_STAIRS` | the dungeon (Ebon Keep uses it, too) and the way down |
| `$78` | `IVOR_TOWER_THRONE_ROOM` | the Queen |
| `$77` | `IVOR_TOWER_THEATER` | puppet show, Mungola |
| `$79`, `$7A` | `IVOR_TOWER_SEWER`, `IVOR_TOWER_SEWER_EXIT` | sewer, and its opening in the cliff |

```
python tools/game/mapscripts.py scripts 74                                      # the scripts of a map
python tools/game/mapscripts.py exits 71                                        # where a map leads
python tools/game/mapscripts.py flags mungolaBeaten                             # who sets, clears and tests a flag
```

## The first visit

| Place | Event | Needs | Sets |
|---|---|---|---|
| side show | `SideShow_TalkToBarker` takes a ticket from the town. The boy goes in, a man catches the dog | a ticket, not `pigRaceWon` | |
| exhibition | `Exhibit_TourExhibition`: four exhibits. The third cage is empty, Mungola has got away. The fourth exhibit is the dog, dressed as a pig; it runs | | `exhibitionSeen`, `pigRaceRuns` |
| bazaar | `Bazaar_RunPigRace`: the dog runs into the race and wins. On to the town, where the invitation to dinner is given | `pigRaceRuns` | `pigRaceWon`, clears `pigRaceRuns` |
| hall | `IvorHall_WalkToBanquet` | `entrance` 137 | |
| dining room | `DiningRoom_WaitForDinner`: all wait, the dog is missing | not `banquetBegun` | `banquetBegun` |
| kitchen | `IvorRooms_FleeFromCook`: the cook finds out what the roast is. The dog jumps into a vent | `entrance` 96 | |
| rooms | out of the vent at the other end, `IvorRooms_RunToBanquet` | not `dogFledFromCook` | `dogFledFromCook` |
| dining room | `DiningRoom_DogRuinsBanquet`, offers to save | not `banquetRuined` | `banquetRuined` |
| dungeon | `Dungeon_BroughtToCell`, see below | | `ivorExitCell` |
| hall | out of the sewer: `IvorHall_CaughtByGuard` | not `audienceHeld` | |
| throne room | `IvorThrone_BroughtToQueen`, `IvorThrone_HearQueensWish`: go through the ravine under the chessboard and open the drawbridge of Ebon Keep from inside | | `audienceHeld` |

The way on is the east side: dining room, west balcony, a wing, the rooms, the other wing, east balcony, chessboard. The Queen stays in the throne room until the players leave the ravine for the first time.
Then `IvorThrone_WatchQueensPlot` shows what she really wants with them (`queensPlotSeen`), and from there on she and her guard are gone.

## The dungeon

Seven cells, each with a plate in front of it that opens it (`Dungeon_StepOnPlate1` to `7`, `Dungeon_OpenCell1` to `7`, `cell1Open` to `cell7Open`).

1. The dog fits through a hole in the wall (`Dungeon_DogGoesThroughHole`), the boy sits in cell 1.
2. The first five cells that open let an enemy out (`Dungeon_ReleaseEnemy`, `enemiesOut`): two Vipers, two Mini Taurs and a Guardbot in random order. Several can be out at once. With five out, the other plates do nothing until all are beaten.
3. Plate 1 frees the boy at any time (`Dungeon_FreeBoy`, `boyFreed`). If the dog dies, he frees himself (`Dungeon_DogDied`).
4. If the dog beats all five before it frees the boy, it gets the **Defender Collar** (`Dungeon_EnemyDied`).
5. When all five are beaten and the boy is free (`allEnemiesBeaten`), the next cell is empty. It is the way out: its number goes into `ivorExitCell`, and its floor gives way (`Dungeon_FallIntoSewer`).

Three pipes drip on the floor. Whoever stands there loses 13 to 19 points every 120 frames (`Dungeon_StepIntoSlime`). A hole in the wall holds the **Iron Bracer**, for the boy only.

Under Ebon Keep (`atEbonKeep`) the same map is another dungeon. The players come from the sewer of the keep, out of cell 3, which shuts behind them. The enemies are two Wood Mites, two Raptors and a Guardbot, they can come out of cell 1 as well, and the slime does no harm.
The way out goes into `ebonExitCell` and leads to the town; cell 3 leads back to the sewer. In the hole something bites. The stairs lead to the hall of the keep, once Verminator is beaten (`verminatorBeaten`).

## The vents

The boy does not go in. In the rooms the dog may, as long as it does not know the woman; in the wings only when the boy is not there.

- `IvorRooms_DogRunsIntoVents`: at one place the dog runs off by itself, once (`dogRanIntoVents`, `dogAloneInVents`). The boy waits there until it climbs out of the same vent.
- 20 shafts join 15 vents of the rooms and 5 of the wings. `Vents_GoToRooms12` is the one where the boy waits.
- The east part is dark. Five places let it flash up for 40 frames (`Vents_FlashMaze1` to `5`), each at most once in 200 to 800 frames.
- Behind it sits a woman (`Vents_TalkToWoman`) who puts a key round the neck of the dog (`metVentWoman`).
- The boy notices it in the throne room, after the audience (`IvorThrone_FindQueensKey`, `queensKeyFits`).

The key opens the doors in `IVOR_TOWER_ROOMS` (`IvorRooms_TryDoor`). `IvorRooms_TalkToKeyGuard`, the husband of the woman, gives **Fire Power** for it and then sells ingredients. Without the key the doors stay shut. None of this is needed for the story.

## The second visit

The dragon Sterling sets the two down at the opening of the sewer (`IvorSewerExit_LandWithSterling`). They go through the sewer into the hall and up to the throne room. It is empty; two doors on the left lead to the theater.

Before that the theater shows a play for puppets in 28 lines (`Theater_WatchShow`, `Theater_PlayShow`), with a spectator who does not like to be disturbed. With `sterlingBeaten` it is the place of the fight:

| `fightPart` | What | Ends |
|---|---|---|
| 1 | Old Nick and Mephista on the floor | both are beaten |
| 2 | the two on the stage; the stage breaks open | both are beaten |
| 3 | Mungola above the stage, the puppets in front of her | Mungola is beaten |

- In part 3 new puppets come when both are gone. The second pair has the normal hit points, later ones 250 more each time up to 2,000, then 500 more up to 5,000, then 1,000 more up to 32,000 (`puppetHitPoints`). It does not pay to beat them.
- When neither has happened for 720 frames, sooner or later Mephista heals Mungola by 20 to 83, or Mungola casts Escape on both, in one of four cases Double Drain.
- In part 1 the stairs to the stage are guarded: a puppet jumps down and strikes (`Theater_StepOnStageStairs`).

`Theater_HitMungola` sets `mungolaBeaten`. The Queen throws herself at the boy and falls: she is a machine. The King comes, gives 10,000 Gold and leads the two out, while the tower breaks up behind them (`fleesWithKing`, `IvorThrone_FleeWithKing`, `IvorHall_FleeWithKing`).

| Flag | From now on |
|---|---|
| `mungolaBeaten` | the return to the earlier worlds: the way across the chessboard is whole, the Tinker comes with the flying machine, people in all worlds have new texts. The last fight in the arena sets it again, and so do the enter scripts of some maps when they are started without coming from another map (for tests) |
| `ivorTowerRuined` | hall, dining room, rooms, wings and dungeon stairs show the damage |
| `kingHasFled` | a guard watches the rubble in the hall |

## The bazaar

| Trader | Goods |
|---|---|
| `Bazaar_TalkToEggTrader` | Chocobo Egg for 9 Perfume and 9 Beads; he stays away once the players own one |
| `Bazaar_TalkToSpiceTrader` | Spice, 8 Gold a jar |
| `Bazaar_TalkToCharmTrader` | charms that the players gave away on the market of Nobilia, 300 Gold each: Sun Stone, Jade Disk, Silver Sheath, Moxa Stick. If none is missing, the Staff of Life for Rice, after that the Insect Incense for 3 Perfume and 3 Beads |
| `Bazaar_TalkToArmorTrader` | for an Amulet of Annihilation each: Dragon Helm (and 700 Gold), Gold Plated Vest (800), Magician's Ring (750); each once |

Behind the side show the owner offers the boy a job with a false beard (`beardOfferMade`, `beardOfferAccepted`). Nothing comes of it.

## Finds

| Where | Chests | On the ground |
|---|---|---|
| dining room | Water, Wax | |
| rooms | Biscuit, Wings, Mushroom, Acorn, Iron, Honey | 25 |
| wings | Wax, Root | 14 |
| sewer | Honey, Mushroom, Water, Acorn, Iron, Oil, Biscuit, Call Bead | |

An old man in the sewer teaches **Corrosion** (`IvorSewer_TalkToOldMan`).

The slime in the channels of the sewer carries along who stands in it. `Sewer_HurtInSlime` looks every 240 frames; who stands in it for the second time in a row, and each time after that, loses 13 to 20 points.

Places to save: 29 in the ruined banquet, 14 with Gomi at the opening of the sewer.

## Oddities

- A game saved at the banquet goes on in the dungeon: `DiningRoom_Enter` passes on at once.
- The Gold Plated Vest: the number of vests becomes the number of Dragon Helms plus one. With one helm the players have two vests (seen in a run).
- The Staff of Life: 30 Rice are asked for and must be there, 3 are taken (seen in a run).
- The spice trader asks the number of Beads, not of Spice, whether there is room for more than 99.
- `DiningRoom_MoveHeads` keeps a state for each of four guests and shows all of them with the state of the first.
- `18 + randomWord & 7` in `Theater_StepOnStageStairs` gives 0 to 7 points, not 18 to 25, because `&` binds weaker than `+`.
- The owner of the show has a text for the dog after the race, but he is there only before it.
- `exhibitionSeen` is read by nothing.
- `Balcony_WatchEronioSent` is not seen by going there: the telescope of the Tinker shows it (`lookingThroughTelescope`), then the picture goes back to `TINKERS_WORKSHOP`.
- At the end of the game `Exhibit_ShowCredits` shows who stands in the exhibition then.
