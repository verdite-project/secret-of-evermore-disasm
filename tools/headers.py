"""Compares the comments above the routines with what tools/flow.py computes from the code.

    python tools/headers.py                     numbers, and exit status 1 if something is listed
    python tools/headers.py --report [MODULE]   the list as well
    python tools/headers.py NAME|ADDRESS ...    header and computed result of these routines

docs/names.md, "Headers", says what a header has to contain. This looks at every label of kind `routine` and `entry`:

  no header     there is no comment above it
  no contract   nothing says what is clobbered: no "Clobbers ...", "Keeps ..." or "Does not return" in the header, none in that of the table it
                stands in, and no other routine named in "As NAME", "Part of NAME" or "The same". A label that is only jumped to or fallen into
                belongs to the routine it is part of and needs none
  no widths     the widths at the entry matter and neither its own header nor the one with the contract names them
  missing       a register or a cell of 7E:0002-005F that is written and not named; a result after "Out:" is named
  untrue        one that is named as clobbered and comes back as it was, or as kept and does not
"""
import bisect
import collections
import glob
import os
import re
import sys

TOOLS = os.path.dirname(os.path.abspath(__file__))
if os.path.abspath(sys.path[0]) != TOOLS:
    sys.path[0] = TOOLS
import flow                                         # noqa: E402
from snesdis.c816 import canon, fa, parse_addr, to_off      # noqa: E402

ROOT = os.path.dirname(TOOLS)
LO, HI = 0x02, 0x5F
SCRATCH = "the scratch cells 7E:0002-005F"
NEARLY_ALL = 48                                     # so many of the 94 bytes and the whole range is said
NAMED = ("textPtr", "sourcePtr", "vramArg", "levelArg", "xArg", "yArg", "currentObject", "screenX", "screenY")
# These come back although the computation finds no end: a routine that they call takes its return address off the stack, or the end is
# a hook (nmiHook, irqHook). Their headers are compared by hand.
UNSEEN_END = ("Vector_Nmi", "Vector_Irq", "Flight_Run", "Flight_Start", "Script_Fly", "Ring_DebugFlight")
# The registers they take off the stack are those of the interrupted program, saved by the vectors.
GIVE_BACK = ("Nmi_Return", "Irq_Return")


def rows(pattern):
    for f in sorted(glob.glob(os.path.join(ROOT, pattern))):
        with open(f, encoding="utf-8") as h:
            for ln in h:
                yield os.path.basename(os.path.dirname(f)), ln.rstrip("\n")


