"""The graphics as files and back. docs/formats/graphics.md describes the files.

    extract(directory)          writes the tree
    Tree(directory).bins        {name of a range: its bytes}
    Tree(directory).lists       {name of a list: [(offset in the list, start of the range, offset in the range, form)]}
"""
import collections
import functools
import os
import re

import gfxlayout as L
import packing
import romdata as R
import spritecolors
from snesdis.codec import palette as colortext
from snesdis.codec import png, tiles as sheets

ROWS = 16                   # palettes in a sheet, of 16 colours each


class GfxError(Exception):
    pass


def write_text(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def read_text(path):
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except OSError as e:
        raise GfxError(str(e))


def read_png(path, width, height):
    try:
        w, h, pixels, _palette, _text = png.read(path)
    except (OSError, ValueError) as e:
        raise GfxError("%s: %s" % (path, e))
    if (w, h) != (width, height):
        raise GfxError("%s: %d x %d dots instead of %d x %d" % (path, w, h, width, height))
    return pixels


def at(rom, address, size):
    return rom[R.offset(address):R.offset(address) + size]


# ---- which palette a numbered picture is shown with ------------------------------------------------------------------------------

@functools.cache
def tile_palettes():
    """{number of a background tile: Counter of palettes (numbers of the list at DC:C322)}, from the maps that use it."""
    rom, out = R.rom(), collections.defaultdict(collections.Counter)
    for number in range(packing.MAP_COUNT):
        _columns, parts = packing.read_map(rom, number)
        p, size = parts["palettes"]
        palettes = [R.word(rom, p + i) for i in range(0, size, 2)]
        for tile, palette, _animated in map_tiles(rom, parts):
            if 0 < palette <= len(palettes):
                out[tile][palettes[palette - 1]] += 1
    return dict(out)


def map_tiles(rom, parts):
    """(number of a tile, palette row, animated) for every tile word of the blocks of a map."""
    deltas = packing.unpack_block(rom, parts["tileBlocks"][0]).data
    numbers, sum_ = [], 0
    for i in range(0, len(deltas), 2):
        sum_ = sum_ + R.word(deltas, i) & 0xFFFF
        numbers.append((sum_,))
    base, still = parts["animatedTiles"][0], len(numbers)
    for t in range(rom[parts["animatedCount"][0]]):
        list_ = base + R.word(rom, base + 4 * t + 2)
        numbers.append(tuple(R.word(rom, list_ + 3 * i + 1) for i in range(rom[base + 4 * t + 1])))
    blocks = packing.unpack_block(rom, parts["blocks"][0]).data
    for i in range(0, len(blocks) // 3 * 2, 2):
        word = R.word(blocks, i)
        k = (word >> 5 & 31) * 8 + (word >> 1 & 15)
        if k < len(numbers):
            for n in numbers[k]:
                yield n, word >> 10 & 7, k >= still


def palettes_of(which):
    if which == "tiles":
        return tile_palettes()
    size = 16 if which == "sprites16" else 8
    return {n: c for (s, n), c in spritecolors.picture_palettes().items() if s == size}


def palette_name(which, palette):
    return "%03d" % palette if which == "tiles" else "D0:%04X" % palette


def palette_colors(rom, which, palette):
    return R.rgb_row(rom, R.offset(0xDCC322) + 32 * palette if which == "tiles" else 0x100000 | palette)


def choose(numbers, known):
    """At most 16 palettes for the pictures of a sheet: ([palette or None for grey], {number: row}). A picture has the palette it has
    most often among those chosen; those are chosen that serve the most pictures not yet served."""
    left = {n: known[n] for n in numbers if n in known}
    grey = len(left) < len(numbers)
    rows = []
    while left and len(rows) < ROWS - grey:
        votes = collections.Counter(p for c in left.values() for p in c)
        best = min(votes, key=lambda p: (-votes[p], p))
        rows.append(best)
        left = {n: c for n, c in left.items() if best not in c}
        grey = grey or bool(left) and len(rows) == ROWS - 1
    rows += [None] * bool(grey)
    row = {}
    for n in numbers:
        mine = [p for p in rows if p is not None and p in known.get(n, ())]
        row[n] = rows.index(min(mine, key=lambda p: (-known[n][p], p)) if mine else None)
    return rows, row


# ---- the numbered pictures ---------------------------------------------------------------------------------------------------------

def sheet_path(which, first):
    return "%s/%04d.png" % (which, first)


def sheet_size(which, first):
    info = L.LISTS[which]
    count = min(info.sheet, info.count - first)
    side = 16 if info.size == 128 else 8
    return count, side, info.across * side, -(-count // info.across) * side


def write_sheets(rom, directory, which):
    info, known = L.LISTS[which], palettes_of(which)
    notes = []
    for first in range(0, info.count, info.sheet):
        count, side, width, height = sheet_size(which, first)
        rows, row = choose(range(first, first + count), known)
        pixels = bytearray(width * height)
        for i in range(count):
            if L.entry(rom, which, first + i) is None:
                continue
            data = L.decode(rom, which, first + i)[0]
            picture = R.decode_square(data) if side == 16 else R.decode4(data, 0)
            base = bytes((16 * row[first + i],)) * side
            x, y = i % info.across * side, i // info.across * side
            for dy in range(side):
                line = int.from_bytes(picture[side * dy:side * dy + side], "big") | int.from_bytes(base, "big")
                pixels[(y + dy) * width + x:(y + dy) * width + x + side] = line.to_bytes(side, "big")
        colors = [c for p in rows for c in (R.GREY if p is None else palette_colors(rom, which, p))]
        path = os.path.join(directory, sheet_path(which, first))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        png.write(path, width, height, bytes(pixels), colors)
        notes.append("%04d.png  %s" % (first, " ".join("grey" if p is None else palette_name(which, p) for p in rows)))
    unknown = [n for n in range(info.count) if n not in known and L.entry(rom, which, n)]
    write_text(os.path.join(directory, which, "palettes.txt"), "\n".join([
        "# Palettes of the sheets, one for every 16 colours; only for looking at, the build does not read this file.",
        "# grey: nothing in the ROM tells the palette of the picture, or there was no room for a seventeenth one.",
        "# %d of %d pictures have no known palette: %s" % (len(unknown), info.count, spans(unknown)), ""] + notes) + "\n")


def spans(numbers):
    """1 2 3 7 6 5 -> "1-3 7-5" """
    out = []
    for n in numbers:
        if out and len(out[-1]) == 1 and abs(n - out[-1][0]) == 1:
            out[-1].append(n)
        elif out and len(out[-1]) > 1 and n - out[-1][-1] == out[-1][-1] - out[-1][-2]:
            out[-1].append(n)
        else:
            out.append([n])
    return " ".join("%d-%d" % (s[0], s[-1]) if len(s) > 1 else str(s[0]) for s in out)


def unspan(text):
    out = []
    for token in text.split():
        a, _, b = token.partition("-")
        a, b = int(a), int(b or a)
        out += range(a, b + 1) if a <= b else range(a, b - 1, -1)
    return out


def read_sheets(directory, which):
    """{number: bytes for the video memory}"""
    info, out = L.LISTS[which], {}
    for first in range(0, info.count, info.sheet):
        count, side, width, height = sheet_size(which, first)
        pixels = read_png(os.path.join(directory, sheet_path(which, first)), width, height).translate(LOW4)
        for i in range(count):
            x, y = i % info.across * side, i // info.across * side
            picture = b"".join(pixels[(y + dy) * width + x:(y + dy) * width + x + side] for dy in range(side))
            out[first + i] = R.encode_square(picture) if side == 16 else R.encode4(picture)
    return out


LOW4 = bytes(v & 15 for v in range(256))

PLACES = """# Where the numbered pictures lie: for each range of the ROM the numbers in their order (7-3: 7 6 5 4 3), and the bytes
# behind the last one, which nothing reads. A picture can be moved to another range. When a range gets longer than it was, the
# build moves pictures from its end to the range `spare`.
"""


def write_places(directory):
    text = [PLACES]
    for name, (places, tail) in L.regions().items():
        text.append("[%s] %s" % (name, places[0].list if places else "tiles"))
        text.append(spans([p.number for p in places]))
        if tail:
            text.append("behind " + tail.hex(" "))
        text.append("")
    write_text(os.path.join(directory, "places.txt"), "\n".join(text))
    write_text(os.path.join(directory, "spare.txt"), "# What the range `spare` holds besides pictures.\n" +
               "\n".join(at(R.rom(), r.address + i, min(32, r.size - i)).hex(" ") for r in L.ranges() if r.name == L.SPARE
                         for i in range(0, r.size, 32)) + "\n")


def read_places(directory):
    """{range: ([(list, number)], bytes behind them)}"""
    out, path = {}, os.path.join(directory, "places.txt")
    for number, line in enumerate(read_text(path).splitlines(), 1):
        line = line.split("#")[0].strip()
        try:
            if line.startswith("["):
                name, which = re.fullmatch(r"\[(\w+)\]\s+(\w+)", line).groups()
                out[name] = [], b""
            elif line.startswith("behind"):
                out[name] = out[name][0], bytes.fromhex(line[6:])
            elif line:
                m = re.match(r"(tiles|sprites16|sprites8):", line)
                kind = m[1] if m else which
                out[name][0].extend(L.Place(kind, n) for n in unspan(line[m.end() if m else 0:]))
        except (AttributeError, ValueError, UnboundLocalError):
            raise GfxError("%s, line %d: %r" % (path, number, line))
    return out


# ---- the single objects ------------------------------------------------------------------------------------------------------------

def words_csv(data, across):
    """Words in hexadecimal, `across` in a line."""
    return "".join(",".join("%04X" % R.word(data, i) for i in range(p, min(p + 2 * across, len(data)), 2)) + "\n" for p in range(0, len(data), 2 * across))


def csv_words(path):
    try:
        return b"".join(int(v, 16).to_bytes(2, "little") for line in read_text(path).splitlines() if line.strip() for v in line.split(","))
    except (ValueError, OverflowError) as e:
        raise GfxError("%s: %s" % (path, e))


BITS = {"2": 4, "4": 16, "8": 256}
UNIT = {"2": 16, "4": 32, "8": 64}
FONT_COUNT, FONT_FIRST, FONT_ACROSS, FONT_WIDTH, FONT_HEIGHT = 128, 0x20, 16, 16, 12
FONT_COLORS = [(24, 24, 40), (248, 248, 248), (96, 32, 32), (248, 128, 128)]        # inside the width: paper, ink; behind it: the same


def _glyph(row):
    return FONT_WIDTH * FONT_ACROSS * FONT_HEIGHT * (row // FONT_ACROSS) + FONT_WIDTH * (row % FONT_ACROSS)


def font_out(path, data):
    """Header of 2 bytes, 128 glyphs of 24 bytes (left half, right half), 128 widths."""
    stride = FONT_WIDTH * FONT_ACROSS
    pixels = bytearray(stride * FONT_HEIGHT * (FONT_COUNT // FONT_ACROSS))
    for g in range(FONT_COUNT):
        width = data[2 + 24 * FONT_COUNT + g]
        for y in range(FONT_HEIGHT):
            bits = data[2 + 24 * g + y] << 8 | data[2 + 24 * g + 12 + y]
            for x in range(FONT_WIDTH):
                pixels[_glyph(g) + stride * y + x] = (bits >> (15 - x) & 1) + 2 * (x >= width)
    png.write(path, stride, len(pixels) // stride, bytes(pixels), FONT_COLORS)


def font_in(path):
    stride = FONT_WIDTH * FONT_ACROSS
    pixels = read_png(path, stride, FONT_HEIGHT * (FONT_COUNT // FONT_ACROSS))
    glyphs, widths = bytearray(), bytearray()
    for g in range(FONT_COUNT):
        rows = [pixels[_glyph(g) + stride * y:_glyph(g) + stride * y + FONT_WIDTH] for y in range(FONT_HEIGHT)]
        wide = [sum(v < 2 for v in row) for row in rows]
        if len(set(wide)) > 1 or any(v >= 2 for row in rows for v in row[:wide[0]]):
            raise GfxError("%s: character $%02X: colours 0 and 1 must fill the columns of its width from the left, 2 and 3 the rest" % (path, FONT_FIRST + g))
        bits = [sum((v & 1) << (15 - x) for x, v in enumerate(row)) for row in rows]
        glyphs += bytes(b >> 8 for b in bits) + bytes(b & 0xFF for b in bits)
        widths.append(wide[0])
    return bytes((FONT_HEIGHT, FONT_WIDTH // 8)) + bytes(glyphs + widths)


def world_out(rom, base, data):
    """Three blocks with a length in front: tiles of 8 x 8 dots, 256 colours, 128 x 128 numbers of tiles."""
    p, parts = 0, []
    while p < len(data):
        parts.append(packing.unpack_block(data, p + 2).data)
        p += 2 + R.word(data, p)
    pictures, colors, cells = parts
    rgb = colortext.rgb888(colors)
    os.makedirs(base, exist_ok=True)
    sheets_png(os.path.join(base, "tiles.png"), "m7", pictures, 16, rgb)
    write_text(os.path.join(base, "colors.txt"), colortext.to_text(colors))
    write_text(os.path.join(base, "map.csv"), "".join(",".join(str(v) for v in cells[i:i + 128]) + "\n" for i in range(0, len(cells), 128)))
    rows = []
    for y in range(1024):
        line = cells[y // 8 * 128:y // 8 * 128 + 128]
        rows.append(b"".join(pictures[64 * v + 8 * (y & 7):64 * v + 8 * (y & 7) + 8] for v in line))
    png.write(os.path.join(base, "view.png"), 1024, 1024, b"".join(rows), rgb)


def world_in(base):
    pictures = sheets_in(os.path.join(base, "tiles.png"), "m7", 256, 16)
    path = os.path.join(base, "map.csv")
    try:
        cells = bytes(int(v) for line in read_text(path).splitlines() if line.strip() for v in line.split(","))
    except ValueError as e:
        raise GfxError("%s: %s" % (path, e))
    if len(cells) != 0x4000:
        raise GfxError("%s: %d cells instead of 128 x 128" % (path, len(cells)))
    out = b""
    for i, data in enumerate((pictures, colortext.from_text(read_text(os.path.join(base, "colors.txt"))), cells)):
        block = packing.pack_block(data, i == packing.WORLD_COLORS)
        out += len(block).to_bytes(2, "little") + block
    return out


def sheets_png(path, fmt, data, across, colors):
    width, height, pixels = sheets.to_sheet(fmt, data, across)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    png.write(path, width, height, bytes(pixels), colors)


def sheets_in(path, fmt, count, across):
    pixels = read_png(path, 8 * across, 8 * -(-count // across))
    if fmt in BITS and max(pixels) >= BITS[fmt]:
        raise GfxError("%s: the picture can have %d colours" % (path, BITS[fmt]))
    return bytes(sheets.from_sheet(fmt, 8 * across, 8 * -(-count // across), pixels, count))


def object_out(rom, directory, o):
    path, args = os.path.join(directory, *o.path.split("/")), o.args
    data = at(rom, o.address, o.size)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if args.get("packed"):
        data = packing.unpack_block(data, 0).data
    if o.kind == "palettes":
        head = "# %d palettes of 16 colours; R,G,B from 0 to 31, ! = bit 15 set. Their count and order stay.\n" % (o.size // 32)
        lines = (colortext.to_text(data[p:p + 32]).splitlines()[1].split("   #")[0] + "   # %3d %s\n" % (p // 32, R.snes(o.address + p)) for p in range(0, o.size, 32))
        write_text(path, head + "".join(lines))
    elif o.kind == "colors":
        write_text(path, colortext.to_text(data, args.get("across", 16)))
    elif o.kind == "font":
        font_out(path, data)
    elif o.kind == "tiles":
        count, first = BITS[args["fmt"]], args.get("first", 0)
        colors = R.rgb_row(rom, R.offset(args["colors"]), 64 if first else min(count, 16)) if args["colors"] else R.GREY[::5]
        sheets_png(path, args["fmt"], data, args["across"], [(0, 0, 0)] * first + colors)
    elif o.kind == "map":
        write_text(path, words_csv(data, args["across"]))
    elif o.kind == "perspective":
        write_text(path, "".join(",".join(str(R.word(data, p + i)) for i in range(0, 0x200, 2)) + "\n" for p in range(0, len(data), 0x200)))
    elif o.kind == "world":
        world_out(rom, path, data)


def object_in(directory, o):
    path, args = os.path.join(directory, *o.path.split("/")), o.args
    if o.kind in ("palettes", "colors"):
        try:
            data = colortext.from_text(read_text(path))
        except ValueError as e:
            raise GfxError("%s: %s" % (path, e))
    elif o.kind == "font":
        data = font_in(path)
    elif o.kind == "tiles":
        size = packed_size(o) if args.get("packed") else o.size
        data = sheets_in(path, args["fmt"], size // UNIT[args["fmt"]], args["across"])
    elif o.kind == "map":
        data = csv_words(path)
    elif o.kind == "perspective":
        try:
            data = b"".join(int(v).to_bytes(2, "little") for line in read_text(path).splitlines() if line.strip() for v in line.split(","))
        except (ValueError, OverflowError) as e:
            raise GfxError("%s: %s" % (path, e))
    else:
        return world_in(path)
    if args.get("packed"):
        if len(data) != packed_size(o):
            raise GfxError("%s: %d bytes instead of %d" % (path, len(data), packed_size(o)))
        return packing.pack_block(data)
    if len(data) != o.size:
        raise GfxError("%s: %d bytes instead of %d" % (path, len(data), o.size))
    return data


def packed_size(o):
    return R.word(R.rom(), R.offset(o.address) + 1)


# ---- the whole tree ----------------------------------------------------------------------------------------------------------------

def extract(directory):
    rom = R.rom()
    os.makedirs(directory, exist_ok=True)
    write_places(directory)
    for which in L.LISTS:
        write_sheets(rom, directory, which)
    for o in L.OBJECTS:
        object_out(rom, directory, o)


def animated_tiles(directory):
    """Numbers of the background tiles that a map animates: they are stored plain. From the files of the maps beside the pictures when they are there."""
    maps = os.path.join(os.path.dirname(os.path.abspath(directory)), "maps")
    out = set()
    for name in sorted(os.listdir(maps)) if os.path.isdir(maps) else ():
        path = os.path.join(maps, name, "map.txt")
        if os.path.isfile(path):
            for line in read_text(path).splitlines():
                t = line.split("#")[0].split()
                if t and t[0] == "animated":
                    out.update(int(p.split(":")[1]) for p in t[2:])
    return out or packing.animated_blocks(R.rom())


class Tree:
    def __init__(self, directory):
        self.directory = directory
        self.bins, self.lists = {}, {}
        self._pictures()
        self._objects()

    def _pictures(self):
        rom = R.rom()
        ranges = {r.name: r for r in L.ranges()}
        data = {which: read_sheets(self.directory, which) for which in L.LISTS}
        animated = animated_tiles(self.directory)
        stored = {}
        for which, all_ in data.items():
            for number, bytes_ in all_.items():
                stored[which, number] = L.encode(which, bytes_, which == "tiles" and number in animated)
        places = read_places(self.directory)
        wanted = {n for n, r in ranges.items() if L.region_kind(n)}
        if set(places) - {L.SPARE} != wanted:
            raise GfxError("places.txt: the ranges are not those of the ROM: %s" % " ".join(sorted(wanted ^ set(places))))
        spare = list(places.pop(L.SPARE, ([], b""))[0])
        blobs, where = {}, {}
        for name, (numbers, tail) in places.items():
            numbers = list(numbers)
            size = sum(len(stored[p][0]) for p in numbers)
            if size + len(tail) > ranges[name].size and size <= ranges[name].size:
                tail = tail[:ranges[name].size - size]
            while size > ranges[name].size:
                gone = numbers.pop()
                size -= len(stored[gone][0])
                spare.append(gone)
                tail = b""
            blobs[name] = self._lay(name, numbers, stored, where) + tail
        moved = self._lay(L.SPARE, spare, stored, where)
        old = bytes.fromhex("".join(l for l in read_text(os.path.join(self.directory, "spare.txt")).splitlines() if not l.startswith("#")))
        blobs[L.SPARE] = moved + old[len(moved):]
        self.spare = spare
        self.bins.update(blobs)
        for which, info in L.LISTS.items():
            out, fields = bytearray(), []
            for number in range(info.count):
                if (which, number) not in where:
                    if L.entry(rom, which, number) is None:
                        out += b"\0\0\0"
                        continue
                    raise GfxError("places.txt: %s %d has no place" % (which, number))
                name, offset = where[which, number]
                address = ranges[name].address
                start = address + offset
                # the lower half of a bank is written as C0-EF, the upper one of a background tile as 80-AF, as in the original
                if which == "tiles" and address & 0x8000:
                    start -= 0x400000
                fields.append((3 * number, (address, offset), "ptr24" if info.bank is None else "ptr16"))
                out += L.entry_bytes(which, start, stored[which, number][1])
            self.lists["list_" + which] = fields
            self.bins["list_" + which] = bytes(out)

    @staticmethod
    def _lay(name, numbers, stored, where):
        blob = bytearray()
        for p in numbers:
            if p in where:
                raise GfxError("places.txt: %s %d has two places" % p)
            if p not in stored:
                raise GfxError("places.txt: there is no %s %d" % p)
            where[p] = name, len(blob)
            blob += stored[p][0]
        return bytes(blob)

    def _objects(self):
        ranges = [r for r in L.ranges() if r.name not in self.bins]
        for o in L.OBJECTS:
            mine = [r for r in ranges if o.address <= r.address < o.address + o.size]
            data = object_in(self.directory, o)
            if len(mine) == 1:
                self.bins[mine[0].name] = data
                continue
            for r in mine:
                self.bins[r.name] = data[r.address - o.address:r.address - o.address + r.size]
        missing = {r.name for r in L.ranges()} - set(self.bins)
        if missing:
            raise GfxError("db/assets/gfx.txt: nothing makes %s" % ", ".join(sorted(missing)))
