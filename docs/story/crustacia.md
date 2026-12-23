# Antiqua: Crustacia, the plateau and the river

Before: [volcano.md](volcano.md). After: [desert.md](desert.md).

| Map | Name | What |
|---|---|---|
| `$68` | `CRUSTACIA` | the town of rogues on the coast |
| `$30` | `CRUSTACIA_INTERIORS` | its rooms, all in one map: `crustaciaRoom` says which one is shown |
| `$4F` | `ANTIQUA_PLATEAU` | between the coast and the desert |
| `$2E` | `BLIMPS_CAVE` | Blimp's cave below the gap |
| `$07` | `RIVER_CROSSING` | the broken bridge and the rope over the river |
| `$04` | `ANTIQUA_LANDING` | landing place of the flying machine, later |

The way in one line: beach, town, plateau, down into the gap, Blimp; then a scene with the dog in Nobilia; then the desert.

## The arrival

`Crustacia_WakeOnBeach` runs once, after the fall over the waterfall (`fallingIn`). `Crustacia_DriftAshore` brings the boy to the beach; the title of the
world appears, and he looks for his dog in vain. `dogAway` stays set, but for the scenes with the dog alone, until Vigor is beaten. When the boy left the laboratory at
the beginning without a shot (`thunderballsSpent`), Carltron stands on the beach and walks away.

## The town

| Who or what | Script |
|---|---|
| four ladders | `Crustacia_ClimbLeftLadder` and three more. The dog cannot climb. It sits down at the foot (`partnerWaits` 1 to 4) and comes along when the boy is back, or when he leaves the town |
| the lift | `Crustacia_RideLiftUp`, `Crustacia_RideLiftDown`, `crustaciaLiftUp`. The dog can ride with the boy. The lower right ladder puts the lift where the boy will need it |
| inn | `CrustaciaRooms_TalkToInnkeeper`: a night costs 20 jewels |
| shop, armour shop | `CrustaciaRooms_TalkToShopkeeper`, `CrustaciaRooms_TalkToArmorSeller` |
| tavern | two boxers, two drinkers, the barkeeper, and the brother of Tiny |
| cave | an explorer with four texts in turn (`CrustaciaRooms_TalkToExplorer`): hints about the west side of the river |

Many people have another text after Aegis (`aegisBeaten`), and some already when both Diamond Eyes are found (`rimsalaBeaten`, `megataurBeaten`).

**The dealer in the cave.** A boy without an Amulet of Annihilation hears a whisper (`CrustaciaRooms_HearWhisper`). At the right place the Mad Monk steps out
(`CrustaciaRooms_MeetAmuletDealer`, `metAmuletDealer`) and asks 10,000 jewels for one. `CrustaciaRooms_OfferAmulet` adds the first thing that the boy does not have:
Chocobo Egg, Magic Gourd, Wizard's Coin, or else three Meteorites. In the market of Nobilia the same amulet costs some bags of rice.

## The plateau and Blimp

The way north ends at a gap. Who walks on falls (`Plateau_FallIntoGap`). It sets `playersFell`, by which the next map knows that they fell.

| | |
|---|---|
| after the fall | `BlimpsCave_WakeAfterFall`: Blimp has found the boy |
| on foot | `BlimpsCave_MeetBlimp` |
| both | `blimpMetInAntiqua`: a bridge lies over the gap from now on. `BlimpsCave_HearAboutAntiqua`: the boy asks for his dog |

Then the player leads the dog. It has come down in front of the palace of Nobilia ([nobilia.md](nobilia.md#the-dog-alone)). At the end of that scene `crushLessonDue` is
set, and the story returns to the boy: `Plateau_LearnCrush` gives him **Crush**, Blimp sells ingredients and goes home. The desert lies open.

Later `BlimpsCave_TalkToBlimp` sells ingredients and lets the players save; after the fight with Vigor he teaches **Revive**.

Two caves of the plateau are connected (`Plateau_GoThroughCaveFromBelow`, `Plateau_GoThroughCaveFromAbove`).

**Tiny's rock.** In front of the colosseum Tiny throws a rock out of the picture (`tinyThrewRock`). The next visit to the plateau begins with its landing:
`Plateau_LandTinysRock` breaks a way open (`tinysRockLanded`).

## The river

West of Crustacia the bridge is broken. `Crossing_JumpBridgeLeft` and `Crossing_JumpBridgeRight` work for the dog only. The boy needs the rope at the north
end, and at first its seat hangs on the west side (`crossingRopeAtRight`). So the dog jumps, rides the rope over (`Crossing_RideRopeRight`), and then both can
ride back (`Crossing_RideRopeLeft`). When the two stand on different sides (`playerAtRight`, `partnerAtRight`) one rides alone.

The cave in the north is blocked; an axe, the Bronze Axe or a better one, opens it for good (`Crossing_OpenRiverCave`, `riverCaveOpen`).

In the west begins the forest of Antiqua.

## The landing place

`AntiquaLanding_BoardMachine` starts the flying machine that stands there; `AntiquaLanding_WalkToMachine` and `AntiquaLanding_FreePlayers` belong to start and landing.
The way out leads to the plateau.

## Oddities of the original

- `crustaciaEntered` is set at every visit; nothing reads it.
- `CrustaciaRooms_TalkToNobody` is a complete talk about the ruler of Nobilia. No one in the rooms gets it.
- Behind the `end` of `Crustacia_TellDogToStay` stands a loop that nothing reaches; behind `Plateau_GoToDesert` stand two loops that would change the brightness.
