# A fight

From the press of the button to the number on the screen. Names are those of the database: `python tools/show.py <name>` prints a routine with its header.
Who fights and why he does so is in [actors.md](actors.md), formulas are in [alchemy.md](alchemy.md), the tables with all numbers in
[formats/stats.md](formats/stats.md).

- [Stats](#stats)
- [Charge](#charge)
- [One attack](#one-attack)
- [Formulas](#formulas)
- [What a hit does](#what-a-hit-does)
- [Missiles](#missiles)
- [After the hit](#after-the-hit)
- [Death, experience, levels](#death-experience-levels)
- [Status bar and numbers](#status-bar-and-numbers)
- [What the runs show](#what-the-runs-show)

## Stats

Each object on the map has a kind (`ObjectKind`, table `ObjectKindList` CE:B55A) with hit points, attack, defence, magic defence, evade and hit rate.
Enemies of one kind have the same record. Both players have theirs in work RAM, `boyKind` 7E:0A26 and `dogKind` 7E:0A70. `Stats_ComputeBoy` (CF:8398) and
`Stats_ComputeDog` (CF:857D) compute them anew after a level, a change of equipment, a charm, and when an effect begins or ends:

| Figure | Boy | Dog |
|---|---|---|
| attack | level + weapon, a sword a quarter of its attack more; bazooka: attack of the shot | level; 80 more in the shape $C |
| defence | level + armour, helmet, arm guards; with a charm a 16th of the armour more | level + collar; 250 more in the shape $C |
| the others | level | level |
| from effects | `Player::attackBonus`, `defenseBonus`, `evadeBonus`, `hitRateBonus`, `magicDefenseBonus` are added | the same |

A charm for a figure takes the value of a level that is 5 higher, for the boy's magic defence 7 higher. Weapon levels change no figure: they raise the
highest charge.

## Charge

`Object::charge` is the strength of the next attack, $400 = 100 %. It rises in each frame by `chargeSpeed` of the kind (`Object_Think`, CF:CC1E) up to $400.
An attack takes it down to 0. After a hit, and while the running attack is on, it does not rise.

The controlled player goes on when the attack button stays down after an attack (`OBJ2_CHARGING`): above $400 the charge rises up to `maxCharge`, level of the weapon times $400.
Letting go starts the charged attack. The partner charges by himself up to the level that is set for him in the menu (`ChargeLevels`, CF:DDB3).

| Charge | Animation of the attack | Share of the attack |
|---|---|---|
| below $200 | `attackAnim` | 1/4 |
| below $400 | `attackAnim` | 1/2 |
| below $800 | `attackAnim1` | 1 |
| below $C00 | `attackAnim2` | 2 |
| from $C00 | `attackAnim3` | 4 |

The formula Energize lets the charge rise by $3C a frame. Running halves the charge at the start and then takes 4 in each frame.

## One attack

1. **The button.** `Player_ControlBoy` (CF:CD88) finds `attackButton` pressed. When somebody to talk to stands before him, or a block with something to look at, that comes
   first. Else it starts the attack animation for the charge.
2. **The animation.** `Anim_Run` plays the script of the weapon ([formats/animation.md](formats/animation.md)). `state` sets `Object::flags4`,
   for example `OBJ4_NO_REACTION`: a hit does not stop this attack. At the picture in which the weapon is out the command `hit` calls `Attack_Hit` (CF:B5E6) with a box: its middle from
   the place of the attacker, width, height, and height above the ground.
3. **Who is met.** `Attack_Hit` goes through all active objects. One is in the box when its body, less its radius, is nearer than half the size in x and y, not more
   than 40 pixels below or 29 above, and on the same level or on a stair. Left out are the own side, the dead, those that this attacker hit in the last
   20 frames, those whose hit animation runs, and whoever is protected ([alchemy.md](alchemy.md#lasting-effects)).
4. **The kind of attack.** Each object that is met goes to the handler of `ObjectKind::attackType` in `AttackTypes` (CF:B6AE). It lets `Attack_Test` (CF:BA06) decide between hit and miss.
5. **The damage** goes through `Damage_FromAttacker` (CF:C067) and `Damage_Add` (CF:C0D3) into `Object::damage` of the victim. Several hits in one frame add up.
6. **The object pass** (`Object_StepAll`, CF:AFAE) calls `Object_TakeDamage` (CF:C1F0) for it. In the first frame it only tells the script of the victim,
   in the next one the number appears, the hit animation starts, and the hit points fall.

## Formulas

**Hit or miss** (`Attack_Test`). The chance stands in `HitChances` (CF:BAE3), 26 rows of 26 words, 32768 = always:

    row    = (evade of the victim + 1) / 4
    column = (hit rate of the attacker + 1), cut to 0-100, / 4

The hit rate is 30 less for a kind with trait 2 against the player who is not controlled, and 10 less against the players when they have the charm for it (`CHARM2_DODGE`).
A miss sets `OBJ2_MISSED`; the victim plays its dodge animation, or a word shows it (`Object_Dodge`).

**Damage of an attack** (`Damage_FromAttacker`, `Damage_Spread`):

    n      = attack * share by the charge - defence / 4           at least 1
    damage = (n + random 0..n) * 3 / 4                            from 3/4 n to 3/2 n

**Damage of a formula** (effect command at D1:9C86), with the power P of the cast ([alchemy.md](alchemy.md#power)):

    enemy: P * (64 - magic defence) / 64
    player:  P - magic defence                                    each at least 1 and at most 999

**`Damage_Add`** then: nothing for `OBJ_INVULNERABLE`, Aura, Barrier, revival and `OBJ3_UNTOUCHABLE`; Force Field takes the whole hit and is used up; Shield halves it; at
most 999.

## What a hit does

`attackType` of a kind or missile, offsets in `AttackTypes`:

| | Name | |
|---|---|---|
| $00 | `ATTACK_PLAIN` | test, damage |
| $02 | `ATTACK_MISSILE` | with the power of the missile, which ends |
| $04 | `ATTACK_MISSILE_THROUGH` | the missile flies on |
| $06 | `ATTACK_NO_DEFENSE` | the defence does not count |
| $08, $0A | `ATTACK_BOY`, `ATTACK_DOG` | plain; a kill gives points for the weapon or the bite |
| $0C | `ATTACK_GRAB` | the attacker holds the victim |
| $0E, $10 | `ATTACK_QUIET_CHARM`, `ATTACK_QUIET` | no hit animation |
| $12, $14, $18 | `ATTACK_MAYBE_POISON`, `ATTACK_POISON_CHARM`, `ATTACK_POISON` | poison: 1 time of 4, the same, always |
| $16, $1C | `ATTACK_MAYBE_PLAGUE`, `ATTACK_PLAGUE_CONFUSE` | plague 1 time of 8; $1C also confusion 1 time of 8 |
| $1A | `ATTACK_SURE` | a missile that never misses and makes nobody angry |

The two with `CHARM` do nothing at all to a player with the charm `CHARM_SAFE`.

## Missiles

The animation command `sprite` lets the thrower throw one of the `MissileKinds` (D0:D9A6); a script shoots one at a place. Eight can fly at once (`missiles`, 7E:6387). A record has
its own animation, place and speed in 1/16 pixel, and three routines from `MissileRoutines` (D0:D967): one for the start, one for a start with a goal, one for each frame.

| Flight | Step |
|---|---|
| straight, until its time is over | `Missile_StepStraight` |
| straight with a height; ends at the ground | `Missile_StepFalling` |
| in a flat circle that begins at the thrower, up to 128 x 64 pixels from its middle, 256 frames | `Missile_StepCircle` |
| to where the player is now | starts $16, $18 |
| a box around it, at once | `Missile_HitAtOnce` |

In each frame it hits a box of 16 x 16 pixels with `attackType` of its own. Its power is that of its kind, or when that is 0 the attack of the thrower by
his charge at the moment of the throw.

## After the hit

- **Anger** (`Damage_MakeAngry`, CF:C17F): the victim takes the attacker as its foe; when an enemy is hit both players take it as theirs, and all active enemies of its kind go for the attacker.
- **Running attack** (`Object_TouchAttack`, CF:B52C): an animation with `OBJ4_RUN_ATTACK` hits whatever its object touches, when the charge is $400 or more.
- **Protection**: `OBJ3_JUST_HIT` lasts as long as the hit animation; the same attacker cannot hit again for 20 frames.
- **Healing** (`Object_Heal`, CF:C0A5) takes back damage that still waits, then adds hit points up to the highest value.

## Death, experience, levels

With no hit points left the hit animation runs and after it `deathAnim`, or `death2Anim` with a chance of `otherDeathChance` / 128. Its command `dying`:

- a player with the effect of Revive comes back with 60 hit points and cannot be hit for 240 frames;
- for an enemy `Stats_GiveExperience` (CF:827A) gives its whole experience to each player who is there (the dog only while it lives), one level at most for each death;
  `Stats_GiveMoney` (CF:8689) puts its money into the purse of the present era;
- its script runs when it waits for that (`scriptFlags` $0200).

The boy without hit points ends the game (7E:143C). The dog lies down and follows slowly until it is healed.

**A new level** (`Stats_LevelUpBoy`, `Stats_LevelUpDog`): 99 at most, new stats, full hit points.

**Weapons and the bite** learn by kills: the weapon in his hand gets 4 points while its level is below 2 and then 2, the bite 2; 256 make a level, 3 is the highest
(`Stats_CountWeaponKill` CF:973E, `Stats_CountBiteKill` CF:97C0; `weaponLevels` 7E:0ADD, a word for each weapon with the level in the upper byte). The bazooka does not learn.

## Status bar and numbers

`StatusBar_Step` (CF:89A3) draws both boxes and the bar of the charge: a percentage below $400, `100 %` for 15 frames, then a bar for each further level. Hit points are written only
when they change (`StatusBar_DrawHitPoints`, CF:9144).

`HitNumber_Show` (D0:D858) makes a number: at most four at a time, digits in three sizes (below 50, below 150, above), white damage, green healing, `$FFFF` the word for a miss. A
second hit on somebody whose number still jumps is added to it. Each number runs a short list of steps: up, digits apart, bounce, together, gone.

## What the runs show

| Claim | Run |
|---|---|
| damage in the bounds of the formula, hit points two frames after the hit | `python tools/formats/stats/editproof.py`; [formats/stats.md](formats/stats.md#proof) |
| damage of a formula by the magic defence | the same: power 36 against 57 gives 3, power 117 against 0 gives 117 |
| running | with the charm the charge falls from $400 to half and then by 4 a frame, the boy makes 2.7 pixels a frame; without it the button does nothing |
| the same fights on a moved ROM | 38 jobs with all weapons and shapes of the dog: the same picture in every frame (`tools/emu/jobcmp.py run tools/emu/joblists/weapons.jsonl`) |
