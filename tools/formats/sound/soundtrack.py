"""Tracks: the bytes that a voice of a song reads, as text.

    track 0:
        tempo 0  priority $FF  instrument 12  volume $7F
    a:
        c4:12 d4:8 r24 c4:12
    a_end:
        play a..a_end x7
        restart

`c4:12` is a note and its length in ticks, `r24` a rest of 24 ticks: it releases the note. The writer takes the shortest bytes
that say it: one byte for a note at most 8 half tones from the one before it and at most 8 ticks long, two for
the notes from g#0 to b5, three for the others. A `!` behind the length (`c4:4!`) keeps the two or three byte form
where one byte would do. A length above 256 is made of the first event and as many holds of 256 ticks. `h32`, `h64`,
`h128`, `h256` are the bytes that only wait: the note goes on. `rN` uses them behind a rest of 1-32 ticks. Behind `play` and behind a label at which some `play` starts, the note before is not known: the next note
is written in full.
"""
import re

from soundmodel import SoundError, le16, word

NOTES = ("c", "c#", "d", "d#", "e", "f", "f#", "g", "g#", "a", "a#", "b")
SHORT_NOTE, SHORT_REST, FIRST_COMMAND = 0x80, 0xC0, 0xE0
SHORT_LOW, SHORT_HIGH = 0x20, 0x5F              # notes with a two-byte form
LONG_NOTE, PLAY = 0xEF, 0xF6
BEND = (0xEB, 0xEC)
HOLDS = {0xF8: 32, 0xFD: 64, 0xFE: 128, 0xFF: 256}
HOLD_BYTES = {v: k for k, v in HOLDS.items()}
KEEP = 0xFF                                     # `play`: the track's own instrument commands stay
# byte: (name, forms of the parameters): u = byte, x = byte in hex, s = signed byte, w = signed word, i = instrument
COMMANDS = {
    0xE0: ("detune", "w"), 0xE1: ("volume_env_rate", "u"), 0xE2: ("pan_env_rate", "u"), 0xE3: ("wave_env_rate", "u"),
    0xE4: ("pitch_env_rate", "u"), 0xE5: ("voice_search", "xux"), 0xE6: ("voice_own", ""), 0xE7: ("reset", ""),
    0xE9: ("effect_voices", "x"), 0xEA: ("release", ""), 0xEB: ("bend", ""), 0xEC: ("release_bend", ""),
    0xED: ("level", "u"), 0xF0: ("end", ""), 0xF1: ("volume_scale", "xx"), 0xF2: ("volume", "u"),
    0xF3: ("priority", "u"), 0xF4: ("slur", ""), 0xF5: ("instrument", "i"), 0xF7: ("transpose", "w"),
    0xF9: ("restart", ""), 0xFA: ("tempo", "u"), 0xFB: ("pan", "s"), 0xFC: ("legato", ""),
}
BY_NAME = {name: (op, forms) for op, (name, forms) in COMMANDS.items()}
SIZE = {"u": 1, "x": 1, "s": 1, "w": 2, "i": 1}
LAST = ("end", "restart")


class Track:
    def __init__(self, raw=b"", refs=()):
        self.raw = bytes(raw)           # the addresses of `play` are 0 in it
        self.refs = list(refs)          # [(position of the two addresses, (track, offset), (track, offset))]

    def size(self):
        return len(self.raw)

    def bytes(self, tracks, starts):
        out = bytearray(self.raw)
        for pos, a, b in self.refs:
            for k, (t, off) in enumerate((a, b)):
                out[pos + 2 * k:pos + 2 * k + 2] = le16(starts[t] + off)
        return bytes(out)

    def instruments(self):
        out = []
        for _pos, op, args in walk(self.raw):
            if op == 0xF5:
                out.append(args[0])
            elif op == PLAY:
                out += [v for v in args[10:] if v != KEEP]
        return out


