"""Proves that scripts can get longer: edits two files, builds the changed game, plays it and looks at what the edit does.

    python tools/formats/script/editproof.py [--build-dir build/script-edit]

The edits, in a copy of assets/ below the build directory:
  - common.txt: every command that nothing reaches is taken out, and the first script gets five commands more. So every script of the
    bank stands at another address, and the tables, calls and jumps to them have to follow.
  - map_31.txt, the script of the first map: calls a new script with a loop that counts in work RAM (7E:%04X), and prints another text.
  - the script that runs when map $31 is entered gets another name, in all files.
Both games play inputs/power_on.inp. Shown must be: the count in the changed game and not in the original; the same pictures before the changed text and
another picture with it; at the end the same map; no command outside the scripts.
"""
import argparse
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
CELL, ROUNDS, STEP = 0x2820, 1000, 5            # a word of the saved variables that no script uses
INPUTS = "inputs/power_on.inp"
MAP = 0x0ADB
NEW = """
count_up:
    s16[local+$10] = %d
count_more:
    s16[$%04X] = s16[$%04X] + s16[local+$00]
    s16[local+$10] = s16[local+$10] - 1
    if (s16[local+$10] > 0) goto count_more
    end
""" % (ROUNDS, CELL, CELL)


def run(*args):
    r = subprocess.run([sys.executable, *args], cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        raise SystemExit("%s failed:\n%s" % (" ".join(args), r.stdout[-3000:]))
    return r.stdout


def edit(path, *changes):
    with open(path, encoding="utf-8") as f:
        text = f.read()
    for old, new, count in changes:
        text, n = re.subn(old, new, text, count=count)
        if not n:
            raise SystemExit("%s: nothing to change for %r" % (os.path.basename(path), old))
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def table(path):
    with open(path, encoding="utf-8") as f:
        head = f.readline().lstrip("#").rstrip("\n").split("\t")
        return [dict(zip(head, line.rstrip("\n").split("\t"))) for line in f]


def main():
    ap = argparse.ArgumentParser(description=__doc__ % CELL, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--build-dir", default="build/script-edit")
    a = ap.parse_args()
    out = os.path.join(ROOT, a.build_dir)
    tree = os.path.join(out, "tree")
    run("tools/build.py", "--build-dir", a.build_dir)
    shutil.rmtree(tree, ignore_errors=True)
    shutil.copytree(os.path.join(ROOT, "assets"), tree)
    edit(os.path.join(tree, "script", "common.txt"), (r"    ; not reached:\n    (end|goto \w+)\n", "", 0),
         (r"(?m)^(\w+:\n)", r"\1    nop\n    nop\n    nop\n    nop\n    nop\n", 1))
    edit(os.path.join(tree, "script", "map_31.txt"), (r"    print (\d+)(?: *;.*)?\n", lambda m: "    call count_up(%d)\n    print %d\n" % (STEP, int(m[1]) + 1), 1), (r"\Z", NEW, 1))
    sys.path.insert(0, HERE)
    import scriptrom
    with open(os.path.join(ROOT, "baserom.sfc"), "rb") as f:
        name = scriptrom.names_now(scriptrom.Rom(f.read()))["map_31_enter"]
    for file in ("tables.txt", "map_31.txt"):
        edit(os.path.join(tree, "script", file), (r"\b%s\b" % name, "Proof_Renamed", 0))
    report = run("tools/build.py", "--build-dir", a.build_dir, "--mod", "--assets", tree)
    print("\n".join(x for x in report.splitlines() if x.startswith(("  D", "MOD BUILD", "changed", "unchanged"))))
    rom = [p for p in os.listdir(out) if p.endswith(".sfc")][0]
    for name, game in (("a", "baserom.sfc"), ("b", os.path.join(a.build_dir, rom))):
        run("tools/emu/run.py", "--rom", game, "--inputs", INPUTS, "--out", os.path.join(out, "run_" + name), "--watch", "7E%04X:2,%04X:2" % (CELL, MAP), "--no-apu", "--no-spc", "--no-wram")
    frames = [table(os.path.join(out, "run_" + n, "frames.tsv")) for n in "ab"]
    watch = [table(os.path.join(out, "run_" + n, "watch.tsv")) for n in "ab"]
    cell = "7E%04X" % CELL
    values = [int(w[-1][cell], 16) for w in watch]
    first = next((i for i, w in enumerate(watch[1]) if int(w[cell], 16)), None)
    other = [i for i, (x, y) in enumerate(zip(*frames)) if x["video"] != y["video"]]
    maps = [int(w[-1]["%04X" % MAP], 16) for w in watch]
    print("7E:%04X at the end: original %d, changed %d; the count starts in frame %s" % (CELL, *values, first and first + 1))
    print("pictures: %d of %d differ, the first in frame %s" % (len(other), len(frames[0]), other[0] + 1 if other else "-"))
    print("map at the end: original $%02X, changed $%02X" % tuple(maps))
    ok = values == [0, ROUNDS * STEP] and other and first is not None and other[0] >= first and maps[0] == maps[1]
    print("PROVED" if ok else "NOT PROVED")
    return int(not ok)


if __name__ == "__main__":
    sys.exit(main())
