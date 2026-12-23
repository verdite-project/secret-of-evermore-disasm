"""The effect scripts (formulas, helpers, items, spells) as editable text.

    python tools/formats/effects/cli.py extract  [--rom baserom.sfc] [--assets assets/effects]
    python tools/formats/effects/cli.py build    [--build-dir build/effects] [--assets assets/effects]
    python tools/formats/effects/cli.py verify   [--build-dir build/effects] [--rom baserom.sfc]
    python tools/formats/effects/cli.py stats    [--rom baserom.sfc]
    python tools/formats/effects/cli.py docs     [--check]

verify    extracts, builds and compares with the ROM.
stats     counts scripts, commands and bytes, and lists what nothing reaches and which commands no script has.
docs      writes the tables of commands and scripts into docs/formats/effects.md (--check: only compares).
"""
import argparse
import collections
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, HERE)

import effectfiles as E       # noqa: E402

PAGE = os.path.join(ROOT, "docs", "formats", "effects.md")
MARK = "<!-- commands: python tools/formats/effects/cli.py docs -->\n"


def read(path):
    with open(path, "rb") as f:
        return f.read()


def write_tree(rom, directory):
    os.makedirs(directory, exist_ok=True)
    with open(os.path.join(directory, E.FILE), "w", encoding="utf-8", newline="\n") as f:
        f.write(E.extract(rom)[0])


def stats(rom):
    text, w = E.extract(rom)
    live = sum(c.next - c.at for c in w.commands.values())
    used = collections.Counter(c.number for c in w.commands.values())
    print("scripts: %d in the list, %d different ones" % (E.START_COUNT, len(set(E.starts(rom)))))
    print("bytes: %d; %d in %d commands that are reached; %d that nothing reaches" % (E.END - E.FIRST, live, len(w.commands), E.END - E.FIRST - live))
    print("addresses in them: %d" % len(E.Script(text).pointers))
    print("commands no script has: " + (", ".join("%d %s" % (n, s.name) for n, s in E.SPECS.items() if not used[n]) or "none"))
    print("scripts nobody starts: " + (", ".join(str(n) for n in range(E.START_COUNT) if n not in E.users(rom)) or "none"))


def table():
    out = ["| No. | In a file | Types | Turn | What it does |", "|---|---|---|---|---|"]
    for n, s in sorted(E.SPECS.items()):
        types = " ".join("%s:%s%s" % (p.name, p.type, "x%d" % p.count if p.count > 1 else "") for p in s.params)
        order = [f for f in ("end", "end?", "wait", "turn", "turn?", "again") if f in s.flags]
        out.append("| %d | `%s` | %s | %s | %s |" % (n, (s.name + " " + ", ".join(p.name for p in s.params)).strip(), types, " ".join(order), s.text))
    return "\n".join(out)


def docs(check):
    with open(PAGE, encoding="utf-8") as f:
        text = f.read()
    head, _, rest = text.partition(MARK)
    _old, sep, tail = rest.partition("\n\n")
    new = head + MARK + table() + (sep or "\n") + tail
    if check:
        print("docs/formats/effects.md: " + ("the table is up to date" if new == text else "the table is old"))
        return int(new != text)
    with open(PAGE, "w", encoding="utf-8", newline="\n") as f:
        f.write(new)
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("extract", "build", "verify", "stats", "docs"))
    ap.add_argument("--rom", default=os.path.join(ROOT, "baserom.sfc"))
    ap.add_argument("--assets", default=os.path.join(os.environ.get("EVERMORE_ASSETS") or os.path.join(ROOT, "assets"), "effects"))
    ap.add_argument("--build-dir", default=os.path.join(ROOT, "build", "effects"))
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    try:
        if a.command == "extract":
            write_tree(read(a.rom), a.assets)
        elif a.command == "build":
            if not os.path.isfile(os.path.join(a.assets, E.FILE)):
                write_tree(read(a.rom), a.assets)
            out = os.path.join(a.build_dir, "assets", "effects")
            os.makedirs(out, exist_ok=True)
            with open(os.path.join(out, "scripts.bin"), "wb") as f:
                f.write(E.Script.read(a.assets).data)
        elif a.command == "verify":
            rom, copy = read(a.rom), os.path.join(a.build_dir, "verify", "effects")
            shutil.rmtree(copy, ignore_errors=True)
            write_tree(rom, copy)
            data = E.Script.read(copy).data
            same = data == rom[E.FIRST & 0x3FFFFF:E.END & 0x3FFFFF]
            print("1 file, %d bytes: %s" % (len(data), "all as in the ROM" if same else "DIFFERENT"))
            return int(not same)
        elif a.command == "stats":
            stats(read(a.rom))
        else:
            return docs(a.check)
    except E.EffectError as e:
        raise SystemExit("error: %s" % e)
    return 0


if __name__ == "__main__":
    sys.exit(main())
