"""What a shop pays for the things it does not sell itself. Buying prices stand in the event scripts (cli.py shops)."""
import tablelib as T

FILE = "prices.txt"
COUNT = T.ITEMS + T.EQUIPMENT
RANGES = [("item_sell_prices", 0xC45B3C, 2 * T.ITEMS, "ItemSellPrices"),
          ("equipment_sell_prices", 0xC45B4C, 2 * T.EQUIPMENT, "EquipmentSellPrices")]

HEAD = """; What a shop pays for a thing: its number in `shop_add` and the price. docs/formats/tables.md
; A shop that sells the thing itself pays half of its own price instead. Ingredients cannot be sold.
"""


def extract(rom):
    out = [HEAD]
    for n in range(COUNT):
        if n == T.ITEMS:
            out.append("")
        out.append("%-3d %6d    ; %s" % (n, T.word(rom, RANGES[0][1] + 2 * n), T.shop_name(rom, n)))
    return "\n".join(out) + "\n"


def build(text):
    prices, line = {}, 0
    for line, fields in T.rows(text):
        if len(fields) != 2:
            raise T.TableError(line, "a number and a price are wanted")
        n = T.number(line, fields[0], 0, COUNT - 1)
        if n in prices:
            raise T.TableError(line, "%d has a price already" % n)
        prices[n] = T.number(line, fields[1], 0, 0xFFFF)
    if len(prices) != COUNT:
        raise T.TableError(line, "no price for " + ", ".join(str(n) for n in range(COUNT) if n not in prices))
    data = b"".join(prices[n].to_bytes(2, "little") for n in range(COUNT))
    return {RANGES[0][0]: data[:2 * T.ITEMS], RANGES[1][0]: data[2 * T.ITEMS:]}
