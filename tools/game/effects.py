"""The effect scripts (D1:8110-973E): follow all of them and write the addresses inside them for the database.

    python tools/game/effects.py            write db/modules/effect/trace.txt
    python tools/game/effects.py --check    say whether it would change

A script is a row of words: command * 2, then its parameters. 91:9750 runs one command of each of the 16 slots a frame; the routine
of the command (list of 83 at D1:8000) reads its parameters with `lda $910002,x` ... and adds its length to +14 of the
slot. LONG has the commands with parameters, all others are the word alone. The 53 scripts start where the list at D1:80A6
says; the walk has to use up every byte up to the first routine at 91:973E, and that is checked.
"""
import argparse
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, "db", "modules", "effect", "trace.txt")
SCRIPTS, COUNT, COMMANDS = 0x1180A6, 53, 83
FIRST, END = 0x118110, 0x11973E
UNUSED = 0x118DC2                       # nothing leads here: whole commands with good addresses, up to the start of the next script
NONE = 0xFFFF                           # for an animation: keep the one that runs (91:97BD)
ANIM, PAL, TEXT, SCRIPT = "animation", "palette", "text", "script"
BANK = {ANIM: 0xC4, PAL: 0x90, TEXT: 0xC4, SCRIPT: 0x91}
# command: (length, {offset: what the word there is an address of})
LONG = {0: (4, {2: ANIM}), 1: (4, {2: ANIM}), 2: (12, {10: ANIM}), 3: (6, {4: SCRIPT}), 4: (12, {10: ANIM}), 5: (8, {}),
        6: (14, {2: ANIM}), 7: (32, {}), 9: (4, {2: PAL}), 10: (4, {2: PAL}), 12: (8, {}), 14: (10, {2: PAL}), 16: (6, {}),
        19: (4, {2: SCRIPT}), 27: (4, {}), 29: (4, {}), 30: (4, {}), 31: (6, {}), 37: (10, {8: SCRIPT}), 48: (8, {}),
        50: (8, {}), 61: (4, {2: TEXT})}
STOP = (17, 18, 66, 75)                 # the slot is free again (91:9B5C)


def good(rom, kind, v):
    if kind == ANIM:
        return 0x3E3A <= v < 0x599A and not (v - 0x3E3A) & 3
    if kind == PAL:
        return 0xA7EB <= v < 0xC9AB and not (v - 0xA7EB) & 31
    if kind == SCRIPT:
        return FIRST <= 0x110000 | v < END
    return 0x460AD <= 0x40000 | v < 0x47A7D and not rom[(0x40000 | v) - 1]


def walk(rom):
    """({address of a command: number}, {address of a parameter: kind}, the faults found)"""
    u16 = lambda a: rom[a] | rom[a + 1] << 8
    todo = [0x110000 | u16(SCRIPTS + 2 * i) for i in range(COUNT)] + [UNUSED]
    seen, fields, bad = {}, {}, []
    while todo:
        a = todo.pop()
        while a not in seen:
            c = u16(a)
            if c & 1 or c >= 2 * COMMANDS or not FIRST <= a < END:
                bad.append("%06X: no command" % (0xC00000 | a))
                break
            c //= 2
            seen[a] = c
            size, kinds = LONG.get(c, (2, {}))
            for off, kind in kinds.items():
                v = u16(a + off)
                if v == NONE and kind == ANIM:
                    continue
                fields[a + off] = kind
                if v and not good(rom, kind, v):
                    bad.append("%06X: %04X is no %s" % (0xC00000 | a + off, v, kind))
                if kind == SCRIPT:
                    todo.append(0x110000 | v)
            if c in STOP:
                break
            a += size
    at = FIRST
    for a in sorted(seen):
        if a != at:
            bad.append("%06X-%06X: %s" % (0xC00000 | min(a, at), 0xC00000 | max(a, at), "nothing leads here" if a > at else "two commands overlap"))
        at = a + LONG.get(seen[a], (2,))[0]
    if at != END:
        bad.append("%06X-%06X: nothing leads here" % (0xC00000 | at, 0xC00000 | END))
    return seen, fields, bad


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    toml = open(os.path.join(ROOT, "game.toml"), encoding="utf-8").read()
    rom = open(os.path.join(ROOT, re.search(r'^file = "(.*)"', toml, re.M)[1]), "rb").read()
    seen, fields, bad = walk(rom)
    print("\n".join(bad) + "\n" if bad else "", end="")
    here = {a: k for a, k in fields.items() if rom[a] | rom[a + 1]}
    print("%d commands of %d kinds, %d addresses in them, %d faults" % (len(seen), len(set(seen.values())), len(here), len(bad)))
    new = "# Written by tools/game/effects.py: the addresses in the effect scripts. Do not edit.\n" + "".join(
        "ptrfield %02X:%04X ptr16 bank=%02X\n" % (0xC0 | a >> 16, a & 0xFFFF, BANK[k]) for a, k in sorted(here.items()))
    old = open(OUT, encoding="utf-8").read() if os.path.isfile(OUT) else ""
    if args.check:
        print("trace.txt is up to date" if new == old else "trace.txt would change")
        return 0 if new == old and not bad else 1
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        f.write(new)
    return 0


if __name__ == "__main__":
    sys.exit(main())
