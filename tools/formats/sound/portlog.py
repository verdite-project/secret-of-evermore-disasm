"""What the main CPU orders from the sound CPU, and what that then plays, from a run in the emulator without window or sound.

    python tools/formats/sound/portlog.py ROM INPUTS.inp [--frames N] [--state F.mss] [--notes [VOICE]] [--count]

Prints one line for each command of Sound_SendCommand: frame, address behind the call, command, parameter, and for songs and
effects their number and name; for each pack that is sent, its number and the blocks that reached sound memory.
`--notes` adds a line for each key-on of the DSP: voice, sample, pitch register, volumes. `--count` prints only sums.

Addresses are those of the original, also for a moved ROM (shift-map.tsv beside it).
"""
import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, HERE)
sys.path.insert(1, os.path.join(ROOT, "tools"))

import soundnames                # noqa: E402

SOUND_START, SOUND_END = 0xCC8000, 0xCC8658
SEND, SEND_END = 0xCC81FD, 0xCC8236                      # Sound_SendCommand
LOAD_PACK, LOAD_PACK_STOPPED = 0xCC8236, 0xCC8274        # Sound_LoadPack until it takes its values from the stack
WAVE_WRITTEN = 0xFCF4               # waveWritten of the driver: number of the sample in each voice

LUA = """
local out = assert(io.open("%s", "w"))
local frame, dsp, regs = 0, 0, {}
for i = 0, 127 do regs[i] = 0 end
local port = {0, 0, 0, 0}
emu.addMemoryCallback(function(address, value)
  local lo = address & 0xFFFF
  if lo < 0x2140 or lo > 0x2143 or (address & 0x400000) ~= 0 then return end
  port[lo - 0x213F] = value
  if lo ~= 0x2143 then return end
  local s = emu.getState()
  local stack = {}
  for i = 6, 24 do stack[#stack + 1] = string.format("%%02X", emu.read((s["cpu.sp"] + i) & 0xFFFF, emu.memType.snesMemory)) end
  out:write(string.format("C %%d %%06X %%02X %%04X %%s\\n", frame, (s["cpu.k"] << 16) | s["cpu.pc"], value, port[1] | port[2] << 8,
    table.concat(stack)))
end, emu.callbackType.write, 0x000000, 0xBFFFFF)
emu.addMemoryCallback(function(address, value)
  if address == 0xF2 then dsp = value & 0x7F return end
  regs[dsp] = value
  if dsp ~= 0x4C or value == 0 then return end
  for v = 0, 7 do
    if value & (1 << v) ~= 0 then
      local r = v * 16
      out:write(string.format("K %%d %%d %%04X %%02X %%02X %%02X\\n", frame, v, regs[r + 2] | regs[r + 3] << 8,
        emu.read(%d + v, emu.memType.spcMemory), regs[r], regs[r + 1]))
    end
  end
end, emu.callbackType.write, 0xF2, 0xF3, emu.cpuType.spc, emu.memType.spcMemory)
emu.addEventCallback(function() frame = frame + 1 end, emu.eventType.endFrame)
emu.addEventCallback(function() out:close() end, emu.eventType.scriptEnded)
"""


def record(rom, inputs, frames, state, log, home):
    """Plays the ROM and writes the log."""
    from snesdis.emu import inputs as inp
    from snesdis.emu import mesen
    src = inp.InputSource.from_file(inputs) if inputs else None

    def pad():
        return inp.mask_to_names((src.next(None)[0] if src else 0) or 0)
    if os.path.isfile(log):
        os.remove(log)               # a script that does not start must not leave the log of the last run
    m = mesen.Mesen(home)
    m.load(os.path.abspath(rom), state=os.path.abspath(state) if state else None)
    m.load_script("ports", LUA % (log.replace("\\", "/"), WAVE_WRITTEN))

    def on_frame(m_, _f):
        m_.set_input(pad())
        return False
    m.set_input(pad())
    m.run(on_frame, frames or src.total_frames(), timeout=2400)
    m.close()


