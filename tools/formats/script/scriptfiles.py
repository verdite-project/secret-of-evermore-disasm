"""Script files: text <-> bytes. The language is in docs/script.md, the format of the files in docs/formats/script.md.

A tree of files is assembled in two steps, because a file names labels of others: Source reads one file and knows its length and where its
labels are; Tree puts the addresses in.
"""
import collections
import os
import re
import sys

import scriptlang as L
import scriptnames as N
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

HEADING = """; %s%s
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


EVENTS = ((0x40, "talk"), (0x100, "hit"), (0x200, "death"), (0x400, "at once"))


class Extractor:
    """labels: of read_labels(); None: those of db/script/labels/."""

    def __init__(self, rom, names, labels=None):
        self.rom, self.names, self.texts = S.Rom(rom), names, texts(rom)
        self.walked = S.walk(self.rom)
        self.ranges = S.ranges()
        self.labels = collections.defaultdict(list)           # address -> names
        self.automatic, self.notes = {}, collections.defaultdict(list)
        for v, name in S.entries(self.rom, True):
            self.automatic[v] = name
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
        self.old = {v: names[0] for v, names in self.labels.items()}
        self.give_names(N.read_labels() if labels is None else labels)
        self.find_notes()
        self.table = [self.labels[v][0] for v in self.rom.table]

    def give_names(self, labels):
        """The names of db/script/labels/ instead of the automatic ones."""
        self.comments, files = {}, {re.sub(r"_part\d+$", "", r.name) for r in self.ranges} - {TABLES}
        for file, found in labels.items():
            for at, label in found.items():
                v, where = S.linear(at), "%s: %s " % (label.where, label.name)
                r = S.find(self.ranges, v)
                if file not in files:
                    raise FileError("%s: there is no script file %s" % (label.where, file))
                if r is None or re.sub(r"_part\d+$", "", r.name) != file:
                    raise FileError(where + "stands in %s" % (r.name if r else "no script file"))
                if v not in self.labels:
                    raise FileError(where + "is given to a place that nothing starts, calls or jumps to")
                self.labels[v] = [label.name]
                self.comments[v] = label.comment

    def find_notes(self):
        """What the tables and scripts say about the start of a script: where its area is, whose script it is."""
        for m in range(S.MAPS):
            for index, name, kind, x0, x1, y0, y1 in S.places(self.rom, m):
                self.notes[self.rom.table[index]].append("%s: %s x %d-%d, y %d-%d" % (name, {"step": "stepped on", "look": "button at"}[kind], x0, x1, y0, y1))
        for v, name in self.automatic.items():
            if not self.notes[v] and self.labels[v][0] != name:
                self.notes[v].append(name)
        told = collections.defaultdict(list)
        for r in self.ranges:
            made, last = {}, None
            for c in self.listed.get(r.start, ()):
                spec, a = L.SPECS[c.number], c.args
                if spec.name in ("spawn_tile", "spawn"):
                    last = self.names.constants.show("kind", a[0]) or "kind %d" % a[0]
                    if spec.name == "spawn_tile":
                        last += " at %d, %d" % tuple(a[-2:])
                elif spec.name == "set" and a[1] == ("val", "lastSpawned"):
                    made[a[0]] = last
                elif spec.name in ("on_talk", "on_event") and not S.nothing(c):
                    who = last if a[0] == ("val", "lastSpawned") else made.get(a[0])
                    index = S.table_index("script", a[-1][2], self.rom)
                    what = "talk" if spec.name == "on_talk" else " | ".join(w for b, w in EVENTS if a[1] & b)
                    if who and what and index is not None:
                        told[self.rom.table[index]].append("%s: %s" % (what, who))
        for v, found in told.items():
            found = list(dict.fromkeys(found))
            self.notes[v] += found[:3] + (["and %d more" % (len(found) - 3)] if len(found) > 3 else [])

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
        name = lambda v: self.labels[v][0]                                                              # noqa: E731
        old = lambda v: "  " + self.automatic[v] if name(v) != self.automatic[v] else ""                 # noqa: E731
        maps = getattr(self.names, "maps", {})
        out = [HEADING % ("The tables of the event scripts: docs/formats/script.md", ""),
               "start_map     $%02X" % d.word(2), "unknown_04    $%04X" % d.word(4), "demo_map      $%02X" % d.word(6),
               "start_script  " + name(h.startup),
               "unknown_0F    " + " ".join("$%02X" % x for x in d.data[15:h.maps]), "",
               "; map number, unknown word, script that runs when the map is entered"]
        for m, v in enumerate(d.map_scripts):
            line = "map $%02X  %d  %s" % (m, d.word(h.maps + 5 * m), name(v) if v else "none")
            out.append("%-44s ; %s" % (line, maps[m].name) if m in maps else line)
        out += ["", "; the scripts of the areas of all maps; an area names its script by the place in this list: a new one goes to the end"]
        out += ["area    %-20s ; $%03X%s" % (name(v), i, old(v)) for i, v in enumerate(d.table[:d.split])]
        out += ["", "; the scripts with a number"]
        out += ["script  %-20s ; $%03X" % (name(v), i) if old(v) else "script  " + name(v) for i, v in enumerate(d.table[d.split:])]
        return "\n".join(out) + "\n"

    def script(self, r):
        rom, names, placed = self.rom, self.names.of(r.name), set()
        m = getattr(names, "maps", {}).get(int(r.name[4:6], 16)) if re.match(r"map_[0-9A-F]{2}", r.name) else None
        out = [HEADING % (r.name, ": %s%s" % (m.name, " (%s)" % m.comment if m.comment else "") if m else "")]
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
            if any(not re.fullmatch(r"L\d+", n) for n in mine):
                out += ["; " + t for t in self.comments.get(c.at, []) + self.notes.get(c.at, [])]
            out += ["%s:" % n for n in mine]
            placed.add(c.at)
            said = [self.texts[v] for p, v in zip(L.SPECS[c.number].params, c.args) if p.type == "text" and v < len(self.texts)]
            out.append("    " + self.text(c, label, placed, r, names) + "".join("    ; " + t for t in said))
            before = L.ends(c)
        return "\n".join(out) + "\n"

    def text(self, c, label, placed, r, names):
        spec = L.SPECS[c.number]
        if S.nothing(c):
            label = lambda kind, v: str(v)                                                              # noqa: E731
        t = L.show(c, names, label)
        number, args, kind = L.parse(t, names)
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
            t = L.show(c, names, label, True)
            number, args, kind = L.parse(t, names)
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
    """({file: text}, the Extractor). names: None for those of db/script/, L.Names() for cells and numbers as they are."""
    e = Extractor(rom, N.load() if names is None else names)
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
        names = names or N.load()
        self.sources, path = {}, lambda r: os.path.join(directory, r.name + ".txt")
        tables = next(r for r in self.ranges if r.name == TABLES)
        self.tables = Tables(path(tables))
        self.sources[TABLES] = self.tables
        self.where = {}                                   # label that other files may name -> (file, offset)
        for r in self.ranges:
            if r.name == TABLES:
                continue
            s = self.sources[r.name] = Source(r.name, path(r), names.of(r.name), self.tables)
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
