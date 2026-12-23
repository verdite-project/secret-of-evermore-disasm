"""Animation scripts: bytes <-> text. docs/formats/animation.md describes the language and the files.

A script is a list of commands of one byte and its parameters. Bit 7 of the byte ends a round: what the interpreter (D0:80D2) does for one
thing in one frame. In the text such a command has a `!` behind it.
"""
import collections
import os
import re
import struct

HERE = os.path.dirname(os.path.abspath(__file__))
COMMANDS = os.path.join(HERE, "commands.txt")
RANGES = (("bank_C7", 0xC70000, 0xC75C1A), ("bank_C8", 0xC80000, 0xC815A3), ("bank_C9", 0xC90000, 0xC95E3B))
TABLES = ((0xC70138, 0xC70168, "far"), (0xC8059E, 0xC8067E, "far word word"))       # lists of pictures that code reads, between the scripts
STARTS, START_COUNT = 0xC43E3A, 1752            # address (3 bytes) and a byte with bits 7, 6: one for each of 8 or 4 directions
NUMBERS, NUMBER_COUNT = 0xC43C92, 212           # number of an animation (command $78 of the event scripts) -> its place in STARTS
LAST = 0x64
STOPS = ("again", "goto")

Param = collections.namedtuple("Param", "name type count")
Spec = collections.namedtuple("Spec", "number name params text")
Command = collections.namedtuple("Command", "at number last args next")
SIZE = {"u8": 1, "s8": 1, "field": 1, "u16": 2, "frame": 2, "jump": 2, "d0": 2, "frame24": 3, "u24": 3, "ram": 3}
POINTERS = {"frame": "ptr16", "jump": "ptr16", "d0": "ptr16", "frame24": "ptr24"}


class AnimError(Exception):
    pass


def load():
    specs = {}
    for line in open(COMMANDS, encoding="utf-8"):
        if line.strip() and not line.startswith("#"):
            head, text = line.split("|", 1)
            number, name, *params = head.split()
            a, b = (number.split("-") * 2)[:2]
            ps = []
            for p in params:
                n, t = p.split(":")
                m = re.fullmatch(r"(\w+?)(?:x(\d+))?", t)
                ps.append(Param(n, m[1], int(m[2] or 1)))
            for i in range(int(a, 16), int(b, 16) + 1):
                specs[i] = Spec(i, name, ps, text.strip())
    if sorted(specs) != list(range(LAST + 1)):
        raise AnimError("commands.txt: numbers are missing")
    return specs


SPECS = load()
BY_NAME = collections.defaultdict(list)
for _s in SPECS.values():
    BY_NAME[_s.name].append(_s.number)


def number(rom, at, size):
    return int.from_bytes(rom[at & 0x3FFFFF:(at & 0x3FFFFF) + size], "little")


def target(kind, spec, at, value):
    """Address that a parameter means, None for a number."""
    if kind == "frame":
        return (spec.number + 0xA8) << 16 | value
    if kind == "jump":
        return at & 0xFF0000 | value
    if kind == "d0":
        return 0xD00000 | value
    return value if kind == "frame24" else None


def decode(rom, at):
    """The command at an address, None when it is none. args: [(type, value, address of the value)]; an address for the pointer types."""
    byte = number(rom, at, 1)
    spec = SPECS.get(byte & 0x7F)
    if spec is None:
        return None
    p, args = at + 1, []
    for param in spec.params:
        if param.type == "parts":
            left = args[0][1]
            while left > 0:
                args += [("u8", number(rom, p, 1), p), ("frame24", number(rom, p + 1, 3), p + 1)]
                left -= max(args[-2][1], 1)
                p += 4
            continue
        for _i in range(param.count):
            size = SIZE[param.type]
            v = number(rom, p, size)
            if param.type == "s8" and v > 127:
                v -= 256
            t = target(param.type, spec, at, v)
            args.append((param.type, v if t is None else t, p))
            p += size
    return Command(at, spec.number, byte >> 7, args, p)


