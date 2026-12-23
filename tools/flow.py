"""What a routine and everything it calls takes, changes and needs: registers, direct-page cells, widths.

    python tools/flow.py NAME|ADDRESS ...       the result for these routines

Used by tools/headers.py, which compares it with the comments above the routines.

Every routine is followed from its entry over all branches, jumps and tables of jumps, with symbols for what the registers and
the cells 7E:0000-00FF hold at the entry; a call puts in the result of the routine that is called. A register or cell that has
its own value again at every return is kept, whatever happened between (PHX/PLX, STX $12/LDX $12, two halves of A). A jump to
another routine with nothing left on the stack counts as a call and a return.

What it cannot see, and says so in `notes`:
  a jump or call through RAM without `ijump` line, a target in RAM   "unknown target"
  a store through a pointer or with an index on the direct page       "indexed store"; the first cell counts as written
  a routine that takes its own return address from the stack          "pops the return address"
What it finds to be written there is right all the same; only what such a routine leaves to the caller further up is not followed.
"""
import collections
import heapq
import os
import sys

TOOLS = os.path.dirname(os.path.abspath(__file__))
if os.path.abspath(sys.path[0]) != TOOLS:
    sys.path[0] = TOOLS
from snesdis import db as dbmod                      # noqa: E402
from snesdis.c816 import OPS, canon, fa, to_off, parse_addr      # noqa: E402
from snesdis.model import analysis, regs            # noqa: E402
from snesdis.trace import run as tracemod           # noqa: E402

# an RTS to an address that is computed and pushed: the first of the places it can lead to
PUSHED = {"CC:CC71": ["CC:CC72"]}
T = frozenset("T")                                  # any other value
Z = frozenset("Z")                                  # zero in the upper half of an index register
REGS = ("A0", "A1", "X0", "X1", "Y0", "Y1", "C", "B", "D")
WRITES_M = {"STA", "STZ"}
RMW = {"INC", "DEC", "ASL", "LSR", "ROL", "ROR", "TSB", "TRB"}
LOAD = {"LDA": "A", "LDX": "X", "LDY": "Y"}
STORE = {"STA": "A", "STX": "X", "STY": "Y"}
ALU = {"ADC", "SBC", "AND", "ORA", "EOR"}
CMP = {"CMP": "A", "CPX": "X", "CPY": "Y", "BIT": "A"}
DP_CELLS = 0x100
COND_C = (0x90, 0xB0)
NO_MEM = ("imp", "acc", "im", "ix", "i8", "r", "rl", "bm")
INDEXED = {"dx": "X", "dy": "Y", "dxi": "X", "diy": "Y", "dily": "Y", "sry": "Y", "ax": "X", "ay": "Y", "alx": "X", "axi": "X"}


def const(v, i):
    """Byte i of a constant of 16 bits, which stays whole: an address that is pushed for RTS."""
    return frozenset((("k", v, i),))


ENTRY = {r: frozenset((r,)) for r in REGS}
CELL = [frozenset((i,)) for i in range(DP_CELLS)]


class State:
    __slots__ = ("r", "mem", "stk", "ms", "xs", "as_")

    def __init__(self):
        self.r = dict(ENTRY)
        self.mem = {}                                # cell -> value, only those that differ from the entry
        self.stk = ()                                # bytes pushed since the entry, last = top
        self.ms = self.xs = False                    # width set since the entry
        self.as_ = None                              # A = stack pointer at this depth

    def copy(self):
        s = State.__new__(State)
        s.r, s.mem, s.stk, s.ms, s.xs, s.as_ = dict(self.r), dict(self.mem), self.stk, self.ms, self.xs, self.as_
        return s

    def cell(self, a):
        return self.mem.get(a, CELL[a])

    def join(self, o):
        """Take the other state in; True if this one changed."""
        ch = False
        mine = self.r
        for k, v in o.r.items() - mine.items():
            if not v <= mine[k]:
                mine[k], ch = mine[k] | v, True
        mine = self.mem
        for k, v in list(o.mem.items() - mine.items()) + [(k, CELL[k]) for k in mine.keys() - o.mem.keys()]:
            u = mine.get(k, CELL[k])
            if not v <= u:
                mine[k], ch = u | v, True
        if self.stk != o.stk:
            n = min(len(self.stk), len(o.stk))
            a, b = self.stk[len(self.stk) - n:], o.stk[len(o.stk) - n:]
            s = tuple(x | y for x, y in zip(a, b))
            if s != self.stk:
                self.stk, ch = s, True
        if self.ms and not o.ms:
            self.ms, ch = False, True
        if self.xs and not o.xs:
            self.xs, ch = False, True
        if self.as_ != o.as_ and self.as_ is not None:
            self.as_, ch = None, True
        return ch


