"""What the generic tools ask the graphics codec (toolkit/snesdis/codec/registry.py)."""
import glob
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.dirname(HERE), HERE):
    if _p not in sys.path:
        sys.path.append(_p)

import gfxfiles as F          # noqa: E402
import gfxlayout as L         # noqa: E402
import romdata as R           # noqa: E402

padding = 0xFF
_trees = {}


def pointer_fields(rom):
    out = []
    for which, info in L.LISTS.items():
        form = "ptr24" if info.bank is None else "ptr16"
        for number in range(info.count):
            entry = L.entry(rom, which, number)
            if entry:
                out.append((info.address + 3 * number, entry[0], "gfx: list of pictures", form))
    return out


def tree_of(directory):
    stamp = tuple((os.path.join(d, f), os.stat(os.path.join(d, f)).st_mtime_ns) for d, _s, files in sorted(os.walk(directory)) for f in sorted(files))
    maps = glob.glob(os.path.join(os.path.dirname(directory), "maps", "*", "map.txt"))      # they tell which tiles are animated
    stamp += tuple((f, os.stat(f).st_mtime_ns) for f in sorted(maps))
    if _trees.get(directory, (None,))[0] != stamp:
        _trees[directory] = stamp, F.Tree(directory)
    return _trees[directory][1]


def edited_fields(address, data, tree):
    name = next((r.name for r in L.ranges() if r.address == address), None)
    if name is None:
        return None
    return tree_of(os.path.join(tree, "gfx")).lists.get(name, [])


def text_labels(rom, tree=None):
    """The numbered pictures have no labels; the other ranges begin with theirs and keep their size."""
    return {}
