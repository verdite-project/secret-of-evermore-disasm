"""Proposes names for the scripts of a map that follow a pattern: entering, ways out, things to find and chests, with their flags.

    python tools/game/proposenames.py 38 Jungle [--labels build/map_38.lst] [--names build/map_38.names]

38 is the map, Jungle the place that the names begin with. --labels gets the lines for `python tools/formats/script/cli.py name FILE`,
--names those for db/script/names/<region>.txt; without them both are printed. What has a name already is left out. Everything else has to be read:
the tool looks only for scripts that do nothing but this one thing. The files are those of assets/script/.
"""
import argparse
import collections
import glob
import os
import re
import sys

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "formats", "script"))

import scriptnames as N       # noqa: E402

AUTOMATIC = re.compile(r"(map_[0-9A-F]{2}(_part\d+)?_(step|look|sub|enter)(_\d+)?|script_[0-9A-F]{3})$")
GIFT = {"Gift_PickUp": ("Find%s", "Found"), "Gift_OpenChest": ("Open%sChest", "Taken"), "Gift_OpenThing": ("Open%s", "Taken")}
FOUND = re.compile(r"(end|call Gift_\w+\(\)|gift\w+ :?= .*|if \(flag\[\$\w+\.\d\]\) goto \w+|flag\[\$\w+\.\d\] = giftTaken)$")
LEFT = re.compile(r"(end|call (Leave_\w+|Music_\w+|Screen_\w+)\(\)|load_map .*|goto \w+|(if|unless) .* goto \w+|(entrance|musicStopped|arrivalWay|arriving) = .*|sleep .*)$")


def camel(name):
    return "".join(w[:1] + w[1:].lower() for w in name.split("_"))


def blocks(map_):
    """[(name, [command])] of the scripts of a map; a goto label belongs to the script before it. What nothing reaches is left out."""
    out = []
    for path in sorted(glob.glob(os.path.join(ROOT, "assets", "script", "map_%02X*.txt" % map_))):
        dead = False
        with open(path, encoding="utf-8") as f:
            for line in f:
                dead = dead and not re.match(r"\w+:$", line) or line.strip() == "; not reached:"
                line = line.split(";")[0].rstrip()
                m = re.match(r"(\w+):$", line)
                if m and not re.fullmatch(r"L\d+", m[1]):
                    out.append((m[1], []))
                elif line.startswith("    ") and out and not dead:
                    out[-1][1].append(line.strip())
    return out


def numbered(found):
    """[(key, name with %s for the number)] -> {key: name}: the only one of its name has no number."""
    count, seen, out = collections.Counter(n for _k, n in found), collections.Counter(), {}
    for key, name in found:
        seen[name] += 1
        out[key] = name % (seen[name] if count[name] > 1 else "")
    return out


def propose(map_, place):
    """({script: name}, {flag: name}) of a map."""
    scripts, flags, small = [], [], place[0].lower() + place[1:]
    for name, body in blocks(map_):
        text = "\n".join(body)
        items = re.findall(r"giftItem = ITEM_(\w+)", text)
        gifts = [c for c in re.findall(r"call (\w+)", text) if c in GIFT]
        marks = re.findall(r"flag\[(\$\w+\.\d)\] = giftTaken", text)
        if len(items) == len(gifts) == len(marks) == 1:
            flags.append((marks[0], small + camel(items[0]) + "%s" + GIFT[gifts[0]][1]))
        if name.endswith("_enter") and AUTOMATIC.fullmatch(name):
            scripts.append((name, place + "_Enter%s"))
        elif AUTOMATIC.fullmatch(name) and len(items) == len(gifts) == 1 and all(FOUND.match(c) for c in body):
            scripts.append((name, place + "_" + GIFT[gifts[0]][0] % camel(items[0]) + "%s"))
        elif AUTOMATIC.fullmatch(name) and all(LEFT.match(c) for c in body):
            to = list(dict.fromkeys(re.findall(r"load_map .*, MAP_(\w+)", text)))
            if to:
                scripts.append((name, place + "_GoTo" + "Or".join(camel(t) for t in to[:2]) + "%s"))
    return numbered(scripts), numbered(list(dict.fromkeys(flags)))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("map")
    ap.add_argument("place")
    ap.add_argument("--labels")
    ap.add_argument("--names")
    a = ap.parse_args()
    map_ = int(a.map.lstrip("$"), 16)
    scripts, flags = propose(map_, a.place)
    for path, rows in ((a.labels, ["%s %s" % x for x in scripts.items()]), (a.names, ["%-9s %s" % x for x in flags.items()])):
        text = "".join(r + "\n" for r in rows)
        if path:
            with open(path, "w", encoding="utf-8", newline="\n") as f:
                f.write(text)
        else:
            print(text, end="")
    print("%d of %d scripts, %d flags" % (len(scripts), len(blocks(map_)), len(flags)), file=sys.stderr)


if __name__ == "__main__":
    main()
