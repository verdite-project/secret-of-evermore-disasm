"""Asks the event scripts: what belongs to a map, who stands there, where it leads, who sets and tests a flag.

    python tools/game/mapscripts.py maps [25 26 ..]        the maps: name, region, size, scripts, who puts things there, exits, places it is entered from
    python tools/game/mapscripts.py scripts 25             the scripts of a map: address, size, what starts it, flags, exits; `common` for the shared ones
    python tools/game/mapscripts.py who 25                 who is put on a map: kind, place, the script that does it, the scripts it gets
    python tools/game/mapscripts.py exits [25 ..]          every change of the map: from, script, area, to
    python tools/game/mapscripts.py way                    the maps in the order in which they are reached from the first one
    python tools/game/mapscripts.py flags 22EB.5 name ..   every place that sets, clears, tests a flag or variable; without one: all of them, counted
    python tools/game/mapscripts.py flags --map 25         the cells that scripts of a map name, and which other maps do
    python tools/game/mapscripts.py text 25                the texts of a map by script (dialogue: keep the output under build/)
    python tools/game/mapscripts.py calls NAME             who starts, calls or hangs up a script
    python tools/game/mapscripts.py unnamed [gothica]      how many scripts, flags and variables have no name yet: everywhere, or in a region
    python tools/game/mapscripts.py unnamed 25 [26 ..]     the same for maps, and which they are

Numbers of maps are hexadecimal, or names of maps.txt. The scripts come from the ROM, the names from db/script/ (docs/script.md, "Names").
A script here is what lies between its label and the next one that is no jump label; what is reached only by a jump belongs to it.
"""
import argparse
import collections
import os
import re
import sys

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path[:0] = [os.path.join(ROOT, "tools", "formats", "script"), os.path.join(ROOT, "tools")]
import scriptfiles as T          # noqa: E402
import scriptlang as L           # noqa: E402
import scriptnames as N          # noqa: E402
import scriptrom as S            # noqa: E402

MAP_NAMES, MAP_NAME_OFFSETS = 0x2C8000, 0x21FE96
Script = collections.namedtuple("Script", "name at end file commands")


def owner(file):
    m = re.match(r"map_([0-9A-F]{2})", file)
    return int(m[1], 16) if m else None


class Game:
    def __init__(self):
        with open(os.path.join(ROOT, "baserom.sfc"), "rb") as f:
            self.image = f.read()
        self.names = N.load()
        self.x = T.Extractor(self.image, self.names)
        self.rom, self.scripts = self.x.rom, []
        for r in self.x.ranges:
            now = None
            for c in self.x.listed.get(r.start, ()):
                mine = [n for n in self.x.labels.get(c.at, ()) if not re.fullmatch(r"L\d+", n)]
                if mine or now is None:
                    now = Script(mine[0] if mine else r.name, c.at, [0], r.name, [])
                    self.scripts.append(now)
                now.commands.append(c)
                now.end[0] = c.next
        self.at = {s.at: s for s in self.scripts}
        self.areas = {self.rom.table[a[0]]: (m, *a[2:]) for m in range(S.MAPS) for a in S.places(self.rom, m)}

    def title(self, m):
        return self.names.maps[m].name if m in self.names.maps else "$%02X" % m

    def old_name(self, n):
        """The name in the list that nothing reads."""
        w = self.image[MAP_NAME_OFFSETS + 2 * n] | self.image[MAP_NAME_OFFSETS + 2 * n + 1] << 8
        a = MAP_NAMES + (w & 0x7FFF)
        return self.image[a:self.image.index(b"\0", a)].decode("latin-1").strip()

    def number(self, text):
        for n, m in self.names.maps.items():
            if text.upper() in (m.name, "MAP_" + m.name):
                return n
        if not re.fullmatch(r"\$?[0-9A-Fa-f]{1,2}", text):
            raise SystemExit("no map %s" % text)
        return int(text.lstrip("$"), 16)

    def file(self, name):
        return self.names.of(name)

    def of(self, m):
        """The scripts in the files of a map; "common" for the shared ones."""
        return [s for s in self.scripts if (s.file == "common" if m == "common" else owner(s.file) == m)]

    def exits(self, s):
        """[(to, x, y)] of a script, with those of the scripts it calls."""
        out, seen, todo = [], set(), [s]
        while todo:
            t = todo.pop()
            if t.at in seen:
                continue
            seen.add(t.at)
            for c in t.commands:
                name = L.SPECS[c.number].name
                if name == "load_map" and c.at in self.x.walked.commands:
                    out.append((c.args[2], c.args[0], c.args[1]))
                elif name == "call":
                    todo += [self.at[v] for _k, v in S.targets(c, self.rom) if v in self.at]
        return sorted(set(out))


