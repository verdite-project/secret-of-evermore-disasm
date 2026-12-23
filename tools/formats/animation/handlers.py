"""Checks commands.txt against the code of the interpreter, read from the ROM.

    python tools/formats/animation/handlers.py [--rom baserom.sfc] [-v]

Every path through the routine of a command is followed (handlerpaths.py): it must leave animCursor behind the parameters, or put there
what it has read as the target of a jump; and all parameters are read, none behind them. A few commands go to a place that the record
holds; the sounds have one path that forgets the parameter.
"""
import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, HERE)

import animfiles as A                         # noqa: E402
from handlerpaths import Machine              # noqa: E402

HANDLERS = 0xD08000                           # AnimHandlers
CURSOR = 0x5D                                 # animCursor
FOLLOW = (0x0FCA02, 0x0FC8DE)                 # they read the parameters of `parts` and `part_goal` (place in the ROM)
ELSEWHERE = {"again", "end", "dying", "check_wall"}      # may go on at a place from the record
FORGETS = {"sound", "sound_often", "sound_charged", "sound_pitch"}     # for an object with bit $20 of flags3


def widths(spec):
    """[(offset, width, type)] of the parameters, and the length; the length is None with a list whose size is a parameter."""
    out, at = [], 0
    for p in spec.params:
        if p.type == "parts":
            return out, None
        for _i in range(p.count):
            out.append((at, A.SIZE[p.type], p.type, p.count))
            at += A.SIZE[p.type]
    return out, at


def check(rom, verbose=False):
    machine, out, count = Machine(rom, ("d", CURSOR), follow=FOLLOW), [], 0
    for number, spec in sorted(A.SPECS.items()):
        entry = 0xD00000 | machine.number(HANDLERS + 2 * number, 2)
        paths = machine.paths(entry, 1, 0, ("c", 0))
        count += len(paths)
        params, length = widths(spec)

        def say(text):
            out.append("%02X %s: a path of $%04X %s" % (number, spec.name, entry & 0xFFFF, text))
        covered = set()
        for p in sorted(paths, key=str):
            covered |= {at + i for at, width in p.reads for i in range(width)}
            if p.end and p.end[0] == "s":
                if (p.end[1], p.end[2], "jump") not in [q[:3] for q in params]:
                    say("goes to what stands at +%d" % p.end[1])
            elif p.end and p.end[0] == "c":
                n = p.end[1]
                if length is None:
                    if n % 4 != 1:                               # the number, then 4 bytes for each part
                        say("leaves %d bytes behind" % n)
                elif n != length and not (n == 0 and spec.name in FORGETS):
                    say("takes %d bytes, the parameters have %d" % (n, length))
            elif spec.name not in ELSEWHERE and length is not None:
                say("ends at an unknown place")
        single = {at + i for at, width, _t, n in params if n == 1 for i in range(width)}
        if single - covered:
            say("does not read all: +%s" % ", +".join(map(str, sorted(single - covered))))
        if length is not None and covered and max(covered) > length - (0 if params and params[-1][1] == 1 else 1):
            say("reads up to +%d" % max(covered))
        if verbose:
            print("%02X %-16s %d paths, %s bytes" % (number, spec.name, len(paths), "any number of" if length is None else length))
    return out, count


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rom", default=os.path.join(ROOT, "baserom.sfc"))
    ap.add_argument("-v", "--verbose", action="store_true")
    a = ap.parse_args()
    messages, paths = check(open(a.rom, "rb").read(), a.verbose)
    for m in messages:
        print(m)
    print("%d commands: %d paths of their code read, %d do not agree" % (len(A.SPECS), paths, len(messages)))
    return 1 if messages else 0


if __name__ == "__main__":
    sys.exit(main())
