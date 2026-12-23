"""Where the sound data lies in the ROM and in the memory of the sound CPU."""

BOOT = 0xC18000             # upload blocks: the small loader that runs first
DRIVER = 0xC180DC           # upload blocks: the driver
DRIVER_LENGTH = 0x17E8      # with the headers of its two blocks
DATA = 0xC19900             # counts, pack table, song table, effect table; then the stream of all data
DATA_END = 0xCB8EF2
STREAM = 0xC19B30           # first object: the directory of the tables in sound memory

PACKS = 71                  # pack 0 is always in sound memory, pack N + 1 belongs to song N
SONGS = 70
EFFECTS = 90

# sound memory
DRIVER_AT = 0x0700
SILENCE = 0x1ED7            # sample 0: a silent block at the end of the driver. No pack sends its table entry
DIRECTORY = 0x1EE0          # 16 words
SAMPLE_TABLE = 0x1F00       # 4 bytes for each sample number: start, loop point
ARAM_SONGS = 0x2EB8         # word for each song
ARAM_OBJECTS = 0x3AC0       # the objects of pack 0, then those of the song's pack
FILL = 0x57

BANK_STEP = 0x8000          # behind xx:FFFF the data goes on at xx+1:8000


def offset(addr):
    return addr & 0x3FFFFF


def ranges():
    """{name: (address, length)} of the ranges in db/assets/sound.txt."""
    out = {"boot": (BOOT, DRIVER - BOOT), "driver": (DRIVER, DRIVER_LENGTH)}
    addr = DATA
    while addr < DATA_END:
        end = min(DATA_END, (addr & 0xFF0000) + 0x10000)
        out["data_%02X" % (addr >> 16)] = (addr, end - addr)
        addr = end + BANK_STEP
    return out


def data_ranges():
    return [(n, a, s) for n, (a, s) in ranges().items() if n.startswith("data_")]


def linear(addr):
    """Address in the data -> position in the stream of its bytes (0 = DATA)."""
    pos = 0
    for _n, a, s in data_ranges():
        if a <= addr < a + s:
            return pos + addr - a
        pos += s
    raise ValueError("%06X is not in the sound data" % addr)


def address(pos):
    """The reverse of linear()."""
    for _n, a, s in data_ranges():
        if pos < s:
            return a + pos
        pos -= s
    raise ValueError("position %d is behind the sound data" % pos)


def stored(addr):
    """An address of the data as the ROM holds it: in the banks $80-$BF."""
    return addr & 0x3FFFFF | 0x800000


def read_data(rom):
    return b"".join(rom[offset(a):offset(a) + s] for _n, a, s in data_ranges())
