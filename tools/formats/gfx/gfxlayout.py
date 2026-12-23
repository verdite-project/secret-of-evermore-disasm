"""What the graphics codec covers: the ranges of db/assets/gfx.txt and the pictures that are no part of a numbered list.

Three lists of addresses lead to the numbered pictures (docs/formats/graphics.md):

    EE:0000   6,688 background tiles of 16 x 16 dots, 3 bytes each, a CPU address
    EC:0000   4,854 sprite pictures of 16 x 16 dots, address and bank - $D9, bit 7 = packed
    D8:0000   6,265 sprite pictures of 8 x 8 dots, address and bank - $D1, bit 7 = packed; number 6,085 has none
"""
import collections
import functools
import os
import re

import packing
import romdata as R

MANIFEST = os.path.join(R.ROOT, "db", "assets", "gfx.txt")

List = collections.namedtuple("List", "name address count size bank across sheet fmt")
LISTS = {
    "tiles": List("tiles", 0xEE0000, 6688, 128, None, 16, 128, "16 x 16"),
    "sprites16": List("sprites16", 0xEC0000, 4854, 128, 0xD9, 16, 128, "16 x 16"),
    "sprites8": List("sprites8", 0xD80000, 6265, 32, 0xD1, 16, 256, "8 x 8"),
}
KINDS = {"bgtiles": "tiles", "sprites16": "sprites16", "sprites8": "sprites8"}

Range = collections.namedtuple("Range", "name address size")
Place = collections.namedtuple("Place", "list number")          # a numbered picture
Object = collections.namedtuple("Object", "path address size kind args")

BIN = r"([0-9A-F]{2}:[0-9A-F]{4})\s+\+\$([0-9A-F]+)\s+\{build\}/assets/gfx/(\w+)\.bin"


@functools.cache
def ranges():
    out = []
    with open(MANIFEST, encoding="utf-8") as f:
        for line in f:
            m = re.match(BIN, line)
            if m:
                out.append(Range(m[3], R.parse_snes(m[1]), int(m[2], 16)))
    return out


def region_kind(name):
    """The list whose pictures lie in the range, or None."""
    return KINDS.get(name.split("_")[0]) if "list" not in name else None


SPARE = "spare"                 # EF:66DD: nothing reads what is there; pictures that no longer fit into their range go here
SLACK = 12                      # at most so many bytes without a use at the end of a range


def entry(rom, which, number):
    """(address in the CPU's form, packed) of a numbered picture, or None."""
    info = LISTS[which]
    p = R.offset(info.address) + 3 * number
    if info.bank is None:
        return R.long(rom, p), True
    if rom[p:p + 3] == b"\0\0\0":
        return None
    return (info.bank + (rom[p + 2] & 0x7F) << 16) | R.word(rom, p), bool(rom[p + 2] & 0x80)


def entry_bytes(which, address, packed):
    info = LISTS[which]
    bank = address >> 16
    if info.bank is not None:
        bank = bank - info.bank | (0x80 if packed else 0)
    return bytes((address & 0xFF, address >> 8 & 0xFF, bank))


def decode(rom, which, number):
    """(the picture as bytes for the video memory, bytes it takes in the ROM)"""
    address, packed = entry(rom, which, number)
    p, size = R.offset(address), LISTS[which].size
    if which == "tiles":
        words, used = packing.unpack_tiles(rom, p)
        return b"".join(w.to_bytes(2, "little") for w in words), used
    return packing.unpack_picture(rom, p, size) if packed else (rom[p:p + size], size)


def encode(which, data, animated=False):
    """(stored bytes, packed)"""
    if which == "tiles":
        return packing.pack_tiles([R.word(data, i) for i in range(0, 128, 2)], animated), True
    return packing.pack_picture(data)


