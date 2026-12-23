# The end of the game

Before: [omnitopia.md](omnitopia.md).

From the moment when Carltron is switched off to the last page of names. The fights before it: [omnitopia.md](omnitopia.md).

`evermoreBreaksUp` is set from here on (`Arena_CarltronIsSwitchedOff`). Every map that sees it on entering plays its part of the end instead of the game. `Arena_CarltronIsSwitchedOff` and the maps after it hand over one to the other; the players cannot act any more.

```
python tools/game/mapscripts.py flags evermoreBreaksUp  # the maps that take part
python tools/game/mapscripts.py scripts 46              # the scripts of the laboratory
python tools/game/mapscripts.py flags creditsPage       # the pages of names
```

## The order

| | Map | Script | What |
|---|---|---|---|
| 1 | `OMNITOPIA_ARENA` | `Arena_CarltronIsSwitchedOff` | the professor pulls the plug |
| 2 | `QUICKSAND_FIELD`, `VOLCANO_SLOPE`, `DESERT_OF_DOOM`, `ANTIQUA_FOREST`, `LITTLE_SWAMP` | `Quicksand_WatchMonstersVanish`, `Slope_WatchMonstersVanish` and their like | a look at Evermore: it shakes, and its creatures turn to smoke |
| 3 | `OMNITOPIA_ARENA` | `Arena_EvermoreFallsApart` | the professor reads the instruments and sends the boy to fetch the others |
| 4 | `JUNGLE_LANDING`, `FIRE_EYES_VILLAGE` | `JungleLanding_LandForFarewell` | Fire Eyes |
| 5 | `NOBILIA_LANDING`, `NOBILIA_SQUARE` | | Horace |
| 6 | `IVOR_TOWER_LANDING`, `EBON_KEEP_THRONE_ROOM` | `TowerLanding_FetchCamellia`, `KeepThrone_FetchCamellia` | Camellia; the boy runs down to her and back |
| 7 | `PROFESSORS_LAB` | `Lab_SendFriendsHome` | the machine sends everybody to Podunk |
| 8 | `PODUNK_1995` | `Podunk1995_ComeHome` | boy and dog drop out of an arc of light |
| 9 | `MANSION_1995` | `Mansion1995_FriendsAreHome` | the friends are at home; `EndCredits_Begin` |

`friendsFetched` counts the friends that have been fetched: 0 at Fire Eyes, 1 at Horace, 2 at Camellia. The boy flies with the pod (`flyingMachine` 2) the whole time, and the landing places play their storm scenes instead of the usual landing.

## In the arena

`Arena_EvermoreFallsApart` is one long scene of the professor, cut into small scripts, one for each piece of talk: `Arena_BoyIsAmazed`, `Arena_BoyLeaves`, `Arena_BoyAgrees`, `Arena_ProfessorExplains1` to `3`, `Arena_ProfessorReadsScreens`, `Arena_ProfessorCalculates`, `Arena_ProfessorSendsBoy`. `Arena_ProfessorPaces` lets the professor walk to and fro in between, `Arena_Quake` and `Arena_QuakeStrong` shake the station.

## In the laboratory

`Lab_SendFriendsHome` puts everybody into the machine: Carltron first, then Camellia (`Lab_CamelliaGoesHome`), Elizabeth, who goes by the name of Fire Eyes (`Lab_ElizabethGoesHome`), Horace (`Lab_HoraceGoesHome`), and the professor, and at last boy and dog. Three strengths of quake (`Lab_QuakeShort`, `Lab_QuakeLonger`, `Lab_QuakeLong`) and `Lab_ArcFlickers` go with it.

It sets `friendsAtHome` on leaving. The second half of the same script belongs to that flag: whoever comes to the laboratory with it set goes straight on to the mansion. `PODUNK_1965` sets the flag as well and leads to the laboratory when it is entered during the end; the way through the story does not pass there.

## The names

`EndCredits_Begin` clears `evermoreBreaksUp` and sets `creditsRun`. `EndCredits_Next` shows the pages (`creditsPage`). Between some of them the game goes to a map that shows what became of its people:

| After page | Map | Script |
|---|---|---|
| 4 | `FIRE_EYES_VILLAGE` | `Village_ShowInCredits` |
| 6 | `QUICKSAND_PATH` | `QuicksandPath_ShowInCredits` |
| 8 | `NOBILIA_SQUARE` | |
| 10 | `EBON_KEEP_THRONE_ROOM` | `KeepThrone_ShowInCredits`: the king holds court alone |
| 12 | `GOMIS_TOWER` | |
| 14 | `SIDE_SHOW_INTERIOR` | |
| 17 | `PROFESSORS_LAB` | `Lab_LastScene`: Carltron dusts the laboratory for the professor, and laughs |

Page 17 is the last of the ordinary ones. When no button is pressed on it, `Lab_LastScene` and the pages 18 to 22 follow; a button on pages 17 to 21 resets the game at once.

## The same maps at the beginning

The whole opening is in [beginning.md](beginning.md); here only what lies in these maps.

- `Podunk1995_LeaveCinema`: the film is over, a girl walks past with a doll's pram (`Podunk1995_GirlWalksPast`), somebody rides past on a skateboard (`Podunk1995_SkaterRidesPast`), and the dog sees the cat. At the end of the game the skateboard comes by once more (`Podunk1995_SkaterRidesPastAgain`).
- `Mansion1995_Enter`: the dog runs after it into the mansion, the boy follows, and they find the hidden laboratory. The scene goes on in `Lab_Intro`. The script of the running cat, `Mansion1995_CatRunsPast`, lies among those of map `PODUNK_1995`.

## Oddities

- The scripts of cat, girl and skateboard lie among those of `MANSION_1965`, the one of the cat in the mansion among those of `PODUNK_1995`.
- `Podunk1995_CatRunsAway` measures the end of its way from the cat itself, so that the end moves along; the change of the map stops the cat.
- The test start of `IVOR_TOWER_LANDING` sets `evermoreBreaksUp` itself (`testMode`): a door into the end scenes for the makers.
- While the dog arrives in Podunk, `Podunk1995_ComeHome` switches `storyEraWanted` back and forth with `flickerPhase`: the dog flickers between its shape of Omnitopia and the one of home.
