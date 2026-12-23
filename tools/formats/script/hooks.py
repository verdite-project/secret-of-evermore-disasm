"""What the generic tools ask the codec of the event scripts (toolkit/snesdis/codec/registry.py)."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.append(HERE)

import scriptlang as L        # noqa: E402
import scriptrom as S         # noqa: E402
import scriptfiles as T       # noqa: E402

_trees = {}


def far_pointers(rom):
    """[(linear address of the pointer, linear address of its target, what it is)] of the ROM."""
    r = S.Rom(rom)
    h = r.header
    out = [(12, h.startup, "script at the start of the game")]
    out += [(h.maps + 5 * i + 2, v, "script on entering a map") for i, v in enumerate(r.map_scripts) if v]
    out += [(h.table + 3 * i, v, "table of scripts") for i, v in enumerate(r.table)]
    for f in S.ranges():
        p = f.start
        while f.start and p < f.end:
            c = L.decode(r.data, p)
            p = c.next
            params = L.SPECS[c.number].params
            if params and params[-1].type == "far":
                out.append((p - 3, c.args[-1][2], "script: " + L.SPECS[c.number].name))
    return out


def pointer_fields(rom):
    return [(S.address(a), S.address(t), why, T.FORM) for a, t, why in far_pointers(rom)]


def tree_of(directory):
    """The Tree of a directory, built; read again when a file has changed."""
    stamp = tuple(sorted((e.name, e.stat().st_mtime_ns, e.stat().st_size) for e in os.scandir(directory)))
    if _trees.get(directory, (None,))[0] != stamp:
        t = T.Tree(directory)
        t.data = t.build()
        _trees[directory] = stamp, t
    return _trees[directory][1]


def edited_fields(address, data, tree):
    t = tree_of(os.path.join(tree, "script"))
    r = S.find(t.ranges, S.linear(address))
    if r is None or r.start != S.linear(address) or t.data[r.name] != data:
        return None
    return [(at, (S.address(start), offset), T.FORM) for at, (start, offset) in t.pointers(r.name)]


def text_labels(rom, tree=None):
    """{label: address} of the scripts that a table names."""
    if tree is None:
        return {n: S.address(v) for v, n in S.entries(S.Rom(rom))}
    t = tree_of(os.path.join(tree, "script"))
    return {n: S.address(t.start[f]) + at for n, (f, at) in t.where.items()}
