"""How the scripts are cut into files: one file for each map.

A map has its scripts in one block: those of its areas and of its objects, and at the end the one that runs when it is entered. Relative calls
and jumps stay inside a block, with a few exceptions over the edge of a bank. What stands between two commands that can be reached is
script too: it is decoded from the end of one to the start of the next and must fit exactly.
"""
import collections
import re

import scriptlang as L
import scriptrom as S

ROOM = 64           # a piece that is longer and does not decode is not script


def pieces(rom, walked):
    """[(start, end)] of the commands nothing reaches, and [(start, end)] of what is no script, per bank."""
    ends = collections.defaultdict(int)
    spots = sorted(walked.commands)
    for p in spots:
        ends[p >> 15] = max(ends[p >> 15], walked.commands[p].next)
    dead, tails, last = [], [], None
    for p in spots:
        c = walked.commands[p]
        if last is not None and last < p:
            if last >> 15 != p >> 15 and p & 0x7FFF == 0:
                tails.append((last, p))
            else:
                q = last
                while q < p:
                    q = L.decode(rom.data, q).next
                if q != p:
                    raise L.ScriptError("$%X-$%X between two scripts does not decode" % (last, p))
                dead.append((last, p))
        last = c.next
    tails.append((last, len(rom.data)))
    out = []
    for a, b in tails:                  # commands that nothing reaches at the end of a bank
        q, room = a, min(b, rom.first_tile(a))
        try:
            while q < room and rom.data[q] in (0, 4, 5) and L.decode(rom.data, q).next <= room and q < a + 4:
                q = L.decode(rom.data, q).next
                break
        except L.ScriptError:
            pass
        out.append((q, b))
        if q > a:
            dead.append((a, q))
    return sorted(dead), out


def blocks(walked, dead):
    """[[start, end]]: runs of commands tied together by what follows what, by relative jumps, and by relative calls in the same bank."""
    spans = [[a, b] for a, b in dead]
    for p, c in walked.commands.items():
        spans.append([p, c.next + (not L.ends(c))])
        for a in c.args:
            if isinstance(a, tuple) and a[0] == "to" and a[1] in ("jump16", "jump8", "near8", "near16") and a[2] >> 15 == p >> 15:
                spans.append([min(p, a[2]), max(c.next, a[2] + 1)])
    spans.sort()
    out = []
    for a, b in spans:
        if out and a < out[-1][1]:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return out


def plan(rom, walked):
    """[Range]: the tables, then a file for each block of a map; a file never goes over the edge of a bank."""
    dead, tails = pieces(rom, walked)
    owner = {}
    for v, name in S.entries(rom, True):
        m = re.match(r"map_(..)_", name)
        if m:
            owner.setdefault(v, m[1])
    runs = []                                           # [start, end, set of maps]
    for a, b in blocks(walked, dead):
        maps = {owner[v] for v in owner if a <= v < b}
        if runs and (runs[-1][1] != a or a & 0x7FFF == 0):
            runs.append([a, b, maps])
        elif runs and (not runs[-1][2] or not maps or runs[-1][2] & maps):
            runs[-1][1] = b
            runs[-1][2] |= maps
        else:
            runs.append([a, b, maps])
    return runs, dead, tails
