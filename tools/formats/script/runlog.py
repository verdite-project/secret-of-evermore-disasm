"""Which script commands the game runs, in order; the same for a moved ROM, and a comparison.

    python tools/formats/script/runlog.py --inputs inputs/power_on.inp [--rom baserom.sfc] [--b build/x-rot/evermore.sfc] [--out DIR] [--scripts]

The interpreter fetches each command at one place (Script_Continue). The emulator notes the script pointer and the script record there. With --b a moved ROM plays the
same input; its pointers are taken back to the original's with the shift map beside it. Exit status 1 when a script record
runs other commands, or the same in another order. The frame in which a command runs may differ: moved code takes some cycles more or less.
--scripts lists the scripts that ran and how often. Two emulators run side by side.
"""
import argparse
import bisect
import collections
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
sys.path[:0] = [HERE, os.path.join(ROOT, "tools")]

import scriptrom as S          # noqa: E402

FETCH = 0xCCD0A6               # Script_Continue: lda [scriptPointer] of the next command
LUA = """
local out = assert(io.open(%r, "w"))
local frame = 0
emu.addMemoryCallback(function()
  local function at(a) return emu.read(a, emu.memType.snesWorkRam) end
  out:write(string.format("%%d %%02X%%02X%%02X %%02X%%02X\\n", frame + 1, at(0x84), at(0x83), at(0x82), at(0x7F), at(0x7E)))
end, emu.callbackType.exec, 0x%06X, 0x%06X, emu.cpuType.snes)
emu.addEventCallback(function() frame = frame + 1 end, emu.eventType.endFrame)
emu.addEventCallback(function() out:close() end, emu.eventType.scriptEnded)
"""


class Moved:
    """Addresses of a ROM and of the original."""

    def __init__(self, rom):
        path = os.path.join(os.path.dirname(os.path.abspath(rom)), "shift-map.tsv")
        self.rows = []
        if os.path.isfile(path):
            for line in open(path, encoding="utf-8"):
                if not line.startswith("#"):
                    a, b, new = line.split()[:3]
                    a, b = int(a.replace(":", ""), 16), int(b.replace(":", ""), 16)
                    self.rows.append((a, b, int(new, 16) & 0x3FFFFF | 0xC00000))
        self.back = sorted((new, new + b - a, a) for a, b, new in self.rows)

    def now(self, a):
        return next((new + a - s for s, e, new in self.rows if s <= a < e), a)

    def original(self, a):
        a = a & 0x3FFFFF | 0xC00000
        if not self.back:
            return a
        i = bisect.bisect_right(self.back, (a, 1 << 32, 0)) - 1
        s, e, old = self.back[i]
        return old + a - s if i >= 0 and a < e else None


def record(rom, inputs, out, frames):
    """Play and write out/commands.txt; run in a process of its own."""
    from snesdis.emu import inputs as inp
    from snesdis.emu import mesen
    os.makedirs(out, exist_ok=True)
    source = inp.InputSource.from_file(inputs)
    m = mesen.Mesen(os.path.join(out, "home"))
    m.load(os.path.abspath(rom))
    a = 0x800000 | Moved(rom).now(FETCH) & 0x3FFFFF
    log = os.path.join(out, "commands.txt").replace("\\", "/")
    sid = m.load_script("runlog", LUA % (log, a, a))
    ctx = type("Ctx", (), {})()
    ctx.m, ctx.frame, ctx.rom = m, 0, rom

    def feed(frame):
        ctx.frame = frame
        m.set_input(inp.mask_to_names(source.next(ctx)[0] or 0))
    feed(0)
    try:
        m.run(lambda _m, frame: feed(frame), frames or source.total_frames(), timeout=600)
        m.remove_script(sid)
    finally:
        m.close()


def load(rom, out):
    moved, rows = Moved(rom), []
    for line in open(os.path.join(out, "commands.txt"), encoding="utf-8"):
        frame, a, script = line.split()
        a = moved.original(int(a, 16))
        rows.append((int(frame), None if a is None else S.linear(a), script))
    return rows


