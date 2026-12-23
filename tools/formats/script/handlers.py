"""Checks commands.txt against the code of the interpreter, read from the ROM.

    python tools/formats/script/handlers.py [--rom baserom.sfc] [-v]

Every path through the handler of a command is followed. What it takes from the script is noted: bytes ([$82] read, $82
counted up), values (calls of Script_Evaluate and Script_EvaluateObject), a list of arguments (Script_ReadArguments), a new
place for the script ($82 set). Each path must take what the parameters say. The carry at the end tells whether the script goes on
at once (set) or gives up its turn (clear). For the operations of expressions: the bytes behind the operation and what is
taken from and put on the stack.
"""
import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
sys.path[:0] = [HERE, os.path.join(ROOT, "tools")]

import scriptlang as L                          # noqa: E402
from snesdis.c816 import OPS, OPLEN           # noqa: E402

COMMANDS, OPERATIONS = 0xE8BD, 0xF041         # ScriptCommands, ScriptOperations (bank CC)
EVALUATE, EVALUATE_OBJECT, ARGUMENTS, NEXT = 0xEA43, 0xEC8E, 0xD315, 0xEA49
FIRST, LAST = 0xCE2A, 0xF220                  # code that is followed; calls out of it take nothing from the script
TABLES = {0xE100: 6, 0xE6F8: 28}              # jump tables of handlers: entries
POINTER = 0x82
SIZES = {**L.SIZES, **L.TARGETS}


class Walk:
    def __init__(self, rom):
        self.rom = rom

    def byte(self, a):
        return self.rom[0x0C0000 | a]

    def word(self, a):
        return self.byte(a) | self.byte(a + 1) << 8

    def paths(self, start, stop=()):
        """{(what is taken, end)} of all paths from `start`. Taken: a tuple of numbers of bytes, "e" and "a". End: "set", "clear",
        "?" (carry unknown), "stop" (STP), or a value of `stop` that was jumped to."""
        out, seen, work = set(), set(), [(start, 0, 0, None, (), 0, 0, (), 0)]
        while work:
            state = work.pop()
            if state in seen:
                continue
            seen.add(state)
            pc, m, x, carry, taken, read, count, back, depth = state

            def go(to, **kw):
                s = dict(pc=to, m=m, x=x, carry=carry, taken=taken, read=read, count=count, back=back, depth=depth)
                s.update(kw)
                if len(s["taken"]) < 24 and len(s["back"]) < 6:
                    work.append(tuple(s.values()))

            def finish(end):
                out.add((taken + ((count,) if count else ()), end, depth))
            if pc in stop:
                finish(stop[pc])
                continue
            op = self.byte(pc)
            name, mode = OPS[op]
            size = OPLEN[op][m * 2 + x]
            arg = self.word(pc + 1) if size > 2 else self.byte(pc + 1) if size == 2 else 0
            after = pc + size
            pending = (count,) if count else ()             # a read of 16 bits may go one byte too far
            if name == "STP":
                finish("stop")
            elif name in ("RTS", "RTL"):
                if back:
                    go(back[-1], back=back[:-1])
                else:
                    finish({1: "set", 0: "clear", None: "?"}[carry])
            elif name == "JSL" and self.byte(pc + 3) == 0x8C and arg in (EVALUATE, EVALUATE_OBJECT):
                go(after, taken=taken + pending + ("e",), read=0, count=0, carry=None)
            elif name == "JSL":
                go(after, carry=None)
            elif name == "JSR" and mode == "a" and arg == ARGUMENTS:
                go(after, taken=taken + pending + ("a",), read=0, count=0, carry=None)
            elif name == "JSR" and mode == "a" and FIRST <= arg < LAST:
                go(arg, back=back + (after,))
            elif name == "JML" or name == "JMP" and mode == "a" and not FIRST <= arg < LAST:
                finish("?")
            elif name == "JMP" and mode == "a":
                go(arg)
            elif name == "JMP" and mode == "axi":
                for i in range(TABLES[arg]):
                    go(self.word(arg + 2 * i), carry=None)
            elif mode == "r":
                to = after + (arg ^ 0x80) - 0x80
                if name == "BRA" or not (name == "BCC" and carry == 1 or name == "BCS" and carry == 0):
                    go(to, carry={"BCC": 0, "BCS": 1}.get(name, carry))
                if name != "BRA" and not (name == "BCC" and carry == 0 or name == "BCS" and carry == 1):
                    go(after, carry={"BCC": 1, "BCS": 0}.get(name, carry))
            elif name in ("REP", "SEP"):
                v = int(name == "SEP")
                go(after, m=v if arg & 0x20 else m, x=v if arg & 0x10 else x, carry=v if arg & 1 else carry)
            elif name in ("SEC", "CLC"):
                go(after, carry=int(name == "SEC"))
            elif mode == "dil" and arg == POINTER:
                go(after, read=max(read, count + (1 if m else 2)), carry=None if name in ("ADC", "SBC", "CMP") else carry)
            elif mode == "d" and arg == POINTER and name == "INC":
                go(after, count=count + 1)
            elif mode == "d" and arg == POINTER and name == "STA":
                go(after, taken=taken + ((max(read, count),) if max(read, count) else ()) + ("to",), read=0, count=0)
            elif (name, arg, m) in (("ORA", 0xFF00, 0), ("AND", 0x00FF, 0)):
                go(after, read=read - 1 if read > count else read)      # only the first byte of the two is used
            elif name in ("ADC", "SBC", "CMP", "CPX", "CPY", "ASL", "LSR", "ROL", "ROR", "PLP", "XCE"):
                go(after, carry=None)
            elif name in ("PHA", "PHX", "PHY", "PLA", "PLX", "PLY"):
                go(after, depth=depth + (1 if name[1] == "H" else -1))
            else:
                go(after)
        return out


