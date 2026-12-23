"""Which commands of the effect scripts the game runs, and whether the codec knows each of them.

    python tools/formats/effects/effectlog.py [--jobs tools/emu/joblists/spells.jsonl] [--rom baserom.sfc] [--assets assets]

Plays jobs in the emulator (docs/emulator.md of the toolkit), by default those that cast each formula. Whenever Effect_RunCommand runs, the script
address of each of the 16 slots in use is noted; it must be the start of a command in the files. Exit status 1 when one is not. --rom takes a changed
or moved ROM in its build directory; --assets then names its files. Needs the emulator plug-in of the game and a start state:
python tools/emu/mkstate.py --rom baserom.sfc --states build/emu/states
"""
import argparse
import collections
import json
import os
import re
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
sys.path[:0] = [HERE, os.path.join(ROOT, "tools"), os.path.join(HERE, "..", "script")]

import effectfiles as E       # noqa: E402
from runlog import Moved      # noqa: E402

RUN_COMMAND, WORKERS = 0xD19750, 3
SLOTS = [0x3364 + 0x40 * i for i in range(8)] + [0x3564 + 0x76 * i for i in range(8)]
LUA = """
local out, seen, slots = assert(io.open(%r, "w")), {}, {%s}
local function note()
  for _, s in ipairs(slots) do
    local a = emu.read(s + 0x15, emu.memType.snesWorkRam) * 256 + emu.read(s + 0x14, emu.memType.snesWorkRam)
    if a > 0 then seen[a] = (seen[a] or 0) + 1 end
  end
end
emu.addMemoryCallback(note, emu.callbackType.exec, 0x%06X, 0x%06X, emu.cpuType.snes)
emu.addEventCallback(function() for a, n in pairs(seen) do out:write(string.format("%%04X %%d\\n", a, n)) end out:close() end, emu.eventType.scriptEnded)
"""


def find(rom):
    """(address of Effect_RunCommand, of the scripts) in a moved ROM (shift map beside it) or a changed one."""
    if os.path.isfile(os.path.join(os.path.dirname(os.path.abspath(rom)), "shift-map.tsv")):
        return tuple(map(Moved(rom).now, (RUN_COMMAND, E.FIRST)))
    with open(rom, "rb") as f:
        image = f.read()
    code = list(re.finditer(rb"\xBF\x00\x00\x91\xAA\xFC(..)\x6B", image[0x110000:0x120000], re.S))      # lda f:$910000,x; tax; jsr (EffectHandlers,x); rtl
    if len(code) != 1:
        raise SystemExit("%s: Effect_RunCommand is not there" % rom)
    return 0xD10000 + code[0].start(), 0xD10000 + int.from_bytes(code[0][1], "little") + 2 * (E.COUNT + E.START_COUNT)


class Log:
    """Begins after the ROM is loaded; end(), and read(path) when the emulator is closed."""

    def __init__(self, m, rom, path):
        self.m, self.path = m, path.replace("\\", "/")
        at = find(rom)[0] & 0x3FFFFF | 0x800000
        self.id = m.load_script("effectlog", LUA % (self.path, ", ".join(map(str, SLOTS)), at, at))

    def end(self):
        self.m.remove_script(self.id)


def read(path):
    """{address in the bank of the scripts: how often}"""
    with open(path, encoding="utf-8") as f:
        return collections.Counter({int(a, 16): int(n) for a, n in map(str.split, f)})


def play(rom, job, out):
    from snesdis.emu import jobs, mesen
    os.makedirs(out, exist_ok=True)
    m = mesen.Mesen(os.path.join(out, "home"))
    try:
        m.load(os.path.abspath(rom))
        log = Log(m, rom, os.path.join(out, "commands.txt"))
        jobs.run_job(m, job)
        log.end()
    finally:
        m.close()


def places(data, first):
    """{address in the bank: number of the command} of all commands of a file."""
    image, out, p = bytearray(0x120000), {}, 0
    image[0x118000:0x118000 + len(data)] = data
    while p < len(data):
        c = E.decode(image, 0xD18000 + p)
        out[first + p] = c.number
        p = c.next - 0xD18000
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rom", default=os.path.join(ROOT, "baserom.sfc"))
    ap.add_argument("--assets", default=os.environ.get("EVERMORE_ASSETS") or os.path.join(ROOT, "assets"))
    ap.add_argument("--jobs", default=os.path.join(ROOT, "tools", "emu", "joblists", "spells.jsonl"))
    ap.add_argument("--only", help="names of jobs, commas between them")
    ap.add_argument("--play", help=argparse.SUPPRESS)
    ap.add_argument("--out", default=os.path.join(ROOT, "build", "emu", "effectlog"))
    a = ap.parse_args()
    script = E.Script.read(os.path.join(a.assets, "effects"))
    first = find(a.rom)[1] & 0xFFFF
    known = places(script.data, first)
    todo = [j for j in map(json.loads, open(a.jobs, encoding="utf-8")) if not a.only or j["id"] in a.only.split(",")]
    if a.play:
        play(a.rom, todo[0], os.path.join(a.out, a.play))
        return 0

    def one(numbered):                          # one emulator in a process: a second job in the same one leaves the log empty
        k, j = numbered
        name = "worker%d" % (k % WORKERS)
        with locks[k % WORKERS]:
            subprocess.run([sys.executable, os.path.abspath(__file__), "--rom", a.rom, "--assets", a.assets, "--jobs", a.jobs, "--only", j["id"], "--out", a.out, "--play", name], check=True)
            return read(os.path.join(a.out, name, "commands.txt"))
    locks = [threading.Lock() for _i in range(WORKERS)]
    with ThreadPoolExecutor(WORKERS) as pool:
        count = sum(pool.map(one, enumerate(todo)), collections.Counter())
    strange = sorted(set(count) - set(known))
    run = sorted((at, n) for n, at in script.places.items() if n.startswith("effect_"))
    seen = {next(n for s, n in reversed(run) if s <= at - first) for at in count if at in known}
    numbers = {known[at] for at in count if at in known}
    print("%d jobs: %d commands run, %d different places of %d, %d different numbers of %d, in %d of %d scripts; not in the files: %d" % (
        len(todo), sum(count.values()), len(count), len(known), len(numbers), E.COUNT, len(seen), E.START_COUNT, len(strange)))
    print("numbers not seen: " + ", ".join("%d %s" % (n, s.name) for n, s in E.SPECS.items() if n not in numbers))
    print("scripts not seen: " + (", ".join(sorted((n for _s, n in run if n not in seen), key=lambda n: int(n[7:]))) or "none"))
    for at in strange[:20]:
        print("  D1:%04X" % at)
    return int(bool(strange))


if __name__ == "__main__":
    sys.exit(main())
