"""The files of the texts <-> the ranges of the ROM. docs/formats/text.md describes both.

Script texts lie one behind the other in the lower halves of C0 to C3, in the order of their numbers; the directory at D1:D000 has 3 bytes for
each: bits 0-14 address, 15-22 bank - $C0, 23 packed. The makers' tool wrote a text as it is, packed it on the same place, and went on
behind it when packing did not make it longer, else behind a second copy. That gives every byte back, also those behind the last text of a bank.
"""
import os
import re

import textcode as C
import textfonts as F
import textpack as P

HERE = os.path.dirname(os.path.abspath(__file__))

BANKS = ((0xC00000, 0x8000), (0xC10000, 0x8000), (0xC20000, 0x8000), (0xC30000, 0x2DB4))
DIRECTORY, NUMBER_OF_TEXTS = 0xD1D000, 3002
PER_FILE = 250
LARGEST = 0x400                                  # bytes of textBuffer (7F:D81E)
# parts of the dictionary: name, start, size
PARTS = (("pairs", 0xD1F32E, 0x80), ("letters", 0xD1F3AE, 0x40), ("short_offsets", 0xD1F3EE, 0x7E), ("long_offsets", 0xD1F46C, 0x200),
         ("short_words", 0xD1F66C, 0x169), ("long_words", 0xD1F7D5, 0x6B3))
MENU = (0xC460AE, 0xC4781D)
FONTS = (("font_normal", 0xC40000), ("font_small", 0xC40C82))
# The font at C4:0000 is three ranges: bytes 0-1, byte 2, the rest. Routines read fields of a record with `lda f:$C40002,x` and the address of the
# record in X; the toolkit takes C4:0000 and C4:0002 for lists of addresses, and such a list is never longer than the range it starts in.
PIECES = (("font_normal_0", 0, 2), ("font_normal_2", 2, 3), ("font_normal", 3, F.SIZE))


def off(a):
    return a & 0x3FFFFF


def places():
    """[(start, end)] of the texts between routines."""
    out = []
    for line in open(os.path.join(HERE, "places.txt"), encoding="utf-8"):
        m = re.match(r"(..):(....)-(....)$", line.strip())
        if m:
            bank = int(m[1], 16) << 16
            out.append((bank | int(m[2], 16), bank | int(m[3], 16)))
    return out


def ranges():
    """[(name, start, size)]"""
    out = [("bank_%02X" % (a >> 16), a, n) for a, n in BANKS]
    out += [("directory", DIRECTORY, 3 * NUMBER_OF_TEXTS), *PARTS, ("menu", MENU[0], MENU[1] - MENU[0])]
    out += [(n, FONTS[0][1] + i, e - i) for n, i, e in PIECES] + [(*FONTS[1], F.SIZE)]
    out += [("code_%06X" % s, s, e - s) for s, e in places()]
    return out


# --------------------------------------------------------------------------------------------------------------------
# ROM -> texts

def dictionary(rom):
    b = {n: rom[off(a):off(a) + size] for n, a, size in PARTS}

    def words(offsets, data):
        starts = [int.from_bytes(offsets[i:i + 2], "little") for i in range(0, len(offsets), 2)]
        return [data[s:data.index(0, s)] for s in starts]
    return P.Dictionary(b["letters"], [b["pairs"][i:i + 2] for i in range(0, 128, 2)], words(b["short_offsets"], b["short_words"]),
                        words(b["long_offsets"], b["long_words"]))


def script_texts(rom, words=None):
    """The script texts by number, unpacked."""
    words, out = words or dictionary(rom), []
    for i in range(NUMBER_OF_TEXTS):
        v = int.from_bytes(rom[off(DIRECTORY) + 3 * i:off(DIRECTORY) + 3 * i + 3], "little")
        p = off(0xC00000 + ((v >> 15 & 0xFF) << 16) + (v & 0x7FFF))
        out.append(words.unpack(rom, p)[0] if v >> 23 else rom[p:rom.index(0, p)])
    return out


def split(data, start):
    """[(address, text)] of a block of texts that end with 0."""
    if data[-1]:
        raise C.TextError("the texts at %06X do not end with a 0" % start)
    out, p = [], 0
    for t in data[:-1].split(b"\0"):
        out.append((start + p, t))
        p += len(t) + 1
    return out


def far(a):
    return "%02X:%04X" % (a >> 16, a & 0xFFFF)


# --------------------------------------------------------------------------------------------------------------------
# where a text goes

