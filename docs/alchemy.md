# Alchemy, items and the ring

Formulas from the ingredient to the effect, the powers of the helpers, things to use, and the ring menu in which all of them are chosen. Tables with all numbers:
[formats/stats.md](formats/stats.md). What damage does then: [battle.md](battle.md). `python tools/show.py <name>` prints a routine with its header.

- [What a formula is](#what-a-formula-is)
- [From the ring to the effect](#from-the-ring-to-the-effect)
- [Power](#power)
- [Levels of the formulas](#levels-of-the-formulas)
- [Targets](#targets)
- [Lasting effects](#lasting-effects)
- [Helpers and items](#helpers-and-items)
- [The ring](#the-ring)
- [What the runs show](#what-the-runs-show)

## What a formula is

35 formulas, numbered in the order of their names in the menu (0 Acid Rain ... 34 Super Heal). Most tables have a word for each, so registers hold twice the number.

| | |
|---|---|
| known | a bit of 7E:2258-225C (`FormulaFlagCells`, `FormulaFlagMasks`) |
| carried | `setFormulas` 7E:0AD2: nine bytes, twice the number; negative = free. Only these are in the ring |
| level | `formulaLevels` 7E:2F98, a word for each, 0-9 |
| progress | `formulaProgress` 7E:2F52, 0-99 |
| ingredients | `ingredients` 7E:22FF, a byte for each of the 22 kinds, 99 at most; two kinds for each formula (`FormulaIngredients`) |

## From the ring to the effect

1. B on a formula in the ring calls the routine of the formula from `FormulaRoutines` (CE:A777). There are eight: one each for the formulas on friends (17 of them) and on foes (12), and six for single ones.
2. It compares the ingredients (`Formula_CountCasts`, D1:CE38), finds a free **effect slot**, and lets the player choose (`Target_Choose`, CC:88CC). With Y the ring comes back and nothing is lost.
3. `Formula_Cast` (D1:CCD8) computes the power, puts it into the slot, adds to the progress and takes the ingredients.
4. The boy lifts his hand, the script of the effect begins, the menu ends.

**Effect slots** (`EffectSlot`): 8 at 7E:3364 with $40 bytes, 8 at 7E:3564 with $76 bytes for effects with a large object. A slot has caster (+$28), power (+$2A) and up to eight targets (+$2E, 0 ends them). An
**effect script** in bank $91 (list D1:80A6) draws, waits, sounds, and at its time deals the damage, heals, or gives a lasting effect to each target. Everything works like this: formulas,
helpers, items and the casts of enemies differ in who fills the slot.

## Power

`P` is `FormulaPowers` of the formula, or a number of the script; `t` the number of targets. Several targets share: three get half each of what one would get.

| Cast by | q | Power |
|---|---|---|
| the boy | `FormulaLevelPowers`(level) * P / (t + 1) | q / 2 + random 0..q / 2 |
| a script or an enemy (`Power_OfScript`, D1:AD17) | 2.5 * P / (t + 1) | 3/4 q + random 0..q / 4 |
| a helper (`Power_OfBead`, D1:AD6F) | 2 * P / (t + 1) | q / 2 + random 0..q / 2 |

`FormulaLevelPowers` by level 0-9: 2, 4, 7, 11, 15, 20, 26, 32, 39, 46. So a formula at the highest level does 23 times what it did at first.

A helper who damages or heals never does it worse than the boy: when one of his known formulas of the same group (`FormulaGroups`) has a higher level * P, that counts.

The power is a damage, a healing, or what the lasting effect adds. A healing gives a quarter more with the charm for it (`CHARM2_HEALING`).

## Levels of the formulas

Each cast adds `FormulaLevelGains` per cent: 10, 5, 4, 3, 2, 2, 1, 1, 1 at the levels 0-8. At 100 the next level begins; 9 is the highest. Kills and damage do not count.

## Targets

`Target_Choose` stops the game except for the ring and the pictures, puts a hand at the object and its name into the message window. Left, right, up and down go through the objects of the
active list, behind the last one all of them when that is allowed. B takes, Y goes back. The flags `TARGET_*` say who can be chosen:

| Flag | |
|---|---|
| `TARGET_FRIENDS`, `TARGET_FOES` | the own side, the other one |
| `TARGET_BOY`, `TARGET_DOG` | only he, only the dog |
| `TARGET_ALL`, `TARGET_ALL_TOO` | always all, all as one more choice; eight at most |
| `TARGET_THREE` | all means the three nearest to the boy |
| `TARGET_DEAD`, `TARGET_DEAD_TOO` | only those without hit points; also those |
| `TARGET_THINGS`, `TARGET_TRAIT_8` | things on the map that a formula can move (Levitate) or show (Revealer) |

## Lasting effects

Boy, dog and enemies have four places for them (`Object::statuses`): number, time, value. `Status_Give` (D1:B632) puts an effect into the place that has the same one already, else into a free one, else over a good effect that is not the newest.
A bad one is never pushed out: with four of them nothing more can be given. `Status_StepAll` (D1:BB95) runs the routine of each once a frame, `StatusKinds` (D1:AE31) has them.

| Effect | Frames | What it does |
|---|---|---|
| Atlas | 5400 | power to the attack of the boy |
| Defend | 3600 | power to the defence |
| Speed | 2700 | power to evade and hit rate |
| Energize | 3600 | the charge rises by $3C a frame, as far as the weapon allows |
| Barrier | 2700 | nothing hits |
| Aura | 1800 | no damage |
| Force Field | until a hit, then 60 | takes that hit |
| Shield | 3600 | half the damage |
| Reflect | 3600 | a formula of an enemy goes back to it |
| Regrowth | 3600 | a hit point every 60 - 6 * level frames |
| Revive | 7200 | once back to life with 60 hit points, then 240 frames safe |
| Stop | 480 | frozen, grey |
| Hypnotize | 1200 | cannot act |
| Confound | 1800 | against its own side; a player walks the other way |
| Disrupt | 3600 | the same |
| Slow Burn | 1800 | every 120 frames 2 * level + 4 damage |
| Corrosion | 4500 | every 120 frames 4-11 damage |
| Poison | 1800 | every 480 frames about a 16th of the highest hit points |
| Plague | no end | every 240 frames the power + 0-15 |

The times are constants in the code (`db/modules/status/`). `Player::colorStates` lets the player glow in the colour of each.

Cure, Miracle Cure and the item Essence remove all bad ones (`Status_End`, D1:B9A7) by clearing the places, without the end routine. A plain healing does not. Two faults of the game come from this machine:

- **The cure of Confound is none.** Its flag `OBJ3_CONFOUNDED` is cleared by the end routine only. After Miracle Cure the place is free, the flag stays, and the player walks the wrong way for good; without the
  cure it is over after 1800 frames. By reading, the same holds for the flags of Disrupt and Hypnotize.
- **Hypnotize keeps its place.** Its end routine (D1:B500) hands over an address instead of the number of the effect, so the place stays taken.

## Helpers and items

A call bead opens the ring of the helpers and then that of his powers. The 16 powers have tables of their own (`BeadTargets`, `BeadPowers`, `BeadGroups`, `BeadEffects`); each costs one call bead.

The seven things to use stand in `ItemTargets`, `ItemEffects` and `ItemPowers`; `Item_Use` (CE:8CA7) takes one away. The three foods heal their power as it is: 40, 120, 300. No chance, no level.

## The ring

`Ring_Run` (CE:A0B3) shows a **menu**: a list of rings, of which one is open. Down and up open the next and the previous one, left and right turn the ring, B chooses, Y goes back, X changes to the ring of the
other player. The game stands still meanwhile; `ringOwner` 7E:05A7 is the player it goes around, and `secondCameraObject` 7E:143A, the same as long as the ring is open, keeps that player in the picture.

| Menu | Rings |
|---|---|
| boy | actions, formulas, weapons, items |
| dog | actions |
| equipment | armour, helmets, arm guards of the boy, collars of the dog; the dog has a menu with the collars alone |
| shots, helpers, powers of a helper | one ring |
| shops | one ring with prices; the first B marks, the second buys or sells |

Each kind of ring (`RING_*`) has a list in work RAM (`RingLists` CE:9920), a routine that fills it when the menu opens (`Ring_FillFormulas` and others), one that serves it (`RingRoutines` CE:9944), and flags. A list (`RingList`) has length, chosen
place and up to 16 entries; an entry is twice a number of `RingEntryList` (CE:8000), whose 162 records (`RingEntry`) have name, picture, palette and what is chosen.

`Ring_WaitButton` (CE:ADBC) turns the ring until a button comes. The routine of the ring then calls that of the thing: open a screen, take a weapon in the hand, cast. The answer
(`RINGEXIT_*`) says what comes next. `Player::ringPlace` remembers the ring that was open.

A list of tests (number of the map, backgrounds on and off, the flying machine, date of the program) is still in the code: routines `Ring_Debug...`, with a kind of ring of its own that nothing fills.

**Screens behind the ring.** `Ring_Open...` (CE:9297-990A) leaves the ring, shows the screen, builds the map again and ends the menu.

## What the runs show

A state with both players on a map, one formula in the ring or cast at both by an enemy:

| Claim | Seen |
|---|---|
| power of Fireball at level 0, one target: 31-62 | 36; with P = 200: 117 (100-200), `tools/formats/stats/editproof.py` |
| times | Barrier 2701 frames, Defend 3601, Speed 2691, Energize 3608, Reflect 3601, Stop 477, Confound 1801, Slow Burn 1802, Disrupt 3601; Force Field ended after a hit |
| what they add, level 0 | Defend 9 to the defence, Speed 14 to evade and hit rate; gone at the end |
| the cure of Confound | after Miracle Cure the place was free and `flags3` still $4000; the button Right moved the boy from x = 74 to 39, without Confound from 326 to 426 |
