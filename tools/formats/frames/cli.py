"""The frames of the animations, put together from pieces, as editable text.

    python tools/formats/frames/cli.py extract  [--assets assets/frames]
    python tools/formats/frames/cli.py build    [--build-dir build/gfx] [--assets assets/frames]
    python tools/formats/frames/cli.py sheets   [--assets assets/frames]
    python tools/formats/frames/cli.py verify   [--build-dir build/gfx]
    python tools/formats/frames/cli.py stats

sheets   paints the sheets again from the edited text and the edited pictures beside it.
verify   extracts, builds and compares with the ROM.
stats    counts frames and pieces.
"""
import argparse
import collections
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.dirname(HERE), HERE):
    if _p not in sys.path:
        sys.path.append(_p)

import framefiles as F        # noqa: E402
import romdata as R           # noqa: E402


def verify(build_dir):
    copy = os.path.join(build_dir, "verify", "frames")
    shutil.rmtree(copy, ignore_errors=True)
    F.extract(copy, sheets=False)
    tree, rom = F.Tree(copy), R.rom()
    bad = [r.name for r in F.ranges() if tree.bins[r.name] != rom[R.offset(r.address):R.offset(r.address) + r.size]]
    print("%d frames in %d ranges, %d bytes: %s" % (len(tree.places), len(F.ranges()), sum(r.size for r in F.ranges()),
                                                   "all as in the ROM" if not bad else "DIFFERENT: " + ", ".join(bad)))
    return int(bool(bad))


def stats():
    all_ = [f for list_ in F.contents().values() for f in list_ if isinstance(f, F.Frame)]
    used, colored = F.users(), F.spritecolors.frame_palettes()
    pieces = [p for f in all_ for p in f.pieces]
    print("frames          %6d, %d of them empty" % (len(all_), sum(not f.pieces for f in all_)))
    print("nothing leads to %5d" % sum(f.address not in used for f in all_))
    print("palette known   %6d" % sum(f.address in colored for f in all_))
    print("pieces          %6d, %d of 16 x 16; most in a frame: %d" % (len(pieces), sum(p[0] & 1 for p in pieces), max(len(f.pieces) for f in all_)))
    print("pictures used   %6d of 16 x 16, %d of 8 x 8" % tuple(len({p[3] for p in pieces if p[0] & 1 == b}) for b in (1, 0)))
    other = 0
    for f in all_:
        if f.box:
            x0, y0 = min(p[1] for p in f.pieces), min(p[2] for p in f.pieces)
            x1, y1 = (max(p[k] + (16 if p[0] & 1 else 8) for p in f.pieces) for k in (1, 2))
            other += f.box != (x0, y0, x1 - x0, y1 - y0)
    print("boxes           %6d, %d of them are not the outline of the pieces" % (sum(bool(f.box) for f in all_), other))
    marks = collections.Counter(F.marks(p[0]) or "-" for p in pieces)
    print("marks           " + ", ".join("%s: %d" % m for m in marks.most_common()))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("extract", "build", "sheets", "verify", "stats"))
    ap.add_argument("--assets", default=R.assets("frames"))
    ap.add_argument("--build-dir", default=os.path.join(R.ROOT, "build", "gfx"))
    a = ap.parse_args()
    try:
        if a.command == "extract":
            F.extract(a.assets)
        elif a.command == "build":
            if not os.path.isdir(a.assets) or not os.listdir(a.assets):
                F.extract(a.assets)
            out = os.path.join(a.build_dir, "assets", "frames")
            os.makedirs(out, exist_ok=True)
            for name, data in F.Tree(a.assets).bins.items():
                with open(os.path.join(out, name + ".bin"), "wb") as f:
                    f.write(data)
        elif a.command == "sheets":
            import framesheets
            pictures = framesheets.Pictures(os.path.join(os.path.dirname(os.path.abspath(a.assets)), "gfx"))
            for r in F.ranges():
                frames = [f for f in F.read(os.path.join(a.assets, r.name + ".txt")) if isinstance(f, F.Frame) and f.pieces]
                framesheets.write(a.assets, r.name, frames, pictures)
        elif a.command == "verify":
            return verify(a.build_dir)
        else:
            stats()
    except F.FrameError as e:
        raise SystemExit("error: %s" % e)
    return 0


if __name__ == "__main__":
    sys.exit(main())
