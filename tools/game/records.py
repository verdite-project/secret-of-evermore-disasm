"""Records and lists whose fields are addresses: write the ones that are filled in for the database.

    python tools/game/records.py            write db/modules/item_data/trace.txt
    python tools/game/records.py --check    say whether it would change

A field with 0 means "none", so a line with a count over the whole table would turn a number into an address. `--check` also
looks whether each address is the start of what the field should name: an entry of the animation directory, a palette, a text.
"""
import argparse
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, "db", "modules", "item_data", "trace.txt")
ANIM, PAL, TEXT, REC, PIC, DOG = "animation", "palette", "text", "record", "picture", "shape of the dog"
BANK = {DOG: 0x8F, ANIM: 0xC4, PAL: 0x90, TEXT: 0xC4, REC: 0xC4}

# what, first record, records, bytes each, {offset: kind} (a picture and a "far" text have 24 bits), who reads it
TABLES = [
    ("weapons by number, the four forms of the dog's bite, then the armour and items (one index runs over all three lists)", 0x043874, 57, 2,
     {0: REC}, "8E:A5C9, 8F:81DB"),
    ("weapons: name, palette, the animations of the boy with it", 0x0438E6, 15, 36,
     dict([(2, TEXT), (4, PAL)] + [(o, ANIM) for o in range(8, 0x1E, 2)]), "8F:81C9 copies them to 7E:0A2F-0A6E"),
    ("armour, collars and items: name and second line", 0x043B02, 40, 10, {4: TEXT, 6: TEXT}, "8D:A526, 8E:A5D2"),
    ("animations that scripts name by number", 0x043C92, 212, 2, {0: ANIM}, "8C:E13C"),
    ("what each weapon is: a line of text", 0x0459F8, 13, 2, {0: TEXT}, "8D:92CA"),
    ("pictures of the menus", 0x045A12, 20, 3, {0: PIC}, "8C:C376"),
    ("pictures of the menus", 0x045A4E, 13, 3, {0: PIC}, "8C:BED8"),
    ("pictures of the ring", 0x045A75, 5, 3, {0: PIC}, "8E:B33D"),
    ("alchemy: what each formula does", 0x045D51, 36, 2, {0: TEXT}, "8D:BAA2"),
    ("ingredients: pictures", 0x045CC7, 22, 3, {0: PIC}, "8D:B7D6 to 8D:C905, five places"),
    ("the two pictures of a button setting", 0x0DA0E3, 2, 3, {0: PIC}, "8D:A0BE"),
    ("the dog in the list of saved games, by shape", 0x0DE00B, 7, 3, {0: PIC}, "8D:DFE8"),
    ("four pictures without a reader; 8D:E02F to 8D:E06D have the same as constants", 0x0DE077, 4, 3, {0: PIC}, "nothing"),
    ("alchemy: names of the formulas in the menus", 0x045D09, 36, 2, {0: TEXT}, "8D:BE12, 91:CD9E"),
    ("alchemy: pictures", 0x045D99, 35, 2, {0: ANIM}, "8D:BDDC"),
    ("alchemy: names of formulas", 0x045FC5, 23, 2, {0: TEXT}, "8C:D12C"),
    ("ingredients: names", 0x045FF3, 22, 2, {0: TEXT}, "8D:BF71"),
    ("kinds of actors: name, two palettes, animations", 0x0EB678, 142, 0x4A,
     dict([(0, "far text"), (9, PAL), (0xB, PAL)] + [(o, ANIM) for o in range(0x32, 0x4A, 2)]), "8C-91, by +60 of the actor"),
    ("projectiles: picture (the palettes at +2 are in db/seeds.txt)", 0x10D9A6, 21, 24, {0: ANIM}, "90:DC5A, by address: from the list at D0:D986 or from animation command 76"),
    ("a palette for each ailment and buff", 0x10C98B, 16, 2, {0: PAL}, "90:CB02 to 90:CB62"),
    ("the dog's shapes by number, from 1 on", 0x0F945F, 6, 2, {0: DOG}, "8F:9477"),
    ("the dog's shapes: two pictures, palette, animations", 0x0F936D, 6, 40,
     dict([(0, PIC), (3, PIC), (6, PAL)] + [(o, ANIM) for o in range(0xA, 0x28, 2)]), "8F:947C"),
    ("the entries of the rings: name, picture, palette, number", 0x0E8144, 162, 8, {0: TEXT, 2: ANIM, 4: PAL}, "8E:A3FE, through the list at CE:8000"),
    ("texts of a new level", 0x0F8704, 4, 3, {0: "far text"}, "8F:86E3"),
]


def good(rom, kind, v):
    if kind == ANIM:
        return 0x3E3A <= v < 0x599A and not (v - 0x3E3A) & 3
    if kind == PAL:
        return 0xA7EB <= v < 0xC9AB and not (v - 0xA7EB) & 31
    if kind == DOG:
        return 0x936D <= v < 0x945D and not (v - 0x936D) % 40
    if kind == REC:
        return 0x38E6 <= v < 0x3C92
    if kind == PIC:
        return rom[(v & 0x3FFFFF) + 1] == (6 if rom[v & 0x3FFFFF] >= 3 else 2)
    v = v & 0x3FFFFF if kind == "far text" else 0x40000 | v
    return 0x460AD <= v < 0x47A7D and (v == 0x460AD or not rom[v - 1])


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    toml = open(os.path.join(ROOT, "game.toml"), encoding="utf-8").read()
    rom = open(os.path.join(ROOT, re.search(r'^file = "(.*)"', toml, re.M)[1]), "rb").read()
    out, bad, fields = ["# Written by tools/game/records.py: the addresses in records and lists. Do not edit."], 0, 0
    for what, base, n, size, kinds, reader in TABLES:
        out.append("# %s: %02X:%04X, %d of %d bytes; read at %s" % (what, 0xC0 | base >> 16, base & 0xFFFF, n, size, reader))
        for i in range(n):
            for off, kind in sorted(kinds.items()):
                a = base + i * size + off
                far = kind in (PIC, "far text")
                v = rom[a] | rom[a + 1] << 8 | (rom[a + 2] << 16 if far else 0)
                if not v or far and v < 0xC00000:                       # none, or a name that the player typed (work RAM)
                    continue
                fields += 1
                if not good(rom, kind, v):
                    bad += 1
                    print("%02X:%04X: %X is no %s" % (0xC0 | a >> 16, a & 0xFFFF, v, kind))
                out.append("ptrfield %02X:%04X %s" % (0xC0 | a >> 16, a & 0xFFFF, "ptr24" if far else "ptr16 bank=%02X" % BANK[kind]))
    print("%d addresses in %d tables, %d not what they should be" % (fields, len(TABLES), bad))
    new = "\n".join(out) + "\n"
    old = open(OUT, encoding="utf-8").read() if os.path.isfile(OUT) else ""
    if args.check:
        print("trace.txt is up to date" if new == old else "trace.txt would change")
        return 0 if new == old and not bad else 1
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        f.write(new)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
