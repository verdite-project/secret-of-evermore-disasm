"""Secret of Evermore for the emulator tools (docs/emulator-runs.md; game.toml [plugins] emulator).

**How an action is started** -- by the game's own script machine. Once a frame 8C:CFFD runs every script in the list of words at
$2F28 (end: 0; $86: its length in bytes). A script is a record of $4F bytes in $28FC-$2F27: address of the next command (3 bytes), +$03
state (0 free, 2 runs), +$05 what it waits for. At the first frame end where the player is in control (`ready`) a small script
is written to $7E:1700, which no code uses, and a free record is put at the end of the list, as 8C:CF18 and 8C:CE86 do it.
The game runs it with its own scripts in the next frame. It is made of the game's script commands only, so it is
the same on a moved ROM:

    {"warp": "25", "at": [15, 27], "kind": 3}      command $22: map number (hexadecimal) with the place (8 pixels a unit) where the
                                     boy and the dog stand. kind: the word at $238F before it (how they come in; default 0)
    {"flags": ["048", "-049"]}       command $0C for each: set a story flag, bit n of $2258-... (with - : clear it)
    {"bytes": {"BD": 4}, "words": {"107": 2}}      commands $14, $18: the byte or word at $2258 + key
    {"weapon": 5}                    this weapon (1-13) is taken in the hand, all of them are there, each at its last level, the bite of the dog too
    {"spawn": [[44, 0, -64]]}        command $A2 for each: an object of this kind (0-142) that many pixels right of and below the one
                                     the player controls
    {"cast": [[5, 200, "at"]]}       command $9E for each: a formula by its number (0-22), with a strength, by the object made last ("at": aimed at
                                     both players) or by the boy ("by": aimed at the object made last)
    {"items": {"800": 1}}            the game's script for things found (call $3A) with its number at $2391: item, ingredient, armour
    {"poke": {"4EB3": 200}}          command $7A: a word of work RAM
    {"formulas": [0, 5]}             these alchemy formulas (0-34, at most 9) are the ones carried, 99 of every ingredient, all formulas known
    {"fade": 1}                      the picture goes dark first, as at a door
    {"call": ["36"]}                 command $A3 for each: script n of the table of 201 common scripts
    {"script": ["AB4"]}              command $A4 for each: script of the table at 92:8294, by its byte offset
    {"code": "..."}                  any commands (hexadecimal; the end is added)

They can stand together and are done in the order of KINDS; the warp comes last.

**Job field** `"mix": SEED`: with the action each story flag ($2258-$2357 without the places in KEEP) is set by a chance of
three in eight. No state that a player can reach; for `forced` jobs.

**Job field** `"lines": N`: the emulator adds N lines without a picture to every frame, behind the start of the NMI, so that it ends in time.

**Job field** `"steady": N`: what is left of a frame the game spends on the ways of its actors (8F:9821): one step for one of six places after
the other until the next frame begins, so a program of another speed gets other ways and soon other random numbers. With this field
a pass of the main loop gets N steps, and random numbers, frame counter and the cells LEFT_OVER get fixed values when the action starts and each time a picture comes
back: two ROMs that do the same then do it in the same frames. A few bytes at 8F:9821 are changed in the emulator for it, and a program at 7E:1B00
counts. The jobs without an action play the game as it is.

**Input profiles** `visit` (reactive: it reads and writes work RAM) and `ring` (reactive: it reads work RAM and presses
buttons, for the ring menus) and `fight` (the same, against the nearest foe), `keys` (a list of buttons): see profile_visit, profile_ring, profile_fight, profile_keys.

**Requirements** beside the generic ones:

    {"map": "25"}                    the map is there with the picture on
    {"player": true}                 the player was in control for one frame after the action ("25": on this map)
    {"moved": 16}                    the one the player controls came that many pixels away from where it was
    {"flag": "048"}                  the story flag is set
    {"foe": 44}                      an object of this kind (0-142) with life is there, with the picture on
    {"hurt": 1}                      foes lost that much life, together
    {"runs": true}                   the processor did not come to the STP at 00:885F, where a BRK ends: two ROMs that have stopped are the same, too
    {"menu": "weapons"}              the ring menu with this list (a name of RINGS) is open
"""
import json
import os
import random
import sys
import types

