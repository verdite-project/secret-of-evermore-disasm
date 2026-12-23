"""One cell, one name: the names of the event scripts (db/script/names.txt, names/*.txt) against those of the engine (db/global, db/modules).

    python tools/formats/script/cellnames.py [--list]

An error: a variable of the scripts that the engine calls something else, a field of an object that `struct Object` calls something else, a name that
stands for one cell in the scripts and for another in the engine. A part of an array or of a range of the engine may have a name of its own in the scripts,
and so may a bit. --list prints the cells that both sides name.
"""
import argparse
import glob
import os
import re

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))


def lines(*patterns):
    for pattern in patterns:
        for path in sorted(glob.glob(os.path.join(ROOT, *pattern.split("/")))):
            with open(path, encoding="utf-8") as f:
                for n, line in enumerate(f, 1):
                    yield "%s:%d" % (os.path.relpath(path, ROOT).replace("\\", "/"), n), line.rstrip("\n")


def engine_cells():
    """{address: (size, name, place)} of the RAM names in bank 7E."""
    out = {}
    for where, line in lines("db/global/ram.txt", "db/modules/*/ram.txt"):
        m = re.match(r"7E:([0-9A-Fa-f]{4})\s+(\$?)([0-9A-Fa-f]+)\s+(\w+)", line)
        if m:
            out[int(m[1], 16)] = int(m[3], 16 if m[2] else 10), m[4], where
    return out


def object_fields():
    out, inside = {}, False
    for _where, line in lines("db/global/structs.txt"):
        if line.startswith("struct "):
            inside = line.split()[1] == "Object"
        m = re.match(r"\s+\$([0-9A-Fa-f]+)\s+\S+\s+(\w+)", line)
        if inside and m:
            out[int(m[1], 16)] = m[2]
    return out


def script_names():
    """[(address or None, field or None, size, name, place)]"""
    for where, line in lines("db/script/names.txt", "db/script/names/*.txt"):
        m = re.match(r"\$([0-9A-Fa-f]{4})\s+[su](?:8|1(6))\s+(\w+)", line)
        if m:
            yield int(m[1], 16), None, 2 if m[2] else 1, m[3], where
        m = re.match(r"\+\$([0-9A-Fa-f]+)\s+(\w+)", line)
        if m:
            yield None, int(m[1], 16), 0, m[2], where


def check():
    cells, fields = engine_cells(), object_fields()
    names = {name: a for a, (_size, name, _where) in cells.items()}
    errors, both, seen = [], [], 0
    for a, field, size, name, where in script_names():
        seen += 1
        if a is None:
            if fields.get(field, name) != name:
                errors.append("%s: field +$%02X %s is Object::%s in db/global/structs.txt" % (where, field, name, fields[field]))
            continue
        if a in cells and cells[a][0] <= size:
            both.append((a, name))
            if cells[a][1] != name:
                errors.append("%s: $%04X %s is %s in %s" % (where, a, name, cells[a][1], cells[a][2]))
        elif names.get(name, a) != a:
            errors.append("%s: $%04X %s: the engine has this name for 7E:%04X (%s)" % (where, a, name, names[name], cells[names[name]][2]))
    if not (cells and fields and both):
        errors.append("cellnames: nothing to compare: %d cells, %d fields, %d names of scripts" % (len(cells), len(fields), seen))
    return errors, both


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--list", action="store_true")
    a = ap.parse_args()
    errors, both = check()
    if a.list:
        for address, name in sorted(both):
            print("$%04X %s" % (address, name))
    print("\n".join(errors + ["%d cells with a name on both sides, %d errors" % (len(both), len(errors))]))
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
