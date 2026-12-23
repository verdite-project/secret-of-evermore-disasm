"""make.py -- writes the job lists of this directory from the tables and scripts of the ROM and from the rules below.

    python tools/emu/joblists/make.py

story.jsonl   the input scripts, and a defeat, with the title and the loading of a saved game behind it
maps.jsonl    one job for each of the 127 maps: the game's own map change (script command $22) to a place where a script sends the player,
              with a weapon in the hand, then the input profile `visit`
foes.jsonl    each kind of object that can fight, monsters and bosses, put beside the boy on open ground, and a fight with it
bosses.jsonl  bosses on their own maps
weapons.jsonl each of the 13 weapons at its last level, and the dog in each of its six shapes, against a strong foe
spells.jsonl  each of the 35 formulas, chosen in the ring menu and aimed at a foe, and the 23 that scripts can cast, by a foe at both players
extra.jsonl   flights over the world map in each mode
saved.jsonl   inputs/menus.inp with the example save: for the original only
menu.jsonl    each icon of the ring menus with the screen behind it, each thing used, a shop, the screens that scripts open

The lists are tracked; docs/emulator-runs.md says how they are run.
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path[:0] = [os.path.join(ROOT, "tools"), os.path.join(ROOT, "tools", "game")]
import scripts                                                  # noqa: E402  (tools/game/scripts.py)

HERE = os.path.dirname(os.path.abspath(__file__))
CONTROL = "build/emu/states/control.mss"
LIFE = [["7E0A35", "E703"], ["7E4EB3", "E703"], ["7E0A7F", "E703"], ["7E4F61", "E703"]]      # 999 of 999, boy and dog, written every frame
POINTS = {0x15: (20, 20), 0x31: (20, 20), 0x53: (20, 20), 0x61: (20, 20)}                    # maps to which no script leads


EMPTY = 0x15                                                     # its record at 92:8019 is empty: the script it starts with is no script. The job ends before
ENTRY = {0x13: 1, 0x2B: 1, 0x39: 1, 0x4C: 1, 0x5D: 1, 0x63: 1, 0x64: 1}     # maps where another place than the first gives more frames of control


def warp(m, entries, k=0):
    e = sorted(entries.get(m, {}).items(), key=lambda t: (t[1][0] is None, t[0]))
    if not e:
        return {"warp": "%02X" % m, "at": list(POINTS[m])}
    (x, y), (kind, _) = e[k % len(e)]
    return {"warp": "%02X" % m, "at": [x, y], "kind": kind or 0}


def job(i, action, frames, require, **more):
    d = {"id": i, "state": CONTROL}
    if action:
        d.update(action=action, steady=12, lines=100)
    d.update({"frames": frames, "set": "forced" if action else "legit"}, **more)
    d["require"] = require
    return d


def armed(n):
    """The dog comes along, all weapons are there and number n is in the hand."""
    return {"flags": ["-048", "-049"], "weapon": 1 + n % 13}


FIELD = "build/emu/states/field.mss"
PEACEFUL = {70, 72, 87, 88, 98, 129}                             # cannot be hit
HARD = {57, 90, 96, 116, 141}                               # nobody hits them within the job
NO_FIGHT = {19, 106}                                             # no address of a record; on open ground the processor stops (BRK)
STRONG = 37                                                      # a foe with 6000 life


def field(i, action, frames, require, profile="fight", opt=None, seed=1, **more):
    """A job on open ground (EmuGame.recipes)."""
    j = job(i, action, frames, require, profile=profile, seed=seed, input_after=1, repoke=LIFE, **more)
    j["state"] = FIELD
    if more.get("pokes"):
        del j["repoke"]
    if opt:
        j["profile_opt"] = opt
    return j


def fighters():
    """Kinds with more than one point of life or an attack."""
    with open(os.path.join(ROOT, "baserom.sfc"), "rb") as f:
        rom = f.read()
    for k in range(2, 143):
        r = 0x0E0000 | rom[0x0EB55A + 2 * k] | rom[0x0EB55B + 2 * k] << 8
        if k not in NO_FIGHT and (rom[r + 0x0F] > 1 or rom[r + 0x10] or rom[r + 0x19] or rom[r + 0x1A]):
            yield k


def foe_jobs():
    for k in fighters():
        opt = {"hold": 80} if k % 3 == 0 else None
        yield field("foe_%03d" % k, {"weapon": 1 + k % 13, "spawn": [[k, 0, 64]]}, 600, [{"foe": k}] + [{"hurt": 1}] * (k not in PEACEFUL | HARD), opt=opt, seed=k)


# Bosses where they live: map, kind, place in the list of warp(), seed of the flags (field "mix"; None: the flags of the first control), profile
BOSSES = ((0x18, 20, 0, None, "fight"), (0x18, 132, 0, 2, "fight"), (0x3F, 53, 0, 25, "visit"), (0x2A, 54, 0, None, "fight"), (0x58, 59, 0, None, "fight"),
          (0x1D, 61, 0, None, "fight"), (0x6D, 62, 0, None, "fight"), (0x5E, 65, 0, None, "visit"), (0x20, 67, 0, None, "fight"), (0x37, 68, 0, None, "fight"),
          (0x19, 73, 0, None, "visit"), (0x77, 103, 0, None, "fight"), (0x44, 106, 0, 6, "fight"), (0x48, 123, 0, 22, "visit"), (0x45, 125, 0, None, "fight"),
          (0x2C, 56, 0, None, "fight"), (0x1F, 96, 0, None, "fight"), (0x4A, 92, 0, None, "fight"), (0x7E, 121, 0, None, "fight"), (0x47, 105, 0, None, "visit"))


def boss_jobs(entries):
    for m, k, place, mix, profile in BOSSES:
        yield job("boss_%02X_%03d" % (m, k), dict(armed(8), **warp(m, entries, place)), 1200, [{"map": "%02X" % m}, {"foe": k}], profile=profile,
                  seed=0 if mix is None else mix % 20, input_after=60, repoke=LIFE, **({} if mix is None else {"mix": mix}))


def weapon_jobs():
    for n in range(1, 14):
        for hold in (0, 150):
            yield field("weapon_%02d_%s" % (n, "charged" if hold else "quick"), {"weapon": n, "spawn": [[STRONG, 32, 48]]}, 600, [{"hurt": 1}],
                        opt={"hold": hold} if hold else None, seed=n)


def dog_jobs():
    """Word $2443: the shape the dog is to take; command $98: the player controls it."""
    for n in range(1, 7):
        for hold in (0, 150):
            yield field("dog_%d_%s" % (n, "charged" if hold else "quick"),
                        {"words": {"1EB": 2 * n}, "weapon": 1, "spawn": [[STRONG, 32, 48]], "code": "98D1"}, 600, [{"hurt": 1}],
                        opt={"hold": hold} if hold else None, seed=n)


def expression(v):
    return "84%02X%02X" % (v & 255, v >> 8)


SPECIAL = {21: 30, 28: 94}                                       # formulas that work on one kind of object only: a rock, a bridge
REVIVE = 29                                                      # for the dog without life


def spell_jobs():
    for n in range(35):
        d = {"formulas": [n], "poke": {"%04X" % (0x2F98 + 2 * n): n % 10}, "spawn": [[SPECIAL.get(n, STRONG), 0, 64]]}
        yield field("formula_%02d" % n, d, 500,
                    [{"menu": "formulas"}, {"exec": "D1:CCD8"}], "ring", {"ring": "formulas", "slot": 0, "then": "- B - - - B", "times": 2}, seed=n,
                    **({"pokes": [["7E4F61", "0000"]]} if n == REVIVE else {}))
        if n < 23:                                              # the tables of command $9E, C4:5F97 and C4:5FC5, have no more
            yield field("cast_%02d" % n, {"spawn": [[STRONG, 0, 64]], "cast": [[n, 100, "at"]]}, 400, [{"foe": STRONG}, {"exec": "CC:D0D0"}], seed=n)


MENU_KEYS = "- Down Right B - Up Left B - Down B Down Right Right B - Y - Y"


def menu_jobs():
    for name, slots in (("menus", 6), ("dog", 4)):
        for k in range(slots):
            yield field("menu_%s_%d" % (name, k), {"formulas": [0, 7, 14, 21, 28], "weapon": 3}, 700, [{"menu": name}], "ring",
                        {"ring": name, "slot": k, "then": MENU_KEYS, "gap": 20, "visit": True}, seed=k)
    for k in range(8):
        yield field("thing_%d" % k, {"words": {"%X" % (0xBD + i): 0x0909 for i in range(0, 8, 2)}}, 500,
                    [{"menu": "things"}] + ([{"exec": "CE:8CA7"}] if k < 7 else [{"menu": "beads"}]), "ring", {"ring": "things", "slot": k, "then": "- B - B -"}, seed=k)
    for k in (0, 6, 12):
        yield field("take_weapon_%d" % k, {"weapon": 1}, 400, [{"menu": "weapons"}], "ring", {"ring": "weapons", "slot": k}, seed=k)
    money = "84" + expression(0) + expression(900)
    for name, goods in (("things", (0, 1, 2, 3, 5)), ("armour", (8, 20, 32, 44))):
        code = "88" + "".join("89" + expression(i) + expression(10 + i) for i in goods)
        yield field("shop_" + name, {"code": code + money + "8AD0"}, 500, [{"menu": "shop"}], "ring", {"ring": "shop", "slot": 1, "then": "- B - Right B - B - Y"})
        yield field("sell_" + name, {"words": {"%X" % (0xBD + i): 0x0101 for i in range(0, 48, 2)}, "code": code + money + "18390150DB"}, 500,
                    [{"menu": "shop"}], "ring", {"ring": "shop", "slot": 1, "then": "- B - Right B - B - Y"})
    for i, code, keys, need in (("alchemy", "63", "- - - B Down B Right B Down B Y Y Start - B", {"exec": "CD:B7D6"}),
                                ("name_boy", "7F0000", "- - Right B Down B Left B Y Up B Start B Start", {"player": True}),
                                ("name_dog", "7F0300", "- - Right B Down B Left B Y Up B Start B Start", {"player": True}),
                                ("save", "8CF402", "- - Down Down B - - - B - - -", {"exec": "CD:B1D2"})):
        yield field("screen_" + i, {"formulas": [3, 4], "code": code}, 700, [need], "keys", {"keys": keys, "gap": 25, "visit": True}, seed=3)


# as the scripts of the game call it: mode (1 take-off, 2 trip, 4 and 5 parts of one, 20-23 by a list of steps; 11 needs the objects of the credits), start and end in 8 pixels, angle;
# 0, steered by the pad, follows a take-off
FLIGHTS = ((0, 54, 13, 0, 0, 0), (1, 0, 0, 0, 0, 192), (2, 54, 13, 67, 24, 128), (4, 0, 0, 52, 28, 64), (5, 0, 0, 0, 0, 192),
           *((n, 0, 0, 0, 0, 0) for n in (20, 21, 22, 23)))
FLIGHT_KEYS = "- B - Left B Right - Y - Up - X - Down - A - L - R"


def extra_jobs():
    """Command $99: a flight over the world map."""
    for f in FLIGHTS:
        code = "99" + "".join(expression(v) for v in f)
        yield field("flight_%02d" % f[0], {"code": code, "warp": "1B", "at": [59, 25], "kind": 2}, 1500, [{"exec": "C0:BC00"}],
                    "keys", {"keys": FLIGHT_KEYS, "gap": 40}, seed=f[0])


def saved_jobs():
    """With the save that `python tools/game/saveslot.py example build/example.srm` makes; it holds addresses of the original."""
    frames = 0
    with open(os.path.join(ROOT, "inputs", "menus.inp"), encoding="utf-8") as f:
        for t in (line.split("#")[0].split() for line in f):
            frames += int(t[1]) if t and t[0] in ("wait", "random") else int(t[2]) + int(t[3]) if t else 0
    yield {"id": "saved_menus", "sram": "build/example.srm", "inputs": "inputs/menus.inp", "frames": frames, "set": "forced",
           "require": [{"exec": "CC:BF01"}, {"exec": "CD:9792"}, {"exec": "CD:BF71"}]}


def story_jobs():
    for name, frames, more in (("start", 13544, {"require": [{"player": True}]}), ("hut", 20817, {"require": [{"map": "51"}, {"exec": "CD:B1D2"}], "state": CONTROL})):
        yield dict({"id": "story_" + name, "inputs": "inputs/%s.inp" % name, "frames": frames, "set": "legit"}, **more)
    # both fall; from the title the game is loaded that this very ROM has saved: it holds addresses. The reset clears the work RAM `steady` needs
    d = job("story_defeat", {"poke": {"4EB3": 1, "4F61": 1}, "spawn": [[100, 0, -32], [85, 24, 24], [60, -24, 16]]}, 3300,
            [{"map": "1B"}, {"exec": "CD:B4FA"}], profile="again")
    del d["steady"], d["lines"]
    yield dict(d, state="build/emu/states/saved.mss")


# with the seed that is their number nobody hits in time, or the boss does not come out
SEEDS = {"boss_18_020": 200, "weapon_07_charged": 200, "weapon_09_charged": 200, "dog_3_quick": 200, "dog_5_quick": 200, "foe_042": 200, "foe_054": 200, "foe_066": 200, "foe_073": 200, "foe_074": 5, "foe_102": 5, "foe_099": 5, "foe_115": 5, "foe_121": 5, "foe_139": 5, "weapon_10_charged": 5, "foe_117": 200, "foe_130": 200, "foe_138": 200}


# here a pass of the main loop still takes a frame more or less by a few cycles
SLOW = {"map_37", "map_46", "map_4B", "map_50", "map_52", "map_53", "map_59", "map_67", "map_6A", "map_70", "sell_armour", "cast_19"}


def write(name, jobs):
    jobs = [dict(j, seed=SEEDS[j["id"]]) if j["id"] in SEEDS else j for j in jobs]
    jobs = [dict(j, lines=400) if j["id"] in SLOW else j for j in jobs]
    jobs = [dict(j, require=[*j["require"], {"runs": True}]) if j["id"] != "map_%02X" % EMPTY else j for j in jobs]
    with open(os.path.join(HERE, name), "w", encoding="utf-8", newline="\n") as f:
        for j in jobs:
            f.write(json.dumps(j) + "\n")
    print("%-14s %4d jobs %7d frames" % (name, len(jobs), sum(j["frames"] for j in jobs)))


def main():
    s = scripts.Scripts()
    entries = s.entries()
    write("story.jsonl", story_jobs())
    write("foes.jsonl", foe_jobs())
    write("bosses.jsonl", boss_jobs(entries))
    write("weapons.jsonl", list(weapon_jobs()) + list(dog_jobs()))
    write("spells.jsonl", spell_jobs())
    write("menu.jsonl", menu_jobs())
    write("extra.jsonl", extra_jobs())
    write("saved.jsonl", saved_jobs())
    write("maps.jsonl", [job("map_%02X" % m, dict(armed(m), **warp(m, entries, ENTRY.get(m, 0))), *((900, [{"map": "%02X" % m}]) if m != EMPTY else (100, [{"ram": [["7E0ADB", "FF", "%02X" % m]]}])),
                             profile="visit", seed=m, input_after=60, repoke=LIFE) for m in range(scripts.MAPS)])


if __name__ == "__main__":
    main()