from snesdis.emu.game import EmuGame, Requirement

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import scripts                        # noqa: E402  (tools/game/scripts.py: areas of a map and what their scripts do)

W = 0x7E0000
PROGRAM, PROGRAM_MAX = 0x1700, 0x400
MAPS = 127
MAP = 0x0ADB
BRIGHT = 0x0106                       # as in INIDISP: $80 = blank
RUNNING = 0x1436                      # not 0 while the script machine runs
DEFEAT = 0x143C                       # not 0 when the boy has fallen
CONTROLLED = 0x0F42                   # the actor that follows the pad: BOY or DOG
BOY, DOG = 0x4E89, 0x4F37             # actors, $AE bytes: +$10 flags ($20: a script has it), +$1A x, +$1C y, +$2A life
SCRIPTS, RECORD, LIST = 0x28FC, 0x4F, 0x2F28
LIST_LENGTH = 0x86
FLAGS = 0x2258
FLAG_BYTES = 0xA0                     # bytes the scripts use for flags only, from FLAGS on
KEEP = set(range(0x90, 0x98))
WEAPON_FLAG = 0x411                   # flags of the 13 weapons
TAKE_WEAPON = 0x2441                  # a script writes twice the number of a weapon here, 8F:9273 puts it in the hand
DISARMED = 0x23BF                     # not 0 while the weapons have been taken away
WEAPON_LEVEL, BITE_LEVEL, LEVEL = 0x0AE0, 0x0B08, 3
FORMULAS, CARRIED, CARRY = 35, 9, 0x0AD2      # the formulas carried: a byte each, twice the number, bit 7: none
INGREDIENTS, STOCK = 22, 0x22FF       # how many there are of each, a byte
MENU = 0x143A                         # not 0 while a ring menu or a screen opened from it is there: the actor it belongs to
IDLE, IDLE_STEP, IDLE_END = 0xCF9821, 0xCF9828, 0xCF9861     # the loop that fills the rest of a frame
COUNTER = 0x1B00                      # the program of `steady`
RANDOM, FRAMES = 0x0133, 0x0B19       # 8 bytes; 4 bytes
SLOTS = ((0x95A5, 0x96A5, 0x9727, 128), (0xAA58, 0xAB18, 0xAB7A, 96))      # pictures in the slots for sprites, links back and on, slots
EDGES = 0x08FA, 0x09FA                # rows and columns of the map on their way to VRAM; a map that is lower or narrower fills them in part
TILES = (0x4FE6, 0x5018, 0x504A)      # set to their start at 90:A0F8, then they count in the dark
PATHS = 0x3BC9                        # 6 places of $59 bytes for the search for ways; the word at +$4B: the actor that has it
LEFT_OVER = ((0x0EBC, 0x3DE5), (0x0FD0, 0), (0x3BC3, 0), (0x3BC5, 0),     # words that no map change resets: whose turn it is (8F:DCA8,
             (0x107C, 0), (0x1464, 0x600), (0x0EBE, 0x5DC3), (0x0F36, 0), (0x0E96, 0x200), (0x0E98, 60))
# (in this order: 8F:DCA8, 90:A6F2, 8F:9828 twice, passes counted at 8F:DC5F, wait drawn at 8F:B28D, 8F:DDC1, 8F:AFD0, height and wait drawn at 8F:DC34)
KIND = 0x137
THING, COUNT, AGAIN = 0x139, 0x13D, 0x209


def word(w, a):
    return w[a] | w[a + 1] << 8


def le(v):
    return bytes((v & 0xFF, v >> 8 & 0xFF))


def number(v):
    """An expression that is a constant: $84 and a word (bit 7: the last part of the expression)."""
    return b"\x84" + le(v)


KINDS = ("flags", "bytes", "words", "poke", "weapon", "formulas", "items", "call", "script", "spawn", "cast", "code", "fade", "warp")
WEAPONS = 13


def beside(field, d):
    """An expression: this word of the object the player controls, and d."""
    return b"\x52\x29" + b"\x04" + le(field) + b"\x1A\x55\x29\x04" + le(d) + b"\x9A"


