"""The numbers of the fights as editable text.

    python tools/formats/stats/cli.py extract  [--rom baserom.sfc] [--assets assets/stats]
    python tools/formats/stats/cli.py build    [--build-dir build/stats] [--assets assets/stats]
    python tools/formats/stats/cli.py verify   [--build-dir build/stats] [--rom baserom.sfc]
    python tools/formats/stats/cli.py manifest

verify    extracts, builds and compares with the ROM.
manifest  writes db/assets/stats.txt.
"""
import argparse
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, HERE)

import stattables as T        # noqa: E402

MANIFEST = os.path.join(ROOT, "db", "assets", "stats.txt")


def read(path):
    with open(path, "rb") as f:
        return f.read()


def write_tree(rom, directory):
    os.makedirs(directory, exist_ok=True)
    for name, text in T.extract(rom).items():
        with open(os.path.join(directory, name), "w", encoding="utf-8", newline="\n") as f:
            f.write(text)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("extract", "build", "verify", "manifest"))
    ap.add_argument("--rom", default=os.path.join(ROOT, "baserom.sfc"))
    ap.add_argument("--assets", default=os.path.join(os.environ.get("EVERMORE_ASSETS") or os.path.join(ROOT, "assets"), "stats"))
    ap.add_argument("--build-dir", default=os.path.join(ROOT, "build", "stats"))
    a = ap.parse_args()
    try:
        if a.command == "extract":
            write_tree(read(a.rom), a.assets)
        elif a.command == "build":
            if not os.path.isdir(a.assets) or not os.listdir(a.assets):
                write_tree(read(a.rom), a.assets)
            out = os.path.join(a.build_dir, "assets", "stats")
            os.makedirs(out, exist_ok=True)
            for name, data in T.Tree.read(a.assets).data.items():
                with open(os.path.join(out, name + ".bin"), "wb") as f:
                    f.write(data)
        elif a.command == "verify":
            rom, copy = read(a.rom), os.path.join(a.build_dir, "verify", "stats")
            shutil.rmtree(copy, ignore_errors=True)
            write_tree(rom, copy)
            data = T.Tree.read(copy).data
            bad = [n for n, start, size, _l in T.RANGES if data[n] != rom[start & 0x3FFFFF:(start & 0x3FFFFF) + size]]
            print("%d files, %d ranges, %d bytes: %s" % (len(T.FILES), len(data), sum(map(len, data.values())),
                                                         "all as in the ROM" if not bad else "DIFFERENT: " + ", ".join(bad)))
            return int(bool(bad))
        else:
            with open(MANIFEST, "w", encoding="utf-8", newline="\n") as f:
                f.write("# Written by `python tools/formats/stats/cli.py manifest`; docs/formats/stats.md describes the codec.\n"
                        "!build {python} tools/formats/stats/cli.py build --build-dir {build}\n")
                for name, start, size, label in T.RANGES:
                    f.write("%02X:%04X  +$%X  {build}/assets/stats/%s.bin  label=%s\n" % (start >> 16, start & 0xFFFF, size, name, label))
    except T.StatError as e:
        raise SystemExit("error: %s" % e)
    return 0


if __name__ == "__main__":
    sys.exit(main())
