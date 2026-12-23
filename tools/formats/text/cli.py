"""All texts of the game and its two fonts as files that can be edited.

    python tools/formats/text/cli.py extract  [--rom baserom.sfc] [--assets assets/text]
    python tools/formats/text/cli.py build    [--build-dir build/text] [--assets assets/text]
    python tools/formats/text/cli.py verify   [--build-dir build/text] [--rom baserom.sfc]
    python tools/formats/text/cli.py stats    [--rom baserom.sfc]
    python tools/formats/text/cli.py manifest [--check]

verify    extracts, builds and compares with the ROM.
stats     counts texts, bytes and codes, and says how much longer the texts may get.
manifest  writes db/assets/text.txt from the ranges of the codec.
"""
import argparse
import collections
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, HERE)

import textcode as C          # noqa: E402
import textfiles as T         # noqa: E402
import textpack as P          # noqa: E402
import textuses as U          # noqa: E402

MANIFEST = os.path.join(ROOT, "db", "assets", "text.txt")


def read(path):
    with open(path, "rb") as f:
        return f.read()


def write_tree(rom, directory, comments=True):
    os.makedirs(directory, exist_ok=True)
    for name, text in T.extract(rom, U.notes(rom) if comments else None).items():
        with open(os.path.join(directory, name), "w", encoding="utf-8", newline="\n") as f:
            f.write(text)


def manifest():
    names = {"bank": "TextBank", "directory": "TextDirectory", "pairs": "TextPairs", "letters": "TextLetters", "short_offsets": "TextShortWordOffsets",
             "long_offsets": "TextLongWordOffsets", "short_words": "TextShortWords", "long_words": "TextLongWords", "menu": "MenuTexts",
             "font_normal_0": "FontNormal", "font_small": "FontSmall"}
    out = ["# Written by `python tools/formats/text/cli.py manifest`; docs/formats/text.md describes the codec.",
           "!build {python} tools/formats/text/cli.py build --build-dir {build}"]
    for name, start, size in T.ranges():
        label = "TextBank" + name[-2:] if name.startswith("bank_") else names.get(name)
        out.append("%s  +$%X  {build}/assets/text/%s.bin%s" % (T.far(start), size, name, "  label=" + label if label else ""))
    return "\n".join(out) + "\n"


def stats(rom):
    words = T.dictionary(rom)
    texts = T.script_texts(rom, words)
    items = [(t, *P.stored(t, words)) for t in texts]
    print("script texts: %d, %d bytes as they are, %d stored; %d packed, %d not; %d different ones" % (
        len(texts), sum(len(t) + 1 for t in texts), sum(len(b) for _t, b, _p in items), sum(p for *_x, p in items),
        sum(not p for *_x, p in items), len(set(texts))))
    room = sum(n for _a, n in T.BANKS)
    print("room: %d bytes; put close together the texts take %d, so %d are free for longer ones" % (
        room, sum(len(b) - p for b, p in {(b, p) for _t, b, p in items}), room - sum(len(b) - p for b, p in {(b, p) for _t, b, p in items})))
    uses = U.of_scripts(rom)
    longest = collections.Counter()
    for n, where in uses.items():
        for w in where:
            command = w.split(": ")[1]
            longest[command] = max(longest[command], len(texts[n]) + 1)
    print("named by scripts: %d texts; longest by command: %s" % (len(uses), ", ".join("%s %d" % x for x in sorted(longest.items()))))
    print("no script names: " + ", ".join(str(i) for i in range(len(texts)) if i not in uses))
    codes = collections.Counter()
    for t in texts:
        for m in C.MARK.findall(C.show(t)):
            codes[m.split()[0]] += 1
    print("codes: " + ", ".join("%s %d" % x for x in codes.most_common()))
    menu = T.split(rom[T.off(T.MENU[0]):T.off(T.MENU[1])], T.MENU[0])
    code = [x for s, e in T.places() for x in T.split(rom[T.off(s):T.off(e)], s)]
    print("menu texts: %d, %d bytes; between routines: %d in %d blocks, %d bytes" % (
        len(menu), T.MENU[1] - T.MENU[0], len(code), len(T.places()), sum(e - s for s, e in T.places())))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("extract", "build", "verify", "stats", "manifest"))
    ap.add_argument("--rom", default=os.path.join(ROOT, "baserom.sfc"))
    ap.add_argument("--assets", default=os.path.join(os.environ.get("EVERMORE_ASSETS") or os.path.join(ROOT, "assets"), "text"))
    ap.add_argument("--build-dir", default=os.path.join(ROOT, "build", "text"))
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    try:
        if a.command == "extract":
            write_tree(read(a.rom), a.assets)
        elif a.command == "build":
            if not os.path.isdir(a.assets) or not os.listdir(a.assets):
                write_tree(read(a.rom), a.assets)
            out = os.path.join(a.build_dir, "assets", "text")
            os.makedirs(out, exist_ok=True)
            for name, data in T.Tree(a.assets).data.items():
                with open(os.path.join(out, name + ".bin"), "wb") as f:
                    f.write(data)
        elif a.command == "verify":
            rom, copy = read(a.rom), os.path.join(a.build_dir, "verify", "text")
            shutil.rmtree(copy, ignore_errors=True)
            write_tree(rom, copy, comments=False)
            tree = T.Tree(copy)
            bad = [n for n, s, size in T.ranges() if tree.data[n] != rom[T.off(s):T.off(s) + size]]
            moved = T.labels(rom) != T.labels(rom, tree)
            print("%d ranges, %d bytes: %s" % (len(tree.data), sum(map(len, tree.data.values())),
                                               "all as in the ROM" if not bad and not moved else "DIFFERENT: " + ", ".join(bad or ["labels"])))
            return int(bool(bad or moved))
        elif a.command == "stats":
            stats(read(a.rom))
        else:
            old = open(MANIFEST, encoding="utf-8").read() if os.path.isfile(MANIFEST) else ""
            if a.check:
                print("db/assets/text.txt: " + ("up to date" if old == manifest() else "old"))
                return int(old != manifest())
            with open(MANIFEST, "w", encoding="utf-8", newline="\n") as f:
                f.write(manifest())
    except C.TextError as e:
        raise SystemExit("error: %s" % e)
    return 0


if __name__ == "__main__":
    sys.exit(main())
