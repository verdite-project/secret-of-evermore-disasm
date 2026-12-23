# Numbers of the fights

What people and enemies can take and deal, what weapons, armour and levels give, what alchemy costs and does. The codec in
`tools/formats/stats/` turns these tables into text and back; [../battle.md](../battle.md), [../actors.md](../actors.md) and
[../alchemy.md](../alchemy.md) say what the game does with them.

    python tools/formats/stats/cli.py extract | build | verify | manifest
    python tools/formats/stats/editproof.py          changes numbers, plays both games, compares the damage with the formulas

`verify` prints: 13 files, 15 ranges, 18012 bytes: all as in the ROM.

| File in `assets/stats/` | Content | Range |
|---|---|---|
| `kinds.txt` | the 143 kinds of things on the map: hit points, attack, defences, reach, program, animations | CE:B55A |
| `weapons.txt` | 13 weapons, the two better shots of the bazooka, the class of each | C4:38E6, C4:59DC |
| `armor.txt` | 40 pieces: armour, helmets, arm guards, collars | C4:3B02 |
| `boy_levels.txt`, `dog_levels.txt` | experience and six stats for each level | CC:8BD0-988C |
| `dog_shapes.txt` | the six shapes of the dog | CF:936D |
| `formulas.txt` | 35 formulas: target, effect, power, ingredients; power and progress by level | C4:5B9C, 5BF5, 5DDF, 601F |
| `beads.txt` | the 16 powers of the helpers | C4:5EF7 |
| `spells.txt` | effects of the 23 spells that enemies cast | C4:5F97 |
| `items.txt` | the 7 things to use | C4:5A84 |
| `missiles.txt` | the 21 things that fly | D0:D986 |
| `hit_chances.txt` | chance of a hit by hit rate and evade | CF:BAE3 |
| `charge.txt` | charge at which the partner strikes | CF:DDB3 |

The lists of addresses in front of the records (`WeaponRecordList` C4:3874, `ObjectKindList` CE:B55A, `DogShapeList` CF:945D, `MissileKindList`
D0:D986) are made from the files.

## Text

    record 60 ; its name
      life=<number> attack=<number> ...

A block begins with a word and a number; `field=value` follow in any order and on as many lines as you like. A field that is left out is 0.
`;` begins a comment; the names in the comments are taken from the ROM and not read back. Numbers are decimal or `$` hexadecimal.

| Value | |
|---|---|
| words | the lists at the head of each file; where the field holds bits several with `\|`, none: `-` |
| animations | their number in the table of starts, `anim_60` in [animation.md](animation.md); `-`: none |
| palettes | their number in the palettes from D0:A7EB on, 32 bytes each; `-`: none |
| texts, pictures | the address in the original ROM (`C4:6DD8`); what lies there may move |

`kind 37 = 137` in `kinds.txt` says which record the number of the scripts means. Two kinds may share a record; in the original none do. The numbers 0 and 1 are the players: their
record is made in work RAM (`boyKind` 7E:0A26, `dogKind` 7E:0A70) from the records 0 and 1 and the tables of levels, weapons and armour. `number` in
`missiles.txt` and `shape` in `dog_shapes.txt` are lists of the same sort.

The number of records is fixed: a block more or less is an error, and so are a value that does not fit, a field with another name and a
block that is there twice; the message names file and line.

## Fields of a kind

| Field | |
|---|---|
| `life`, `attack`, `defense`, `magic_defense`, `evade`, `hit_rate` | [../battle.md](../battle.md) |
| `experience`, `money` | for the players when it dies |
| `program` | its behaviour, [../actors.md](../actors.md) |
| `flags` | set in `Object::flags` from the start; `no_fight`: nothing hits it |
| `traits` | `parts`: takes a record for a picture of several parts. `trait_2`: hits the partner less often. `target`: formulas for things can be aimed at it. `trait_8`: Revealer works on it. `trait_10`: missiles do not hit it |
| `attack_type` | what a hit does besides the damage |
| `range`, `chance` | attacks a player who is nearer than this in x and y; turrets by a chance of 256 each time |
| `territory` | goes home when it is farther away, in pixels |
| `charge_speed` | what its charge gains each frame; it attacks at 1024 |
| `radius` | half its size for hits and touching |
| `attack_0` ... `attack_3` | animation of the attack by the charge: below 1024, 2048, 3072, above |
| `death`, `death_2`, `other_death` | animation when it dies; `other_death` is the chance in 128 that it is the second one |
| `level`, `charge_limit` | count for the players only |
| `unread_...` | nothing reads them |

## Levels

One line for each level: experience at which the next one comes, then hit points, attack, defence, magic defence, evade, hit rate. The tables of the stats have 111
rows, because a charm gives the value of a level that is 5 higher (the magic defence of the boy: 7). The highest level is 99. The experience for the dog
ends with level 98: its row 99 reads the two bytes behind the table; it stands as 0 in the file and cannot be changed.

## Not in these files

| | Where |
|---|---|
| Which enemy stands where | event scripts: `spawn_tile` and `spawn` make one at once, `spawn_later` makes a generator, which lets enemies appear when its place comes near the screen. `s16[$2433] = n` before it: how many it makes, else one. [../script.md](../script.md) |
| How long an effect lasts and what it adds | constants in the code, `db/modules/status/`; table in [../alchemy.md](../alchemy.md) |
| Points for a weapon or a bite that kills | code, [../battle.md](../battle.md) |
| Prices | the codec `tables` and the event scripts |
| Texts and names | the menu texts from C4:60AE on |

## Proof

`editproof.py` gives Death Spider 7777 instead of 6000 hit points and no defences, weapon 1 the attack 200 instead of 10 and Fireball the power 200
instead of 62, builds with `--mod` and plays the same fight on both games. It needs a start state
(`python tools/emu/mkstate.py --rom baserom.sfc --states build/emu/states`) and an emulator plug-in that can place an enemy and cast. It printed the
values below; the power of the cast depends on the level of the formula in the start state, the rules in the table hold with every state:

| | Original | Edited |
|---|---|---|
| hit points of the foe when it appears | 6000 | 7777 |
| attack of the boy, level 1 | 17 = 5 + 10 + 10/4 | 255 = 5 + 200 + 200/4 |
| damage of his hits | 1, 1, 1 | 57, 74, 63, 70, 57: all between 3/4 and 3/2 of 63 |
| power of the cast, damage | 36, then 3 = 36 * (64 - 57) / 64 | 117, then 117 |
