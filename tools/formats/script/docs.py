"""Writes docs/script-commands.md from commands.txt.

    python tools/formats/script/docs.py [--check]      --check: only compares, exit status 1 when the page is old
"""
import argparse
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
PAGE = os.path.join(ROOT, "docs", "script-commands.md")
sys.path.insert(0, HERE)

import scriptlang as L          # noqa: E402

GOES_ON = (("end", "ends"), ("jump", "elsewhere"), ("turn", "later"))


def esc(s):
    return s.replace("|", "\\|")


def written(spec):
    """How the command stands in a script file."""
    n = [p.name for p in spec.params]
    if spec.name in ("call", "start"):
        return "%s script(%s)" % (spec.name, "values" if len(n) > 1 else "")
    if spec.name == "jump":
        return "goto to"
    if spec.name in ("jump_if", "jump_unless"):
        return "%s (cond) goto to" % ("if" if spec.name == "jump_if" else "unless")
    if spec.name in ("set", "set_flag", "set_word"):
        return "%s %s value" % (n[0], ":=" if spec.name == "set_word" else "=")
    return (spec.name + ("#%02X" % spec.number if "twin" in spec.flags else "") + " " + ", ".join(n)).strip()


def page():
    out = ["# Commands of the event scripts", "",
           "Made by `python tools/formats/script/docs.py` from `tools/formats/script/commands.txt`. The language is explained in",
           "[script.md](script.md). `python tools/formats/script/handlers.py` compares this table with the code of the interpreter.", "",
           "\"Goes on\": `later` means that the script gives up its turn, for a frame or until what it waits for has come; an empty field, that",
           "the next command follows at once.", "",
           "Types: " + ", ".join("`%s`" % t for t in ("expr", "object", "addr")) + " are expressions (a value, an object, an address of work RAM), `exprs0` is a",
           "list of them that a constant 0 ends, `args` a count and that many. `byte`, `tile` (units of 8 pixels), `kind8`, `num8`, `near8`, `jump8`",
           "have 1 byte; `word`, `text`, `kind`, `script`, `num16`, `near16`, `jump16` have 2; `money` and `far` 3. `flagS` and `varS` lie in the saved",
           "variables, `flagT` and `varT` in the temporary ones (2 bytes each), `flagL` and `varL` in the record of the script (1 byte).", "",
           "| No. | In a script file | Bytes behind the number | Goes on | What it does |", "|---|---|---|---|---|"]
    for n, s in sorted(L.SPECS.items()):
        if "none" in s.flags:
            continue
        goes = next((w for f, w in GOES_ON if f in s.flags), "")
        out.append("| %02X | `%s` | %s | %s | %s |" % (n, esc(written(s)), " ".join("%s:%s" % p[:2] for p in s.params), goes, esc(s.text)))
    none = ["%02X" % n for n, s in sorted(L.SPECS.items()) if "none" in s.flags]
    out += ["", "Not used, the handler stops the processor: %s." % ", ".join(none), "", "## Operations of expressions", "",
            "Bit 7 of the operation ends the expression. The interpreter keeps one value; `push` puts it on the stack as the left side of an",
            "operator that follows.", "", "| No. | In a script file | Bytes behind it | What it does |", "|---|---|---|---|"]
    rows, last = [], None
    for n, o in sorted(L.OPS.items()):
        if o.kind == "-":
            continue
        size = ""
        if o.kind == "literal":
            text = "a number" if isinstance(o.what, str) else None
            size = {"8": "1", "6": "2"}[o.what[-1]] + " (%s)" % o.what if isinstance(o.what, str) else ""
        elif o.kind == "variable":
            place = o.what.split(".")[0][-1]
            width = "flag" if o.what.startswith("flag") else o.what.split(".")[1]
            text = "`%s[...]`, %s" % (width, {"S": "saved", "T": "temporary", "L": "of this script"}[place])
            size = "1" if place == "L" else "2"
        elif o.kind == "function":
            text = "`%s(value)`" % o.what
        elif o.kind == "prefix":
            text = "`%s value`" % o.what
        elif o.kind == "binary":
            text = "`left %s right`" % esc(o.what)
        else:
            text = "`%s`" % o.what if o.what else "between the two sides of an operator"
        if text is None:
            if last and last[1] == n - 1 and last[3] == o.what - 1:
                last[1], last[3] = n, o.what
                continue
            last = [n, n, o.what, o.what]
            rows.append(last)
        else:
            rows.append((n, text, size, esc(o.text) or ("puts the value on the stack" if o.kind == "push" else "")))
    for r in rows:
        if isinstance(r, list):
            out.append("| %02X-%02X | the numbers %d to %d | | |" % tuple(r))
        else:
            out.append("| %02X | %s | %s | %s |" % r)
    none = ["%02X" % n for n, o in sorted(L.OPS.items()) if o.kind == "-"]
    out += ["", "Not used: %s. All but 00 stop the game in a loop." % ", ".join(none), ""]
    return re.sub(r" +\n", "\n", "\n".join(out))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    new = page()
    if a.check:
        old = open(PAGE, encoding="utf-8").read() if os.path.isfile(PAGE) else ""
        print("docs/script-commands.md is " + ("up to date" if old == new else "old: run tools/formats/script/docs.py"))
        return int(old != new)
    with open(PAGE, "w", encoding="utf-8", newline="\n") as f:
        f.write(new)
    return 0


if __name__ == "__main__":
    sys.exit(main())
