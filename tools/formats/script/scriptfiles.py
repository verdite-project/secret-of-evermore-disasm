"""Script files: text <-> bytes. The language is in docs/script.md, the format of the files in docs/formats/script.md.

A tree of files is assembled in two steps, because a file names labels of others: Source reads one file and knows its length and where its
labels are; Tree puts the addresses in.
"""
import collections
import os
import re
import sys

import scriptlang as L
import scriptrom as S

TABLES = "tables"
FORM = "ptr24 lin=92"
CALLS = {False: {"num8": 0xA3, "num16": 0xA4, "near8": 0xA5, "near16": 0xA6, "far": 0x29},          # without and with arguments
         True: {"num8": 0xB0, "num16": 0xB1, "near8": 0xB2, "near16": 0xB3, "far": 0xAF}}
STARTS = {False: 0x07, True: 0xB4}
LABEL = re.compile(r"([A-Za-z_]\w*):$")
Item = collections.namedtuple("Item", "at size places line")          # places: [(position, kind, label)]


class FileError(L.ScriptError):
    pass


def call_number(arguments, at, target, index, split):
    """The number of a call. at, target: where the command and the script stand in the same file, target None when it is elsewhere or
    further down; index: its place in the table, or None."""
    row = CALLS[arguments]
    if index is not None:
        return row["num8" if 0 <= index - split < 256 else "num16"]
    if target is not None and target < at and at - target <= 0x10000:
        return row["near8" if at - target <= 0x100 else "near16"]
    return row["far"]


def goto_number(at, target):
    return 0x05 if target is not None and 0 < at - target <= 0x100 else 0x04


# --------------------------------------------------------------------------------------------------------------------
# ROM -> text

HEADING = """; %s
; Commands: docs/script-commands.md. Everything behind a semicolon is a comment.
"""


SHOWN = 100                                       # letters of a text that stand behind the command


def texts(rom):
    """The script texts by number, in one line each, for comments (docs/formats/text.md)."""
    sys.path.append(os.path.join(S.ROOT, "tools", "formats", "text"))
    import textcode
    import textfiles
    out = [textcode.show(t).replace("\n", " | ") for t in textfiles.script_texts(rom)]
    return [t if len(t) <= SHOWN else t[:SHOWN] + " ..." for t in out]


