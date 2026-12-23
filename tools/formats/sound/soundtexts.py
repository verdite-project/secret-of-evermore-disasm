"""The small objects as text: effects, instruments, envelopes, echo settings, and the settings of the whole.

    effect 3:
        instrument 12, volume 100, time 40, pitch 1200, priority 128, voices $FF
    instrument 12: volume envelope 3, sample 7, pitch envelope 2, pan 50, echo 0, pitch_modulation
    volume_envelope 3: speed 1, smooth, loop 0..39, release 1
        0 0 12 20
    echo 0: delay 5, left 50, right 50, feedback 20, filter -8 -40 -80 9 -120 -121 80 0

What the fields mean: docs/formats/sound.md.
"""
import re

import soundlayout as L
from soundmodel import (ECHO, EFFECT, INSTRUMENT, INSTRUMENT_ENVELOPES, KINDS, PAN_ENV, PITCH_ENV, SAMPLE, VOLUME_ENV,
                   WAVE_ENV, SoundError, le16, word)

ENVELOPES = (VOLUME_ENV, PITCH_ENV, WAVE_ENV, PAN_ENV)
FLAGS = ((0x20, "pitch_modulation"), (0x40, "raw_pitch"), (0x80, "ends_with_sample"))
PARTS = {1: "volume", 2: "sample", 3: "pitch", 4: "pan", 5: "echo"}           # byte of an instrument
FILES = {"effects.txt": (EFFECT,), "instruments.txt": (INSTRUMENT,), "envelopes.txt": ENVELOPES, "echoes.txt": (ECHO,)}


def signed(v, bits=8):
    return v - (1 << bits) if v >> (bits - 1) else v


def number(text, lo, hi, at):
    try:
        v = int(text[1:], 16) if text.startswith("$") else int(text)
    except ValueError:
        raise SoundError("%s: %r is no number" % (at, text)) from None
    if not lo <= v <= hi:
        raise SoundError("%s: %s is not in %d to %d" % (at, text, lo, hi))
    return v


def lines_of(path, name):
    """[(line number, text)] without comments and empty lines."""
    with open(path, encoding="utf-8") as f:
        raw = f.read().split("\n")
    out = [(no, line.split("//", 1)[0].strip()) for no, line in enumerate(raw, 1)]
    return [(no, line) for no, line in out if line]


# ---------------------------------------------------------------------------------- bytes -> text
def write_effect(n, b):
    if len(b) != 1 + 8 * b[0]:
        raise SoundError("effect %d has another length than its count says" % n)
    out = ["effect %d:" % n]
    for i in range(b[0]):
        v = b[1 + 8 * i:9 + 8 * i]
        out.append("    instrument %d, volume %d, time %d, pitch %d, priority %d, voices $%02X" % (
            v[0], v[1], word(v, 2), signed(word(v, 4), 16), v[6], v[7]))
    return out


def write_instrument(n, b):
    parts = []
    for at, flag, kind in INSTRUMENT_ENVELOPES:
        if b[0] & flag:
            parts.append("%s %d" % ("echo" if kind == ECHO else PARTS[at].replace("sample", "wave") + " envelope", b[at]))
        elif at in (1, 2, 4):
            parts.append("%s %d" % (PARTS[at], b[at]))
        elif b[at]:
            raise SoundError("instrument %d: byte %d is not 0, but not used" % (n, at))
    parts += [name for bit, name in FLAGS if b[0] & bit]
    return ["instrument %d: %s" % (n, ", ".join(parts))]


def write_envelope(kind, n, b):
    size = 2 if kind == PITCH_ENV else 1
    if len(b) != 8 + size * b[5] or b[6] != size or b[4] > 1 or b[7] > 1:
        raise SoundError("%s %d: head %s" % (KINDS[kind], n, b[:8].hex()))
    parts = ["speed %d" % b[3]] + ["smooth"] * b[4] + ["alternate"] * b[7]
    if b[0] != 255 or b[1] != 255:
        parts.append("loop %d..%d" % (b[0], b[1]))
    if b[2] != 255:
        parts.append("release %d" % b[2])
    vals = [str(signed(word(b, 8 + 2 * i), 16) if size == 2 else b[8 + i]) for i in range(b[5])]
    return ["%s %d: %s" % (KINDS[kind], n, ", ".join(parts))] + ["    " + " ".join(vals[i:i + 20]) for i in range(0, len(vals), 20)]