class Headers:
    def __init__(self, fl=None):
        self.f = fl or flow.Flow()
        self.text = collections.OrderedDict()        # address -> header, its lines joined
        self.module = {}
        for mod, ln in rows("db/modules/*/comments.txt"):
            m = re.match(r"(\S+) head ?(.*)", ln)
            if m:
                a = parse_addr(m[1])
                self.text[a] = (self.text.get(a, "") + " " + m[2]).strip()
        self.labels, self.byname, self.kind = {}, {}, {}
        for mod, ln in rows("db/modules/*/labels.txt"):
            t = ln.split("#")[0].split()
            if len(t) >= 3 and re.match(r"[0-9A-F]{2}:[0-9A-F]{4}$", t[0]):
                a = parse_addr(t[0])
                self.labels[a], self.kind[a], self.module[a] = t[2], t[1], mod
                self.byname[t[2]] = a
        self.order = sorted(self.labels)
        self.cells = {}                              # name -> (first cell, bytes)
        for _, ln in list(rows("db/modules/*/ram.txt")) + list(rows("db/global/ram.txt")):
            t = ln.split("#")[0].split()
            if len(t) >= 3 and re.match(r"7E:00[0-9A-F]{2}$", t[0]):
                n = int(t[1][1:], 16) if t[1][0] == "$" else int(t[1]) if t[1].isdigit() else 2
                self.cells[t[2]] = (int(t[0][3:], 16), n)
        for n in ("sourcePtr", "textPtr"):           # written as two words
            self.cells[n] = (self.cells[n][0], 4)
        self.refs()

    # ---------------------------------------------------------------- who uses what
    def refs(self):
        p = self.f.p
        self.tables = collections.defaultdict(set)   # routine -> tables it stands in
        self.members = collections.defaultdict(set)
        for start, tb in p.table_at.items():
            a = canon(start)
            i = bisect.bisect_right(self.order, a) - 1
            while i >= 0 and self.kind[self.order[i]] in ("routine", "entry", "local"):
                i -= 1
            for e in tb.entries or ():
                if e is not None and p.kind[e] == 1:
                    self.tables[canon(e)].add(self.order[i])
                    self.members[self.order[i]].add(canon(e))
        self.called, self.jumped = set(), set()
        for off in p.insn_offs:
            ins = p.insn[off]
            if ins.tgt is not None:
                (self.called if ins.op in (0x20, 0x22) else self.jumped).add(canon(ins.tgt))
            if ins.op not in (0x60, 0x6B, 0x40, 0x4C, 0x5C, 0x80, 0x82, 0x6C, 0x7C, 0xDC, 0xDB):
                self.jumped.add(canon(off + ins.ln))

    def routines(self):
        return [a for a in self.order if self.kind[a] in ("routine", "entry") and to_off(a) in self.f.sum]

    def deep(self, a):
        """It, or something it calls, takes its return address off the stack: the ends that were seen may not be the ones its caller sees."""
        s = self.f.sum[to_off(a)]
        return s.deep or any("return to the caller of this one" in n for n in s.notes)

    def part(self, a):
        """Only jumped to or fallen into."""
        return a in self.jumped and a not in self.called and a not in self.tables

    # ---------------------------------------------------------------- what a header says
    def clause(self, text):
        """-> (registers, cells, ranges, routines named, words not understood, kept registers) or None"""
        found = re.findall(r"\b[Cc]lobbers? (.*?)(?:\.(?=\s|$)|;|$)", text)
        kept = set()
        for t in re.findall(r"\b[Kk]eeps ([AXY]\b(?:(?:, | and )[AXY]\b)*)", text) + re.findall(r"([AXY](?:(?:, | and )[AXY])*)(?: are| is)? (?:kept|stays?\b|as before|come back|the same)", text):
            kept |= set(re.findall(r"\b[AXY]\b", t))
        if re.search(r"[Dd]oes not return|[Nn]ever returns|[Ss]tops the (?:machine|processor)|[Gg]ives everything back", text):
            return set("AXY"), set(range(LO, HI + 1)), [], [], [], set(), True
        if not found and not kept:
            return None
        regs, rng, refs, rest = set(), [], [], []
        for cl in found:
            for t in re.split(r",\s*|\s+and\s+", re.sub(r"\(.*?\)", "", cl)):
                t = re.sub(r"^(?:also|and|the scratch cells|the high byte of) ", "", t.strip())
                t = re.sub(r" (?:too|also|as well|when .*|in that case)$", "", t)
                r = re.match(r"7E:00([0-9A-F]{2})(?:-(?:7E:)?00([0-9A-F]{2}))?$", t)
                if t in ("A", "X", "Y"):
                    regs.add(t)
                elif r:
                    lo, hi = int(r[1], 16), int(r[2] or r[1], 16)
                    rng.append((lo, hi + (hi % 2 == 0 or not r[2])))
                elif t in ("all", "everything"):
                    regs |= set("AXY")
                    rng.append((LO, HI))
                elif t in self.cells:
                    lo, n = self.cells[t]
                    rng.append((lo, lo + n - 1))
                elif re.match(r"(?:what|as) (\w+)", t):
                    refs.append(re.match(r"(?:what|as) (\w+)", t)[1])
                elif t not in ("nothing", "nothing else", ""):
                    rest.append(t)
        cells = {c for lo, hi in rng for c in range(lo, hi + 1)}
        return regs, cells, rng, refs, rest, kept, False

    def results(self, text):
        """Registers and cells named as a result: they need no other mention."""
        regs, cells = set(), set()
        for t in re.findall(r"\b[Oo]ut:(.*?)(?=\b(?:In|Clobbers):? |$)", text):
            regs |= set(re.findall(r"(?<!bit )\b[AXY]\b(?! and index)", t))
            for n in re.findall(r"\b[a-z]\w+\b", t):
                if n in self.cells:
                    lo, k = self.cells[n]
                    cells |= set(range(lo, lo + k))
            for lo, hi in re.findall(r"7E:00([0-9A-F]{2})(?:-(?:7E:)?00([0-9A-F]{2}))?", t):
                e = int(hi or lo, 16)
                cells |= set(range(int(lo, 16), e + 1 + (e % 2 == 0)))
        return regs, cells

    def holder(self, a, seen=()):
        """-> address of the header with the contract of a, or None"""
        if a in seen:
            return None
        text = self.text.get(a, "")
        if self.clause(text):
            return a
        for t in sorted(self.tables.get(a, ())):
            if t not in seen and self.holder(t, seen + (a,)) is not None:
                return self.holder(t, seen + (a,))
        for n in re.findall(r"\b(?:[Aa]s|like|Part of) (?:in )?([A-Z]\w*)", text):
            if n in self.byname:
                h = self.holder(self.byname[n], seen + (a,))
                if h is not None:
                    return h
        if re.match(r"(?:The same|As above|These|And the|The next)\b", text) or re.search(r"[Tt]he (?:rest|same arguments)|In and out as", text):
            i = bisect.bisect_left(self.order, a) - 1
            while i >= 0 and self.order[i] >> 16 == a >> 16:
                b = self.order[i]
                if self.text.get(b) and b not in seen:
                    return self.holder(b, seen + (a,))
                i -= 1
        return None

    # ---------------------------------------------------------------- the comparison
    def computed(self, a):
        s = self.f.sum[to_off(a)]
        if self.labels[a] in GIVE_BACK:
            return set(), set()
        return {r for r in "AXY" if s.lost(r)}, {c for c in s.cells(LO, HI + 1)}

    def check(self, a):
        """-> list of (kind, detail)"""
        out = []
        text = self.text.get(a, "")
        s = self.f.sum[to_off(a)]
        if not text:
            return [("no header", "")]
        h = self.holder(a)
        both = text + " " + (self.text.get(h, "") if h is not None else "")
        if h is None:
            if self.part(a):
                return out
            out.append(("no contract", ""))
        if (s.need_m or s.need_x) and not re.search(r"\b(?:16|8)-bit|[Aa]ny widths", both):
            out.append(("no widths", ""))
        if h is None:
            return out
        regs, cells = self.computed(a)
        cr, cc, rng, refs, rest, kept, never = self.clause(self.text[h])
        for n in refs:
            if n in self.byname and to_off(self.byname[n]) in self.f.sum:
                r2, c2 = self.computed(self.byname[n])
                cr, cc = cr | r2, cc | c2
        if s.exit is None:
            if not never and self.labels[a] not in UNSEEN_END:
                out.append(("untrue", "it does not return"))
            return out
        rr, rc = self.results(both)
        miss = "".join(sorted(regs - cr - rr)), sorted(cells - cc - rc)
        if any(miss):
            out.append(("missing", ", ".join(self.write(*miss))))
        bad = "".join(sorted((cr - regs) | (kept & regs & (cr if h != a else kept)))) if h == a else ""
        far = []
        if h == a:
            for lo, hi in rng:
                span = {c for c in range(lo, hi + 1) if LO <= c <= HI}
                gap = [c for c in span if not {c, c ^ 1} & cells]
                if span and (not span & cells or len(gap) > 2 and not (lo <= LO and hi >= HI and len(cells) >= NEARLY_ALL)):
                    far += gap
        if bad or far:
            out.append(("untrue", ", ".join(self.write(bad, sorted(set(far))))))
        return out

    def write(self, regs, cells):
        """The way a header says it, as a list of words."""
        cells = set(cells)
        out = sorted(regs)
        if len(cells) >= NEARLY_ALL:
            return out + [SCRATCH]
        named = []
        for n in NAMED:
            lo, k = self.cells[n]
            mine = set(range(lo, lo + k)) & cells
            if len(mine) >= min(k, 3) and lo in mine:
                named.append(n)
                cells -= mine
        rng = []
        for c in sorted(cells):
            if rng and c <= rng[-1][1] + (2 if c % 2 == 0 else 1):      # one byte between two words is not worth a break
                rng[-1][1] = c
            else:
                rng.append([c, c])
        for lo, hi in rng:
            last = hi - 1 if (hi - lo) % 2 else hi                      # the last word
            out.append("7E:%04X" % lo if last == lo else "7E:%04X-%04X" % (lo, last))
        return out + sorted(named, key=lambda n: self.cells[n][0])


