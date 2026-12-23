# Chessboard, Dark Forest, Gomi's Tower

The way from Ivor Tower to Ebon Keep and back again. Before and after: [ivor_tower.md](ivor_tower.md); between the clearing and the tower: [ebon_keep.md](ebon_keep.md).

| Map | Name | What |
|---|---|---|
| `$19` | `CHESSBOARD` | the board between the two castles, FootKnight |
| `$1A` | `CHESSBOARD_INSIDE` | stairs into the ravine; apart from them the cave with the Energy Core |
| `$21` | `DARK_FOREST_ENTRY` | at the foot of the stairs |
| `$22` | `DARK_FOREST` | the maze |
| `$1F` | `DARK_FOREST_BRIDGE` | the Shape Lifters |
| `$20` | `DARK_FOREST_CLEARING` | Timberdrake; from here to the sewer of Ebon Keep |
| `$40` | `LITTLE_SWAMP` | between that sewer and the tower |
| `$37` | `GOMIS_TOWER` | Sterling and Gomi |

## The order

| Place | Event | Sets | Gives |
|---|---|---|---|
| chessboard | `Chessboard_StartFight`, `Chessboard_DefeatFootKnight`: the west hatch opens | `footKnightBeaten` | |
| stairs | on leaving below for the first time the Queen's plot (`ChessInside_GoToForestEntry`) | `queensPlotSeen` | |
| bridge | `ForestBridge_GatherGreebles` to `ForestBridge_DefeatShapeLifters` | `shapeLiftersBeaten` | Crusader Sword |
| clearing | `ForestClearing_StartFight`, `ForestClearing_DefeatTimberdrake` | `timberdrakeBeaten` | Lance |
| *Ebon Keep* | sewer, dungeon, town, keep, the Tinker; back to the sewer exit with the Knight Basher | | |
| tower | `GomisTower_StartFight`, `GomisTower_MeetGomi` | `sterlingBeaten` | Lightning Storm |
| tower | `GomisTower_FlyToIvorTower`, `IvorSewerExit_LandWithSterling` | `ridesSterling`, cleared on landing | |

## The chessboard

It has two gates, west to Ivor Tower and east to Ebon Keep, and two hatches. `Chessboard_Enter` sets them up:

| What | When |
|---|---|
| the bridge on the other side is missing: coming from Ivor Tower the east one, from Ebon Keep the west one | until `mungolaBeaten` |
| the west hatch, to the stairs, is shut | until `footKnightBeaten` |
| the east hatch, to the Energy Core, is shut | until `metProfessor` |

The gates also say which castle the players are at (`atEbonKeep`). Chess pieces come to life all over the maze around the board (`KIND_SKULLCLAW_CHESS`).

**The Energy Core** belongs to a late part of the story. In the laboratory the Professor tells of it, and `Chessboard_ShowEastHatch` shows the hatch opening (`watchingEnergyCore`). Below are the core (`energyCoreSeen`, `energyCoreTaken`) and an
alchemist who teaches **Force Field** (`ChessInside_TalkToAlchemist`). To players with the Oracle Bone he teaches **Stop** as well. That is decided at the first talk: `metChessAlchemist` is set, and who brings the bone later does not get it.

## The maze

The forest is a grid of places with a number each: right is one more, down is ten more, left and up the same less (`forestPlace`, `Forest_GoRight` and the like). The map holds only five pieces of path. `Forest_ShowPlace` gives every place one of 14 shapes
(`pathShape`): a piece, and which of its arms are closed by trees. `Forest_SetObjects` closes them and puts the sign or the find of this place there, `Forest_ChooseBranches` lays other branches over the picture.

There are 140 places in two parts that are not joined, and every way can be gone in both directions. Four numbers are ways out.

| Part | Places | Ways out |
|---|---|---|
| west | 110 | `-6` entry, `119` bridge |
| east | 30 | `169` bridge, `146` clearing |

Shortest ways, the step out of the maze included; L left, R right, U up, D down:

- from the entry to the bridge, 30 steps: D L U L D D R R D L D L D D D R D L D R R D D R U R R D R R
- from the bridge to the clearing, 17 steps: R U R U R R D D D R R U R U L U U

