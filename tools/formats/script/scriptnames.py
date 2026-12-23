"""Names in the script files: what stands in db/script/ (docs/script.md, "Names").

    names.txt, names/<region>.txt     variables and flags; fields of an object
    maps.txt                          the 127 maps
    constants.txt                     numbers of kinds, items, sounds ... in the commands that take them
    labels/<file>.txt                 scripts, by address

A line that cannot be read, a name given twice and a cell, number or place named twice are errors with file and line.
"""
import collections
import glob
import os
import re

import scriptlang as L

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
DIRECTORY = os.path.join(ROOT, "db", "script")
SONGS = os.path.join(ROOT, "tools", "formats", "sound", "songs.txt")
MAPS = 127
SCRIPT = re.compile(r"[A-Z][A-Za-z0-9]*_[A-Z][A-Za-z0-9]*")           # Place_VerbNoun
VARIABLE = re.compile(r"[a-z][A-Za-z0-9]*")
CONSTANT = re.compile(r"[A-Z][A-Z0-9]*(_[A-Z0-9]+)+")
RESERVED = set(L.VALUES) | set(L.FUNCTIONS) | {"flag", "s8", "u8", "s16", "u16", "local", "goto", "if", "unless", "none"}
Label = collections.namedtuple("Label", "name comment where")         # where: "file:line"
Map = collections.namedtuple("Map", "name region comment where")


class NameError_(L.ScriptError):
    pass


def short(path):
    path = os.path.abspath(path)
    return os.path.relpath(path, ROOT).replace("\\", "/") if path.startswith(ROOT) else os.path.basename(path)


def rows(path):
    """(where, line without its comment, comment) of the lines that say something. # starts a comment."""
    with open(path, encoding="utf-8") as f:
        for n, line in enumerate(f, 1):
            text, _hash, comment = line.partition("#")
            if text.strip():
                yield "%s:%d" % (short(path), n), text.strip(), comment.strip()


def number(where, text, limit=0x10000):
    if not re.fullmatch(r"\$[0-9A-Fa-f]+|\d+", text):
        raise NameError_("%s: `%s` is no number" % (where, text))
    v = int(text[1:], 16) if text[0] == "$" else int(text)
    if v >= limit:
        raise NameError_("%s: %s is too large" % (where, text))
    return v


# --------------------------------------------------------------------------------------------------------------------
# constants and maps

class Constants:
    """Names of numbers, by group. A command says in commands.txt which group a parameter belongs to, names.txt says it of a variable."""

    def __init__(self):
        self.names, self.values, self.bits, self.groups, self.where = {}, {}, {}, set(), {}

    def add(self, where, group, value, name, bits=False):
        if not CONSTANT.fullmatch(name):
            raise NameError_("%s: `%s` is no name of a constant: GROUP_NAME in capitals" % (where, name))
        self.groups.add(group)
        if name in self.values:
            raise NameError_("%s: %s twice, the first in %s" % (where, name, self.where[name]))
        if (group, value) in self.names:
            old = self.names[group, value]
            raise NameError_("%s: %s $%02X is %s already, in %s" % (where, group, value, old, self.where[old]))
        self.names[group, value], self.values[name], self.where[name] = name, value, where
        if bits:
            self.bits.setdefault(group, []).append(value)

    def read(self, path):
        group = bits = None
        for where, line, _comment in rows(path):
            m = re.fullmatch(r"\[(\w+)( bits)?\]", line)
            if m:
                group, bits = m[1], bool(m[2])
                if group in self.groups:
                    raise NameError_("%s: the group %s twice" % (where, group))
                self.groups.add(group)
                continue
            t = line.split()
            if len(t) != 2 or group is None:
                raise NameError_("%s: cannot read `%s`; wanted: [group], or <number> <NAME>" % (where, line))
            self.add(where, group, number(where, t[0]), t[1], bits)

    def show(self, group, value, one=False):
        """Text for a number, None when it has no name. A group of bits gives a sum, OBJ_SCRIPTED | OBJ_NO_FIGHT, but not
        with `one`: in an expression a sum would be an operation."""
        if (group, value) in self.names:
            return self.names[group, value]
        if value and not one and group in self.bits:
            rest, out = value, []
            for b in sorted(self.bits[group]):
                if value & b:
                    rest, out = rest & ~b, out + [self.names[group, b]]
            return " | ".join(out) if not rest else None
        return None


