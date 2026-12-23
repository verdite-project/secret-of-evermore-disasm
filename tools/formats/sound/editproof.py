"""Proves that a longer song works: the edit of `selftest.py longer`, built with --mod and played.

    python tools/formats/sound/editproof.py [--build-dir build/sound-edit]

Song 21, the first one that the start of the game plays after the opening, gets a phrase of eight notes, 128 times, in front of its track 0
(docs/formats/sound.md, "Check of a longer song"). Both games run the input script power_on; portlog.py notes what voice 0 plays. In the
original it holds one note, in the changed game it has to play the phrase in the pitches of the instrument.
"""
import argparse
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
STEPS = (0, 4, 7, 12, 7, 4, 0, -5)               # c5 e5 g5 c6 g5 e5 c5 g4, in half tones from c5
WITHIN = 0.01                                    # of the pitch: the table of the driver has whole numbers


def run(*args):
    r = subprocess.run([sys.executable, *args], cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        raise SystemExit("%s failed:\n%s" % (" ".join(args), r.stdout[-3000:]))
    return r.stdout


def notes(rom):
    """[(frame, pitch)] of voice 0 from the beginning of song 21 on."""
    log = run("tools/formats/sound/portlog.py", rom, "inputs/power_on.inp", "--notes", "0")
    log = log[log.index("SND_PLAY_SONG 21"):]
    return [(int(f), int(p, 16)) for f, s, p in re.findall(r"^ *(\d+) +voice 0  sample (\d+)  pitch \$([0-9A-F]+)", log, re.M) if s != "0"]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--build-dir", default="build/sound-edit")
    a = ap.parse_args()
    tree = a.build_dir + "/tree"
    shutil.rmtree(os.path.join(ROOT, tree), ignore_errors=True)
    run("tools/formats/sound/selftest.py", "longer", tree)
    print("\n".join(x for x in run("tools/build.py", "--build-dir", a.build_dir, "--mod", "--assets", tree).splitlines() if x.startswith("MOD BUILD")))
    before, after = notes("baserom.sfc"), notes(a.build_dir + "/evermore.sfc")
    for title, found in (("original", before), ("changed ", after)):
        print("%s: %s" % (title, "  ".join("%d $%04X" % n for n in found[:len(STEPS) + 1])))
    base = after[0][1] if after else 0
    ok = len(after) > 2 * len(STEPS) and all(abs(p / (base * 2 ** (STEPS[i % len(STEPS)] / 12)) - 1) < WITHIN for i, (_f, p) in enumerate(after[:2 * len(STEPS)]))
    ok = ok and [p for _f, p in before[:len(STEPS)]] != [p for _f, p in after[:len(STEPS)]]
    print("PROVED" if ok else "NOT PROVED")
    return int(not ok)


if __name__ == "__main__":
    sys.exit(main())