def write_echo(n, b):
    return ["echo %d: delay %d, left %d, right %d, feedback %d, filter %s" % (
        (n, b[0], signed(b[1]), signed(b[2]), signed(b[3])) + (" ".join(str(signed(v)) for v in b[4:12]),))]


def write(kind, n, b):
    if kind == EFFECT:
        return write_effect(n, b)
    if kind == INSTRUMENT:
        return write_instrument(n, b)
    if kind == ECHO:
        return write_echo(n, b)
    return write_envelope(kind, n, b)


# ---------------------------------------------------------------------------------- text -> bytes
def fields(text, at):
    """`name value, name value, name` -> {name: value}."""
    out = {}
    for part in text.split(","):
        name, _, value = part.strip().rpartition(" ") if re.search(r" \S+$", part.strip()) else (part.strip(), "", None)
        if part.strip().startswith("filter "):
            name, value = part.strip().split(" ", 1)
        if not name or name in out:
            raise SoundError("%s: %r" % (at, part.strip()))
        out[name] = value
    return out


def _take(f, name, lo, hi, at, default=None):
    if name not in f:
        if default is None:
            raise SoundError("%s: `%s` is missing" % (at, name))
        return default
    v = f.pop(name)
    if v is None:
        raise SoundError("%s: `%s` wants a number" % (at, name))
    return number(v, lo, hi, at)


def _rest(f, at):
    if f:
        raise SoundError("%s: %s is not known here" % (at, ", ".join("`%s`" % k for k in f)))


def read_voice(text, at):
    f = fields(text, at)
    out = bytes([_take(f, "instrument", 0, 255, at), _take(f, "volume", 0, 255, at)]) + le16(_take(f, "time", 0, 65535, at))
    out += le16(_take(f, "pitch", -32768, 32767, at)) + bytes([_take(f, "priority", 0, 255, at), _take(f, "voices", 0, 255, at)])
    _rest(f, at)
    return out


def read_instrument(text, at):
    f = fields(text, at)
    b = bytearray(6)
    for pos, flag, kind in INSTRUMENT_ENVELOPES:
        name = PARTS[pos].replace("sample", "wave") + " envelope" if kind != ECHO else "echo"
        if name in f:
            if PARTS[pos] in f and kind != ECHO:
                raise SoundError("%s: `%s` and `%s`" % (at, PARTS[pos], name))
            b[0] |= flag
            b[pos] = _take(f, name, 0, 255, at)
        elif pos in (1, 2, 4):
            b[pos] = _take(f, PARTS[pos], 0, 255, at)
    for bit, name in FLAGS:
        if name in f and f[name] is None:
            b[0] |= bit
            f.pop(name)
    _rest(f, at)
    return bytes(b)


def read_envelope(kind, text, values, at):
    f = fields(text, at)
    loop = f.pop("loop", "255..255") or ""
    m = re.match(r"(\d+)\.\.(\d+)$", loop)
    if not m:
        raise SoundError("%s: want `loop FROM..TO`" % at)
    size = 2 if kind == PITCH_ENV else 1
    if not 1 <= len(values) <= (255 if size == 1 else 127):
        raise SoundError("%s: %d values (1 to %d)" % (at, len(values), 255 if size == 1 else 127))
    flags = []
    for name in ("smooth", "alternate"):
        flags.append(1 if name in f else 0)
        if f.pop(name, None) is not None:
            raise SoundError("%s: `%s` has no number" % (at, name))
    b = bytes([number(m[1], 0, 255, at), number(m[2], 0, 255, at), _take(f, "release", 0, 255, at, 255), _take(f, "speed", 0, 255, at),
               flags[0], len(values), size, flags[1]])
    _rest(f, at)
    if b[0] > b[1]:
        raise SoundError("%s: the loop ends in front of its start" % at)
    return b + b"".join(le16(number(v, -32768, 65535, where)) if size == 2 else bytes([number(v, 0, 255, where)]) for where, v in values)


