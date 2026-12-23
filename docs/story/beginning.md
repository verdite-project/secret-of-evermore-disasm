# The beginning

After: [prehistoria.md](prehistoria.md). From the title to the first fight.

| Map | Name | What |
|---|---|---|
| `$61` | `TITLE` | picture behind the title |
| `$31` | `PODUNK_1965` | the street with the cinema, black and white |
| `$02` | `MANSION_1965` | the mansion on the day of the experiment |
| `$32` | `PODUNK_1995` | the street thirty years later |
| `$03` | `MANSION_1995` | the ruin |
| `$46` | `PROFESSORS_LAB` | the lab; it belongs to Omnitopia |
| `$38` | `SOUTH_JUNGLE` | where the capsule comes down |
| `$5C` | `RAPTOR_CLEARING` | the first fight |

## Title and 1965

`Title_Enter` moves the picture, draws the letters with sparks and sets `titleCredits`: from then on the names run over other maps, which are only
a background. Each of them asks for this in its enter script.

`OldPodunk_Enter` shows place and date and lets the camera go along the street. A button ends all this (`skipAllowed`, `skipEndsAll`), but not when
there is no saved game (`noSavedGame`). `OldMansion_Enter` shows the experiment: the Professor turns his knobs before his guests, something goes wrong, the picture turns white
(`palettesHeld`). After that it is 1995.

When a new game was chosen, `introOver` is set, and `OldPodunk_Enter` goes to the jungle at once. Podunk is the first map of the game in every case.

## 1995

These maps have only scenes, all started by the enter scripts.

- **Podunk.** The boy comes out of the cinema with a head full of films. The dog runs after a cat.
- **Mansion.** The boy follows through the open door. The dog gnaws at things, a panel in the wall gives way: a secret entrance. `sceneGoesOn` takes the scene
  into the lab.
- **Lab** (`Lab_Intro`, `Lab_OpenBazookaChest`, `Lab_EscapeInPod`). The boy looks at the machine, the dog chews on the wires. Sparks turn the dog into its form of each world in turn and back again
  (`storyEraWanted`), and it is gone. The boy follows, and arrives in the same lab of another place, where a tall butler, Carltron, calls him an
  intruder and has him brought to a hall. There a Bazooka lies ready. Two guard robots come
  (`KIND_GUARDBOT_LAB`). When they are dead the boy climbs into a capsule, in which the dog already sits, breaks its controls, and they fall.

The Bazooka has 100 shots. Whoever fires them all sets `thunderballsSpent`, and Carltron then shows himself in a scene of Crustacia. The boy cannot die here: his death only gives him 30 hit points.

## The landing

`Jungle_Enter` starts `Jungle_WatchLanding` as long as `jungleLandingSeen` is not set: capsule and Bazooka are gone, the dog has become a big wild beast, and
instead of the stick that the boy throws it brings a bone. That is the first weapon (`WEAPON_BONE_CRUSHER`). With `introOver` there is only `Jungle_SkipLanding`.

South jungle: Wimpy Flowers and, at the edge of the picture, generators for Mosquitos. The way north leads through the clearing
until `villageReached` is set, later straight to the village (`Jungle_GoToVillage`).

`Jungle_RestartOnDeath`: whoever dies before the village begins anew at once (`deathRestarts`) instead of seeing the title again.

## The raptor clearing

Something small crosses the clearing (`Raptors_WatchThingEnter`). In the middle the trap closes: `Raptors_StartFight` shuts the way back
(`fightBegun`) and sends four raptors, one at a time.

1. `Raptors_SendNext` takes one of four bushes at random, and for a decoy another one.
2. `Raptors_ShowDecoy`: the decoy looks out of its bush, `Raptors_ShakeBush` moves the leaves.
3. The raptor jumps out, attacks, and goes back into the nearest bush (`Raptors_SendBack`).

`Raptors_DefeatRaptor` counts `raptorsLeft`. The last one comes alone, with 80 hit points.

| End | What happens | Flags |
|---|---|---|
| won | 50 Talons and a Petal; the way north is open | `villageReached` on leaving |
| lost | `Raptors_CarryBoyToInn`: the dog drags the boy to the village, where he wakes up in the inn, healed (`Huts_WakeAfterRaptors`) | `carriedToInn`, `villageReached`, `rescuedByDog`, `metInnkeeper` |

So nobody can lose the game here. With `rescuedByDog` the villagers speak of the dog that saved the boy.
