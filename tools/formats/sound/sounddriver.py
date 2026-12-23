"""The programs of the sound CPU: ROM -> source, source -> ROM.

The main CPU first sends a loader (boot/ and loader/) to the IPL ROM, then the driver (driver.s and what it
includes) to the loader. Both are block lists of the form the IPL ROM takes: length, address, bytes; length 0 ends
the list, and its address is where the program starts. The source is made from the ROM and the .map files when the
assets are extracted, and is then an asset like the others.
"""
import os
import shutil

import soundlayout as L
from soundmodel import SoundError, le16, word
from snesdis.spc700 import asm, gensrc

HERE = os.path.dirname(os.path.abspath(__file__))
START = {"boot": "Boot_Start", "driver": "Driver_Start"}
AUTOMATIC = ("sub_", "loc_", "data_")
DRIVER_LIMIT = L.DIRECTORY


def read_blocks(rom, off):
    """-> ([(address, bytes)], start address, offset behind the list)."""
    out = []
    while True:
        n, dest = word(rom, off), word(rom, off + 2)
        off += 4
        if n == 0:
            return out, dest, off
        out.append((dest, rom[off:off + n]))
        off += n


def one_block(rom, addr):
    blocks, start, end = read_blocks(rom, L.offset(addr))
    if len(blocks) != 1 or start != blocks[0][0] or start != L.DRIVER_AT:
        raise SoundError("%06X: not one block that starts at $%04X" % (addr, L.DRIVER_AT))
    return blocks[0][1], end


def _source(image, name, outdir):
    """Writes the source of an image with NAME.map -> automatic names."""
    mp = gensrc.Map(os.path.join(HERE, name + ".map"))
    labels, locs = gensrc.write(image, mp, outdir)
    return [n for n in list(labels.values()) + list(locs.values()) if n.lstrip("@").startswith(AUTOMATIC)]


def extract(rom, outdir):
    """-> names in the source that the map does not give."""
    if os.path.isdir(outdir):
        shutil.rmtree(outdir)
    dirs = driver_dir, boot_dir, loader_dir = [os.path.join(outdir, n) for n in ("driver", "boot", "loader")]
    for d in dirs:
        os.makedirs(d)
        shutil.copy(os.path.join(HERE, "spc700.inc"), d)
    image, end = one_block(rom, L.DRIVER)
    if end != L.offset(L.DRIVER) + L.DRIVER_LENGTH:
        raise SoundError("the driver has another length than expected")
    auto = _source(image, "driver", driver_dir)
    image, end = one_block(rom, L.BOOT)
    if end != L.offset(L.DRIVER):
        raise SoundError("the driver does not follow the loader")
    auto += _source(image, "boot", boot_dir)
    # the loader is assembled for the place where it runs
    size = len(image) - _symbol(boot_dir, "boot", "Boot_Loader") + L.DRIVER_AT
    loader = image[-size:]
    length = len(loader.rstrip(b"\0"))
    auto += _source(loader[:length], "loader", loader_dir)
    path = os.path.join(boot_dir, "start.s")
    with open(path, encoding="utf-8") as f:
        text = f.read()
    head = text.index("Boot_Loader:")
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text[:head] + "Boot_Loader:\n        .res %d                 ; loader/loader.s goes in here; the rest stays 0\n" % size)
    for name, addr in (("boot", L.BOOT), ("driver", L.DRIVER)):
        data = build(outdir, name)
        o = L.offset(addr)
        if data != rom[o:o + len(data)]:
            raise SoundError("the source of the %s does not give the bytes of the ROM" % name)
    return auto


def _assemble(path):
    try:
        return asm.assemble(path)
    except asm.AsmError as e:
        raise SoundError("sound CPU: %s" % e) from None


def _symbol(srcdir, name, symbol):
    return _assemble(os.path.join(srcdir, name + ".s"))[2][symbol]


def build(srcdir, name):
    """-> the block list as the main CPU sends it."""
    d = os.path.join(srcdir, name)
    image, org, syms, _lst = _assemble(os.path.join(d, name + ".s"))
    if name == "boot":
        loader = _assemble(os.path.join(srcdir, "loader", "loader.s"))[0]
        at, copied = syms["Boot_Loader"] - org, syms["LOADER_SIZE"]
        if len(loader) > copied or at + len(loader) > len(image):
            raise SoundError("loader.s has %d bytes, %d are copied" % (len(loader), copied))
        image = image[:at] + loader + image[at + len(loader):]
    elif org + len(image) > DRIVER_LIMIT:
        raise SoundError("the driver ends at $%04X, more than $%04X" % (org + len(image), DRIVER_LIMIT))
    return le16(len(image)) + le16(org) + image + le16(0) + le16(syms[START[name]])
