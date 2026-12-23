"""Proves that edited pictures work: changes every kind of file of the codec, builds the changed game, reads it back and plays it.

    python tools/formats/gfx/editproof.py [--build-dir build/gfx-edit]

The edits, in a copy of assets/ below the build directory: another colour number for one dot of every PNG with a single picture and of six numbered
pictures (a packed and a plain one of each list), another value in every table, and another red in the second colour of every palette file. The packed
single files are edited where the packed bytes get no longer, because they have no room to grow (docs/formats/graphics.md, "Editing"). Read back from the built game each of them has to be there, and all other pictures as they were. Then the game plays the input script power_on
beside the original: the first screen and the windows have to look different.
"""
import argparse
import itertools
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.dirname(HERE), HERE):
    if _p not in sys.path:
        sys.path.append(_p)

import gfxfiles as F          # noqa: E402
import gfxlayout as L         # noqa: E402
import romdata as R           # noqa: E402
from snesdis.codec import png    # noqa: E402

COLORS = {"2": 4, "4": 16, "8": 256}


def run(*args):
    r = subprocess.run([sys.executable, *args], cwd=R.ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        raise SystemExit("%s failed:\n%s" % (" ".join(args), r.stdout[-3000:]))
    return r.stdout


def dot(path, x, y, count):
    """The dot at x, y gets the next of `count` colour numbers; in a sheet of many palettes it stays in its own."""
    w, h, pixels, palette, _text = png.read(path)
    pixels = bytearray(pixels)
    v = pixels[y * w + x]
    pixels[y * w + x] = v - v % count + (v + 1) % count
    png.write(path, w, h, bytes(pixels), palette)


def fitting(gfx, o, path, change, places):
    """Edits a packed file at the first place where the packed bytes get no longer: they have no room to grow. change(i) edits the file at place i."""
    kept, size = open(path, "rb").read(), len(F.object_in(gfx, o))
    for i in places:
        change(i)
        if open(path, "rb").read() != kept and len(F.object_in(gfx, o)) <= size:
            return
        with open(path, "wb") as f:
            f.write(kept)
    raise SystemExit("%s: every edit is too long" % path)


def smooth(path, i):
    """Dot i gets the colour of the one before it."""
    w, h, pixels, palette, _text = png.read(path)
    pixels = bytearray(pixels)
    pixels[i] = pixels[i - 1]
    png.write(path, w, h, bytes(pixels), palette)


def repeated(path, i):
    """Number i of a table gets the value of the one before it."""
    with open(path, encoding="utf-8") as f:
        text = f.read()
    m = list(itertools.islice(re.finditer(r"\w+", text), i - 1, i + 1))
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text[:m[1].start()] + m[0][0] + text[m[1].end():])


def value(path, base):
    """The first number of a table changes its lowest bit."""
    with open(path, encoding="utf-8") as f:
        text = f.read()
    first = re.match(r"\s*(\w+)", text)
    new = int(first[1], base) ^ 1
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text[:first.start(1)] + ("%0*X" % (len(first[1]), new) if base == 16 else str(new)) + text[first.end(1):])


def color(path):
    """The second colour of a file gets another red; the first one is transparent in most palettes."""
    with open(path, encoding="utf-8") as f:
        lines = f.read().split("\n")
    i = next(i for i, line in enumerate(lines) if line.strip() and line.strip()[0] != "#")
    second = list(re.finditer(r"(\d+)(?=, *\d+, *\d+)(?:, *\d+, *\d+)", lines[i]))[1]
    lines[i] = lines[i][:second.start(1)] + str(int(second[1]) ^ 8) + lines[i][second.end(1):]
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines))


def edit_object(gfx, o):
    path = os.path.join(gfx, *o.path.split("/"))
    if o.kind == "world":
        tiles, cells = os.path.join(path, "tiles.png"), os.path.join(path, "map.csv")
        color(os.path.join(path, "colors.txt"))
        fitting(gfx, o, tiles, lambda i: smooth(tiles, i), range(1, 4000))
        fitting(gfx, o, cells, lambda i: repeated(cells, i), range(1, 4000))
    elif o.args.get("packed"):
        fitting(gfx, o, path, lambda i: (smooth if o.kind == "tiles" else repeated)(path, i), range(1, 4000))
    elif o.kind == "tiles":
        dot(path, 3, 3, COLORS[o.args["fmt"]])
    elif o.kind == "map":
        value(path, 16)
    else:
        color(path)


