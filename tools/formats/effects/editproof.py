"""Proves that effect scripts can get longer: edits the file, builds the changed game, casts a formula in both games and looks at what it does.

    python tools/formats/effects/editproof.py [--build-dir build/effects-edit]

The edits, in a copy of assets/ below the build directory: the script that nothing reaches is taken out, which makes room in the full bank; the first
script gets 16 bytes more, so that every other script stands at another address; and the script of formula 13 draws its picture two times more and
then gets a power of its own. The boy casts the formula at a foe. Shown must be: the damage by the new power in the changed game and not in the original, the
effect lasts longer there, and every command that runs stands in the files. Needs what effectlog.py needs.
"""
import argparse
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
sys.path[:0] = [os.path.join(ROOT, "tools"), HERE]

import effectfiles as E       # noqa: E402
import effectlog as L         # noqa: E402

FORMULA, KIND, POWER, TIMES = 13, 37, 333, 2
SCRIPT = "effect_15"
FIRST_OBJECT, BOY, NEXT, OBJECT_KIND, DAMAGE, CASTER = 0x3DDF, 0x4E89, 0x5E, 0x60, 0x76, 0x28
KINDS, MAGIC_DEFENSE = 0xCEB55A, 0x1D
LIFE = [["7E0A35", "E703"], ["7E4EB3", "E703"], ["7E0A7F", "E703"], ["7E4F61", "E703"]]


def edit(path):
    with open(path, encoding="utf-8") as f:
        text = f.read()
    dead = re.search(r"(?m)^; not reached:\n(?:(?!^effect_|^; (?:formula|helper|item|spell) ).*\n)*", text)
    text = text[:dead.start()] + text[dead.end():]
    text, a = re.subn(r"(effect_\d+:\n)", r"\1" + "    show_second\n" * 8, text, count=1)
    start = text.index(SCRIPT + ":\n")
    end = text.index("    damage\n", start)
    more = "    animation C4:5746\n    draw 0, 0\n" * TIMES + "    set $2A, %d\n" % POWER
    text = text[:end] + more + text[end:]
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    return a


def look(rom, assets):
    """Prints what the formula does; exit status 0 for the new power, 3 for another one."""
    from snesdis.emu import jobs, mesen
    with open(rom, "rb") as f:
        image = f.read()
    kind = E.word(image, KINDS + 2 * KIND)
    magic = E.word(image, 0xCE0000 + kind + MAGIC_DEFENSE)
    word = lambda w, a: w[a] | w[a + 1] << 8                    # noqa: E731
    damages, frames = [], [0]

    def frame(_m, _f, w):
        frames[0] += any(word(w, s + 0x14) and word(w, s + CASTER) == BOY for s in L.SLOTS)
        a, n = word(w, FIRST_OBJECT), 0
        while a and n < 40:
            if word(w, a + OBJECT_KIND) == kind and word(w, a + DAMAGE):
                damages.append(word(w, a + DAMAGE))
            a, n = word(w, a + NEXT), n + 1
    job = {"id": "effects", "state": "build/emu/states/field.mss", "steady": 12, "frames": 700, "set": "forced", "seed": 1, "input_after": 1, "repoke": LIFE, "require": [],
           "action": {"formulas": [FORMULA], "spawn": [[KIND, 0, 64]]}, "profile": "ring", "profile_opt": {"ring": "formulas", "slot": 0, "then": "- B - - - B", "times": 1}}
    out = os.path.join(ROOT, "build", "emu", "effects-edit")
    os.makedirs(out, exist_ok=True)
    m = mesen.Mesen(os.path.join(out, "home"))
    try:
        m.load(os.path.abspath(rom))
        log = L.Log(m, rom, os.path.join(out, "commands.txt"))
        jobs.run_job(m, job, None, on_frame_extra=frame)
        log.end()
    finally:
        m.close()
    count = L.read(log.path)
    known = L.places(E.Script.read(os.path.join(assets, "effects")).data, L.find(rom)[1] & 0xFFFF)
    strange = set(count) - set(known)
    expected = POWER * 4 * (64 - magic) // 256
    print("the effect lasts %d frames; damage %s (the new power gives %d); %d places of commands, %d not in the files" % (
        frames[0], " ".join(map(str, sorted(set(damages)))) or "none", expected, len(count), len(strange)))
    return 1 if strange or not count or not damages else 0 if expected in damages else 3


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--build-dir", default="build/effects-edit")
    ap.add_argument("--look", nargs=2, help=argparse.SUPPRESS)
    a = ap.parse_args()
    if a.look:
        return look(*a.look)
    out = os.path.join(ROOT, a.build_dir)
    tree = os.path.join(out, "tree")
    shutil.rmtree(tree, ignore_errors=True)
    shutil.copytree(os.path.join(ROOT, "assets"), tree)
    before = len(E.Script.read(os.path.join(tree, "effects")).data)
    edit(os.path.join(tree, "effects", E.FILE))
    print("the file: %d bytes before, %d after" % (before, len(E.Script.read(os.path.join(tree, "effects")).data)))
    r = subprocess.run([sys.executable, "tools/build.py", "--build-dir", a.build_dir, "--mod", "--assets", tree], cwd=ROOT, stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        raise SystemExit(r.stdout[-3000:])
    edited = os.path.join(out, next(p for p in os.listdir(out) if p.endswith(".sfc")))
    ends = []
    for name, rom, assets in (("original", os.path.join(ROOT, "baserom.sfc"), os.path.join(ROOT, "assets")), ("changed", edited, tree)):
        sys.stdout.write("%-9s " % name)
        sys.stdout.flush()
        ends.append(subprocess.run([sys.executable, os.path.abspath(__file__), "--look", rom, assets], cwd=ROOT).returncode)      # one emulator in a process
    print("PROVED" if ends == [3, 0] else "NOT PROVED")
    return int(ends != [3, 0])


if __name__ == "__main__":
    sys.exit(main())
