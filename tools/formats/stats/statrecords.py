"""Records of numbers as text: the machine behind stattables.py.

A table of records is written as blocks,

    kind 60 ; name of it
      life=100 attack=0 defense=40

one block for each record, `<word of the table> <number>` and then `<field>=<value>` in any order and on as many lines as one likes. A `;`
begins a comment. A field that is left out is 0. A grid is written as rows of numbers.

Values: decimal or `$` hexadecimal; names of a list of constants, several with `|` where the field holds bits; `-` for none; an animation or a palette by its
number; a text or a picture by its address in the original ROM (`C4:6DD8`), and the build follows it when it moves.
"""


class StatError(ValueError):
    pass


def off(a):
    return a & 0x3FFFFF


def get(rom, a, size=2):
    return int.from_bytes(rom[off(a):off(a) + size], "little")


def snes(a):
    return "%02X:%04X" % (a >> 16, a & 0xFFFF)


def asciiz(rom, a):
    """The text at the address, for a comment."""
    o = off(a)
    return "".join(chr(c) if 32 <= c < 127 else "~" for c in rom[o:rom.index(b"\0", o)])


def number(s):
    try:
        return int(s[1:], 16) if s.startswith("$") else int(s)
    except ValueError:
        raise StatError("%r is not a number" % s) from None


class Int:
    """An unsigned number; `signed` ones may be negative. show: "d" or a hexadecimal width."""
    pointer = None

    def __init__(self, size=2, signed=False, hexa=0):
        self.size, self.signed, self.hexa = size, signed, hexa

    def show(self, v):
        if self.signed and v >> (8 * self.size - 1):
            v -= 1 << 8 * self.size
        return "$%0*X" % (self.hexa, v) if self.hexa and v else str(v)

    def read(self, s):
        v, top = number(s), 1 << 8 * self.size
        if not (-(top >> 1) if self.signed else 0) <= v < (top >> 1 if self.signed else top):
            raise StatError("%s does not fit into %d byte(s)" % (s, self.size))
        return v % top


class Names(Int):
    """One of a list of names, or a number."""

    def __init__(self, names, size=2):
        super().__init__(size)
        self.names, self.values = {v: n for n, v in names.items()}, names

    def show(self, v):
        return self.names.get(v, "$%X" % v)

    def read(self, s):
        return self.values[s] if s in self.values else super().read(s)


class Bits(Names):
    """Names of bits, joined by `|`; `-` when none is set."""

    def show(self, v):
        out = [self.names.get(1 << i, "$%X" % (1 << i)) for i in range(8 * self.size) if v >> i & 1]
        return "|".join(out) or "-"

    def read(self, s):
        v = 0
        for part in s.split("|") if s != "-" else ():
            v |= super().read(part)
        return v


class Place:
    """An address inside the bank: number of an entry in a list, or the address itself; `-` = 0 = none."""

    def __init__(self, bank, base=None, step=1, count=0, size=2):
        self.bank, self.base, self.step, self.count, self.size = bank, base, step, count, size
        self.pointer = "ptr24" if size == 3 else "ptr16"

    def show(self, v):
        if not v:
            return "-"
        if self.base is None:
            return snes(v if self.size == 3 else self.bank << 16 | v)
        n, rest = divmod(v - self.base, self.step)
        if rest or not 0 <= n < self.count:
            raise StatError("%04X is not in the list at %02X:%04X" % (v, self.bank, self.base))
        return str(n)

    def read(self, s):
        if s == "-":
            return 0
        if self.base is None:
            try:
                b, a = s.split(":")
                v = int(b, 16) << 16 | int(a, 16)
                if len(b) != 2 or len(a) != 4 or self.size == 2 and v >> 16 != self.bank:
                    raise ValueError
            except ValueError:
                raise StatError("%r is not an address%s" % (s, "" if self.size == 3 else " in bank %02X" % self.bank)) from None
            return v if self.size == 3 else v & 0xFFFF
        n = number(s)
        if not 0 <= n < self.count:
            raise StatError("%s is not in 0-%d" % (s, self.count - 1))
        return self.base + n * self.step

    def target(self, v):
        """The address that the value means; None: nothing, or a place in work RAM."""
        if not v or self.size == 3 and v < 0xC00000:
            return None
        return v if self.size == 3 else self.bank << 16 | v


