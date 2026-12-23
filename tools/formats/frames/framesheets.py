"""Sheets with the frames put together, for looking at; the build does not read them.

    <range>_<number>.png    the frames in the order of the text; below each its address. The cross stands at the place of the thing.
"""
import functools
import os

import packing
import romdata as R
import spritecolors

WIDTH, HEIGHT = 1024, 1024
BACK, CROSS, NOTE = (40, 40, 60), (90, 90, 130), (170, 170, 170)


class Pictures:
    """The sprite pictures: of the original, or of an asset tree of the graphics codec."""

    def __init__(self, directory=None):
        self.sheets = None
        if directory and os.path.isdir(os.path.join(directory, "sprites16")):
            import sys
            here = os.path.join(R.HERE, "gfx")
            if here not in sys.path:
                sys.path.append(here)
            import gfxfiles
            self.sheets = {16: gfxfiles.read_sheets(directory, "sprites16"), 8: gfxfiles.read_sheets(directory, "sprites8")}

    @functools.lru_cache(None)
    def get(self, size, number):
        """Colour numbers of a picture."""
        if self.sheets:
            data = self.sheets[size][number]
        else:
            rom = R.rom()
            table, bank, count = (0xEC0000, 0xD9, 128) if size == 16 else (0xD80000, 0xD1, 32)
            p = R.offset(table) + 3 * number
            at = R.offset((bank + (rom[p + 2] & 0x7F)) << 16 | R.word(rom, p))
            data = packing.unpack_picture(rom, at, count)[0] if rom[p + 2] & 0x80 else rom[at:at + count]
        return R.decode_square(data) if size == 16 else R.decode4(data, 0)


@functools.cache
def colors(palette):
    return R.GREY if palette is None else R.rgb_row(R.rom(), 0x100000 | palette)


def paint(canvas, x, y, frame, pictures):
    known = spritecolors.frame_palettes().get(frame.address)
    pair = known.most_common(1)[0][0] if known else (None, None)
    for attributes, dx, dy, number in reversed(frame.pieces):
        size = 16 if attributes & 1 else 8
        canvas.tile(x + dx, y + dy, pictures.get(size, number), colors(spritecolors.piece_palette(attributes, pair)), size, attributes & 0x40, attributes & 0x80)


def bounds(frame):
    xs = [x for _a, x, _y, _n in frame.pieces] + [x + (16 if a & 1 else 8) for a, x, _y, _n in frame.pieces] + [-1, 2]
    ys = [y for _a, _x, y, _n in frame.pieces] + [y + (16 if a & 1 else 8) for a, _x, y, _n in frame.pieces] + [-1, 2]
    return min(xs), min(ys), max(xs), max(ys)


def write(directory, name, frames, pictures=None):
    pictures = pictures or Pictures()
    x = y = tall = 0
    pages = [[]]
    for f in frames:
        x0, y0, x1, y1 = bounds(f)
        w, h = max(x1 - x0, 32) + 6, y1 - y0 + 12
        if x + w > WIDTH:
            x, y, tall = 0, y + tall, 0
        if y + h > HEIGHT:
            pages.append([])
            x = y = tall = 0
        pages[-1].append((f, x, y, x0, y0, y1))
        x, tall = x + w, max(tall, h)
        bottom = y + tall
        pages[-1][0] = pages[-1][0][:6] + (bottom,)
    for i, page in enumerate(pages):
        canvas = R.Canvas(WIDTH, page[0][6], BACK)
        for f, x, y, x0, y0, y1 in (p[:6] for p in page):
            ox, oy = x + 3 - x0, y + 3 - y0
            for d in range(-2, 3):
                canvas.dot(ox + d, oy, CROSS)
                canvas.dot(ox, oy + d, CROSS)
            paint(canvas, ox, oy, f, pictures)
            canvas.note(x + 3, y + 5 + y1 - y0, "%06X" % f.address, NOTE)
        canvas.save(os.path.join(directory, "%s_%d.png" % (name, i + 1)))
