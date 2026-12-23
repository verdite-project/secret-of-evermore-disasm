"""The tables of the fights: which ranges of the ROM they are, which file shows them, and how they are read and written.

The machine for records is statrecords.py. docs/formats/stats.md says what the fields do.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.append(HERE)

from statrecords import Bits, Int, Names, Place, Records, StatError, asciiz, get, grid, parse       # noqa: E402

# (file in build/, address, size, label)
RANGES = [
    ("equipment", 0xC43874, 0x41E, "WeaponRecordList"),
    ("weapon_classes", 0xC459DC, 28, "WeaponClasses"),
    ("items", 0xC45A84, 42, "ItemTargets"),
    ("formula_levels", 0xC45B9C, 19, "FormulaLevelGains"),
    ("formula_targets", 0xC45BF5, 70, "FormulaTargets"),
    ("formulas", 0xC45DDF, 280, "FormulaEffects"),
    ("beads", 0xC45EF7, 128, "BeadTargets"),
    ("spells", 0xC45F97, 46, "SpellEffects"),
    ("ingredients", 0xC4601F, 140, "FormulaIngredients"),
    ("levels", 0xCC8BD0, 0xCBD, "BoyExperienceByLevel"),
    ("kinds", 0xCEB55A, 0x2A2A, "ObjectKindList"),
    ("dog", 0xCF936D, 254, "DogShapes"),
    ("hit_chances", 0xCFBAE3, 1352, "HitChances"),
    ("charge", 0xCFDDB3, 8, "ChargeLevels"),
    ("missiles", 0xD0D986, 536, "MissileKindList"),
]

NO_RECORD = {"none": 0, "boy": 0x0A26, "dog": 0x0A70}        # what the lists have besides records; those of the players are in work RAM
NOTHING = 0xC40000                                  # without a weapon or armour the game reads a record here, whatever lies there
RING_ENTRIES = 0xCE8000                             # words: records whose first word is a name in bank C4
FORMULA_NAMES, SPELL_NAMES, INGREDIENT_NAMES = 0xC45D09, 0xC45FC5, 0xC45FF3
ITEM_RINGS, ARMOR_RINGS, BEAD_RINGS = 0xC45AAE, 0xC45ABE, 0xC45F77

FLAGS = dict(no_fight=2, ally=4, keep_active=0x10, scripted=0x20, walls_only=0x80, edge_only=0x400)
TRAITS = dict(parts=1, trait_2=2, target=4, trait_8=8, trait_10=0x10)
TARGETS = dict(all_now=1, all_too=2, far=4, friends=8, foes=0x10, things=0x20, frozen_too=0x40, dead_too=0x80, all=0x200, dog=0x400,
               boy=0x800, dead=0x1000, three=0x2000, trait_8=0x4000)
ATTACKS = {n: 2 * i for i, n in enumerate(
    "plain missile missile_through no_defense boy dog grab quiet_charm quiet maybe_poison poison_charm maybe_plague poison sure plague_confuse".split())}
PROGRAMS = {n: 2 * i for i, n in enumerate(
    "enemy standing boy dog turret_4 ally flyer turret_8 roller_striker spinner drifter grid_walker hunter roller turret_diagonal".split())}
CLASSES = dict(sword=0, axe=2, spear=4, bazooka=6)
GROUPS = dict(damage=0, heal=2, none=0xFFFF)

W, S, B, HEX = Int(), Int(signed=True), Int(1), Int(hexa=2)
ANIM = Place(0xC4, 0xC43E3A - 0xC40000, 4, 1752)
PALETTE = Place(0xD0, 0xA7EB, 32, 270)
TEXT, FAR = Place(0xC4), Place(0xC4, size=3)


def ring_name(rom, entry):
    return asciiz(rom, 0xC40000 | get(rom, 0xCE0000 | get(rom, RING_ENTRIES + entry)))


def names(table):
    return lambda rom, i: asciiz(rom, 0xC40000 | get(rom, table + 2 * i))


def rings(table):
    return lambda rom, i: ring_name(rom, get(rom, table + 2 * i))


def kind_note(rom, i):
    a = get(rom, 0xCEB678 + 0x4A * i, 3)
    return asciiz(rom, a) if a >= 0xC00000 else "the name that the player types"


def anims(*fields):
    return [(n, o, ANIM) for n, o in fields]


KINDS = Records("record", 0xCEB678, 142, 0x4A, [
    [("name", 0, FAR), ("program", 3, Names(PROGRAMS)), ("flags", 5, Bits(FLAGS)), ("traits", 7, Bits(TRAITS))],
    [("life", 0xF, W), ("attack", 0x19, W), ("defense", 0x1B, W), ("magic_defense", 0x1D, W), ("evade", 0x1F, W), ("hit_rate", 0x21, W)],
    [("experience", 0x23, Int(4)), ("money", 0x27, W), ("level", 0x2A, W), ("unread_11", 0x11, W)],
    [("attack_type", 0x30, Names(ATTACKS)), ("range", 0x13, W), ("chance", 0x15, W), ("territory", 0x17, W),
     ("charge_limit", 0x2C, W), ("charge_speed", 0x2E, W)],
    [("radius", 0xD, W), ("palette", 9, PALETTE), ("palette_2", 0xB, PALETTE), ("other_death", 0x29, B)],
    anims(("stand", 0x32), ("walk", 0x34), ("run", 0x36), ("attack_0", 0x38), ("attack_1", 0x3A), ("attack_2", 0x3C), ("attack_3", 0x3E)),
    anims(("hit", 0x40), ("death", 0x42), ("death_2", 0x44), ("dodge", 0x48), ("dodge_2", 0x46))], note=kind_note)

WEAPONS = Records("weapon", 0xC438E6, 15, 0x24, [
    [("attack", 0, W), ("range", 6, W), ("name", 2, TEXT), ("palette", 4, PALETTE), ("ring", 0x1E, W), ("unread_20", 0x20, W), ("unread_22", 0x22, W)],
    anims(("stand", 8), ("walk", 0xA), ("run", 0xC), ("attack_0", 0xE), ("attack_1", 0x10), ("attack_2", 0x12), ("attack_3", 0x14)),
    anims(("dodge", 0x16), ("hit", 0x18), ("idle", 0x1A), ("idle_2", 0x1C))], first=1,
    note=lambda rom, i: ring_name(rom, get(rom, 0xC438E6 + 0x24 * i + 0x1E)))
CLASS = Records("class", 0xC459DC, 14, 2, [[("class", 0, Names(CLASSES))]], note=lambda rom, i: "of the weapon with this number" if i else "no weapon")
ARMORS = Records("armor", 0xC43B02, 40, 10, [
    [("defense", 0, W), ("defense_2", 2, W), ("name", 4, TEXT), ("text", 6, TEXT), ("ring", 8, W)]], first=1,
    note=lambda rom, i: ring_name(rom, get(rom, 0xC43B02 + 10 * i + 8)))

ITEMS = Records("item", 0xC45A84, 7, 2, [[("target", 0xC45A84, Bits(TARGETS)), ("effect", 0xC45A92, HEX), ("power", 0xC45AA0, W)]],
                columns=True, note=rings(ITEM_RINGS))
FORMULAS = Records("formula", 0, 35, 2, [
    [("target", 0xC45BF5, Bits(TARGETS)), ("effect", 0xC45DDF, HEX), ("sign", 0xC45E25, W), ("power", 0xC45E6B, W), ("group", 0xC45EB1, Names(GROUPS))]],
    columns=True, note=names(FORMULA_NAMES))
NEEDS = Records("needs", 0xC4601F, 35, 4, [[("first", 0, B), ("first_count", 2, B), ("second", 1, B), ("second_count", 3, B)]], note=names(FORMULA_NAMES))
GAINS = Records("gain", 0xC45B9C, 9, 1, [[("percent", 0, B)]], note=lambda rom, i: "progress for a cast at this level")
FACTORS = Records("factor", 0xC45BA5, 10, 1, [[("power", 0, B)]], note=lambda rom, i: "of a formula with this level")
BEADS = Records("bead", 0, 16, 2, [
    [("target", 0xC45EF7, Bits(TARGETS)), ("effect", 0xC45F57, HEX), ("power", 0xC45F17, W), ("group", 0xC45F37, Names(GROUPS)), ("ring", 0xC45F77, W)]],
    columns=True, note=rings(BEAD_RINGS))
SPELLS = Records("spell", 0xC45F97, 23, 2, [[("effect", 0, HEX)]], note=names(SPELL_NAMES))

SHAPES = Records("record", 0xCF936D, 6, 0x28, [
    [("picture", 0, FAR), ("face", 3, FAR), ("palette", 6, PALETTE), ("range", 8, W)],
    anims(("stand", 0xA), ("walk", 0xC), ("run", 0xE), ("dodge", 0x10), ("hit", 0x12), ("attack_0", 0x14), ("attack_1", 0x16), ("attack_2", 0x18), ("attack_3", 0x1A)),
    anims(("sniff", 0x1C), ("look", 0x1E), ("down", 0x20), ("sit", 0x22), ("rest", 0x24), ("unread_26", 0x26))])

MISSILES = Records("missile", 0xD0D9A6, 21, 0x18, [
    [("power", 0x16, W), ("attack_type", 0x14, Names(ATTACKS)), ("speed", 0xE, W), ("time", 0x10, W), ("z_speed", 0x12, S)],
    [("anim", 0, ANIM), ("palette", 2, PALETTE), ("start_throw", 8, W), ("start_goal", 0xA, W), ("step", 0xC, W), ("unread_4", 4, W), ("unread_6", 6, W)]])

LEVEL_ROWS = 111                                     # more than there are levels
COLUMNS = ["life", "attack", "defense", "magic_defense", "evade", "hit_rate"]
BOY = [0xCC919D, 0xCC9359, 0xCC927B, 0xCC9437, 0xCC8E25, 0xCC8F03]
DOG = [0xCC9515, 0xCC96D1, 0xCC95F3, 0xCC97AF, 0xCC8FE1, 0xCC90BF]
WHO = {"boy_levels.txt": (0xCC8BD0, 100, BOY), "dog_levels.txt": (0xCC8CFC, 99, DOG)}
CHANCES = 26

HEAD = {
    "kinds.txt": """What moves on the map: people, monsters, chests, doors. docs/formats/stats.md has the fields.
