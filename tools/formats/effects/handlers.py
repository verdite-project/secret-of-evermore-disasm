"""Checks commands.txt against the code of the 83 commands, read from the ROM.

    python tools/formats/effects/handlers.py [--rom baserom.sfc] [-v]

Every path through the routine of a command is followed (tools/formats/animation/handlerpaths.py). It must leave the script behind the
parameters, or stay where it is (`wait`), or free the slot (`end`), or go where a parameter of the type jump says. The carry tells whether the
next command comes at once or a frame later (`turn`). All parameters are read, none behind them.
"""
import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "animation")]

import effectfiles as E                       # noqa: E402
from handlerpaths import Machine              # noqa: E402

HANDLERS, SCRIPT = 0xD18000, 0x14             # EffectHandlers; EffectSlot::script
ANIM_RUN = 0x1080D2                           # Anim_Run comes back with the record in X and Y
BODY_POS, FEET_POS = 0x0FC824, 0x0FC84C      # Object_GetBodyPos, Object_GetFeetPos leave X
LATER = {"fly"}                               # goes to EffectSlot::lateScript, which `time_limit` has set


def check(rom, verbose=False):
    machine, out, count = Machine(rom, ("y", SCRIPT), script_bank=0x91, same=(ANIM_RUN,), keep=(BODY_POS, FEET_POS)), [], 0
    for number, spec in sorted(E.SPECS.items()):
        entry = 0xD10000 | machine.number(HANDLERS + 2 * number, 2)
        paths = machine.paths(entry, 0, 0, ("c", 0))
        count += len(paths)
        params, at = [], 2
        for p in spec.params:
            for _i in range(p.count):
                params.append((at, E.size_of(p.type), p.type))
                at += E.size_of(p.type)

        def say(text):
            out.append("%d %s: a path of $%04X %s" % (number, spec.name, entry & 0xFFFF, text))
        covered, seen, late = set(), set(), False
        for p in sorted(paths, key=str):
            covered |= {a + i for a, width in p.reads for i in range(width)}
            if p.end == ("c", at):
                turn = {1: "-", 0: "turn", None: "turn?"}[p.carry]
                seen.add(turn)
            elif p.end == ("c", 0):
                seen.add("wait" if p.carry == 0 else "again")
            elif p.end == ("k", 0):
                seen.add("end")
            elif p.end and p.end[0] == "s":
                if (p.end[1], p.end[2], "jump") not in params:
                    say("goes to what stands at +%d" % p.end[1])
            elif p.end is None and spec.name in LATER:
                late = True
            else:
                say("leaves the script at %s, the parameters end at +%d" % (p.end, at))
        want = {f.rstrip("?") if f == "end?" else f for f in spec.flags} - ({"turn"} if "end" in spec.flags else set())
        if spec.flags & {"end"} and "wait" not in spec.flags:
            want = {"end"}
        if not want & {"turn", "turn?", "end"} or "end?" in spec.flags:
            want.add("-")
        if seen != want:
            say("shows %s, the table says %s" % (" ".join(sorted(seen)), " ".join(sorted(want))))
        if spec.name in LATER and not late:
            say("does not go to lateScript")
        missing = {a + i for a, width, _t in params for i in range(width)} - covered
        if missing:
            say("does not read +%s" % ", +".join(map(str, sorted(missing))))
        if covered and max(covered) > at - 1 + (1 if params and params[-1][1] == 1 else 0):
            say("reads up to +%d" % max(covered))
        if verbose:
            print("%2d %-20s %2d paths, %2d bytes, %s" % (number, spec.name, len(paths), at, " ".join(sorted(seen))))
    return out, count


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rom", default=os.path.join(ROOT, "baserom.sfc"))
    ap.add_argument("-v", "--verbose", action="store_true")
    a = ap.parse_args()
    messages, paths = check(open(a.rom, "rb").read(), a.verbose)
    for m in messages:
        print(m)
    print("%d commands: %d paths of their code read, %d do not agree" % (len(E.SPECS), paths, len(messages)))
    return 1 if messages else 0


if __name__ == "__main__":
    sys.exit(main())
