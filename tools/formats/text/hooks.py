"""What the generic tools ask the codec of the texts (toolkit/snesdis/codec/registry.py)."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.append(HERE)

import textfiles as T         # noqa: E402

_trees = {}


def tree_of(directory):
    stamp = tuple(sorted((e.name, e.stat().st_mtime_ns, e.stat().st_size) for e in os.scandir(directory)))
    if _trees.get(directory, (None,))[0] != stamp:
        _trees[directory] = stamp, T.Tree(directory)
    return _trees[directory][1]


def edited_fields(address, data, tree):
    """No range holds an address the linker has to know: the directory counts from C0:0000, and the banks it names keep their place."""
    return []


def text_labels(rom, tree=None):
    return T.labels(rom, None if tree is None else tree_of(os.path.join(tree, "text")))
