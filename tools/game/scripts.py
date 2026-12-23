"""The game's event scripts, read from the ROM as far as the job lists need them: where commands start and what follows them.

    python tools/game/scripts.py entries          every place where a script sends the player to another map, by map
    python tools/game/scripts.py list MAP         the commands that map MAP (hexadecimal) can run, as numbers

An address of a script is a number n: 15 bits in the upper half of bank $92 + (n >> 15), as 8C:CF18 turns it into an address. A
command is a byte (8C:D0AF, 195 of them) with the operands below; an expression is a row of bytes (8C:EA5D), the last of which has bit 7
set. Roots: the 127 records of 5 bytes from 92:8019 (word, script that runs when the map is entered), and
for each map the two lists of areas in its data (table DF:FDE7): step on it, press B at it.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
MAPS = 127

# e expression, b byte, w word, l script; J j: jump, word or byte; R r: script by a distance, word or byte; A: a count and so many
# expressions; L: expressions up to one that is 0
FORM = {}
for _codes, _form in {
        "00 26 27 38 3A 48 49 4A 4B 4D 55 58 59 5A 5B 63 65 66 69 6A 80 81 82 83 88 9F A0 A1 AA AB BC BD BE BF C0 C1": "",
        "04": "J", "05": "j", "07 29": "l", "08 09": "eJ", "0A 0B": "ewbJ", "0C 0D 10 11 14 15 18 19 1C 1D": "we", "0E 12 16 1A 1E": "be",
        "17": "ww", "1B 3C AD": "wwbb", "20 21": "bb", "22": "bbw", "23 51 52 7F 8C A8": "w", "2A 2B 2E 39 3B 4E 60 61 64 68": "e",
        "74 75 76 77 86 87 8A 90 91 98 9A 9B 9C B7": "e", "2C 2D 30 31 32 33 4C 54 8D A7": "b", "3D 42 5D 5E 5F": "ew", "3F": "eww",
        "43 6D 6F 73 9D B9": "eee", "44 45 46 47": "bbbbb", "50": "bw", "5C 70 71 7A 7B 84 85 89 92 93 94 95 96 A9 BB": "ee",
        "62": "bww", "6C 6E": "ebb", "78 79": "ewe", "7C 7D": "ewb", "7E B6": "eeee", "8E 8F": "eeJ", "97": "eeeeeee", "99": "eeeeee",
        "9E AC": "eeeL", "A2": "wwee", "A3": "b", "A4": "w", "A5": "r", "A6": "R", "AE": "bbbb", "AF B4": "Al", "B0": "Ab", "B1": "Aw",
        "B2": "Ar", "B3": "AR", "B5": "eeeeeeee", "BA C2": "bbb"}.items():
    for _c in _codes.split():
        FORM[int(_c, 16)] = _form
TOKEN_WORD = {0x03, 0x04, 0x05, 0x06, 0x07, 0x08, 0x09, 0x0A, 0x0B, 0x0C, 0x0D, 0x0E}
TOKEN_BYTE = {0x01, 0x02, 0x0F, 0x10, 0x11, 0x12, 0x13}
NO_TOKEN = {0x19, 0x2F, 0x5D, 0x5E, 0x5F}
END = {0x00, 0x04, 0x05, 0x21, 0x22}                       # nothing runs after them
KIND = 0x137                                              # the word of variables that says how the player comes in


class BadScript(ValueError):
    pass


def offset(n):
    return 0x120000 + ((n >> 15) << 16) | 0x8000 | n & 0x7FFF


def script(o):
    return (o - 0x120000 >> 16) << 15 | o & 0x7FFF


def constant(e):
    """The value of an expression that is one number, or None."""
    if len(e) != 1:
        return None
    k, v = e[0]
    if 0x30 <= k < 0x40:
        return k - 0x30
    if 0x60 <= k < 0x70:
        return k - 0x50
    if 0x40 <= k < 0x50:
        return k - 0x50
    return v if k in (2, 3, 4) else v - 0x100 if k == 1 else None


class Scripts:
    def __init__(self, rom=None):
        with open(rom or os.path.join(ROOT, "baserom.sfc"), "rb") as f:
            self.rom = f.read()
        self.by_offset = self.word(0x128000)                       # the table of command $A4
        self.common = self.by_offset + self.word(0x128008)         # and that of $A3
        self.known = {}

    def word(self, o):
        return self.rom[o] | self.rom[o + 1] << 8

    def long(self, o):
        return self.word(o) | self.rom[o + 2] << 16

    def expression(self, o):
        out = []
        while True:
            b = self.rom[o]
            t = b & 0x7F
            if t in NO_TOKEN or t > 0x6F:
                raise BadScript("expression %02X at %06X" % (b, o))
            n = 2 if t in TOKEN_WORD else 1 if t in TOKEN_BYTE else 0
            out.append((t, int.from_bytes(self.rom[o + 1:o + 1 + n], "little")))
            o += 1 + n
            if b & 0x80:
                return out, o

    def command(self, n):
        """(code, operands, scripts it jumps to, scripts it starts, address of the next command)"""
        if n in self.known:
            return self.known[n]
        o = offset(n)
        c = self.rom[o]
        if c not in FORM:
            raise BadScript("command %02X at %06X" % (c, o))
        o += 1
        args, jumps, starts = [], [], []
        for f in FORM[c]:
            if f == "e":
                e, o = self.expression(o)
                args.append(e)
            elif f == "b":
                args.append(self.rom[o])
                o += 1
            elif f == "w":
                args.append(self.word(o))
                o += 2
            elif f == "l":
                starts.append(self.long(o))
                args.append(self.long(o))
                o += 3
            elif f == "J":
                o += 2
                jumps.append(script(o) + int.from_bytes(self.rom[o - 2:o], "little", signed=True))
            elif f == "j":
                jumps.append(n + self.rom[o] - 0x100)
                o += 1
            elif f == "r":
                starts.append(n + self.rom[o] - 0x100)
                o += 1
            elif f == "R":
                o += 2
                starts.append(n + int.from_bytes(self.rom[o - 2:o], "little", signed=True))
            elif f == "A":
                for _ in range(self.rom[o]):
                    e, o = self.expression(o + (not _))
                    args.append(e)
                if not self.rom[offset(n) + 1]:
                    o += 1
            elif f == "L":
                e = None
                while e != [(0x30, 0)]:
                    e, o = self.expression(o)
                    args.append(e)
        if c in (0xA3, 0xB0):
            starts.append(self.long(0x128000 + self.common + 3 * args[-1]))
        if c in (0xA4, 0xB1):
            starts.append(self.long(0x128000 + self.by_offset + args[-1]))
        self.known[n] = r = (c, args, jumps, [s for s in starts if s], script(o))
        return r

    def walk(self, roots, calls=True):
        """{address: command} of all that can run from the roots on."""
        seen, todo = {}, [r for r in roots if r]
        while todo:
            n = todo.pop()
            while n not in seen:
                c, args, jumps, starts, nxt = seen[n] = self.command(n)
                todo += jumps + (starts if calls else [])
                if c in END:
                    break
                n = nxt
        return seen

    # ---- maps
    def enter(self, m):
        return self.long(0x128019 + 5 * m + 2)

    def data(self, m):
        return self.long(0x1FFDE7 + 4 * m) & 0x3FFFFF

    def areas(self, m):
        """[(S: stepped on / B: button, y1, x1, y2, x2, offset in the table of $A4)]"""
        o, out = self.data(m) + 13, []
        for kind in "SB":
            n = self.word(o)
            o += 2
            for i in range(o, o + n, 6):
                out.append((kind,) + tuple(self.rom[i:i + 4]) + (self.word(i + 4),))
            o += n
        return out

    def roots(self, m):
        return [self.enter(m)] + [self.long(0x128000 + self.by_offset + a[5]) for a in self.areas(m)]

    def common_kind(self, i):
        """What common script i puts into the word KIND, or None."""
        for c, args, _, _, _ in self.walk([self.long(0x128000 + self.common + 3 * i)], calls=False).values():
            if c == 0x18 and args[0] == KIND:
                return constant(args[1])

    def entries(self):
        """{map: {(x, y): (kind, from map)}}"""
        out = {}
        for m in range(MAPS):
            cmds = self.walk(self.roots(m))
            order = sorted(cmds)
            for i, n in enumerate(order):
                c, args = cmds[n][:2]
                if c != 0x22:
                    continue
                kind = None
                for k in reversed(order[max(0, i - 12):i]):
                    d, a = cmds[k][:2]
                    if d in END:
                        break
                    if d == 0x18 and a[0] == KIND:
                        kind = constant(a[1])
                    elif d == 0xA3:
                        kind = self.common_kind(a[0])
                    if kind is not None:
                        break
                x, y, to = args
                have = out.setdefault(to, {})
                if (x, y) not in have or have[(x, y)][0] is None:
                    have[(x, y)] = (kind, m)
        return out


def main():
    s = Scripts()
    if sys.argv[1:2] == ["entries"]:
        e = s.entries()
        for m in range(MAPS):
            print("%02X" % m, " ".join("%d,%d:%s<%02X" % (x, y, "-" if k is None else "%X" % k, f) for (x, y), (k, f) in sorted(e.get(m, {}).items())))
    elif sys.argv[1:2] == ["list"]:
        for n, (c, args, jumps, starts, _) in sorted(s.walk(s.roots(int(sys.argv[2], 16))).items()):
            print("%06X  %02X %s%s%s" % (n, c, args or "", "  -> " + " ".join("%06X" % j for j in jumps) if jumps else "", "  starts " + " ".join("%06X" % j for j in starts) if starts else ""))
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
