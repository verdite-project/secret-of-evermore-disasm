"""Pictures of the maps, for looking at and for the map editor; the build does not read them.

    map_XX/tiles.png    the tiles of the map with each of the 8 palettes, for Tiled
    map_XX/view.png     the whole map, both layers with the colour arithmetic of its screens
    map_XX/marks.png    the same with walls, levels, triggers, moving parts and the things its scripts place
    attributes.png      the tiles of the layers solid, level, special and flags
"""
import os
import re
import struct
import zlib

import mapfiles as F
import maprecord as M
import packing
import romdata as R
import spritecolors

SOLID_LEFT, SOLID_RIGHT = 0xD097D5, 0xD097F5        # addresses of the outlines of the 16 shapes, a word each; 0 has none
KINDS, PLAYERS = 0xCEB55A, 0xCEB678
SHADOW = 0x2C                                       # command of the animation scripts
SIDE = 16


def write_indexed(path, width, height, pixels, colors, clear=(), level=6):
    """pixels: bytes; clear: colour numbers that are transparent."""
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    raw = b"".join(b"\0" + pixels[p:p + width] for p in range(0, width * height, width))
    out = [b"\x89PNG\r\n\x1a\n", chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 3, 0, 0, 0)), chunk(b"PLTE", b"".join(map(bytes, colors)))]
    if clear:
        out.append(chunk(b"tRNS", bytes(0 if i in clear else 255 for i in range(max(clear) + 1))))
    with open(path, "wb") as f:
        f.write(b"".join(out + [chunk(b"IDAT", zlib.compress(raw, level)), chunk(b"IEND", b"")]))


class Pictures:
    """The background tiles and palettes: of the original, or of an asset tree of the graphics codec."""

    def __init__(self, directory=None):
        self.known, self.sheets, self.colors = {}, None, None
        if directory and os.path.isdir(os.path.join(directory, "tiles")):
            import sys
            here = os.path.join(R.HERE, "gfx")
            if here not in sys.path:
                sys.path.append(here)
            import gfxfiles
            from snesdis.codec import palette
            self.sheets = gfxfiles.read_sheets(directory, "tiles")
            self.colors = palette.from_text(gfxfiles.read_text(os.path.join(directory, "palettes", "maps.txt")))

    def tile(self, number):
        """256 colour numbers."""
        if number not in self.known:
            if self.sheets:
                data = self.sheets[number]
            else:
                p = R.offset(R.long(R.rom(), 0x2E0000 + 3 * number))
                data = b"".join(w.to_bytes(2, "little") for w in packing.unpack_tiles(R.rom(), p)[0])
            self.known[number] = R.decode_square(data)
        return self.known[number]

    def palette(self, number):
        return R.rgb_row(self.colors, 32 * number) if self.colors else R.rgb_row(R.rom(), R.offset(0xDCC322) + 32 * number)


def colors_of(m, pictures):
    """The 128 background colours after loading: row 0 belongs to the text windows and is grey here."""
    out = [(0, 0, 0)] + R.GREY[1:]
    for i in range(7):
        out += pictures.palette(m.palettes[i]) if i < len(m.palettes) else R.GREY
    return out


def tile_numbers(m):
    return m.tiles + [frames[0][1] if frames else None for _g, frames in m.animated]


def tiles_png(path, m, pictures):
    numbers = tile_numbers(m)
    sheet = [bytearray(256 * 256) for _i in range(8)]
    for k, number in enumerate(numbers):
        if number is None:
            continue
        n = k if k < len(m.tiles) else 255 - (k - len(m.tiles))
        pixels = pictures.tile(number)
        for y in range(SIDE):
            p = (n >> 4) * SIDE * 256 + y * 256 + (n & 15) * SIDE
            row = int.from_bytes(pixels[SIDE * y:SIDE * y + SIDE], "big")
            for i in range(8):
                sheet[i][p:p + SIDE] = (row + (LINE16 * 16 * i)).to_bytes(SIDE, "big")
    write_indexed(path, 256, 2048, b"".join(sheet), colors_of(m, pictures), [16 * i for i in range(8)])


