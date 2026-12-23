"""What the shops sell and what the traders exchange. All of it stands in the event scripts (assets/script/): this is a list to read."""
import os
import re
import sys

import tablelib as T

GOODS = 0x2517                                    # tradeGoods, a word for each kind
CELL = r"u16\[\$(25[0-9A-F]{2})\]"
COUNTS = 0x2315                                   # itemCounts and equipmentCounts, a byte for each number of shop_add
MANY = r"(\d+|s16\[\$285B\](?: \* (\d+))?)"         # a number, or as many as the player chose
CHANGE = re.compile(r"%s = %s ([+-]) %s$" % (CELL, CELL, MANY))
COUNT = re.compile(r"u8\[\$(23[0-9A-F]{2})\] = u8\[\$(23[0-9A-F]{2})\] ([+-]) %s$" % MANY)
CHARM = re.compile(r"s16\[\$243D\] = (\d+)$")     # 2 * place in the list of charms, for the sign over the player
MONEY = re.compile(r"(take|give)_money (?:u8\[\$2348\]|\d+), %s$" % MANY)
LISTS = {"2457": "goods", "2459": "ingredients"}  # variables with the number of the list a shop has
IS_LIST = re.compile(r"unless \((!?)s16\[\$(2457|2459)\](?: == (\d+))?\) goto")
SET_LIST = re.compile(r"s16\[\$(2457|2459)\] = (\d+)$")
OWN = re.compile(r"L\d+$")


def good(address):
    n, odd = divmod(int(address, 16) - GOODS, 2)
    return n if not odd and 0 <= n < T.GOODS else None


def scripts(rom):
    """(name of a script, [its commands as text]) for every script and routine"""
    sys.path.append(os.path.join(T.TOOLS, "formats", "script"))
    import scriptfiles
    import scriptlang
    files, _extractor = scriptfiles.extract(rom, scriptlang.Names())
    for name, text in files.items():
        if name == "tables.txt":
            continue
        owner, lines = None, []
        for line in text.splitlines():
            line = line.split("    ; ")[0].rstrip()
            if OWN.match(line[:-1]) and line.endswith(":"):
                lines.append("")
            elif line.endswith(":") and line[0] != " ":
                if owner:
                    yield owner, lines
                owner, lines = line[:-1], []
            elif line.strip() and not line.lstrip().startswith(";"):
                lines.append(line.strip())
        if owner:
            yield owner, lines


def what(rom, line):
    """(sign, thing) when a command takes or gives something a trader deals with, else None"""
    m = CHANGE.match(line)
    if m and m[1] == m[2]:
        n = good(m[1])
        return n is not None and (m[3], amount(m[4], m[5]) % T.good_name(rom, n)) or None
    m = COUNT.match(line)
    if m and m[1] == m[2]:
        n = int(m[1], 16) - COUNTS
        return (m[3], amount(m[4], m[5]) % T.shop_name(rom, n)) if 0 <= n < T.ITEMS + T.EQUIPMENT else None
    m = CHARM.match(line)
    if m and not int(m[1]) % 2 and int(m[1]) // 2 < T.CHARMS:
        return "+", T.show_text(rom, 0xC40000 | T.word(rom, T.CHARM_NAMES + int(m[1])))
    m = MONEY.match(line)
    if m:
        return ("-" if m[1] == "take" else "+"), amount(m[2], m[3]) % "money"
    return None


def amount(n, times):
    return (times or "1") + " %s each" if n.startswith("s16") else n + " %s"


def listing(rom):
    shops, trades, which, places = [], [], None, {}
    for owner, lines in scripts(rom):
        goods, change = [], []
        for line in lines + ["end"]:
            m = re.match(r"shop_add (\S+), (\S+)$", line)
            if m:
                n = T.number(0, m[1], 0, 255)
                goods.append("  %-3d %-20s %6s" % (n, T.shop_name(rom, n), m[2]))
            elif goods:
                shops.append((which, goods))
                goods = []
            m = IS_LIST.match(line)
            if m and bool(m[1]) != bool(m[3]):
                which = m[2], m[3] or "0"
            m = SET_LIST.match(line)
            if m:
                places.setdefault((m[1], m[2]), []).append(owner)
            if not line or line.split()[0] in ("goto", "unless", "end"):
                gives, gets = ([w for sign, w in change if sign == s] for s in "-+")
                if gives and gets:
                    trades.append("%-24s %s -> %s" % (owner, " + ".join(gives), " + ".join(gets)))
                change = []
            else:
                w = what(rom, line)
                if w:
                    change.append(w)
    out = ["Shops: number in shop_add, name, price"]
    for which, goods in shops:
        seen = list(dict.fromkeys(places.get(which, ["(nowhere)"])))
        out += ["", "%s %s, set by %s" % (LISTS[which[0]], which[1], ", ".join(seen))] + goods
    return out + ["", "Traders: what they take -> what they give; `each`: for one piece", ""] + trades