class Summary:
    __slots__ = ("exit", "used", "need_m", "need_x", "need_db", "out_m", "out_x", "writes", "notes", "calls", "deep")

    def __init__(self):
        self.exit = None                             # State at the returns, None = never returns
        self.used = set()                            # entry symbols whose value matters
        self.need_m = self.need_x = False            # the width at the entry matters
        self.need_db = set()                         # "low" (RAM below $2000), "io" (registers) or a bank
        self.out_m, self.out_x = set(), set()        # widths at the returns: "same", 0 (16 bits), 1
        self.writes = set()                          # RAM addresses written, by this one and those it calls
        self.notes = set()
        self.calls = set()
        self.deep = False                            # returns to the caller's caller

    def same(self, o):
        """Do the callers get the same from both?"""
        a, b = self.exit, o.exit
        if (a is None) != (b is None) or a is not None and (a.r != b.r or a.mem != b.mem or a.ms != b.ms or a.xs != b.xs):
            return False
        return (self.used, self.need_m, self.need_x, self.need_db, self.deep) == (o.used, o.need_m, o.need_x, o.need_db, o.deep)

    # --- what a header should say
    def lost(self, reg):
        """Does A, X or Y come back changed?"""
        return self.exit is not None and any(self.exit.r[reg + h] != ENTRY[reg + h] for h in "01")

    def cells(self, lo=0, hi=DP_CELLS):
        """Direct-page cells that do not come back as they were."""
        if self.exit is None:
            return sorted(a & 0xFFFF for a in self.writes if lo <= a - 0x7E0000 < hi)
        return sorted(a for a, v in self.exit.mem.items() if lo <= a < hi and v != CELL[a])

    def takes(self):
        regs_ = [r for r in "AXY" if r + "0" in self.used or r + "1" in self.used]
        return regs_, "C" in self.used, sorted(c for c in self.used if isinstance(c, int))