def original_address(rom):
    """Function: address of an instruction in this ROM -> its address in the original."""
    path = os.path.join(os.path.dirname(os.path.abspath(rom)), "shift-map.tsv")
    if not os.path.isfile(path):
        return lambda pc: pc
    pieces = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            if not line.startswith("#") and line.strip():
                a, b, new = line.split()[:3]
                a, b, new = (int(x.replace(":", ""), 16) & 0x3FFFFF for x in (a, b, new))
                pieces.append((new, b - a, a))

    def back(pc):
        for new, n, old in pieces:
            if new <= pc & 0x3FFFFF < new + n:
                return pc & 0xC00000 | (pc & 0x3FFFFF) - new + old
        return pc
    return back


def commands():
    """{number: name} from the constants of the database, the one place that has them."""
    out = {}
    with open(os.path.join(ROOT, "db", "modules", "sound", "consts.txt"), encoding="utf-8") as f:
        for line in f:
            t = line.split()
            if len(t) == 3 and t[2] == "SoundCommand":
                out[int(t[1][1:], 16)] = t[0]
    return out


def caller(stack, original):
    """Address behind the call that led here from outside of the module. The stack holds return addresses only, but Sound_LoadPack
    has four bytes of its own there when it stops the driver."""
    i, first = 0, True
    while True:
        pc = original("%02X%02X%02X" % (stack[i + 2], stack[i + 1], stack[i]))
        if not SOUND_START <= pc | 0xC00000 < SOUND_END or i + 6 > len(stack):
            return pc
        i += 7 if first and LOAD_PACK <= pc | 0xC00000 < LOAD_PACK_STOPPED else 3
        first = False


def events(path, back):
    """The log -> [(frame, "command", caller, number, parameter) or (frame, "note", voice, pitch, sample, left, right)]."""
    known = {}

    def original(text):
        if text not in known:
            known[text] = back(int(text, 16))
        return known[text]
    with open(path, encoding="utf-8") as f:
        for line in f:
            t = line.split()
            if t[0] == "K":
                yield (int(t[1]), "note", int(t[2])) + tuple(int(x, 16) for x in t[3:])
            elif SEND <= original(t[2]) | 0xC00000 < SEND_END:
                yield int(t[1]), "command", caller(bytes.fromhex(t[5]), original), int(t[3], 16), int(t[4], 16)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("rom")
    ap.add_argument("inputs", nargs="?")
    ap.add_argument("--frames", type=int)
    ap.add_argument("--state", metavar="F.mss", help="start from this save state")
    ap.add_argument("--notes", nargs="?", const="all", metavar="VOICE")
    ap.add_argument("--count", action="store_true")
    ap.add_argument("--out", default=os.path.join(ROOT, "build", "emu", "portlog"))
    a = ap.parse_args()
    if not a.inputs and not a.frames:
        ap.error("give an input script or --frames")
    os.makedirs(a.out, exist_ok=True)
    log = os.path.join(a.out, "ports.txt")
    record(a.rom, a.inputs, a.frames, a.state, log, os.path.join(a.out, "home"))
    names, songs = commands(), soundnames.songs()
    count = {}
    for e in events(log, original_address(a.rom)):
        if e[1] == "note":
            frame, _, voice, pitch, sample, left, right = e
            count["notes"] = count.get("notes", 0) + 1
            if not a.count and a.notes in ("all", str(voice)):
                print("%6d          voice %d  sample %d  pitch $%04X  volume $%02X $%02X" % (frame, voice, sample, pitch, left, right))
            continue
        frame, _, pc, number, parameter = e
        what = names.get(number, "$%02X" % number)
        what += " %d" % parameter if number in (0x04, 0x06, 0x08, 0x26) else " $%04X" % parameter
        if number == 0x06:
            what += "  " + songs.get(parameter, "")
        key = what if number in (0x04, 0x06) else names.get(number, "other")
        count[key] = count.get(key, 0) + 1
        if not a.count:
            print("%6d  %02X:%04X  %s" % (frame, pc >> 16, pc & 0xFFFF, what.rstrip()))
    if a.count:
        for k, v in sorted(count.items()):
            print("%6d  %s" % (v, k.rstrip()))


if __name__ == "__main__":
    main()