def chosen():
    """[(list, number)]: the first packed and the first plain picture behind number 100 of each list."""
    rom, out = R.rom(), []
    for which, info in L.LISTS.items():
        kinds = {}
        for n in range(100, info.count):
            e = L.entry(rom, which, n)
            if e:
                kinds.setdefault(rom[R.offset(e[0])] >= 0x80 if which == "tiles" else bool(e[1]), n)
            if len(kinds) == 2:
                break
        out += [(which, n) for n in sorted(kinds.values())]
    return out


def edit_picture(gfx, which, number):
    info = L.LISTS[which]
    first = number - number % info.sheet
    side = F.sheet_size(which, first)[1]
    i = number - first
    dot(os.path.join(gfx, F.sheet_path(which, first)), i % info.across * side + 3, i // info.across * side + 3, 16)


def read_back(image, gfx, copy):
    """[what is not in the built game as in the edited files]"""
    bad = []
    for which, info in L.LISTS.items():
        wanted = F.read_sheets(gfx, which)
        bad += ["%s %d" % (which, n) for n in range(info.count) if L.entry(image, which, n) and L.decode(image, which, n)[0] != wanted[n]]
    for o in L.OBJECTS:
        F.object_out(image, copy, o)
        same = [os.path.join(copy, *o.path.split("/")), os.path.join(gfx, *o.path.split("/"))]
        if unpacked(o, same[0]) != unpacked(o, same[1]):
            bad.append(o.path)
    return bad


def unpacked(o, path):
    """What the files of an object say, without the packing."""
    if o.kind == "world":
        return [png.read(os.path.join(path, "tiles.png"))[2]] + [open(os.path.join(path, n), encoding="utf-8").read().split() for n in ("colors.txt", "map.csv")]
    if o.kind == "tiles":
        return png.read(path)[2]
    with open(path, encoding="utf-8") as f:
        return [re.sub(r"#.*", "", line).split() for line in f if line.partition("#")[0].strip()]


def play(rom, out):
    return subprocess.Popen([sys.executable, "tools/emu/run.py", "--rom", rom, "--inputs", "inputs/power_on.inp", "--out", out, "--ppu", "--no-apu", "--no-spc", "--no-wram",
                             "--shot-every", "100", "--quiet"], cwd=R.ROOT)


def pictures(path):
    with open(os.path.join(path, "frames.tsv"), encoding="utf-8") as f:
        i = f.readline().lstrip("#").rstrip("\n").split("\t").index("video")
        return [line.rstrip("\n").split("\t")[i] for line in f]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--build-dir", default="build/gfx-edit")
    a = ap.parse_args()
    out = os.path.join(R.ROOT, a.build_dir)
    tree = os.path.join(out, "tree")
    gfx = os.path.join(tree, "gfx")
    shutil.rmtree(tree, ignore_errors=True)
    shutil.copytree(os.path.join(R.ROOT, "assets"), tree)
    numbered = chosen()
    for which, number in numbered:
        edit_picture(gfx, which, number)
    for o in L.OBJECTS:
        edit_object(gfx, o)
    report = run("tools/build.py", "--build-dir", a.build_dir, "--mod", "--assets", tree)
    print("\n".join(x for x in report.splitlines() if x.startswith("MOD BUILD")))
    rom = os.path.join(out, next(p for p in os.listdir(out) if p.endswith(".sfc")))
    with open(rom, "rb") as f:
        image = f.read()
    bad = read_back(image, gfx, os.path.join(out, "copy"))
    print("%d numbered pictures (%s) and %d single files edited; %s" % (
        len(numbered), ", ".join("%s %d" % p for p in numbered), len(L.OBJECTS), "all read back from the game" if not bad else "NOT as in the files: " + ", ".join(bad[:20])))
    jobs = [play("baserom.sfc", os.path.join(out, "a")), play(rom, os.path.join(out, "b"))]
    if any([j.wait() for j in jobs]):
        raise SystemExit("the emulator failed")
    x, y = (pictures(os.path.join(out, n)) for n in "ab")
    differ = [i + 1 for i, (p, q) in enumerate(zip(x, y)) if p != q]
    print("power_on: %d of %d frames look different, the first is %s, the last %s" % (len(differ), len(x), *(differ[:1] or ["-"]), *(differ[-1:] or ["-"])))
    ok = not bad and differ
    print("PROVED" if ok else "NOT PROVED")
    return int(not ok)


if __name__ == "__main__":
    sys.exit(main())
