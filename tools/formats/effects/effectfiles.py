"""Effect scripts (formulas, helpers, items, spells of monsters): bytes <-> text. docs/formats/effects.md describes the language and the file.

A script is a row of words: 2 * the number of a command, then its parameters. Effect_RunCommand (D1:9750) runs them for each of 16 slots.
"""
import collections
import os
import re
import struct

HERE = os.path.dirname(os.path.abspath(__file__))
COMMANDS = os.path.join(HERE, "commands.txt")
FILE, FIRST, END = "scripts.txt", 0xD18110, 0xD1973E
STARTS, START_COUNT = 0xD180A6, 53              # EffectStarts
COUNT = 83
ANIMATIONS, ANIMATIONS_END = 0xC43E3A, 0xC4599A
COLORS, COLORS_END = 0xD0A7EB, 0xD0C9AB
NONE = 0xFFFF                                   # as an animation: keep the one that runs
# who starts which script: table of 2 * number of the script, and scripts that code names by itself
USERS = (("formula", 0xC45DDF, 35), ("helper", 0xC45F57, 16), ("item", 0xC45A92, 7), ("spell", 0xC45F97, 23))

Param = collections.namedtuple("Param", "name type count")
Spec = collections.namedtuple("Spec", "number name params flags text")
Command = collections.namedtuple("Command", "at number args next")          # args: [(type, value, address of the value)]
SIZE = {"u8": 1}                                # all others are words
BANK = {"anim": 0xC40000, "colors": 0xD00000, "text": 0xC40000, "jump": 0xD10000}


class EffectError(Exception):
    pass


def load():
    specs = {}
    for line in open(COMMANDS, encoding="utf-8"):
        if line.strip() and not line.startswith("#"):
            head, flags, text = (x.strip() for x in line.split("|", 2))
            number, name, *params = head.split()
            ps = []
            for p in params:
                m = re.fullmatch(r"(\w+):(\w+?)(?:x(\d+))?", p)
                ps.append(Param(m[1], m[2], int(m[3] or 1)))
            specs[int(number)] = Spec(int(number), name, ps, frozenset(flags.replace("-", "").split()), text)
    if sorted(specs) != list(range(COUNT)) or len({s.name for s in specs.values()}) != COUNT:
        raise EffectError("commands.txt: numbers are missing or a name is there twice")
    return specs


SPECS = load()
BY_NAME = {s.name: s for s in SPECS.values()}


def word(rom, at):
    return rom[at & 0x3FFFFF] | rom[(at & 0x3FFFFF) + 1] << 8


def size_of(kind):
    return SIZE.get(kind, 2)