@functools.cache
def regions():
    """{name of the range: ([Place in the order of the ROM], bytes behind the last one)}, from the original ROM."""
    rom = R.rom()
    found = {r.name: [] for r in ranges() if region_kind(r.name)}
    spans = sorted((R.offset(r.address), R.offset(r.address) + r.size, r.name) for r in ranges() if r.name in found)
    ends = {}
    import bisect
    starts = [s[0] for s in spans]
    for which, info in LISTS.items():
        for number in range(info.count):
            e = entry(rom, which, number)
            if e is None:
                continue
            at = R.offset(e[0])
            start, end, name = spans[bisect.bisect_right(starts, at) - 1]
            if not start <= at < end:
                raise ValueError("%s %d at %06X lies in no range" % (which, number, e[0]))
            size = decode(rom, which, number)[1]
            found[name].append((at, Place(which, number), size))
    out = {}
    for start, end, name in spans:
        at = start
        for where, _place, size in sorted(found[name]):
            if where != at:
                raise ValueError("%s: a gap at %06X" % (name, at))
            at += size
        if not 0 <= end - at < SLACK:
            raise ValueError("%s ends at %06X" % (name, at))
        ends[name] = at
        out[name] = [p for _w, p, _s in sorted(found[name])], rom[at:end]
    return out


# ---- single pictures, palettes and tables ------------------------------------------------------------------------------------
#
# kind: how the bytes become a file (gfxfiles.py). `packed` in args: the bytes are a block with a header (docs/formats/packing.md).

def _o(path, address, size, kind, **args):
    return Object(path, address, size, kind, args)


OBJECTS = [
    _o("palettes/maps.txt", 0xDCC322, 365 * 32, "palettes"),
    _o("palettes/sprites.txt", 0xD0A7EB, 270 * 32, "palettes", names=True),
    _o("fonts/font_a.png", 0xC40000, 0xC82, "font"),
    _o("fonts/font_b.png", 0xC40C82, 0xC82, "font"),
    _o("windows/unused_colors.txt", 0xC41904, 0x20, "colors"),
    _o("windows/fills.png", 0xC41924, 0x90, "tiles", fmt="2", across=9, colors=0xC41E84),
    _o("windows/frames.png", 0xC419B4, 11 * 0x70, "tiles", fmt="2", across=7, colors=0xC41E84),
    _o("windows/colors.txt", 0xC41E84, 0x70, "colors", across=4),
    _o("name_entry/box.png", 0xC41EF4, 0x80, "tiles", fmt="2", across=8, colors=0xC41EA4),
    _o("name_entry/tiles.png", 0xC41F74, 0x1000, "tiles", fmt="8", across=8, colors=0xC42F74, first=0x20),
    _o("name_entry/colors.txt", 0xC42F74, 0x80, "colors"),
    _o("name_entry/map.csv", 0xC42FF4, 0x700, "map", across=32),
    _o("windows/status_bar.png", 0xC43704, 0x160, "tiles", fmt="2", across=11, colors=0xC43864),
    _o("windows/status_bar_colors.txt", 0xC43864, 0x10, "colors", across=4),
    _o("flight/sprite_colors.txt", 0xC4781D, 0x40, "colors"),
    _o("flight/sky_map.csv", 0xC4785D, 0x200, "map", across=32),
    _o("flight/sky_colors.txt", 0xC47A5D, 0x20, "colors"),
    _o("flight/sky_tiles.png", 0xC50000, 0x1800, "tiles", fmt="4", across=16, colors=0xC47A5D),
    _o("flight/perspective.csv", 0xC51800, 0x1FDA, "perspective", packed=True),
    _o("flight/world", 0xC537DA, 0x33E1, "world"),
    _o("flight/sprites.png", 0xC56BBB, 0xC00, "tiles", fmt="4", across=16, colors=0xC4781D),
    _o("splash/colors.txt", 0xC60000, 0x100, "colors"),
    _o("splash/tiles.png", 0xC60100, 0x164D, "tiles", fmt="4", across=16, colors=0xC60000, packed=True),
    _o("splash/map.csv", 0xC6174D, 0x298, "map", across=16, packed=True),
    _o("splash/text_colors.txt", 0xC619E5, 8, "colors", across=4),
    _o("splash/text_tiles.png", 0xC619ED, 0x666, "tiles", fmt="2", across=16, colors=None, packed=True),
    _o("splash/text_map.csv", 0xC62053, 0x60, "map", across=16),
]
