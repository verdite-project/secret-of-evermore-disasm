"""The pictures, palettes and fonts as editable files.

    python tools/formats/gfx/cli.py extract  [--assets assets/gfx]
    python tools/formats/gfx/cli.py build    [--build-dir build/gfx] [--assets assets/gfx]
    python tools/formats/gfx/cli.py verify   [--build-dir build/gfx]
    python tools/formats/gfx/cli.py stats

verify   extracts, builds and compares with the ROM.
stats    counts the pictures, and how many have a palette that the ROM tells.
"""
import argparse
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.dirname(HERE), HERE):
    if _p not in sys.path:
        sys.path.append(_p)

import gfxfiles as F          # noqa: E402
import gfxlayout as L         # noqa: E402
import romdata as R           # noqa: E402


def verify(build_dir):
    copy = os.path.join(build_dir, "verify", "gfx")
    shutil.rmtree(copy, ignore_errors=True)
    F.extract(copy)
    tree, rom = F.Tree(copy), R.rom()
    bad = [r.name for r in L.ranges() if tree.bins[r.name] != F.at(rom, r.address, r.size)]
    print("%d ranges, %d bytes: %s" % (len(L.ranges()), sum(r.size for r in L.ranges()), "all as in the ROM" if not bad else "DIFFERENT: " + ", ".join(bad)))
    return int(bool(bad))


def stats():
    rom = R.rom()
    regions = L.regions()
    print("%-10s %8s %8s %10s %8s" % ("list", "pictures", "packed", "bytes", "palette"))
    for which, info in L.LISTS.items():
        known = F.palettes_of(which)
        entries = {n: L.entry(rom, which, n) for n in range(info.count)}
        there = [n for n, e in entries.items() if e]
        packed = sum(rom[R.offset(entries[n][0])] >= 0x80 if which == "tiles" else entries[n][1] for n in there)
        print("%-10s %8d %8d %10d %8d" % (which, len(there), packed, sum(L.decode(rom, which, n)[1] for n in there), sum(n in known for n in there)))
    print("%d ranges hold them, with %d bytes behind the last ones" % (len(regions), sum(len(t) for _p, t in regions.values())))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("extract", "build", "verify", "stats"))
    ap.add_argument("--assets", default=R.assets("gfx"))
    ap.add_argument("--build-dir", default=os.path.join(R.ROOT, "build", "gfx"))
    a = ap.parse_args()
    try:
        if a.command == "extract":
            F.extract(a.assets)
        elif a.command == "build":
            if not os.path.isdir(a.assets) or not os.listdir(a.assets):
                F.extract(a.assets)
            tree = F.Tree(a.assets)
            if tree.spare:
                print("gfx: %d picture(s) no longer fit into their range and go to EF:66DD: %s" % (
                    len(tree.spare), ", ".join("%s %d" % p for p in tree.spare[:20])))
            out = os.path.join(a.build_dir, "assets", "gfx")
            os.makedirs(out, exist_ok=True)
            for name, data in tree.bins.items():
                with open(os.path.join(out, name + ".bin"), "wb") as f:
                    f.write(data)
        elif a.command == "verify":
            return verify(a.build_dir)
        else:
            stats()
    except F.GfxError as e:
        raise SystemExit("error: %s" % e)
    return 0


if __name__ == "__main__":
    sys.exit(main())