| Place | What |
|---|---|
| 95, west | an alchemist teaches **One Up** (`Forest_TalkToAlchemist`) |
| 155, east | the Oglin, if the players let it go (`oglinLeftWell`). It gives the Thug's Cloak, else the Wizard's Coin, else 1,000 Gold, once (`oglinGaveThanks`) |
| 15, 20, 42, 46, 64, 66, 106, 124, 153, 176 | signs (`Forest_ReadSign`) |
| 12, 18, 47, 52, 61, 75, 78, 92, 101, 107, 131, 136, 152, 175, 188 | things to find (`Forest_Find`) |

Enemies are chosen anew at every step: none in one of four cases, two in one of four, otherwise one. Hedgadillo is the most frequent up to the bridge, Gargon behind it, Wood Mites are in both parts (`Forest_SpawnEnemy`). The places with the alchemist and the Oglin have none.

## The bosses

**FootKnight** appears when the players step onto the board (`Chessboard_StartFight`). After that it has no script of its own but the one for its death.

**The Shape Lifters.** Six Greebles climb onto six rocks. Two at a time jump on each other and become a Bad Boy, a double of the boy, three times in a row (`ForestBridge_FormFirst`, `_FormSecond`, `_FormThird`, `badBoysFormed`). Beside its blows it casts a formula about every 1,370 frames (`ForestBridge_CastSpells`), another one and a stronger one each time.
After the third the rocks burst.

**Timberdrake** and **Sterling** fight the same way, with a script of the same form for each:

| | Timberdrake | Sterling |
|---|---|---|
| script | `ForestClearing_RunFight` | `GomisTower_RunSterlingFight` |
| Escape on the boy, the dog or both | every 512 to 767 frames | the same |
| tries every 30 frames to grab the boy | within 40 pixels | within 32 pixels |
| lets him fall for | 65 points | 90 points |
| ends | at its death | below 10 health; it cannot die (`GomisTower_HitSterling`) |

The armour of the boy lessens the fall. The dog is never grabbed.

## Gomi's Tower

A tower of scrap, climbed from below. Four places of the floor hold once, the third one twice, and break at the next step (`GomisTower_BreakFloor1` to `4`). They are whole again on the next visit. A lift joins the lower part with the top (`GomisTower_TakeLiftUp`, `_TakeLiftDown`). Dragoils and Gore Grubs live here.

After the fight Gomi comes, the brother of the Tinker. He heals the two, teaches **Lightning Storm** and has Sterling carry everybody to the sewer of Ivor Tower. There he offers to save.

A part of the scripts of the fight, and the meeting with Gomi, stand in the file of `LITTLE_SWAMP`. The last walk is there, too: when Evermore breaks up, `LittleSwamp_WalkToArena` leads through the swamp to `OMNITOPIA_ARENA`.

## Finds

| Where | Chests | On the ground |
|---|---|---|
| chessboard | | 19 |
| maze | | 15 |
| Gomi's Tower | Ethanol, Ash, Acorn, Feather | 18 |

## Places to save

30 with the man at the entry of the forest (`ForestEntry_TalkToMan`), 31 with the boy at the bridge after the fight (`ForestBridge_TalkToBoyAfterFight`, `ForestBridge_TalkToBoy`), 14 with Gomi.

## Oddities

- `ForestEntry_Enter` places the boy twice when a saved game goes on, first to the left of the man, then to the right, and the dog not at all. The second line was meant for the dog.
- `Forest_PlacePlayers` has texts for the test mode for three sides from which no path leads into the piece.
- Some places stand in two lists: 45, 61, 64 and 72 in `Forest_ChooseBranches`, 45 in `Forest_ShowPlace`, too. The first one counts.
- A Greeble stands among the branches of some places and looks round (`Forest_GreebleLooksRound`). It belongs to no fight.
- Files hold scripts of other maps: `Colosseum_PlaySomeSteps` and `Colosseum_BoyFlinches` stand behind those of `CHESSBOARD_INSIDE`, `ForestEntry_TalkToMan` behind those of `GOMIS_TOWER`.
