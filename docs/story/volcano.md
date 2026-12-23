# Prehistoria: the volcano

Before: [prehistoria.md](prehistoria.md). After: [crustacia.md](crustacia.md).

| Map | Name | What |
|---|---|---|
| `$41` | `NORTH_JUNGLE` | behind the north gate of the village |
| `$27` | `MAMMOTH_GRAVEYARD` | the Vipers |
| `$69` | `VOLCANO_SLOPE` | caves and vents |
| `$52`, `$50` | `VOLCANO_CRATER`, `CRATER_FLIGHT` | the edge of the crater, and the flight to it |
| `$66`, `$65` | `SWAMP_PATH`, `SWAMP` | the way to Blimp |
| `$01` | `BLIMPS_HUT` | Salabog |
| `$3B`, `$3C` | `VOLCANO_PATH`, `VOLCANO_PATH_CAVES` | paths over the lava, and the caves between them |
| `$3D`, `$3E` | `VOLCANO_PIPES`, `VOLCANO_PIPE_CAVES` | the pipes |
| `$3F` | `VOLCANO_CORE` | Magmar |
| `$53`, `$6A` | `WATERFALL_RIVER`, `WATERFALL` | the way to Antiqua |
| `$36` | `JUNGLE_LANDING` | landing place of the flying machine, later |

The way in one line: jungle, graveyard, slope, crater, back down, swamp, Blimp, jungle, lava, pipes, core.

## The jungle and the graveyard

In the north jungle a stone blocks the caves into the volcano; it needs Levitate (`NorthJungle_LevitateStone`). So the way goes through the graveyard first.

`Graveyard_StartFight`: four Vipers, and above them their commander. `Graveyard_RunCommander` lets the commander jump down among the players every 9 to 16 seconds. Whoever is in
reach is hurt by the landing, unless the commander was hit in the air (`commanderHit`). When the four are dead the commander stays below. The fight is won when all
five are dead: `Graveyard_TalkToGuardian` gives the **Horn Spear**. The guardian of the graves steps out, teaches **Heal**, gives ingredients and opens
the gate (`graveyardVipersBeaten`).

## The slope

| | |
|---|---|
| caves | Whoever goes in slides out of a round hole elsewhere (`Slope_SlideThroughCave1` to `8`) |
| vents | hot air throws the players up to the next ledge (`Slope_RideVent1` to `10`) |
| the covered vent | an axe or a spear clears it (`Slope_ClearVent`); it is open when the boy knows Levitate |
| the last vent | `Slope_RideVentToCrater`: high into the air (`thrownIntoCrater`), over `CRATER_FLIGHT` to the crater |
| three real caves | the healer's shop, an inn for 30 Talons, and the den of three raptors (`Caves_DefeatRaptor`), who leave a Dino Skin, or 100 Talons |

The hermit at the crater teaches **Levitate** (`Crater_LearnLevitate`, `metCraterHermit`). Its ingredient, the Mud Pepper, comes from the swamp.
`Crater_JumpDown` leads back to the slope.

## The swamp

Lily pads open under the feet, one after the other. `SwampPath_OpenPads` opens the first ones at the edge. In the swamp itself there are six ways, A to F
(`Swamp_OpenPadA1` ..., `swampWayAOpen` ...): the first pad of the ways B to F opens when a certain Frippo is dead (`Swamp_OpenWayB` ...).

`BlimpsHut_StartFight`: **Salabog** in the water before the hut (`salabogAwake`). It dives when it is hit and comes up at another of five places
(`BlimpsHut_HitSalabog`, `salabogPlace`). Where it went down up to three wisps come up (`BlimpsHut_SpawnWisps`); when they are dead it changes its place, too.

`BlimpsHut_DefeatSalabog`: Blimp thanks the two, builds the bridge and takes them in. `Huts_ThankYouFromBlimp` gives a Mud Pepper (`blimpGaveMudPepper`), later another one
whenever there is none left. At Blimp's one sleeps and saves free of charge.

## Into the volcano

Behind the stone (`jungleStoneMoved`) the caves begin. `VOLCANO_PATH_CAVES` is one map with eleven caves, numbered by `entrance`; the names of the ways say from
where to where (`LavaCaves_GoToCave3From2`). Two caves have people: an alchemist who teaches **Speed**, and an armour seller.