def cells(tree, write=False):
    """[(tree of a cell, "read" or how it is written)] in an argument."""
    if isinstance(tree, list):
        return [c for t in tree for c in cells(t)]
    if not isinstance(tree, tuple):
        return []
    if tree[0] == "var":
        return [(tree, "=" if write else "?")]
    return [c for t in tree[1:] if isinstance(t, tuple) for c in cells(t)]


def uses(c):
    """[(cell, how)] of a command: `+` sets a flag, `-` clears it, `= value` stores, `?` reads."""
    spec, out = L.SPECS[c.number], []
    for i, (p, a) in enumerate(zip(spec.params, c.args)):
        if i == 0 and spec.name == "set_flag":
            v = c.args[1]
            out.append((a, {0: "-", 1: "+"}.get(v[1], "=") if v[0] == "num" else "="))
        elif p.type.startswith("var") or i == 0 and spec.name in ("set", "set_word"):
            v = c.args[1] if spec.name in ("set", "set_word") else None
            n = v if isinstance(v, int) else v[1] if isinstance(v, tuple) and v[0] == "num" else None
            out.append((a, "= %s" % n if n is not None else "="))
        elif p.type.startswith("flag"):
            out.append((a, "?"))
        else:
            out += cells(a)
    return out


def shared(tree):
    """A cell that is not the script's own."""
    kind = tree[1].split(".")[0]
    return not kind.endswith("L")


def table(rows, head=None):
    rows = [[str(x) for x in r] for r in rows]
    if not rows:
        return
    wide = [max(len(r[i]) for r in rows) for i in range(len(rows[0]) - 1)]
    for r in rows:
        print("  ".join([x.ljust(w) for x, w in zip(r, wide)] + [r[-1]]).rstrip())


def show_maps(g, wanted):
    into = collections.defaultdict(set)
    for s in g.scripts:
        for to, _x, _y in g.exits(s):
            if owner(s.file) is not None and owner(s.file) != to:
                into[to].add(owner(s.file))
    rows = []
    for m in wanted:
        named, mine = g.names.maps.get(m), g.of(m)
        p = int.from_bytes(g.image[S.MAP_HEADERS + 4 * m:S.MAP_HEADERS + 4 * m + 3], "little")
        p = (p >> 16 & 0x3F) << 16 | p & 0xFFFF
        out = sorted({to for s in mine for to, _x, _y in g.exits(s)} - {m})
        rows.append(["$%02X" % m, g.title(m), named.region if named else "-", "%dx%d" % (2 * g.image[p + 2], 2 * g.image[p + 3]), "%d scripts" % len(mine),
                     "to " + (" ".join(g.title(t) for t in out) or "-") + "; from " + (" ".join(g.title(t) for t in sorted(into[m])) or "-") +
                     " [%s]" % g.old_name(m)])
    table(rows)