kinds: which record a number of the scripts means; the numbers 0 and 1 are the boy and the dog, whose record is made in work RAM from 0 and 1.
program: %s
flags: %s   traits: %s
attack_type: %s
""" % (", ".join(PROGRAMS), ", ".join(FLAGS), ", ".join(TRAITS), ", ".join(ATTACKS)),
    "weapons.txt": """The 13 weapons (the last one with the first shells) and the two better shells, 14 and 15. attack is added to that of the boy's level.
class: %s; a sword counts a quarter more. The addresses are texts.
""" % ", ".join(CLASSES),
    "armor.txt": "Armour, helmets, arm guards and collars. defense_2 is the same number again; nothing reads it alone.\n",
    "items.txt": """Things to use from the ring. power: hit points for a healing thing. effect: offset in the list of effects (D1:80A6).
target: %s
""" % ", ".join(TARGETS),
    "formulas.txt": """Alchemy. power of a cast: power of the formula, times that of the level (factor), divided by the targets and one more. group: %s.
sign: which of two signs stands beside the name in the list. effect: offset in the list of effects (D1:80A6).
target: %s
needs: the ingredients by number and how many of each. The numbers:
""" % (", ".join(GROUPS), ", ".join(TARGETS)),
    "beads.txt": "What the helpers of the call beads can do. Fields as in formulas.txt; nothing reads ring.\n",
    "spells.txt": "Formulas of monsters, by the number that a script gives to its command. effect: offset in the list of effects (D1:80A6).\n",
    "boy_levels.txt": """Level, experience for the next one, and the figures of the boy without weapon and armour.