def as_made(items):
    """The makers' way. items: [(text, bytes stored, packed)] -> ([bytes of each bank], [(bank, offset)]), or None without room."""
    banks, where, now, data = [], [], 0, bytearray()
    for text, b, packed in items:
        size = len(b) if packed else 2 * len(b)
        if len(data) + size > 0x8000:
            banks.append(bytes(data + (text + b"\0" + bytes(0x8000))[:0x8000 - len(data)]))
            now, data = now + 1, bytearray()
        where.append((now, len(data)))
        data += b if packed else b + b
    banks.append(bytes(data))
    if len(banks) > len(BANKS) or any(len(b) > n for b, (_a, n) in zip(banks, BANKS)):
        return None
    return banks, where


def close(items):
    """The way that wastes nothing: each text once, equal ones share a place, no byte between them."""
    free, data, seen, where, missing = [n for _a, n in BANKS], [bytearray() for _b in BANKS], {}, [], 0
    for _text, b, packed in items:
        b = b[:-1] if packed else b
        if (b, packed) not in seen:
            k = next((k for k, n in enumerate(free) if len(b) <= n), None)
            if k is None:
                missing += len(b)
                continue
            seen[b, packed] = k, len(data[k])
            data[k] += b
            free[k] -= len(b)
        where.append(seen[b, packed])
    if missing:
        raise C.TextError("the script texts are %d bytes too long for the banks C0 to C3" % missing)
    return [bytes(d) for d in data], where


def place(texts, words):
    """([bytes of the banks], bytes of the directory)"""
    items = [(t, *P.stored(t, words)) for t in texts]
    banks, where = as_made(items) or close(items)
    table = bytearray()
    for (_t, _b, packed), (k, at) in zip(items, where):
        table += (packed << 23 | (BANKS[k][0] - 0xC00000 >> 16) << 15 | at).to_bytes(3, "little")
    banks += [b""] * (len(BANKS) - len(banks))
    return [b + bytes(n - len(b)) for b, (_a, n) in zip(banks, BANKS)], bytes(table)


# --------------------------------------------------------------------------------------------------------------------
# files

TEXTS = """; The texts of the event scripts, by number. docs/formats/text.md: the codes in braces, how long a text may be.
; A line with a semicolon in front is a comment; those here say which scripts show the text.
"""
MENU_HEAD = """; Names of weapons, items, formulas, persons and monsters, and the lines that explain them. docs/formats/text.md
; The number is only a name; the order is that of the ROM. A comment says which lists have the text.
"""
CODE_HEAD = """; Texts that stand between the routines that show them, by address. docs/formats/text.md
"""
WORDS_HEAD = """; What the packed script texts consist of: docs/formats/text.md. 64 letters and 64 pairs (a byte each), 63 short words (a byte), 256 long
; words (two bytes). The packer takes the longest word that fits; a change here gives other packed texts, but the same texts.
"""


def entry(kind, name, text, notes):
    return "\n".join(["; " + n for n in notes] + ["%s %s" % (kind, name)] + C.lines(text)) + "\n"


def extract(rom, notes=None):
    """{file name: text}. notes(kind, key) -> lines of comment."""
    notes = notes or (lambda _kind, _key: [])
    words = dictionary(rom)
    texts = script_texts(rom, words)
    out = {}
    for first in range(0, len(texts), PER_FILE):
        some = range(first, min(first + PER_FILE, len(texts)))
        out["texts_%04d.txt" % first] = "\n".join([TEXTS] + [entry("text", i, texts[i], notes("text", i)) for i in some])
    menu = split(rom[off(MENU[0]):off(MENU[1])], MENU[0])
    out["menu.txt"] = "\n".join([MENU_HEAD] + [entry("menu", i, t, notes("address", a)) for i, (a, t) in enumerate(menu)])
    code = [x for s, e in places() for x in split(rom[off(s):off(e)], s)]
    out["code.txt"] = "\n".join([CODE_HEAD] + [entry("code", far(a), t, notes("address", a)) for a, t in code])
    quoted = lambda kind, items: ["", *('%s "%s"' % (kind, C.show(x, False).replace("\n", "{code 0A}")) for x in items)]          # noqa: E731
    out["words.txt"] = "\n".join([WORDS_HEAD.rstrip("\n")] + quoted("letter", [bytes((b,)) for b in words.letters]) + quoted("pair", words.pairs) +
                                 quoted("short", words.short) + quoted("long", words.long)) + "\n"
    for name, a in FONTS:
        out[name + ".txt"] = F.show(rom[off(a):off(a) + F.SIZE])
    return out


