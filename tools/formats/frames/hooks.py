"""What the generic tools ask the codec of the frames (toolkit/snesdis/codec/registry.py). A frame holds numbers of pictures and no address."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.dirname(HERE), HERE):
    if _p not in sys.path:
        sys.path.append(_p)

import framefiles as F        # noqa: E402
import romdata as R           # noqa: E402

padding = 0xFF


def edited_fields(address, data, tree):
    return [] if any(r.address == address for r in F.ranges()) else None


def text_labels(rom, tree=None):
    """{name of a frame: address}: the scripts and the code name frames in the middle of a range."""
    if tree is None:
        places = {f.address: f.address for list_ in F.contents().values() for f in list_ if isinstance(f, F.Frame)}
    else:
        places = F.Tree(os.path.join(tree, "frames")).places
    return {R.snes(name): at for name, at in places.items()}
