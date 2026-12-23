"""What the generic tools ask the codec of the sound data (toolkit/snesdis/codec/registry.py)."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.append(HERE)

import soundcli as cli          # noqa: E402
import soundlayout as L          # noqa: E402
import soundmodel as M           # noqa: E402
import soundnames as names       # noqa: E402

_trees = {}


def _built(directory):
    """(bytes of the data, pointers, {object: position}) of an asset tree; read again when a file has changed."""
    stamp = tuple((os.path.join(d, f), os.stat(os.path.join(d, f)).st_mtime_ns) for d, _s, files in sorted(os.walk(directory)) for f in sorted(files))
    if _trees.get(directory, (None,))[0] != stamp:
        _trees[directory] = stamp, cli.read_tree(directory).build()[:3]
    return _trees[directory][1]


def pointer_fields(rom):
    _data, pointers, _pos, _info = M.parse(rom).build()
    packs = L.linear(L.DATA) + 3 + 3 * L.PACKS
    return [(L.address(at), L.address(to), "sound: " + ("table of packs" if at < packs else "upload block"), "ptr24") for at, to in pointers]


def _chunk(pos):
    """Position in the stream -> (start of its range, offset in it, positions of the range)."""
    for _n, a, s in L.data_ranges():
        if pos < s:
            return a, pos, s
        pos -= s
    raise ValueError(pos)


def edited_fields(address, data, tree):
    if address not in [a for _n, a, _s in L.data_ranges()]:
        return None
    _data, pointers, _pos = _built(os.path.join(tree, "sound"))
    out = []
    for at, to in pointers:
        start, offset, _size = _chunk(at)
        if start == address:
            out.append((offset, _chunk(to)[:2], "ptr24"))
    return out


def text_labels(rom, tree=None):
    """{label: address} of all objects."""
    old = names.labels(M.parse(rom).build()[2])
    if tree is None:
        return {n: L.address(p) for n, p in old.items()}
    out = {}
    for name, pos in names.labels(_built(os.path.join(tree, "sound"))[2]).items():
        if name in old:
            # a label stays in its source file: only the codec's own pointers go to objects, and they give their goals
            # themselves (edited_fields)
            start, _offset, size = _chunk(old[name])
            low = L.linear(start)
            out[name] = L.address(min(max(pos, low), low + size - 1))
    return out


def label_file(rom):
    return names.label_file(rom)