def range_of(a):
    return next((r for r in RANGES if r[1] <= a < r[2]), None)


def starts(rom):
    return [number(rom, STARTS + 4 * i, 3) for i in range(START_COUNT)]


class Walk:
    """Which commands can be reached from the table of starts."""

    def __init__(self, rom):
        self.rom, self.commands, self.owner, self.wild = rom, {}, {}, []
        jumps = []
        for a in starts(rom):
            if range_of(a) is None:
                raise AnimError("start %06X lies outside the files" % a)
            self.follow(a, jumps)
        while jumps:
            at, t = jumps.pop()
            if t in self.commands:
                continue
            if t in self.owner or range_of(t) is None:
                self.wild.append((at, t))               # into the middle of a command
            else:
                self.follow(t, jumps)

    def follow(self, a, jumps):
        while a not in self.commands:
            c = decode(self.rom, a)
            if c is None or range_of(a) is None:
                return
            self.commands[a] = c
            for i in range(a, c.next):
                if self.owner.setdefault(i, a) != a:
                    raise AnimError("%06X: two commands share a byte" % i)
            jumps += [(a, v) for t, v, _p in c.args if t == "jump"]
            if SPECS[c.number].name in STOPS:
                return
            a = c.next


# --------------------------------------------------------------------------------------------------------------------
# ROM -> text

def far(a):
    return "%02X:%04X" % (a >> 16, a & 0xFFFF)


def name_of(spec):
    first = min(n for n in BY_NAME[spec.name])
    return spec.name if spec.name in ("wait", "frame") or first == spec.number else "%s#%02X" % (spec.name, spec.number)


def text_of(c, labels):
    spec = SPECS[c.number]
    out = []
    for t, v, _p in c.args:
        if t == "jump":
            out.append(labels.get(v) or "$%04X" % (v & 0xFFFF))
        elif t in POINTERS:
            out.append(far(v))
        elif t in ("u16", "u24", "ram", "field"):
            out.append("$%0*X" % (2 * SIZE[t], v))
        else:
            out.append(str(v))
    name = spec.name if spec.name in ("wait", "frame") else name_of(spec)
    if spec.name == "wait":
        if c.number == 0x20:
            name = "wait#20" if 1 <= c.args[0][1] <= 0x1E else name
        else:
            out = [str(c.number)]
    return ("    %s %s" % (name, ", ".join(out))).rstrip() + (" !" if c.last else "")


HEADING = """; Animation scripts of bank $%02X. The language: docs/formats/animation.md. Everything behind a semicolon is a comment.
; `!`: the round ends here, the thing has had its turn. anim_NNN: the script with place NNN in the table of starts.
; pictures_NN: a list that code reads.
"""


