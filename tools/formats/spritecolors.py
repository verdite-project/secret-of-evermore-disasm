"""Which palette a sprite picture has.

    frame_palettes()      {address of a frame: Counter of (palette, second palette)}, palettes as addresses in bank $D0
    picture_palettes()    {(16 or 8, number): Counter of palettes}
    pieces(rom, address)  [(attributes, x, y, number)] of a frame

A frame has no palette of its own: the thing that shows it has one. The records that name an animation name the palette too:

    kinds of actors       CE:B678, 142 of $4A bytes: palettes at +9 and +$B, animations from +$32 on (0 as palette: the common one, D0:A8EB)
    weapons               C4:38E6, 15 of $24: palette at +4, animations of the boy with it from +8 on
    shapes of the dog     CF:936D, 6 of $28: palette at +6, animations from +$A on
    things thrown         D0:D9A6, 20 of $18: animation at +0, palette at +2

and an animation script can set another palette (commands $49-$4B). A piece of a frame with palette bits of its own has the
second palette of the actor. What no record and no script tells stays without a palette.
"""
import collections
import functools
import os

import romdata as R

COMMON = 0xA8EB
STARTS = 0xC43E3A
Record = collections.namedtuple("Record", "address count size palette second animations")
RECORDS = (
    Record(0xCEB678, 142, 0x4A, 9, 0xB, range(0x32, 0x4A, 2)),
    Record(0xC438E6, 15, 0x24, 4, None, range(8, 0x1E, 2)),
    Record(0xCF936D, 6, 0x28, 6, None, range(0xA, 0x28, 2)),
    Record(0xD0D9A6, 20, 0x18, 2, None, range(0, 2, 2)),
)
SETS_PALETTE = (0x49, 0x4A, 0x4B)


def scripts():
    """The module of the animation codec that knows the commands."""
    import importlib
    import sys
    path = os.path.join(R.HERE, "animation")
    if path not in sys.path:
        sys.path.append(path)
    return importlib.import_module("animfiles")


@functools.cache
def walk():
    return scripts().Walk(R.rom())


def pieces(rom, address):
    p = R.offset(address)
    count, first = rom[p], rom[p + 1]
    return [(rom[q], R.signed(rom[q + 1]), R.signed(rom[q + 2]), R.word(rom, q + 3)) for q in range(p + first, p + first + 5 * count, 5)] if count else []


def directions(rom, entry):
    """The entry of the table of starts and, by its bits 7 and 6, the 7 or 3 behind it."""
    flags = rom[R.offset(entry) + 3]
    return [entry + 4 * i for i in range(8 if flags & 0x80 else 4 if flags & 0x40 else 1)]


def contexts(rom):
    """[(start of a script, palette, second palette, record)]"""
    last = STARTS + 4 * scripts().START_COUNT
    out = []
    for i, r in enumerate(RECORDS):
        for number in range(r.count):
            p = R.offset(r.address) + number * r.size
            palette = R.word(rom, p + r.palette)
            if not palette:
                if i:
                    continue
                palette = COMMON
            second = R.word(rom, p + r.second) if r.second else 0
            for a in r.animations:
                entry = 0xC40000 | R.word(rom, p + a)
                if STARTS <= entry < last:
                    out += [(R.long(rom, R.offset(e)), palette, second, (i, number)) for e in directions(rom, entry) if e < last]
    return out


@functools.cache
def frame_palettes():
    A, rom, commands = scripts(), R.rom(), walk().commands
    out = collections.defaultdict(collections.Counter)

    def follow(start, palette, second):
        seen, todo = set(), [(start, palette)]
        while todo:
            at, now = todo.pop()
            while at in commands and (at, now) not in seen:
                seen.add((at, now))
                c = commands[at]
                if c.number in SETS_PALETTE:
                    now = c.args[0][1] & 0xFFFF
                for kind, value, _p in c.args:
                    if kind in ("frame", "frame24") and now:
                        out[value][now, second] += 1
                    elif kind == "jump":
                        todo.append((value, now))
                if A.SPECS[c.number].name in A.STOPS:
                    break
                at = c.next
    for start, palette, second, _r in contexts(rom):
        follow(start, palette, second)
    for start in set(A.starts(rom)):
        follow(start, 0, 0)
    return dict(out)


def piece_palette(attributes, palettes):
    return palettes[1] if attributes & 0x0E and palettes[1] else palettes[0]


@functools.cache
def picture_palettes():
    out = collections.defaultdict(collections.Counter)
    for frame, palettes in frame_palettes().items():
        for pair, times in palettes.items():
            for attributes, _x, _y, number in pieces(R.rom(), frame):
                out[16 if attributes & 1 else 8, number][piece_palette(attributes, pair)] += times
    return dict(out)
