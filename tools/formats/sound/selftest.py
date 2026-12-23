"""Checks of the sound codec beyond the round trip.

    python tools/formats/sound/selftest.py errors            edits that must be refused, and some that must not
    python tools/formats/sound/selftest.py longer DIR        copies the asset tree to DIR and makes song 21 longer

`longer` prepares the check in the emulator (docs/formats/sound.md, "Check of a longer song"): song 21, which a run hears
a few seconds after the start, gets a phrase of 1,024 notes in front of its track 0. The asset tree itself is never changed.
"""
import contextlib
import io
import math
import os
import re
import shutil
import struct
import sys
import tempfile
import wave

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import soundcli as cli           # noqa: E402
import soundsamples as smp       # noqa: E402
from soundmodel import SoundError # noqa: E402

ASSETS = os.environ.get("EVERMORE_ASSETS") or os.path.join(cli.ROOT, "assets")
SONG = "songs/song_21.txt"
PHRASE = "c5:6 e5:6 g5:6 c6:6 g5:6 e5:6 c5:6 g4:6"       # no other track of the song has these lengths


def change(name, pattern, new):
    """An edit of a text file: the first match of the pattern is replaced."""
    def edit(tree):
        path = os.path.join(tree, *name.split("/"))
        with open(path, encoding="utf-8") as f:
            s, n = re.subn(pattern, lambda m: m.expand(new), f.read(), count=1, flags=re.M)
        if not n:
            raise AssertionError("%s: nothing matches %s" % (name, pattern))
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(s)
    return edit


def first_notes(text):
    """An edit that puts text in front of the notes of track 0 of SONG."""
    return change(SONG, r"\A([\s\S]*?track 0:\n.*\n)", r"\1    " + text + "\n")


def longer(out):
    if os.path.exists(out):
        sys.exit("selftest: %s is there already" % out)
    cli.ensure_assets(os.path.join(cli.ROOT, "baserom.sfc"), os.path.join(ASSETS, "sound"))
    shutil.copytree(ASSETS, out)
    first_notes("\n    ".join([PHRASE] * 128))(os.path.join(out, "sound"))
    print("song 21 is longer in %s" % out)


def sound(n, values):
    def edit(tree):
        with wave.open(os.path.join(tree, "samples", "%02d.wav" % n), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(32000)
            w.writeframes(struct.pack("<%dh" % len(values), *values))
    return edit


def several_songs(tree):
    """1,000 bytes more in each of three songs: sound memory has room for it, the ROM has not."""
    for n in (21, 22, 23):
        change("songs/song_%02d.txt" % n, r"\A([\s\S]*?track 0:\n.*\n)", r"\1    " + "c5:12 d5:14 " * 250 + "\n")(tree)


def errors():
    blocks = len(smp.read_files(os.path.join(ASSETS, "sound", "samples", "13"))[0]) // smp.BLOCK
    sine = [int(9000 * math.sin(i / 9)) for i in range(16 * blocks)]
    cases = [
        ("a changed note", first_notes("c5:12"), None),
        ("a comment", change(SONG, r"^track 0:", "// text\ntrack 0:"), None),
        ("a comment in the driver", change("program/driver/main.s", r"\A", "; text\n"), None),
        ("a sample of other values", sound(13, sine), None),
        ("a longer sample", sound(13, sine + [0] * 32), None),
        ("unknown command", first_notes("tempoo 4;"), "is no note, rest or command"),
        ("parameter too large", first_notes("volume 337;"), "is not in"),
        ("note out of range", first_notes("c99:12"), "note c99:12"),
        ("unknown label", change(SONG, r"play t5_1", "play t5_9"), "no label t5_9"),
        ("label twice", change(SONG, r"^t5_2:", "t5_1:"), "is there twice"),
        ("track without end", change(SONG, r"^    restart;", ""), "without `end` or `restart`"),
        ("unknown instrument", first_notes("instrument 200;"), "instrument 200 is used, but not defined"),
        ("unknown effect in a song", change(SONG, r"^effects ", "effects 95 "), "95 is not in 0 to 89"),
        ("effect missing", change("effects.txt", r"^effect 89:", "effect 88:"), "effect 88 is there twice"),
        ("unknown sample", change("instruments.txt", r"sample \d+", "sample 99"), "sample 99 is used, but not defined"),
        ("song longer than the room in the ROM", several_songs, "too long for its place"),
        ("sample longer than all room", sound(13, sine * 400), "too long for its place|fills sound memory"),
        ("echo buffer in the songs", change("settings.txt", r"echo_buffer \S+", "echo_buffer $8000"), "echo buffer"),
        ("driver of another length", change("program/driver/main.s", r"\A", "        nop\n"), "takes|more than"),
    ]
    bad = 0
    for name, edit, want in cases:
        with tempfile.TemporaryDirectory() as tmp:
            tree = os.path.join(tmp, "sound")
            shutil.copytree(os.path.join(ASSETS, "sound"), tree)
            edit(tree)
            try:
                with contextlib.redirect_stderr(io.StringIO()):
                    cli.build(tree)
                got = None
            except SoundError as e:
                got = str(e)
        ok = got is None if want is None else got is not None and re.search(want, got)
        bad += not ok
        print("%-6s %-38s %s" % ("ok" if ok else "WRONG", name, got or "built"))
    print("sound codec self-test: %d case(s), %d failure(s)" % (len(cases), bad))
    return bad


if __name__ == "__main__":
    if sys.argv[1:] == ["errors"]:
        sys.exit(1 if errors() else 0)
    elif len(sys.argv) == 3 and sys.argv[1] == "longer":
        longer(sys.argv[2])
    else:
        sys.exit(__doc__)
