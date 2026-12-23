# Tables

Tables of numbers as text files, one line for one entry. The codec in `tools/formats/tables/` turns them into files and back.

    python tools/formats/tables/cli.py extract | build | verify | manifest [--check] | shops

| File in `assets/tables/` | Content | Range | Module |
|---|---|---|---|
| `prices.txt` | what a shop pays for each item and piece of equipment | C4:5B3C-5B9B | `group_prices.py` |

A line with `;` in front, and what stands behind a `;`, is a comment. The names in the comments come from the ROM; they are changed in
`assets/text/menu.txt` ([text.md](text.md)).

## A new table

Each file has its own module `group_<name>.py`; `cli.py` and `hooks.py` find it. What it has to contain stands at the head of `tablelib.py`, which also
has the reading of lines and the names of items, goods and charms. After adding one:

    python tools/formats/tables/cli.py manifest        writes db/assets/tables.txt
    python tools/dis/reloc.py                          when the ranges hold addresses (pointer_fields)

A line in a module's `data.txt` that covers the range has to be split around it.

## Prices

`<number> <price>`, for the numbers 0-47 of `shop_add`:

| Number | Thing | Count in RAM |
|---|---|---|
| 0-7 | items | `itemCounts` 7E:2315, a byte each |
| 8-47 | equipment: 12 armours, 12 helmets, 12 arm guards, 4 collars | `equipmentCounts` 7E:231D |
| 48-69 | ingredients | `ingredients` 7E:22FF |

The table has a word for each of the first 48. Item 7 has the price 0. A shop that sells the same thing pays half of its
own price instead (CE:ABB1, CE:AC93). Ingredients cannot be sold.

`python tools/formats/tables/editproof.py` changes a price, sells the thing in the emulator and reads the money from the game that is saved then. It prints
PROVED.

## Buying prices, shops and traders

They are no tables: the event scripts hold them, and that is where they are changed (`assets/script/`, language: [../script.md](../script.md)).

- A shop: `script_04A` (items and equipment) and `script_04B` (ingredients) in `common.txt` have one row of `shop_add <number>, <price>` for each
  list; the script of the person sets the number of the list in `$2457` or `$2459` first.
- A trader: the script of the person takes goods with `u16[$2519] = u16[$2519] - s16[$285B] * 2` and gives others the same way. `$285B` is how many
  the player chose.

`python tools/formats/tables/cli.py shops` reads all scripts and prints both as lists: each shop with its goods, prices and the scripts that use it, and each
trade with what is taken and given. It shows a trade when both sides stand in one piece of a script without a jump. The kinds of goods are words from
7E:2517 on, in the order of `TradeGoodNames` (CC:BC00).

How the shop screens work: [../menus.md](../menus.md).
