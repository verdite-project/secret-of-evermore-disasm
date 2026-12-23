"""The event scripts in the ROM: where they are, what starts them, what they are called.

Linear addresses: the upper halves of the banks D2-DB one behind the other, 0 is D2:8000 (seen by the game at 92:8000).
"""
import bisect
import collections
import os

import scriptlang as L
import scriptnames as N

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
MANIFEST = os.path.join(ROOT, "db", "assets", "script.txt")

FIRST_BANK, BANKS, HALF = 0xD2, 10, 0x8000
MAPS = 127                                      # map records: 5 bytes each
MAP_HEADERS = 0x1FFDE7                          # DF:FDE7: a pointer for each map
TILES, TILE_COUNT = 0x2E0000, 6688              # EE:0000: the addresses of the background tiles, which stand behind the scripts of a bank
LISTS = 13                                      # in a map header: the areas to step on, then those to look at
Header = collections.namedtuple("Header", "table maps numbered startup first")


class Rom:
    def __init__(self, rom):
        self.rom = rom
        first = (FIRST_BANK & 0x3F) << 16
        self.data = b"".join(rom[first + (i << 16) + HALF:first + (i + 1 << 16)] for i in range(BANKS))
        self.header = Header(self.word(0), self.word(10), self.word(8), self.long(12), self.long(self.word(0)))
        h = self.header
        self.map_scripts = [self.long(h.maps + 5 * i + 2) for i in range(MAPS)]
        self.table = [self.long(h.table + i) for i in range(0, self.table_end() - h.table, 3)]
        self.split = h.numbered // 3            # from here on the entries are scripts with a number

    def table_end(self):
        """The table ends where the first script starts."""
        end, p = 1 << 24, self.header.table
        while p < end:
            end = min(end, self.long(p))
            p += 3
        return end

    def first_tile(self, v):
        """Linear address of the first background tile at or behind v."""
        if not hasattr(self, "tiles"):
            t = (linear(int.from_bytes(self.rom[i:i + 3], "little")) for i in range(TILES, TILES + 3 * TILE_COUNT, 3))
            self.tiles = sorted({x for x in t if x is not None} | {len(self.data)})
        return self.tiles[bisect.bisect_left(self.tiles, v)]

    def word(self, a):
        return self.data[a] | self.data[a + 1] << 8

    def long(self, a):
        return self.word(a) | self.data[a + 2] << 16

    def areas(self, m):
        """[(kind, number in its list, index into the table)] of the areas of map m."""
        p = int.from_bytes(self.rom[MAP_HEADERS + 4 * m:MAP_HEADERS + 4 * m + 3], "little")
        p = (p >> 16 & 0x3F) << 16 | p & 0xFFFF
        if not p:
            return []
        out, p = [], p + LISTS
        for kind in ("step", "look"):
            size = self.rom[p] | self.rom[p + 1] << 8
            p += 2
            out += [(kind, i // 6, (self.rom[p + i + 4] | self.rom[p + i + 5] << 8) // 3) for i in range(0, size, 6)]
            p += size
        return out


def places(rom, m):
    """[(index into the table, automatic name, kind, x0, x1, y0, y1)] of the areas of map m: first and last place in units of 8 pixels, as the
    commands of the scripts count them."""
    p = int.from_bytes(rom.rom[MAP_HEADERS + 4 * m:MAP_HEADERS + 4 * m + 3], "little")
    p = (p >> 16 & 0x3F) << 16 | p & 0xFFFF
    if not p:
        return []
    ox, oy, out = rom.rom[p], rom.rom[p + 1], []
    p += LISTS
    for kind in ("step", "look"):
        size = rom.rom[p] | rom.rom[p + 1] << 8
        p += 2
        for i in range(0, size, 6):
            y0, x0, y1, x1 = rom.rom[p + i:p + i + 4]
            index = (rom.rom[p + i + 4] | rom.rom[p + i + 5] << 8) // 3
            out.append((index, "map_%02X_%s_%02d" % (m, kind, i // 6), kind, 2 * (x0 - ox), 2 * (x1 - ox) - 1, 2 * (y0 - oy), 2 * (y1 - oy) - 1))
        p += size
    return out


def address(v):
    """ROM address of a linear address."""
    return FIRST_BANK + (v >> 15) << 16 | HALF | v & 0x7FFF


def linear(a):
    """Linear address of a ROM address, None outside."""
    bank = (a >> 16 | 0xC0) - FIRST_BANK
    return bank << 15 | a & 0x7FFF if 0 <= bank < BANKS and a & HALF else None


def given():
    """{linear address: name} of db/script/labels/."""
    return {linear(at): label.name for at, label in N.flat(N.read_labels()).items()}


def table_names(rom, automatic=False):
    """A name for each entry of the table: the given one, else the area that starts it, or its number."""
    own = {} if automatic else given()
    names = [None] * len(rom.table)
    for m in range(MAPS):
        for kind, i, index in rom.areas(m):
            if index < rom.split and names[index] is None:
                names[index] = "map_%02X_%s_%02d" % (m, kind, i)
    return [own.get(rom.table[i]) or n or ("script_%03X" % (i - rom.split) if i >= rom.split else "area_%04d" % i) for i, n in enumerate(names)]


def entries(rom, automatic=False):
    """[(linear address, name)] of all scripts that a table names, in the order of the tables. automatic: without the given names."""
    own = {} if automatic else given()
    return ([(rom.header.startup, own.get(rom.header.startup, "startup"))] +
            [(v, own.get(v, "map_%02X_enter" % m)) for m, v in enumerate(rom.map_scripts) if v] + list(zip(rom.table, table_names(rom, automatic))))


def names_now(rom):
    """{automatic name: name it has now} of all scripts that a table names."""
    return {a: b for (_v, a), (_w, b) in zip(entries(rom, True), entries(rom))}


Walked = collections.namedtuple("Walked", "commands refs")


def targets(command, rom):
    """[(kind, linear address)] of the places a command names: "jump", "call", or "table" for an entry of the table."""
    for a in command.args:
        if isinstance(a, tuple) and a[0] == "to":
            kind, v = a[1], a[2]
            if kind.startswith("jump"):
                yield "jump", v
            elif kind in ("num8", "num16", "script"):
                index = table_index(kind, v, rom)
                if index is not None and not (kind == "script" and nothing(command)):
                    yield "table", rom.table[index]
            else:
                yield "call", v


def nothing(command):
    """on_event without an event: takes the script away; its word names no script."""
    return command.number == 0x3F and command.args[1] == 0


def table_index(kind, v, rom):
    """Index into the table for the bytes of num8, num16, script; None when they name no entry."""
    if kind == "num8":
        return v + rom.split
    return v // 3 if v % 3 == 0 and v // 3 < len(rom.table) else None


def walk(rom):
    """All commands that can be reached from the tables: {address: Command}, {target: {(kind, address of the command)}}."""
    commands, refs = {}, collections.defaultdict(set)
    work = [v for v, _n in entries(rom)]
    while work:
        p = work.pop()
        while p not in commands:
            c = commands[p] = L.decode(rom.data, p)
            for kind, v in targets(c, rom):
                refs[v].add((kind, p))
                work.append(v)
            if L.ends(c):
                break
            p = c.next
    return Walked(commands, refs)


Range = collections.namedtuple("Range", "start end name")


def ranges(path=MANIFEST):
    """The files of the codec, from the manifest: [Range]; the one that starts at 0 is the tables."""
    out = []
    with open(path, encoding="utf-8") as f:
        lines = f.read().splitlines()
    for line in lines:
        t = line.split()
        if t and t[0][0] not in "#!":
            v = linear(int(t[0].replace(":", ""), 16))
            out.append(Range(v, v + int(t[1].lstrip("+$"), 16), os.path.basename(t[2])[:-4]))
    return sorted(out)


def find(ranges_, v):
    """The range with the linear address v, or None."""
    i = bisect.bisect_right([r.start for r in ranges_], v) - 1
    return ranges_[i] if i >= 0 and v < ranges_[i].end else None
