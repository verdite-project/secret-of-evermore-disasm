"""What the generic tools ask the codec of the maps (toolkit/snesdis/codec/registry.py)."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.dirname(HERE), HERE):
    if _p not in sys.path:
        sys.path.append(_p)

import maprecord as M         # noqa: E402
import maptree as T           # noqa: E402

padding = 0xFF
_trees = {}


def pointer_fields(rom):
    return [(M.TABLE + 4 * n, M.address(rom, n), "maps: list of maps", "ptr24") for n in range(M.COUNT)]


def tree_of(directory):
    """The Tree of a directory; read again when a file has changed."""
    files = [os.path.join(d, f) for d, _s, names in sorted(os.walk(directory)) for f in sorted(names) if not f.endswith(".png")]
    files.append(os.path.join(os.path.dirname(directory), "script", "tables.txt"))
    stamp = tuple((f, os.stat(f).st_mtime_ns) for f in files if os.path.isfile(f))
    if _trees.get(directory, (None,))[0] != stamp:
        _trees[directory] = stamp, T.Tree(directory)
    return _trees[directory][1]


def edited_fields(address, data, tree):
    name = next((r.name for r in T.ranges() if r.address == address), None)
    if name is None:
        return None
    return tree_of(os.path.join(tree, "maps")).fields.get(name, [])


def text_labels(rom, tree=None):
    """A map has no label: only the list leads to it."""
    return {}