def read_songs(constants, path=SONGS):
    """The names of the songs belong to the sound codec. The scripts give twice the number of a song."""
    for where, line, _comment in rows(path):
        t = line.split()
        constants.add(where, "song", 2 * number(where, t[0]), "SONG_" + t[1].upper())


def read_maps(path):
    """{number: Map}. A line: `$25 FIRE_EYES_VILLAGE prehistoria   # what is there`."""
    out, seen = {}, {}
    for where, line, comment in rows(path):
        t = line.split()
        if len(t) != 3 or not re.fullmatch(r"[a-z]+", t[2]):
            raise NameError_("%s: cannot read `%s`; wanted: <map> <NAME> <region>" % (where, line))
        n = number(where, t[0], MAPS)
        if n in out:
            raise NameError_("%s: map $%02X twice" % (where, n))
        if not re.fullmatch(r"[A-Z][A-Z0-9_]*", t[1]):
            raise NameError_("%s: `%s` is no name of a map: capitals" % (where, t[1]))
        if t[1] in seen:
            raise NameError_("%s: %s twice" % (where, t[1]))
        seen[t[1]] = n
        out[n] = Map(t[1], t[2], comment, where)
    return out


# --------------------------------------------------------------------------------------------------------------------
# variables

class Names(L.Names):
    """Lines: `$2391 s16 name [:group]`, `$22EB.3 name`, `+$1A name` (field of an object). Behind a line `[map_3B map_3C]` the names are
    valid only in the files of these maps: for cells that every map uses in its own way."""

    def __init__(self, paths=(), constants=None):
        super().__init__()
        self.constants, self.origin, self.sections, self.comments = constants or Constants(), {}, {}, {}
        self.scoped = {}                                                  # tree -> [map]
        for path in paths:
            self.read(path)
        for m, (cells, back) in self.sections.items():
            for tree, name in cells.items():
                if tree in self.vars or name in self.back:
                    old = self.vars.get(tree) or name
                    raise NameError_("%s: %s: named for all files, too: %s" % (self.origin[m, name], name, self.origin[old]))

    def read(self, path):
        maps = None
        for where, line, comment in rows(path):
            m = re.fullmatch(r"\[((?:map_[0-9A-F]{2}|common)(?: (?:map_[0-9A-F]{2}|common))*|all)\]", line)
            if m:
                maps = None if m[1] == "all" else m[1].split()
                continue
            t = line.split()
            group = t.pop()[1:] if t[-1][0] == ":" else ""
            m = re.fullmatch(r"\+\$([0-9A-F]+)", t[0])
            name = t[-1]
            if group and group not in self.constants.groups:
                raise NameError_("%s: no group %s in constants.txt" % (where, group))
            if len(t) not in (2, 3) or (len(t) == 3) == (m is not None or "." in t[0]):
                raise NameError_("%s: cannot read `%s`; wanted: $<address> <s8|u8|s16|u16> <name>, or $<address>.<bit> <name>" % (where, line))
            if not VARIABLE.fullmatch(name) or name in RESERVED and not m:
                raise NameError_("%s: `%s` is no name of a variable: lowerCamelCase" % (where, name))
            if m:
                if int(m[1], 16) in self.fields or name in self.offsets:
                    raise NameError_("%s: the field %s twice" % (where, name))
                self.fields[int(m[1], 16)], self.offsets[name] = name, int(m[1], 16)
                continue
            try:
                if len(t) == 3 and t[1] not in ("s8", "u8", "s16", "u16") or t[0][0] != "$":
                    raise L.ScriptError("cannot read `%s`" % line)
                tree = L.parse_variable(t[0][1:], "flag" if len(t) == 2 else t[1])
                L.show_variable(tree, L.Names())
            except (L.ScriptError, ValueError) as e:
                raise NameError_("%s: %s" % (where, e))
            for key in maps or [None]:
                cells, back = (self.vars, self.back) if key is None else self.sections.setdefault(key, ({}, {}))
                if name in back:
                    raise NameError_("%s: %s twice, the first in %s" % (where, name, self.origin[name if key is None else (key, name)]))
                if tree in cells:
                    old = cells[tree]
                    raise NameError_("%s: this cell is %s already, in %s" % (where, old, self.origin[old if key is None else (key, old)]))
                cells[tree], back[name] = name, tree
                self.origin[name if key is None else (key, name)] = where
                self.comments[key, tree] = comment
            if group:
                if self.groups.setdefault(tree, group) != group:
                    raise NameError_("%s: the cell has the group %s already" % (where, self.groups[tree]))

    def of(self, file):
        """The names that are valid in a file: map_0A_part2 has those of map_0A."""
        section = self.sections.get(re.sub(r"_part\d+$", "", file))
        if section is None:
            return self
        out = L.Names()
        out.__dict__.update(self.__dict__)
        out.vars, out.back = {**self.vars, **section[0]}, {**self.back, **section[1]}
        return out


