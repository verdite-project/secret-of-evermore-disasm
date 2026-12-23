"""Maps as files: map.txt, map.tmx and states.tmx for each, read and written. docs/formats/maps.md describes them.

The .tmx files are those of the map editor Tiled, with the cells as comma separated numbers. The numbers of the tiles in them:

    tiles, first number 1         256 * palette + place of the tile among the tiles of the map; animated ones count from 255 down
    priority, first number 2049   the same, in front of the sprites
    attributes, first number 4097 16 for each digit of the word; then the word $FFFF and the mark for a changed cell
"""
import os
import re
import xml.etree.ElementTree as xml

import maprecord as M
import romdata as R

FRONT, ATTRIBUTES = 2049, 4097
ODD_WORD, MARK = ATTRIBUTES + 64, ATTRIBUTES + 65
FLIP_X, FLIP_Y, FLIP_D = 0x80000000, 0x40000000, 0x20000000
NIBBLES = (("solid", 0), ("level", 4), ("special", 8), ("flags", 12))
ACROSS = 48                             # cells in a row of states.tmx
ZERO = (0, 0, 0)


def spans(numbers):
    """1 2 3 7 6 5 -> "1-3 7-5" """
    out = []
    for n in numbers:
        if out and len(out[-1]) == 1 and abs(n - out[-1][0]) == 1 or out and len(out[-1]) > 1 and n - out[-1][-1] == out[-1][-1] - out[-1][-2]:
            out[-1].append(n)
        else:
            out.append([n])
    return " ".join("%d-%d" % (s[0], s[-1]) if len(s) > 1 else str(s[0]) for s in out)


def unspan(tokens):
    out = []
    for token in tokens:
        a, _, b = token.partition("-")
        a, b = int(a), int(b or a)
        out += range(a, b + 1) if a <= b else range(a, b - 1, -1)
    return out


# ---- names of the scripts of the triggers ------------------------------------------------------------------------------------------------