class Flow:
    def __init__(self, database=None):
        self.db = database or dbmod.DB()
        self.p = p = analysis.Program(tracemod.load_image(self.db), self.db)
        rc = regs.RegContexts(p)
        rc._graph()
        self.sites = rc.site_table
        for site, targets in PUSHED.items():
            self.sites[to_off(parse_addr(site))] = ([to_off(parse_addr(t)) for t in targets], False)
        self.rc = rc
        self.sum = {}
        self.leaders = set()
        for off in p.insn_offs:
            ins = p.insn[off]
            if ins.tgt is not None and ins.op not in (0x20, 0x22):
                self.leaders.add(ins.tgt)
        for ents, _call in self.sites.values():
            self.leaders.update(ents)
        self.entries = set(p.routines)
        for a, lb in self.db.labels.items():
            o = to_off(a)
            if o is not None and o < p.n and p.kind[o] == 1 and lb.kind in ("routine", "entry"):
                self.entries.add(o)
        self.entries |= rc.call_entries
        for ents, call in self.sites.values():
            if call:
                self.entries.update(ents)
        self._run()

    def _run(self):
        order = sorted(self.entries)
        ranks = self.rc._ranks(order)
        order.sort(key=lambda c: ranks[c])
        rank = {e: i for i, e in enumerate(order)}
        callers = collections.defaultdict(set)
        todo, self.rounds = set(range(len(order))), 0
        while todo:                                  # rounds from the lowest routine up, so that a caller finds its callees done
            self.rounds += 1
            if self.rounds > 60:
                raise SystemExit("flow: no fixed point")
            now, todo = sorted(todo), set()
            here = set(now)
            heapq.heapify(now)
            while now:
                i = heapq.heappop(now)
                e = order[i]
                old = self.sum.get(e)
                new = self.follow(e)
                for c in new.calls:
                    callers[c].add(e)
                self.sum[e] = new
                if old is None and new.exit is None or old is not None and old.same(new):
                    continue
                for c in callers[e]:
                    j = rank[c]
                    if j <= i:
                        todo.add(j)
                    elif j not in here:
                        here.add(j)
                        heapq.heappush(now, j)
        again = True                                 # what is written by those that are called
        while again:
            again = False
            for e in order:
                w = self.sum[e].writes
                n = len(w)
                for c in self.sum[e].calls:
                    if c in self.sum:
                        w |= self.sum[c].writes
                again |= len(w) != n

    # ---------------------------------------------------------------- one routine
    def follow(self, entry):
        S = Summary()
        states = {entry: State()}
        work, waits = [entry], {entry}
        n = 0
        while work:
            n += 1
            if n > 200000:
                raise SystemExit("flow: %s does not settle" % fa(canon(entry)))
            off = heapq.heappop(work)
            waits.discard(off)
            st = states[off].copy()
            while off is not None:
                succ = self.step(off, st, S)
                off = None
                for i, (t, s) in enumerate(succ):
                    if t not in self.p.insn:
                        S.notes.add("leaves the code at %s" % fa(canon(t)))
                        continue
                    if not s.stk and s.as_ is None and t in self.entries and t != entry:
                        self.tail(t, s if len(succ) == 1 else s.copy(), S)
                        continue
                    if len(succ) == 1 and t not in self.leaders and t not in states:
                        off, st = t, s
                        continue
                    old = states.get(t)
                    if old is None:
                        states[t] = s.copy() if len(succ) > 1 else s
                    elif not old.join(s):
                        continue
                    if t not in waits:
                        waits.add(t)
                        heapq.heappush(work, t)
        return S

    def tail(self, t, st, S):
        """A jump to another routine with nothing on the stack is a call and a return."""
        ms, xs = st.ms, st.xs
        back = self.call(t, st, S, [t])
        c = self.sum.get(t)
        S.deep |= c is not None and c.deep
        if back:
            S.out_m |= {self.p.insn[t].m if w == "same" and ms else w for w in c.out_m}
            S.out_x |= {self.p.insn[t].x if w == "same" and xs else w for w in c.out_x}
            if S.exit is None:
                S.exit = st
            else:
                S.exit.join(st)

    @staticmethod
    def use(S, v):
        for a in v:
            if a != "T" and a != "Z":
                if isinstance(a, tuple):
                    if a[0] == "P":
                        Flow.use(S, a[1])
                else:
                    S.used.add(a)

    def call(self, off, st, S, targets):
        """State after a call -> False when nothing comes back."""
        if not targets:
            S.notes.add("unknown target at %s" % fa(canon(off)))
            for r in REGS[:7]:
                st.r[r] = T
            return True
        out = None
        for t in targets:
            S.calls.add(t)
            c = self.sum.get(t)
            if c is None:
                continue
            for a in c.used:
                if isinstance(a, int):
                    self.use(S, st.cell(a))
                else:
                    self.use(S, st.r.get(a, T))
            if c.need_m and not st.ms:
                S.need_m = True
            if c.need_x and not st.xs:
                S.need_x = True
            if st.r["B"] == ENTRY["B"]:
                S.need_db |= c.need_db
            if c.deep:
                S.notes.add("%s can return to the caller of this one" % self.name(t))
            if c.exit is None:
                continue
            e = c.exit
            s = st.copy()
            for r in REGS:
                v = frozenset()
                for a in e.r[r]:
                    v |= st.cell(a) if isinstance(a, int) else st.r[a] if a in st.r else frozenset((a,)) if isinstance(a, str) else T
                s.r[r] = v
            for cell, val in e.mem.items():
                v = frozenset()
                for a in val:
                    v |= st.cell(a) if isinstance(a, int) else st.r[a] if a in st.r else T
                s.mem[cell] = v
            s.ms, s.xs = st.ms or e.ms, st.xs or e.xs
            s.as_ = None
            if out is None:
                out = s
            else:
                out.join(s)
        if out is None:
            return False
        st.r, st.mem, st.ms, st.xs, st.as_ = out.r, out.mem, out.ms, out.xs, None
        return True

    def name(self, off):
        lab = self.p.labels.get(off)
        return lab.name if lab else fa(canon(off))

    def pop(self, st, S):
        if st.stk:
            v = st.stk[-1]
            st.stk = st.stk[:-1]
            return v
        S.notes.add("pops the return address")
        S.deep = True
        return T

    def step(self, off, st, S):
        p = self.p
        ins = p.insn[off]
        op, m, x = ins.op, ins.m, ins.x
        mn, mode = OPS[op]
        nxt = off + ins.ln
        r = st.r
        use = self.use

        def width(nx):
            """An index register loses its upper half when it becomes 8 bits wide."""
            t = p.insn.get(nx)
            if t is not None and t.x and not x:
                r["X1"] = r["Y1"] = Z
            return [(nx, st)]

        # --- calls, jumps, returns
        if op in (0x20, 0x22, 0xFC):
            if op == 0xFC:
                use(S, r["X0"]), use(S, r["X1"])
                tg = self.table(off, ins)
            else:
                tg = [ins.tgt] if ins.tgt is not None and p.kind[ins.tgt] == 1 else []
            return width(nxt) if self.call(off, st, S, tg) else []
        if op in (0x60, 0x6B, 0x40):
            size = 2 if op == 0x60 else 3
            if op != 0x40 and st.stk:
                low = st.stk[-1]
                if off in self.sites or all(a[0] == "k" for a in low if isinstance(a, tuple)) and all(isinstance(a, tuple) for a in low):
                    if off in self.sites:
                        tg = self.sites[off][0]
                    else:                            # the bank of an RTL is that of the program
                        tg = [to_off(p.run_bank(off) << 16 | a[1] + 1 & 0xFFFF) for a in low]
                    for _ in range(min(size, len(st.stk))):
                        use(S, self.pop(st, S))
                    return [(t, st) for t in tg]
                S.notes.add("return with %d bytes on the stack at %s" % (len(st.stk), fa(canon(off))))
                if len(st.stk) >= size:
                    return []
            e = st.copy()
            e.stk = ()
            S.out_m.add(m if st.ms else "same")
            S.out_x.add(x if st.xs else "same")
            if S.exit is None:
                S.exit = e
            else:
                S.exit.join(e)
            return []
        if op in (0x4C, 0x5C, 0x80, 0x82):
            if ins.tgt is None:
                S.notes.add("unknown target at %s" % fa(canon(off)))
                return []
            return [(ins.tgt, st)]
        if op in (0x6C, 0xDC, 0x7C):
            if op == 0x7C:
                use(S, r["X0"]), use(S, r["X1"])
            tg = self.table(off, ins) if op == 0x7C else self.sites.get(off, ((), False))[0]
            if not tg:
                S.notes.add("unknown target at %s" % fa(canon(off)))
            return [(t, st) for t in tg]
        if op in regs.COND:
            if op in COND_C:
                use(S, r["C"])
            return [(ins.tgt, st), (nxt, st)] if ins.tgt is not None else [(nxt, st)]
        if op in (0x00, 0x02, 0xDB):
            S.notes.add("stops at %s" % fa(canon(off)))
            return []

        # --- widths at the entry
        wide_a = mn in ("LDA", "STA", "STZ", "ADC", "SBC", "AND", "ORA", "EOR", "CMP", "BIT", "PHA", "PLA", "TXA", "TYA") or mn in RMW
        wide_x = mn in ("LDX", "LDY", "STX", "STY", "CPX", "CPY", "PHX", "PHY", "PLX", "PLY", "TAX", "TAY", "TXY", "TYX", "INX", "INY", "DEX", "DEY", "TSX")
        if mn in ("INX", "INY", "DEX", "DEY", "TAX", "TAY", "TXY", "TYX"):
            wide_x = True
        if wide_a and not st.ms:
            S.need_m = True
        if (wide_x or mode in INDEXED and mode != "axi" or mode == "bm") and not st.xs:
            S.need_x = True

        an = 1 if m else 2
        xn = 1 if x else 2
        if op == 0xC2 or op == 0xE2:
            if ins.val & 0x20:
                st.ms = True
            if ins.val & 0x10:
                st.xs = True
            if ins.val & 1:
                r["C"] = T
            return width(nxt)

        # --- memory operand
        if mode not in NO_MEM and mn not in ("PEA", "PEI", "PER"):
            idx = INDEXED.get(mode)
            if idx:
                use(S, r[idx + "0"])
                if not x:
                    use(S, r[idx + "1"])
            size = an if wide_a else xn
            addr, cells = None, None
            stack = mode == "sr"
            if mode in ("di", "dxi", "diy", "dil", "dily"):
                a0, _ = self.dp(ins)
                if a0 is not None:
                    for i in range(3 if mode in ("dil", "dily") else 2):
                        if a0 + i < DP_CELLS:
                            use(S, st.cell(a0 + i))
                if mode in ("di", "dxi", "diy") and r["B"] == ENTRY["B"]:
                    S.need_db.add(self.bank(off))
            elif mode == "sry":
                pass
            elif not stack:
                addr, _ = p.mem_address(ins)
                if mode in ("a", "ax", "ay") and r["B"] == ENTRY["B"]:
                    S.need_db.add(self.need_bank(off, ins.val, idx))
                if addr is not None:
                    k = p.ram_key(addr)
                    if k is not None and k < 0x7E0000 + DP_CELLS and not idx and k >= 0x7E0000:
                        cells = [k - 0x7E0000 + i for i in range(size) if k - 0x7E0000 + i < DP_CELLS]
                    addr = k
            pos = [len(st.stk) - (ins.val + i) for i in range(size)] if stack else []

            def read():
                if cells is not None:
                    v = [st.cell(c) for c in cells]
                    return v + [T] * (size - len(v))
                if stack:
                    return [st.stk[q] if 0 <= q < len(st.stk) else frozenset(("S",)) for q in pos]
                return [T] * size

            def write(vals):
                if cells is not None:
                    for c, v in zip(cells, vals):
                        st.mem[c] = v
                        if v == CELL[c]:
                            del st.mem[c]
                        S.writes.add(0x7E0000 + c)
                    return
                for v in vals:
                    use(S, v)
                if stack:
                    s = list(st.stk)
                    for q, v in zip(pos, vals):
                        if 0 <= q < len(s):
                            s[q] = v
                        else:
                            S.notes.add("writes into the stack of the caller")
                    st.stk = tuple(s)
                elif addr is not None:
                    S.writes.update(addr + i for i in range(size))
                    if idx and mode in ("dx", "dy") and addr < 0x7E0000 + DP_CELLS:
                        S.notes.add("indexed store to 7E:%04X at %s" % (addr & 0xFFFF, fa(canon(off))))
                        for i in range(size):
                            st.mem[addr - 0x7E0000 + i] = T

            if mn in LOAD:
                v = read()
                for i, b in enumerate(v):
                    r[LOAD[mn] + str(i)] = b
                if mn != "LDA" and x:
                    r[LOAD[mn] + "1"] = Z
                if mn == "LDA":
                    st.as_ = None
            elif mn in STORE:
                write([r[STORE[mn] + str(i)] for i in range(size)])
            elif mn == "STZ":
                write([T] * size)
            elif mn in RMW:
                for v in read():
                    use(S, v)
                if mn in ("ROL", "ROR"):
                    use(S, r["C"])
                if mn in ("TSB", "TRB"):
                    for i in range(size):
                        use(S, r["A%d" % i])
                elif mn not in ("INC", "DEC"):
                    r["C"] = T
                write([T] * size)
            elif mn in ALU or mn in CMP:
                for v in read():
                    use(S, v)
                reg = CMP.get(mn, "A")
                for i in range(size):
                    use(S, r[reg + str(i)])
                if mn in ("ADC", "SBC"):
                    use(S, r["C"])
                if mn in ALU:
                    for i in range(size):
                        r["A%d" % i] = T
                    st.as_ = None
                if mn in ("ADC", "SBC", "CMP", "CPX", "CPY"):
                    r["C"] = T
            return [(nxt, st)]

        # --- registers and stack
        if mn == "LDA":
            for i in range(an):
                r["A%d" % i] = T if m else const(ins.val, i)
            st.as_ = None
        elif mn in ("LDX", "LDY"):
            r[mn[2] + "0"], r[mn[2] + "1"] = T, Z if x else T
        elif mn in ALU or mn in CMP:
            reg = CMP.get(mn, "A")
            for i in range(an if reg == "A" else xn):
                if not (mn == "AND" and (ins.val >> (8 * i)) & 0xFF == 0):
                    use(S, r[reg + str(i)])
            if mn in ("ADC", "SBC"):
                use(S, r["C"])
            if mn in ALU:
                d = st.as_
                for i in range(an):
                    b = (ins.val >> (8 * i)) & 0xFF
                    if mn == "AND" and b == 0xFF or mn in ("ORA", "EOR") and b == 0:
                        continue
                    r["A%d" % i] = T
                st.as_ = None if d is None or m or mn not in ("ADC", "SBC") else d + (ins.val if mn == "SBC" else -ins.val)
            if mn in ("ADC", "SBC", "CMP", "CPX", "CPY"):
                r["C"] = T
        elif mn in ("INC", "DEC", "ASL", "LSR", "ROL", "ROR"):
            for i in range(an):
                use(S, r["A%d" % i])
                r["A%d" % i] = T
            if mn in ("ROL", "ROR"):
                use(S, r["C"])
            if mn not in ("INC", "DEC"):
                r["C"] = T
            if st.as_ is not None:
                st.as_ = st.as_ - 1 if mn == "INC" else st.as_ + 1 if mn == "DEC" else None
        elif mn in ("INX", "INY", "DEX", "DEY"):
            for i in range(xn):
                use(S, r[mn[2] + str(i)])
                r[mn[2] + str(i)] = T
        elif mn in ("TAX", "TAY"):
            r[mn[2] + "0"], r[mn[2] + "1"] = r["A0"], Z if x else r["A1"]
        elif mn in ("TXA", "TYA"):
            r["A0"] = r[mn[1] + "0"]
            if not m:
                r["A1"] = r[mn[1] + "1"]
            st.as_ = None
        elif mn in ("TXY", "TYX"):
            for i in "01":
                r[mn[2] + i] = r[mn[1] + i]
        elif mn == "XBA":
            r["A0"], r["A1"] = r["A1"], r["A0"]
            st.as_ = None
        elif mn == "PHA":
            st.stk += tuple(r["A%d" % i] for i in reversed(range(an)))
        elif mn in ("PHX", "PHY"):
            st.stk += tuple(r["%s%d" % (mn[2], i)] for i in reversed(range(xn)))
        elif mn == "PLA":
            for i in range(an):
                r["A%d" % i] = self.pop(st, S)
            st.as_ = None
        elif mn in ("PLX", "PLY"):
            for i in range(xn):
                r["%s%d" % (mn[2], i)] = self.pop(st, S)
            if x:
                r[mn[2] + "1"] = Z
        elif mn == "PHP":
            st.stk += (frozenset((("P", r["C"], st.ms, st.xs),)),)
        elif mn == "PLP":
            v = self.pop(st, S)
            fl = [a for a in v if a[0] == "P"]
            if fl and len(fl) == len(v):
                r["C"] = frozenset().union(*(a[1] for a in fl))
                st.ms, st.xs = all(a[2] for a in fl), all(a[3] for a in fl)
            else:
                r["C"], st.ms, st.xs = T, True, True
            return width(nxt)
        elif mn == "PHB":
            st.stk += (r["B"],)
        elif mn == "PLB":
            r["B"] = self.pop(st, S)
        elif mn == "PHD":
            st.stk += (r["D"], r["D"])
        elif mn == "PLD":
            a = self.pop(st, S)
            r["D"] = a | self.pop(st, S)
        elif mn == "PHK":
            st.stk += (T,)
        elif mn == "PEA":
            st.stk += (const(ins.val, 1), const(ins.val, 0))
        elif mn == "PER":
            st.stk += (T, T)
        elif mn == "PEI":
            a0, _ = self.dp(ins)
            st.stk += tuple(st.cell(a0 + i) if a0 is not None and a0 + i < DP_CELLS else T for i in (1, 0))
        elif mn == "TSC":
            r["A0"] = r["A1"] = T
            st.as_ = len(st.stk)
        elif mn == "TSX":
            r["X0"] = r["X1"] = T
        elif mn == "TCS":
            if st.as_ is None:
                S.notes.add("sets the stack at %s" % fa(canon(off)))
                st.stk = (T, T)                      # ringStack: one word below the return address
            elif st.as_ >= len(st.stk):
                st.stk += (T,) * (st.as_ - len(st.stk))
            else:
                st.stk = st.stk[:st.as_]
        elif mn == "TXS":
            S.notes.add("sets the stack at %s" % fa(canon(off)))
            st.stk = ()
        elif mn == "TCD":
            r["D"] = T
        elif mn == "TDC":
            r["A0"] = r["A1"] = T
            st.as_ = None
        elif mn in ("CLC", "SEC", "XCE"):
            r["C"] = T
        elif mn in ("MVN", "MVP"):
            for q in ("A0", "A1", "X0", "X1", "Y0", "Y1"):
                use(S, r[q])
                r[q] = T
            r["B"] = T
            S.notes.add("block move at %s" % fa(canon(off)))
        return [(nxt, st)]

    def dp(self, ins):
        d = self.p.ctx["D"].get(ins.off)
        return (d[1] + ins.val & 0xFFFF, False) if d is not None and d[0] == "const" else (None, False)

    def table(self, off, ins):
        """Targets of a jump through a table; one that several jumps use is in the map only for one of them."""
        tg = self.sites.get(off, ((), False))[0]
        if not tg:
            at = to_off(self.p.run_bank(off) << 16 | ins.val)
            for start, tb in self.p.table_at.items():
                if at is not None and start - 8 <= at < start + 8 and tb.entries and self.p.kind[at] == 0:
                    tg = [t for t in tb.entries if t is not None and self.p.kind[t] == 1]
        return tg

    def need_bank(self, off, val, idx):
        """What an absolute operand asks of DB. The registers lie at $2100-43FF in the banks that show them; in bank 7E there is RAM.
        A small number with an index is a field: then the record says the bank, here the one that the analysis knows for DB."""
        b = self.bank(off)
        if val < 0x2000 and not (idx and val < 0x200 and b in (0x7E, 0x7F)):
            return "low"
        return "io" if 0x2100 <= val < 0x4400 and b not in (0x7E, 0x7F) else b

    def bank(self, off):
        db = self.p.ctx["DB"].get(off)
        return db[1] if db is not None and db[0] == "const" else "?"


