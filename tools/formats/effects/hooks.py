"""What the generic tools ask the codec of the effect scripts (toolkit/snesdis/codec/registry.py)."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.append(HERE)

import effectfiles as E       # noqa: E402


def pointer_fields(rom):
    return E.pointer_fields(rom)


def edited_fields(address, data, tree):
    s = E.Script.read(os.path.join(tree, "effects"))
    return s.pointers if address == E.FIRST and s.data == data else None


def text_labels(rom, tree=None):
    """{label: address} of the scripts in the list of starts."""
    s = E.Script(E.extract(rom)[0]) if tree is None else E.Script.read(os.path.join(tree, "effects"))
    return {n: E.FIRST + at for n, at in s.places.items() if not n.startswith("L")}
