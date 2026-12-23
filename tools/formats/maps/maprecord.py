"""The record of a map: bytes <-> Map. docs/formats/maps.md describes it.

    parse(rom, number) -> Map
    Map.build() -> bytes

A cell holds a block: a triple (BG1 word, BG2 word, attributes). The numbers of the blocks, the addresses in the lists of blocks that can be
cut and the words of the moving parts follow from the cells, so that they are worked out here and stand in no file.
"""
import packing
import romdata as R

TABLE, COUNT = 0xDFFDE7, 127
RAM_END = 0x7FA8                # cells and blocks end here in bank $7F
TILES = 256                     # 16 x 16 tiles that the video memory has room for
HEADER = 13


class MapError(Exception):
    pass


class Map:
    """origin, columns, rows, screens (4 registers), scroll, flags, unused;
    steps, actions: [(y, x, end y, end x, script)], in the coordinates of the larger map;
    palettes [number]; cycles [(byte, count, frames)]; tiles [number]; animated [(group, [(frames, number)])];
    cells [block]; cuts [[block, the one after a cut, ...]]; parts [[State]]"""


class State:
    """What a moving part shows from this state on: wait, x, y, width, height, cells {place in the map: block}.
    Only the cells that change are in `cells`."""

    def __init__(self, wait, x, y, width, height, cells):
        self.wait, self.x, self.y, self.width, self.height, self.cells = wait, x, y, width, height, cells


def address(rom, number):
    return R.long(rom, R.offset(TABLE) + 4 * number)


def sized(data):
    return len(data).to_bytes(2, "little") + bytes(data)


def words(values):
    return b"".join(v.to_bytes(2, "little") for v in values)


def unwords(data):
    return [R.word(data, i) for i in range(0, len(data), 2)]


# ---- stamps: width, height, then a bit for each cell and a word where it is set -----------------------------------------------------

def read_stamp(rom, p):
    """(width, height, [word or None], bytes)"""
    start, width, height, out = p, rom[p], rom[p + 1], []
    p += 2
    bits = left = 0
    for _i in range(width * height):
        if not left:
            bits, left, p = rom[p], 8, p + 1
        if bits & 1:
            out.append(R.word(rom, p))
            p += 2
        else:
            out.append(None)
        bits >>= 1
        left -= 1
    return width, height, out, p - start


def write_stamp(width, height, changes):
    out = bytearray((width, height))
    for i, v in enumerate(changes):
        if i % 8 == 0:
            control = len(out)
            out.append(0)
        if v is not None:
            out[control] |= 1 << i % 8
            out += v.to_bytes(2, "little")
    return bytes(out)


# ---- bytes -> Map ---------------------------------------------------------------------------------------------------------------------