def walk(b, where="track"):
    """[(position, first byte, bytes behind it)] of the events. A step of a bend has None for its first byte."""
    p, bend = 0, False
    while p < len(b):
        at, v = p, b[p]
        p += 1
        if bend:
            n = 0 if v >> 4 or v in (0, 2) else 1
            bend = v != 0
            v = None
            args = b[at:p + n]
            p += n
            yield at, v, args
            continue
        if v < SHORT_NOTE or SHORT_REST <= v < FIRST_COMMAND or v in HOLDS:
            n = 0
        elif v < SHORT_REST:
            n = 1
        elif v == LONG_NOTE:
            n = 2
        elif v == PLAY:
            n = 10 + (b[p + 9] if p + 9 < len(b) else 0)
        elif v in COMMANDS:
            n = sum(SIZE[f] for f in COMMANDS[v][1])
        else:
            raise SoundError("%s: byte $%02X at +$%X is no command" % (where, v, at))
        if p + n > len(b):
            raise SoundError("%s: ends inside the event at +$%X" % (where, at))
        bend = v in BEND
        yield at, v, b[p:p + n]
        p += n


def rest_bytes(n):
    """A rest as the original has it: 1-32 first, then 256s, 128, 64, 32."""
    small = (n - 1) % 32 + 1
    rest, out = n - small, [SHORT_REST + small - 1]
    for size in (256, 128, 64, 32):
        while rest >= size:
            out.append(HOLD_BYTES[size])
            rest -= size
    return bytes(out)