def extract(rom):
    """{file name: text}, and the Walk."""
    w = Walk(rom)
    labels, extra = {}, collections.defaultdict(list)
    for i, a in enumerate(starts(rom)):
        extra[a].append("anim_%d" % i)
    for a, names in extra.items():
        labels[a] = names[0]
    numbers = collections.defaultdict(list)
    for i in range(NUMBER_COUNT):
        at = number(rom, NUMBERS + 2 * i, 2) | 0xC40000
        k = (at - STARTS) // 4
        if at >= STARTS and k < START_COUNT:
            numbers[starts(rom)[k]].append("$%03X" % (2 * i))
    files = {}
    for name, start, end in RANGES:
        # what nothing reaches is read as commands too, up to the next that is reached
        listed, p = [], start
        dead = set()
        while p < end:
            table = next((t for t in TABLES if t[0] == p), None)
            if table:
                labels[p] = "pictures_%02X" % (p >> 16)
                listed.append(table)
                p = table[1]
                continue
            c = w.commands.get(p)
            if c is None:
                c = decode(rom, p)
                stop = c and any(i in w.owner or i >= end or any(t[0] <= i < t[1] for t in TABLES) for i in range(p, c.next))
                if c is None or stop:
                    listed.append((p, p + 1, "byte"))
                    p += 1
                    continue
                dead.add(p)
            listed.append(c)
            p = c.next
        if p != end:
            raise AnimError("%s ends at %06X" % (name, p))
        places = {c.at for c in listed if isinstance(c, Command)}
        n = 0
        for t in sorted({v for c in listed if isinstance(c, Command) for k, v, _p in c.args if k == "jump"}):
            if t in places and t not in labels:
                n += 1
                labels[t] = "L%d" % n
        out, was_dead = [HEADING % (start >> 16)], False
        for c in listed:
            at = c.at if isinstance(c, Command) else c[0]
            if at in labels:
                also = extra[at][1:] if at in extra else []
                notes = (["also " + ", ".join(also)] if also else []) + (["number " + ", ".join(numbers[at]) if numbers.get(at) else ""])
                notes = "; ".join(x for x in notes if x)
                out.append(("" if labels[at][0] == "L" else "\n") + labels[at] + ":" + ("    ; " + notes if notes else ""))
            now = at in dead
            if now and not was_dead:
                out.append("; not reached:")
            elif was_dead and not now and at not in labels:
                out.append("; reached again:")
            was_dead = now
            if isinstance(c, Command):
                out.append(text_of(c, labels))
            else:
                p = c[0]
                if c[2] == "byte":
                    out.append("; no command:")
                while p < c[1]:
                    line = []
                    for t in c[2].split():
                        size = {"far": 3, "word": 2, "byte": 1}[t]
                        v = number(rom, p, size)
                        line.append(far(v) if t == "far" else "$%0*X" % (2 * size, v))
                        p += size
                    out.append("    .%s %s" % (c[2].replace(" ", "_"), ", ".join(line)))
        files[name + ".txt"] = "\n".join(out) + "\n"
    return files, w


# --------------------------------------------------------------------------------------------------------------------
# text -> bytes

LABEL = re.compile(r"([A-Za-z_]\w*):$")


