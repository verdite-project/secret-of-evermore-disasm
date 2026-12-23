"""Proves that pictures can get longer and maps larger: edits both, builds the changed game, plays it and compares the pictures.

    python tools/formats/maps/editproof.py [--build-dir build/map-edit]

The edits, in a copy of assets/ below the build directory:
  - map $46 gets 8 rows more at its lower side, a copy of the last 8 turned upside down, and the
    scripts of the maps $03 and $46 play their scene there;
  - the background tile that map $31 shows most and the 16 x 16 pictures of the standing boy become patterns that pack badly: they take more bytes than before.
The larger maps go to the range `spare`; the game is expanded to 4 megabytes, so that a file with tiles can leave its bank and make room there.
Both games play inputs/explore.inp. Shown must be: the same maps are entered; the pictures differ; the camera goes further down in map $46 than the size of
the original allows. The screens stand in run_a/shots and run_b/shots, to be looked at.
"""
import argparse
import collections
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.dirname(HERE), HERE, os.path.join(os.path.dirname(HERE), "gfx")):
    if _p not in sys.path:
        sys.path.append(_p)

import cli                    # noqa: E402
import gfxfiles               # noqa: E402
import gfxlayout              # noqa: E402
import mapfiles as F          # noqa: E402
import maprecord as M         # noqa: E402
import romdata as R           # noqa: E402
import spritecolors           # noqa: E402

INPUTS = "inputs/explore.inp"
TALLER, TILES, FROM = 0x46, 0x31, 0x03
ROWS, SCENE = 8, 67                     # rows to add; the scene has the places from here on
BOY = (0xCA0127, 0xCA014D, 0xCA0165, 0xCA017D, 0xCA10F7)     # his frames most of the time in explore.inp (7E:4E8F)
WATCH = {"map": 0x0ADB, "x": 0x0059, "y": 0x005B}