def parse(rom, number):
    """(Map, number of bytes)"""
    columns, parts = packing.read_map(rom, number)
    at = lambda name: rom[parts[name][0]:parts[name][0] + parts[name][1]]           # noqa: E731
    m, h = Map(), at("header")
    m.origin, m.columns, m.rows = (h[0], h[1]), h[2], h[3]
    m.screens, m.scroll, m.flags, m.unused = tuple(h[4:8]), h[8], R.word(h, 9), R.word(h, 11)
    m.steps, m.actions = ([(*d[i:i + 4], R.word(d, i + 4)) for i in range(0, len(d), 6)] for d in (at("stepTriggers"), at("actionTriggers")))
    m.palettes = unwords(at("palettes"))
    d = at("colorCycles")
    m.cycles = [(d[i], d[i + 1], R.signed(d[i + 2])) for i in range(0, len(d), 3)]
    m.tiles, sum_ = [], 0
    for delta in unwords(packing.unpack_block(rom, parts["tileBlocks"][0]).data):
        sum_ = sum_ + delta & 0xFFFF
        m.tiles.append(sum_)
    d, m.animated = at("animatedTiles"), []
    for i in range(at("animatedCount")[0]):
        list_ = R.word(d, 4 * i + 2)
        m.animated.append((d[4 * i], [(d[k], R.word(d, k + 1)) for k in range(list_, list_ + 3 * d[4 * i + 1], 3)]))
    d = at("blockPatches")
    first, base = d[0], 2 * columns * m.rows
    planes = unwords(packing.unpack_block(rom, parts["blocks"][0]).data)
    n = len(planes) // 3
    blocks = list(zip(planes[:n], planes[n:2 * n], planes[2 * n:]))
    if len(set(blocks)) != n:
        raise MapError("map %d: a block is there twice" % number)
    numbers = packing.unpack_block(rom, parts["cells"][0], columns, first).data
    m.cells = [blocks[v] for v in numbers]
    m.cuts, p = [], 1
    while p < len(d):
        p += 1
        chain = []
        while R.word(d, p):
            chain.append(blocks[(R.word(d, p) - base) // 8])
            p += 2
        m.cuts.append(chain)
        p += 2
    # moving parts
    rest, m.parts = parts["rest"][0], []
    end = rest
    for offset in unwords(at("blockAnimations")):
        q, shown, states = rest + offset, {}, []
        for s in range(q + 1, q + 1 + 5 * rom[q], 5):
            width, height, changes, size = read_stamp(rom, rest + R.word(rom, s + 3))
            state = State(rom[s], rom[s + 1], rom[s + 2], width, height, {})
            for i, change in enumerate(changes):
                if change is not None:
                    cell = (state.y + i // width) * columns + state.x + i % width
                    shown[cell] = shown.get(cell, base + 8 * numbers[cell]) ^ change
                    state.cells[cell] = blocks[(shown[cell] - base) // 8]
            states.append(state)
            end = max(end, rest + R.word(rom, s + 3) + size)
        m.parts.append(states)
        end = max(end, q + 1 + 5 * rom[q])
    return m, end - parts["header"][0]


# ---- Map -> bytes ---------------------------------------------------------------------------------------------------------------------

def number_blocks(m):
    """({block: number}, how many can be cut). First those that can be cut, in the order of the lists, then those of the cells, then what
    is left after a cut, then what the moving parts show, each by its first appearance."""
    numbers = {}
    for chain in m.cuts:
        numbers.setdefault(chain[0], len(numbers))
    first = len(numbers)
    for b in m.cells:
        numbers.setdefault(b, len(numbers))
    for chain in m.cuts:
        for b in chain[1:]:
            numbers.setdefault(b, len(numbers))
    for states in m.parts:
        for s in states:
            for b in s.cells.values():
                numbers.setdefault(b, len(numbers))
    return numbers, first


def animated_tiles(m):
    """4 bytes for each tile, a byte $FF, then the lists of pictures; a list that was there already is shared."""
    head, lists, places = b"", b"", {}
    for group, pictures in m.animated:
        data = b"".join(bytes((frames,)) + number.to_bytes(2, "little") for frames, number in pictures)
        if data not in places:
            places[data] = 4 * len(m.animated) + 1 + len(lists)
            lists += data
        head += bytes((group, len(pictures))) + places[data].to_bytes(2, "little")
    return head + b"\xFF" + lists


def build(m, name="map"):
    base = 2 * m.columns * m.rows
    if len(m.cells) != m.columns * m.rows or not (0 < m.columns < 256 and 0 < m.rows < 256):
        raise MapError("%s: %d cells in %d columns and %d rows" % (name, len(m.cells), m.columns, m.rows))
    numbers, first = number_blocks(m)
    if base + 8 * len(numbers) > RAM_END:
        raise MapError("%s: %d cells and %d different blocks need %d bytes of the memory, there are %d" % (
            name, len(m.cells), len(numbers), base + 8 * len(numbers), RAM_END))
    if len(m.tiles) + len(m.animated) > TILES:
        raise MapError("%s: %d tiles, the video memory has room for %d" % (name, len(m.tiles) + len(m.animated), TILES))
    if first > 255:
        raise MapError("%s: %d blocks can be cut, 255 are possible" % (name, first))
    for what, list_, most in (("palettes", m.palettes, 255), ("cycles", m.cycles, 255), ("moving parts", m.parts, 80)):
        if len(list_) > most:
            raise MapError("%s: %d %s, %d are possible" % (name, len(list_), what, most))
    out = bytes((*m.origin, m.columns, m.rows, *m.screens, m.scroll)) + words((m.flags, m.unused))
    for triggers in (m.steps, m.actions):
        out += sized(b"".join(bytes(t[:4]) + t[4].to_bytes(2, "little") for t in triggers))
    out += bytes((len(m.palettes),)) + words(m.palettes)
    out += bytes((len(m.cycles),)) + b"".join(bytes((a, b, c & 0xFF)) for a, b, c in m.cycles)
    out += sized(packing.pack_block(words([(b - a) & 0xFFFF for a, b in zip([0] + m.tiles, m.tiles)])))
    out += bytes((len(m.animated),)) + sized(animated_tiles(m))

    # moving parts: the records, then the stamps; a part shares the stamp of a change with the same change forth or back
    records, stamps, offsets = [], b"", []
    start = sum(1 + 5 * len(states) for states in m.parts)
    for states in m.parts:
        offsets.append(sum(map(len, records)))
        record, shown, places = bytes((len(states),)), {}, {}
        for s in states:
            changes, before, after = [None] * (s.width * s.height), [], []
            for cell, b in s.cells.items():
                old = shown.get(cell, base + 8 * numbers[m.cells[cell]])
                shown[cell] = base + 8 * numbers[b]
                changes[place(cell, s, m.columns)] = old ^ shown[cell]
                before.append((cell, old))
                after.append((cell, shown[cell]))
            key = s.x, s.y, s.width, s.height, frozenset((tuple(before), tuple(after)))
            if not before or key not in places:         # nothing changes (waiting only): a stamp of its own
                places[key] = start + len(stamps)
                stamps += write_stamp(s.width, s.height, changes)
            record += bytes((s.wait, s.x, s.y)) + places[key].to_bytes(2, "little")
        records.append(record)
    out += bytes((len(m.parts),)) + words(offsets)
    out += sized(packing.pack_cell_block([numbers[b] for b in m.cells], m.columns, first))
    out += sized(bytes((first,)) + b"".join(b"\1" + words([base + 8 * numbers[b] for b in chain]) + b"\0\0" for chain in m.cuts))
    out += sized(packing.pack_block(words([b[k] for k in range(3) for b in numbers])))
    return out + b"".join(records) + stamps


def place(cell, s, columns):
    """Where a cell of the map is in a stamp. A stamp may run over the right edge: it goes on at the left, one row further down."""
    dx, dy = cell % columns - s.x, cell // columns - s.y
    if dx < 0:
        dx, dy = dx + columns, dy - 1
    return dy * s.width + dx
