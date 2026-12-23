"""The packings of Secret of Evermore: unpack, and pack as the original tools did.

    python tools/formats/packing.py verify          # packs every block of the ROM again and compares
    python tools/formats/packing.py list [KIND]     # one line per block: kind, number, address, stored size, unpacked size
    python tools/formats/packing.py blocks          # the places where blocks lie, with totals

The formats, the readers in the game and the rules of the packers are described in docs/formats/packing.md.

    unpack_block(data, p, columns=0, first=0) -> Unpacked      a block with a header (CC:988D)
    pack_lz(data) -> bytes                                     type 3, without the header
    pack_cells(numbers, columns, first) -> bytes               type 7, without the header
    pack_block(data, plain=False) -> bytes                     header + the shorter one of type 0 and type 3
    unpack_tiles(data, p) -> (64 words, stored size)           four background tiles (CC:C88C)
    pack_tiles(words, animated=False) -> bytes
    unpack_picture(data, p, size) -> (bytes, stored size)      sprite picture (C0:96FE, C0:A4B5)
    pack_picture(data) -> (bytes, packed?)
"""
import collections
import pathlib
import sys

Unpacked = collections.namedtuple("Unpacked", "kind data size")     # type, unpacked bytes or block numbers, stored size

RAW, LZ, CELLS = 0, 3, 7
RING = 4096             # ring buffer of type 3
LONGEST = 17            # longest copy
ROOT = RING             # node above the root of the search tree; node 0 means none


class PackError(ValueError):
    pass


class BitReader:
    """Bits from the highest of each byte on."""

    def __init__(self, data, p):
        self.data, self.p, self.acc, self.left = data, p, 0, 0

    def take(self, count):
        while self.left < count:
            self.acc = self.acc << 8 | self.data[self.p]
            self.p += 1
            self.left += 8
        self.left -= count
        value = self.acc >> self.left
        self.acc &= (1 << self.left) - 1
        return value


class BitWriter:
    def __init__(self):
        self.out, self.acc, self.count = bytearray(), 0, 0

    def put(self, value, count):
        self.acc = self.acc << count | value
        self.count += count
        while self.count >= 8:
            self.count -= 8
            self.out.append(self.acc >> self.count)
            self.acc &= (1 << self.count) - 1

    def finish(self):
        if self.count:
            self.put(0, 8 - self.count)
        return bytes(self.out)


# ---- type 3: LZSS with a ring of 4 KB ------------------------------------------------------------------------------------

def unpack_lz(data, p):
    bits, start = BitReader(data, p), p
    ring, at, out = bytearray(RING), 1, bytearray()
    while True:
        if bits.take(1):
            run = (bits.take(8),)
        else:
            source = bits.take(12)
            if source == 0:
                return bytes(out), bits.p - start
            run = range(source, source + bits.take(4) + 2)
        for item in run:
            value = item if len(run) == 1 else ring[item % RING]
            out.append(value)
            ring[at] = value
            at = (at + 1) % RING


class SearchTree:
    """Binary tree of the strings that start in the ring, ordered by their first 17 bytes."""

    def __init__(self):
        self.parent, self.smaller, self.larger = ([0] * (RING + 1) for _ in range(3))

    def _hang(self, old, new, first, second):
        """`new` takes the place of `old` below its parent. The order in which the two sides are asked matters when node 0, which
        stands for "none", is taken out after the ring went round: the packer did that too."""
        above = self.parent[old]
        (first if first[above] == old else second)[above] = new
        self.parent[new] = above
        self.parent[old] = 0

    def replace(self, old, new):
        self._hang(old, new, self.smaller, self.larger)
        self.smaller[new], self.larger[new] = self.smaller[old], self.larger[old]
        self.parent[self.smaller[new]] = self.parent[self.larger[new]] = new

    def remove(self, node):
        if not self.parent[node]:
            return
        if not self.larger[node]:
            self._hang(node, self.smaller[node], self.larger, self.smaller)
        elif not self.smaller[node]:
            self._hang(node, self.larger[node], self.larger, self.smaller)
        else:
            heir = self.smaller[node]
            while self.larger[heir]:
                heir = self.larger[heir]
            self.remove(heir)
            self.replace(node, heir)

    def add(self, node, ring):
        """Hang the string at `node` into the tree; returns the longest match met on the way down (length, place)."""
        if node == 0:                       # its number is the end mark
            return 0, 0
        mine = ring[node:node + LONGEST]
        other, best, place = self.larger[ROOT], 0, 0
        while True:
            theirs = ring[other:other + LONGEST]
            if theirs == mine:
                self.replace(other, node)
                return LONGEST, other
            same = 0
            while mine[same] == theirs[same]:
                same += 1
            if same >= best:                # of equally long ones the last met
                best, place = same, other
            side = self.larger if mine[same] > theirs[same] else self.smaller
            if not side[other]:
                side[other] = node
                self.parent[node] = other
                self.smaller[node] = self.larger[node] = 0
                return best, place
            other = side[other]