def note_name(n):
    return "%s%d" % (NOTES[n % 12], n // 12 - 1)


def note_bytes(n, length, before, full):
    more = (length - 1) // 256
    return _note(n, length - 256 * more, before, full) + bytes([HOLD_BYTES[256]]) * more


def _note(n, length, before, full):
    if not full and before is not None and -8 <= n - before <= 7 and length <= 8:
        return bytes([(n - before + 8) << 3 | length - 1])
    if SHORT_LOW <= n <= SHORT_HIGH:
        return bytes([n - SHORT_LOW + SHORT_NOTE, length & 0xFF])
    return bytes([LONG_NOTE, n, length & 0xFF])


# ---------------------------------------------------------------------------------- ROM -> tracks
def parse_song(tracks):
    """[(address in sound memory, bytes)] -> [Track]."""
    out = []

    def place(addr):
        for i, (a, b) in enumerate(tracks):
            if a <= addr < a + len(b) or addr == a + len(b) and i == len(tracks) - 1:
                return i, addr - a
        raise SoundError("a track goes on at $%04X, where the song has none" % addr)
    for a, b in tracks:
        raw, refs = bytearray(b), []
        for pos, op, args in walk(b):
            if op == PLAY:
                refs.append((pos + 1, place(word(args, 0)), place(word(args, 2))))
                raw[pos + 1:pos + 5] = bytes(4)
        out.append(Track(raw, refs))
    return out


# ---------------------------------------------------------------------------------- tracks -> text
def write_song(tracks):
    """[Track] -> lines."""
    names, wanted, entries = {}, [set() for _ in tracks], [set() for _ in tracks]
    for t in tracks:
        for _pos, *ends in t.refs:
            entries[ends[0][0]].add(ends[0][1])
            for i, off in ends:
                wanted[i].add(off)
    for i, offs in enumerate(wanted):
        for k, off in enumerate(sorted(offs)):
            names[i, off] = "t%d_%d" % (i, k + 1)
    lines = []
    for i, t in enumerate(tracks):
        lines += ["", "track %d:" % i]
        lines += _write_track(i, t, names, entries)
    return lines


def _signed(v, bits):
    return v - (1 << bits) if v >> (bits - 1) else v


def _write_track(index, t, names, entries):
    lines, row = [], []
    marks = {off for i, off in names if i == index}
    entered = entries[index]
    refs = {pos: ends for pos, *ends in t.refs}
    events = list(walk(t.raw))
    starts = {e[0] for e in events} | {len(t.raw)}
    if not marks <= starts:
        raise SoundError("track %d: a label inside an event" % index)

    def flush():
        if row:
            lines.append("    " + " ".join(row))
            row.clear()

    def add(text):
        if row and len(" ".join(row)) + len(text) > 105:
            flush()
        row.append(text)
    before, k, kind = None, 0, None
    while k < len(events):
        pos, op, args = events[k]
        if pos in marks:
            flush()
            lines.append(names[index, pos] + ":")
            before = None if pos in entered else before
        if op is None:                                              # step of a bend
            v = args[0]
            add("end_bend" if v == 0 else "wait:%d" % (args[1] or 256) if v == 1 else "off" if v == 2 else
                "by%+d" % _signed(args[1], 8) + ("" if v == 3 else "/%d" % v) if v < 16 else "by%+d:%d" % ((v >> 4) - 8, v & 15))
            k += 1
            continue
        music = op < FIRST_COMMAND or op in HOLDS or op == LONG_NOTE
        if music != kind:
            flush()
            kind = music
        if op < SHORT_NOTE or op < SHORT_REST or op == LONG_NOTE:
            if op < SHORT_NOTE:
                if before is None:
                    raise SoundError("track %d: a step from an unknown note at +$%X" % (index, pos))
                note, length = before + (op >> 3) - 8, (op & 7) + 1
            elif op == LONG_NOTE:
                note, length = args[0], args[1] or 256
            else:
                note, length = op - SHORT_NOTE + SHORT_LOW, args[0] or 256
            raw, full = t.raw[pos:pos + 1 + len(args)], False
            if _note(note, length, before, False) != raw:
                full = True
                if _note(note, length, before, True) != raw:
                    raise SoundError("track %d: a note at +$%X has a longer form than it needs" % (index, pos))
            while k + 1 < len(events) and events[k + 1][1] == HOLD_BYTES[256] and events[k + 1][0] not in marks:
                length += 256
                k += 1
            add("%s:%d%s" % (note_name(note), length, "!" if full else ""))
            before = note
            k += 1
        elif op < FIRST_COMMAND:
            n, q = op - SHORT_REST + 1, k + 1
            for size in (256, 128, 64, 32):
                while q < len(events) and events[q][1] == HOLD_BYTES[size] and events[q][0] not in marks:
                    n += size
                    q += 1
                    if size != 256:
                        break
            add("r%d" % n)
            k = q
        elif op in HOLDS:
            add("h%d" % HOLDS[op])
            k += 1
        elif op == PLAY:
            flush()
            a, b = refs[pos + 1]
            text = "play %s..%s x%s" % (names[a], names[b], args[4] or "forever")
            if word(args, 5):
                text += " transpose=%d" % _signed(word(args, 5), 16)
            if args[7:9] != b"\x01\x01":
                text += " volume=$%02X,$%02X" % (args[7], args[8])
            if args[9] != 1 or args[10] != KEEP:
                text += " instruments=" + ",".join("keep" if v == KEEP else str(v) for v in args[10:])
            lines.append("    " + text)
            before = None
            k += 1
        else:
            name, forms = COMMANDS[op]
            vals, p = [], 0
            for f in forms:
                v = word(args, p) if f == "w" else args[p]
                p += SIZE[f]
                vals.append(str(_signed(v, 16)) if f == "w" else str(_signed(v, 8)) if f == "s" else "$%02X" % v if f == "x" else str(v))
            add(" ".join([name] + ([",".join(vals)] if vals else [])) + ";")
            k += 1
    flush()
    if len(t.raw) in marks:
        lines.append(names[index, len(t.raw)] + ":")
    return lines


# ---------------------------------------------------------------------------------- text -> tracks
NOTE = re.compile(r"([a-g]#?)(-?\d+):(\d+)(!?)$")
STEP = re.compile(r"by([+-]\d+)(?::(\d+)|/(\d+))?$")


def number(text, lo, hi, what):
    try:
        v = int(text[1:], 16) if text.startswith("$") else int(text)
    except ValueError:
        raise SoundError("%s: %r is no number" % (what, text)) from None
    if not lo <= v <= hi:
        raise SoundError("%s: %s is not in %d to %d" % (what, text, lo, hi))
    return v


def read_song(lines, where):
    """[(line number, text)] from the first `track` line on -> [Track]."""
    tracks, labels, open_refs = [], {}, []
    raw = before = last = None
    bend = False
    entered = {m[1] for m in (re.match(r"play (\w+)\.\.", line) for _no, line in lines) if m}
    for no, line in lines:
        at = "%s:%d" % (where, no)
        m = re.match(r"track (\d+):$", line)
        if m:
            if tracks and last not in LAST:
                raise SoundError("%s: the track before ends without `end` or `restart`" % at)
            if int(m[1]) != len(tracks):
                raise SoundError("%s: want `track %d:`" % (at, len(tracks)))
            raw, before, last = bytearray(), None, None
            tracks.append((raw, []))
            continue
        if raw is None:
            raise SoundError("%s: want `track 0:`" % at)
        m = re.match(r"([A-Za-z_]\w*):$", line)
        if m:
            if m[1] in labels:
                raise SoundError("%s: label %s is there twice" % (at, m[1]))
            labels[m[1]] = (len(tracks) - 1, len(raw))
            before = None if m[1] in entered else before
            continue
        if line.startswith("play "):
            open_refs.append((at, tracks[-1][1], len(raw) + 1) + _read_play(line, raw, at))
            before, last = None, "play"
            continue
        words = line.replace(";", " ; ").split()
        k = 0
        while k < len(words):
            w = words[k]
            k += 1
            if w == ";":
                continue
            last = w
            if bend:
                bend = _read_step(w, raw, at)
                continue
            m = NOTE.match(w)
            if m:
                if m[1] not in NOTES:
                    raise SoundError("%s: note %s" % (at, w))
                n = NOTES.index(m[1]) + 12 * (int(m[2]) + 1)
                if not 0 <= n <= 127:
                    raise SoundError("%s: note %s is out of range" % (at, w))
                raw += note_bytes(n, number(m[3], 1, 65536, at), before, bool(m[4]))
                before = n
            elif re.match(r"r\d+$", w):
                raw += rest_bytes(number(w[1:], 1, 65536, at))
            elif re.match(r"h\d+$", w):
                if int(w[1:]) not in HOLD_BYTES:
                    raise SoundError("%s: %s (there are h32, h64, h128 and h256)" % (at, w))
                raw.append(HOLD_BYTES[int(w[1:])])
            elif w in BY_NAME:
                op, forms = BY_NAME[w]
                vals = []
                if forms:
                    if k >= len(words):
                        raise SoundError("%s: %s wants %d value(s)" % (at, w, len(forms)))
                    vals = words[k].split(",")
                    k += 1
                if len(vals) != len(forms):
                    raise SoundError("%s: %s wants %d value(s)" % (at, w, len(forms)))
                raw.append(op)
                for f, v in zip(forms, vals):
                    if f == "w":
                        raw += le16(number(v, -32768, 32767, at))
                    else:
                        raw.append(number(v, *((-128, 127) if f == "s" else (0, 255)), at) & 0xFF)
                bend = op in BEND
            else:
                raise SoundError("%s: %r is no note, rest or command" % (at, w))
    if last not in LAST:
        raise SoundError("%s: the last track ends without `end` or `restart`" % where)
    for at, refs, pos, a, b in open_refs:
        for name in (a, b):
            if name not in labels:
                raise SoundError("%s: no label %s" % (at, name))
        refs.append((pos, labels[a], labels[b]))
    return [Track(raw, refs) for raw, refs in tracks]


def _read_play(line, raw, at):
    m = re.match(r"play (\w+)\.\.(\w+) x(\w+)((?: \w+=\S+)*)$", line)
    if not m:
        raise SoundError("%s: want `play FROM..TO xN`" % at)
    opts = dict(o.split("=", 1) for o in m[4].split())
    count = 0 if m[3] == "forever" else number(m[3], 1, 255, at)
    transpose = number(opts.pop("transpose", "0"), -32768, 32767, at)
    volume = [number(v, 0, 255, at) for v in opts.pop("volume", "$01,$01").split(",")]
    instruments = [KEEP if v == "keep" else number(v, 0, 254, at) for v in opts.pop("instruments", "keep").split(",")]
    if opts or len(volume) != 2:
        raise SoundError("%s: `play` knows transpose=N volume=$NN,$NN instruments=N,keep,..." % at)
    raw += bytes([PLAY, 0, 0, 0, 0, count]) + le16(transpose) + bytes(volume) + bytes([len(instruments)]) + bytes(instruments)
    return m[1], m[2]


def _read_step(w, raw, at):
    """A step of a bend -> does the bend go on?"""
    if w == "end_bend":
        raw.append(0)
        return False
    if w == "off":
        raw.append(2)
        return True
    if w.startswith("wait:"):
        raw += bytes([1, number(w[5:], 1, 256, at) & 0xFF])
        return True
    m = STEP.match(w)
    if not m:
        raise SoundError("%s: %r: a bend holds by+N:TICKS, by+N, wait:TICKS, off and end_bend" % (at, w))
    if m[2]:
        raw.append(number(m[1].lstrip("+"), -7, 7, at) + 8 << 4 | number(m[2], 0, 15, at))
    else:
        raw += bytes([number(m[3] or "3", 3, 15, at), number(m[1].lstrip("+"), -128, 127, at) & 0xFF])
    return True
