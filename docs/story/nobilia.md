# Antiqua: Nobilia

Before: [desert.md](desert.md). After: [antiqua_forest.md](antiqua_forest.md). The trades of the market have a page of their own: [market.md](market.md).

| Map | Name | What |
|---|---|---|
| `$0A` | `NOBILIA_MARKET` | the market; all ways into the city lead through it |
| `$0C` | `NOBILIA_INTERIORS` | inn, and shop with two doors (`inNobiliaShop`) |
| `$08` | `NOBILIA_SQUARE` | the city square with the statue of the Sacred Dog |
| `$09` | `NOBILIA_SQUARE_FIGHT` | the same square for the ceremony with the Diamond Eyes |
| `$1C` | `COLOSSEUM_GATE` | in front of the colosseum |
| `$1E`, `$1D` | `COLOSSEUM_CELLS`, `COLOSSEUM` | the cell, and the arena |
| `$4C`, `$0B`, `$4D` | `NOBILIA_PALACE_GATE`, `NOBILIA_PALACE_COURT`, `NOBILIA_PALACE` | gate, court with the pools, palace |
| `$3A` | `NOBILIA_LANDING` | landing place of the flying machine, later |

## The order

1. The dog alone comes before the ruler, while the boy is still with Blimp.
2. The boy walks through the desert and arrives at the market. The clock starts.
3. The meeting on the square: the dog chooses the boy as challenger.
4. The cell, Vigor, and what the ruler says about it.
5. West of the river the two look for the Diamond Eyes. See [antiqua_forest.md](antiqua_forest.md).
6. With both eyes back to the market: the ceremony, Aegis, and the news of the tunnel.

## The dog alone

`PalaceCourt_LandDog`: the dog falls into the court; the player leads it. It can jump from lily pad to lily pad (`PalaceCourt_JumpToPad1` to `3`). A caretaker and his wife live here.