def program(action):
    if set(action) - set(KINDS) - {"at", "kind"} or not set(action) & set(KINDS):
        raise ValueError("unknown action %r" % (action,))
    b = b""
    for f in action.get("flags", ()):
        n = int(f.lstrip("-"), 16)
        if not 0 <= n < 0x1000:
            raise ValueError("flag %s" % f)
        b += b"\x0C" + le(n) + (b"\xB0" if f.startswith("-") else b"\xB1")
    for k, v in action.get("bytes", {}).items():
        b += b"\x14" + le(int(k, 16)) + number(v)
    for k, v in action.get("words", {}).items():
        b += b"\x18" + le(int(k, 16)) + number(v)
    for k, v in action.get("poke", {}).items():
        b += b"\x7A" + number(int(k, 16)) + number(v)
    if "weapon" in action:
        n = action["weapon"]
        if not 1 <= n <= WEAPONS:
            raise ValueError("weapon %r" % (n,))
        for i in range(WEAPONS):
            b += b"\x0C" + le(WEAPON_FLAG + i) + b"\xB1" + b"\x7A" + number(WEAPON_LEVEL + 2 * i) + number(LEVEL)
        b += b"\x7B" + number(BITE_LEVEL) + number(LEVEL) + b"\x14" + le(DISARMED - FLAGS) + b"\xB0" + b"\x7A" + number(TAKE_WEAPON) + number(2 * n) + b"\xA7\x04"      # done by the game in one of the next frames; a map change forgets it
    if "formulas" in action:
        carried = action["formulas"]
        if len(carried) > CARRIED or not all(0 <= n < FORMULAS for n in carried):
            raise ValueError("formulas %r" % (carried,))
        for i in range(CARRIED):
            b += b"\x7B" + number(CARRY + i) + number(2 * carried[i] if i < len(carried) else 0xFF)
        for i in range(FORMULAS):
            b += b"\x0C" + le(i) + b"\xB1"
        for i in range(INGREDIENTS):
            b += b"\x7B" + number(STOCK + i) + number(99)
    for k, v in action.get("items", {}).items():
        for _ in range(v):
            b += b"\x18" + le(THING) + number(int(k, 16)) + b"\x17" + le(COUNT) + b"\x00\x00\x18" + le(AGAIN) + b"\xB0\xA3\x3A"
    for n in action.get("call", ()):
        b += b"\xA3" + bytes((int(n, 16),))
    for n in action.get("script", ()):
        b += b"\xA4" + le(int(n, 16))
    for kind, dx, dy in action.get("spawn", ()):
        b += b"\xA2" + le(2 * kind) + le(0) + beside(0x1A, dx) + beside(0x1C, dy)
    for n, power, way in action.get("cast", ()):
        made = b"\xAD"                                              # value lastSpawned
        by, at = {"at": (made, b"\xD0\xD1"), "by": (b"\xD0", made)}[way]
        b += b"\x9E" + by + number(2 * n) + number(power) + at + number(0)
    b += bytes.fromhex(action.get("code", ""))
    if action.get("fade"):
        b += b"\x27\xA7\x10"
    if "warp" in action:
        n = int(action["warp"], 16)
        if not 0 <= n < MAPS:
            raise ValueError("no map %s" % action["warp"])
        x, y = action["at"]
        b += b"\x18" + le(KIND) + number(int(action.get("kind", 0))) + bytes((0x22, x, y)) + le(n)
    b += b"\x00"
    if len(b) > PROGRAM_MAX:
        raise ValueError("the action takes %d bytes, more than %d" % (len(b), PROGRAM_MAX))
    return b


# ---- what there is on a map
ACTORS = 0x3DDF                       # the first of the list of actors; +$5E the next
FACING = ((0, 0, 16), (8, 0, -16), (4, -16, 0), (12, 16, 0))      # +$22: up, down, right, left; and where to stand for it


def actors(w):
    """(record, x, y, layer) of every actor but boy and dog whose script starts at a press of B (+$68: $40)."""
    a, out, seen = word(w, ACTORS), [], set()
    while 0x3DE5 <= a < 0x4FE5 and a not in seen:
        seen.add(a)
        if a not in (BOY, DOG) and w[a + 0x68] & 0x40 and word(w, a + 0x66) != 0xFFFF:
            out.append((a, word(w, a + 0x1A), word(w, a + 0x1C), word(w, a + 0x18)))
        a = word(w, a + 0x5E)
    return out


_scripts = None
_areas = {}