class Extractor:
    def __init__(self, rom, names):
        self.rom, self.names, self.texts = S.Rom(rom), names, texts(rom)
        self.walked = S.walk(self.rom)
        self.ranges = S.ranges()
        self.table = S.table_names(self.rom)
        self.labels = collections.defaultdict(list)           # address -> names
        for v, name in S.entries(self.rom):
            self.labels[v].append(name)
        self.exact = collections.Counter()
        count = collections.Counter()
        listed = {r.start: self.listing(r) for r in self.ranges if r.name != TABLES}
        self.listed = listed
        jumps = {t for cs in listed.values() for c in cs for k, t in S.targets(c, self.rom) if k == "jump"}
        calls = {t for cs in listed.values() for c in cs for k, t in S.targets(c, self.rom) if k == "call"}
        for v in sorted(jumps | calls):
            if v not in self.labels:
                r = S.find(self.ranges, v)
                if v in calls:
                    count[r, "sub"] += 1
                    self.labels[v].append("%s_sub_%d" % (r.name, count[r, "sub"]))
                else:
                    count[r, "L"] += 1
                    self.labels[v].append("L%d" % count[r, "L"])

    def listing(self, r):
        out, p = [], r.start
        while p < r.end:
            c = L.decode(self.rom.data, p)
            out.append(c)
            p = c.next
        if p != r.end:
            raise FileError("%s: a command goes over its end" % r.name)
        return out

    def tables(self):
        h, d = self.rom.header, self.rom
        back = {n: v for v, names in self.labels.items() for n in names}
        out = [HEADING % "The tables of the event scripts: docs/formats/script.md",
               "start_map     $%02X" % d.word(2), "unknown_04    $%04X" % d.word(4), "demo_map      $%02X" % d.word(6),
               "start_script  startup",
               "unknown_0F    " + " ".join("$%02X" % x for x in d.data[15:h.maps]), "",
               "; map number, unknown word, script that runs when the map is entered"]
        assert back["startup"] == h.startup
        for m, v in enumerate(d.map_scripts):
            out.append("map $%02X  %d  %s" % (m, d.word(h.maps + 5 * m), "map_%02X_enter" % m if v else "none"))
        out += ["", "; the scripts of the areas of all maps; an area names its script by the place in this list: a new one goes to the end"]
        out += ["area    %-20s ; $%03X" % (n, i) for i, n in enumerate(self.table[:d.split])]
        out += ["", "; the scripts with a number"]
        out += ["script  %s" % n for n in self.table[d.split:]]
        return "\n".join(out) + "\n"

    def script(self, r):
        rom, names, out, placed = self.rom, self.names, [HEADING % r.name], set()
        reached, before = True, True

        def label(kind, v):
            if kind in ("num8", "num16", "script"):
                i = S.table_index(kind, v, rom)
                return self.table[i] if i is not None else L.show_number(v)
            return self.labels[v][0]
        for c in self.listed[r.start]:
            mine = self.labels.get(c.at, ())
            if before and any(not re.fullmatch(r"L\d+", n) for n in mine):
                out.append("")
            now = c.at in self.walked.commands
            if reached and not now:
                out.append("    ; not reached:")
            reached = now
            out += ["%s:" % n for n in mine]
            placed.add(c.at)
            said = [self.texts[v] for p, v in zip(L.SPECS[c.number].params, c.args) if p.type == "text" and v < len(self.texts)]
            out.append("    " + self.text(c, label, placed, r) + "".join("    ; " + t for t in said))
            before = L.ends(c)
        return "\n".join(out) + "\n"

    def text(self, c, label, placed, r):
        spec = L.SPECS[c.number]
        if S.nothing(c):
            label = lambda kind, v: str(v)                                                              # noqa: E731
        t = L.show(c, self.names, label)
        number, args, kind = L.parse(t, self.names)
        if kind in ("call", "start", "goto"):
            to = c.args[-1]
            here = to[2] - r.start if to[1] not in ("num8", "num16") and to[2] in placed else None
            at = c.at - r.start
            if kind == "goto":
                number = goto_number(at, here)
            elif kind == "start":
                number = STARTS[len(args) > 1]
            else:
                index = self.index(to)
                number = call_number(len(args) > 1, at, here, index, self.rom.split)
        if number != c.number:
            self.exact[spec.name + "#%02X" % c.number] += 1
            t = L.show(c, self.names, label, True)
            number, args, kind = L.parse(t, self.names)
        code, places = L.encode(number, args)
        old = self.rom.data[c.at:c.next]
        hole = {i for pos, k, _n in places for i in range(pos, pos + L.TARGETS[k])}
        if len(code) != len(old) or any(a != b for i, (a, b) in enumerate(zip(code, old)) if i not in hole):
            raise FileError("$%X `%s` does not come back" % (c.at, t))
        return t

    def index(self, to):
        """The place in the table that a call of this script finds by its name."""
        if to[1] in ("num8", "num16"):
            return S.table_index(to[1], to[2], self.rom)
        name = self.labels[to[2]][0]
        return self.place.get(name)

    @property
    def place(self):
        if not hasattr(self, "_place"):
            self._place = {n: i for i, n in enumerate(self.table)}
        return self._place

    def files(self):
        return {r.name + ".txt": self.tables() if r.name == TABLES else self.script(r) for r in self.ranges}


def extract(rom, names=None):
    e = Extractor(rom, L.Names(S.NAMES) if names is None else names)
    return e.files(), e


# --------------------------------------------------------------------------------------------------------------------
# text -> bytes

def lines(path):
    with open(path, encoding="utf-8") as f:
        for n, line in enumerate(f, 1):
            line = line.split(";")[0].strip()
            if line:
                yield n, line


class Tables:
    """tables.txt: the header, the map records, the table of scripts."""

    def __init__(self, path):
        self.name, self.path = TABLES, path
        self.words, self.maps, self.areas, self.numbered, self.start, self.rest = {}, [], [], [], None, b""
        for n, line in lines(path):
            t = line.split()
            try:
                if t[0] in ("start_map", "demo_map", "unknown_04") and len(t) == 2:
                    self.words[t[0]] = self.number(t[1])
                elif t[0] == "start_script" and len(t) == 2:
                    self.start = t[1]
                elif t[0] == "unknown_0F":
                    self.rest = bytes(self.number(x) for x in t[1:])
                elif t[0] == "map" and len(t) == 4:
                    if self.number(t[1]) != len(self.maps):
                        raise FileError("map $%02X is missing" % len(self.maps))
                    self.maps.append((self.number(t[2]), None if t[3] == "none" else t[3]))
                elif t[0] in ("area", "script") and len(t) == 2:
                    (self.areas if t[0] == "area" else self.numbered).append(t[1])
                else:
                    raise FileError("cannot read `%s`" % line)
            except (L.ScriptError, ValueError) as e:
                raise FileError("%s:%d: %s" % (path, n, e))
        names = self.areas + self.numbered
        self.place = {n: i for i, n in enumerate(names)}
        if len(self.place) != len(names):
            raise FileError("%s: %s twice" % (path, next(n for n, k in collections.Counter(names).items() if k > 1)))
        missing = {"start_map", "demo_map", "unknown_04"} - set(self.words)
        if missing or self.start is None:
            raise FileError("%s: %s is missing" % (path, ", ".join(sorted(missing) or ["start_script"])))
        self.split, self.labels, self.locals = len(self.areas), {}, {}
        maps = 15 + len(self.rest)
        table = maps + 5 * len(self.maps)
        w = lambda v: (v & 0xFFFF).to_bytes(2, "little")                                                # noqa: E731
        out = bytearray(w(table) + w(self.words["start_map"]) + w(self.words["unknown_04"]) + w(self.words["demo_map"]) +
                        w(3 * self.split) + w(maps))
        self.items = [Item(0, 0, [(12, "far", self.start)], 0)]
        out += bytes(3) + self.rest
        for word, name in self.maps:
            out += w(word)
            if name:
                self.items.append(Item(0, 0, [(len(out), "far", name)], 0))
            out += bytes(3)
        for name in names:
            self.items.append(Item(0, 0, [(len(out), "far", name)], 0))
            out += bytes(3)
        self.data = out

    @staticmethod
    def number(t):
        return int(t[1:], 16) if t[0] == "$" else int(t)


