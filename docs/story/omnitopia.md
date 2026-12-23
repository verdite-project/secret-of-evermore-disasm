# Omnitopia

Before: [ebon_keep.md](ebon_keep.md#the-tinker). After: [ending.md](ending.md).

The space station of Professor Ruffleberg, run by Carltron. The players see its laboratory in the first minutes of the game, come back by ship at the end, and fight the last fights here. What happens after the last fight: [ending.md](ending.md). How the ship is built: [ebon_keep.md](ebon_keep.md).

| Map | Name | What |
|---|---|---|
| `$48` | `OMNITOPIA_TUNNELS` | sixteen stations and the tunnels between them |
| `$49` | `OMNITOPIA_JUNKYARD` | where the ship ends |
| `$7E` | `OMNITOPIA_ZOO` | three cages, three switches |
| `$46` | `PROFESSORS_LAB` | the professor, the machine, the pod |
| `$54` | `OMNITOPIA_PROMENADE` | shops, healing, the robot with the code |
| `$44`, `$47` | `OMNITOPIA_GREENHOUSE`, `OMNITOPIA_STORAGE` | flowers; seven chests; one light for both |
| `$42` | `OMNITOPIA_CLIMATE_CONTROL` | glowing coils |
| `$43` | `OMNITOPIA_CONTROL_ROOM` | screens and codes |
| `$00` | `OMNITOPIA_ALARM_ROOM` | eight guards |
| `$45` | `OMNITOPIA_HALL` | the two faces |
| `$4A` | `OMNITOPIA_ARENA` | Carltron |

```
python tools/game/mapscripts.py exits 48              # where the lifts lead
python tools/game/mapscripts.py who 4A                # who stands or fights on a map
python tools/game/mapscripts.py flags storageLight    # who sets, clears and tests a flag
```

## The first visit

The dog runs after a cat into the old mansion and finds the laboratory; the boy follows (maps `PODUNK_1995` and `MANSION_1995`; [beginning.md](beginning.md)). `Lab_Intro`:

1. The dog bites through the wires. The machine lifts it, shows it in its four shapes, and it is gone. Then the machine takes the boy.
2. Carltron finds the boy in the laboratory of the station and leads him to the door of the pod.
3. `Lab_OpenBazookaChest`: the Bazooka with 100 Thunderballs, and two guards rise from the floor. `Lab_KeepBoyAlive` gives the boy 30 back whenever he would die: this fight cannot be lost.
4. `Lab_EscapeInPod` takes the rest of the Thunderballs away and drops the boy into `SOUTH_JUNGLE`. When not one is left it sets `thunderballsSpent`; the scene with Carltron in map `$68` then looks different.

## The way through the station on the second visit

| Step | Where | What | Sets |
|---|---|---|---|
| 1 | tunnels, junkyard | the ship breaks through a tunnel and falls into the junkyard (`Tunnels_ShipCrashesIn`, `Junkyard_CrashLanding`) | `shipArriving` cleared |
| 2 | junkyard | three groups of tentacles; the lift up to the zoo (`Junkyard_GoToZoo`) | `comeFromJunkyard` |
| 3 | zoo | the lift to station A1 | |
| 4 | laboratory (A4) | `Lab_MeetProfessor` tells of Carltron and of the Energy Core; a look at the place where it lies; `Lab_AfterChessboardView` teaches Call Up, fills the Call Beads up to 6, offers to save | `metProfessor` |
| 5 | laboratory | `Lab_TakePod`: back to Evermore with the pod | `flyingMachine` 2 |
| 6 | under the chessboard | the core | `hasEnergyCore` |
| 7 | laboratory | the professor teaches Energize when the players bring the core | |
| 8 | junkyard | `Junkyard_UseEnergyCore` opens the tube to the station in the middle and uses the core up; offers to save | `energyCoreUsed` |
| 9 | tunnels | the lift in the middle (`Tunnels_GoToArena`) | |

Codes, faces and the cages of the zoo are for treasure only: no script of this table asks for their flags.

## The tunnels

Four rows of four stations. The numbers run to and fro: A1 to A4, B4 to B1, C1 to C4, D4 to D1.

| | 1 | 2 | 3 | 4 |
|---|---|---|---|---|
| A | zoo | promenade, upper hall | greenhouse, back door | laboratory |
| B | no lift | promenade, lower hall | greenhouse, front | alarm room, upper end |
| C | climate control | climate control | no lift | alarm room, lower end |
| D | climate control | no lift | control room | storage |

- `tunnelDoor` says where the players come out (`Tunnels_ComeOutOfDoor`). The numbers of the stations without a lift lead to A1.
- The lifts work for the boy only.
- Fifteen sphere bots sit in the joints of the tunnels and block them (`Tunnels_PlaceSphereBots`). From inside they cannot be hit. Each station has a hatch through which the dog alone gets out onto the tunnels (`Tunnels_DogGoesOut`); from there it can fight them. A beaten bot stays beaten (`sphereBot1Alive` to `sphereBot15Alive`) and its joint is open.
- While the dog is outside alone the doors between station and tunnel stay shut for it.
- Eight Rimsalas in the tunnels are there again on every visit.

## The zoo

Three cages hold a raptor, a row of three jelly balls and a guard robot. `Zoo_ShuffleSwitches` deals the three switches anew on every visit (`switch1Cage` to `switch3Cage`). A fourth lever raises a barrier in front of the switches: a shelter.

The guard goes when it is free and everything else that was let out is dead. It gives the Neutron Blade (`Zoo_GiveNeutronBlade`, `guardReleased`) and stands in the junkyard from then on, where it teaches Reflect.

## Promenade and codes

- `Promenade_UseHealingBeam` costs 100 Credits; saving there is free. Three shops sell weapons, ingredients and things; the dog is turned away. The weapon shop also sells shells for the Bazooka, ten at a time for 300, 600 or 1,000 Credits, as long as the boy has fewer than 90.
- The tunnel between the two halls is a lock: one door shuts before the other opens.
- The codes are three digits from 1 to 3, chosen once in a game by the map that is entered first (`Promenade_ChooseCodes`, `ControlRoom_ChooseCodes`; `codesChosen`). One of the cleaning robots names the code of the alarm as colours: red 1, blue 2, green 3.

## Control room, alarm, faces

- Two screens show greenhouse and storage and switch the light there (`greenhouseLight`, `storageLight`; always both). The players are taken to the other map, unseen, with `watchingScreen` set, and come back to `keptBoyX` and the cells behind it.
- The desk first shows the alarm room, then takes a code (`ControlRoom_EnterCode`). The code of the alarm sets `alarmOff`, the other one opens the secret door (`secretDoorOpen`).
- With the alarm on, the alarm room shuts two barriers behind the players and sends four pairs of guards. The last one opens the room and switches the alarm off for good (`AlarmRoom_OpenAfterFight`).
- Behind the secret door wait the two **faces** (`FaceHall_MeetFaces`). They can be hit only while their lids are open, 512 to 767 rounds of two frames at a time. Then they cast Atlas on the players, or Fire Power on the other face when that one is awake too. The end heals both players and gives 50 Particle Bombs (`facesBeaten`).

## Greenhouse, storage, climate control

- One of three flowers in the greenhouse is alive, by chance; hits heal them completely. A fourth flower at the lift bites the boy for 999. In the light they stand still. (`Greenhouse_WatchTrap`, `trapFlowerOff`)
- The chests of the storage open only in the light. Two floating fans watch them, and another takes off for each that is beaten.
- The coils of the climate control hurt for 50. `ClimateControl_FlipSwitch` turns them off (`heatingOff`), except those in the middle rows.

## Finds

| Where | What | Flag |
|---|---|---|
| alarm room | Titanium Vest | `titaniumVestTaken` |
| climate control | Old Reliable | `oldReliableTaken` |
| greenhouse | 30 Cryo-Blasts | `greenhouseCryoBlastsTaken` |
| storage | Dry Ice, Acorn, Honey, Meteorite | `storageDryIceTaken`, `storageAcornTaken`, `storageHoneyTaken`, `storageMeteoriteTaken` |
| storage | 30 Thunderballs, 30 Particle Bombs, Protector Ring | `storageThunderballsTaken`, `storageParticleBombsTaken`, `storageProtectorRingTaken` |
| laboratory | Laser Lance, where the Bazooka lay | `laserLanceTaken` |
| zoo | Gunpowder, Grease, Iron, Brimstone (two each), Meteorite, Dry Ice, Crystal, Wax | `zooGunpowder1Found` to `zooBrimstone2Found` |
| arena | Jaguar Ring, for entering | |

## The last fights

`Arena_FightFansAndSpeakers`: a wall of four fans and four speakers in turn.

1. Bombs fly out of the pipes (`Arena_ThrowBomb`). They explode by themselves, and the explosion hits the foes with ten times the power that it has for the players.
2. Coming near is hard: the fans and the speakers push the players back as long as one of their kind is left (`Arena_FansBlow`, `Arena_SpeakersBlast`; `wallBeaten`).
3. Where one is beaten a switch comes free. Only the boy can flip it. With all eight on (`switchesOn` = 255) `Arena_FightAll` begins.

| Round | Foes |
|---|---|
| 1 to 3 | two raptors each |
| 4 | three Eyes of Rimsala |
| 5 | the Bad Boy and the Dark Toaster, made from the players (`Arena_CopyPlayer`) |
| 6 | Magmar, who draws power in between (`Arena_MagmarDrawsPower`); the first hit ends that |
| 7 | Carltron's robot, with two attacks of its own (`Arena_RobotShootsAround`, `Arena_RobotShootsDown`) |

After rounds 1 to 5 a cleaning robot fetches the dead (`Arena_SendCleaningRobot`). If the players destroy it, a Death Spider comes before the next one: one for each robot destroyed, three at the most.

The end sets `mungolaBeaten` once more and goes on in `Arena_CarltronIsSwitchedOff`.

## Oddities

- No text tells the code of the secret door outside the test mode. A button area lies at the door itself and would start `ControlRoom_OpenSecretDoor` without a code, but the blocks before the closed door do not answer to the button: nothing happens there (tried from all sides in a run).
- The message after the faces speaks of 30 Particle Bombs, the script adds 50, up to 99.
- `Storage_OpenParticleBombsChest` does not stop at a chest that is open: it would give 30 bombs again until the faces are beaten, and Nectar after that. The player notices nothing of it, because an open chest does not answer to the button: 30 bombs, once, and never the Nectar (seen in a run).
- The finds of the zoo have the fault with `giftExtra`; see the [forest](antiqua_forest.md#oddities).
- `ClimateControl_ShowHeatingOff` and `ClimateControl_ShowHeatingOn` write map object 26 seven times and the objects 20 to 25 never.
- `Greenhouse_HitFlower3` is given to the flowers 1 and 2, too, after their first hit; so one of them can wake flower 3 although it is not its turn.
- After a saved game `Promenade_Enter` places the boy twice and the dog not at all.
- The guard in the junkyard has four more texts behind `$22E7.1`, which nothing sets. `junkyardByLift` is never cleared.
- `barriersShut` in the alarm room is written and never read.
- Behind `Junkyard_SinkIntoTube` stand unreached copies of `Tunnels_Shake` and `Tunnels_FlyShip`.
