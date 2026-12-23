"""The packing of the script texts (Text_Unpack, CC:CD84). The packer takes no choice of its own from the files.

Words first, from left to right: at each place the longest word of both lists that fits, but never directly behind another word. What
is left between them, again from left to right: a pair, else a letter, else the byte itself; such bytes that follow each other are one run.
"""
import re

LETTER, RUN, PAIR, LONG, SHORT = 0x00, 0x40, 0x80, 0xC0, 0xC0


class PackError(Exception):
    pass


class Dictionary:
    """letters: 64 bytes; pairs: 64 of 2 bytes; short: 63 words (one byte each); long: 256 words (two bytes)."""

    def __init__(self, letters, pairs, short, long):
        for what, got, want in (("letters", letters, 64), ("pairs", pairs, 64), ("short words", short, 63), ("long words", long, 256)):
            if len(got) != want:
                raise PackError("%d %s, there must be %d" % (len(got), what, want))
        if any(len(p) != 2 for p in pairs) or any(not w or 0 in w for w in short + long):
            raise PackError("a pair has two bytes, a word at least one and no 0")
        self.letters, self.pairs, self.short, self.long = bytes(letters), list(pairs), list(short), list(long)
        self.letter_of = {b: LETTER | i for i, b in reversed(list(enumerate(self.letters)))}
        self.pair_of = {p: PAIR | i for i, p in reversed(list(enumerate(self.pairs)))}
        self.word_of = {w: bytes((LONG, i)) for i, w in reversed(list(enumerate(self.long)))}
        self.word_of.update((w, bytes((SHORT + 1 + i,))) for i, w in reversed(list(enumerate(self.short))))
        self.words = re.compile(b"|".join(re.escape(w) for w in sorted(self.word_of, key=len, reverse=True)), re.S)

    # ---- bytes of the parts, as the ROM has them

    def pair_bytes(self):
        return b"".join(self.pairs)

    @staticmethod
    def word_bytes(words):
        """(offset of each word, the words, each with a 0)"""
        offsets, data = bytearray(), bytearray()
        for w in words:
            offsets += len(data).to_bytes(2, "little")
            data += w + b"\0"
        return bytes(offsets), bytes(data)

    # ---- one text

    def unpack(self, data, p):
        """(the text without the 0 at its end, address behind it)"""
        out = bytearray()
        while True:
            b = data[p]
            p += 1
            if b > SHORT:
                out += self.short[b - SHORT - 1]
                continue
            if b == LONG:
                out += self.long[data[p]]
                p += 1
                continue
            if b < RUN:
                out.append(self.letters[b])
            elif b < PAIR:
                out += data[p:p + (b & 0x3F)]
                p += b & 0x3F
            else:
                out += self.pairs[b & 0x3F]
            if not out[-1]:
                return bytes(out[:-1]), p

    def pack(self, text):
        """The packed text; its last code holds the 0."""
        text += b"\0"
        out, p = bytearray(), 0
        while p < len(text):
            m = self.words.search(text, p)
            self._rest(text[p:m.start()] if m else text[p:], out)
            if not m:
                break
            out += self.word_of[m[0]]
            p = m.end()
            if p < len(text):                          # no word directly behind a word: this byte starts none
                n = self.words.search(text, p + 1)
                end = n.start() if n else len(text)
                self._rest(text[p:end], out)
                p = end
        return bytes(out)

    def _rest(self, piece, out):
        p, run = 0, None
        while p < len(piece):
            two = piece[p:p + 2]
            if two in self.pair_of:
                out.append(self.pair_of[two])
                p, run = p + 2, None
                continue
            if piece[p] in self.letter_of:
                out.append(self.letter_of[piece[p]])
                run = None
            elif run is not None and out[run] < RUN + 63:
                out[run] += 1
                out.append(piece[p])
            else:
                run = len(out)
                out += bytes((RUN + 1, piece[p]))
            p += 1


def stored(text, dictionary):
    """(bytes in the ROM, packed?): packed unless the text gets longer by it."""
    packed = dictionary.pack(text)
    if len(packed) <= len(text):
        return packed + b"\0", True
    return text + b"\0", False
