"""The two fonts: bytes <-> pictures made of letters. CC:9DAF and CC:A5A2 read them.

    +0      height in lines (12)
    +1      columns of 8 pixels (2)
    +2      128 pictures, $20 to $9F: the lines of the left column, then those of the right one
    +$C02   the width of each in pixels; a picture of width 0 is empty
"""
import re

import textcode as C

HEIGHT, COLUMNS, FIRST, COUNT = 12, 2, 0x20, 128
SIZE = 2 + COUNT * HEIGHT * COLUMNS + COUNT
HEADING = """; A font: `letter <code> <width>`, then 12 lines of 16 pixels: # is drawn, . is not. The width is in pixels, up to 15; the gap to
; the next letter comes from the window. A letter without a picture is empty.
"""


def show(data):
    if tuple(data[:2]) != (HEIGHT, COLUMNS) or len(data) != SIZE:
        raise C.TextError("this is no font of %d lines" % HEIGHT)
    out = [HEADING]
    for i in range(COUNT):
        p = 2 + i * HEIGHT * COLUMNS
        glyph, width = data[p:p + HEIGHT * COLUMNS], data[2 + COUNT * HEIGHT * COLUMNS + i]
        name = C.show(bytes((FIRST + i,)), whole=False)
        out.append("letter %02X %d%s" % (FIRST + i, width, "" if name.startswith("{code") else "    ; " + name))
        if any(glyph):
            for y in range(HEIGHT):
                row = glyph[y] << 8 | glyph[HEIGHT + y]
                out.append(format(row, "016b").replace("0", ".").replace("1", "#"))
        out.append("")
    return "\n".join(out)


def parse(path):
    glyphs, now = {}, None
    with open(path, encoding="utf-8-sig") as f:
        for n, line in enumerate(f, 1):
            line = line.split(";")[0].strip()
            if not line:
                continue
            m = re.fullmatch(r"letter ([0-9A-Fa-f]{2}) (\d+)", line)
            if m:
                now = int(m[1], 16)
                if now in glyphs or not FIRST <= now < FIRST + COUNT or int(m[2]) > 255:
                    raise C.TextError("%s:%d: letter %02X twice, or its number or width is too large" % (path, n, now))
                glyphs[now] = int(m[2]), []
            elif now is not None and re.fullmatch(r"[.#]{16}", line) and len(glyphs[now][1]) < HEIGHT:
                glyphs[now][1].append(int(line.replace(".", "0").replace("#", "1"), 2))
            else:
                raise C.TextError("%s:%d: want 12 lines of 16 pixels behind each letter" % (path, n))
    out, widths = bytearray((HEIGHT, COLUMNS)), bytearray()
    for i in range(FIRST, FIRST + COUNT):
        if i not in glyphs or len(glyphs[i][1]) not in (0, HEIGHT):
            raise C.TextError("%s: letter %02X is missing or has not 12 lines" % (path, i))
        width, rows = glyphs[i]
        rows = rows or [0] * HEIGHT
        out += bytes(r >> 8 for r in rows) + bytes(r & 0xFF for r in rows)
        widths.append(width)
    return bytes(out + widths)
