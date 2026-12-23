"""The frames, pictures put together from pieces, as text and back. docs/formats/anims.md describes them.

    CA:1081  box -12 -40 24 40      a frame; the name is its address in the original, also after it has moved
        16   -12 -40  1204  x       a piece: size, place of its upper left corner, number of the picture, marks
        8      4 -24   198

marks: x and y mirrored, 1-7 the palette bits, +10 +20 +30 the priority bits, used when the thing leaves them to its pieces
"""
import bisect
import collections
import functools
import os
import re

import romdata as R
import spritecolors

MANIFEST = os.path.join(R.ROOT, "db", "assets", "frames.txt")
Range = collections.namedtuple("Range", "name address size")
Frame = collections.namedtuple("Frame", "address box pieces")           # box: 4 numbers from 3 pieces on; piece: (attributes, x, y, number)
BIN = r"([0-9A-F]{2}:[0-9A-F]{4})\s+\+\$([0-9A-F]+)\s+\{build\}/assets/frames/(\w+)\.bin"
RAW = {0xCA0002, 0xCD7FFF}                                              # single bytes between the frames
COUNTS = {16: 4854, 8: 6265}
# (first entry, entries, bytes from one to the next, bytes of the address, bank): menus and ring, button settings, shapes of the dog, damage numbers
LISTS = ((0xC45A12, 38, 3, 3, None), (0xCDA0E3, 2, 3, 3, None), (0xCF9370, 6, 0x28, 3, None), (0xD0D61D, 29, 2, 2, 0xCC))
# `lda #` with the lower part of the address of a frame in bank CC: menus, and the start of the game
CODE_BANK = 0xCC
CODE = (
    0xCCBE9B, 0xCCC2AA, 0xCCC2C7, 0xCD87C3, 0xCD88BD, 0xCD88DA, 0xCD88F7, 0xCD8914, 0xCD8931, 0xCD894E, 0xCD946D, 0xCD948A,
    0xCD9758, 0xCD9775, 0xCD9A44, 0xCD9A61, 0xCD9D7A, 0xCD9D97, 0xCDA01D, 0xCDA044, 0xCDA061, 0xCDA099, 0xCDB1B5, 0xCDBD01,
    0xCDBD36, 0xCDBD61, 0xCDBD72, 0xCDBD8F, 0xCDC2A2, 0xCDC86A, 0xCDD4B5, 0xCDD4D2, 0xCDD932, 0xCDE083, 0xCEB54B, 0xCF810E, 0xCF811A)


class FrameError(Exception):
    pass


@functools.cache
def ranges():
    with open(MANIFEST, encoding="utf-8") as f:
        found = [re.match(BIN, line) for line in f]
    return [Range(m[3], R.parse_snes(m[1]), int(m[2], 16)) for m in found if m]


def parse(rom, address):
    """(Frame, bytes)"""
    p = R.offset(address)
    count = rom[p]
    if not count:
        return Frame(address, None, []), 1
    first = 6 if count > 2 else 2
    if rom[p + 1] != first:
        raise FrameError("%s is no frame" % R.snes(address))
    box = (R.signed(rom[p + 2]), R.signed(rom[p + 3]), rom[p + 4], rom[p + 5]) if count > 2 else None
    return Frame(address, box, spritecolors.pieces(rom, address)), first + 5 * count


def encode(frame):
    out = bytearray((len(frame.pieces),))
    if not frame.pieces:
        return bytes(out)
    out.append(6 if frame.box else 2)
    if frame.box:
        x, y, w, h = frame.box
        out += bytes((x & 0xFF, y & 0xFF, w, h))
    for attributes, x, y, number in frame.pieces:
        out += bytes((attributes, x & 0xFF, y & 0xFF, number & 0xFF, number >> 8))
    return bytes(out)


@functools.cache
def contents():
    """{name of a range: [Frame, or bytes that belong to none]}"""
    rom, out = R.rom(), {}
    for r in ranges():
        list_, at = [], r.address
        while at < r.address + r.size:
            if at in RAW:
                item, size = rom[R.offset(at):R.offset(at) + 1], 1
            else:
                item, size = parse(rom, at)
            list_.append(item)
            at += size
        if at != r.address + r.size:
            raise FrameError("%s: a frame goes over its end" % r.name)
        out[r.name] = list_
    return out


@functools.cache
def users():
    """{address of a frame: [who names it]}: scripts, lists in the ROM, commands of the code."""
    rom, animation, owner = R.rom(), spritecolors.scripts(), spritecolors.walk().owner
    starts, out = {}, collections.defaultdict(list)
    for i, a in enumerate(animation.starts(rom)):
        starts.setdefault(a, "anim_%d" % i)
    order = sorted(starts)

    def add(frame, name):
        if name not in out[frame]:
            out[frame].append(name)
    for at, target, *_rest in animation.pointer_fields(rom):
        if target & 0xFFFF < 0x8000 and 0xCA <= target >> 16 <= 0xD0:
            i = bisect.bisect_right(order, at) - 1
            table = next((t for t in animation.TABLES if t[0] <= at < t[1]), None)
            add(target, "pictures_%02X" % (at >> 16) if table else starts[order[i]] if at in owner else "unused:" + R.snes(at))
    for start, count, step, size, bank in LISTS:
        for i in range(count):
            p = R.offset(start) + step * i
            add(bank << 16 | R.word(rom, p) if size == 2 else R.long(rom, p), "list:%s" % R.snes(start))
    for at in CODE:
        add(CODE_BANK << 16 | R.word(rom, R.offset(at) + 1), "code:%s" % R.snes(at))
    return dict(out)


