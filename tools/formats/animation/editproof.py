"""Proves that animation scripts can get longer: gives every script one command more, plays the changed game and looks at what it does.

    python tools/formats/animation/editproof.py [--build-dir build/animation-edit]

The command writes a number into a cell of work RAM (7E:%04X), so it shows when an animation starts and changes nothing else. The three files
get longer by 6 bytes for each script; they move to banks behind the end of the ROM, because their own banks are full. Shown must be: the number in the
changed game and not in the original, and the same picture in every frame of inputs/power_on.inp.
"""
import argparse
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
CELL, NUMBER = 0x2820, 0x1234                   # a word of the saved variables that no script uses
INPUTS = "inputs/power_on.inp"
FILES = (("bank_C7", "F0"), ("bank_C8", "F1"), ("bank_C9", "F2"))


def run(*args):
    r = subprocess.run([sys.executable, *args], cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        raise SystemExit("%s failed:\n%s" % (" ".join(args), r.stdout[-3000:]))
    return r.stdout


def table(path):
    with open(path, encoding="utf-8") as f:
        head = f.readline().lstrip("#").rstrip("\n").split("\t")
        return [dict(zip(head, line.rstrip("\n").split("\t"))) for line in f]


def main():
    ap = argparse.ArgumentParser(description=__doc__ % CELL, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--build-dir", default="build/animation-edit")
    a = ap.parse_args()
    out = os.path.join(ROOT, a.build_dir)
    tree = os.path.join(out, "tree")
    run("tools/build.py", "--build-dir", a.build_dir)
    shutil.rmtree(tree, ignore_errors=True)
    shutil.copytree(os.path.join(ROOT, "assets"), tree)
    count, move = 0, []
    for name, bank in FILES:
        path = os.path.join(tree, "animation", name + ".txt")
        with open(path, encoding="utf-8") as f:
            text, n = re.subn(r"(?m)^(anim_\d+:.*\n)", r"\1    set_ram $7E%04X, $%04X\n" % (CELL, NUMBER), f.read())
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        count += n
        move += ["--move", "animation/data/%s.s=%s" % (name.lower(), bank)]
    print("%d scripts have one command of 6 bytes more" % count)
    run("tools/build.py", "--build-dir", a.build_dir, "--mod", "--assets", tree, "--expand", "0x400000", *move)
    rom = [p for p in os.listdir(out) if p.endswith(".sfc")][0]
    for name, game in (("a", "baserom.sfc"), ("b", os.path.join(a.build_dir, rom))):
        run("tools/emu/run.py", "--rom", game, "--inputs", INPUTS, "--out", os.path.join(out, "run_" + name), "--watch", "7E%04X:2" % CELL, "--no-apu", "--no-spc", "--no-wram")
    frames = [table(os.path.join(out, "run_" + n, "frames.tsv")) for n in "ab"]
    watch = [table(os.path.join(out, "run_" + n, "watch.tsv")) for n in "ab"]
    cell = "7E%04X" % CELL
    seen = [sum(int(w[cell], 16) == NUMBER for w in rows) for rows in watch]
    other = sum(x["video"] != y["video"] for x, y in zip(*frames))
    print("7E:%04X is $%04X in %d frames of the original and in %d of the changed game" % (CELL, NUMBER, *seen))
    print("pictures: %d of %d differ" % (other, len(frames[0])))
    ok = not seen[0] and seen[1] and not other and len(frames[0]) == len(frames[1])
    print("PROVED" if ok else "NOT PROVED")
    return int(not ok)


if __name__ == "__main__":
    sys.exit(main())