In the palace the ruler wants the Diamond Eyes, and Pompolonius, his `adviser`, a sign of the Sacred Dog first. In this moment the dog slides in
(`Palace_BringDogBeforeRuler`). It sets `crushLessonDue`; the story goes back to the boy on the [plateau](crustacia.md#the-plateau-and-blimp).

## The meeting

`Market_Enter` writes `meetingClockStart` at the first visit. From then on there are `$C4E0` frames, 14 minutes, to trade. `Meeting_CountMinutes` makes `meetingMinutes` of them: traders and people on the
square say how long it is, and on the square more and more people wait (from 7, 5, 4 and 2 minutes on).

When the time is over `meetingDue` is set, also while the player stands in the market. `Market_SendPeopleAway` and `Market_CloseStallsOutOfView` empty it, always where the
camera does not look. The next step onto the square starts `Square_HoldMeeting`. Pompolonius shows the Sacred Dog to the people; it shall pick the one who fights
the champion, runs to its master, and Tiny leads the boy away.

## The colosseum

`Cells_MeetAdviser`: Pompolonius lets the boy save and goes. Three of the eight chests give the first thing of a row that he still lacks:

| Chest | Things, in this order |
|---|---|
| `Cells_OpenArmorChest` | Bronze Armor, Stone Vest, Centurion Cape, Thug's Cloak |
| `Cells_OpenBraceletChest` | Serpent Bracer, Bronze Gauntlet, Gloves of Ra, 100 jewels |
| `Cells_OpenHelmetChest` | Bronze Helmet, Obsidian Helm, Centurion Helm, 100 jewels |

The dog stays in the cell (`Cells_GoToColosseum`). `Colosseum_IntroduceVigor` lets Vigor smash a pillar. Then `Colosseum_RunVigor` repeats the same round, from the right side to the left and back:

| | |
|---|---|
| `Colosseum_RunOnTheSpot` | he starts to run |
| `Colosseum_Charge` | he crosses the arena towards the height at which the boy stands |
| `vigorAttack` 0 | the charge is fast, and nothing else follows |
| 1 | the crowd throws three things at the player (`Colosseum_ThrowThings`) |
| 2 | he strikes |
| 3 | he strikes if the boy is before him; if not, the crowd may throw |

`Colosseum_DefeatVigor`: the **Gladiator Sword**, `vigorBeaten`, and the dog is back. Pompolonius says where the way home may lie: in the Diamond Eyes, west of the river. `Palace_OverhearRuler` then shows what the ruler really
thinks. The players do not hear it. They stand in front of the colosseum again.

**Tiny's rock.** On the square before the colosseum lies a rock. Levitate lifts it, and Tiny comes (`ColosseumGate_LiftTinysRock`, `metTinyAtRock`). For a tapestry he throws it as far as the plateau
(`ColosseumGate_TalkToTiny`, `tinyThrewRock`). Both are possible only until Aegis is beaten.

## Inn and shop

A night costs 30 jewels. In the shop a spider runs through a wall and shows that there is a way. The boy who follows it is thrown back by a rogue who wanted to sleep
(`NobiliaRooms_MeetHiddenRogue`): he teaches **Atlas**, and sells up to three Atlas Amulets for 100, 150 and 200 jewels.

## The ceremony

With both Diamond Eyes (`rimsalaBeaten`, `megataurBeaten`) the market is empty again, and its ways to the square lead to `NOBILIA_SQUARE_FIGHT`. The ruler has the eyes. They fly into the statue (`Ceremony_WatchStatueWake`); it breaks open,
and **Aegis** begins. The three ways out are blown up in front of the players (`Ceremony_BlockLeftWay`, `Ceremony_BlockRightWay`, `Ceremony_BlockLowerWay`).

`Ceremony_RunAegis` repeats: the statue opens and shows a face, the face acts, the statue closes. How many faces `Ceremony_ChooseFace` can choose from depends on the hit points of Aegis: three above 1332, two above 792, then one.

| `faceKind` | Its helpers (`Ceremony_SpawnHelpers`, three at most) |
|---|---|
| 0 | Will o' the Wisp |
| 1 | Bad Dawg |
| 2 | Skullclaw |

`Ceremony_DefeatAegis` sets `aegisBeaten`. Horace comes: the ruler was a double of him, as with Fire Eyes. Tiny throws the hot core of the statue away (`Ceremony_ThrowEnergyCore`). It lands west of the river, and
Madronius brings the news: it has opened a tunnel. Horace fills the Call Beads up to six; who has six gets the Staff of Life.

Afterwards the people thank the two, on the square there is a hole, and the guards of the statue guard the hole.

## After the return

With `mungolaBeaten` the statue is being built again. The palace is open: Horace rules (`Palace_TalkWithHorace`). He tells that Tiny now leads the Oglins in the pyramid (`horaceToldAboutTiny`; see [the hideout](pyramid.md#the-hideout)) and teaches **Barrier**. When Tiny is
beaten (`tinyBeaten`) he has another text. At the gate a Call Bead can be found (`PalaceGate_FindCallBead`).

## The end

With `evermoreBreaksUp` the machine lands (`NobiliaLanding_LandForFarewell`), and the boy runs to the square. `Square_SayFarewell`: Horace takes leave of Madronius, who stays. `NobiliaLanding_TakeOffWithHorace` flies on to Ivor Tower.

In the title the boy and the dog run through the market once (`Market_ShowInTitleCredits`). While the names run at the end, `Square_ShowInCredits` shows Madronius in front of the people.

## Oddities

- `Meeting_CountMinutes` tests the same number twice. So nobody ever says 13 minutes.
- Diving in the pool of the palace is finished, with bubbles and loss of hit points (`PalaceCourt_Dive`, `PalaceCourt_LoseAir`), but `PalaceCourt_Dive` ends at once without `testMode`.
- `cellsArmorTaken`, `cellsBraceletTaken` and `cellsHelmetTaken` are tested and never set: these three chests are shut again each time the map is loaded, and give the next thing of their row (seen in a run that loaded the map five times). The story leads into the cells only once. Four chests of `Cells_Enter` look at the flags of the four others.
- `PalaceGate_FindCallBead` copies the `giftTaken` of an earlier find into its own flag.
- `Square_TalkToNobody1` and `Square_TalkToNobody2` belong to no one. Behind the `end` of `Square_HoldMeeting` stands a script that would let somebody walk up and down until `squareWalkerStops`.
- `Square_Enter` turns the first woman twice and forgets the first man (`squareMan1`).
