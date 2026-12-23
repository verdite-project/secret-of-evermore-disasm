"""Names of songs, and the labels of the objects in the ROM."""
import os

import soundlayout as L
import soundmodel as M

HERE = os.path.dirname(os.path.abspath(__file__))
KIND_LABELS = ("Sample%02d", "Effect%02d", "Instrument%03d", "WaveEnvelope%d", "VolumeEnvelope%02d", "PitchEnvelope%02d", "PanEnvelope%d", "Echo%d")
HEAD = """# Labels inside the sound data (tools/formats/sound). Written by `python tools/formats/sound/cli.py labels`; do not edit.
"""


def songs():
    """{song: name} of songs.txt: only songs that a run or a script was seen to play in a known place."""
    out = {}
    with open(os.path.join(HERE, "songs.txt"), encoding="utf-8") as f:
        for line in f:
            line = line.split("#")[0].split()
            if line:
                out[int(line[0])] = line[1]
    return out


def object_label(kind, n):
    if kind == "song":
        return "Song%02d" % n
    if kind == "track":
        return "Song%02d_Track%d" % n
    return KIND_LABELS[kind] % n


def labels(position):
    """{label: position in the stream} from the positions that Data.build() gives."""
    head = 3 + 3 * L.PACKS
    out = {"Sound_LastPack": 0, "Sound_SongCount": 1, "Sound_EffectCount": 2, "Sound_PackTable": 3,
           "Sound_SongPacks": head, "Sound_EffectPacks": head + L.SONGS}
    for key, pos in position.items():
        if key == "directory":
            name = "Directory"
        elif key[0] == "pack":
            name = "Pack%02d" % key[1]
        elif key[0] == "entry":
            name = "Pack%02d_%sEntry" % (key[1], object_label(*key[2:]))
        else:
            name = object_label(*key)
        out["Sound_" + name] = pos
    return out


def label_file(rom):
    """Text of db/assets/labels/sound/labels.txt."""
    found = labels(M.parse(rom).build()[2])
    lines = []
    for name, pos in sorted(found.items(), key=lambda t: t[1]):
        a = L.address(pos)
        lines.append("%02X:%04X %s %s" % (a >> 16, a & 0xFFFF, "table" if name == "Sound_PackTable" else "data", name))
    return HEAD + "\n".join(lines) + "\n"
