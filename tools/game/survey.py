"""What lies where in the ROM, found through the lists that the code reads.

    python tools/game/survey.py            each half bank: bytes of every kind
    python tools/game/survey.py --rest     the ranges that no list and no code names
    python tools/game/survey.py --check    0 if no two things overlap and every length ends where the next thing starts

The length of each thing is found the way its reader finds it; nothing is guessed from what follows. Only maps have no
such length here: a map counts up to the next thing. Sound, scripts and the tables of banks C4 to C6 are not followed: they show up as rest.
"""
import argparse
import collections
import glob
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), os.path.join(ROOT, "tools", "formats", "effects")]
import anim                                                                             # noqa: E402
import effectfiles                                                                      # noqa: E402
import records                                                                          # noqa: E402

BG, BG_N = 0x2E0000, 6688               # background tiles: 24 bits each
SPR16, SPR16_N = 0x2C0000, 4854         # sprite tiles: 16 bits, then the bank from D9 and the packed flag
SPR8, SPR8_N = 0x180000, 6265           # the same from D1
MAPS, MAPS_N = 0x1FFDE7, 127            # 24 bits and a 0
TEXTS, TEXTS_N = 0x11D000, 3002         # 15 bits of address, the bank from C0, the packed flag
PALETTES = ((0x1CC322, 365), (0x10A7EB, 269))      # 16 colours each: of the maps (90:D065), of the actors and menus (90:CFB8)
DIGRAMS, LETTERS = 0x11F32E, 0x11F3AE   # what the packed texts use
STRINGS = 0x0460AD, 0x047A7D            # the texts of menus, items and formulas: each ends with a 0 (or where the tiles start)
MORE = ((0x11F32E, 0xB5A), (0x118000, 0x110), (0x0E8000, 0x144), (0x10D986, 32))   # the dictionary; lists of addresses
KINDS = ("code", "bg tile", "sprite 16", "sprite 8", "actor picture", "animation", "effect script", "map", "palette", "text", "list")
# how many bytes of the second stream each command of a packed background tile takes, and how many words it makes (8C:CC40)
OPS = ((0, 1), (0, 1), (0, 1), (0, 1), (1, 1), (1, 1), (1, 1), (1, 1), (1, 1), (0, 1), (0, 2), (0, 3), (0, None), (1, 1), (1, 1), (1, 1))


class Rom:
    def __init__(self):
        toml = open(os.path.join(ROOT, "game.toml"), encoding="utf-8").read()
        self.b = open(os.path.join(ROOT, re.search(r'^file = "(.*)"', toml, re.M)[1]), "rb").read()

    def u16(self, a):
        return self.b[a] | self.b[a + 1] << 8

    def u24(self, a):
        return self.u16(a) | self.b[a + 2] << 16

    def bg_tile(self, p):
        """8C:C88C"""
        b = self.b
        first = b[p]
        if not first & 0x80:
            run = 2 * ((first & 0x3F) + 1)
            if not first & 0x40:
                return 1 + run
            return (4 if b[p + 1] & 0x80 else 2) + run
        y, nib, half, flags = p + (first & 0x7F), p + 1, None, 0
        left = 0
        for _row in range(2):
            words = 32
            while words > 0:
                if not left:
                    flags, left = b[y], 8
                    y += 1
                left -= 1
                flags <<= 1
                if not flags & 0x100:
                    y, words = y + 2, words - 1
                    flags &= 0xFF
                    continue
                flags &= 0xFF
                if half is None:
                    op, half = b[nib] >> 4, b[nib] & 15
                    nib += 1
                else:
                    op, half = half, None
                take, make = OPS[op]
                if make is None:
                    if half is None:
                        make, half = b[nib] >> 4, b[nib] & 15
                        nib += 1
                    else:
                        make, half = half, None
                    make += 5
                y, words = y + take, words - make
        return y - p

    def sprite(self, p, groups):
        """80:974B, 80:A505: a byte per 8 words, whose set bits are words of 0"""
        a = p
        for _ in range(groups):
            a += 1 + 2 * (8 - bin(self.b[a]).count("1"))
        return a - p

    def text(self, p, packed):
        """8C:CCF5, 8C:CD84"""
        b, a = self.b, p
        while True:
            c = b[a]
            a += 1
            if not packed:
                if not c:
                    return a - p
            elif c < 0x40:
                if not b[LETTERS + c]:
                    return a - p
            elif c < 0x80:
                a += c & 0x3F
                if not b[a - 1]:
                    return a - p
            elif c < 0xC0:
                if not b[DIGRAMS + 2 * (c & 0x3F) + 1]:
                    return a - p
            elif c == 0xC0:
                a += 1

    def actor_pictures(self, named, tiles):
        """The pictures that programs name, and what stands between them when it is nothing but pictures: code, menus and
        lists name some of those, others nothing."""
        out = [(p, end - p, "actor picture") for p, end in named.items()]
        for bank in range(0x0A0000, 0x110000, 0x10000):
            here = sorted(p for p in named if p & 0x3F0000 == bank)
            limit = min(t for t in tiles + [bank + 0x8000] if t > here[-1])
            for a, stop in zip([bank] + [named[p] for p in here], here + [limit]):
                found = []
                while a < stop:
                    n, first = self.b[a], self.b[a + 1]
                    if n and first != (6 if n >= 3 else 2):
                        break
                    size = first + 5 * n if n else 1
                    found.append((a, size, "actor picture"))
                    a += size
                if a == stop:
                    out += found
        return out

    def things(self):
        """[(offset, length or None, kind)]"""
        out = []
        for i in range(BG_N):
            p = self.u24(BG + 3 * i) & 0x3FFFFF
            out.append((p, self.bg_tile(p), "bg tile"))
        for base, n, bank, groups, raw, kind in ((SPR16, SPR16_N, 0x19, 8, 128, "sprite 16"), (SPR8, SPR8_N, 0x11, 2, 32, "sprite 8")):
            for i in range(n):
                hi = self.b[base + 3 * i + 2]
                if not self.u24(base + 3 * i):              # a number without a tile
                    continue
                p = (bank + (hi & 0x7F)) << 16 | self.u16(base + 3 * i)
                out.append((p, self.sprite(p, groups) if hi & 0x80 else raw, kind))
        for i in range(MAPS_N):
            out.append((self.u24(MAPS + 4 * i) & 0x3FFFFF, None, "map"))
        for i in range(TEXTS_N):
            v = self.u24(TEXTS + 3 * i)
            p = (v >> 15 & 0xFF) << 16 | v & 0x7FFF
            out.append((p, self.text(p, v >> 23), "text"))
        walk = anim.Walk(self.b)
        out += self.actor_pictures({p & 0x3FFFFF: end & 0x3FFFFF for p, end in walk.pictures().items()},
                                   [t[0] for t in out if t[2] == "bg tile"])
        starts = sorted(set(walk.owner.values()))
        size = collections.Counter(walk.owner.values())
        out += [(p, size[p], "animation") for p in starts]
        for a, n, stride in anim.TABLES:
            out.append((a, n * stride, "list"))
        out += [(a, n * size, "list") for _, a, n, size, _, _ in records.TABLES if a not in {t[0] for t in anim.TABLES}]
        out += [(a, n, "list") for a, n in MORE]
        out += [(c.at & 0x3FFFFF, c.next - c.at, "effect script") for c in effectfiles.listing(self.b, effectfiles.Walk(self.b))]
        a = STRINGS[0]
        while a < STRINGS[1]:
            e = min(self.b.index(0, a) + 1, STRINGS[1])
            out.append((a, e - a, "text"))
            a = e
        out += [(a + 32 * i, 32, "palette") for a, n in PALETTES for i in range(n)]
        for a, n in ((BG, 3 * BG_N), (SPR16, 3 * SPR16_N), (SPR8, 3 * SPR8_N), (MAPS, 4 * MAPS_N), (TEXTS, 3 * TEXTS_N), (anim.DIRECTORY, 4 * anim.ENTRIES)):
            out.append((a, n, "list"))
        for path in glob.glob(os.path.join(ROOT, "db", "modules", "*", "code.txt")):
            for line in open(path, encoding="utf-8"):
                m = re.match(r"code ([0-9A-F]{2}):([0-9A-F]{4})-([0-9A-F]{2}):([0-9A-F]{4})", line)
                if m:
                    a, e = (int(m[k], 16) << 16 & 0x3F0000 | int(m[k + 1], 16) for k in (1, 3))
                    out.append((a, e - a, "code"))
        return sorted(set(out), key=lambda t: (t[0], t[2], t[1] or 0))


