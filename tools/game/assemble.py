"""Builds a changed ROM from a copy of the generated source: for changes of the code.

    python tools/build.py --build-dir build/x                    once: generates the source
    python tools/game/assemble.py copy build/x build/code        copies the source and the data that it includes
    ... edit the files in build/code/src ...
    python tools/game/assemble.py build build/code               assembles and links build/code/evermore.sfc

`build` prints how many bytes differ from the original, or MATCH when none does. It assembles only what is older than its sources. The labels follow a
change of size, but nearly all banks are full (`python tools/modbuild.py --room`): what is added has to be taken away elsewhere in the same bank.
`python tools/build.py` must not be given the directory of the copy: it would write the original source over the changes.

For everything that has a file in assets/ there is `build.py --mod`; this one takes the data of build/x as they are.
"""
import argparse
import os
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tools"))
from snesdis import toolchain                   # noqa: E402
from snesdis.build import modbuild              # noqa: E402

NAME = "evermore"
INCLUDE = re.compile(r'^\s*\.include\s+"\.\./(src/[^"]+)"', re.M)


def copy(source, target):
    if not os.path.isdir(os.path.join(source, "src")):
        raise SystemExit("error: %s has no src/: run python tools/build.py --build-dir %s first" % (source, source))
    if os.path.exists(target):
        raise SystemExit("error: %s is there already" % target)
    for part in ("src", "groups", "assets"):
        shutil.copytree(os.path.join(source, part), os.path.join(target, part))
    print("edit the files in %s/src, then: python tools/game/assemble.py build %s" % (target, target))
    return 0


def units(tree):
    """-> [(file to assemble, files it consists of)] in link order: the groups that build.py made, then the files in none of them"""
    out, seen = [], set()
    folder = os.path.join(tree, "groups")
    for name in sorted(os.listdir(folder)):
        with open(os.path.join(folder, name), encoding="utf-8") as f:
            parts = INCLUDE.findall(f.read())
        seen.update(parts)
        out.append(("groups/" + name, parts))
    for at, _dirs, files in sorted(os.walk(os.path.join(tree, "src"))):
        for name in sorted(files):
            path = os.path.relpath(os.path.join(at, name), tree).replace("\\", "/")
            if path.endswith(".s") and path not in seen:
                out.append((path, [path]))
    return out


def build(tree):
    ca65, ld65 = toolchain.tool("ca65"), toolchain.tool("ld65")
    include = os.path.join(tree, "src", "include")
    common = max(os.path.getmtime(os.path.join(include, f)) for f in os.listdir(include))

    def assemble(unit):
        source, parts = unit
        target = "obj/" + os.path.splitext(source)[0] + ".o"
        path = os.path.join(tree, target)
        newest = max([common] + [os.path.getmtime(os.path.join(tree, p)) for p in parts])
        if os.path.exists(path) and os.path.getmtime(path) > newest:
            return target, None
        os.makedirs(os.path.dirname(path), exist_ok=True)
        r = subprocess.run([ca65, "--cpu", "65816", "-I", "src/include", "--bin-include-dir", ".", "-o", target, source], cwd=tree, capture_output=True, text=True)
        if r.returncode and os.path.exists(path):
            os.remove(path)
        return target, (r.stderr or r.stdout).strip() if r.returncode else ""

    with ThreadPoolExecutor() as pool:
        done = list(pool.map(assemble, units(tree)))
    errors = [text for _target, text in done if text]
    if errors:
        print("\n".join(errors[:10]))
        print("NOT BUILT: %d file(s) did not assemble" % len(errors))
        return 1
    rom = os.path.join(tree, NAME + ".sfc")
    if os.path.exists(rom):
        os.remove(rom)
    r = subprocess.run([ld65, "-C", "src/%s.cfg" % NAME, "-o", NAME + ".sfc"] + [target for target, _text in done], cwd=tree, capture_output=True, text=True)
    if r.returncode:
        if os.path.exists(rom):
            os.remove(rom)
        print("\n".join((r.stderr or r.stdout).strip().splitlines()[:20]))
        print("NOT BUILT: the parts do not fit together")
        return 1
    with open(rom, "rb") as f:
        data = bytearray(f.read())
    with open(os.path.join(ROOT, "baserom.sfc"), "rb") as f:
        original = f.read()
    modbuild.fix_checksum(data)
    with open(rom, "wb") as f:
        f.write(data)
    differ = sum(a != b for a, b in zip(data, original))
    print("%d file(s) assembled; %s: %s" % (sum(text is not None for _target, text in done), rom.replace("\\", "/"),
                                            "%d bytes differ from the original, the checksum in the header included" % differ if differ else "MATCH"))
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="command", required=True)
    p = sub.add_parser("copy")
    p.add_argument("source")
    p.add_argument("target")
    sub.add_parser("build").add_argument("tree")
    a = ap.parse_args()
    return copy(a.source, a.target) if a.command == "copy" else build(a.tree)


if __name__ == "__main__":
    sys.exit(main())
