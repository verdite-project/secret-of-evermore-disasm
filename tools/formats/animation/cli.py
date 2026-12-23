"""The animation scripts as editable text.

    python tools/formats/animation/cli.py extract  [--rom baserom.sfc] [--assets assets/animation]
    python tools/formats/animation/cli.py build    [--build-dir build/animation] [--assets assets/animation]
    python tools/formats/animation/cli.py verify   [--build-dir build/animation] [--rom baserom.sfc]
    python tools/formats/animation/cli.py stats    [--rom baserom.sfc]
    python tools/formats/animation/cli.py docs     [--check]

verify    extracts, builds and compares with the ROM.
stats     counts scripts, commands and bytes, and lists what nothing reaches and which commands no script has.
docs      writes the table of the commands into docs/formats/animation.md (--check: only compares).
"""
import argparse
import collections
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, HERE)

import animfiles as A         # noqa: E402

PAGE = os.path.join(ROOT, "docs", "formats", "animation.md")
MARK = "<!-- commands: python tools/formats/animation/cli.py docs -->\n"


def read(path):
    with open(path, "rb") as f:
        return f.read()


def write_tree(rom, directory):
    os.makedirs(directory, exist_ok=True)
    for name, text in A.extract(rom)[0].items():
        with open(os.path.join(directory, name), "w", encoding="utf-8", newline="\n") as f:
            f.write(text)


def stats(rom):
    _files, w = A.extract(rom)
    starts = A.starts(rom)
    size = sum(e - s for _n, s, e in A.RANGES)
    live = sum(c.next - c.at for c in w.commands.values())
    lists = sum(b - a for a, b, _k in A.TABLES)
    print("starts: %d in the table, %d different scripts" % (len(starts), len(set(starts))))
    print("bytes: %d in %d files; %d in %d commands that are reached; %d in %d lists of pictures; %d that nothing reaches" % (
        size, len(A.RANGES), live, len(w.commands), lists, len(A.TABLES), size - live - lists))
    print("jumps into the middle of a command: " + (", ".join("%s to %s" % (A.far(a), A.far(t)) for a, t in sorted(w.wild)) or "none"))
    used = collections.Counter(c.number for c in w.commands.values())
    print("commands no script has: " + ", ".join("%02X" % n for n in A.SPECS if not used[n]))
    pictures = {v for c in w.commands.values() for t, v, _p in c.args if t in ("frame", "frame24")}
    print("pictures: %d different ones, banks %s, highest address in a bank %04X" % (
        len(pictures), ", ".join("%02X" % b for b in sorted({p >> 16 for p in pictures})), max(p & 0xFFFF for p in pictures)))


def table():
    rows = ["| No. | In a file | Bytes behind the number | What it does |", "|---|---|---|---|"]
    last = None
    for n, s in sorted(A.SPECS.items()):
        if last and A.SPECS[last[0]].text == s.text and s.name == A.SPECS[last[0]].name:
            last[1] = n
            continue
        last = [n, n]
        rows.append([last, s])
    out = []
    for r in rows:
        if isinstance(r, str):
            out.append(r)
            continue
        (a, b), s = r
        name = "wait n" if (a, b) == (1, 0x1E) else A.name_of(s) + " " + ", ".join(p.name for p in s.params)
        types = " ".join("%s:%s%s" % (p.name, p.type, "x%d" % p.count if p.count > 1 else "") for p in s.params)
        out.append("| %s | `%s` | %s | %s |" % ("%02X" % a if a == b else "%02X-%02X" % (a, b), name.strip(), types, s.text))
    return "\n".join(out) + "\n"


def docs(check):
    with open(PAGE, encoding="utf-8") as f:
        text = f.read()
    head, _, rest = text.partition(MARK)
    old, sep, tail = rest.partition("\n\n")
    new = head + MARK + "\n".join(table().splitlines()) + (sep or "\n") + tail
    if check:
        print("docs/formats/animation.md: " + ("the table is up to date" if new == text else "the table is old"))
        return int(new != text)
    with open(PAGE, "w", encoding="utf-8", newline="\n") as f:
        f.write(new)
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("extract", "build", "verify", "stats", "docs"))
    ap.add_argument("--rom", default=os.path.join(ROOT, "baserom.sfc"))
    ap.add_argument("--assets", default=os.path.join(os.environ.get("EVERMORE_ASSETS") or os.path.join(ROOT, "assets"), "animation"))
    ap.add_argument("--build-dir", default=os.path.join(ROOT, "build", "animation"))
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    try:
        if a.command == "extract":
            write_tree(read(a.rom), a.assets)
        elif a.command == "build":
            if not os.path.isdir(a.assets) or not os.listdir(a.assets):
                write_tree(read(a.rom), a.assets)
            out = os.path.join(a.build_dir, "assets", "animation")
            os.makedirs(out, exist_ok=True)
            for name, data in A.Tree.read(a.assets).data.items():
                with open(os.path.join(out, name + ".bin"), "wb") as f:
                    f.write(data)
        elif a.command == "verify":
            rom, copy = read(a.rom), os.path.join(a.build_dir, "verify", "animation")
            shutil.rmtree(copy, ignore_errors=True)
            write_tree(rom, copy)
            data = A.Tree.read(copy).data
            bad = [n for n, s, e in A.RANGES if data[n] != rom[s & 0x3FFFFF:e & 0x3FFFFF]]
            print("%d files, %d bytes: %s" % (len(data), sum(map(len, data.values())), "all as in the ROM" if not bad else "DIFFERENT: " + ", ".join(bad)))
            return int(bool(bad))
        elif a.command == "stats":
            stats(read(a.rom))
        else:
            return docs(a.check)
    except A.AnimError as e:
        raise SystemExit("error: %s" % e)
    return 0


if __name__ == "__main__":
    sys.exit(main())