def paint(rom):
    kind = [None] * len(rom.b)
    clash = []
    things = rom.things()
    starts = sorted({t[0] for t in things}) + [len(rom.b)]
    follow = dict(zip(starts, starts[1:]))
    for p, n, k in things:
        if n is None:
            n = min(follow[p], (p | 0x7FFF) + 1) - p
        for a in range(p, p + n):
            if kind[a] is not None:
                clash.append((a, kind[a], k))
                break
            kind[a] = k
    return kind, clash, things


def runs(kind, lo, hi):
    a = lo
    while a < hi:
        e = a
        while e < hi and kind[e] == kind[a]:
            e += 1
        yield a, e, kind[a]
        a = e


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--rest", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--least", type=int, default=1, help="--rest: leave out shorter ranges")
    args = ap.parse_args()
    rom = Rom()
    kind, clash, things = paint(rom)
    size = len(rom.b)
    if args.check:
        for a, k1, k2 in clash:
            print("%02X:%04X: %s and %s" % (0xC0 | a >> 16, a & 0xFFFF, k1, k2))
        print("%d things, %d overlaps" % (len(things), len(clash)))
        return 1 if clash else 0
    if args.rest:
        for h in range(0, size, 0x8000):
            for a, e, k in runs(kind, h, h + 0x8000):
                if k is None and e - a >= args.least:
                    zero = "  one value" if len(set(rom.b[a:e])) == 1 else ""
                    print("%02X:%04X-%04X  %5d%s" % (0xC0 | a >> 16, a & 0xFFFF, ((e - 1) & 0xFFFF) + 1, e - a, zero))
        return 0
    print("| Half bank | " + " | ".join(KINDS) + " | rest |")
    print("|---" * (len(KINDS) + 2) + "|")
    total = collections.Counter()
    for h in range(0, size, 0x8000):
        c = collections.Counter(kind[h:h + 0x8000])
        total += c
        print("| %02X:%04X | " % (0xC0 | h >> 16, h & 0xFFFF) + " | ".join(str(c[k]) if c[k] else "-" for k in KINDS + (None,)) + " |")
    print("| all | " + " | ".join(str(total[k]) for k in KINDS + (None,)) + " |")
    count = collections.Counter(k for _p, _n, k in things)
    print("\nThings: " + ", ".join("%s %d" % (k, count[k]) for k in KINDS))
    return 0


if __name__ == "__main__":
    sys.exit(main())