def spawns(g, s):
    """[(kind, place, script that is given, how)] of what a script puts on the map."""
    out, last, made = [], None, {}
    names = g.file(s.file)
    for c in s.commands:
        spec, a = L.SPECS[c.number], c.args
        if spec.name in ("spawn", "spawn_tile", "spawn_later"):
            at = [L.show_tree(v, names) if isinstance(v, tuple) else str(v) for v in a[-2:]]
            last = [g.names.constants.show("kind", a[0]) or "kind %d" % a[0], ", ".join(at) + (" dots" if spec.name == "spawn" else ""), []]
            out.append(last)
        elif spec.name == "set" and a[1] == ("val", "lastSpawned"):
            made[a[0]] = last
        elif spec.name in ("on_talk", "on_event") and not S.nothing(c):
            who = last if a[0] == ("val", "lastSpawned") else made.get(a[0])
            index = S.table_index("script", a[-1][2], g.rom)
            if who and index is not None:
                who[2].append(g.x.table[index])
    return out


def show_who(g, m):
    table([[kind, at, s.name, "" if not given else "-> " + ", ".join(given)] for s in g.of(m) for kind, at, given in spawns(g, s)])


def show_exits(g, wanted):
    rows = []
    for m in wanted:
        for s in g.of(m):
            a = g.areas.get(s.at)
            for to, x, y in g.exits(s):
                rows.append([g.title(m), s.name, "%s %d-%d, %d-%d" % a[1:] if a else "-", "-> %s %d, %d" % (g.title(to), x, y)])
    table(rows)


def show_way(g):
    start = g.rom.word(2)
    seen, todo = {start: None}, [start]
    leads = collections.defaultdict(list)
    for s in g.scripts:
        if owner(s.file) is not None:
            leads[owner(s.file)] += [t for t, _x, _y in g.exits(s)]
    while todo:
        m = todo.pop(0)
        for t in dict.fromkeys(leads[m]):
            if t not in seen:
                seen[t] = m
                todo.append(t)
    table([["$%02X" % m, g.title(m), "from " + g.title(f) if f is not None else "start"] for m, f in seen.items()])
    print("not reached from there: " + (" ".join(g.title(m) for m in range(S.MAPS) if m not in seen) or "none"))


def show_scripts(g, m):
    rows = []
    for s in g.of(m):
        how = collections.OrderedDict()
        names = g.file(s.file)
        for c in s.commands:
            for t, sign in uses(c):
                if t[1].startswith("flag") and shared(t):
                    how.setdefault(L.show_variable(t, names), set()).add(sign)
        a = S.address(s.at)
        rows.append(["%02X:%04X" % (a >> 16, a & 0xFFFF), s.name, s.end[0] - s.at, "; ".join(g.x.notes.get(s.at, [])) or "called",
                     " ".join("".join(sorted(v)) + k for k, v in how.items()) + "".join(" -> " + g.title(t) for t, _x, _y in g.exits(s))])
    table(rows)


def show_flags(g, wanted, only):
    where = collections.defaultdict(list)
    for s in g.scripts:
        for c in s.commands:
            for t, sign in uses(c):
                if shared(t):
                    where[t].append((s, sign))
    if only is not None:
        here = {t for t, u in where.items() if any(owner(s.file) == only for s, _w in u)}
    if not wanted:
        rows = []
        for t in sorted(where if only is None else here, key=lambda t: (t[1][:4] == "flag", t[1], t[2])):
            maps = sorted({s.file for s, _w in where[t]})
            signs = collections.Counter(w.split()[0] for _s, w in where[t])
            local = {names.vars[t] for names in map(g.file, maps) if t in names.vars}
            rows.append([L.show_variable(t, L.Names()), " / ".join(sorted(local)) or "-", " ".join("%s%d" % x for x in sorted(signs.items())),
                         " ".join(maps[:9]) + (" and %d more" % (len(maps) - 9) if len(maps) > 9 else "")])
        table(rows)
        return
    for w in wanted:
        m = re.fullmatch(r"\$?([0-9A-Fa-f]{4})(\.[0-7])?", w)
        if m:
            found = [t for t in where if re.search(r"\$%s%s\b" % (m[1].upper(), re.escape(m[2]) if m[2] else ""), L.show_variable(t, L.Names()))]
        else:
            found = [t for t in where if any(w == g.file(s.file).vars.get(t) for s, _x in where[t])]
        if not found:
            print("no script names %s" % w)
        for t in sorted(found):
            print("%s  %s" % (L.show_variable(t, L.Names()), g.names.vars.get(t, "")))
            by = collections.OrderedDict()
            for s, how in where[t]:
                by.setdefault((s.file, s.name), []).append(how)
            table([["   ", " ".join(dict.fromkeys(how)), g.title(owner(f)) if owner(f) is not None else f, n] for (f, n), how in by.items()])