def pack_lz(data):
    ring = bytearray(RING + LONGEST)        # its first bytes once more behind the end
    tree, bits = SearchTree(), BitWriter()

    def store(place, value):
        ring[place] = value
        if place < LONGEST:
            ring[RING + place] = value

    ahead = min(LONGEST, len(data))
    for i in range(ahead):
        store(1 + i, data[i])
    following = iter(data[ahead:])
    at, length, place = 1, 0, 0
    tree.larger[ROOT], tree.parent[1] = 1, ROOT
    while ahead:
        length = min(length, ahead)
        if length < 2:
            bits.put(1, 1)
            bits.put(ring[at], 8)
            length = 1
        else:
            bits.put(0, 1)
            bits.put(place, 12)
            bits.put(length - 2, 4)
        for _ in range(length):
            new = (at + LONGEST) % RING
            tree.remove(new)
            value = next(following, None)
            if value is None:
                ahead -= 1
            else:
                store(new, value)
            at = (at + 1) % RING
            if ahead:
                length, place = tree.add(at, ring)
    bits.put(0, 13)
    return bits.finish()


# ---- type 7: map cells ---------------------------------------------------------------------------------------------------

class CellModel:
    """What the coder expects next: for each block number the two numbers last seen below it and right of it."""

    def __init__(self, columns, first):
        self.columns, self.new = columns, first
        self.width, self.limit = first.bit_length(), 1 << first.bit_length()
        self.below, self.right = {}, {}
        self.cells = []

    def guesses(self):
        i = len(self.cells)
        above = self.cells[i - self.columns] if i >= self.columns else 0
        left = self.cells[-1] if i else 0
        b, r = self.below.get(above, (above, above)), self.right.get(left, (left, left))
        return b[0], r[0], b[1], r[1]

    def add(self, number):
        i = len(self.cells)
        if i >= self.columns:
            self._note(self.below, self.cells[i - self.columns], number)
        self._note(self.right, self.cells[-1] if i else 0, number)
        self.cells.append(number)

    def take_new(self):
        self.new += 1
        if self.new & self.limit:
            self.limit <<= 1
            self.width += 1
        return self.new - 1

    @staticmethod
    def _note(table, key, number):
        first, second = table.get(key, (key, key))
        table[key] = number, second if second == number else first


# guess below, right, second below, second right: value and number of bits
GUESS_CODES = ((1, 1), (0b000, 3), (0b00100, 5), (0b00101, 5))


def unpack_cells(data, p, count, columns, first):
    bits, model = BitReader(data, p), CellModel(columns, first)
    while len(model.cells) < count:
        if bits.take(1):
            number = model.guesses()[0]
        elif bits.take(1):
            number = bits.take(model.width)
        elif not bits.take(1):
            number = model.guesses()[1]
        elif bits.take(1):
            number = model.take_new()
        else:
            number = model.guesses()[2 + bits.take(1)]
        model.add(number)
    return model.cells, bits.p - p


def pack_cells(numbers, columns, first):
    bits, model = BitWriter(), CellModel(columns, first)
    for number in numbers:
        if number == model.new:
            bits.put(0b0011, 4)
            model.take_new()
        else:
            guesses = model.guesses()
            if number in guesses:
                bits.put(*GUESS_CODES[guesses.index(number)])
            elif number < model.new:
                bits.put(0b01, 2)
                bits.put(number, model.width)
            else:
                raise PackError("block %d is used before block %d" % (number, model.new))
        model.add(number)
    return bits.finish()


