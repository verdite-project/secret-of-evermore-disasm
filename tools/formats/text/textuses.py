"""Who shows a text: comments for the files. Nothing is built from them."""
import collections
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.normpath(os.path.join(HERE, "..", ".."))
MOST = 3                                          # places that are named; the others are counted


def of_scripts(rom):
    """{number of a text: [script: command]}"""
    sys.path.append(os.path.join(TOOLS, "formats", "script"))
    import scriptfiles
    import scriptlang
    _files, e = scriptfiles.extract(rom)
    out = collections.defaultdict(list)
    for commands in e.listed.values():
        owner = ""
        for c in commands:
            owner = next((n for n in e.labels.get(c.at, ()) if not (n[0] == "L" and n[1:].isdigit())), owner)
            spec = scriptlang.SPECS[c.number]
            for p, v in zip(spec.params, c.args):
                if p.type == "text":
                    out[v].append("%s: %s" % (owner, spec.name))
    return out


def of_program():
    """address -> [name of a routine or list that has it]; None when the database cannot be read"""
    if TOOLS not in sys.path:
        sys.path.append(TOOLS)
    try:
        from snesdis import show
        from snesdis.c816 import to_off
        _db, prog, _gen = show.load()
    except (Exception, SystemExit) as e:
        print("text: no comments about the program: %s" % e, file=sys.stderr)
        return None

    given = prog.override_refs()

    def uses(address):
        """The database counts places inside a block from its start, so the number in the operand or list decides."""
        o, low = to_off(address), address & 0xFFFF
        base = next(b for b in range(o, -1, -1) if prog.labels.get(b) is not None)
        sites = {s for t in (o, base) for s in [x for x, _kind in prog.refs.get(t, ())] + list(given.get(t, ()))}
        named = [s for s in sites if int.from_bytes(prog.img[s + (prog.kind[s] == 1):][:2], "little") == low]
        return sorted({show.routine_label(prog, s).split("+")[0] for s in named})
    return uses


def notes(rom):
    scripts, program = of_scripts(rom), of_program()

    def of(kind, key):
        found = list(dict.fromkeys(scripts.get(key, []))) if kind == "text" else program(key) if program else None
        if found is None:
            return []
        if not found:
            return ["nothing names it"]
        return ["%s%s" % (", ".join(found[:MOST]), " and %d more" % (len(found) - MOST) if len(found) > MOST else "")]
    return of