def load(directory=DIRECTORY, songs=SONGS):
    """The names of all files of db/script; .maps are the maps."""
    constants = Constants()
    path = os.path.join(directory, "constants.txt")
    if os.path.isfile(path):
        constants.read(path)
    if songs:
        read_songs(constants, songs)
    path = os.path.join(directory, "maps.txt")
    maps = read_maps(path) if os.path.isfile(path) else {}
    for n, m in maps.items():
        constants.add(m.where, "map", n, "MAP_" + m.name)
    path = os.path.join(directory, "names.txt")
    names = Names(([path] if os.path.isfile(path) else []) + sorted(glob.glob(os.path.join(directory, "names", "*.txt"))), constants)
    names.maps = maps
    return names


# --------------------------------------------------------------------------------------------------------------------
# scripts

def read_labels(directory=os.path.join(DIRECTORY, "labels")):
    """{file: {ROM address: Label}}. A line: `D4:8123 Place_VerbNoun`; the lines in front of it that start with `;` stand above the script."""
    out, names, places = {}, {}, {}
    for path in sorted(glob.glob(os.path.join(directory, "*.txt"))):
        file = os.path.basename(path)[:-4]
        found, notes = out.setdefault(file, {}), []
        with open(path, encoding="utf-8") as f:
            for n, line in enumerate(f, 1):
                where, line = "%s:%d" % (short(path), n), line.strip()
                if line.startswith(";"):
                    notes.append(line[1:].strip())
                    continue
                if not line or line.startswith("#"):
                    if notes:
                        raise NameError_("%s: a comment without a script behind it" % where)
                    continue
                m = re.fullmatch(r"(D[2-9A-B]):([89A-F][0-9A-F]{3})\s+(\S+)", line)
                if m is None:
                    raise NameError_("%s: cannot read `%s`; wanted: <address> <name>, such as D4:8123 Place_VerbNoun" % (where, line))
                if not SCRIPT.fullmatch(m[3]):
                    raise NameError_("%s: `%s` is no name of a script: Place_VerbNoun" % (where, m[3]))
                at = int(m[1] + m[2], 16)
                if m[3] in names:
                    raise NameError_("%s: %s twice, the first in %s" % (where, m[3], names[m[3]]))
                if at in places:
                    raise NameError_("%s: %s:%s has a name already, in %s" % (where, m[1], m[2], places[at]))
                names[m[3]] = places[at] = where
                found[at] = Label(m[3], notes, where)
                notes = []
            if notes:
                raise NameError_("%s: a comment without a script behind it" % short(path))
    return out


LABELS_HEAD = """# Names of the scripts in %s.txt: <ROM address> <Place_VerbNoun>. Lines with ; stand above the script in the file, lines with # only here.
# docs/script.md, "Names". `python tools/formats/script/cli.py name <list>` adds and changes lines.
"""


def write_labels(labels, files, directory=os.path.join(DIRECTORY, "labels")):
    """Writes the files again, sorted by address. Lines with # between the scripts would be lost, so they are an error."""
    os.makedirs(directory, exist_ok=True)
    for file in sorted(files):
        path, head = os.path.join(directory, file + ".txt"), LABELS_HEAD % file
        if os.path.isfile(path):
            with open(path, encoding="utf-8") as f:
                old = f.read().splitlines(True)
            top = next((i for i, line in enumerate(old) if not line.startswith("#")), len(old))
            if any(line.startswith("#") for line in old[top:]):
                raise NameError_("%s: a line with # behind the first script; move it to the top" % short(path))
            head = "".join(old[:top])
        rows_ = ["%s%02X:%04X  %s\n" % ("".join("\n; %s" % c if i == 0 else "; " + c for i, c in enumerate(y + "\n" for y in x.comment)),
                                   at >> 16, at & 0xFFFF, x.name) for at, x in sorted(labels[file].items())]
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(head + "".join(rows_))


def flat(labels):
    return {at: label for found in labels.values() for at, label in found.items()}