class Records:
    """`count` records of `size` bytes at `base`; fields: {name: (offset, type)}. `lines` says which fields stand together. `columns`:
    each field lies in an array of its own instead (offset: address of the array)."""

    def __init__(self, word, base, count, size, lines, first=0, columns=False, names=None, note=None):
        self.word, self.base, self.count, self.size, self.first, self.columns = word, base, count, size, first, columns
        self.lines = lines
        self.fields = {n: (o, t) for line in lines for n, o, t in line}
        self.names, self.note = names, note           # names: what the numbers of the blocks are, when they are no 0, 1, 2 ...

    def numbers(self):
        return self.names or [str(i + self.first) for i in range(self.count)]

    def at(self, i, field):
        o, t = self.fields[field]
        return o + i * t.size if self.columns else self.base + i * self.size + o

    def show(self, rom):
        for i, n in enumerate(self.numbers()):
            note = self.note(rom, i) if self.note else ""
            yield "%s %s%s" % (self.word, n, " ; " + note if note else "")
            for line in self.lines:
                yield "  " + " ".join("%s=%s" % (f, t.show(get(rom, self.at(i, f), t.size))) for f, _o, t in line)
            yield ""

    def write(self, image, blocks):
        """Values of the parsed blocks into the image {address: byte}; the addresses in them come back: [(address, target, form)]."""
        out, pointers = {n: b for n, b in blocks}, []
        numbers = self.numbers()
        for n in out:
            if n not in numbers:
                raise StatError("there is no %s %s" % (self.word, n))
        for i, n in enumerate(numbers):
            if n not in out:
                raise StatError("%s %s is missing" % (self.word, n))
            values = out[n]
            for f, (_o, t) in self.fields.items():
                a, v = self.at(i, f), values.get(f, 0)
                for k in range(t.size):
                    image[a + k] = v >> 8 * k & 0xFF
                if t.pointer and t.target(v):
                    pointers.append((a, t.target(v), t.pointer))
        return pointers


def parse(text, tables, name):
    """{word: [(number, {field: value})]} of a file; tables: {word: Records}."""
    out, now, table = {w: [] for w in tables}, None, None
    for ln, line in enumerate(text.splitlines(), 1):
        words = line.split(";")[0].split()
        try:
            if words and "=" not in words[0]:
                if len(words) < 2 or words[0] not in tables:
                    raise StatError("%r begins no block of this file (%s)" % (words[0], ", ".join(tables)))
                table, now = tables[words[0]], {}
                if any(n == words[1] for n, _b in out[words[0]]):
                    raise StatError("%s %s is there twice" % (words[0], words[1]))
                out[words[0]].append((words[1], now))
                words = words[2:]
            for w in words:
                f, sep, v = w.partition("=")
                if now is None or not sep or f not in table.fields:
                    raise StatError("%r: no field of this block" % w)
                if f in now:
                    raise StatError("%s is there twice" % f)
                now[f] = table.fields[f][1].read(v)
        except StatError as e:
            raise StatError("%s:%d: %s" % (name, ln, e)) from None
    return out


def grid(text, rows, columns, top, name):
    """`rows` lines of numbers, each with its own number in front."""
    out = []
    for ln, line in enumerate(text.splitlines(), 1):
        words = line.split(";")[0].split()
        if not words:
            continue
        try:
            values = [number(w) for w in words]
            if values[0] != len(out) or len(values) != columns + 1:
                raise StatError("row %d with %d numbers expected" % (len(out), columns))
            for v, limit in zip(values[1:], top):
                if not 0 <= v <= limit:
                    raise StatError("%d is not in 0-%d" % (v, limit))
        except StatError as e:
            raise StatError("%s:%d: %s" % (name, ln, e)) from None
        out.append(values[1:])
    if len(out) != rows:
        raise StatError("%s: %d rows instead of %d" % (name, len(out), rows))
    return out