def show_texts(g, m):
    for s in g.of(m):
        said = [g.x.texts[v] for c in s.commands for p, v in zip(L.SPECS[c.number].params, c.args) if p.type == "text" and v < len(g.x.texts)]
        if said:
            print("%s   (%s)" % (s.name, "; ".join(g.x.notes.get(s.at, [])) or "called"))
            print("".join("    %s\n" % t for t in said), end="")


def show_calls(g, name):
    target = next((s for s in g.scripts if s.name == name), None)
    if target is None:
        raise SystemExit("no script %s" % name)
    print("%s  %s: %s" % (target.file, name, "; ".join(g.x.notes.get(target.at, [])) or "-"))
    rows = []
    for s in g.scripts:
        n = collections.Counter(L.SPECS[c.number].name for c in s.commands for _k, v in S.targets(c, g.rom) if v == target.at)
        rows += [["   ", s.file, s.name, "%s %d" % x] for x in n.items()]
    table(rows)


def show_unnamed(g, wanted):
    """wanted: regions or maps; none = all. Maps that are named one by one also list what is left."""
    regions = {m.region for m in g.names.maps.values()}
    single = ["common" if w == "common" else g.number(w) for w in wanted if w not in regions]
    maps = [m for m in range(S.MAPS) if not wanted or m in g.names.maps and g.names.maps[m].region in wanted]
    rows, total, left = [], [0] * 4, []
    for m in list(dict.fromkeys(maps + single + (["common"] if not wanted else []))):
        mine = g.of(m)
        if not mine:
            continue
        found = {t for s in mine for c in s.commands for t, _w in uses(c) if shared(t)}
        names = g.file(mine[0].file)
        n = [len(mine), sum(not N.SCRIPT.fullmatch(s.name) for s in mine), len(found), sum(t not in names.vars for t in found)]
        total = [a + b for a, b in zip(total, n)]
        if m in single:
            left += [["   ", "$%02X" % m if m != "common" else m, x] for x in
                     [s.name for s in mine if not N.SCRIPT.fullmatch(s.name)] + sorted(L.show_variable(t, L.Names()) for t in found if t not in names.vars)]
        rows.append(["$%02X" % m if m != "common" else m, g.title(m) if m != "common" else ""] + ["%d of %d scripts" % (n[1], n[0]), "%d of %d cells" % (n[3], n[2])])
    table(rows + [["all", "", "%d of %d scripts" % (total[1], total[0]), "%d of %d cells (each counted for every map)" % (total[3], total[2])]])
    table(left)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=("maps", "scripts", "who", "exits", "way", "flags", "text", "calls", "unnamed"))
    ap.add_argument("names", nargs="*")
    ap.add_argument("--map", help="of flags: only the cells that this map names")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        g = Game()
        if a.what in ("scripts", "who", "text", "calls") and len(a.names) != 1:
            ap.error("%s wants one name or number" % a.what)
        if a.what in ("maps", "exits"):
            wanted = [g.number(x) for x in a.names] or range(S.MAPS)
            (show_maps if a.what == "maps" else show_exits)(g, wanted)
        elif a.what in ("scripts", "who", "text"):
            m = "common" if a.names[0] == "common" else g.number(a.names[0])
            {"scripts": show_scripts, "who": show_who, "text": show_texts}[a.what](g, m)
        elif a.what == "way":
            show_way(g)
        elif a.what == "flags":
            show_flags(g, a.names, g.number(a.map) if a.map else None)
        elif a.what == "calls":
            show_calls(g, a.names[0])
        else:
            show_unnamed(g, a.names)
    except L.ScriptError as e:
        raise SystemExit("error: %s" % e)


if __name__ == "__main__":
    main()
