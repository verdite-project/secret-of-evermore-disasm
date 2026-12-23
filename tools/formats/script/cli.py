"""The event scripts as editable text.

    python tools/formats/script/cli.py extract  [--rom baserom.sfc] [--assets assets/script]
    python tools/formats/script/cli.py build    [--build-dir build/script] [--assets assets/script]
    python tools/formats/script/cli.py verify   [--build-dir build/script] [--rom baserom.sfc]
    python tools/formats/script/cli.py stats    [--rom baserom.sfc]
    python tools/formats/script/cli.py manifest [--check] [--rom baserom.sfc]

extract   writes the asset tree (not tracked): tables.txt and one text file for each map.
build     makes the binaries named in db/assets/script.txt, under <build-dir>/assets/script/. A missing or empty asset
          tree is extracted first; an existing one is never changed.
verify    extracts into <build-dir>/verify/, builds from that copy and compares each range with the ROM.
stats     counts scripts, commands and bytes, what starts the scripts, and what nothing reaches.
manifest  writes db/assets/script.txt from the ROM (--check: only compares).

docs/script.md explains the language, docs/formats/script.md the files.
"""
import argparse
import collections
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, HERE)

import scriptlang as L        # noqa: E402
import scriptplan                 # noqa: E402
import scriptrom as S         # noqa: E402
import scriptfiles as T       # noqa: E402



def read(path):
    with open(path, "rb") as f:
        return f.read()


def write_tree(rom, directory):
    files, extractor = T.extract(rom)
    os.makedirs(directory, exist_ok=True)
    for name, text in files.items():
        with open(os.path.join(directory, name), "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
    return extractor


def build(assets, out):
    data = T.Tree(assets).build()
    os.makedirs(out, exist_ok=True)
    for name, b in data.items():
        path = os.path.join(out, name + ".bin")
        if not os.path.isfile(path) or read(path) != b:
            with open(path, "wb") as f:
                f.write(b)
    return data


def manifest_text(rom):
    r = S.Rom(rom)
    runs, _dead, _tails = plan.plan(r, S.walk(r))
    out = ["# Written by `python tools/formats/script/cli.py manifest`; docs/formats/script.md describes the codec.",
           "!build {python} tools/formats/script/cli.py build --build-dir {build}"]
    seen = collections.Counter()
    rows = [(0, r.table_end(), "tables")]
    for i, (a, b, maps) in enumerate(runs):
        name = "common" if i == 0 else "map_" + "_".join(sorted(maps))
        seen[name] += 1
        rows.append((a, b, name + ("_part%d" % seen[name] if seen[name] > 1 else "")))
    for a, b, name in rows:
        label = "Script" + "".join(w[:1].upper() + w[1:] for w in name.split("_"))
        at = S.address(a)
        out.append("%02X:%04X  +$%X  {build}/assets/script/%s.bin  label=%s" % (at >> 16, at & 0xFFFF, b - a, name, label))
    return "\n".join(out) + "\n"


def stats(rom):
    r = S.Rom(rom)
    w = S.walk(r)
    runs, dead, tails = plan.plan(r, w)
    total = sum(b - a for a, b, _m in runs)
    live = sum(c.next - c.at for c in w.commands.values())
    names = S.table_names(r)
    kinds = collections.Counter(n.split("_")[2] if n.startswith("map") else n.split("_")[0] for n in names)
    starts = {v for v, _n in S.entries(r)}
    called = {v for v, refs in w.refs.items() if any(k == "call" for k, _p in refs)} - starts
    print("tables: %d bytes; %d map records, %d with a script; %d scripts of areas (%d to step on, %d to look at, %d of no area), %d with a number" % (
        r.table_end(), S.MAPS, sum(map(bool, r.map_scripts)), r.split, kinds["step"], kinds["look"], kinds["area"], len(r.table) - r.split))
    print("scripts: %d places start one (%d different addresses), %d more are called by their address only" % (len(S.entries(r)), len(starts), len(called)))
    print("bytes: %d in %d files; %d in %d commands that can be reached, %d in %d places that nothing reaches" % (
        total, len(runs), live, len(w.commands), sum(b - a for a, b in dead), len(dead)))
    single = [(a, b) for a, b in dead if b - a == 1]
    jumps = [(a, b) for a, b in dead if b - a > 1 and L.decode(r.data, a).next == b and L.decode(r.data, a).number in (4, 5)]
    rest = sorted(set(dead) - set(single) - set(jumps))
    print("  not reached: %d times one `end`, %d times one `goto` (%d bytes), %d pieces with commands (%d bytes)" % (
        len(single), len(jumps), sum(b - a for a, b in jumps), len(rest), sum(b - a for a, b in rest)))
    print("behind the scripts, up to the end of their banks: %d bytes that are no scripts" % sum(b - a for a, b in tails))
    used = collections.Counter(c.number for c in w.commands.values())
    idle = ["%02X" % n for n, s in sorted(L.SPECS.items()) if "none" not in s.flags and not used[n]]
    print("commands: %d numbers in use; they work, but no script has them: %s" % (len(used), ", ".join(idle)))
    numbered = collections.Counter()
    for c in w.commands.values():
        for a in c.args:
            if isinstance(a, tuple) and a[0] == "to" and a[1] in ("num8", "num16", "script") and not S.nothing(c):
                numbered[S.table_index(a[1], a[2], r)] += 1
    print("scripts with a number that no script names: %s" % (", ".join("%03X" % (i - r.split) for i in range(r.split, len(names)) if not numbered[i]) or "none"))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("extract", "build", "verify", "stats", "manifest"))
    ap.add_argument("--rom", default=os.path.join(ROOT, "baserom.sfc"))
    ap.add_argument("--assets", default=os.path.join(os.environ.get("EVERMORE_ASSETS") or os.path.join(ROOT, "assets"), "script"))
    ap.add_argument("--build-dir", default=os.path.join(ROOT, "build", "script"))
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    try:
        if a.command == "extract":
            write_tree(read(a.rom), a.assets)
        elif a.command == "build":
            if not os.path.isdir(a.assets) or not os.listdir(a.assets):
                write_tree(read(a.rom), a.assets)
            build(a.assets, os.path.join(a.build_dir, "assets", "script"))
        elif a.command == "verify":
            rom, copy = read(a.rom), os.path.join(a.build_dir, "verify", "script")
            shutil.rmtree(copy, ignore_errors=True)
            e = write_tree(rom, copy)
            data = T.Tree(copy).build()
            bad = [r.name for r in e.ranges if data[r.name] != e.rom.data[r.start:r.end]]
            print("%d files, %d bytes: %s" % (len(data), sum(map(len, data.values())), "all as in the ROM" if not bad else "DIFFERENT: " + ", ".join(bad)))
            print("written with the number of the command: " + (", ".join("%s %d times" % x for x in sorted(e.exact.items())) or "none"))
            return int(bool(bad))
        elif a.command == "stats":
            stats(read(a.rom))
        else:
            new = manifest_text(read(a.rom))
            if a.check:
                same = os.path.isfile(S.MANIFEST) and open(S.MANIFEST, encoding="utf-8").read() == new
                print("db/assets/script.txt is " + ("what the ROM gives" if same else "different"))
                return int(not same)
            os.makedirs(os.path.dirname(S.MANIFEST), exist_ok=True)
            with open(S.MANIFEST, "w", encoding="utf-8", newline="\n") as f:
                f.write(new)
    except L.ScriptError as e:
        raise SystemExit("error: %s" % e)
    return 0


if __name__ == "__main__":
    sys.exit(main())