# ---- text ------------------------------------------------------------------------------------------------------------------------------------

HEAD = """# Frames of the range %s: pictures put together from pieces. docs/formats/anims.md; the scripts that show them: docs/formats/animation.md
# frame:  its address in the original, which is its name; box x y width height (from 3 pieces on)
# piece:  size  x y  picture (assets/gfx/sprites16, sprites8)  marks: x y mirrored, 1-7 palette bits, +10 +20 +30 priority bits. The first is in front.
"""


def marks(attributes):
    out = ["x"] if attributes & 0x40 else []
    out += ["y"] if attributes & 0x80 else []
    out += [str(attributes >> 1 & 7)] if attributes & 0x0E else []
    out += ["+%X" % (attributes & 0x30)] if attributes & 0x30 else []
    return " ".join(out)


def text_of(name):
    out = [HEAD % name]
    for item in contents()[name]:
        if isinstance(item, bytes):
            out.append("bytes " + item.hex(" ") + "\n")
            continue
        who = users().get(item.address, [])
        note = "  # " + " ".join(who[:4]) + (" and %d more" % (len(who) - 4) if len(who) > 4 else "") if who else "  # nothing leads here"
        out.append(R.snes(item.address) + ("  box %d %d %d %d" % item.box if item.box else "" if item.pieces else "  empty") + note)
        out += ["    %-3s %4d %4d  %5d  %s" % (16 if a & 1 else 8, x, y, n, marks(a)) for a, x, y, n in item.pieces]
        out[-1] = out[-1] + "\n"
    return "\n".join(line.rstrip(" ") for line in out)


def read(path):
    """[Frame or bytes]"""
    out = []
    try:
        with open(path, encoding="utf-8") as f:
            lines = f.read().splitlines()
    except OSError as e:
        raise FrameError(str(e))
    for n, line in enumerate(lines, 1):
        t = line.split("#")[0].split()
        if not t:
            continue
        try:
            if t[0] == "bytes":
                out.append(bytes.fromhex("".join(t[1:])))
            elif ":" in t[0]:
                box = None
                if t[1:2] == ["box"]:
                    box = tuple(map(int, t[2:]))
                    if len(box) != 4 or not (all(-128 <= v < 128 for v in box[:2]) and all(0 <= v < 256 for v in box[2:])):
                        raise ValueError
                elif t[1:] not in ([], ["empty"]):
                    raise ValueError
                out.append(Frame(R.parse_snes(t[0]), box, []))
            else:
                size, x, y, number = map(int, t[:4])
                attributes = 1 if size == 16 else 0
                for m in t[4:]:
                    attributes |= 0x40 if m == "x" else 0x80 if m == "y" else int(m[1:], 16) if m[0] == "+" else int(m) << 1
                if size not in COUNTS or not (0 <= number < COUNTS[size] and -128 <= x < 128 and -128 <= y < 128 and attributes < 256):
                    raise ValueError
                out[-1].pieces.append((attributes, x, y, number))
        except (ValueError, IndexError, AttributeError):
            raise FrameError("%s:%d: %s" % (path, n, line.strip()))
    for f in out:
        if isinstance(f, Frame):
            if (len(f.pieces) > 2) != bool(f.box) or len(f.pieces) > 255:
                raise FrameError("%s: %s: a box belongs to frames of 3 pieces and more, and only to those" % (path, R.snes(f.address)))
    return out


class Tree:
    """bins {range: bytes}, places {address in the original: address now}"""

    def __init__(self, directory):
        self.bins, self.places = {}, {}
        for r in ranges():
            blob = b""
            for item in read(os.path.join(directory, r.name + ".txt")):
                if isinstance(item, Frame):
                    if item.address in self.places:
                        raise FrameError("%s: %s is there twice" % (r.name, R.snes(item.address)))
                    self.places[item.address] = r.address + len(blob)
                    item = encode(item)
                blob += item
            self.bins[r.name] = blob


def extract(directory, sheets=True):
    os.makedirs(directory, exist_ok=True)
    for r in ranges():
        with open(os.path.join(directory, r.name + ".txt"), "w", encoding="utf-8", newline="\n") as f:
            f.write(text_of(r.name))
    if sheets:
        import framesheets
        for r in ranges():
            framesheets.write(directory, r.name, [f for f in contents()[r.name] if isinstance(f, Frame) and f.pieces])
