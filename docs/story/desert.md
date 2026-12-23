# Antiqua: the desert

Before: [crustacia.md](crustacia.md). After: [nobilia.md](nobilia.md).

Map `$1B`, `DESERT_OF_DOOM`, lies between the plateau and the market of Nobilia. It looks endless, and nearly is: it is one piece of sand that is used again and again.

## How large it is

At each edge the players are put back to the other side, and a counter goes on.

| | |
|---|---|
| `desertRow` | 0 at the plateau to 17 at the city (`Desert_WrapNorth`, `Desert_WrapSouth`) |
| `desertColumn` | 0 to 7, then 0 again (`Desert_WrapEast`, `Desert_WrapWest`). Who walks only east or west never arrives |

The way begins in column 4, at both ends. `atDesertCityEnd` says at which. South of row 0 lies the plateau. In row 17 the players are not put back
any more, so that they come to the gate of the city.

`Desert_ShowPlace` decides after each step of the counters what stands on the sand:

| Column, row | What |
|---|---|
| 1,7 · 2,1 · 2,9 · 2,14 · 3,3 · 3,5 · 3,12 · 4,0 · 4,2 · 4,6 · 4,10 · 5,1 · 5,4 · 5,14 · 6,3 · 6,7 · 6,11 · 7,0 | an oasis (`Desert_ShowOasis`) |
| 5,4 · 6,11 | the alchemist, at the oasis |
| 4,0 · 4,17 | the boat |

All other places are empty sand. The monsters (`Desert_PlaceMonsters`: tumble weeds, buzzards, sand spiders) are the same everywhere.

## Heat

Every 720 frames each of the two loses 5 hit points, except in the boat. `Desert_RestAtOasis` heals both completely, as often as they walk into it.

The alchemist teaches **Sting**; a dog that comes to him as the leader gets the Spiky Collar (`Desert_TalkToAlchemist`).

## The boat

`Desert_BoardSouthBoat` and `Desert_BoardCityBoat` ask for a ride (`Desert_AskForRide`). It costs one Amulet of Annihilation, which only the market sells for a
fair price; so the first way through the desert is on foot, unless the boy pays the dealer in Crustacia.

| | |
|---|---|
| `desertFareKnown` | the boatman does not explain the price again |
| `desertRidePaid` | off it goes: `Desert_SailToCity`, `Desert_SailToCrustacia` |
| `heardTourToCity`, `heardTourToCrustacia` | the guided tour (`Desert_HearTourToCity`, `Desert_HearTourToCrustacia`) is given once for each direction |

`Desert_PrintNickname` picks one of eight names for the boy each time.

## The hidden place

At the city end, in the north-west, is a piece of sand that swallows the players. `Desert_SinkIntoSand` takes 1 point every 100 frames from everyone who stands
there. The boy gets dizzier; when he has lost more than 120 points in one go he faints and sinks. He is then below the sand, out of sight, and can still be moved. East of the place he finds
99 bags of rice and 99 jars of spice (`Desert_FindHiddenGoods`), and the first time full health (`healedByHiddenGoods`). `Desert_ThrowBoyOutOfSand` throws him out. With the goods most of the market is his.

## The end

With `evermoreBreaksUp` there is only `Desert_WatchMonstersVanish`: the monsters dissolve.

## Oddities of the original

- `boatmanInsulted` would raise the fare to three amulets. The texts for it are complete, but nothing sets the flag.
- Behind `Desert_GoToMarket` stand two loops for the brightness that nothing reaches.
- With `testMode` the desert shows its two counters on the screen.
