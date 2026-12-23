# The story in the scripts

One page for each part of the story: which maps, who stands there, what happens in which order, which scripts do it and which flags they leave.
The scripts are in `assets/script/`, their language in [../script.md](../script.md). Names of scripts, flags and maps come from `db/script/`.

The pages are read from the scripts. Where something was also tried in the running game they say "seen in a run"; every other oddity is what the script says,
and not more. A script alone can mislead: a button works only in front of a block that has the flag for it ([../formats/maps.md](../formats/maps.md)), so an
open chest does not answer, whatever its script would do.

```
python tools/game/mapscripts.py maps                  # the maps: name, region, size, exits
python tools/game/mapscripts.py scripts 25            # the scripts of a map and what starts them
python tools/game/mapscripts.py who 25                # who is put on a map, and where
python tools/game/mapscripts.py exits 25              # where its ways lead
python tools/game/mapscripts.py flags thraxxBeaten    # who sets, clears and tests a flag
python tools/game/mapscripts.py calls Shop_Talk       # who uses a script
```

## Pages

| Page | Maps | What |
|---|---|---|
| [beginning.md](beginning.md) | `TITLE`, `PODUNK_1965`, `MANSION_1965`, `PODUNK_1995`, `MANSION_1995`, `PROFESSORS_LAB`, `SOUTH_JUNGLE`, `RAPTOR_CLEARING` | title, the experiment, the way into Evermore, the first fight |
| [prehistoria.md](prehistoria.md) | `FIRE_EYES_VILLAGE`, `FIRE_EYES_HUTS`, `QUICKSAND_FIELD`, `BUGMUCK`, `THRAXX_LAIR` and those around them | the village of Fire Eyes, the desert, the dead bug, Thraxx |
| [volcano.md](volcano.md) | `NORTH_JUNGLE`, `MAMMOTH_GRAVEYARD`, `VOLCANO_...`, `SWAMP`, `BLIMPS_HUT`, `WATERFALL` and those around them | the way to the volcano, Blimp, Magmar; what is different after the eruption; the farewell |
| [crustacia.md](crustacia.md) | `CRUSTACIA`, `CRUSTACIA_INTERIORS`, `ANTIQUA_PLATEAU`, `BLIMPS_CAVE`, `RIVER_CROSSING`, `ANTIQUA_LANDING` | the arrival in Antiqua, Blimp again, the broken bridge |
| [desert.md](desert.md) | `DESERT_OF_DOOM` | the desert that repeats itself, its oases and the boat |
| [nobilia.md](nobilia.md) | `NOBILIA_...`, `COLOSSEUM`, `COLOSSEUM_GATE`, `COLOSSEUM_CELLS` | the dog before the ruler, the meeting, Vigor, the ceremony and Aegis |
| [market.md](market.md) | `NOBILIA_MARKET` | who trades what for what |
| [antiqua_forest.md](antiqua_forest.md) | `ANTIQUA_FOREST`, `HORACES_CAMP`, `HALLS_OUTSIDE` | Horace and Madronius, the false Horace |
| [halls_of_collosia.md](halls_of_collosia.md) | `HALLS_...` | the doors and their switches, Megataur |
| [pyramid.md](pyramid.md) | `PYRAMID_...`, `SMALL_OGLIN_CAVE`, `OGLIN_HIDEOUT` | boy and dog apart, Rimsala, the hideout of Tiny |
| [oglin_cave.md](oglin_cave.md) | `WATERFALL_CAVE_ENTRANCE`, `OGLIN_CAVE`, `WELL_BOTTOM`, `GOTHICA_WELL` | the way to Gothica, Aquagoth |
| [gothica_towns.md](gothica_towns.md) | `IVOR_TOWER_PATH`, `GOTHICA_TOWN_...`, `GOTHICA_HOUSES` | two towns on one map, stalls, Cecil, chests |
| [ivor_tower.md](ivor_tower.md) | `IVOR_TOWER_...`, `SIDE_SHOW`, `SIDE_SHOW_INTERIOR` | the pig race, the banquet, the dungeon and the order of the Queen; the second visit and Mungola |
| [dark_forest.md](dark_forest.md) | `CHESSBOARD`, `CHESSBOARD_INSIDE`, `DARK_FOREST_...`, `LITTLE_SWAMP`, `GOMIS_TOWER` | the way to Ebon Keep and back: FootKnight, the maze, the Shape Lifters, Timberdrake, Sterling |
| [ebon_keep.md](ebon_keep.md) | `EBON_KEEP_...`, `TINKERS_WORKSHOP`, `IVOR_TOWER_LANDING` | Verminator, Camellia, the fight with the windows, the Tinker and his ship, the sewer |
| [omnitopia.md](omnitopia.md) | `OMNITOPIA_...`, `PROFESSORS_LAB` | the station, its codes and finds, the last fights |
| [ending.md](ending.md) | `OMNITOPIA_ARENA`, the landing places, `PROFESSORS_LAB`, `PODUNK_1995`, `MANSION_1995` | Evermore breaks up, the way home, the names |