def areas(m):
    """[(kind, x1, y1, x2, y2)] in pixels: the areas of a map with a script that sends the player to no other map."""
    global _scripts
    if m not in _areas:
        _scripts = _scripts or scripts.Scripts()
        s, x0, y0 = _scripts, *_scripts.rom[_scripts.data(m):_scripts.data(m) + 2]
        out = []
        for kind, y1, x1, y2, x2, n in s.areas(m):
            goes = any(c[0] == 0x22 for c in s.walk([s.long(0x128000 + s.by_offset + n)]).values())
            out.append(("X" if goes else kind, 16 * (x1 - x0), 16 * (y1 - y0), 16 * (x2 - x0), 16 * (y2 - y0)))
        _areas[m] = out
    return _areas[m]


def profile_visit(rng, ctx, opt):
    """Goes to one actor and area after the other -- the position of the one the player controls is written -- looks at it and
    presses B; goes through texts; walks and presses buttons when all have been seen. For `forced` jobs only.
    opt["exits"]: true: at the end also into the areas that lead to another map."""
    from snesdis.emu.explore import profile_buttons
    from snesdis.emu.inputs import BIT, _hold, _press
    seen, walk = opt.get("memory", {}).setdefault("seen", set()), profile_buttons(rng, ctx, opt)
    while True:
        w = ctx.m.wram()
        if word(w, MENU):
            yield from _press(BIT[rng.choice(("Y", "Y", "B", "Right", "Left", "Up", "Down"))], 3, 9)
            continue
        if not GAME.ready(w):
            yield from _press(BIT["B" if rng.random() < 0.85 else rng.choice(("Down", "Up", "A", "Y"))], 3, 5)
            continue
        m, p = word(w, MAP), word(w, CONTROLLED)
        todo = [(("a", m, a), x, y, z) for a, x, y, z in actors(w)]
        zones = areas(m)
        todo += [(("z", m, i), (x1 + x2) // 2, (y1 + y2) // 2, None) for i, (k, x1, y1, x2, y2) in enumerate(zones) if k == "B"]
        todo += [(("z", m, i), (x1 + x2) // 2, (y1 + y2) // 2, "S") for i, (k, x1, y1, x2, y2) in enumerate(zones) if k == "S"]
        if opt.get("exits"):
            todo += [(("z", m, i), (x1 + x2) // 2, (y1 + y2) // 2, "S") for i, (k, x1, y1, x2, y2) in enumerate(zones) if k == "X"]
        todo = [t for t in todo if t[0] not in seen]
        if not todo:
            for _ in range(rng.randint(60, 120)):
                yield next(walk)
            continue
        key, x, y, z = todo[0]
        seen.add(key)
        look, dx, dy = FACING[rng.choice((0, 0, 0, 1, 2, 3))] if z != "S" else (0, 0, 8)

        def put(a, v):
            for i, b in enumerate(le(v)):
                ctx.m.write(W + a + i, b)
        put(p + 0x1A, x + dx & 0xFFFF)
        put(p + 0x1C, y + dy & 0xFFFF)
        put(p + 0x22, look)
        if z not in (None, "S"):
            put(p + 0x18, z)
        yield from _hold(0, 2)
        if z == "S":
            yield from _hold(BIT["Up"], 8)
        else:
            for _ in range(rng.randint(1, 3)):
                yield from _press(BIT["B"], 4, 12)


RING = 0x0095                         # list of the ring that is shown: +0 length, +2 place in front, +4 a word for each icon
RINGS = {"menus": 0x0810, "formulas": 0x07EC, "weapons": 0x07A4, "things": 0x07C8, "dog": 0x0834, "shop": 0x0BA1, "beads": 0x0CD9}


def profile_ring(rng, ctx, opt):
    """Opens a ring menu and chooses, with the pad only; work RAM is read to see which icon is in front.
    opt["ring"]: a name of RINGS; opt["slot"]: the place of the icon in its list; opt["times"] (1): how often;
    opt["then"]: the buttons pressed after it, one after the other, with opt["gap"] (16) frames between ("B B Down"; "-": none pressed); then profile
    `visit` when opt["visit"] is set, else presses of B and pauses."""
    from snesdis.emu.inputs import BIT, _hold, _press, parse_buttons
    name, slot = opt["ring"], int(opt.get("slot", 0))
    for _ in range(int(opt.get("times", 1))):
        while name == "shop" and not word(ctx.m.wram(), MENU):          # a script opens it
            yield 0
        while not GAME.ready(ctx.m.wram()) and not word(ctx.m.wram(), MENU):
            yield from _press(BIT["B"], 3, 21)
        while not word(ctx.m.wram(), MENU):
            yield from _press(BIT["X" if name == "dog" else "Y"], 3, 24)
        for _ in range(12):
            if word(ctx.m.wram(), RING) == RINGS[name]:
                break
            yield from _press(BIT["Down"], 3, 24)
        for _ in range(24):
            if word(ctx.m.wram(), RINGS[name] + 2) == slot:
                break
            yield from _press(BIT["Right"], 3, 14)
        yield from _press(BIT["B"], 3, int(opt.get("gap", 16)))
        for k in opt.get("then", "").split():
            yield from _press(parse_buttons(k), 3, int(opt.get("gap", 16)))
    if opt.get("visit"):
        yield from profile_visit(rng, ctx, {})
    while True:
        yield from _hold(0, rng.randint(20, 90))
        yield from _press(BIT["B"], 3, 5)


def profile_keys(rng, ctx, opt):
    """The buttons of opt["keys"] one after the other, opt["gap"] (16) frames between ("B B Down"; "-": none pressed), then `visit` when
    opt["visit"] is set, else nothing."""
    from snesdis.emu.inputs import _press, parse_buttons
    for k in opt["keys"].split():
        yield from _press(parse_buttons(k), 3, int(opt.get("gap", 16)))
    if opt.get("visit"):
        yield from profile_visit(rng, ctx, {})
    while True:
        yield 0


def profile_again(rng, ctx, opt):
    """After a defeat: B until the title is there (map 61), then the game saved in place 1 is loaded as inputs/load.inp does it."""
    from snesdis.emu.inputs import _press, parse_buttons
    while ctx.m.wram()[MAP] != 0x61:
        yield from _press(parse_buttons("B"), 3, 60)
    for _ in range(700):
        yield 0
    for k in ("Start", "Start", "B", "B"):
        yield from _press(parse_buttons(k), 5, 200)
    while True:
        yield 0


def restarted(inner):
    """The profile begins anew, with fresh numbers of its own, each time a picture comes back: so its buttons do not depend on the length of a loading."""
    def profile(rng, ctx, opt):
        base, n, memory = rng.randrange(1 << 30), 0, {}
        while True:
            while not GAME.lit(ctx.m.wram()):
                yield 0
            rng.seed(base + n)
            n += 1
            g = inner(rng, ctx, dict(opt, memory=memory))
            while GAME.lit(ctx.m.wram()):
                yield next(g)
    profile.__doc__ = inner.__doc__
    return profile


STOP = 0xC0885F                       # STP, behind the BRK handler
KIND_TABLE = 0xCEB55A                 # addresses of the kinds' records in bank 8E, by number


def foes(w):
    """(record, x, y, life, kind record) of every actor that can be hit, but boy and dog."""
    a, out, seen = word(w, ACTORS), [], set()
    while 0x3DE5 <= a < 0x4FE5 and a not in seen:
        seen.add(a)
        if a not in (BOY, DOG) and 0 < word(w, a + 0x2A) < 0x8000 and not w[a + 0x68] & 0x40:
            out.append((a, word(w, a + 0x1A), word(w, a + 0x1C), word(w, a + 0x2A), word(w, a + 0x60)))
        a = word(w, a + 0x5E)
    return out


def signed(v):
    return v - 0x10000 if v & 0x8000 else v


def profile_fight(rng, ctx, opt):
    """Goes to the nearest foe and strikes, with the pad only; work RAM is read to see where it is. opt["hold"]: B is held so many
    frames after each blow (the weapon loads up); opt["reach"] (26): pixels; from there on it strikes. Without a foe: walks and presses buttons."""
    from snesdis.emu.explore import profile_buttons
    from snesdis.emu.inputs import BIT, _hold, _press
    walk, reach, last, still = profile_buttons(rng, ctx, opt), int(opt.get("reach", 26)), None, 0

    def way(dx, dy, t=2):
        return (BIT["Right"] if dx > t else BIT["Left"] if dx < -t else 0) | (BIT["Down"] if dy > t else BIT["Up"] if dy < -t else 0)
    while True:
        w = ctx.m.wram()
        if not GAME.ready(w):
            yield from _press(BIT["Y" if word(w, MENU) else "B"], 3, 9)
            continue
        p = word(w, CONTROLLED)
        x, y = signed(word(w, p + 0x1A)), signed(word(w, p + 0x1C))
        near = [(abs(signed(t[1]) - x) + abs(signed(t[2]) - y), signed(t[1]) - x, signed(t[2]) - y) for t in foes(w)]
        near = [t for t in near if t[0] < 300]
        if not near:
            yield next(walk)
            continue
        _, dx, dy = min(near)
        if max(abs(dx), abs(dy)) <= reach and min(abs(dx), abs(dy)) < 14:
            look = way(dx, 0) if abs(dx) > abs(dy) else way(0, dy)
            yield from _hold(look, 2)
            yield from _hold(look | BIT["B"], 3)
            if opt.get("hold"):
                yield from _hold(BIT["B"], int(opt["hold"]))
                yield from _hold(0, 3)
                yield from _hold(look | BIT["B"], 3)
            yield from _hold(0, rng.randint(4, 14))
        else:
            still = still + 1 if (x, y) == last else 0
            last = (x, y)
            if still > 6:                              # something stands in the way
                yield from _hold(BIT[rng.choice(("Up", "Down", "Left", "Right"))], rng.randint(6, 24))
            yield from _hold(way(dx if abs(dx) > 5 else 0, dy if abs(dy) > 5 else 0), 2)


class InMap(Requirement):
    def prepare(self, v, rom, image):
        return {"map": int(v, 16)}

    def frame(self, it, w):
        return word(w, MAP) == it["map"] and GAME.lit(w)


class PlayerFree(Requirement):
    def prepare(self, v, rom, image):
        return {"map": None if v is True else int(v, 16)}

    def frame(self, it, w):
        return GAME.ready(w) and it["map"] in (None, word(w, MAP))


class Moved(Requirement):
    def prepare(self, v, rom, image):
        return {"by": int(v), "at": None}

    def frame(self, it, w):
        if not GAME.ready(w):
            return False
        p = word(w, CONTROLLED)
        now = (word(w, MAP), p, word(w, p + 0x1A), word(w, p + 0x1C))
        if it["at"] is None or it["at"][:2] != now[:2]:
            it["at"] = now
        return abs(now[2] - it["at"][2]) + abs(now[3] - it["at"][3]) >= it["by"]


class FlagSet(Requirement):
    def prepare(self, v, rom, image):
        return {"flag": int(v, 16)}

    def frame(self, it, w):
        return bool(w[FLAGS + (it["flag"] >> 3)] >> (it["flag"] & 7) & 1)


class FoeThere(Requirement):
    def prepare(self, v, rom, image):
        at = image(KIND_TABLE) + 2 * v
        return {"record": rom[at] | rom[at + 1] << 8}

    def frame(self, it, w):
        return GAME.lit(w) and any(t[4] == it["record"] for t in foes(w))


class Runs(Requirement):
    def prepare(self, v, rom, image):
        return {"stop": image(STOP)}

    def finish(self, it, cdl):
        return not cdl[it["stop"]] & 1


class FoeHurt(Requirement):
    def prepare(self, v, rom, image):
        return {"left": int(v), "life": {}, "map": None}

    def frame(self, it, w):
        now = {t[0]: (t[4], t[3]) for t in foes(w)}
        if it["map"] != word(w, MAP) or not GAME.lit(w):
            it["life"], it["map"] = {}, word(w, MAP)
        for a, (kind, life) in it["life"].items():
            was = life - now[a][1] if a in now and now[a][0] == kind else life if a not in now else 0
            it["left"] -= max(0, was)
        it["life"] = now
        return it["left"] <= 0


class MenuOpen(Requirement):
    def prepare(self, v, rom, image):
        return {"list": RINGS[v]}

    def frame(self, it, w):
        return word(w, MENU) and word(w, RING) == it["list"]


class Evermore(EmuGame):
    requirements = {"map": InMap(), "player": PlayerFree(), "moved": Moved(), "flag": FlagSet(), "foe": FoeThere(), "hurt": FoeHurt(), "runs": Runs(),
                    "menu": MenuOpen()}
    boot = (("inputs/start.inp", ("control",)),)
    recipes = (("field", "control", ('do:{"flags": ["-048", "-049"], "weapon": 2, "warp": "1B", "at": [59, 25], "kind": 2, "steady": 12}', "frames:60")),
               ("saved", "field", ('do:{"code": "8CF402"}', "sram:build/emu/states/saved.srm")))
    confirm = ("B",)
    profiles = {"visit": restarted(profile_visit), "ring": profile_ring, "fight": restarted(profile_fight), "keys": profile_keys,
                "again": profile_again}
    reactive = ("visit", "ring", "fight", "keys", "again")
    sources = ("tools/game/scripts.py",)
    job_fields = ("mix", "steady", "lines")
    moved = None                      # shift map of the ROM that runs
    patched = False
    recipe = None                     # a step of mkstate.py

    def use_rom(self, rom_path, shift_map):
        self.moved, self.patched = shift_map, False

    def steady(self, m, steps):
        """Puts the counted loop in, or takes it out (steps None)."""
        from snesdis.emu import mesen
        if steps is None and not self.patched:
            return
        at = {a: self.moved.image(a) if self.moved else a & 0x3FFFFF for a in (IDLE, IDLE_STEP, IDLE_END)}

        def jump(a):
            return b"\x5C" + le(at[a]) + bytes((0x80 | at[a] >> 16,))
        for i, b in enumerate(b"\xAD\x00\x01\xC3" if steps is None else b"\x5C" + le(COUNTER) + b"\x7E"):
            m.write(at[IDLE] + i, b, mesen.MEM_PRGROM)
        self.patched = steps is not None
        if self.patched:
            frame, count, again = le(COUNTER + 0x82), le(COUNTER + 0x80), le(COUNTER + 0x84)
            code = (b"\xA3\x01\xCD" + frame + b"\xF0\x06\x8D" + frame + b"\x9C" + count          # lda 1,s: the frame the pass was in; another pass: count = 0
                    + b"\xEE" + count + b"\xAD" + count + b"\xC9" + le(steps + 1) + b"\xB0\x04" + jump(IDLE_STEP)
                    + b"\xAD\x00\x01\xC3\x01\xF0\xF9"                          # wait for the next frame
                    + b"\xAD" + again + b"\xF0\x09\x9C\x00\x01\x9C\x02\x01\x9C" + again + jump(IDLE_END))      # asked for by `equal`: the NMI counts from 0
            for i, b in enumerate(code):
                m.write(W + COUNTER + i, b)

    def lines(self, m, n):
        """The emulator adds n lines without a picture to every frame, behind the start of the NMI."""
        dll, made = m.dll, []
        m.dll = types.SimpleNamespace(SetSnesConfig=made.append)
        try:
            m.set_port2(m.port2)
        finally:
            m.dll = dll
        made[0].PpuExtraScanlinesAfterNmi = n
        dll.SetSnesConfig(made[0])

    def lit(self, w):
        return bool(w[BRIGHT] & 0x0F) and not w[BRIGHT] & 0x80

    def ready(self, w):
        p = word(w, CONTROLLED)
        return self.lit(w) and w[BRIGHT] == 0x0F and not word(w, RUNNING) and not word(w, DEFEAT) and not word(w, MENU) and p in (BOY, DOG) and not w[p + 0x10] & 0x20

    def room(self, w):
        return word(w, MAP)

    def compile_action(self, action):
        return program(action)

    def start(self, m, code):
        def put(a, b):
            for i, v in enumerate(b):
                m.write(W + a + i, v)
        w = m.wram()
        rec = SCRIPTS
        while w[rec + 3] or w[rec + 4]:
            rec += RECORD
            if rec >= LIST:
                raise RuntimeError("no free script record")
        n = word(w, LIST_LENGTH)
        put(PROGRAM, code)
        put(rec, le(PROGRAM) + b"\x7E" + le(2) + bytes(RECORD - 5))
        put(LIST + n, le(rec) + le(0))
        put(LIST_LENGTH, le(n + 2))
        if self.recipe and self.recipe[1] is not None:
            self.recipe[0] = m
            self.steady(m, self.recipe[1])

    def step_action(self, kind, arg):
        """mkstate.py steps: do:ACTION, an action as in a job (JSON); with "steady": N in it the state is made as jobs with that field run."""
        if kind != "do":
            return None
        act = json.loads(arg)
        self.recipe = [None, act.pop("steady", None), self.new_run(act), 0]      # emulator, steps, what equal() remembers, frame of the action
        return act

    def settled(self, w):
        m, steps, st, rel = self.recipe or (None,) * 4
        if m and steps is not None:
            self.equal(m, st, w, rel, 1)
            self.recipe[3] += 1
        return super().settled(w)

    def equal(self, m, st, w, rel, seed):
        """What an earlier map left gets fixed values: in the frames 0 and 1 of the action, in the dark, and when the picture comes back."""
        from snesdis.emu import mesen
        lit = self.lit(w)
        if rel == 0 or w[BRIGHT] & 0x80:
            for k in range(PATHS, PATHS + 6 * 0x59, 0x59):              # points of old ways, and a counter that nothing resets
                for i in (*range(2, 0x36), *range(0x3A, 0x46), 0x47, 0x48, 0x4D, 0x4E):
                    m.write(W + k + i, 0)
                for i, v in ((0x33, 0xFFFF), (0x36, k - PATHS + 3), (0x38, k - PATHS)):         # an empty way, as 8F:9937 makes it
                    for n, b in enumerate(le(v)):
                        m.write(W + k + i + n, b)
        if w[BRIGHT] & 0x80 and not st["blank"]:
            for i in range(*EDGES):
                m.write(W + i, 0)
            for i in range(0xA000, 0x10000):                            # pictures of the figures and of the slots
                m.write(i, 0, mesen.MEM_VRAM)
            for pictures, before, after, n in SLOTS:                    # no picture is loaded, all slots are free, in order
                for i in range(2 * n):
                    m.write(W + pictures + i, 0xFF)
                for i, (b, a) in enumerate(zip((n, *range(n), n + 1), (*range(1, n + 1), 0, n + 1))):
                    m.write(W + before + i, b)
                    m.write(W + after + i, a)
        st["blank"] = w[BRIGHT] & 0x80
        if rel < 2 or lit and not st["lit"]:
            n = word(w, FRAMES) + 0x100 & 0xFF00
            for i, b in enumerate(le(n) + bytes(2)):
                m.write(W + FRAMES + i, b)
            for a, v in (*LEFT_OVER, (COUNTER + 0x84, 1)):              # $0100 only in the main loop: Frame_Wait compares it with a register
                for i, b in enumerate(le(v)):
                    m.write(W + a + i, b)
            for i in range(50):                                         # moving tiles: count, phase, picture shown
                for a, b in zip(TILES, (0, 0, 0xFF)):
                    m.write(W + a + i, b)
            for i in range(8):
                m.write(W + RANDOM + i, 0x35 * (i + 1 + seed) & 0xFF)
        st["lit"] = lit

    def job_frame(self, m, st, job, w, rel):
        if rel == 0:
            self.steady(m, job.get("steady"))
            if "lines" in job:                  # each job begins with the usual settings
                self.lines(m, job["lines"])
        if "steady" in job:
            self.equal(m, st, w, rel, job.get("seed", 1))
        if rel == 0 and "mix" in job:
            r = random.Random(job["mix"])
            for i in range(FLAG_BYTES):
                v = r.randrange(256) & (r.randrange(256) | r.randrange(256))
                if i not in KEEP:
                    m.write(W + FLAGS + i, v)

    def lint_job(self, job):
        return ["mix is for forced jobs with an action"] if "mix" in job and (job.get("set") != "forced" or not job.get("action")) else []

    def new_run(self, job):
        return {"maps": [], "last": None, "ready": 0, "foes": set(), "lit": True, "blank": 0}

    def watch(self, st, w, f):
        n = word(w, MAP)
        if n != st["last"]:
            st["last"] = n
            st["maps"].append("%d:%02X" % (f, n))
        st["ready"] += self.ready(w)
        st["foes"].update("%04X" % t[4] for t in foes(w))

    def result(self, st, w):
        return {"maps": st["maps"][:64], "end_map": "%02X" % word(w, MAP), "ready_frames": st["ready"], "ready_end": self.ready(w),
                "life": word(w, BOY + 0x2A), "scripts_end": word(w, LIST_LENGTH) // 2,
                "foes": sorted(st["foes"])}                     # their kinds, as addresses in bank 8E


GAME = Evermore()
