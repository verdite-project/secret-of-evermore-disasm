"""What the generic tools ask the codec of the animation scripts (toolkit/snesdis/codec/registry.py)."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.append(HERE)

import animfiles as A         # noqa: E402


def pointer_fields(rom):
    return A.pointer_fields(rom)


def edited_fields(address, data, tree):
    t = A.Tree.read(os.path.join(tree, "animation"))
    name = next((n for n, start, _e in A.RANGES if start == address), None)
    if name is None or t.data[name] != data:
        return None
    return t.pointers[name]


def text_labels(rom, tree=None):
    """{label: address} of the scripts in the table of starts."""
    t = A.Tree(A.extract(rom)[0]) if tree is None else A.Tree.read(os.path.join(tree, "animation"))
    return {n: start + at for n, (start, at) in t.places.items()}
