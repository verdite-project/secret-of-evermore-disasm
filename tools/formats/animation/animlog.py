"""Which animation commands the game runs, and whether the codec knows each of them.

    python tools/formats/animation/animlog.py --inputs inputs/power_on.inp [--rom baserom.sfc] [--frames N]

The interpreter (D0:80D2) calls the handler of a command at two places. The emulator notes the address of the command there; each must be the
start of a command in the files. Exit status 1 when one is not. --rom takes a moved ROM with its shift map beside it.
"""
import argparse
import collections
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
sys.path[:0] = [HERE, os.path.join(ROOT, "tools"), os.path.join(HERE, "..", "script")]

import animfiles as A         # noqa: E402
from runlog import Moved      # noqa: E402

CALLS = (0xD080EC, 0xD080FC)
SOUNDS = (0x2E, 0x2F, 0x3F, 0x40)       # with bit $20 of field $14 these do nothing and leave their parameters: the interpreter runs them as commands
LUA = """
local out, seen = assert(io.open(%r, "w")), {}
local function note()
  local function at(a) return emu.read(a, emu.memType.snesWorkRam) end
  local a = at(0x5F) * 65536 + at(0x5E) * 256 + at(0x5D)
  seen[a] = (seen[a] or 0) + 1
end
for _, a in ipairs({%s}) do emu.addMemoryCallback(note, emu.callbackType.exec, a, a, emu.cpuType.snes) end
emu.addEventCallback(function() for a, n in pairs(seen) do out:write(string.format("%%06X %%d\\n", a, n)) end out:close() end, emu.eventType.scriptEnded)
"""


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rom", default=os.path.join(ROOT, "baserom.sfc"))
    ap.add_argument("--inputs", required=True)
    ap.add_argument("--frames", type=int, default=0)
    ap.add_argument("--out", default=os.path.join(ROOT, "build", "emu", "animlog"))
    a = ap.parse_args()
    from snesdis.emu import inputs as inp
    from snesdis.emu import mesen
    os.makedirs(a.out, exist_ok=True)
    source, moved = inp.InputSource.from_file(a.inputs), Moved(a.rom)
    log = os.path.join(a.out, "commands.txt").replace("\\", "/")
    m = mesen.Mesen(os.path.join(a.out, "home"))
    m.load(os.path.abspath(a.rom))
    sid = m.load_script("animlog", LUA % (log, ", ".join("0x%06X" % (0x800000 | moved.now(c) & 0x3FFFFF) for c in CALLS)))
    ctx = type("Ctx", (), {})()
    ctx.m, ctx.frame, ctx.rom = m, 0, a.rom

    def feed(frame):
        ctx.frame = frame
        m.set_input(inp.mask_to_names(source.next(ctx)[0] or 0))
    feed(0)
    try:
        m.run(lambda _m, frame: feed(frame), a.frames or source.total_frames(), timeout=600)
        m.remove_script(sid)
    finally:
        m.close()
    with open(os.path.join(ROOT, "baserom.sfc"), "rb") as f:
        known = A.Walk(f.read()).commands
    count, strange, quiet = collections.Counter(), [], 0
    for line in open(log, encoding="utf-8"):
        at, n = line.split()
        # the pointer stands behind the number of the command
        at = moved.original(int(at, 16) - 1)
        if at in known:
            count[at] += int(n)
        elif at is not None and any(at - k in known and known[at - k].number in SOUNDS and at < known[at - k].next for k in (1, 2)):
            quiet += int(n)
        else:
            strange.append(at)
    numbers = {known[at].number for at in count}
    print("%s: %d commands run, %d different places of %d, %d different numbers; parameters of sounds run as commands: %d; not in the files: %d" % (
        os.path.basename(a.inputs), sum(count.values()), len(count), len(known), len(numbers), quiet, len(strange)))
    for at in strange[:20]:
        print("  " + ("somewhere" if at is None else A.far(at)))
    return int(bool(strange))


if __name__ == "__main__":
    sys.exit(main())
