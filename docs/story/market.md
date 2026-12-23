# Antiqua: the market of Nobilia

Belongs to [nobilia.md](nobilia.md). All scripts are in map `$0A`, `NOBILIA_MARKET`.

A stall is an area with a button (`Market_Buy...`). There is no trader who could be spoken to; he is part of the picture. When the dog leads, the trader sends it away
(`Market_RefuseDog...`); when the meeting is due he has closed (`Market_PrintClosed1` to `6`). One can carry 99 of each sort.

## Goods

| Good | Price for one | Script |
|---|---|---|
| rice | 3 jewels | `Market_BuyRice1` |
| | 6 jewels, imported | `Market_BuyRice2` |
| | 9 jewels | `Market_BuyRice3` |
| spice | 4 rice, or 4 pots | `Market_BuySpice1` |
| | 20 jewels | `Market_BuySpice2` |
| | 2 beads, or 3 pots | `Market_BuySpice3` |
| beads | 12 jewels | `Market_BuyBeads1` |
| | 3 jewels and 1 rice | `Market_BuyBeads2` |
| | 10 jewels | `Market_BuyBeads3` |
| ceramic pot | 2 rice | `Market_BuyPots` |
| souvenir spoon | 2 spice | `Market_BuySpoon` |
| tapestry | 3 beads | `Market_BuyTapestries` |
| perfume | 3 spice | `Market_BuyPerfume` |
| chicken | 1 spice and 2 rice | `Market_BuyChickens` |
| golden jackal | 5 spice, or 2 chickens | `Market_BuyGoldenJackal` |
| jeweled scarab | 2 perfume and 1 spice | `Market_BuyJeweledScarabs` |
| limestone tablet | 2 beads and 4 spice | `Market_BuyLimestoneTablets` |
| Amulet of Annihilation | 30 rice, or less | `Market_BuyAmulet` |

**The amulet.** Whoever says no hears a better offer: 30 bags of rice, 15, 5, 3, 1, and at last three amulets for one bag. After that the dealer gives up
(`amuletDealerGaveUp`). The amulet pays the boat in the [desert](desert.md#the-boat).

**The pots.** One of the new pots may hold something, by chance: 3 in 8 for five at once, 3 in 16 for ten, never for a single one. As long as the players own neither
Chocobo Egg nor Magic Gourd it is 10 jewels, or once in 16 times the egg; later it is 50 jewels.

**The fish** (`Market_BuyFish`, 30 jewels) is eaten at once. Its seller also has the formula **Cure**, for 150 jewels (`Market_BuyCureFormula`).

## Charms

Each is there once (`jadeDiskTraded` and so on). `charmWanted` gives a charm, `charmToTake` takes one away.

| Charm | Price | Or |
|---|---|---|
| Jade Disk | 3 chickens and 3 beads | |
| Sun Stone | 5 rice and 1 tablet | |
| Moxa Stick | 12 spice, 1 scarab and 2 chickens | the Ruby Heart (see below) |
| Ruby Heart | tapestry, scarab and tablet | the Moxa Stick |
| Silver Sheath | 1 golden jackal and 10 spice | the Sun Stone |
| Armor Polish | | the Silver Sheath and 75 jewels |
| Magic Gourd | | the Chocobo Egg |

- The trader of the Ruby Heart swaps back and forth between it and the Moxa Stick (`moxaStickAtTrader`), for jewels. The price begins at 50 and grows by 30 each time, up to 175 (`moxaSwapPrice`).
- The trader of the Armor Polish does the same with the Silver Sheath for 75 jewels, but gives the sheath back only when it was bought with goods (`silverSheathTraded`).
- The Magic Gourd is offered at the second stall for spice (`Market_BuySpice2`): after three visits, or when the boy knows the two other traders of spice.

## Armour

| Stall | First | When the boy has it |
|---|---|---|
| `Market_BuyArmor` | Stone Vest for a scarab | Centurion Cape for the Jade Disk |
| `Market_BuyHelmet` | Obsidian Helm for 10 spice | Centurion Helm for 10 spice and a golden jackal |
| `Market_BuyGauntlet` | Bronze Gauntlet for 2 tapestries and a spoon | Gloves of Ra for the Moxa Stick |

## Money

`Market_ExchangeMoney` changes the money of the other worlds into jewels.

`Market_AppraiseGoods`: for 5 jewels he looks at the goods, five on a page (`Market_ListGoods`, `Market_OfferMoreGoods`), and buys all of one sort. If there is nothing to look at he gives the 5 jewels back.

| | Jewels for one |
|---|---|
| rice | 4 |
| spice, beads, chicken, pot | 8 |
| tapestry | 7 to 14, by chance |
| Amulet of Annihilation | 10 |
| spoon, tablet | 12 |
| perfume | 16 |
| scarab | 24 |
| golden jackal | 28 |
| Chocobo Egg, Magic Gourd | 80, 120 |
| Armor Polish, Silver Sheath | 160 |
| Jade Disk | 180 |
| Ruby Heart, Sun Stone | 200 |
| Moxa Stick | 260 |

He pays more for rice than the first stall asks.

## People and animals

19 people walk about; many have another text for the dog, for the time before the meeting, and after Aegis. In the north lie 500 jewels (`Market_FindJewels`).

**The philosopher** (`Market_TalkToPhilosopher`) at the west wall warns of the end of the world. His lines follow each other, with chance in between (`philosopherLine`). Walk away and he
begins again (`Market_LeavePhilosopher`). In line 8 he calls the world a mere game and wants to be struck down if it is not so. The player may do so:

| Choice | `philosopherForm` | |
|---|---|---|
| goat, chicken, basket | 1, 2, 3 | that is what stands there from now on. At the next visit chance decides again (`Market_Enter`) |
| none (cancel) | 4 | he thanks with the first that the boy lacks: Bronze Armor, Stone Vest, Centurion Cape; or else 500 jewels, later 1 (`philosopherSpared`, `philosopherPaid`) |

A believer and a doubter stand beside him and take back what they said.

**The chickens.** Who touches chickens more than 200 times (`chickenTouches`) hears a voice from above, and lightning leaves one hit point (`Market_StrikeTaunter`). `marketTaunts` counts it, and two of the
traders remember. Goats may be teased.

## Oddities

- The offer of 15 bags of rice for the amulet takes 8 (seen in a run).
- `Market_BuyHelmet` tests the 10 jars of spice for the Centurion Helm and takes only the jackal (seen in a run).
- The second time the chickens are teased too long nothing happens. The text for the fourth time is never shown: the test for it has the number of the third.
- `metBeadTrader1` is tested for a shorter text, but nothing sets it.
- `Market_AppraiseJeweledScarabs` looks at the number of beads to choose between one and more. `Market_BuyJeweledScarabs` speaks of perfume when there is no room for scarabs.
- `Market_BuyGoldenJackal` does not test for 99 when it is paid with spice.
- After "no" the appraiser and the swaps go on for some commands, which only close the window again.