def read_echo(text, at):
    f = fields(text, at)
    taps = (f.pop("filter", None) or "").split()
    if len(taps) != 8:
        raise SoundError("%s: `filter` wants 8 numbers" % at)
    b = bytes([_take(f, "delay", 0, 15, at)] + [_take(f, n, -128, 127, at) & 0xFF for n in ("left", "right", "feedback")])
    _rest(f, at)
    return b + bytes(number(v, -128, 127, at) & 0xFF for v in taps)


HEAD = re.compile(r"(%s) (\d+):\s*(.*)$" % "|".join(KINDS[1:]))


def read(path, name, kinds, objects):
    """Reads a file of FILES into objects[kind][number]."""
    group = []

    def close():
        if not group:
            return
        at, kind, n, text, rows = group
        if kind == EFFECT:
            if text:
                raise SoundError("%s: the voices stand in the next lines" % at)
            b = bytes([len(rows)]) + b"".join(read_voice(t, where) for where, t in rows)
        elif kind in ENVELOPES:
            b = read_envelope(kind, text, [(where, v) for where, t in rows for v in t.split()], at)
        else:
            if rows:
                raise SoundError("%s: more than one line" % rows[0][0])
            b = read_instrument(text, at) if kind == INSTRUMENT else read_echo(text, at)
        if n in objects[kind]:
            raise SoundError("%s: %s %d is there twice" % (at, KINDS[kind], n))
        objects[kind][n] = b
    for no, line in lines_of(path, name):
        at = "%s:%d" % (name, no)
        m = HEAD.match(line)
        if m:
            close()
            kind = KINDS.index(m[1])
            if kind not in kinds:
                raise SoundError("%s: this file holds %s" % (at, ", ".join(KINDS[k] for k in kinds)))
            group = [at, kind, number(m[2], 0, L.EFFECTS - 1 if kind == EFFECT else 254, at), m[3], []]
        elif group:
            group[4].append((at, line))
        else:
            raise SoundError("%s: %r" % (at, line))
    close()


# ---------------------------------------------------------------------------------- settings
def write_settings(d):
    lines = ["// Settings of the whole sound data.",
             "echo_buffer $%04X          // start of the echo buffer: the end of the memory for songs" % d.echo_page,
             "skip_ticks %d                // each song starts this many ticks after its beginning" % d.skip,
             "common_effects %s" % " ".join(str(n) for n in d.common), "",
             "// Words of the directory and bytes in the ROM that nothing reads."]
    lines += ["unused_word %d $%04X" % (i, v) for i, v in sorted(d.unused.items())]
    lines.append("unused_bytes %s" % " ".join("$%02X" % v for v in d.tail))
    return lines


def read_settings(path, name, d):
    seen = set()
    for no, line in lines_of(path, name):
        at = "%s:%d" % (name, no)
        key, *vals = line.split()
        if key in seen and key != "unused_word":
            raise SoundError("%s: `%s` is there twice" % (at, key))
        seen.add(key)
        if key == "echo_buffer" and len(vals) == 1:
            d.echo_page = number(vals[0], L.ARAM_OBJECTS, 0xFC00, at)
            if d.echo_page & 0xFF:
                raise SoundError("%s: want a whole page" % at)
        elif key == "skip_ticks" and len(vals) == 1:
            d.skip = number(vals[0], 0, 65535, at)
        elif key == "common_effects":
            d.common = effect_list(vals, at)
        elif key == "unused_word" and len(vals) == 2:
            d.unused[number(vals[0], 8, 15, at)] = number(vals[1], 0, 65535, at)
        elif key == "unused_bytes":
            d.tail = bytes(number(v, 0, 255, at) for v in vals)
        else:
            raise SoundError("%s: %r" % (at, line))
    if not {"echo_buffer", "common_effects"} <= seen:
        raise SoundError("%s: want `echo_buffer` and `common_effects`" % name)
    if {13, 14} & set(d.unused):
        raise SoundError("%s: the words 13 and 14 of the directory are used" % name)


def effect_list(vals, at):
    out = [number(v, 0, L.EFFECTS - 1, at) for v in vals]
    if len(set(out)) != len(out):
        raise SoundError("%s: an effect is there twice" % at)
    return out
