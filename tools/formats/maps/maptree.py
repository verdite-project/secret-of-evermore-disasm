"""The asset tree of the maps and the ranges of db/assets/maps.txt.

    map_00/ ... map_7E/     mapfiles.py, mapviews.py
    attributes.png          the tiles of the attribute layers
    places.txt              which map lies in which range
    names.txt               the names at EC:8000, by the alphabet; nothing reads them
    spare.txt               old bytes in the range that maps go to when they no longer fit
"""
import collections
import functools
import os
import re

import mapfiles as F
import maprecord as M
import romdata as R

MANIFEST = os.path.join(R.ROOT, "db", "assets", "maps.txt")
Range = collections.namedtuple("Range", "name address size")
BIN = r"([0-9A-F]{2}:[0-9A-F]{4})\s+\+\$([0-9A-F]+)\s+\{build\}/assets/maps/(\w+)\.bin"
LIST, NAMES, OFFSETS, SPARE = "list", "names", "name_offsets", "spare"
TILE_COUNT, PALETTE_COUNT = 6688, 365


@functools.cache
def ranges():
    with open(MANIFEST, encoding="utf-8") as f:
        found = [re.match(BIN, line) for line in f]
    return [Range(m[3], R.parse_snes(m[1]), int(m[2], 16)) for m in found if m]


def at(address, size):
    p = R.offset(address)
    return R.rom()[p:p + size]


def holders():
    """The ranges that hold maps in the original."""
    return [r for r in ranges() if r.name not in (LIST, NAMES, OFFSETS, SPARE)]


@functools.cache
def places():
    """{name of a range: [number of a map]} of the ROM."""
    out = {r.name: [] for r in holders()}
    for number in sorted(range(M.COUNT), key=lambda n: R.offset(M.address(R.rom(), n))):
        where = R.canonical(M.address(R.rom(), number))
        out[next(r.name for r in holders() if r.address <= where < r.address + r.size)].append(number)
    return out


def names():
    """The names, and the bytes that they fill."""
    r = next(r for r in ranges() if r.name == NAMES)
    return at(r.address, r.size).rstrip(b"\0").decode("latin-1").split("\0")


def hex_text(data):
    return "\n".join(data[i:i + 32].hex(" ") for i in range(0, len(data), 32)) + "\n"


def write_lists(directory):
    text = ["# The maps in the order of the ROM. A map that no longer fits into its range goes to the range `spare`."]
    text += ["%-10s %s" % (name, " ".join("%02X" % n for n in list_)) for name, list_ in places().items()]
    F.write(os.path.join(directory, "places.txt"), "\n".join(text) + "\n")
    F.write(os.path.join(directory, "names.txt"), "\n".join(names()) + "\n")
    r = next(r for r in ranges() if r.name == SPARE)
    F.write(os.path.join(directory, "spare.txt"), "# What the range `spare` holds besides maps.\n" + hex_text(at(r.address, r.size)))


def lines(path):
    try:
        with open(path, encoding="utf-8") as f:
            return [t for t in (line.split("#")[0].strip() for line in f) if t]
    except OSError as e:
        raise M.MapError(str(e))


def check(m, name):
    for number in m.tiles + [n for _g, pictures in m.animated for _f, n in pictures]:
        if not 0 <= number < TILE_COUNT:
            raise M.MapError("%s: there is no background tile %d" % (name, number))
    for number in m.palettes:
        if not 0 <= number < PALETTE_COUNT:
            raise M.MapError("%s: there is no palette %d" % (name, number))


class Tree:
    """An asset tree, built: bins {range: bytes}, fields {range: [(offset, (start of a range, offset in it), form)]}, moved [map]."""

    def __init__(self, directory):
        scripts = F.Scripts(os.path.join(os.path.dirname(os.path.abspath(directory)), "script"))
        self.maps, stored = {}, {}
        for number in range(M.COUNT):
            m = self.maps[number] = F.read_map(os.path.join(directory, F.folder(number)), scripts)
            check(m, F.folder(number))
            stored[number] = M.build(m, F.folder(number))
        self.bins, self.moved, where, known = {}, [], {}, {r.name: r for r in ranges()}
        order = {}
        for line in lines(os.path.join(directory, "places.txt")):
            name, *list_ = line.split()
            order[name] = [int(n, 16) for n in list_]
        if set(order) - {SPARE} != set(places()) or sorted(n for l in order.values() for n in l) != list(range(M.COUNT)):
            raise M.MapError("places.txt: needs each range and each map once")
        spare = order.pop(SPARE, [])
        for name, list_ in order.items():
            over = sum(len(stored[n]) for n in list_) - known[name].size
            while over > 0:
                enough = [n for n in list_ if len(stored[n]) >= over]
                gone = min(enough, key=lambda n: len(stored[n])) if enough else max(list_, key=lambda n: len(stored[n]))
                list_.remove(gone)
                over -= len(stored[gone])
                self.moved.append(gone)
            self.bins[name] = self._lay(name, list_, stored, where)
        maps = self._lay(SPARE, spare + self.moved, stored, where)
        old = bytes.fromhex(" ".join(lines(os.path.join(directory, "spare.txt"))))
        self.over = max(0, len(maps) - known[SPARE].size)
        self.bins[SPARE] = maps + old[len(maps):]
        self.bins[NAMES], starts = b"", []
        with open(os.path.join(directory, "names.txt"), encoding="utf-8") as f:
            names_ = f.read().splitlines()
        for name in names_:
            starts.append(len(self.bins[NAMES]))
            self.bins[NAMES] += name.encode("latin-1") + b"\0"
        self.bins[OFFSETS] = M.words(starts)
        table, fields = b"", []
        for number in range(M.COUNT):
            name, offset = where[number]
            start = known[name].address
            fields.append((4 * number, (start, offset), "ptr24"))
            # the upper half of a bank is written as 80-AF, as in the original
            table += (start + offset - (0x400000 if start & 0x8000 else 0)).to_bytes(4, "little")
        self.bins[LIST], self.fields = table, {LIST: fields}

    @staticmethod
    def _lay(name, list_, stored, where):
        blob = b""
        for n in list_:
            where[n] = name, len(blob)
            blob += stored[n]
        return blob