class Tree:
    """All files, built from {file name: text}. data: {file: bytes}; pointers: {file: [(offset, target, form)]}, a target as an address or, inside
    the files, as (start of the range, offset); places: {label: (start of the range, offset)}."""

    def __init__(self, texts):
        self.data, self.pointers, self.places = {}, {}, {}
        for name, start, end in RANGES:
            path = name + ".txt"
            if path not in texts:
                raise AnimError("%s is missing" % path)
            self.file(path, texts[path], name, start)
            if start & 0xFFFF0000 != (start + len(self.data[name]) - 1) & 0xFFFF0000:
                raise AnimError("%s: more than a bank" % path)

    @classmethod
    def read(cls, directory):
        texts = {}
        for name in sorted(os.listdir(directory)):
            if name.endswith(".txt"):
                with open(os.path.join(directory, name), encoding="utf-8") as f:
                    texts[name] = f.read()
        return cls(texts)

    def file(self, path, text, name, start):
        data, places, later, pointers = bytearray(), {}, [], []
        for no, line in enumerate(text.splitlines(), 1):
            line = line.split(";")[0].strip()
            if not line:
                continue
            try:
                m = LABEL.match(line)
                if m:
                    if m[1] in places or not m[1].startswith("L") and m[1] in self.places:
                        raise AnimError("label %s is there twice" % m[1])
                    places[m[1]] = start, len(data)
                    continue
                last = line.endswith("!")
                word, _, rest = line.rstrip("! ").partition(" ")
                self.line(word, self.values(rest), last, data, later, pointers)
            except (AnimError, ValueError) as e:
                raise AnimError("%s, line %d: %s" % (path, no, e))
        for at, label in later:
            if label not in places:
                raise AnimError("%s: no label %s in this file; a jump stays in its bank" % (path, label))
            data[at:at + 2] = struct.pack("<H", start + places[label][1] & 0xFFFF)
            pointers.append((at, places[label], "ptr16"))
        self.data[name], self.pointers[name] = bytes(data), sorted(pointers, key=lambda p: p[0])
        self.places.update((k, v) for k, v in places.items() if not k.startswith("L"))

    @staticmethod
    def values(rest):
        out = []
        for t in filter(None, (x.strip() for x in rest.split(","))):
            if re.fullmatch(r"[0-9A-Fa-f]{2}:[0-9A-Fa-f]{4}", t):
                out.append(("far", int(t.replace(":", ""), 16)))
            elif re.fullmatch(r"-?\$[0-9A-Fa-f]+", t):
                out.append(("number", int(t.replace("$", ""), 16)))
            elif re.fullmatch(r"-?\d+", t):
                out.append(("number", int(t)))
            elif re.fullmatch(r"[A-Za-z_]\w*", t):
                out.append(("label", t))
            else:
                raise AnimError("cannot read `%s`" % t)
        return out

    @staticmethod
    def put(data, kind, value, size):
        low = -(1 << 8 * size - 1) if kind == "s8" else 0
        high = 1 << 8 * size - (kind == "s8")
        if not low <= value < high:
            raise AnimError("%d does not fit" % value)
        data += (value & (1 << 8 * size) - 1).to_bytes(size, "little")

    def line(self, word, values, last, data, later, pointers):
        if word.startswith("."):
            kinds = word[1:].split("_")
            if len(values) != len(kinds):
                raise AnimError("%s needs %d values" % (word, len(kinds)))
            for k, (t, v) in zip(kinds, values):
                if (t == "far") != (k == "far") or t == "label":
                    raise AnimError("%s: wrong kind of value" % word)
                if k == "far":
                    pointers.append((len(data), v, "ptr24"))
                self.put(data, k, v, {"far": 3, "word": 2, "byte": 1}[k])
            return
        name, _, exact = word.partition("#")
        if name not in BY_NAME:
            raise AnimError("no command `%s`" % name)
        n = int(exact, 16) if exact else BY_NAME[name][0]
        if n not in BY_NAME[name]:
            raise AnimError("%s has no number %s" % (name, exact))
        if name == "wait" and not exact and len(values) == 1 and values[0][0] == "number":
            if 1 <= values[0][1] <= 0x1E:
                n, values = values[0][1], []
            else:
                n = 0x20
        elif name == "frame" and len(values) == 1 and values[0][0] == "far":
            n = (values[0][1] >> 16) - 0xA8
            if n not in BY_NAME[name]:
                raise AnimError("a picture lies in banks $CA to $D3")
        spec = SPECS[n]
        data.append(n | (0x80 if last else 0))
        values = list(values)
        for p in spec.params:
            kinds = [p.type] * p.count
            if p.type == "parts":
                kinds, left = [], data[-1]
                for k in range(0, len(values), 2):
                    if left > 0:
                        kinds += ["u8", "frame24"]
                        left -= max(values[k][1], 1) if values[k][0] == "number" else 1
                if left > 0:
                    raise AnimError("pictures for %d more parts are missing" % left)
            for kind in kinds:
                if not values:
                    raise AnimError("%s: `%s` is missing" % (name, p.name))
                t, v = values.pop(0)
                if kind == "jump" and t == "label":
                    later.append((len(data), v))
                    v = 0
                elif kind in ("frame", "frame24", "d0"):
                    if t != "far" or kind == "d0" and v >> 16 != 0xD0:
                        raise AnimError("%s: `%s` wants an address%s" % (name, p.name, " D0:xxxx" if kind == "d0" else " bb:aaaa"))
                    pointers.append((len(data), v, POINTERS[kind]))
                    v = v if kind == "frame24" else v & 0xFFFF
                elif t != "number":
                    raise AnimError("%s: `%s` wants a number" % (name, p.name))
                self.put(data, kind, v, SIZE[kind])
        if values:
            raise AnimError("%s: too many values" % name)


def pointer_fields(rom):
    """[(address, target, what it is, form)] of the ROM."""
    tree = Tree(extract(rom)[0])
    return [(start + at, v if isinstance(v, int) else v[0] + v[1], "animation script", form)
            for name, start, _end in RANGES for at, v, form in tree.pointers[name]]
