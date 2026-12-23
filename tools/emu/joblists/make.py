"""make.py -- writes the job lists of this directory from the tables and scripts of the ROM and from the rules below.

    python tools/emu/joblists/make.py            maps.jsonl

maps.jsonl    one job for each of the 127 maps: the game's own map change (script command $22) to a place where a script sends the player,
              with all weapons and formulas, then the input profile `visit`

The lists are tracked; docs/emulator-runs.md says how they are run.
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path[:0] = [os.path.join(ROOT, "tools"), os.path.join(ROOT, "tools", "game")]
import scripts                                                  # noqa: E402  (tools/game/scripts.py)

HERE = os.path.dirname(os.path.abspath(__file__))
CONTROL = "build/emu/states/control.mss"
LIFE = [["7E0A35", "E703"], ["7E4EB3", "E703"], ["7E0A7F", "E703"], ["7E4F61", "E703"]]      # 999 of 999, boy and dog, written every frame
POINTS = {0x15: (20, 20), 0x31: (20, 20), 0x53: (20, 20), 0x61: (20, 20)}                    # maps to which no script leads
WEAPON_FLAGS = ["%03X" % (8 * (0x22DA - 0x2258) + 1 + i) for i in range(13)]


def warp(m, entries, k=0):
    e = sorted(entries.get(m, {}).items(), key=lambda t: (t[1][0] is None, t[0]))
    if not e:
        return {"warp": "%02X" % m, "at": list(POINTS[m])}
    (x, y), (kind, _) = e[k % len(e)]
    return {"warp": "%02X" % m, "at": [x, y], "kind": kind or 0}


def job(i, action, frames, require, **more):
    d = {"id": i, "state": CONTROL}
    if action:
        d["action"] = action
    d.update({"frames": frames, "set": "forced" if action else "legit"}, **more)
    d["require"] = require
    return d


def armed(n):
    """The dog comes along, all weapons are there and number n is in the hand."""
    return {"flags": ["-048", "-049"] + WEAPON_FLAGS, "poke": {"2441": 2 + 2 * (n % 13)}}


def write(name, jobs):
    with open(os.path.join(HERE, name), "w", encoding="utf-8", newline="\n") as f:
        for j in jobs:
            f.write(json.dumps(j) + "\n")
    print("%-14s %4d jobs %7d frames" % (name, len(jobs), sum(j["frames"] for j in jobs)))


def main():
    s = scripts.Scripts()
    entries = s.entries()
    write("maps.jsonl", [job("map_%02X" % m, dict(armed(m), **warp(m, entries)), 900, [{"map": "%02X" % m}],
                             profile="visit", seed=m, input_after=60, repoke=LIFE) for m in range(scripts.MAPS)])


if __name__ == "__main__":
    main()
