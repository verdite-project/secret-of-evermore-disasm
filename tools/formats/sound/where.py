"""Which songs the scripts of the maps play: `python tools/formats/sound/where.py [--maps]`

One line for each song: the maps whose scripts play it, with * when the script that runs on entering the map can do it.
`--maps`: one line for each map instead. Reads the scripts with tools/game/scripts.py (another folder: --scripts DIR).
"""
import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, HERE)

import soundlayout as L          # noqa: E402
import soundnames                # noqa: E402

SCRIPT_SONGS = 0x0C8442          # Sound_ScriptSongs in the ROM file
PLAY_SONG = 0x33                 # command of the scripts


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--maps", action="store_true")
    ap.add_argument("--scripts", default=os.path.join(ROOT, "tools", "game"), metavar="DIR")
    ap.add_argument("--rom", default=os.path.join(ROOT, "baserom.sfc"))
    a = ap.parse_args()
    sys.path.insert(0, a.scripts)
    import scripts
    s = scripts.Scripts(a.rom)

    def songs(roots):
        """Songs in the order of the script addresses; a number without a song is None."""
        out = []
        for _n, (code, args, *_rest) in sorted(s.walk(roots).items()):
            if code == PLAY_SONG:
                v = s.word(SCRIPT_SONGS + args[0])
                out.append(v if v < L.SONGS else None)
        return list(dict.fromkeys(out))
    entry = {m: songs([s.enter(m)]) for m in range(scripts.MAPS)}
    found = {m: songs(s.roots(m)) for m in range(scripts.MAPS)}
    if a.maps:
        for m in range(scripts.MAPS):
            print("map $%02X  %s" % (m, " ".join("%s%s" % ("none" if n is None else n, "*" if n in entry[m] else "") for n in found[m]) or "-"))
        return
    title = soundnames.songs()
    for n in range(L.SONGS):
        maps = ["$%02X%s" % (m, "*" if n in entry[m] else "") for m in range(scripts.MAPS) if n in found[m]]
        print("%2d %-14s %s" % (n, title.get(n, ""), " ".join(maps) or "no script of a map"))


if __name__ == "__main__":
    main()