class Source:
    """One file of scripts, read: bytes with holes, the holes, the labels."""

    def __init__(self, name, path, names, tables):
        self.name, self.path = name, path
        self.labels, self.data, self.items = {}, bytearray(), []
        for n, line in lines(path):
            try:
                m = LABEL.match(line)
                if m:
                    if m[1] in self.labels:
                        raise FileError("the label %s twice" % m[1])
                    self.labels[m[1]] = len(self.data)
                    continue
                at = len(self.data)
                number, args, kind = L.parse(line, names)
                if number is None:
                    to = args[-1][1]
                    here = self.labels.get(to)
                    if kind == "goto":
                        number = goto_number(at, here)
                    elif kind == "start":
                        number = STARTS[len(args) > 1]
                    else:
                        number = call_number(len(args) > 1, at, here, tables.place.get(to), tables.split)
                code, places = L.encode(number, args)
                self.data += code
                self.items.append(Item(at, len(code), [(at + pos, k, t) for pos, k, t in places], n))
            except L.ScriptError as e:
                raise FileError("%s:%d: %s" % (path, n, e))


class Tree:
    """All files of a directory. build() -> {name: bytes}; fields[name]: [(position, (name of the file, offset))]."""

    def __init__(self, directory, names=None, ranges=None):
        self.ranges = ranges or S.ranges()
        names = names or L.Names(S.NAMES)
        self.sources, path = {}, lambda r: os.path.join(directory, r.name + ".txt")
        tables = next(r for r in self.ranges if r.name == TABLES)
        self.tables = Tables(path(tables))
        self.sources[TABLES] = self.tables
        self.where = {}                                   # label that other files may name -> (file, offset)
        for r in self.ranges:
            if r.name == TABLES:
                continue
            s = self.sources[r.name] = Source(r.name, path(r), names, self.tables)
            for name, at in s.labels.items():
                if not re.fullmatch(r"L\d+", name):
                    if name in self.where:
                        raise FileError("%s: the label %s is in %s, too" % (s.path, name, self.where[name][0]))
                    self.where[name] = (r.name, at)
        self.start = {r.name: r.start for r in self.ranges}

    def build(self):
        out, self.fields = {}, {}
        for name, s in self.sources.items():
            data, fields = bytearray(s.data), []
            for item in s.items:
                for pos, kind, to in item.places:
                    try:
                        value, place = self.value(s, item, pos, kind, to)
                    except L.ScriptError as e:
                        raise FileError("%s:%d: %s" % (s.path, item.line, e))
                    data[pos:pos + L.TARGETS[kind]] = value.to_bytes(L.TARGETS[kind], "little")
                    if kind == "far":
                        fields.append((pos, place))
            out[name], self.fields[name] = bytes(data), fields
        return out

    def value(self, s, item, pos, kind, to):
        """(what stands in the bytes, (file, offset) of the target)."""
        if kind in ("num8", "num16", "script"):
            index = self.tables.place.get(to)
            if index is None:
                raise FileError("%s is not in the lists of tables.txt" % to)
            v = index - self.tables.split if kind == "num8" else 3 * index
            limit = 256 if kind == "num8" else 0x10000
            if not 0 <= v < limit:
                raise FileError("%s has no number that fits" % to)
            return v, None
        place = (s.name, s.labels[to]) if to in s.labels else self.where.get(to)
        if place is None:
            raise FileError("no label %s" % to)
        target, at = self.start[place[0]] + place[1], self.start[s.name] + item.at
        if kind == "far":
            return target, place
        v, low, size = {"jump16": (target - self.start[s.name] - pos - 2, -0x8000, 0x10000), "jump8": (target - at, -0x100, 0x100),
                        "near8": (target - at, -0x100, 0x100), "near16": (target - at, -0x10000, 0x10000)}[kind]
        if kind.startswith("jump") and place[0] != s.name or not low <= v < low + size:
            raise FileError("%s is out of reach" % to)
        return v & size - 1, place

    def pointers(self, name):
        """[(position, (start of the range, offset))] of the 24-bit addresses in a file; after build()."""
        return [(pos, (self.start[f], at)) for pos, (f, at) in self.fields[name]]