def run(*args):
    r = subprocess.run([sys.executable, *args], cwd=R.ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        raise SystemExit("%s failed:\n%s" % (" ".join(args), r.stdout[-3000:]))
    return r.stdout


def enlarge(path, scripts, rows):
    """Adds rows to a map as an editor would: the layers of map.tmx get longer."""
    m = F.read_map(path, scripts)
    lines = [m.cells[p:p + m.columns] for p in range(0, len(m.cells), m.columns)]
    lines += [[(b[0] ^ 0x8000, b[1] ^ 0x8000, b[2]) for b in line] for line in lines[:-rows - 1:-1]]
    m.rows, m.cells = len(lines), [b for line in lines for b in line]
    F.write(os.path.join(path, "map.tmx"), F.map_tmx(m, scripts))


def send_down(tree):
    """The scene in the lower part of the map is played in the new rows: its places, in units of 8 dots, get larger."""
    for number, pattern in ((FROM, r"(load_map \d+, )(\d+)(?=, (?:%d|MAP_PROFESSORS_LAB)\b)" % TALLER), (TALLER, r"(set_place cameraGoalX, cameraGoalY, \d+, |(?:move|walk)_to_tile .*, )(\d+)$")):
        path = os.path.join(tree, "script", F.folder(number) + ".txt")
        with open(path, encoding="utf-8") as f:
            text = f.read()
        text, n = re.subn(pattern, lambda t: t[1] + str(int(t[2]) + (2 * ROWS if int(t[2]) >= SCENE else 0)), text, flags=re.M)
        if not n:
            raise SystemExit("%s: nothing to change" % path)
        F.write(path, text)


def noisy(path, first, number, info):
    """Changes the picture in its sheet: dots of 15 colours without an order."""
    size = gfxlayout.LISTS[info]
    side = 16 if size.size == 128 else 8
    width, height, pixels, palette = gfxfiles.png.read(path)[:4]
    n, seed, pixels = number - first, 1, bytearray(pixels)
    x0, y0 = n % size.across * side, n // size.across * side
    for i in range(side * side):
        seed = seed * 1103515245 + 12345 & 0x7FFFFFFF
        p = (y0 + i // side) * width + x0 + i % side
        pixels[p] = (pixels[p] & 0xF0) | 1 + (seed >> 16) % 15
    gfxfiles.png.write(path, width, height, bytes(pixels), palette)


def watch(path):
    with open(path, encoding="utf-8") as f:
        f.readline()
        return [[int(v, 16) for v in line.split()[1:]] for line in f]


def videos(path):
    with open(path, encoding="utf-8") as f:
        head = f.readline().lstrip("#").rstrip("\n").split("\t").index("video")
        return [line.rstrip("\n").split("\t")[head] for line in f]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--build-dir", default="build/map-edit")
    a = ap.parse_args()
    out = os.path.join(R.ROOT, a.build_dir)
    tree = os.path.join(out, "tree")
    run("tools/build.py", "--build-dir", a.build_dir)
    shutil.rmtree(tree, ignore_errors=True)
    shutil.copytree(os.path.join(R.ROOT, "assets"), tree)

    scripts = F.Scripts(os.path.join(tree, "script"))
    enlarge(os.path.join(tree, "maps", F.folder(TALLER)), scripts, ROWS)
    send_down(tree)
    m = F.read_map(os.path.join(tree, "maps", F.folder(TILES)), scripts)
    seen = collections.Counter((b[0] & 0x3FF) for b in m.cells)
    k = next(t for t, _n in seen.most_common() if t & 0x11 == 0 and 0 < (t >> 5) * 8 + ((t & 31) >> 1) < len(m.tiles))
    tile = m.tiles[(k >> 5) * 8 + ((k & 31) >> 1)]
    boy = standing_boy()
    for which, number in [("tiles", tile)] + [("sprites16", n) for n in boy]:
        first = number - number % gfxlayout.LISTS[which].sheet
        noisy(os.path.join(tree, "gfx", gfxfiles.sheet_path(which, first)), first, number, which)
    print("changed: map $%02X, %d rows more; background tile %d; sprite pictures %s" % (TALLER, ROWS, tile, " ".join(map(str, boy))))
    report = run("tools/build.py", "--build-dir", a.build_dir, *cli.ROOM.split(), "--assets", tree)
    print("\n".join(x for x in report.splitlines() if x.startswith(("  D", "  E", "MOD BUILD", "changed", "maps:", "gfx:"))))

    rom = next(p for p in os.listdir(out) if p.endswith(".sfc"))
    text = ",".join("7E%04X:2" % v for v in WATCH.values())
    jobs = [subprocess.Popen([sys.executable, "tools/emu/run.py", "--rom", game, "--inputs", INPUTS, "--out", os.path.join(out, "run_" + name), "--watch", text,
                              "--shot-every", "200", "--no-apu", "--no-spc", "--no-wram", "--quiet"], cwd=R.ROOT)
            for name, game in (("a", "baserom.sfc"), ("b", os.path.join(a.build_dir, rom)))]
    if any([j.wait() for j in jobs]):
        raise SystemExit("the emulator failed")
    seen = [watch(os.path.join(out, "run_" + n, "watch.tsv")) for n in "ab"]
    video = [videos(os.path.join(out, "run_" + n, "frames.tsv")) for n in "ab"]
    order = [list(dict.fromkeys(row[0] for row in s)) for s in seen]
    far = [max(row[2] for row in s if row[0] == TALLER and row[2] < 0x8000) for s in seen]
    print("maps entered: %s" % " / ".join(" ".join("%02X" % n for n in o) for o in order))
    print("map $%02X, largest y of the camera: %d, now %d" % (TALLER, *far))
    for number in (TILES, FROM, TALLER):
        frames = [i for i, row in enumerate(seen[0]) if row[0] == number and seen[1][i][0] == number]
        print("map $%02X: %d of %d frames look different" % (number, sum(video[0][i] != video[1][i] for i in frames), len(frames)))
    ok = order[0] == order[1] and far[1] > far[0]
    print("PROVED" if ok else "NOT PROVED")
    return int(not ok)


def standing_boy():
    """The 16 x 16 pictures of his frames."""
    return sorted({number for frame in BOY for attributes, _x, _y, number in spritecolors.pieces(R.rom(), frame) if attributes & 1})


if __name__ == "__main__":
    sys.exit(main())