On the paths over the lava:

- three stones that Levitate lifts (`Lava_LevitateStone`, `lavaStone1Moved` ...),
- three boulders that roll into the lava when pushed and become a piece of path (`Lava_PushBoulder1` ..., `lavaBoulder1Sunk` ...),
- a Viper Commander, called by the last cave (`lavaCommanderWaits`), who leaves a Mud Pepper.

**The pipes.** In `VOLCANO_PIPES` one walks on and in the pipes. At nine crossings `Pipes_GoUnder...` and `Pipes_GoOver...` decide which pipe is drawn above the players. Ten holes lead down to the caves:
`Pipes_DropInHole1FromLeft` and so on write `pipeHole`, because some of the caves below are used for several holes and hold other things for each.

| Hole | Leads to |
|---|---|
| 5 | the switch `PipeCaves_PressSwitch`, which opens the gate to the core for good (`coreGateOpen`) |
| 6 | the gate itself |
| others | gourds, and a way back to the first cave |

A friendly Viper in these caves lets the boy save (`PipeCaves_TalkToFriendlyViper`).

## Magmar

`Core_MeetEvilFireEyes`: a double of Fire Eyes has cooled the volcano, to freeze the village and to rule with the Vipers. The true Fire Eyes, called, stands
against them. The double goes and leaves Magmar.

| | |
|---|---|
| in the lava | Magmar rises at one of several places, and heals 61 to 116 points there (`Core_LetMagmarJumpBack`) |
| on the rock | jumps to a place of `Core_ChoosePlaceOnRock` (`magmarPlace`) |
| at 750 and at 500 hit points | casts Lance on both, once each (`lance750Cast`, `lance500Cast`) |

`magmarBeaten`. `Core_HearEvilFireEyes`: the double now overheats the machine. `Core_Erupt`: it blows up and throws the two far away.

They come down in the river. `River_FloatIn` and `River_FloatToFall` carry them on a log to the waterfall, and `Waterfall_FallToCrustacia` ends the first world. It
clears `volcanoTalkDone` and `hutOldWomanGave`, so that Fire Eyes and the old woman have something new to say later, and sets `fallingIn` for Crustacia.

## After the eruption

With a flying machine the two come back for parts of the volcano machine (`mungolaBeaten`). They land in `JUNGLE_LANDING`, a clearing that stands for two places:
`JungleLanding_GoOut` leads to the desert when `landingPlace` is 0, to the swamp when it is 1.

| Where | What is new |
|---|---|
| Fire Eyes | `Huts_ReportToFireEyesAgain`: news of the others from Podunk, and a hint where the parts fell |
| Strong Heart | teaches **Miracle Cure**; the dog gets Spot's Collar |
| old woman | Honey, once |
| slope | the **Gauge** (`Slope_FindGauge`). The vent to the crater still works, but throws the players to the other side of the mountain (`thrownBehindVolcano`) |
| shell of the bug | its floors are whole again, once (`Shell_MendFloors`, `shellFloorsMended`) |
| lair of Thraxx | **Coleoptera** (`coleopteraAwake`) fights like Thraxx, with other attacks: Laser, Atlas, and four shots (`Thraxx_AttackAsColeoptera`). In the remains lies the **Wheel** (`coleopteraBeaten`) |
| cave at the river | belongs to Antiqua: Drain and Double Drain (`Caves_TalkToRiverAlchemist`) |

## The end

With `evermoreBreaksUp` the maps have only scenes. In desert and slope the monsters vanish. The machine lands, the two walk to the village,
`Village_SayFarewell` lets Fire Eyes take leave of Strong Heart and the villagers, and `JungleLanding_TakeOffWithFireEyes` flies on to Nobilia.

While the names run, `Village_ShowInCredits` shows the village once more: the people come together, and Strong Heart steps out of the hut. `QuicksandPath_ShowInCredits` a villager who walks there with a boy.

## Oddities

- `slopeRoot7Found` is only tested. The script of this root sets `slopeRoot1Found`: the root is there again at each visit (seen in a run: two roots in two visits).
- `jungleAshFound` and `quicksandClay5Found`: the scripts that would pick up these things follow an `end` and are never reached.
- `$2260.2` and `$225F.1` are tested in the caves of the lava and in the huts, but nothing sets them.