def wanted(spec):
    """What a path of this command must take: list of numbers of bytes, "e", "a", "e*" (a list up to a 0)."""
    out, size = [], 0
    for p in spec.params:
        if p.type in ("expr", "object", "addr", "args", "exprs0"):
            if size:
                out.append(size)
            size = 0
            out.append({"args": "a", "exprs0": "e*"}.get(p.type, "e"))
        else:
            size += SIZES.get(p.type) or (1 if p.type.split(".")[0].endswith("L") else 2)
    return out + ([size] if size else [])


def matches(taken, want, number, jumps):
    taken = list(taken)
    if "to" in taken:                       # what is read before the script gets a new place
        if not jumps:
            return False
        taken = taken[:taken.index("to")]
    if want and want[-1] == "e*":
        n = len(want) - 1
        return taken[:n] == want[:-1] and len(taken) > n and set(taken[n:]) == {"e"}
    return taken == want


def check(rom):
    """Messages about what does not agree, and the number of paths read."""
    walk, out, paths = Walk(rom), [], 0
    for n, spec in sorted(L.SPECS.items()):
        entry = walk.word(COMMANDS + 2 * n)
        found = walk.paths(entry)
        paths += len(found)
        ends = {e for _t, e, _d in found}
        if ("none" in spec.flags) != (ends == {"stop"}):
            out.append("%02X %s: the handler $%04X %s" % (n, spec.name, entry, "is a stop" if ends == {"stop"} else "is no stop"))
            continue
        if "none" in spec.flags:
            continue
        want = wanted(spec)
        jumps = any(p.type.startswith("jump") for p in spec.params)
        for taken, _end, _depth in sorted(found, key=str):
            if not matches(taken, want, n, jumps):
                out.append("%02X %s: a path of $%04X takes %s, the parameters are %s" % (n, spec.name, entry, taken, want))
        if ("turn" in spec.flags) != ("clear" in ends) and ends != {"?"}:
            out.append("%02X %s: `turn` does not agree with the carry at the end of $%04X (%s)" % (n, spec.name, entry, ", ".join(sorted(ends))))
    for n, op in sorted(L.OPS.items()):
        entry = walk.word(OPERATIONS + 2 * n)
        if entry == 0xF03F or n == 0:
            if op.kind != "-":
                out.append("expr %02X: not used by the interpreter" % n)
            continue
        found = walk.paths(entry, {NEXT: "next"})
        paths += len(found)
        size = 0
        if op.kind in ("literal", "variable") and not isinstance(op.what, int):
            size = (1 if op.what.endswith("8") else 2) if op.kind == "literal" else 1 if op.what.split(".")[0].endswith("L") else 2
        depth = {"binary": -2, "push": 2}.get(op.kind, 0)
        for taken, end, d in found:
            if taken != tuple([size] if size else []) or d != depth or end != "next":
                out.append("expr %02X %s %s: a path of $%04X takes %s, stack %+d" % (n, op.kind, op.what, entry, taken, d))
    return out, paths


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rom", default=os.path.join(ROOT, "baserom.sfc"))
    a = ap.parse_args()
    messages, paths = check(open(a.rom, "rb").read())
    for m in messages:
        print(m)
    used = sum("none" not in s.flags for s in L.SPECS.values())
    print("%d commands, %d of them in use, and %d operations: %d paths of their code read, %d do not agree" % (
        len(L.SPECS), used, len(L.OPS), paths, len(messages)))
    return 1 if messages else 0


if __name__ == "__main__":
    sys.exit(main())
