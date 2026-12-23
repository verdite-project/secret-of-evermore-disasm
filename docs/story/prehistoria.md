# Prehistoria: the village and Thraxx

Before: [beginning.md](beginning.md). After: [volcano.md](volcano.md).

| Map | Name | What |
|---|---|---|
| `$25` | `FIRE_EYES_VILLAGE` | the village |
| `$51` | `FIRE_EYES_HUTS` | its huts from inside, and the hut of Blimp |
| `$26` | `VILLAGE_HIDDEN_CLEARING` | clearing in the west of the village |
| `$33`, `$34` | `STRONG_HEARTS_CLEARING`, `STRONG_HEARTS_HUT` | beside the south jungle |
| `$5B` | `QUICKSAND_PATH` | from the village to the desert |
| `$59` | `QUICKSAND_FIELD` | the desert |
| `$5A` | `QUICKSAND_LEDGE` | ledge at the river |
| `$35` | `PREHISTORIA_CAVES` | six caves that are entered from other maps |
| `$67` | `BUGMUCK` | tar, with the shell of the giant bug |
| `$16`, `$17` | `BUG_SHELL_1`, `BUG_SHELL_2` | inside the shell |
| `$18` | `THRAXX_LAIR` | Thraxx |

## The village

| Door, `entrance` | Who | What |
|---|---|---|
| 1 | `Huts_TalkToArmorSeller` | armour; better goods as soon as the boy knows Levitate |
| 2 | `Huts_TalkToOldWoman` | gives a Petal now and then |
| 3 | `Huts_TalkToInnkeeper` | a night for 10 Talons, saving |
| 4 | `Huts_TalkToStrongHeartsBrother` | ingredients, as soon as the boy knows Flash |
| 5 | `Huts_TalkToShopkeeper` | Petals, Essence, Biscuits, Pixie Dust |
| 6 | `Huts_TalkToVestGiver` | gives the Grass Vest once |
| 7 | `Huts_TalkToFireEyes` | the leader; formulas can be changed here |
| 8 | `Huts_TalkToGourdWoman` | |
| 9 | `Huts_TalkToBlimp` | not in the village: [volcano.md](volcano.md) |

After Thraxx the armour seller or the shopkeeper gives the Jaguar Ring, whoever is asked first (`hasJaguarRing`); a seller in a cave of the desert
gives it, too.

Everybody in the village has a first and a second text. `Village_ForgetTalks` clears the flags for that (`heardElder` and the like) when the players leave the village.

### Fire Eyes

A guard stands in front of the hut of Fire Eyes, another one at the way to the desert (`Village_StopAtQuicksandGate`). Whoever goes to the door, or speaks to
the guard, sees `Village_MeetFireEyes`: the villagers come together and call, Fire Eyes steps out and leads the boy in.

`Huts_HearAboutStrongHeart`: Fire Eyes doubts the dog, which gets its name here, rules this village and has heard of Podunk. The new alchemist, Strong Heart, has not come back from the Bugmuck. Fire Eyes promises
help for his rescue and teaches **Flash**. `metFireEyes` removes both guards.

## The desert

`QUICKSAND_PATH` has two exits: below into the field, above onto the ledge along its edge (`QuicksandPath_GoToLedge`), which leads past the sand to the Bugmuck.

The whirls. There are 19 places where the sand can turn. Who comes near one opens it for 180 frames
(`Quicksand_StirWhirl...`, `Quicksand_OpenWhirl...`). Who stands on it for more than 25 frames is swallowed: `Quicksand_SinkInWhirl...` calls `Quicksand_PullDown`,
`Quicksand_ChooseWhirl` picks another place, and `Quicksand_ThrowOut` throws the two into the air there.

- The first fall always ends at place 0, near the entrance. From there it goes to 1, and from 1 back to 0.
- From 2 and 3 a fall leads to a lower number; from 4 on to half the number or more, but always at least two lower. So the whirls only lead back.
- Eleven sets of variables let several whirls turn at once (`whirl1Object`, `whirl1Place`, `whirl1Start`, ...). Number 7 has code that nothing starts.
- The boy says something at the first three falls (`Quicksand_Comment`, `whirlFalls`).

