"""What the generic tools ask the codec of the fights' numbers (toolkit/snesdis/codec/registry.py)."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.append(HERE)

import stattables as T        # noqa: E402


def pointer_fields(rom):
    return T.pointer_fields(rom)


def edited_fields(address, data, tree):
    t = T.Tree.read(os.path.join(tree, "stats"))
    name = next((n for n, start, _s, _l in T.RANGES if start == address), None)
    if name is None or t.data[name] != data:
        return None
    return t.pointers[name]