def decode(rom, at):
    """The command at an address, None when there is none."""
    n = word(rom, at)
    if n & 1 or n // 2 not in SPECS:
        return None
    spec, p, args = SPECS[n // 2], at + 2, []
    for param in spec.params:
        for _i in range(param.count):
            v = rom[p & 0x3FFFFF] if param.type == "u8" else word(rom, p)
            if param.type == "s16" and v > 0x7FFF:
                v -= 0x10000
            args.append((param.type, v, p))
            p += size_of(param.type)
    return Command(at, spec.number, args, p)


def starts(rom):
    return [BANK["jump"] | word(rom, STARTS + 2 * i) for i in range(START_COUNT)]


class Walk:
    """commands: {address: Command} that can be reached from the list of starts; faults: messages about values that cannot be meant."""

    def __init__(self, rom):
        self.rom, self.commands, self.faults = rom, {}, []
        todo = starts(rom)
        while todo:
            self.follow(todo.pop(), todo)

    def follow(self, a, todo):
        while a not in self.commands:
            c = decode(self.rom, a) if FIRST <= a < END else None
            if c is None:
                self.faults.append("%s: no command" % far(a))
                return
            self.commands[a] = c
            for kind, v, at in c.args:
                if not good(self.rom, kind, v):
                    self.faults.append("%s: $%04X is no %s" % (far(at), v, kind))
                if kind == "jump":
                    todo.append(BANK["jump"] | v)
            if "end" in SPECS[c.number].flags:
                return
            a = c.next


def good(rom, kind, v):
    if kind == "anim":
        return v == NONE or ANIMATIONS <= BANK[kind] | v < ANIMATIONS_END and not (v - ANIMATIONS) & 3
    if kind == "colors":
        return COLORS <= BANK[kind] | v < COLORS_END and not (v - COLORS) & 31
    if kind == "text":
        return not rom[(BANK[kind] | v) - 1 & 0x3FFFFF]           # behind the 0 of the text before it
    return True


# --------------------------------------------------------------------------------------------------------------------
# ROM -> text

def far(a):
    return "%02X:%04X" % (a >> 16, a & 0xFFFF)


def text_of(c, labels):
    out = []
    for kind, v, _p in c.args:
        if kind == "jump":
            out.append(labels[BANK[kind] | v])
        elif kind == "anim" and v == NONE:
            out.append("none")
        elif kind in BANK:
            out.append(far(BANK[kind] | v))
        else:
            out.append("$%02X" % v if kind == "field" else str(v))
    return ("    %s %s" % (SPECS[c.number].name, ", ".join(out))).rstrip()


HEADING = """; Effects of formulas, helpers, items and spells. The language: docs/formats/effects.md. Everything behind a semicolon is a comment.
; effect_N: script N of the list of starts; behind it who starts it, by the numbers in docs/formats/effects.md.
"""


def users(rom):
    """{number of a script: [who starts it]}"""
    out = collections.defaultdict(list)
    for name, at, count in USERS:
        for i in range(count):
            out[word(rom, at + 2 * i) // 2].append("%s %d" % (name, i))
    return out


def listing(rom, walk):
    """All commands in their order: every byte belongs to one, reached or not."""
    out, p = [], FIRST
    while p < END:
        c = walk.commands.get(p) or decode(rom, p)
        if c is None or c.next > END or any(i in walk.commands for i in range(p + 1, c.next)):
            raise EffectError("%s: no command" % far(p))
        out.append(c)
        p = c.next
    return out


def extract(rom):
    """The text of the file, and the Walk."""
    w = Walk(rom)
    if w.faults:
        raise EffectError("; ".join(w.faults))
    names = collections.defaultdict(list)
    for i, a in enumerate(starts(rom)):
        names[a].append("effect_%d" % i)
    labels = {a: n[0] for a, n in names.items()}
    listed = listing(rom, w)
    places = {c.at for c in listed}
    for t in sorted({BANK["jump"] | v for c in listed for k, v, _p in c.args if k == "jump"}):
        if t not in places:
            raise EffectError("a jump to %s, the middle of a command" % far(t))
        labels.setdefault(t, "L%d" % (1 + sum(n.startswith("L") for n in labels.values())))
    who, out, dead = users(rom), [HEADING], False
    for c in listed:
        now = c.at not in w.commands
        if now and not dead:
            out.append("\n; not reached:")
        dead = now
        if c.at in names:
            by = [u for n in names[c.at] for u in who.get(int(n[7:]), [])]
            out.append("\n" + ("" if not by else "; %s\n" % ", ".join(by)) + "\n".join(n + ":" for n in names[c.at]))
        elif c.at in labels:
            out.append(labels[c.at] + ":")
        out.append(text_of(c, labels))
    return "\n".join(out) + "\n", w


# --------------------------------------------------------------------------------------------------------------------
# text -> bytes

class Script:
    """The file built: data; pointers [(offset, target, "ptr16")], a target as an address or, inside the file, as (FIRST, offset); places {label: offset}."""

    def __init__(self, text):
        data, self.places, later, self.pointers = bytearray(), {}, [], []
        for no, line in enumerate(text.splitlines(), 1):
            line = line.split(";")[0].strip()
            if not line:
                continue
            try:
                if line.endswith(":"):
                    if not re.fullmatch(r"[A-Za-z_]\w*:", line):
                        raise EffectError("`%s` is no label" % line)
                    if line[:-1] in self.places:
                        raise EffectError("label %s is there twice" % line[:-1])
                    self.places[line[:-1]] = len(data)
                    continue
                name, _, rest = line.partition(" ")
                self.line(name, [x.strip() for x in rest.split(",") if x.strip()], data, later)
            except (EffectError, ValueError) as e:
                raise EffectError("%s, line %d: %s" % (FILE, no, e))
        for at, label in later:
            if label not in self.places:
                raise EffectError("%s: no label %s" % (FILE, label))
            data[at:at + 2] = struct.pack("<H", FIRST + self.places[label] & 0xFFFF)
            self.pointers.append((at, (FIRST, self.places[label]), "ptr16"))
        missing = [n for n in range(START_COUNT) if "effect_%d" % n not in self.places]
        if missing:
            raise EffectError("%s: no label effect_%d" % (FILE, missing[0]))
        self.data = bytes(data)
        self.pointers.sort(key=lambda p: p[0])

    @classmethod
    def read(cls, directory):
        with open(os.path.join(directory, FILE), encoding="utf-8") as f:
            return cls(f.read())

    def line(self, name, values, data, later):
        spec = BY_NAME.get(name)
        if spec is None:
            raise EffectError("no command `%s`" % name)
        data += struct.pack("<H", 2 * spec.number)
        kinds = [(p.name, p.type) for p in spec.params for _i in range(p.count)]
        if len(kinds) != len(values):
            raise EffectError("%s has %d values, not %d" % (name, len(kinds), len(values)))
        for (what, kind), v in zip(kinds, values):
            if kind == "jump":
                later.append((len(data), v))
                n = 0
            elif kind == "anim" and v == "none":
                n = NONE
            elif kind in BANK:
                if not re.fullmatch(r"[0-9A-Fa-f]{2}:[0-9A-Fa-f]{4}", v) or int(v[:2], 16) != BANK[kind] >> 16:
                    raise EffectError("%s: `%s` wants an address %02X:xxxx" % (name, what, BANK[kind] >> 16))
                n = int(v[3:], 16)
                self.pointers.append((len(data), BANK[kind] | n, "ptr16"))
            else:
                if not re.fullmatch(r"-?(\$[0-9A-Fa-f]+|\d+)", v):
                    raise EffectError("%s: cannot read `%s`" % (name, v))
                n = int(v.replace("$", ""), 16 if "$" in v else 10)
                low, high = (-0x8000, 0x7FFF) if kind == "s16" else (0, 0xFF if kind == "u8" else 0xFFFF)
                if not low <= n <= high:
                    raise EffectError("%s: %s does not fit" % (name, v))
            data += (n & 0xFFFF).to_bytes(2, "little") if size_of(kind) == 2 else bytes([n])


def pointer_fields(rom):
    """[(address, target, what it is, form)] of the ROM."""
    return [(FIRST + at, v if isinstance(v, int) else v[0] + v[1], "effect script", form) for at, v, form in Script(extract(rom)[0]).pointers]
