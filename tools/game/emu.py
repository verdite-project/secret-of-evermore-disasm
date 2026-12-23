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
    {"items": {"800": 1}}            the game's script for things found (call $3A) with its number at $2391: item, ingredient, armour
    {"poke": {"4EB3": 200}}          command $7A: a word of work RAM
    {"fade": 1}                      the picture goes dark first, as at a door
    {"call": ["36"]}                 command $A3 for each: script n of the table of 201 common scripts
    {"script": ["AB4"]}              command $A4 for each: script of the table at 92:8294, by its byte offset
    {"code": "..."}                  any commands (hexadecimal; the end is added)

They can stand together and are done in the order of KINDS; the warp comes last.

**Job field** `"mix": SEED`: with the action each story flag ($2258-$2357 without the places in KEEP) is set by a chance of
three in eight. No state that a player can reach; for `forced` jobs.

**Requirements** beside the generic ones:

    {"map": "25"}                    the map is there with the picture on
    {"player": true}                 the player was in control for one frame after the action
    {"moved": 16}                    the one the player controls came that many pixels away from where it was
    {"flag": "048"}                  the story flag is set
"""
import random

from snesdis.emu.game import EmuGame, Requirement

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
KIND = 0x137
THING, COUNT, AGAIN = 0x139, 0x13D, 0x209


def word(w, a):
    return w[a] | w[a + 1] << 8


def le(v):
    return bytes((v & 0xFF, v >> 8 & 0xFF))


def number(v):
    """An expression that is a constant: $84 and a word (bit 7: the last part of the expression)."""
    return b"\x84" + le(v)


KINDS = ("flags", "bytes", "words", "poke", "items", "call", "script", "code", "fade", "warp")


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
    for k, v in action.get("items", {}).items():
        for _ in range(v):
            b += b"\x18" + le(THING) + number(int(k, 16)) + b"\x17" + le(COUNT) + b"\x00\x00\x18" + le(AGAIN) + b"\xB0\xA3\x3A"
    for n in action.get("call", ()):
        b += b"\xA3" + bytes((int(n, 16),))
    for n in action.get("script", ()):
        b += b"\xA4" + le(int(n, 16))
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


class InMap(Requirement):
    def prepare(self, v, rom, image):
        return {"map": int(v, 16)}

    def frame(self, it, w):
        return word(w, MAP) == it["map"] and GAME.lit(w)


class PlayerFree(Requirement):
    def frame(self, it, w):
        return GAME.ready(w)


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


class Evermore(EmuGame):
    requirements = {"map": InMap(), "player": PlayerFree(), "moved": Moved(), "flag": FlagSet()}
    boot = (("inputs/start.inp", ("control",)),)
    confirm = ("B",)
    job_fields = ("mix",)

    def lit(self, w):
        return bool(w[BRIGHT] & 0x0F) and not w[BRIGHT] & 0x80

    def ready(self, w):
        p = word(w, CONTROLLED)
        return self.lit(w) and w[BRIGHT] == 0x0F and not word(w, RUNNING) and not word(w, DEFEAT) and p in (BOY, DOG) and not w[p + 0x10] & 0x20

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

    def step_action(self, kind, arg):
        """mkstate.py steps: code:HEX, call:NN."""
        return {"code": {"code": arg}, "call": {"call": [arg]}}.get(kind)

    def job_frame(self, m, st, job, w, rel):
        if rel == 0 and "mix" in job:
            r = random.Random(job["mix"])
            for i in range(FLAG_BYTES):
                v = r.randrange(256) & (r.randrange(256) | r.randrange(256))
                if i not in KEEP:
                    m.write(W + FLAGS + i, v)

    def lint_job(self, job):
        return ["mix is for forced jobs with an action"] if "mix" in job and (job.get("set") != "forced" or not job.get("action")) else []

    def new_run(self, job):
        return {"maps": [], "last": None, "ready": 0}

    def watch(self, st, w, f):
        n = word(w, MAP)
        if n != st["last"]:
            st["last"] = n
            st["maps"].append("%d:%02X" % (f, n))
        st["ready"] += self.ready(w)

    def result(self, st, w):
        return {"maps": st["maps"][:64], "end_map": "%02X" % word(w, MAP), "ready_frames": st["ready"], "ready_end": self.ready(w),
                "life": word(w, BOY + 0x2A), "scripts_end": word(w, LIST_LENGTH) // 2}


GAME = Evermore()
