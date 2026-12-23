"""Which songs the scripts of the maps play: `python tools/formats/sound/where.py [--maps]`

One line for each song: the maps whose scripts play it, with * when the script that runs on entering the map can do it.
`--maps`: one line for each map instead. The scripts are followed with the reader of the script codec (tools/formats/script/scriptrom.py).
"""
import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
sys.path[:0] = [HERE, os.path.join(ROOT, "tools", "formats", "script")]

import scriptlang                # noqa: E402
import scriptrom as S            # noqa: E402
import soundlayout as L          # noqa: E402
import soundnames                # noqa: E402

SCRIPT_SONGS = 0x0C8442          # Sound_ScriptSongs in the ROM file


def songs(rom, image, roots):
    """Songs that the scripts from these addresses on can play, in the order of the script addresses; a number without a song is None."""
    seen, todo, out = {}, [v for v in roots if v], []
    while todo:
        p = todo.pop()
        while p not in seen:
            c = seen[p] = scriptlang.decode(rom.data, p)
            todo += [v for _kind, v in S.targets(c, rom)]
            if scriptlang.ends(c):
                break
            p = c.next
    for _at, c in sorted(seen.items()):
        if scriptlang.SPECS[c.number].name == "play_music":
            at = SCRIPT_SONGS + c.args[0]
            v = image[at] | image[at + 1] << 8
            out.append(v if v < L.SONGS else None)
    return list(dict.fromkeys(out))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--maps", action="store_true")
    ap.add_argument("--rom", default=os.path.join(ROOT, "baserom.sfc"))
    a = ap.parse_args()
    with open(a.rom, "rb") as f:
        image = f.read()
    rom = S.Rom(image)
    entry = {m: songs(rom, image, [rom.map_scripts[m]]) for m in range(S.MAPS)}
    found = {m: songs(rom, image, [rom.map_scripts[m]] + [rom.table[i] for _kind, _n, i in rom.areas(m)]) for m in range(S.MAPS)}
    if a.maps:
        for m in range(S.MAPS):
            print("map $%02X  %s" % (m, " ".join("%s%s" % ("none" if n is None else n, "*" if n in entry[m] else "") for n in found[m]) or "-"))
        return
    title = soundnames.songs()
    for n in range(L.SONGS):
        maps = ["$%02X%s" % (m, "*" if n in entry[m] else "") for m in range(S.MAPS) if n in found[m]]
        print("%2d %-14s %s" % (n, title.get(n, ""), " ".join(maps) or "no script of a map"))


if __name__ == "__main__":
    main()