## The order

1. **1965.** A film is running in Podunk while an experiment goes wrong in the mansion of the Professor.
2. **1995.** The boy comes out of the same cinema, follows his dog into the ruin, and both land in the lab of Omnitopia.
3. **Prehistoria.** They fall into the jungle, free Strong Heart from Thraxx, and make the volcano hot again. It throws them into the river.
4. **Antiqua.** The river ends in Crustacia. The boy is alone; his dog has come down in Nobilia and is taken for the Sacred Dog. He crosses the desert, and the dog picks him to fight Vigor. West of the river the two win one Diamond Eye from Megataur in the Halls and one from Rimsala in the pyramid, in either order (`megataurBeaten`, `rimsalaBeaten`). On the way back a false Horace takes both from them in the forest (`metFalseHorace`). The ruler puts them into the statue, and Aegis is beaten. After that the water at the camp of Horace is gone, and the cave behind it leads past Aquagoth up a well into Gothica.
5. **Gothica.** Ivor Tower first: the pig race, the banquet, the dungeon, and the Queen, who sends the two to Ebon Keep. The way there leads over the chessboard and through the Dark Forest. In Ebon Keep they learn that she is an imposter, and the Tinker sends them back. The dragon of Gomi's Tower carries them to the sewer of Ivor Tower, where they beat Mungola (`mungolaBeaten`). Only then the first flying machine leads back to the earlier worlds, for the three parts that the ship of the Tinker needs.
6. **Omnitopia.** The ship crashes there. The Professor gives the second machine and opens the hatch on the east side of the chessboard. The two go back to Gothica for the Energy Core below it, then to the arena and the last fights.
7. **The end.** Evermore breaks up (`evermoreBreaksUp`). The two fetch Fire Eyes, Horace and Camellia in this order, go home themselves, and the names run (`creditsRun`).

## The worlds and their maps

The region of each map stands in `db/script/maps.txt`.

| World | `storyEra` | Maps |
|---|---|---|
| home | `ERA_HOME` | `PODUNK_1965`, `MANSION_1965`, `PODUNK_1995`, `MANSION_1995` |
| Prehistoria | `ERA_PREHISTORIA` | the village and what lies around it, desert, Bugmuck, volcano, swamp |
| Antiqua | `ERA_ANTIQUA` | Crustacia, desert, Nobilia, Colosseum, Halls, pyramid |
| Gothica | `ERA_GOTHICA` | Ebon Keep, Ivor Tower, Dark Forest, chessboard, Gomi's Tower |
| Omnitopia | `ERA_OMNITOPIA` | the space station, with the lab of the beginning |

The dog has another form in each world: a wild beast in Prehistoria, a pink poodle in Gothica. A script writes `storyEraWanted`, the engine then changes
the dog and `storyEra`.

## Variables of the whole story

| Name | Cell | Meaning |
|---|---|---|
| `storyEra`, `storyEraWanted` | `$2363`, `$2443` | see above |
| `introOver` | `$22EB.1` | a new game was chosen: `PODUNK_1965` goes on to the jungle at once |
| `sceneGoesOn` | `$22EC.5` | a scene is not over at the end of a map |
| `fromHouse` | `$22EB.6` | the players come out of a house or another side map |
| `entrance` | `$234B` | which door of a map with many doors |
| `landingPlace` | `$237D` | where the flying machine came down |
| `flyingMachine` | `$2355` | which machine: 0 none, 1 the first, 2 the second |
| `machineInAir` | `$22E5.3` | the players arrive by air |
| `mungolaBeaten` | `$22DC.3` | the return to the earlier worlds has begun; people then speak of what was done |
| `evermoreBreaksUp` | `$22F1.6` | the last fight is won; maps show only the way home |
| `creditsRun` | `$22F2.0` | the names run; maps show what became of the people |
| `testMode` | `$22EB.3` | no script sets it. Many enter scripts then put flags of the story right by themselves |

What the players own and know has a cell for each thing: `db/script/names/things.txt` (`knowsFlash`, `hasJaguarRing`, `petalsCount`).

## Three kinds of flags

- **The story**, in the pages.
- **Things found.** `...Found` belongs to something on the ground, `...Taken` to a chest. The enter script of the map tests it and shows the open
  chest or the empty place.
- **What somebody has said** (`heardElder`). They decide between a first and a second text and are often cleared on leaving, as by
  `Village_ForgetTalks`.

Cells from `$2834` on belong to the map that is loaded and are forgotten with it; the same cell has another name in the next map.