# ---- blocks with a header --------------------------------------------------------------------------------------------------

def unpack_block(data, p, columns=0, first=0):
    kind, size = data[p], data[p + 1] | data[p + 2] << 8
    if kind == RAW:
        return Unpacked(kind, data[p + 3:p + 3 + size], 3 + size)
    if kind == LZ:
        out, used = unpack_lz(data, p + 3)
        if len(out) != size:
            raise PackError("%06X: %d bytes instead of %d" % (p, len(out), size))
        return Unpacked(kind, out, 3 + used)
    if kind == CELLS:
        cells, used = unpack_cells(data, p + 3, size // 2, columns, first)
        return Unpacked(kind, cells, 3 + used)
    raise PackError("%06X: block of type %d" % (p, kind))


def _header(kind, size):
    return bytes((kind,)) + size.to_bytes(2, "little")


def pack_block(data, plain=False):
    """plain: store it as it is, as was done with the colours of the world map."""
    packed = _header(LZ, len(data)) + pack_lz(data)
    if len(packed) < len(data) and not plain:
        return packed
    return _header(RAW, len(data)) + data


def pack_cell_block(numbers, columns, first):
    return _header(CELLS, 2 * len(numbers)) + pack_cells(numbers, columns, first)


# ---- four background tiles -------------------------------------------------------------------------------------------------

CONSTANTS = 0x0000, 0x00FF, 0xFF00, 0xFFFF      # commands 0-3
HALF, WORDS = 32, 64


def _word(data, p):
    return data[p] | data[p + 1] << 8


def unpack_tiles(data, p):
    if data[p] < 0x80:
        return _unpack_plain_tiles(data, p)
    commands = p + 1
    q = p + (data[p] & 0x7F)
    high, control, left, last, out = True, 0, 0, 0, []

    def nibble():
        nonlocal high, commands
        value = data[commands] >> 4 if high else data[commands] & 15
        commands += not high
        high = not high
        return value

    while len(out) < WORDS:
        if not left:
            control, left, q = data[q], 8, q + 1
        left -= 1
        times = 1
        if not control >> left & 1:
            last, q = _word(data, q), q + 2
        else:
            command = nibble()
            if command < 4:
                last = CONSTANTS[command]
            elif 9 <= command <= 11:
                times = command - 8
            elif command == 12:
                times = nibble() + 4
            else:
                b, q = data[q], q + 1
                last = {4: b, 5: 0xFF00 | b, 6: b << 8, 7: b << 8 | 0xFF, 8: b << 8 | b, 13: b << 8 | last & 0xFF,
                        14: last & 0xFF00 | b, 15: (b ^ 0xFF) << 8 | b}[command]
        out += [last] * times
    return out, q - p


def _unpack_plain_tiles(data, p):
    count, q, out = (data[p] & 0x3F) + 1, p + 1, []
    if data[p] & 0x40:
        run, q = data[q], q + 1
        if run & 0x80:
            out, q = [_word(data, q)] * (run & 0x3F), q + 2
        else:
            out = [0] * run
    out += [_word(data, q + 2 * i) for i in range(count)]
    return out + [out[-1]] * (WORDS - len(out)), q + 2 * count - p


def _command(word, last):
    """Command and data bytes for a word that is no repetition; None = as it is."""
    low, high = word & 0xFF, word >> 8
    if word in CONSTANTS:
        return CONSTANTS.index(word), ()
    for command, fits, b in ((4, high == 0, low), (5, high == 0xFF, low), (6, low == 0, high), (7, low == 0xFF, high),
                             (8, low == high, low), (15, low ^ high == 0xFF, low), (13, low == last & 0xFF, high),
                             (14, high == last >> 8, low)):
        if fits:
            return command, (b,)
    return None, (low, high)


def _pack_coded_tiles(words):
    nibbles, stream, control, left, last, i = [], bytearray(), 0, 0, 0, 0
    while i < WORDS:
        times, end = 0, min(i + 19, (i // HALF + 1) * HALF)
        while i + times < end and words[i + times] == last:
            times += 1
        if not left:
            control, left = len(stream), 8
            stream.append(0)
        left -= 1
        if times:
            nibbles += [8 + times] if times < 4 else [12, times - 4]
            stream[control] |= 1 << left
        else:
            command, data = _command(words[i], last)
            if command is not None:
                nibbles.append(command)
                stream[control] |= 1 << left
            stream += bytes(data)
        last = words[i]
        i += times or 1
    nibbles += [0] * (len(nibbles) % 2)
    commands = bytes(a << 4 | b for a, b in zip(nibbles[::2], nibbles[1::2]))
    return bytes((0x80 | len(commands) + 1,)) + commands + bytes(stream)


def _run(words, limit):
    n = 1
    while n < limit and words[n] == words[0]:
        n += 1
    return n


def _pack_plain_tiles(words):
    def raw(some):
        return b"".join(word.to_bytes(2, "little") for word in some)
    end = WORDS + 1 - _run(words[::-1], WORDS)          # the last word that differs from its successors, and one of them
    forms = [bytes((end - 1,)) + raw(words[:end])]
    lead = _run(words, HALF)
    if 1 < lead < end:
        run = bytes((lead,)) if words[0] == 0 else bytes((0x80 | lead,)) + raw(words[:1])
        forms.append(bytes((0x40 | end - lead - 1,)) + run + raw(words[lead:end]))
    return min(forms, key=len)


def pack_tiles(words, animated=False):
    """animated: the block belongs to a tile animation, which copies it by DMA, so that it must be stored as it is."""
    if animated:
        return bytes((WORDS - 1,)) + b"".join(word.to_bytes(2, "little") for word in words)
    return min(_pack_plain_tiles(words), _pack_coded_tiles(words), key=len)


# ---- sprite pictures -------------------------------------------------------------------------------------------------------

def unpack_picture(data, p, size):
    out, q = bytearray(), p
    while len(out) < size:
        zero, q = data[q], q + 1
        for bit in range(8):
            if zero >> bit & 1:
                out += b"\0\0"
            else:
                out += data[q:q + 2]
                q += 2
    return bytes(out), q - p


def pack_picture(data):
    out = bytearray()
    for row in range(0, len(data), 16):
        words = [data[row + i:row + i + 2] for i in range(0, 16, 2)]
        out.append(sum(1 << i for i, word in enumerate(words) if word == b"\0\0"))
        out += b"".join(word for word in words if word != b"\0\0")
    return (bytes(out), True) if len(out) < len(data) else (bytes(data), False)


# ---- where they lie --------------------------------------------------------------------------------------------------------

MAP_TABLE, MAP_COUNT = 0xDFFDE7, 127
TILE_TABLE, TILE_COUNT = 0xEE0000, 6688
PICTURES = (("picture16", 0xEC0000, 4854, 128, 0xD9), ("picture8", 0xD80000, 6265, 32, 0xD1))
SINGLE = (("splash", 0xC60100), ("splash", 0xC6174D), ("splash", 0xC619ED), ("perspective", 0xC51800))
WORLD_MAP = 0xC537DA    # three blocks, each with its length in front: tiles, colours, map
WORLD_COLORS = 1        # not packed, although type 3 would be shorter

Place = collections.namedtuple("Place", "kind number offset packed unpacked same")


def offset(address):
    return address & 0x3FFFFF


def read_map(rom, number):
    """Offsets of the parts of a map: dict name -> (offset, size); docs/scene.md."""
    entry = offset(MAP_TABLE) + 4 * number
    p = offset(int.from_bytes(rom[entry:entry + 3], "little"))
    parts = {"header": (p, 13)}
    columns, p = rom[p + 2], p + 13

    def sized(name):
        nonlocal p
        size = _word(rom, p)
        parts[name] = p + 2, size
        p += 2 + size

    def counted(name, record):
        nonlocal p
        parts[name] = p + 1, record * rom[p]
        p += 1 + record * rom[p]
    sized("stepTriggers")
    sized("actionTriggers")
    counted("palettes", 2)
    counted("colorCycles", 3)
    sized("tileBlocks")
    parts["animatedCount"] = p, 1
    p += 1
    sized("animatedTiles")
    counted("blockAnimations", 2)
    sized("cells")
    sized("blockPatches")
    sized("blocks")
    parts["rest"] = p, 0
    return columns, parts


def animated_blocks(rom):
    """Numbers of the tile blocks that the tile animations of the maps use."""
    used = set()
    for number in range(MAP_COUNT):
        parts = read_map(rom, number)[1]
        base = parts["animatedTiles"][0]
        for tile in range(rom[parts["animatedCount"][0]]):
            frames, list_ = rom[base + 4 * tile + 1], base + _word(rom, base + 4 * tile + 2)
            used.update(_word(rom, list_ + 3 * i + 1) for i in range(frames))
    return used


def places(rom):
    """Every packed block that the tables of the ROM lead to."""
    def block(kind, number, p, plain=False):
        data = unpack_block(rom, p)
        again = pack_block(data.data, plain)
        return Place(kind, number, p, data.size, len(data.data), again == rom[p:p + data.size])

    for number in range(MAP_COUNT):
        columns, parts = read_map(rom, number)
        for kind in "tileBlocks", "cells", "blocks":
            p, size = parts[kind]
            if kind == "cells":
                first = rom[parts["blockPatches"][0]]
                data = unpack_block(rom, p, columns, first)
                again = pack_cell_block(data.data, columns, first)
                yield Place(kind, number, p, size, 2 * len(data.data), again == rom[p:p + size])
            else:
                yield block(kind, number, p)._replace(packed=size)
    for number, (kind, address) in enumerate(SINGLE):
        yield block(kind, number, offset(address))
    p = offset(WORLD_MAP)
    for number in range(3):
        yield block("worldMap", number, p + 2, number == WORLD_COLORS)
        p += 2 + _word(rom, p)
    animated = animated_blocks(rom)
    for number in range(TILE_COUNT):
        entry = offset(TILE_TABLE) + 3 * number
        p = offset(int.from_bytes(rom[entry:entry + 3], "little"))
        words, size = unpack_tiles(rom, p)
        yield Place("tiles", number, p, size, 2 * WORDS, pack_tiles(words, number in animated) == rom[p:p + size])
    for kind, table, count, length, bank in PICTURES:
        for number in range(count):
            entry = offset(table) + 3 * number
            if rom[entry:entry + 3] == b"\0\0\0":       # number without a picture
                continue
            flag = rom[entry + 2] >> 7
            p = offset(bank + (rom[entry + 2] & 0x7F) << 16) | _word(rom, entry)
            data, size = unpack_picture(rom, p, length) if flag else (rom[p:p + length], length)
            again, packed = pack_picture(data)
            yield Place(kind, number, p, size, length, packed == flag and again == rom[p:p + size])


def main(argv):
    command = argv[1] if len(argv) > 1 else ""
    if command not in ("verify", "list", "blocks"):
        print(__doc__)
        return 2
    rom = (pathlib.Path(__file__).resolve().parents[2] / "baserom.sfc").read_bytes()
    totals, bad = {}, 0
    for place in places(rom):
        if command == "list" and (len(argv) < 3 or argv[2] == place.kind):
            print("%-11s %5d  %06X %6d %6d" % (place.kind, place.number, 0xC00000 + place.offset, place.packed, place.unpacked))
        count = totals.setdefault(place.kind, [0, 0, 0, 0])
        for i, value in enumerate((1, place.same, place.packed, place.unpacked)):
            count[i] += value
        if not place.same:
            bad += 1
            if command == "verify" and bad < 20:
                print("differs: %s %d at %06X" % (place.kind, place.number, 0xC00000 + place.offset))
    if command != "list":
        totals["all"] = [sum(row[i] for row in totals.values()) for i in range(4)]
        print("%-11s %7s %10s %10s %10s" % ("kind", "blocks", "identical", "stored", "unpacked"))
        for kind, row in totals.items():
            print("%-11s %7d %10d %10d %10d" % (kind, *row))
    return 1 if bad and command == "verify" else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
