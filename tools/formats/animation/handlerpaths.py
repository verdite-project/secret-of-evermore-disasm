"""Follows the code of a command of a byte code and notes what it takes from the script. Used by handlers.py here and in tools/formats/effects/.

A small abstract machine: a value is a number (`k`, n), a place in the script, n bytes behind the parameters' first one (`c`, n), what was
read from there (`s`, n, width), the address of the record (`r`, n), or None = unknown. Branches go both ways unless the flags are known.
"""
import collections
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
sys.path[:0] = [os.path.join(ROOT, "tools")]

from snesdis.c816 import OPS, OPLEN           # noqa: E402

FARTHEST = 80                   # places beyond this are not told apart
STEPS = 200000

State = collections.namedtuple("State", "pc m x a X Y c z cursor mem stack back reads")
Path = collections.namedtuple("Path", "end carry reads")     # end: ("c", n), ("s", n, width) = a jump, None = a place from elsewhere


class HandlerError(Exception):
    pass


def add(v, n):
    if v is None or v[0] == "s":
        return None
    n = v[1] + n
    if v[0] == "k":
        return "k", n & 0xFFFF
    return (v[0], n) if -8 < n < FARTHEST else None


class Machine:
    """rom; pointer: ("d", address) of the script pointer in low RAM, or ("y", offset) in the record; script_bank: bank from which `long,x`
    reads the script. Places in the ROM: follow: routines that JSL and JML follow too; same: they come back with X = Y; keep: with the X they got."""

    def __init__(self, rom, pointer, script_bank=None, follow=(), same=(), keep=()):
        self.rom, self.pointer, self.script_bank = rom, pointer, script_bank
        self.follow, self.same, self.keep = set(follow), set(same), set(keep)

    def number(self, at, size):
        a = at & 0x3FFFFF
        return int.from_bytes(self.rom[a:a + size], "little")

    def paths(self, start, m, x, cursor):
        """The ways through the routine at `start` as a set of Path. cursor: value of the script pointer at the beginning."""
        out, seen = set(), set()
        first = State(start, m, x, None, None, ("r", 0), None, None, cursor, (), (), (), frozenset())
        work = [first]
        while work:
            s = work.pop()
            if s in seen:
                continue
            seen.add(s)
            if len(seen) > STEPS:
                raise HandlerError("%06X: too many paths" % start)
            for n in self.step(s, out):
                work.append(n)
        return out

    def is_pointer(self, s, mode, arg):
        kind, at = self.pointer
        if kind == "d":
            return mode == "d" and arg == at
        return arg == at and (mode == "ay" and s.Y == ("r", 0) or mode == "ax" and s.X == ("r", 0))

    def step(self, s, out):
        op = self.number(s.pc, 1)
        name, mode = OPS[op]
        size = OPLEN[op][s.m * 2 + s.x]
        arg = self.number(s.pc + 1, size - 1) if size > 1 else 0
        after = s.pc + size
        n = s._replace(pc=after)
        mem = dict(s.mem)
        wide = 1 if s.m else 2

        def read(place, width):
            return n.reads | {(place, width)}

        def flags(v):
            return (0 if v[1] else 1) if v and v[0] == "k" else None

        if name in ("RTS", "RTL"):
            if s.back:
                return [s._replace(pc=s.back[-1], back=s.back[:-1])]
            out.add(Path(s.cursor, s.c, s.reads))
            return []
        if name in ("JSR", "JSL"):
            target = arg if name == "JSL" else s.pc & 0xFF0000 | arg
            if mode in ("a", "al") and (name == "JSR" or target & 0x3FFFFF in self.follow):
                if len(s.back) > 4:
                    raise HandlerError("%06X: calls too deep" % s.pc)
                return [s._replace(pc=target, back=s.back + (after,))]
            at = target & 0x3FFFFF                                       # routines elsewhere leave Y as it is
            return [n._replace(a=None, X=s.Y if at in self.same else s.X if at in self.keep else None, c=None, z=None)]
        if name in ("JML", "JMP"):
            target = arg if name == "JML" else s.pc & 0xFF0000 | arg
            if mode == "a" or mode == "al" and target & 0x3FFFFF in self.follow:
                return [s._replace(pc=target)]
            out.add(Path(s.cursor, None, s.reads))
            return []
        if name == "BRA":
            return [s._replace(pc=after + (arg ^ 0x80) - 0x80)]
        if mode == "r":
            to = s._replace(pc=after + (arg ^ 0x80) - 0x80)
            flag, value = {"BEQ": ("z", 1), "BNE": ("z", 0), "BCS": ("c", 1), "BCC": ("c", 0)}.get(name, (None, None))
            if flag is None:
                return [to, n]
            now = getattr(s, flag)
            if now is not None:
                return [to if now == value else n]
            known = flag == "c"                                          # the zero flag says nothing about a value that is unknown
            return [to._replace(c=value), n._replace(c=1 - value)] if known else [to, n]
        if name in ("REP", "SEP"):
            v = int(name == "SEP")
            return [n._replace(m=v if arg & 0x20 else s.m, x=v if arg & 0x10 else s.x, c=v if arg & 1 else s.c,
                               z=v if arg & 2 else s.z)]
        if name in ("CLC", "SEC"):
            return [n._replace(c=int(name == "SEC"))]
        if name in ("PHA", "PHX", "PHY", "PHB", "PHK", "PHP", "PHD", "PEA", "PEI", "PER"):
            v = {"PHA": s.a, "PHX": s.X, "PHY": s.Y}.get(name)
            return [n._replace(stack=s.stack + ((name, v),))]
        if name in ("PLA", "PLX", "PLY", "PLB", "PLP", "PLD"):
            if name == "PLB" and s.stack and s.stack[-1][0] == "PEA":     # one byte of the two
                return [n._replace(stack=s.stack[:-1] + (("PHB", None),))]
            v, stack = (s.stack[-1][1], s.stack[:-1]) if s.stack else (None, ())
            n = n._replace(stack=stack)
            return [n._replace(**{"PLA": {"a": v, "z": flags(v)}, "PLX": {"X": v}, "PLY": {"Y": v}}.get(name, {}))]
        moves = {"TAX": ("a", "X"), "TAY": ("a", "Y"), "TXA": ("X", "a"), "TYA": ("Y", "a"), "TXY": ("X", "Y"), "TYX": ("Y", "X")}
        if name in moves:
            v = getattr(s, moves[name][0])
            return [n._replace(**{moves[name][1]: v}, z=flags(v))]
        if name == "TDC":
            return [n._replace(a=("k", 0), z=1)]
        if name in ("INX", "INY", "DEX", "DEY") or mode == "acc" and name in ("INC", "DEC"):
            r = {"X": "X", "Y": "Y"}.get(name[2], "a")
            v = add(getattr(s, r), 1 if name[0] == "I" else -1)
            return [n._replace(**{r: v}, z=flags(v))]
        if name in ("INC", "DEC"):
            if self.is_pointer(s, mode, arg):
                v = add(s.cursor, 1 if name == "INC" else -1)
                return [n._replace(cursor=v, z=None)]                    # the carry into the next byte is not followed
            if mode == "d":
                mem.pop(arg, None)
            return [n._replace(mem=tuple(sorted(mem.items())), z=None)]
        if name in ("LDA", "LDX", "LDY"):
            r = {"LDA": "a", "LDX": "X", "LDY": "Y"}[name]
            v = None
            if mode in ("im", "ix"):
                v = ("k", arg)
            elif self.is_pointer(s, mode, arg):
                v = s.cursor
            elif mode == "d":
                v = mem.get(arg)
            elif mode in ("dil", "dily") and self.pointer == ("d", arg):
                base = s.cursor
                if mode == "dily":                                       # the place may stand in Y while the pointer is 0
                    base = s.Y if s.cursor == ("k", 0) else add(s.cursor, s.Y[1]) if s.Y and s.Y[0] == "k" else None
                if base and base[0] == "c":
                    v = ("s", base[1], wide)
                    n = n._replace(reads=read(base[1], wide))
            elif mode == "alx" and self.script_bank is not None and arg >> 16 == self.script_bank and s.X and s.X[0] == "c":
                v = ("s", s.X[1] + (arg & 0xFFFF), wide)
                n = n._replace(reads=read(v[1], wide))
            return [n._replace(**{r: v}, z=flags(v))]
        if name in ("STA", "STX", "STY", "STZ"):
            v = ("k", 0) if name == "STZ" else getattr(s, {"STA": "a", "STX": "X", "STY": "Y"}[name])
            if self.is_pointer(s, mode, arg):
                return [n._replace(cursor=v)]
            if mode == "d":
                mem[arg] = v
                return [n._replace(mem=tuple(sorted(mem.items(), key=str)))]
            return [n]
        if name in ("ADC", "SBC"):
            v = None
            carry = s.c if s.c is not None or not (s.a and s.a[0] == "c") else int(name == "SBC")      # sums of small numbers leave none
            if mode == "im" and carry is not None:
                v = add(s.a, arg + carry if name == "ADC" else -arg - 1 + carry)
            return [n._replace(a=v, c=0 if v and v[0] in "cr" else None, z=flags(v))]
        if name in ("CMP", "CPX", "CPY"):
            v = getattr(s, {"CMP": "a", "CPX": "X", "CPY": "Y"}[name])
            if mode in ("im", "ix") and v and v[0] == "k":
                return [n._replace(c=int(v[1] >= arg), z=int(v[1] == arg))]
            return [n._replace(c=None, z=None)]
        if name in ("AND", "ORA", "EOR", "ASL", "LSR", "ROL", "ROR") and mode in ("acc", "im", "d", "sr", "a", "ax", "ay", "al", "alx", "dil"):
            shifts = mode == "acc" or name in ("ASL", "LSR", "ROL", "ROR")
            keep = s.a if not shifts and name == "AND" and arg == 0xFF and mode == "im" else None
            if mode == "acc" or not shifts:
                return [n._replace(a=keep, z=None, c=None if shifts else s.c)]
            if mode == "d":
                mem.pop(arg, None)
            return [n._replace(mem=tuple(sorted(mem.items(), key=str)), z=None, c=None)]
        if name in ("BIT", "TSB", "TRB"):
            return [n._replace(z=None)]
        if name in ("XBA", "NOP"):
            return [n._replace(a=None if name == "XBA" else s.a, z=None)]
        raise HandlerError("%06X: %s is not known here" % (s.pc, name))
