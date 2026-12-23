"""What the codecs of the pictures, the maps and the sprite frames share: the ROM, its tables, small PNG helpers.

    rom()                      the bytes of the original ROM
    offset(address)            place in the file of a CPU address
    word(data, p), signed(b)
    text(address)              an unpacked text of the ROM that ends with 0
    write_rgb(path, w, h, rows)    a PNG in full colour, only for looking at (the codecs read indexed ones)
    Canvas                     a picture in full colour that tiles are painted into
"""
import functools
import os
import re
import struct
import sys
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
for _p in (os.path.join(ROOT, "tools"), HERE):
    if _p not in sys.path:
        sys.path.append(_p)


@functools.cache
def rom(path=None):
    with open(path or os.path.join(ROOT, "baserom.sfc"), "rb") as f:
        return f.read()


def assets(codec):
    """Directory of a codec in the asset tree in use."""
    return os.path.join(os.environ.get("EVERMORE_ASSETS") or os.path.join(ROOT, "assets"), codec)


def offset(address):
    return address & 0x3FFFFF


def canonical(address):
    """The address in the banks $C0-$EF."""
    return 0xC00000 | address & 0x3FFFFF


def snes(address):
    return "%02X:%04X" % (address >> 16, address & 0xFFFF)


def parse_snes(text):
    m = re.fullmatch(r"([0-9A-Fa-f]{2}):([0-9A-Fa-f]{4})", text)
    if not m:
        raise ValueError("%r is no address (CA:1234)" % text)
    return int(m[1], 16) << 16 | int(m[2], 16)


def word(data, p):
    return data[p] | data[p + 1] << 8


def long(data, p):
    return data[p] | data[p + 1] << 8 | data[p + 2] << 16


def signed(b):
    return b - 256 if b > 127 else b


def text(address):
    p = offset(address)
    return rom()[p:rom().index(0, p)].decode("latin-1")


# ---- palettes ------------------------------------------------------------------------------------------------------------

def rgb(value):
    return tuple(((value >> s) & 31) * 255 // 31 for s in (0, 5, 10))


def rgb_row(data, p, count=16):
    return [rgb(word(data, p + 2 * i)) for i in range(count)]


GREY = [(v * 17,) * 3 for v in range(16)]


# ---- PNG in full colour ----------------------------------------------------------------------------------------------------

def write_rgb(path, width, height, rows, text=None):
    """rows: `height` byte strings of 3 * width."""
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    out = [b"\x89PNG\r\n\x1a\n", chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))]
    for k, v in sorted((text or {}).items()):
        out.append(chunk(b"tEXt", k.encode("latin-1") + b"\0" + v.encode("latin-1")))
    out += [chunk(b"IDAT", zlib.compress(b"".join(b"\0" + r for r in rows), 6)), chunk(b"IEND", b"")]
    with open(path, "wb") as f:
        f.write(b"".join(out))


# 3 x 5 dots for each hexadecimal digit, a row in 3 bits, and some signs for the notes in pictures
DIGITS = {c: [int(r) for r in s] for c, s in zip("0123456789ABCDEF:-x", (
    "75557", "26227", "71747", "71717", "55711", "74717", "74757", "71111", "75757", "75717", "75755", "65656", "74447", "65556", "74647",
    "74644", "02020", "00700", "05250"))}


class Canvas:
    def __init__(self, width, height, color=(0, 0, 0)):
        self.width, self.height = width, height
        self.rows = [bytearray(bytes(color) * width) for _ in range(height)]

    def dot(self, x, y, color):
        if 0 <= x < self.width and 0 <= y < self.height:
            self.rows[y][3 * x:3 * x + 3] = bytes(color)

    def tile(self, x, y, pixels, colors, size, flip_x=False, flip_y=False):
        """pixels: size * size colour numbers; colour 0 is not painted."""
        for i, v in enumerate(pixels):
            if v:
                px, py = i % size, i // size
                self.dot(x + (size - 1 - px if flip_x else px), y + (size - 1 - py if flip_y else py), colors[v])

    def note(self, x, y, string, color=(160, 160, 160)):
        for c in string:
            for dy, bits in enumerate(DIGITS.get(c, ())):
                for dx in range(3):
                    if bits >> (2 - dx) & 1:
                        self.dot(x + dx, y + dy, color)
            x += 4

    def save(self, path, text=None):
        write_rgb(path, self.width, self.height, [bytes(r) for r in self.rows], text)


# ---- tiles -----------------------------------------------------------------------------------------------------------------

# byte -> its 8 dots as an integer of 8 bytes, the first dot in the highest; planes are added with their weight
SPREAD = [sum(1 << 8 * (7 - x) for x in range(8) if v >> (7 - x) & 1) for v in range(256)]


def decode4(data, p):
    """64 colour numbers of the tile with 16 colours at data[p:]."""
    return b"".join((SPREAD[data[q]] | SPREAD[data[q + 1]] << 1 | SPREAD[data[q + 16]] << 2 | SPREAD[data[q + 17]] << 3).to_bytes(8, "big")
                    for q in range(p, p + 16, 2))


def _plane(row, bit):
    """One bit of each of 8 dots (an integer of 8 bytes) as a byte."""
    return ((row >> bit & 0x0101010101010101) * 0x0102040810204080 >> 56) & 0xFF


def encode4(pixels):
    out = bytearray(32)
    for y in range(8):
        row = int.from_bytes(pixels[8 * y:8 * y + 8], "big")
        out[2 * y], out[2 * y + 1], out[16 + 2 * y], out[17 + 2 * y] = (_plane(row, b) for b in range(4))
    return bytes(out)


def decode_square(data, p=0):
    """256 colour numbers of a picture of 16 x 16 dots: 128 bytes, the two upper tiles, then the two lower ones."""
    tiles = [decode4(data, p + 32 * i) for i in range(4)]
    return b"".join(tiles[a][8 * y:8 * y + 8] + tiles[a + 1][8 * y:8 * y + 8] for a in (0, 2) for y in range(8))


def encode_square(pixels):
    return b"".join(encode4(b"".join(pixels[16 * (y + dy) + x:16 * (y + dy) + x + 8] for dy in range(8))) for y in (0, 8) for x in (0, 8))