def span(cells):
    """[2, 3, 4, 5, 0x12, 0x13] -> the way headers write it: words, `7E:0002-0004`, `7E:0012`."""
    out, i = [], 0
    while i < len(cells):
        j = i
        while j + 1 < len(cells) and cells[j + 1] == cells[j] + 1:
            j += 1
        a, b = cells[i], cells[j]
        out.append((a, b))
        i = j + 1
    return out


def report(f, off):
    s = f.sum[off]
    regs_, carry, cells = s.takes()
    hexes = lambda c: " ".join("%02X-%02X" % ab if ab[0] != ab[1] else "%02X" % ab[0] for ab in span(c)) or "-"
    w = lambda need, out: "%s -> %s" % ("needed" if need else "any", "/".join(str({"same": "same", 0: "16", 1: "8", False: "16", True: "8"}[o]) for o in sorted(out, key=str)))
    ins = f.p.insn[off]
    print("%s %s  (m%d x%d in the map)" % (fa(canon(off)), f.name(off), 8 if ins.m else 16, 8 if ins.x else 16))
    print("   takes     %s%s  cells %s" % ("".join(regs_) or "-", " carry" if carry else "", hexes(cells)))
    print("   clobbers  %s  cells %s%s" % ("".join(r for r in "AXY" if s.lost(r)) or "-", hexes(s.cells()),
                                            "  DB" if s.exit and s.exit.r["B"] != ENTRY["B"] else ""))
    print("   widths    A %s, index %s; DB %s" % (w(s.need_m, s.out_m), w(s.need_x, s.out_x), sorted(map(str, s.need_db)) or "-"))
    other = sorted(a for a in s.writes if a >= 0x7E0060)
    names, seen = [], set()
    for a in other:
        lab = f.p.ram_lookup(a, None)
        n = lab[0].name if lab else "%s" % fa(a)
        if n not in seen:
            seen.add(n), names.append(n)
    print("   writes    %s" % (" ".join(names[:40]) or "-"))
    for n in sorted(s.notes):
        print("   note      %s" % n)
    if s.exit is None:
        print("   never returns")


def main():
    f = Flow()
    if len(sys.argv) < 2:
        print("%d routines in %d rounds" % (len(f.sum), f.rounds))
        return
    byname = {lb.name: to_off(a) for a, lb in f.db.labels.items() if lb.name}
    for a in sys.argv[1:]:
        report(f, byname[a] if a in byname else to_off(parse_addr(a)))


if __name__ == "__main__":
    main()