A charm gives him the value of five levels more, seven for the magic defence; so there are more rows than levels.
""",
    "dog_levels.txt": """Level, experience for the next one, and the figures of the dog without collar.
A charm gives it the value of five levels more; so there are more rows than levels.
""",
    "dog_shapes.txt": "The dog in the ages. shape: the number that scripts use. The addresses are pictures.\n",
    "hit_chances.txt": """Chance of a hit, out of 32768; 0: never. A row for each four points of evade (0-2, 3-6, 7-10 ... 99-100), a column for each four of the hit rate (0-3 ... 100).
""",
    "charge.txt": "Charge at which the partner strikes, by what the player has chosen for him. 1024 is a full one.\n",
    "missiles.txt": """What is thrown or shot. speed and z_speed in 1/16 pixel a frame, time in frames, power 0: that of the one who throws.
start_throw, start_goal, step: offsets in the table of routines D0:D967. attack_type: %s
numbers: the ones that a script can name.
""" % ", ".join(ATTACKS),
}
BLOCKS = {
    "kinds.txt": [KINDS], "weapons.txt": [WEAPONS, CLASS], "armor.txt": [ARMORS], "items.txt": [ITEMS], "formulas.txt": [GAINS, FACTORS, FORMULAS, NEEDS],
    "beads.txt": [BEADS], "spells.txt": [SPELLS], "dog_shapes.txt": [SHAPES], "missiles.txt": [MISSILES]}
LISTS = {                                           # file: (word of the line, address of the list, entries, first record, type of the entries)
    "kinds.txt": ("kind", 0xCEB55A, 143, KINDS), "missiles.txt": ("number", 0xD0D986, 16, MISSILES),
    "dog_shapes.txt": ("shape", 0xCF945D, 7, SHAPES)}
FILES = tuple(HEAD)


def comment(text):
    return "".join("; %s\n" % line for line in text.splitlines())


def extract(rom):
    """{file: text}"""
    out = {}
    for name in FILES:
        text = [comment(HEAD[name])]
        if name == "formulas.txt":
            text += ["; %d %s\n" % (i, asciiz(rom, 0xC40000 | get(rom, INGREDIENT_NAMES + 2 * i))) for i in range(22)]
        text.append("\n")
        if name in LISTS:
            word, base, count, table = LISTS[name]
            for i in range(count):
                v = get(rom, base + 2 * i)
                ram = {a: n for n, a in NO_RECORD.items()}.get(v)
                n, rest = divmod(v - (table.base & 0xFFFF), table.size)
                if not ram and (rest or not 0 <= n < table.count):
                    raise StatError("%s %d is no record" % (word, i))
                text.append("%s %d = %s%s\n" % (word, i, ram or n, " ; " + table.note(rom, n) if table.note and not ram else ""))
            text.append("\n")
        for table in BLOCKS.get(name, ()):
            text.append("\n".join(table.show(rom)) + "\n")
        if name in WHO:
            exp, count, columns = WHO[name]
            text.append("; level experience " + " ".join(COLUMNS) + "\n")
            for i in range(LEVEL_ROWS):
                row = [i, get(rom, exp + 3 * i, 3) if i < count else 0] + [get(rom, c + 2 * i) for c in columns]
                text.append("%5d %10d %5d %5d %5d %5d %5d %5d\n" % tuple(row))
        if name == "hit_chances.txt":
            for i in range(CHANCES):
                text.append("%2d  " % i + " ".join("%5d" % get(rom, 0xCFBAE3 + 2 * (CHANCES * i + k)) for k in range(CHANCES)) + "\n")
        if name == "charge.txt":
            for i in range(4):
                text.append("%d %d\n" % (i, get(rom, 0xCFDDB3 + 2 * i)))
        out[name] = "".join(text)
    return out


class Tree:
    """The files, built: data = {range: bytes}, pointers = {range: [(offset, target, form)]}."""

    def __init__(self, files):
        self.image, found = {}, []
        for name in FILES:
            if name not in files:
                raise StatError("%s is missing" % name)
            found += self._file(name, files[name])
        for i in range(57):                         # the list of weapons, shells and armour follows from the records
            v = WEAPONS.base + 0x24 * (i - 1) if 1 <= i <= 15 else ARMORS.base + 10 * (i - 17) if i >= 17 else NOTHING
            self._word(0xC43874 + 2 * i, v & 0xFFFF)
            found.append((0xC43874 + 2 * i, v, "ptr16"))
        self.data, self.pointers = {}, {}
        for name, start, size, _label in RANGES:
            missing = [a for a in range(start, start + size) if a not in self.image]
            if missing:
                raise StatError("%s: nothing for %06X" % (name, missing[0]))
            self.data[name] = bytes(self.image[a] for a in range(start, start + size))
            self.pointers[name] = [(a - start, t, form) for a, t, form in found if start <= a < start + size]

    def _word(self, a, v, size=2):
        for k in range(size):
            self.image[a + k] = v >> 8 * k & 0xFF

    def _file(self, name, text):
        if name in WHO:
            exp, count, columns = WHO[name]
            for i, (e, *row) in enumerate(grid(text, LEVEL_ROWS, 7, [0xFFFFFF] + [0xFFFF] * 6, name)):
                if i < count:
                    self._word(exp + 3 * i, e, 3)
                elif e:
                    raise StatError("%s: level %d has no room for experience" % (name, i))
                for c, v in zip(columns, row):
                    self._word(c + 2 * i, v)
            return []
        if name == "hit_chances.txt":
            for i, row in enumerate(grid(text, CHANCES, CHANCES, [0x8000] * CHANCES, name)):
                for k, v in enumerate(row):
                    self._word(0xCFBAE3 + 2 * (CHANCES * i + k), v)
            return []
        if name == "charge.txt":
            for i, row in enumerate(grid(text, 4, 1, [0xFFFF], name)):
                self._word(0xCFDDB3 + 2 * i, row[0])
            return []
        out = []
        if name in LISTS:
            text, out = self._list(name, text)
        tables = {t.word: t for t in BLOCKS[name]}
        blocks = parse(text, tables, name)
        try:
            for t in tables.values():
                out += t.write(self.image, blocks[t.word])
        except StatError as e:
            raise StatError("%s: %s" % (name, e)) from None
        return out

    def _list(self, name, text):
        """Takes the lines `<word> <n> = <record>` out of the text."""
        word, base, count, table = LISTS[name]
        rest, out, seen = [], [], set()
        for ln, line in enumerate(text.splitlines(), 1):
            w = line.split(";")[0].split()
            if len(w) < 1 or w[0] != word:
                rest.append(line)
                continue
            rest.append("")
            ram = NO_RECORD
            try:
                n = int(w[1])
                record = ram[w[3]] if w[3] in ram else int(w[3])
                if len(w) != 4 or w[2] != "=" or not 0 <= n < count or n in seen or w[3] not in ram and not 0 <= record < table.count:
                    raise ValueError
            except (ValueError, IndexError):
                raise StatError("%s:%d: `%s <0-%d> = <record>` expected, each number once" % (name, ln, word, count - 1)) from None
            seen.add(n)
            v = record if w[3] in ram else table.base + table.size * record
            self._word(base + 2 * n, v & 0xFFFF)
            if w[3] not in ram:
                out.append((base + 2 * n, v, "ptr16"))
        if len(seen) != count:
            raise StatError("%s: %d lines `%s` instead of %d" % (name, len(seen), word, count))
        return "\n".join(rest), out

    @classmethod
    def read(cls, directory):
        files = {}
        for name in FILES:
            path = os.path.join(directory, name)
            if os.path.isfile(path):
                with open(path, encoding="utf-8") as f:
                    files[name] = f.read()
        return cls(files)


def pointer_fields(rom):
    """[(address, target, what it is, form)] of the ROM."""
    tree = Tree(extract(rom))
    return [(start + at, t, "numbers of the fights", form) for name, start, _size, _label in RANGES for at, t, form in tree.pointers[name]]
