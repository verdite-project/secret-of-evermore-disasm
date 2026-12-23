# Persons, monsters, the dog

How the things on a map live: from the record to the picture, who decides what they do, how they walk, how the player moves the boy or the dog and what the other
one does meanwhile. The record and its flags are in [engine.md](engine.md#objects), fights in [battle.md](battle.md). `python tools/show.py <name>` prints a routine with its header.

- [Life of an object](#life-of-an-object)
- [One frame of an object](#one-frame-of-an-object)
- [Generators](#generators)
- [Walking](#walking)
- [Finding a way](#finding-a-way)
- [Control](#control)
- [The partner](#the-partner)
- [The dog](#the-dog)
- [Programs](#programs)
- [What the runs show](#what-the-runs-show)

## Life of an object

30 records `objects` (7E:3DE5) and the two players. `Object_Create` (CF:B094) takes a free record and fills it from its `ObjectKind`; scripts call it with `spawn` and `spawn_tile`, generators by
themselves. The machine stops with `brk` when no record is free.

An object is **active** or **idle**. `Object_Activate` (CF:C40F) looks at 6 records a frame. An active one goes to the idle list when it is 48 pixels outside the screen and
as many objects act as `activeLimit` allows; an idle one comes back at 16 pixels. `activeLimit` follows the speed of the game: it falls, to 5 at least, when three frames
in a row come late, and rises again, to 6 at most, after 1800 frames without. What a script leads, and kinds with `keep_active`, stay active.

It ends with `Object_Remove` (CF:B2DE), at the end of its death animation or by a script. While a script still holds its address (`scriptRefs`) the record stays, marked `OBJ_DEAD`.
Before a change of the map everything but the players is freed.

## One frame of an object

`Object_StepAll` (CF:AFAE), for each active object:

1. attribute of its block and its level; fall when `zPos` is above the ground;
2. `Object_TakeDamage`, if there is any ([battle.md](battle.md#after-the-hit));
3. `Object_Think` (CF:CC1E): the charge rises, then the program of the kind decides. Not while `OBJ_SINGLE_ANIM` is set: a blow or a hit comes to its end first;
4. `Anim_Run`: one round of the animation script. Its commands walk, hit, throw, make sounds. They carry the object by `stepLimit` in `direction`: the program sets
   both, the animation says when a foot moves.

A program does not decide in every frame. The marker `nop#21` in the walking and standing animations is the place where it may; `Object_Think` passes the next command of the animation to it.

`behaviour` (`BEHAVIOUR_*`) and `behaviourEnd` keep what a program is doing and until when.

## Generators

The script command `spawn_later` puts a kind and a place into `generators` (60 records at 7E:5DC3) instead of making an object. `Generator_StepAll` (CF:DDBB) looks at 10 of them a frame: when the time of one has run out, there
is room, and its place is outside the screen but not farther than 48 pixels, it makes the object. The next one comes after half to one and a half times the period, 600 frames. A
generator makes one object, or as many as the script has put into `generatorCount` before; no script of the game changes the period. An object
of a generator that leaves the screen goes back into it.

## Walking

`Walk_Step` (CF:AD51) moves an object `stepLimit` pixels at most in one of 8 directions (0 up, 4 right, 8 down, 12 left). Blocks with a shape change the step: on slanting stairs
a step to the side goes up or down too, drifting ground carries everything along.

`Walk_Move` (CF:AE46) asks `Walk_Test` (CF:AF48) for the new place, in this order: the edge of the map, level and walls of the block, other objects. When it is not free, the object slides along the obstacle: at right angles
for a straight step, along one axis for a slanting one. `OBJ2_SLID` or `OBJ2_BLOCKED` says so to the program.

**Other objects** (`Object_FindContact`, CF:B46D). Players are stopped by all active objects but players; everything else is stopped by the two players only, so monsters
walk through each other. Two touch when the distances in x and twice in y are below the sum of their radii, their heights within 35 pixels, and their levels equal
or one of them on a stair. Two that overlap already do not stop each other. The contact also delivers a running attack.

`Trigger_Step` (CF:ACB1) then starts the script of the area that the controlled one stands on, once until it is left; `Trigger_Look` (CF:AC84) that of the block looked at.

## Finding a way

Six records `pathSearches` (7E:3BC9): one for the partner, the others for monsters and for walks of scripts. A route is a list of at most 16 corners in blocks.

`Path_UseSpareTime` (CF:9817) uses what is left of each frame, record after record, until the next frame begins. Of three pieces of work two straighten a route and one searches on:

- **Search** (`Path_Search`, CF:A4CA): from the last corner slanting until the goal lies straight ahead, then straight, or the other way round. At a wall it goes along it, on a
  side that is drawn at random, until it is nearer to the goal than where the wall began. After 1000 steps a walk for a script goes on without a search.
- **Straightening** (`Path_Straighten`, CF:9AC6): moves the ends of two legs towards each other and puts the direct way between them, when it is free, in place of the corner.

`Path_Follow` (CF:9C24) sets direction and `stepLimit` from the route. Without a record or a route the object goes straight for its goal, with some turns by chance.

How far a search comes depends on the time that is left. A game with other timing gives other routes and so other fights.

## Control

`controlledObject` (7E:0F42) is the boy or the dog. Select calls `Player_Switch` (CC:F1A7): the other one is moved from now on, his charge is at most 100 %, and the record of the
way changes hands. Scripts can do the same. Everything else in the game treats both alike.

`Player_ControlBoy` (CF:CD88), `Player_ControlDog` (CF:CECC):

| Pad | |
|---|---|
| directions | walk, 8 ways |
| `runButton` with a direction | runs, with the charm for it (`CHARM2_RUN`). The start halves the charge, each frame takes 4; at 0 the button has to be pressed anew |
| `attackButton` | talks, looks, or strikes; held: loads up ([battle.md](battle.md#charge)) |
| Y, X | the ring of the controlled one, of the other one ([alchemy.md](alchemy.md#the-ring)) |
| L, R with the dog | sniffs |

Without a button the boy stands; after 1200 to 3247 frames he plays with his weapon.

## The partner

The one who is not controlled runs `Boy_Think` (CF:D05E) or `Dog_Think` (CF:D0A8):

1. **Follow** (`Partner_Follow`, CF:D1BF), by the length of the route to the controlled one in blocks; a step up or down counts as two. Longer than 10: runs; 8 or more: walks; it goes on
   until 3 are left. From 6 on it walks through walls. With `partnerNear` the four numbers are 4, 3, 1 and 3.
2. **A foe** (`Partner_ChooseFoe`, CF:D787): first the monster that the player has chosen (`companionTarget`), then the one it is after, the last one that hit it, the one next to the
   controlled one. All but the first must be nearer than the player has set in the menu: `boyDistance` or `dogDistance`, 0 (never) to 6, in pixels 50, 70, ... 150 (`DistanceRanges`).
3. **Attack**: it keeps away until its charge has the level that the player has set (`boyChargeGoal`, `dogChargeGoal`), then goes to the foe and strikes when it is in reach.

## The dog

- **Shape.** `storyEra` 7E:2363, 2 to $C, for the six shapes. A script asks for another one in `storyEraWanted`; `Stats_ApplyDogShape` (CF:946B) takes animations, pictures and palette from `DogShapes`. Only one of them
  (number $C) changes its figures.
- **Sniffing.** `Dog_FindSpot` (CF:DCD0) looks at one block in each frame, chosen at random up to 8 blocks from the dog. A block with number 2 in bits 8-11 of its attribute, or 0 there and bit 15, is a place where something lies
  ([scene.md](scene.md#attributes-of-a-block)). With L or R held the dog goes there (`Dog_Sniff`, CF:D018); without a foe it does so by itself. When it stands on the block the script of that area gives the thing to the player.
- **No task** (`Dog_Idle`, CF:D13E): it sits for 60 to 315 frames, goes somewhere, rests, sits again.
- **No hit points**: it cannot fight, follows at a distance and lies down. Any healing brings it back.

## Programs

`ObjectKind::program` is an offset in `ObjectPrograms` (CF:CBE0). The names are those of [formats/stats.md](formats/stats.md).

| | Name | Kinds | What it does |
|---|---|---|---|
| $00 | `enemy` | 53 | goes home when it is too far away; takes the controlled player as foe, or the other one when he is nearer by 20 pixels; keeps away until its charge is full; attacks in reach, else comes nearer by a way. Without a foe: stands 20-147 frames, walks 30-93 |
| $02 | `standing` | 20 | nothing |
| $04, $06 | `boy`, `dog` | 1, 1 | above |
| $08, $1C | `turret_4`, `turret_diagonal` | 12, 2 | stands, attacks in one of 4 straight or slanting directions |
| $0A | `ally` | 36 | wanders in its territory; goes to its foe if it gets one |
| $0C | `flyer` | 5 | `enemy`, 5 to 40 pixels above the ground |
| $0E | `turret_8` | 2 | attacks the controlled player in 8 directions |
| $10, $1A | `roller_striker`, `roller` | 2, 1 | rolls slantwise after a player for 30 to 61 frames; $10 also strikes |
| $12 | `spinner` | 2 | `enemy` that also goes slantwise with its strongest attack for 90 to 121 frames |
| $14 | `drifter` | 3 | walks until something stops it, then in another direction |
| $16 | `grid_walker` | 1 | walks straight and turns at every 16th pixel by chance |
| $18 | `hunter` | 1 | always after the controlled player |

An enemy gets at its foe by touch or blow in reach (`Fighter_InReach`, CF:D9D1): on the same level, the longer way below `attackRange`, the shorter one below half the radius of the foe + 5.
Turrets attack with a chance of `attackChance` / 256 whenever their charge is full.

A monster under one of the upper four bits of `flags3` runs `Confused_Think` (CF:D2DA) instead: slowed, stopped, or it staggers about and strikes at random.

Counts: `python tools/formats/stats/cli.py extract`, then `grep -c program=enemy assets/stats/kinds.txt`.

## What the runs show

| Claim | Run |
|---|---|
| Select changes `controlledObject` from 7E:4E89 to 7E:4F37; the other one then follows and fights by himself | pad only, 700 frames from the state `field` |
| running needs the charm | the same with the flag set and not set |
| a confused player walks the other way | [alchemy.md](alchemy.md#what-the-runs-show) |
| programs, kind by kind | 99 jobs of `tools/emu/joblists/foes.jsonl`: each kind stands on the map, 87 lose life |