In the desert is the cave of a seller (`Caves_TalkToDesertSeller`), who thanks for a purchase with the Jaguar Ring: `Caves_CheckPurchase` compares what the
players had before and after. From the desert one also reaches `QUICKSAND_LEDGE`; the alchemist there teaches **Acid Rain** (`Ledge_LearnAcidRain`).

## The Bugmuck

Maggots, Tar Skulls and Mosquitos. In the cave on the edge an alchemist teaches **Hard Ball** (`Caves_LearnHardBall`).

**The shell** (`BUG_SHELL_1`) is climbed from below. Sixteen thin places of its floor break away behind the players and stay open:
`Shell_BreakFloor1` to `16`, `shellFloor1Broken` to `16`; three of them hold for one or two crossings. Who comes too near to the edge slides down along the wall to the ground (`Shell_SlideDownLeft...`,
`Shell_SlideFromTop`, `_SlideInMiddle`, `_SlideToGround`).

**Behind it** (`BUG_SHELL_2`) there are six openings to the outside, three on each side. They set `shellSidesOpen`, and the Bugmuck then shows the open sides of
the shell, until one steps away from them (`Bugmuck_CloseLeftSide`, `Bugmuck_CloseRightSide`).

## Thraxx

`Thraxx_StartFight` (`thraxxAwake`). The boss is a part of the map: only claws and heart are objects.

| Part | What it does | Script |
|---|---|---|
| chest | hides the heart. Every third blow opens it for two seconds; after four times it moves by itself (`thraxxChestMoves`) | `Thraxx_HitChest`, `_OpenChest`, `_CloseChest` |
| heart | each hit costs an additional number of hit points that grows with the number of hits (`heartHits`), then Thraxx roars and throws the players back | `Thraxx_HitHeart`, `_PushPlayerAway` |
| claws | the roar and the attacks use only those that are still alive | `Thraxx_DefeatLeftClaw`, `_DefeatRightClaw` |
| maggots | up to four | `Thraxx_SpawnMaggot` |
| attack | in turns 5 points for both players, or Acid Rain | `Thraxx_Attack` |

`Thraxx_DefeatThraxx`: the body falls apart, the **Spider's Claw** lies there, `thraxxBeaten`. In the remains is Strong Heart (`Thraxx_SearchRemains`,
`Thraxx_FreeStrongHeart`, `strongHeartFreed`). The gift is 10 Wax and 10 Oil, or 300 Talons when the boy cannot carry them. Both ways out are shut until then.

## What Thraxx changes

- **Strong Heart** is back in his hut. He teaches **Cure** and sells ingredients. If the dog goes alone, it gets the Leather Collar, at the second visit
  (`StrongHeart_TalkToStrongHeart`, `dogMetStrongHeart`).
- **The old alchemist** had promised a formula in the village (`Village_TalkToOldAlchemist`). Now he waits in the hidden clearing and teaches **Defend**
  (`oldAlchemistTaughtDefend`).
- **Fire Eyes** waits. The boy says so once on entering the village (`volcanoTalkReminded`), and the gate to the north stays shut until the report is made.
  `Huts_HearAboutVolcano`: the volcano grows cold, ice threatens. Fire Eyes, too, comes from Podunk and is the grandchild of the inventor;
  the prehistoric world is a dream of theirs. The boy gets six Call Beads (`gotCallBeads`), and outside Fire Eyes shows a fire (`Village_WatchFireEyesLightFire`), whose ash can be
  picked up; there is new ash after 600 frames.
- Two chests, in the hut of Fire Eyes and in the hidden clearing, hold a Call Bead from now on, before that a Biscuit.

The gate to the north then leads to the [volcano](volcano.md).

## Oddities

- `Quicksand_SinkInWhirl4` waits for the picture of whirl 3 and hides that one (`whirl3Object`) where its own is meant.