LINE16 = int.from_bytes(b"\1" * 16, "big")


class Painter:
    """Colours of a picture get numbers as they come; when 256 are used, the nearest one is taken."""

    def __init__(self):
        self.colors, self.numbers = [], {}

    def number(self, color):
        n = self.numbers.get(color)
        if n is None:
            if len(self.colors) < 256:
                n = len(self.colors)
                self.colors.append(color)
            else:
                n = min(range(256), key=lambda i: sum((a - b) ** 2 for a, b in zip(self.colors[i], color)))
            self.numbers[color] = n
        return n


class Mixer(dict):
    """(dot of BG1, dot of BG2) -> number of the colour on the screen, for one choice of priorities. A dot is palette * 16 + colour."""

    def __init__(self, m, colors, painter, front1, front2):
        super().__init__()
        self.main, self.sub, self.math, self.choice = m.screens
        self.colors, self.painter = colors, painter
        self.order = [1, 2] if front1 or not front2 else [2, 1]

    def top(self, dots, screen):
        for layer in self.order:
            if screen >> (layer - 1) & 1 and dots[layer - 1] & 15:
                return layer, self.colors[dots[layer - 1]]
        return 0, None

    def __missing__(self, dots):
        layer, color = self.top(dots, self.main)
        color = color or (0, 0, 0)
        if self.math >> (layer - 1 if layer else 5) & 1:
            other = self.top(dots, self.sub)[1] if self.choice & 2 else None
            if other:
                sign, half = -1 if self.math & 0x80 else 1, self.math >> 6 & 1
                color = tuple(max(0, min(255, a + sign * b >> half)) for a, b in zip(color, other))
        self[dots] = n = self.painter.number(color)
        return n


def dots_of(word, tiles, known):
    """256 dots of a cell of one layer."""
    key = word & ~0x2000
    if key not in known:
        n = word & 0x3FF
        k = (n >> 5) * 8 + ((n & 31) >> 1)
        if n & 0x11 or k >= len(tiles) or tiles[k] is None:
            dots = bytes(256)
        else:
            base = (word >> 10 & 7) << 4
            dots = tiles[k].translate(bytes(base + v if v else 0 for v in range(16)) + bytes(240))
            if word & 0x4000:
                dots = b"".join(dots[p:p + 16][::-1] for p in range(0, 256, 16))
            if word & 0x8000:
                dots = b"".join(dots[p:p + 16] for p in range(240, -16, -16))
        known[key] = dots
    return known[key]


def paint(m, pictures):
    """(width, height, dots as a bytearray, Painter) of the whole map."""
    tiles = [pictures.tile(n) if n is not None else None for n in tile_numbers(m)]
    colors, painter, known, rows, mixers = colors_of(m, pictures), Painter(), {}, {}, {}
    painter.number((0, 0, 0))
    for b in set(m.cells):
        front = b[0] & 0x2000, b[1] & 0x2000
        if front not in mixers:
            mixers[front] = Mixer(m, colors, painter, *front)
        mix = mixers[front]
        dots = bytes([mix[d] for d in zip(dots_of(b[0], tiles, known), dots_of(b[1], tiles, known))])
        rows[b] = [dots[p:p + 16] for p in range(0, 256, 16)]
    out = bytearray()
    for y in range(m.rows):
        line = [rows[b] for b in m.cells[y * m.columns:(y + 1) * m.columns]]
        for i in range(SIDE):
            out += b"".join([r[i] for r in line])
    return m.columns * SIDE, m.rows * SIDE, out, painter


# ---- attributes ------------------------------------------------------------------------------------------------------------------------------

def solid_shape(number):
    """16 rows of (first dot, end) that the shape fills. The tables hold it widened by the size of an object, 7 dots on each side and 3 rows."""
    if not number:
        return [(0, 0)] * 16
    rom = R.rom()
    left, right = (0x100000 | R.word(rom, R.offset(t) + 2 * number) for t in (SOLID_LEFT, SOLID_RIGHT))
    out = []
    for y in range(16):
        a = max(rom[left + y + i] for i in range(1, 6))
        b = min(rom[right + y + i] - 14 for i in range(1, 6))
        out.append((a, max(a, b)) if a < 16 else (0, 0))
    return out


