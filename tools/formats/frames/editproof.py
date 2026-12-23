"""Proves that frames can change their length: edits the frames of every bank, builds the changed game, plays it and compares the pictures.

    python tools/formats/frames/editproof.py [--build-dir build/frame-edit]

The edits, in a copy of assets/ below the build directory:
  1. in every file two blocks of frames change places, both a multiple of 256 bytes long, so that the low bytes of the addresses and with them the
     timing stay as they are. The scripts, lists and commands of the code have to follow. The game plays both input scripts: every picture and all
     video memory must be as in the original;
  2. the frames to which nothing leads are taken out and the standing boy gets one piece more in front (picture 0 of 16 x 16, above his head): the
     frames have another length. The last frame of the file bank_CA becomes empty to make room. The pictures differ; they are there to be looked at.
"""
import argparse
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.dirname(HERE), HERE):
    if _p not in sys.path:
        sys.path.append(_p)

import framefiles as F        # noqa: E402
import romdata as R           # noqa: E402

INPUTS = ("power_on", "explore")
BOY = (0xCA0127, 0xCA014D, 0xCA0165, 0xCA017D)     # his frames most of the time in explore.inp (7E:4E8F); the bank has no room for more


def run(*args):
    r = subprocess.run([sys.executable, *args], cwd=R.ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        raise SystemExit("%s failed:\n%s" % (" ".join(args), r.stdout[-3000:]))
    return r.stdout


def write(path, items):
    lines = []
    for f in items:
        if isinstance(f, bytes):
            lines.append("bytes " + f.hex(" "))
            continue
        lines.append(R.snes(f.address) + ("  box %d %d %d %d" % f.box if f.box else "" if f.pieces else "  empty"))
        lines += ["    %d %d %d %d %s" % (16 if a & 1 else 8, x, y, n, F.marks(a)) for a, x, y, n in f.pieces]
    with open(path, "w", encoding="utf-8", newline="\n") as out:
        out.write("\n".join(lines) + "\n")


def exchanged(items):
    """The frames with two blocks in each other's place, and the bytes in both. Three frames with the same low byte, far apart, are the ends."""
    places, at = [], 0
    for i, f in enumerate(items):
        places.append((at, i))
        at += len(f if isinstance(f, bytes) else F.encode(f))
    best = (0,)
    for low in range(256):
        same = [p for p in places if p[0] & 0xFF == low]
        if len(same) > 2:
            middle = min(same[1:-1], key=lambda p: abs(2 * p[0] - same[0][0] - same[-1][0]))
            best = max(best, (same[-1][0] - same[0][0], same[0][1], middle[1], same[-1][1]))
    if len(best) == 1:
        return items, 0
    size, a, b, c = best
    return items[:a] + items[b:c] + items[a:b] + items[c:], size


def build(directory, tree):
    report = run("tools/build.py", "--build-dir", directory, "--mod", "--assets", tree)
    print("\n".join(x for x in report.splitlines() if x.startswith(("MOD BUILD", "changed"))))
    return next(p for p in os.listdir(os.path.join(R.ROOT, directory)) if p.endswith(".sfc"))


def play(jobs):
    """jobs: [(rom, input script, directory)]"""
    running = [subprocess.Popen([sys.executable, "tools/emu/run.py", "--rom", rom, "--inputs", "inputs/%s.inp" % name, "--out", out, "--ppu", "--no-apu", "--no-spc",
                                 "--no-wram", "--shot-every", "200", "--quiet"], cwd=R.ROOT) for rom, name, out in jobs]
    if any([j.wait() for j in running]):
        raise SystemExit("the emulator failed")


def differ(a, b, column):
    tables = []
    for path in (a, b):
        with open(os.path.join(path, "frames.tsv"), encoding="utf-8") as f:
            i = f.readline().lstrip("#").rstrip("\n").split("\t").index(column)
            tables.append([line.rstrip("\n").split("\t")[i] for line in f])
    return [i + 1 for i, (x, y) in enumerate(zip(*tables)) if x != y], len(tables[0])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--build-dir", default="build/frame-edit")
    a = ap.parse_args()
    out = os.path.join(R.ROOT, a.build_dir)
    tree, frames = os.path.join(out, "tree"), os.path.join(out, "tree", "frames")
    run("tools/build.py", "--build-dir", a.build_dir)
    shutil.rmtree(tree, ignore_errors=True)
    shutil.copytree(os.path.join(R.ROOT, "assets"), tree)
    contents, moved = {}, 0
    for r in F.ranges():
        contents[r.name] = F.read(os.path.join(frames, r.name + ".txt"))
        items, size = exchanged(contents[r.name])
        moved += size
        write(os.path.join(frames, r.name + ".txt"), items)
    now = F.Tree(frames).places
    print("1. %d bytes moved; %d of %d frames stand at another place" % (moved, sum(k != v for k, v in now.items()), len(now)))
    ok = True
    rom = build(a.build_dir, tree)
    play([(game, name, os.path.join(out, "%s_%s" % (which, name))) for name in INPUTS for which, game in (("a", "baserom.sfc"), ("b", a.build_dir + "/" + rom))])
    for name in INPUTS:
        for column in ("video", "ppu"):
            bad, count = differ(os.path.join(out, "a_" + name), os.path.join(out, "b_" + name), column)
            print("%s, %s: %d of %d frames differ%s" % (name, column, len(bad), count, ", the first is %d" % bad[0] if bad else ""))
            ok = ok and not bad
    gone = 0
    last = [f for f in contents["bank_CA"] if not isinstance(f, bytes)][-1].address
    for r in F.ranges():
        items = []
        for f in contents[r.name]:
            if isinstance(f, bytes) or f.address not in F.users():
                gone += 1
                continue
            if f.address in BOY:
                pieces = [(1, -8, min(y for _a, _x, y, _n in f.pieces) - 20, 0)] + f.pieces
                f = F.Frame(f.address, f.box or (-16, -48, 32, 56) if len(pieces) > 2 else None, pieces)
            items.append(F.Frame(last, None, []) if f.address == last else f)
        write(os.path.join(frames, r.name + ".txt"), items)
    now = F.Tree(frames).places
    print("2. %d taken out, %d frames with a piece more; %d of %d frames stand at another place" % (gone, len(BOY), sum(k != v for k, v in now.items()), len(now)))
    rom = build(a.build_dir, tree)
    play([(a.build_dir + "/" + rom, "explore", os.path.join(out, "c_explore"))])
    bad, count = differ(os.path.join(out, "a_explore"), os.path.join(out, "c_explore"), "video")
    print("explore, video: %d of %d frames differ, the first is %s" % (len(bad), count, bad[0] if bad else "-"))
    ok = ok and bad
    print("PROVED" if ok else "NOT PROVED")
    return int(not ok)


if __name__ == "__main__":
    sys.exit(main())
