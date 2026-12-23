"""The maps as editable files.

    python tools/formats/maps/cli.py extract  [--assets assets/maps]
    python tools/formats/maps/cli.py build    [--build-dir build/gfx] [--assets assets/maps]
    python tools/formats/maps/cli.py views    [--assets assets/maps] [map ...]
    python tools/formats/maps/cli.py verify   [--build-dir build/gfx]
    python tools/formats/maps/cli.py stats

views    paints view.png, marks.png and tiles.png again from the edited files of the maps and of the pictures beside them.
verify   extracts, builds and compares with the ROM.
stats    counts what the maps hold.
"""
import argparse
import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.dirname(HERE), HERE):
    if _p not in sys.path:
        sys.path.append(_p)

import mapfiles as F          # noqa: E402
import maprecord as M         # noqa: E402
import maptree as T           # noqa: E402
import mapviews as V          # noqa: E402
import packing                # noqa: E402
import romdata as R           # noqa: E402

ROOM = "--mod --expand 0x400000 --move gfx/bgtiles_ef_lo_2.s=F0"


def originals():
    return [M.parse(R.rom(), n)[0] for n in range(M.COUNT)]


def extract(directory, views=True):
    os.makedirs(directory, exist_ok=True)
    T.write_lists(directory)
    scripts, pictures, texts = F.Scripts(None), V.Pictures(), script_texts()
    for number, m in enumerate(originals()):
        F.write_map(directory, m, number, scripts)
        if views:
            V.write_views(directory, m, number, pictures, texts[number])
    if views:
        V.attributes_png(os.path.join(directory, "attributes.png"))


def script_texts(directory=None):
    """{map: [text]} of the event scripts: of an asset tree, or of the original."""
    F.Scripts(None)                                 # makes the script codec known
    if directory and os.path.isdir(directory):
        files = {}
        for name in os.listdir(directory):
            with open(os.path.join(directory, name), encoding="utf-8") as f:
                files[name] = f.read()
    else:
        import scriptfiles
        files = scriptfiles.extract(R.rom())[0]
    import scriptnames
    kinds = scriptnames.load().constants.values                 # KIND_BLIMP -> 23: the views want numbers
    out = {n: [] for n in range(M.COUNT)}
    for name, text in files.items():
        text = re.sub(r"KIND_\w+", lambda k: str(kinds.get(k[0], k[0])), text)
        if name.startswith("map_"):
            for number in re.findall(r"_([0-9A-F]{2})(?=[_.])", name):
                out[int(number, 16)].append(text)
    return out


def views(directory, numbers):
    beside = os.path.join(os.path.dirname(os.path.abspath(directory)), "gfx")
    pictures = V.Pictures(beside)
    beside = os.path.join(os.path.dirname(beside), "script")
    scripts, texts = F.Scripts(beside), script_texts(beside)
    for number in numbers or range(M.COUNT):
        m = F.read_map(os.path.join(directory, F.folder(number)), scripts)
        T.check(m, F.folder(number))
        V.write_views(directory, m, number, pictures, texts[number])
    V.attributes_png(os.path.join(directory, "attributes.png"))


def verify(build_dir):
    copy = os.path.join(build_dir, "verify", "maps")
    shutil.rmtree(copy, ignore_errors=True)
    extract(copy, views=False)
    tree = T.Tree(copy)
    bad = [r.name for r in T.ranges() if tree.bins[r.name] != T.at(r.address, r.size)]
    print("%d maps in %d ranges, %d bytes: %s" % (M.COUNT, len(T.ranges()), sum(r.size for r in T.ranges()),
                                                 "all as in the ROM" if not bad else "DIFFERENT: " + ", ".join(bad)))
    return int(bool(bad))


def stats():
    maps = originals()
    blocks = [M.number_blocks(m) for m in maps]
    memory = [2 * len(m.cells) + 8 * len(b[0]) for m, b in zip(maps, blocks)]
    tiles = [len(m.tiles) + len(m.animated) for m in maps]

    def line(what, values, most=None):
        n = max(range(len(values)), key=values.__getitem__)
        print("%-34s %7d   most in a map: %5d (map %02X)%s" % (what, sum(values), values[n], n, "" if most is None else ", possible %d" % most))
    print("%d maps, %d bytes" % (len(maps), sum(M.parse(R.rom(), n)[1] for n in range(M.COUNT))))
    line("cells", [len(m.cells) for m in maps])
    line("blocks", [len(b[0]) for b in blocks])
    line("bytes for cells and blocks", memory, M.RAM_END)
    line("tiles, animated ones included", tiles, M.TILES)
    line("animated tiles", [len(m.animated) for m in maps])
    line("palettes", [len(m.palettes) for m in maps])
    line("colour cycles", [len(m.cycles) for m in maps])
    line("step triggers", [len(m.steps) for m in maps])
    line("action triggers", [len(m.actions) for m in maps])
    line("moving parts", [len(m.parts) for m in maps])
    line("states of moving parts", [sum(map(len, m.parts)) for m in maps])
    line("blocks that can be cut", [b[1] for b in blocks])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("extract", "build", "views", "verify", "stats"))
    ap.add_argument("maps", nargs="*", type=lambda t: int(t, 16), help="numbers in hex, for views")
    ap.add_argument("--assets", default=R.assets("maps"))
    ap.add_argument("--build-dir", default=os.path.join(R.ROOT, "build", "gfx"))
    a = ap.parse_args()
    try:
        if a.command == "extract":
            extract(a.assets)
        elif a.command == "build":
            if not os.path.isdir(a.assets) or not os.listdir(a.assets):
                extract(a.assets)
            tree = T.Tree(a.assets)
            if tree.moved:
                print("maps: no longer in their range, now at the range `spare`: %s" % " ".join("%02X" % n for n in tree.moved))
            if tree.over:
                print("maps: the range `spare` is %d byte(s) too small; room for it: %s" % (tree.over, ROOM))
            out = os.path.join(a.build_dir, "assets", "maps")
            os.makedirs(out, exist_ok=True)
            for name, data in tree.bins.items():
                with open(os.path.join(out, name + ".bin"), "wb") as f:
                    f.write(data)
        elif a.command == "views":
            views(a.assets, a.maps)
        elif a.command == "verify":
            return verify(a.build_dir)
        else:
            stats()
    except (M.MapError, packing.PackError) as e:
        raise SystemExit("error: %s" % e)
    return 0


if __name__ == "__main__":
    sys.exit(main())