def icon(kind, value):
    """256 colour numbers for the palette ICONS."""
    c = R.Canvas(16, 16)
    if kind == 0:
        for y, (a, b) in enumerate(solid_shape(value)):
            for x in range(a, b):
                c.dot(x, y, (1, 0, 0))
    else:
        for i in range(256):
            if (i % 16 + i // 16) % 2 == 0:
                c.dot(i % 16, i // 16, (2 + 4 * (kind - 1) + (value & 3 if kind == 1 else 0), 0, 0))
    c.note(1, 1, "%X" % value, (15, 0, 0))
    return bytes(v for row in c.rows for v in row[::3])


ICONS = [(0, 0, 0), (200, 40, 40), (250, 250, 120), (190, 220, 90), (90, 160, 80), (40, 90, 60), (200, 90, 220)] + [(200, 90, 220)] * 3 + \
    [(90, 160, 240)] * 5 + [(255, 255, 255)]


def attributes_png(path):
    pixels = bytearray(256 * 80)
    for kind in range(5):
        for value in range(16):
            if kind == 4:
                if value > 1:
                    continue
                dots = bytes((15 if i % 16 in (0, 15) or i // 16 in (0, 15) or value == 0 and i % 17 == 0 else 0) for i in range(256))
            elif value == 0:
                continue
            else:
                dots = icon(kind, value)
            for y in range(16):
                p = (16 * kind + y) * 256 + 16 * value
                pixels[p:p + 16] = dots[16 * y:16 * y + 16]
    write_indexed(path, 256, 80, bytes(pixels), ICONS, [0])


# ---- marks -------------------------------------------------------------------------------------------------------------------------------------

LEVELS = ((255, 255, 160), (190, 230, 100), (90, 170, 90), (40, 110, 90))
STEP, LOOK, PART, WALL = (255, 128, 0), (0, 200, 255), (255, 255, 0), (230, 40, 40)
PLACED = re.compile(r"\s*(spawn_tile|spawn_later|spawn) (\d+), (?:[^,]+, )?(\d+), (\d+)\s*$")


def placed(texts):
    """[(kind, x, y)] of what scripts place, in dots; only those with numbers for the place."""
    found = [PLACED.match(line.split(";")[0].rstrip()) for text in texts for line in text.splitlines()]
    return sorted({(int(t[2]), *(int(v) * (1 if t[1] == "spawn" else 8) for v in t.groups()[2:])) for t in found if t})


def standing(kind):
    """(addresses of frames, the shadow first; palettes) with which a kind of thing stands, or None."""
    rom, commands = R.rom(), spritecolors.walk().commands
    record = R.offset(0xCE0000 | R.word(rom, R.offset(KINDS) + 2 * kind))
    if kind < 2:                                        # the table leads to the copies of the two players in work RAM
        record = R.offset(PLAYERS) + 0x4A * kind
    entry = 0xC40000 | R.word(rom, record + 0x32)
    if entry & 0xFFFF == 0:
        return None
    at, frames = R.long(rom, R.offset(entry)), []
    for _i in range(40):
        c = commands.get(at)
        if c is None:
            return None
        for type_, value, _p in c.args:
            if type_.startswith("frame"):
                frames.append(value)
                if c.number == SHADOW:
                    break
                return frames, (R.word(rom, record + 9) or spritecolors.COMMON, R.word(rom, record + 0xB))
        at = c.next
    return None


def sprite_picture(big, number):
    rom, info = R.rom(), (0x2C0000, 0xD9, 128) if big else (0x180000, 0xD1, 32)
    p = info[0] + 3 * number
    at = R.offset((info[1] + (rom[p + 2] & 0x7F) & 0xFF) << 16 | R.word(rom, p))
    data = packing.unpack_picture(rom, at, info[2])[0] if rom[p + 2] & 0x80 else rom[at:at + info[2]]
    return R.decode_square(data) if big else R.decode4(data, 0)


class Marks:
    def __init__(self, width, height, dots, painter):
        self.width, self.height, self.dots, self.painter = width, height, dots, painter

    def dot(self, x, y, n):
        if 0 <= x < self.width and 0 <= y < self.height:
            self.dots[y * self.width + x] = n

    def box(self, x, y, w, h, color):
        n = self.painter.number(color)
        for i in range(w):
            self.dot(x + i, y, n)
            self.dot(x + i, y + h - 1, n)
        for i in range(h):
            self.dot(x, y + i, n)
            self.dot(x + w - 1, y + i, n)

    def text(self, x, y, string, color):
        n, back = self.painter.number(color), self.painter.number((0, 0, 0))
        for c in string:
            for dy in range(-1, 6):
                for dx in range(-1, 4):
                    bits = R.DIGITS[c][dy] if 0 <= dy < 5 else 0
                    on = 0 <= dx < 3 and bits >> (2 - dx) & 1
                    if on or dx >= 0:
                        self.dot(x + dx, y + dy, n if on else back)
            x += 4

    def frame(self, x, y, address, palettes):
        rom = R.rom()
        for attributes, dx, dy, number in reversed(spritecolors.pieces(rom, address)):
            side = 16 if attributes & 1 else 8
            colors = [self.painter.number(c) for c in R.rgb_row(rom, 0x100000 | spritecolors.piece_palette(attributes, palettes))]
            for i, v in enumerate(sprite_picture(side == 16, number)):
                if v:
                    px, py = i % side, i // side
                    self.dot(x + dx + (side - 1 - px if attributes & 0x40 else px), y + dy + (side - 1 - py if attributes & 0x80 else py), colors[v])


def add_marks(m, painted, things):
    k = Marks(*painted)
    wall = k.painter.number(WALL)
    levels = [k.painter.number(c) for c in LEVELS]
    shapes = [solid_shape(i) for i in range(16)]
    for i, (_a, _b, attributes) in enumerate(m.cells):
        x, y = i % m.columns * SIDE, i // m.columns * SIDE
        for row, (a, b) in enumerate(shapes[attributes & 15]):
            for dx in range(a + (-a - row) % 4, b, 4):
                k.dots[(y + row) * k.width + x + dx] = wall
        level = levels[attributes >> 4 & 3]
        for other, dots in ((i - 1 if i % m.columns else None, [(0, d) for d in range(16)]), (i - m.columns if i >= m.columns else None, [(d, 0) for d in range(16)])):
            if other is not None and m.cells[other][2] >> 4 & 3 != attributes >> 4 & 3:
                for dx, dy in dots:
                    k.dots[(y + dy) * k.width + x + dx] = level
    for p, states in enumerate(m.parts):
        for s in states[:1]:
            k.box(16 * s.x, 16 * s.y, 16 * s.width, 16 * s.height, PART)
            k.text(16 * s.x + 2, 16 * s.y + 16 * s.height - 7, str(p), PART)
    for color, triggers in ((STEP, m.steps), (LOOK, m.actions)):
        for n, (y, x, y1, x1, _s) in enumerate(triggers):
            x, y, x1, y1 = (16 * v for v in (x - m.origin[0], y - m.origin[1], x1 - m.origin[0], y1 - m.origin[1]))
            k.box(x, y, x1 - x, y1 - y, color)
            k.text(x + 2, y + 2, str(n), color)
    for kind, x, y in things:
        shown = standing(kind) if kind < 142 else None
        if shown:
            for address in shown[0]:
                k.frame(x, y, address, shown[1])
        k.text(x - 4, y + 1, str(kind), (255, 255, 255))


def write_views(directory, m, number, pictures, texts=()):
    """texts: the scripts of the map, for the things that are placed."""
    d = os.path.join(directory, F.folder(number))
    tiles_png(os.path.join(d, "tiles.png"), m, pictures)
    painted = paint(m, pictures)
    write_indexed(os.path.join(d, "view.png"), *painted[:3], painted[3].colors, level=3)
    add_marks(m, painted, placed(texts))
    write_indexed(os.path.join(d, "marks.png"), *painted[:3], painted[3].colors, level=3)
    return len(painted[3].colors)
