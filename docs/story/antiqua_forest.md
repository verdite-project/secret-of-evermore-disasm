# Antiqua: the forest west of the river, and Horace's camp

Before: [nobilia.md](nobilia.md). The river lies between the desert and this forest. From here the ways lead to the two Diamond Eyes: north to the [Halls of Collosia](halls_of_collosia.md), south to the [pyramid](pyramid.md). Later the way to Gothica begins here, too: [oglin_cave.md](oglin_cave.md).

| Map | Name | What |
|---|---|---|
| `$05` | `ANTIQUA_FOREST` | the forest; five ways and a pit |
| `$2F` | `HORACES_CAMP` | the camp: Horace, Madronius, an innkeeper |
| `$2B` | `HALLS_OUTSIDE` | in front of the Halls; many finds, nobody to talk to |

The front of the pyramid (`$06`) belongs to its [page](pyramid.md).

```
python tools/game/mapscripts.py exits 05                                        # the ways out of the forest
python tools/game/mapscripts.py flags megataurBeaten rimsalaBeaten              # what depends on the two Diamond Eyes
python tools/game/mapscripts.py flags metFalseHorace
```

## The order

1. The camp can be reached on foot or by a fall: `AntiquaForest_FallIntoPit` and `PyramidOutside_FallIntoPit` drop the two beside Horace. `playersFell` tells the camp to show them lying (`Camp_WakeAfterFall`).
2. `Camp_MeetHorace` (`metHorace`): he comes from Podunk like them, wants both Diamond Eyes brought to him, and says where they are. Nobody has to meet him. With one eye found already he speaks of the other one only.
3. The two eyes, in either order: `megataurBeaten`, `rimsalaBeaten`.
4. With both, the way back to the river leads into `AntiquaForest_MeetFalseHorace` (`metFalseHorace`). Somebody who looks like Horace takes the eyes. Those who never met Horace hear another text: they take him for the ruler of Nobilia. Two rogues shut the way; the second one that falls (`AntiquaForest_DefeatRogue`) opens it and leaves 100 jewels.
5. Back to Nobilia, to the ceremony. Horace is no longer in the camp by then.
6. After Aegis the water that runs through the camp and past the pyramid is gone. In the north of the camp this frees the way to the waterfall cave, in the south that to the cave beside the pyramid.

## The camp

| Who | What | Flag |
|---|---|---|
| Horace | fills the Call Beads up to six, once; later he gives one whenever none is left | `callBeadsExplained` |
| Madronius | teaches **Revealer** at the first talk, **Escape** at a talk after the first Diamond Eye and before the second; sells ingredients | `knowsRevealer`, `knowsEscape` |
| the innkeeper | a night for 20 jewels, offered once for each visit (`askedToStay`) | |

`callBeadsExplained` is set on the square of Nobilia after Aegis as well. Without it the chest with Horace's Regenerate in the pyramid does not open.

**Revealer** makes hidden paths visible, over the pits of the Halls most of all. In the forest and in front of the pyramid it shows a path over covered earth (`AntiquaForest_RevealPath`, `PyramidOutside_RevealPath`); who walks there without it falls.

## Rocks

Two heaps of rock in the forest can be broken for good, with an axe of bronze or better, so not before the pyramid has given one: `forestSouthRocksBroken`, `forestNorthRocksBroken`.

## Finds

| Where | What | Flags |
|---|---|---|
| forest, chests | 3 Water, 2 Water, 3 Limestone, 4 Wax | `antiquaForestWater1Taken`, `antiquaForestWater2Taken`, `antiquaForestLimestoneTaken`, `antiquaForestWaxTaken` |
| forest, ground | 14 places | `antiquaForest...Found` |
| camp, ground | 20 places, with Oil, Clay and Crystal among them | `camp...Found` |
| in front of the Halls, ground | 16 places | `hallsOutside...Found` |

## Oddities

- The finds on the ground write `giftExtra`, the number of extra pieces, after `Gift_PickUp`. One piece comes, and the number counts for the next find or chest that does not set its own. In a run five finds of the forest in a row gave 1, 2, 4, 3 and 1 pieces. The same mistake is in front of the pyramid, in the Oglin cave and on the path to Ivor Tower.
- Who beats the second boss without a talk to Madronius in between never gets Escape: with both eyes he only lets the formulas be chosen, and nobody else teaches it (seen in a run: with one eye he teaches it, with both he does not).
- `AntiquaForest_LetMonstersVanish` is a picture of the [end](ending.md), not a part of this story.
