"""What the groups of tables share: places in the ROM, names of things, reading of the files.

A group is a module group_<name>.py in this directory; cli.py and hooks.py find it, there is no list to change. It has

    FILE                        name of its file in assets/tables/
    RANGES                      [(name of the built file, SNES address, size, label or None)]
    extract(rom) -> str         the file
    build(text) -> {name: bytes}            one entry for each range; raises TableError(line number, what is wrong)
    pointer_fields(rom)         optional: [(address, form)] of addresses inside the ranges (docs/formats/README.md)
    text_labels(rom)            optional: {name: address} of places inside the ranges that others point to
"""
import importlib
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.normpath(os.path.join(HERE, "..", ".."))

RING_ENTRIES = 0xCE8000                           # words -> records whose first word is the name (bank C4)
ITEM_RINGS, EQUIPMENT_RINGS, INGREDIENT_RINGS = 0xC45AAE, 0xC45ABE + 2, 0xC45B10       # words: offset of the ring entry
GOODS_NAMES, CHARM_NAMES = 0xCCBC00, 0xCCBC1A     # words: name in bank C4
ITEMS, EQUIPMENT, INGREDIENTS, GOODS, CHARMS = 8, 40, 22, 13, 20


class TableError(ValueError):
    def __init__(self, line, what):
        super().__init__("line %d: %s" % (line, what))


def off(a):
    return a & 0x3FFFFF


def word(rom, a):
    return int.from_bytes(rom[off(a):off(a) + 2], "little")


def show_text(rom, a):
    """A menu text as the files of the codec `text` write it."""
    sys.path.append(os.path.join(TOOLS, "formats", "text"))
    import textcode
    return textcode.show(rom[off(a):rom.index(b"\0", off(a))])


def ring_name(rom, entry):
    return show_text(rom, 0xC40000 | word(rom, 0xCE0000 | word(rom, RING_ENTRIES + entry)))


def shop_name(rom, n):
    """What a number of shop_add means: 0-7 an item, 8-$2F equipment, from $30 on an ingredient."""
    if n < ITEMS:
        return ring_name(rom, word(rom, ITEM_RINGS + 2 * n))
    if n < ITEMS + EQUIPMENT:
        return ring_name(rom, word(rom, EQUIPMENT_RINGS + 2 * (n - ITEMS)))
    return ring_name(rom, word(rom, INGREDIENT_RINGS + 2 * (n - ITEMS - EQUIPMENT)))


def good_name(rom, n):
    return show_text(rom, 0xC40000 | word(rom, GOODS_NAMES + 2 * n))


def rows(text):
    """(line number, [words]) of the lines that say something; ';' starts a comment."""
    for i, line in enumerate(text.splitlines(), 1):
        fields = line.split(";")[0].split()
        if fields:
            yield i, fields


def number(line, s, low, high):
    try:
        v = int(s[1:], 16) if s.startswith("$") else int(s)
    except ValueError:
        raise TableError(line, "%r is not a number" % s) from None
    if not low <= v <= high:
        raise TableError(line, "%s is not in %d-%d" % (s, low, high))
    return v


def groups():
    if HERE not in sys.path:
        sys.path.append(HERE)
    return [importlib.import_module(f[:-3]) for f in sorted(os.listdir(HERE)) if f.startswith("group_") and f.endswith(".py")]
