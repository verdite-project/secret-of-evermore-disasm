"""The animation programs: follow all of them and write the addresses inside them for the database.

    python tools/game/anim.py            write db/modules/anim_data/trace.txt
    python tools/game/anim.py --check    say whether it would change, and what the walk covers

The directory C4:3E3A holds 1,752 entries of 4 bytes: the address of a program (24 bits) and a byte that says whether the
entries behind it are the same animation in other directions. A program is a row of commands: a byte with the number of
the command (bit 7: the last one of this frame) and its parameters. 90:80D2 runs them through the table 90:8000.
The lengths and kinds of the parameters below are what those routines read. Many commands name a picture of the actor:
its number of parts, the offset of the first part, with three parts or more a box (4 bytes), then 5 bytes per part
(80:904A). They lie without a gap from the first to the last in the lower halves of banks CA to D0, which is the test
that every program was followed right.
"""
import argparse
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tools"))
OUT = os.path.join(ROOT, "db", "modules", "anim_data", "trace.txt")

DIRECTORY, ENTRIES = 0x043E3A, 1752
# programs that no entry of the directory leads to; they stand between two others
UNUSED = (0x0755A6, 0x080CA3, 0x080CDD, 0x091243, 0x093A88, 0x095181, 0x095E23)
# tables of pictures that the code reads (first, count, stride)
TABLES = ((0x070138, 16, 3), (0x08059E, 32, 7))
# ten commands 84 ("struck: go to") in bank C8 name $0075, which is
# the middle of a command there. A slip in the game: the address is written down, but not followed.
SLIP = 0x080075
HERE = "bank of the program"
END = (45, 59)              # start again, go to


def commands():
    """{number: (bytes of parameters, [(offset, bank or None for a 24-bit address)])}"""
    c = {n: (0, []) for n in range(101)}
    for n, size in ((31, 2), (32, 1), (46, 1), (47, 1), (49, 2), (50, 3), (51, 4), (52, 5), (53, 2), (54, 3), (55, 1), (56, 1),
                    (63, 2), (64, 2), (66, 1), (69, 2), (70, 2), (71, 4), (77, 2), (80, 4), (86, 2), (89, 6), (90, 1)):
        c[n] = (size, [])
    for n in range(34, 44):                                     # a picture in bank CA + n
        c[n] = (2, [(0, 0xCA + n - 34)])
    c[44] = c[95] = (3, [(0, None)])                            # a second picture, any bank
    c[57] = c[58] = (3, [(1, HERE)])                            # count down / while: go to
    c[59] = c[84] = (2, [(0, HERE)])                            # go to
    c[60] = (8, [(2, 0x90), (4, 0x90)])                         # palettes
    c[61] = (4, [(2, 0x90)])
    c[62] = (8, [(0, 0x90)])
    c[73] = c[74] = c[75] = (2, [(0, 0x90)])
    c[76] = (5, [(0, 0x90)])                                    # throw or shoot: a record of D0:D9A6
    for n, count in ((94, 8), (96, 16), (97, 4), (98, 9), (99, 4), (100, 17)):      # one picture of a list
        c[n] = (3 * count, [(3 * i, None) for i in range(count)])
    return c


class Walk:
    def __init__(self, rom):
        self.rom, self.cmd = rom, commands()
        self.owner = {}             # offset -> start of the command it belongs to
        self.fields = {}            # offset -> (bank or None, address)
        self.problems = []
        for i in range(ENTRIES):
            self.program(self.u24(DIRECTORY + 4 * i) & 0x3FFFFF)
        for a in UNUSED:
            self.program(a)
        for a, n, stride in TABLES:
            for k in range(a, a + n * stride, stride):
                self.fields[k] = (None, self.u24(k))

    def u16(self, a):
        return self.rom[a] | self.rom[a + 1] << 8

    def u24(self, a):
        return self.u16(a) | self.rom[a + 2] << 16

    def parameters(self, pc):
        """Command 87 has a list: the number of parts, then (parts, picture) until they are used up."""
        if self.rom[pc] & 0x7F != 87:
            return self.cmd[self.rom[pc] & 0x7F]
        left, a, out = self.rom[pc + 1], pc + 2, []
        while left > 0:
            left -= self.rom[a]
            out.append((a - pc, None))
            a += 4
        return a - pc - 1, out

    def program(self, start):
        todo = [start]
        while todo:
            pc = todo.pop()
            while pc not in self.owner:
                n = self.rom[pc] & 0x7F
                if n > 100:
                    if self.rom[pc - 1] & 0x7F != 83:           # 83 takes the actor away
                        self.problems.append("%06X: no command %d" % (0xC00000 | pc, n))
                    break
                size, fields = self.parameters(pc)
                for k in range(pc, pc + 1 + size):
                    if k in self.owner:
                        self.problems.append("%06X: inside another command" % (0xC00000 | k))
                    self.owner[k] = pc
                for off, bank in fields:
                    a = pc + 1 + off
                    v = self.u24(a) if bank is None else ((0xC0 | pc >> 16) if bank is HERE else bank) << 16 | self.u16(a)
                    self.fields[a] = (None if bank is None else v >> 16, v)
                    if bank is HERE:
                        todo.append(v & 0x3FFFFF)
                if n in END:
                    break
                pc += 1 + size
            else:
                if self.owner[pc] != pc and pc != SLIP:
                    self.problems.append("%06X: goes into the middle of a command" % (0xC00000 | pc))

    def pictures(self):
        """{address: end} of every picture of actors that a program names."""
        out = {}
        for _bank, v in self.fields.values():
            if 0xCA0000 <= v < 0xD08000:
                a = v & 0x3FFFFF
                parts, first = self.rom[a], self.rom[a + 1]
                out[v] = v + first + 5 * parts if parts else v + 1
                if parts and first != (6 if parts >= 3 else 2):
                    self.problems.append("%06X: not a picture" % v)
        return out


def text(walk):
    out = ["# Written by tools/game/anim.py: every address inside the animation programs. Do not edit.",
           "ptrfield C4:3E3A ptr24 stride=4 count=%d" % ENTRIES]
    for a, (bank, _v) in sorted(walk.fields.items()):
        out.append("ptrfield %02X:%04X %s" % (0xC0 | a >> 16, a & 0xFFFF, "ptr24" if bank is None else "ptr16 bank=%02X" % bank))
    return "\n".join(out) + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    toml = open(os.path.join(ROOT, "game.toml"), encoding="utf-8").read()
    rom = open(os.path.join(ROOT, re.search(r'^file = "(.*)"', toml, re.M)[1]), "rb").read()
    walk = Walk(rom)
    pics = walk.pictures()
    for p in walk.problems:
        print("problem:", p)
    print("%d bytes of programs, %d addresses in them, %d pictures" % (len(walk.owner), len(walk.fields), len(pics)))
    new = text(walk)
    old = open(OUT, encoding="utf-8").read() if os.path.isfile(OUT) else ""
    if args.check:
        print("trace.txt is up to date" if new == old else "trace.txt would change")
        return 0 if new == old and not walk.problems else 1
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        f.write(new)
    return 1 if walk.problems else 0


if __name__ == "__main__":
    sys.exit(main())