def fold(run, longest=64):
    """Drop the last round of a loop when it is the same as the round before: how often a script goes round while it waits depends on time."""
    for n in range(1, min(longest, len(run) // 2) + 1):
        if run[-1][0] == run[-1 - n][0] and all(run[-i][0] == run[-i - n][0] for i in range(1, n + 1)):
            del run[-n:]
            return


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rom", default=os.path.join(ROOT, "baserom.sfc"))
    ap.add_argument("--b")
    ap.add_argument("--inputs", required=True)
    ap.add_argument("--frames", type=int, default=0)
    ap.add_argument("--out", default=os.path.join(ROOT, "build", "emu", "runlog"))
    ap.add_argument("--scripts", action="store_true")
    ap.add_argument("--record", action="store_true", help=argparse.SUPPRESS)
    a = ap.parse_args()
    if a.record:
        record(a.rom, a.inputs, a.out, a.frames)
        return 0
    base = os.path.join(a.out, os.path.splitext(os.path.basename(a.inputs))[0])
    jobs = [(a.rom, base + "_a")] + ([(a.b, base + "_b")] if a.b else [])
    runs = [subprocess.Popen([sys.executable, os.path.abspath(__file__), "--record", "--rom", rom, "--inputs", a.inputs, "--frames", str(a.frames), "--out", out])
            for rom, out in jobs]
    if any([p.wait() for p in runs]):
        raise SystemExit("a run failed")
    rows = [load(rom, out) for rom, out in jobs]
    r = S.Rom(open(os.path.join(ROOT, "baserom.sfc"), "rb").read())
    w = S.walk(r)
    seen = {v for _f, v, _s in rows[0]}
    starts = {}
    for v, n in S.entries(r):
        starts.setdefault(v, n)
    print("%s: %d commands run, %d different ones of %d; %d scripts of the tables of %d; outside the known scripts: %d" % (
        os.path.basename(a.inputs), len(rows[0]), len(seen), len(w.commands), len(seen & set(starts)), len(starts), len(seen - set(w.commands))))
    if a.scripts:
        count = collections.Counter(v for _f, v, _s in rows[0] if v in starts)
        for v, n in sorted(count.items()):
            print("  %-20s %5d  first in frame %d" % (starts[v], n, next(f for f, x, _s in rows[0] if x == v)))
    if not a.b:
        return 0
    x, y = rows
    n = next((i for i, (p, q) in enumerate(zip(x, y)) if p[1] != q[1]), min(len(x), len(y)))
    if n == len(x) == len(y):
        print("the same commands in the same order; %d of them in another frame" % sum(p[0] != q[0] for p, q in zip(x, y)))
        return 0
    lists = [collections.defaultdict(list) for _r in rows]
    for per, r_ in zip(lists, rows):
        for f, v, s in r_:
            per[s].append((v, f))
            fold(per[s])
    bad = []
    for s in sorted(set(lists[0]) | set(lists[1])):
        p, q = lists[0][s], lists[1][s]
        i = next((i for i, (g, h) in enumerate(zip(p, q)) if g[0] != h[0]), min(len(p), len(q)))
        if i < max(len(p), len(q)):
            bad.append((min(g[i][1] if i < len(g) else 1 << 30 for g in (p, q)), s, ["$%05X in frame %d" % g[i] if i < len(g) else "the end" for g in (p, q)]))
    print("the first %d commands in the same order; %d of them in another frame" % (n, sum(p[0] != q[0] for p, q in zip(x[:n], y[:n]))))
    for _f, s, (g, h) in sorted(bad):
        print("DIFFERENT in script record $%s: %s, and %s" % (s, g, h))
    if not bad:
        print("behind them scripts that run side by side take turns in another order; each does the same commands as in the original,\n"
              "but for the number of rounds in loops")
    return int(bool(bad))


if __name__ == "__main__":
    sys.exit(main())
