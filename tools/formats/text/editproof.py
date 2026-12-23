"""Proves that texts can get longer: changes four of them, plays the changed game and looks at what it shows.

    python tools/formats/text/editproof.py [--build-dir build/text-edit]

Text 0 gets 900 letters more, so nearly every other text lies elsewhere and all are put close together; no other text may look different by that.
Text 424, shown at frame 3960 of inputs/power_on.inp, gets some words more. The explanation of the name entry gets longer too; it stands between two
routines in a full bank, so the heading in front of it gives up a word, and the explanation moves. Shown must be: the new text 424 in textBuffer; other
pictures only while one of the changed texts stands on the screen. The longer text 424 takes some frames more to draw; from there on the pictures are the same ones that much later. The pictures at frames 1320 and 3960 are left in <build-dir>/run_b/shots to be looked at.
"""
import argparse
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, HERE)
import textcode as C          # noqa: E402

INPUTS, FRAMES = "inputs/power_on.inp", 4300
BUFFER = 0x1D81E                                 # 7F:D81E, offset in work RAM
NEW = " {bold}{boy} can read more.{thin}"
# file, entry, the end of its first line that is replaced (a pattern), and by what
EDITS = (("texts_0000", "text 0", "", "x" * 900), ("texts_0250", "text 424", "", NEW),
         ("code", "code CD:824F", r"\w+ (\w+)", r"\2"), ("code", "code CD:8264", r"\w+\.", "go on."))
ON_SCREEN = ((880, 1650), (3860, 4070))          # frames of the name entry and of text 424


def run(*args):
    r = subprocess.run([sys.executable, *args], cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        raise SystemExit("%s failed:\n%s" % (" ".join(args), r.stdout[-3000:]))
    return r.stdout


def pictures(path):
    with open(path, encoding="utf-8") as f:
        head = f.readline().lstrip("#").rstrip("\n").split("\t")
        at = head.index("video")
        return [line.rstrip("\n").split("\t")[at] for line in f]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--build-dir", default="build/text-edit")
    a = ap.parse_args()
    out = os.path.join(ROOT, a.build_dir)
    tree = os.path.join(out, "tree")
    run("tools/build.py", "--build-dir", a.build_dir)
    shutil.rmtree(tree, ignore_errors=True)
    shutil.copytree(os.path.join(ROOT, "assets"), tree)
    for name, entry, old, new in EDITS:
        path = os.path.join(tree, "text", name + ".txt")
        with open(path, encoding="utf-8") as f:
            text, n = re.subn(r"(?m)^(%s\n  \| .*?)%s$" % (re.escape(entry), old), r"\1" + new, f.read())
        if n != 1:
            raise SystemExit("%s: %s is not as expected" % (path, entry))
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
    run("tools/build.py", "--build-dir", a.build_dir, "--mod", "--assets", tree)
    rom = [p for p in os.listdir(out) if p.endswith(".sfc")][0]
    for name, game in (("a", "baserom.sfc"), ("b", os.path.join(a.build_dir, rom))):
        run("tools/emu/run.py", "--rom", game, "--inputs", INPUTS, "--frames", str(FRAMES), "--out", os.path.join(out, "run_" + name),
            "--shot-every", "330", "--dump-wram-at", "3960", "--no-apu", "--no-spc")
    with open(os.path.join(out, "run_b", "wram_f003960.bin"), "rb") as f:
        shown = C.parse(NEW) + b"\0" in f.read()[BUFFER:BUFFER + 0x400]
    print("textBuffer at frame 3960 %s the new words" % ("holds" if shown else "DOES NOT hold"))
    old, new = (pictures(os.path.join(out, "run_" + n, "frames.tsv")) for n in "ab")
    differ = [i for i, (x, y) in enumerate(zip(old, new)) if x != y]
    behind = ON_SCREEN[-1][1]
    later = next((n for n in range(60) if old[behind:-60] == new[behind + n:len(new) - 60 + n]), None)
    outside = [i for i in differ if i < behind and not any(s <= i < e for s, e in ON_SCREEN)]
    spans = ", ".join("%d-%d" % (min(x), max(x)) for x in ([i for i in differ if s <= i < e] for s, e in ON_SCREEN) if x)
    print("pictures: other ones in the frames %s; %d while no changed text is shown" % (spans, len(outside)))
    print("frames behind %d: %s" % (behind, "NOT the same" if later is None else "the same %d frames later" % later))
    ok = shown and differ and not outside and later is not None and len(old) == len(new)
    print("PROVED" if ok else "NOT PROVED")
    return int(not ok)


if __name__ == "__main__":
    sys.exit(main())