KINDS = ("no header", "no contract", "no widths", "missing", "untrue")


def main():
    args = sys.argv[1:]
    h = Headers()
    if args and args[0] != "--report":
        for x in args:
            a = h.byname[x] if x in h.byname else parse_addr(x)
            print("%s %s: %s" % (fa(a), h.labels.get(a), h.text.get(a, "-")))
            t = h.holder(a)
            if t not in (None, a):
                print("  contract of %s: %s" % (h.labels[t], h.text[t]))
            if to_off(a) not in h.f.sum:
                print("  a table: nothing is computed")
                continue
            print("  computed: clobbers " + ", ".join(h.write(*h.computed(a))))
            for k, d in h.check(a):
                print("  %s %s" % (k, d))
            flow.report(h.f, to_off(a))
        return 0
    n = collections.Counter()
    todo = h.routines()
    for a in todo:
        for k, d in h.check(a):
            n[k] += 1
            if args and (len(args) < 2 or h.module[a] == args[1]):
                print("%-12s %-12s %s %s  %s" % (k, h.module[a], fa(a), h.labels[a], d))
    print("%d routines and entries, %d with a header; %s" % (len(todo), sum(a in h.text for a in todo), ", ".join("%s %d" % (k, n[k]) for k in KINDS)))
    return 1 if n else 0


if __name__ == "__main__":
    sys.exit(main())