class Tree:
    """A directory of files, built. data: {name of the range: bytes}; labels: {name: (range, offset)}."""

    def __init__(self, directory):
        path = lambda name: os.path.join(directory, name + ".txt")                    # noqa: E731
        self.words = self._words(path("words"))
        self.texts = []
        for name in sorted(n for n in os.listdir(directory) if re.fullmatch(r"texts_\d+\.txt", n)):
            for _k, number, t, line in C.read_entries(os.path.join(directory, name), ("text",)):
                where = "%s:%d: " % (os.path.join(directory, name), line)
                if number != str(len(self.texts)):
                    raise C.TextError("%stext %s, but number %d comes next" % (where, number, len(self.texts)))
                if len(t) >= LARGEST:
                    raise C.TextError("%stext %s has %d bytes, %d fit into the buffer" % (where, number, len(t), LARGEST - 1))
                self.texts.append(t)
        if len(self.texts) < NUMBER_OF_TEXTS or len(self.texts) > 0xFFFF // 3:
            raise C.TextError("%s: %d script texts; the scripts name %d" % (directory, len(self.texts), NUMBER_OF_TEXTS))
        banks, table = place(self.texts, self.words)
        self.data = {"bank_%02X" % (a >> 16): b for (a, _n), b in zip(BANKS, banks)}
        self.data["directory"] = table
        self.data["pairs"], self.data["letters"] = self.words.pair_bytes(), self.words.letters
        for kind in ("short", "long"):
            self.data[kind + "_offsets"], self.data[kind + "_words"] = P.Dictionary.word_bytes(getattr(self.words, kind))
        self.labels = {}
        self._block("menu", [("Menu_" + n, t) for _k, n, t, _l in C.read_entries(path("menu"), ("menu",))])
        self._code(path("code"))
        for name, _a in FONTS:
            self.data[name] = F.parse(path(name))
        font = self.data[FONTS[0][0]]
        self.data.update((n, font[i:e]) for n, i, e in PIECES)

    @staticmethod
    def _words(path):
        got = {"letter": [], "pair": [], "short": [], "long": []}
        with open(path, encoding="utf-8-sig") as f:
            for n, line in enumerate(f, 1):
                line = line.strip()
                m = re.fullmatch(r'(\w+) "(.*)"', line)
                if not line or line[0] == ";":
                    continue
                if not m or m[1] not in got:
                    raise C.TextError("%s:%d: cannot read `%s`" % (path, n, line))
                try:
                    got[m[1]].append(C.parse(m[2]))
                except C.TextError as e:
                    raise C.TextError("%s:%d: %s" % (path, n, e))
        if any(len(x) != 1 for x in got["letter"]):
            raise C.TextError("%s: a letter is one byte" % path)
        try:
            return P.Dictionary(b"".join(got["letter"]), got["pair"], got["short"], got["long"])
        except P.PackError as e:
            raise C.TextError("%s: %s" % (path, e))

    def _block(self, name, items):
        data = bytearray()
        for label, t in items:
            if label in self.labels:
                raise C.TextError("%s: %s twice" % (name, label))
            if 0 in t:
                raise C.TextError("%s: a 0 inside of %s" % (name, label))
            self.labels[label] = name, len(data)
            data += t + b"\0"
        self.data[name] = bytes(data)

    def _code(self, path):
        have = {n: t for _k, n, t, _l in C.read_entries(path, ("code",))}
        starts = {a: s for s, e in places() for a in range(s, e)}
        blocks = {s: [] for s, _e in places()}
        for n, t in have.items():
            m = re.fullmatch(r"([0-9A-F]{2}):([0-9A-F]{4})", n)
            a = int(m[1] + m[2], 16) if m else None
            if a not in starts:
                raise C.TextError("%s: no text stands at %s" % (path, n))
            blocks[starts[a]].append(("Code_%06X" % a, t))
        for s, items in blocks.items():
            self._block("code_%06X" % s, items)


def labels(rom, tree=None):
    """{label: address} of the texts that other data and code points to."""
    if tree is not None:
        start = {n: a for n, a, _s in ranges()}
        return {n: start[r] + at for n, (r, at) in tree.labels.items()}
    out = {"Menu_%d" % i: a for i, (a, _t) in enumerate(split(rom[off(MENU[0]):off(MENU[1])], MENU[0]))}
    out.update(("Code_%06X" % a, a) for s, e in places() for a, _t in split(rom[off(s):off(e)], s))
    return out
