"""Tables of numbers as text files, one module group_<name>.py for each file.

    python tools/formats/tables/cli.py extract  [--rom baserom.sfc] [--assets assets/tables]
    python tools/formats/tables/cli.py build    [--build-dir build/tables] [--assets assets/tables]
    python tools/formats/tables/cli.py verify   [--build-dir build/tables] [--rom baserom.sfc]
    python tools/formats/tables/cli.py manifest [--check]
    python tools/formats/tables/cli.py shops    [--rom baserom.sfc]

verify    extracts, builds and compares with the ROM.
manifest  writes db/assets/tables.txt from the ranges of the groups.
shops     lists what the shops sell and the traders exchange, out of the event scripts.
"""
import argparse
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, HERE)

import tablelib as T          # noqa: E402

MANIFEST = os.path.join(ROOT, "db", "assets", "tables.txt")


def read(path):
    with open(path, "rb") as f:
        return f.read()


def write_tree(rom, directory, only_missing=False):
    os.makedirs(directory, exist_ok=True)
    for g in T.groups():
        path = os.path.join(directory, g.FILE)
        if not (only_missing and os.path.isfile(path)):
            with open(path, "w", encoding="utf-8", newline="\n") as f:
                f.write(g.extract(rom))


def built(directory):
    out = {}
    for g in T.groups():
        path = os.path.join(directory, g.FILE)
        with open(path, encoding="utf-8") as f:
            try:
                data = g.build(f.read())
            except T.TableError as e:
                raise SystemExit("error: %s %s" % (path, e)) from None
        for name, _start, size, _label in g.RANGES:
            if len(data[name]) != size:
                raise SystemExit("error: %s: %s has %d bytes, the ROM has room for %d" % (path, name, len(data[name]), size))
            out[name] = data[name]
    return out


def ranges():
    return sorted((r for g in T.groups() for r in g.RANGES), key=lambda r: r[1])


def manifest():
    return "\n".join(["# Written by `python tools/formats/tables/cli.py manifest`; docs/formats/tables.md describes the codec.",
                      "!build {python} tools/formats/tables/cli.py build --build-dir {build}"] +
                     ["%02X:%04X  +$%X  {build}/assets/tables/%s.bin%s" % (a >> 16, a & 0xFFFF, size, name, "  label=" + label if label else "")
                      for name, a, size, label in ranges()]) + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("extract", "build", "verify", "manifest", "shops"))
    ap.add_argument("--rom", default=os.path.join(ROOT, "baserom.sfc"))
    ap.add_argument("--assets", default=os.path.join(os.environ.get("EVERMORE_ASSETS") or os.path.join(ROOT, "assets"), "tables"))
    ap.add_argument("--build-dir", default=os.path.join(ROOT, "build", "tables"))
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    if a.command == "extract":
        write_tree(read(a.rom), a.assets)
    elif a.command == "build":
        if any(not os.path.isfile(os.path.join(a.assets, g.FILE)) for g in T.groups()):
            write_tree(read(a.rom), a.assets, only_missing=True)
        out = os.path.join(a.build_dir, "assets", "tables")
        os.makedirs(out, exist_ok=True)
        for name, data in built(a.assets).items():
            with open(os.path.join(out, name + ".bin"), "wb") as f:
                f.write(data)
    elif a.command == "verify":
        rom, copy = read(a.rom), os.path.join(a.build_dir, "verify", "tables")
        shutil.rmtree(copy, ignore_errors=True)
        write_tree(rom, copy)
        data = built(copy)
        bad = [n for n, s, size, _l in ranges() if data[n] != rom[T.off(s):T.off(s) + size]]
        print("%d files, %d ranges, %d bytes: %s" % (len(T.groups()), len(data), sum(map(len, data.values())),
                                                     "all as in the ROM" if not bad else "DIFFERENT: " + ", ".join(bad)))
        return int(bool(bad))
    elif a.command == "shops":
        import shoplist
        print("\n".join(shoplist.listing(read(a.rom))))
    else:
        old = open(MANIFEST, encoding="utf-8").read() if os.path.isfile(MANIFEST) else ""
        if a.check:
            print("db/assets/tables.txt: " + ("up to date" if old == manifest() else "old"))
            return int(old != manifest())
        with open(MANIFEST, "w", encoding="utf-8", newline="\n") as f:
            f.write(manifest())
    return 0


if __name__ == "__main__":
    sys.exit(main())
