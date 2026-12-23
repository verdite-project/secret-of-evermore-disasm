"""What the generic tools ask the codec of the tables (toolkit/snesdis/codec/registry.py)."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.append(HERE)

import tablelib as T          # noqa: E402


def pointer_fields(rom):
    return [f for g in T.groups() if hasattr(g, "pointer_fields") for f in g.pointer_fields(rom)]


def text_labels(rom, tree=None):
    return {n: a for g in T.groups() if hasattr(g, "text_labels") for n, a in g.text_labels(rom).items()}