class Scripts:
    """The table of scripts at D2:801B...: a trigger holds an offset in it. In the files it has the name the script codec gives the entry."""

    def __init__(self, directory):
        """directory: assets/script, or None for the names in the original."""
        names = None
        path = directory and os.path.join(directory, "tables.txt")
        if path and os.path.isfile(path):
            with open(path, encoding="utf-8") as f:
                found = [line.split(";")[0].split() for line in f]
            names = [t[1] for kind in ("area", "script") for t in found if len(t) == 2 and t[0] == kind]
        if names is None:
            import importlib
            import sys
            here = os.path.join(R.HERE, "script")
            if here not in sys.path:
                sys.path.append(here)
            s = importlib.import_module("scriptrom")
            names = s.table_names(s.Rom(R.rom()))
        self.names, self.offsets = names, {n: 3 * i for i, n in enumerate(names)}

    def name(self, offset):
        return self.names[offset // 3] if offset % 3 == 0 and offset // 3 < len(self.names) else "$%04X" % offset

    def offset(self, name):
        if name.startswith("$"):
            return int(name[1:], 16)
        if name not in self.offsets:
            raise M.MapError("no script %s in assets/script/tables.txt" % name)
        return self.offsets[name]


# ---- cells <-> numbers of Tiled ------------------------------------------------------------------------------------------------------------

def to_gid(word, m):
    if word == 0xFFFF:
        return ODD_WORD
    tile = word & 0x3FF
    k = (tile >> 5) * 8 + ((tile & 31) >> 1)
    if tile & 0x11 or k >= len(m.tiles) + len(m.animated):
        raise M.MapError("word $%04X is no tile of the map" % word)
    if k >= len(m.tiles):
        k = 255 - (k - len(m.tiles))
    return (FRONT if word & 0x2000 else 1) + (word >> 10 & 7) * 256 + k | (FLIP_X if word & 0x4000 else 0) | (FLIP_Y if word & 0x8000 else 0)


def from_gid(gid, m):
    if gid & FLIP_D:
        raise M.MapError("a turned tile: only mirroring is possible")
    flips, gid = (0x4000 if gid & FLIP_X else 0) | (0x8000 if gid & FLIP_Y else 0), gid & 0x1FFFFFFF
    if gid == 0:
        return 0
    if gid == ODD_WORD:
        return 0xFFFF
    if gid >= ATTRIBUTES:
        raise M.MapError("a tile of `attributes` in a layer of pictures")
    front = gid >= FRONT
    n = gid - (FRONT if front else 1)
    k = n & 255
    if k >= len(m.tiles):
        k = len(m.tiles) + 255 - k
        if k >= len(m.tiles) + len(m.animated):
            raise M.MapError("tile %d: the map has %d tiles and %d animated ones" % (n & 255, len(m.tiles), len(m.animated)))
    return (k >> 3 << 5) + ((k & 7) << 1) | n >> 8 << 10 | (0x2000 if front else 0) | flips


# ---- text ------------------------------------------------------------------------------------------------------------------------------------

def block_text(b):
    return "%04X:%04X:%04X" % b


def text_of(m, number):
    out = ["# Map $%02X. The cells, triggers and moving parts are in map.tmx and states.tmx. docs/formats/maps.md" % number, "",
           "origin    %d %d          # added to a place on the map before it is compared with a trigger" % m.origin,
           "screens   %02X %02X %02X %02X   # TM TS CGADSUB CGWSEL" % m.screens,
           "scroll    %d" % m.scroll]
    out += ["flags     $%04X" % m.flags] if m.flags else []
    out += ["unused    $%04X" % m.unused] if m.unused else []
    out += ["", "# palettes 1-7 of the background, then others to exchange with them (assets/gfx/palettes/maps.txt)",
            "palettes  " + " ".join(map(str, m.palettes))]
    if m.cycles:
        out += ["", "# first colour (palette * 16 + colour), colours, frames for a step (below 0: the other way round)"]
        out += ["cycle     %d %d %d" % c for c in m.cycles]
    out += ["", "# %d background tiles (assets/gfx/tiles)" % len(m.tiles)]
    line = []
    for token in spans(m.tiles).split():
        if len(" ".join(line + [token])) > 120:
            out.append("tiles     " + " ".join(line))
            line = []
        line.append(token)
    out.append("tiles     " + " ".join(line))
    if m.animated:
        out += ["", "# animated tiles: group, then frames:tile"]
        out += ["animated  " + " ".join([str(g)] + ["%d:%d" % p for p in pictures]) for g, pictures in m.animated]
    if m.cuts:
        out += ["", "# blocks that can be cut (BG1 word:BG2 word:attributes) and what they become"]
        out += ["cut       " + " ".join(map(block_text, chain)) for chain in m.cuts]
    if m.parts and not m.parts[-1]:
        out += ["", "parts     %d" % len(m.parts)]
    return "\n".join(out) + "\n"


def number_of(t):
    return int(t[1:], 16) if t.startswith("$") else int(t)


def read_text(path):
    m = M.Map()
    m.origin, m.screens, m.scroll, m.flags, m.unused = (0, 0), None, 0, 0, 0
    m.palettes, m.cycles, m.tiles, m.animated, m.cuts, m.parts = [], [], [], [], [], []
    with open(path, encoding="utf-8") as f:
        for n, line in enumerate(f, 1):
            t = line.split("#")[0].split()
            if not t:
                continue
            try:
                key, args = t[0], t[1:]
                if key == "origin":
                    m.origin = int(args[0]), int(args[1])
                elif key == "screens":
                    m.screens = tuple(int(v, 16) for v in args)
                    if len(m.screens) != 4:
                        raise ValueError
                elif key in ("scroll", "flags", "unused"):
                    setattr(m, key, number_of(args[0]))
                elif key == "palettes":
                    m.palettes += map(int, args)
                elif key == "cycle":
                    a, b, c = map(int, args)
                    m.cycles.append((a, b, c))
                elif key == "tiles":
                    m.tiles += unspan(args)
                elif key == "animated":
                    m.animated.append((int(args[0]), [tuple(map(int, a.split(":"))) for a in args[1:]]))
                elif key == "cut":
                    m.cuts.append([tuple(int(v, 16) for v in a.split(":")) for a in args])
                    if any(len(b) != 3 for b in m.cuts[-1]):
                        raise ValueError
                elif key == "parts":
                    m.parts = [[] for _i in range(int(args[0]))]
                else:
                    raise ValueError
            except (ValueError, IndexError, TypeError):
                raise M.MapError("%s:%d: %s" % (path, n, line.strip()))
    if m.screens is None:
        raise M.MapError("%s: `screens` is missing" % path)
    return m


# ---- Tiled -----------------------------------------------------------------------------------------------------------------------------------

def tmx(width, height, layers, groups, first=""):
    """layers: [(name, [number for each cell], shown)]; groups: [(name, colour, [(name, x, y, w, h, {property: value})])], in cells."""
    ids = 0
    out = ['<?xml version="1.0" encoding="UTF-8"?>',
           '<map version="1.10" orientation="orthogonal" renderorder="right-down" width="%d" height="%d" tilewidth="16" tileheight="16" infinite="0" '
           'nextlayerid="%d" nextobjectid="%d" backgroundcolor="#000000">' % (width, height, len(layers) + len(groups) + 1, sum(len(g[2]) for g in groups) + 1)]
    out += [' <tileset firstgid="%d" name="%s" tilewidth="16" tileheight="16" tilecount="%d" columns="16"><image source="%s" width="256" height="%d"/></tileset>' % t
            for t in ((1, "tiles", 2048, "tiles.png", 2048), (FRONT, "priority", 2048, "tiles.png", 2048), (ATTRIBUTES, "attributes", 80, "../attributes.png", 80))]
    for i, (name, cells, shown) in enumerate(layers, 1):
        out.append(' <layer id="%d" name="%s" width="%d" height="%d"%s>' % (i, name, width, height, "" if shown else ' visible="0"'))
        out.append('  <data encoding="csv">')
        rows = [",".join(map(str, cells[p:p + width])) for p in range(0, width * height, width)]
        out.append(",\n".join(rows))
        out += ["  </data>", " </layer>"]
    for i, (name, color, objects) in enumerate(groups, len(layers) + 1):
        out.append(' <objectgroup id="%d" name="%s" color="%s">' % (i, name, color))
        for title, x, y, w, h, properties in objects:
            ids += 1
            out.append('  <object id="%d" name="%s" x="%d" y="%d" width="%d" height="%d"%s' % (
                ids, title, 16 * x, 16 * y, 16 * w, 16 * h, ">" if properties else "/>"))
            if properties:
                out.append("   <properties>")
                out += ['    <property name="%s"%s value="%s"/>' % (k, ' type="int"' if isinstance(v, int) else "", v) for k, v in properties.items()]
                out += ["   </properties>", "  </object>"]
        out.append(" </objectgroup>")
    return "\n".join(out + ["</map>"]) + "\n"


class Tiled:
    """A .tmx file, read: width, height, layers {name: [number]}, groups {name: [(name, x, y, w, h, {property: value})]}."""

    def __init__(self, path):
        self.path = path
        try:
            root = xml.parse(path).getroot()
        except (OSError, xml.ParseError) as e:
            raise M.MapError("%s: %s" % (path, e))
        self.width, self.height = int(root.get("width")), int(root.get("height"))
        first = [int(t.get("firstgid")) for t in root.findall("tileset")]
        if first != [1, FRONT, ATTRIBUTES]:
            raise M.MapError("%s: the three tile sets must stay as they are" % path)
        self.layers, self.groups = {}, {}
        for layer in root.iter("layer"):
            data = layer.find("data")
            if data is None or data.get("encoding") != "csv" or data.find("chunk") is not None:
                raise M.MapError("%s: layer %s: save with the layer format CSV and a fixed size" % (path, layer.get("name")))
            cells = [int(v) for v in data.text.split(",")]
            if len(cells) != self.width * self.height:
                raise M.MapError("%s: layer %s has %d cells" % (path, layer.get("name"), len(cells)))
            self.layers[layer.get("name")] = cells
        for group in root.iter("objectgroup"):
            objects = []
            for o in group.findall("object"):
                box = [float(o.get(k, "0")) / 16 for k in ("x", "y", "width", "height")]
                if any(abs(v - round(v)) > 0.01 for v in box):
                    raise M.MapError("%s: %s %s is not on the grid of 16 dots" % (path, group.get("name"), o.get("name")))
                properties = {p.get("name"): p.get("value", p.text or "") for p in o.iter("property")}
                objects.append((o.get("name", ""), *map(round, box), properties))
            self.groups[group.get("name")] = objects

    def blocks(self, m):
        layers = [self.layer(n) for n in ("BG1", "BG2")] + [self.layer(n) for n, _s in NIBBLES]
        known, out = {}, []
        for key in zip(*layers):
            if key not in known:
                try:
                    attributes = 0
                    for (name, shift), gid in zip(NIBBLES, key[2:]):
                        v = gid - ATTRIBUTES - 4 * shift if gid else 0
                        if not 0 <= v < 16:
                            raise M.MapError("a wrong tile in the layer %s" % name)
                        attributes |= v << shift
                    known[key] = from_gid(key[0], m), from_gid(key[1], m), attributes
                except M.MapError as e:
                    at = len(out)
                    raise M.MapError("%s: cell %d, %d: %s" % (self.path, at % self.width, at // self.width, e))
            out.append(known[key])
        return out

    def layer(self, name):
        if name not in self.layers:
            raise M.MapError("%s: no layer %s" % (self.path, name))
        return self.layers[name]


def block_layers(blocks, m):
    """The layers for a list of blocks (None: empty)."""
    known, columns = {None: (0,) * 6}, []
    for b in blocks:
        if b not in known:
            nibbles = [b[2] >> s & 15 for _n, s in NIBBLES]
            known[b] = (to_gid(b[0], m), to_gid(b[1], m), *(ATTRIBUTES + 4 * s + v if v else 0 for (_n, s), v in zip(NIBBLES, nibbles)))
        columns.append(known[b])
    bg1, bg2, *rest = zip(*columns)
    return [("BG2", bg2, True), ("BG1", bg1, True)] + [(n, r, False) for (n, _s), r in zip(NIBBLES, rest)]


def map_tmx(m, scripts):
    groups = []
    for name, color, triggers in (("step", "#ff8000", m.steps), ("look", "#00c0ff", m.actions)):
        groups.append((name, color, [("", x - m.origin[0], y - m.origin[1], x1 - x, y1 - y, {"script": scripts.name(s)}) for y, x, y1, x1, s in triggers]))
    return tmx(m.columns, m.rows, block_layers(m.cells, m), groups)


def lay_out(m):
    """Where each state stands in states.tmx: [(part, step, State, x, y)], rows."""
    out, x, y, tall = [], 0, 0, 0
    for p, states in enumerate(m.parts):
        for i, s in enumerate(states):
            if x and x + s.width > ACROSS:
                x, y, tall = 0, y + tall + 1, 0
            out.append((p, i, s, x, y))
            x, tall = x + s.width + 1, max(tall, s.height)
    return out, y + tall


def states_tmx(m):
    places, rows = lay_out(m)
    width = max([ACROSS] + [s.width for _p, _i, s, _x, _y in places])
    cells = [None] * (width * rows)
    objects = []
    for p, i, s, x, y in places:
        objects.append(("%d.%d" % (p, i + 1), x, y, s.width, s.height, {"wait": s.wait, "x": s.x, "y": s.y}))
        for cell, b in s.cells.items():
            n = M.place(cell, s, m.columns)
            cells[(y + n // s.width) * width + x + n % s.width] = b
    marks = [MARK if c is not None else 0 for c in cells]
    layers = block_layers(cells, m)
    return tmx(width, rows, layers[:2] + [("changed", marks, False)] + layers[2:], [("states", "#ffff00", objects)])


def read_map(directory, scripts):
    m = read_text(os.path.join(directory, "map.txt"))
    path = os.path.join(directory, "map.tmx")
    t = Tiled(path)
    m.columns, m.rows, m.cells = t.width, t.height, t.blocks(m)
    m.steps, m.actions = [], []
    for name, list_ in (("step", m.steps), ("look", m.actions)):
        for title, x, y, w, h, properties in t.groups.get(name, []):
            x, y = x + m.origin[0], y + m.origin[1]
            if "script" not in properties or not (0 <= x < x + w < 256 and 0 <= y < y + h < 256):
                raise M.MapError("%s: %s at %d, %d: needs a size and the property script" % (path, name, x, y))
            list_.append((y, x, y + h, x + w, scripts.offset(properties["script"])))
    path = os.path.join(directory, "states.tmx")
    if os.path.isfile(path):
        read_states(m, path)
    return m


def read_states(m, path):
    t = Tiled(path)
    blocks, marks, found = t.blocks(m), t.layer("changed"), {}
    for title, x, y, w, h, properties in t.groups.get("states", []):
        try:
            part, step = map(int, title.split("."))
            s = M.State(*(int(properties[k]) for k in ("wait", "x", "y")), w, h, {})
        except (KeyError, ValueError):
            raise M.MapError("%s: state %r: the name is part.step, the properties are wait, x, y" % (path, title))
        for i in range(w * h):
            p = (y + i // w) * t.width + x + i % w
            if marks[p]:
                cell = (s.y + i // w) * m.columns + s.x + i % w
                if cell >= len(m.cells):
                    raise M.MapError("%s: state %s is outside of the map" % (path, title))
                s.cells[cell] = blocks[p]
        found[part, step] = s
    parts = max([p for p, _s in found] + [len(m.parts) - 1]) + 1
    m.parts = []
    for p in range(parts):
        steps = sorted(s for q, s in found if q == p)
        if steps != list(range(1, len(steps) + 1)):
            raise M.MapError("%s: the states of part %d are %s" % (path, p, steps))
        m.parts.append([found[p, s] for s in steps])


def folder(number):
    return "map_%02X" % number


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def write_map(directory, m, number, scripts):
    d = os.path.join(directory, folder(number))
    write(os.path.join(d, "map.txt"), text_of(m, number))
    write(os.path.join(d, "map.tmx"), map_tmx(m, scripts))
    if any(m.parts):
        write(os.path.join(d, "states.tmx"), states_tmx(m))
