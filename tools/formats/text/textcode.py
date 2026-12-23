"""The language of the texts: bytes <-> what stands in the files. docs/formats/text.md describes it.

A text is a row of bytes that ends with 0. $20-$7F are letters, $80-$A9 control codes, 10 is the next line. In a file a control code
is a name in braces, with a number behind it if it has one: {boy}, {pause 60}. A byte without a name is {code 1F}.
"""
import re


class TextError(Exception):
    pass


# the letters of the fonts that are not what ASCII has at that place
LETTERS = {0x2A: "\u00d7", 0x5E: "\u2192", 0x5F: "\u2026", 0x60: "\u2018", 0x7B: "\u201c", 0x7D: "\u201d", 0x7F: "\u2190"}
CONTROLS = {
    0x7E: "ok",                                                   # one letter that shows OK
    0x81: "boy", 0x82: "dog", 0x83: "player3", 0x84: "player4",   # another text is put in
    0x85: "wait", 0x86: "page", 0x87: "clear",
    0x8A: "choiceLeft", 0x8B: "choice",
    0x8E: "shadow", 0x8F: "noShadow", 0x90: "bold", 0x91: "thin",
    0x92: "center", 0x93: "left", 0x94: "right",
    0x96: "byLetter", 0x97: "atOnce",
    0x98: "swapColors", 0x99: "normalColors",
    0xA1: "number1", 0xA2: "number2", 0xA3: "number3", 0xA4: "number4", 0xA5: "number5", 0xA6: "number6", 0xA7: "number7",
}
PAUSE = 0x80
OF_LETTER = {v: k for k, v in LETTERS.items()}
OF_CONTROL = {v: k for k, v in CONTROLS.items()}
MARK = re.compile(r"\{([^{}]*)\}")


def pause_bytes(frames):
    """Bit 0 and bit 15 are set, so that neither byte of the number is 0, which would end the text."""
    if not 0 <= frames <= 0x3FFF:
        raise TextError("a pause has 0 to 16383 frames")
    v = 0x8001 | frames << 1
    return bytes((PAUSE, v & 0xFF, v >> 8))


def show(data, whole=True):
    """The bytes of a text, without the 0 at the end, as text. whole=False: a piece of a text, in which a pause may be cut in two."""
    out, p = [], 0
    while p < len(data):
        b = data[p]
        if whole and b == PAUSE and p + 2 < len(data):
            v = data[p + 1] | data[p + 2] << 8
            frames = v >> 1 & 0x3FFF
            if pause_bytes(frames) == data[p:p + 3]:
                out.append("{pause %d}" % frames)
                p += 3
                continue
        if b in CONTROLS:
            out.append("{%s}" % CONTROLS[b])
        elif b in LETTERS:
            out.append(LETTERS[b])
        elif b == 10:
            out.append("\n")
        elif 0x20 <= b < 0x7F:
            out.append(chr(b))
        else:
            out.append("{code %02X}" % b)
        p += 1
    return "".join(out)


def mark_bytes(name):
    if name in OF_CONTROL:
        return bytes((OF_CONTROL[name],))
    if not name.strip():
        return b" " * len(name)
    word, _, number = name.partition(" ")
    if word == "pause" and number.isdigit():
        return pause_bytes(int(number))
    if word == "code" and re.fullmatch(r"[0-9A-Fa-f]{2}", number):
        return bytes((int(number, 16),))
    raise TextError("unknown code {%s}" % name)


def parse(text):
    """The bytes of a text, without the 0 at the end."""
    out, p = bytearray(), 0
    for m in list(MARK.finditer(text)) + [None]:
        for c in text[p:m.start() if m else len(text)]:
            if c in OF_LETTER:
                out.append(OF_LETTER[c])
            elif c == "\n":
                out.append(10)
            elif " " <= c < "~" and c not in "{}*^_`":
                out.append(ord(c))
            else:
                raise TextError("no letter %r in the fonts%s" % (c, " (a brace without its partner)" if c in "{}" else ""))
        if m:
            out += mark_bytes(m[1])
            p = m.end()
    return bytes(out)


# --------------------------------------------------------------------------------------------------------------------
# the lines of a file: `| ` starts a line of the text, `> ` goes on with it

def blank(line):
    """A blank at the end of a line would not be seen, and editors take it away."""
    n = len(line) - len(line.rstrip(" "))
    return line[:len(line) - n] + "{%s}" % (" " * n) if n else line


def lines(data):
    out = []
    for line in show(data).split("\n"):
        parts = re.split(r"(?<=\{page\})(?=.)", line)
        out.append("  | " + blank(parts[0]))
        out += ["  > " + blank(x) for x in parts[1:]]
    return [x.rstrip() for x in out]


def read_entries(path, kinds):
    """[(kind, name, bytes, line number)] of a file. An entry starts with `<kind> <name>`; a line with ; in front is a comment."""
    out, text = [], None

    def finish():
        if out and len(out[-1]) == 3:
            if text is None:
                raise TextError("%s:%d: %s %s has no text" % (path, out[-1][2], *out[-1][:2]))
            try:
                kind, name, n = out[-1]
                out[-1] = kind, name, parse(text), n
            except TextError as e:
                raise TextError("%s:%d: %s %s: %s" % (path, out[-1][2], *out[-1][:2], e))
    with open(path, encoding="utf-8-sig") as f:
        for n, line in enumerate(f, 1):
            line = line.rstrip("\r\n")
            s = line.strip()
            if not s or s[0] == ";":
                continue
            if s[0] in "|>":
                if not out or (s[0] == ">" and text is None):
                    raise TextError("%s:%d: no text begins here" % (path, n))
                piece = s[2:] if s[1:2] == " " else s[1:]
                text = piece if text is None else text + ("\n" if s[0] == "|" else "") + piece
                continue
            t = s.split(None, 1)
            if t[0] not in kinds or len(t) != 2:
                raise TextError("%s:%d: cannot read `%s`" % (path, n, s))
            finish()
            out.append((t[0], t[1].split(";")[0].strip(), n))
            text = None
    finish()
    return out
