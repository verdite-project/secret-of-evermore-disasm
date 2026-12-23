"""Saved games in a battery file (8 KB): show them, change them, and prove their layout on the running game.

    python tools/game/saveslot.py show FILE.srm                         every slot with a right checksum, field by field
    python tools/game/saveslot.py set FILE.srm SLOT field=value ...     changes fields and the checksum; SLOT 1-4
    python tools/game/saveslot.py example FILE.srm                      a game that has nearly everything, for inputs/menus.inp
    python tools/game/saveslot.py prove [--out build/saveslot]          makes a file, loads it in the emulator, compares

The fields are those of the record SaveSlot in db/modules/save/structs.txt; docs/menus.md describes them. A value is a number ($ = hexadecimal),
for place, boyName and dogName a text, for a longer field its bytes as hexadecimal digits.

prove     Every byte of slot 2 gets a number by its place, only the cells that the start screen or the new map needs get real ones. The game loads it; in
          the first frame with the names of the slot in RAM, each field has to stand where MAP says. The pictures of the start screen are left in
          the directory, to be looked at.
"""
import argparse
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
STRUCTS = os.path.join(ROOT, "db", "modules", "save", "structs.txt")
FILE_SIZE, FIRST, SIZE, SLOTS = 0x2000, 2, 0x331, 4
SEED = 0x043F
TEXTS = ("place", "boyName", "dogName")
BOY, DOG, BOY_KIND, DOG_KIND = 0x4E89, 0x4F37, 0x0A26, 0x0A70
# field: address in work RAM; the fields behind it in the record stand behind it there too, up to the next one named here
MAP = {"boyName": 0x2210, "dogName": 0x2234, "equipment": 0x0ABA, "formulaProgress": 0x2F52,
       "variables2258": 0x2258, "ingredients": 0x22FF, "variables2361": 0x2361, "variables2513": 0x2513}
OBJECT = {"HitPoints": 0x2A, "Statuses": 0x46, "ColorStates": 0x9A, "Color9C": 0x9C, "Color9E": 0x9E, "AttackBonus": 0xA0, "DefenseBonus": 0xA2,
          "EvadeBonus": 0xA4, "HitRateBonus": 0xA6, "MagicDefenseBonus": 0xA8, "LastDamage": 0xAA, "ReviveCharge": 0xAC}
KIND = {"MaxHitPoints": 0x0F, "Attack": 0x19, "Defense": 0x1B, "MagicDefense": 0x1D, "Evade": 0x1F, "HitRate": 0x21, "Experience": 0x23, "Level": 0x2A,
        "ChargeLimit": 0x2C}
LOST = re.compile(r"(boy|dog)(\w+Bonus|LastDamage|ReviveCharge)$")          # the game writes them to a place without memory


def fields():
    out, inside = [], False
    with open(STRUCTS, encoding="utf-8") as f:
        for line in f:
            words = line.split("#")[0].split()
            if words[:2] == ["struct", "SaveSlot"]:
                inside = True
            elif words == ["end"]:
                inside = False
            elif inside and words:
                at, size = (int(w[1:], 16) if w[0] == "$" else int(w) for w in words[:2])
                out.append((words[2], at, size))
    return out


def checksum(data):
    """SaveSlot_Checksum (CD:B478) over all bytes behind the sum"""
    s = SEED
    for i, b in enumerate(data):
        carry = 0
        if i:
            carry, s = s >> 15, s << 1 & 0xFFFF
        s = s & 0xFF00 | (s + b + carry) & 0xFF
    return s


def slot_range(n):
    return FIRST + n * SIZE, FIRST + (n + 1) * SIZE


def valid(slot):
    return int.from_bytes(slot[:2], "little") == checksum(slot[2:])


def close(slot):
    slot[:2] = checksum(slot[2:]).to_bytes(2, "little")


def value(name, size, text):
    if name in TEXTS:
        data = text.encode("ascii") + b"\0"
    elif size > 3:
        data = bytes.fromhex(text)
        if len(data) != size:
            raise SystemExit("error: %s has %d bytes" % (name, size))
    else:
        data = (int(text[1:], 16) if text.startswith("$") else int(text)).to_bytes(size, "little")
    if len(data) > size:
        raise SystemExit("error: %s is too long for its %d bytes" % (name, size))
    return data


def show(path):
    data = open(path, "rb").read()
    print("sound: %s; last slot: %d" % ("setting %d" % (data[0] & 1), data[1] // 2 + 1))
    for n in range(SLOTS):
        a, b = slot_range(n)
        slot = data[a:b]
        if not valid(slot):
            print("\nslot %d: empty" % (n + 1))
            continue
        print("\nslot %d" % (n + 1))
        for name, at, size in fields():
            v = slot[at:at + size]
            print("  $%03X %-22s %s" % (at, name, v.split(b"\0")[0].decode("ascii", "replace") if name in TEXTS else int.from_bytes(v, "little") if size <= 3 else v.hex()))
    return 0


def change(path, n, pairs):
    if not 1 <= n <= SLOTS:
        raise SystemExit("error: there are %d slots" % SLOTS)
    data, places = bytearray(open(path, "rb").read()), {name: (at, size) for name, at, size in fields()}
    a, b = slot_range(n - 1)
    slot = data[a:b]
    for p in pairs:
        name, _is, text = p.partition("=")
        if name not in places or name == "checksum":
            raise SystemExit("error: no field %r" % name)
        at, size = places[name]
        new = value(name, size, text)
        slot[at:at + len(new)] = new
    close(slot)
    data[a:b] = slot
    with open(path, "wb") as f:
        f.write(data)
    return 0


REAL = {"place": "Proof", "boyName": "Abcde", "dogName": "Vwxyz", "boyHitPoints": 123, "dogHitPoints": 45, "boyMaxHitPoints": 234, "dogMaxHitPoints": 67,
        "boyExperience": 70000, "dogExperience": 80000, "boyLevel": 17, "dogLevel": 23, "mapNumber": 0x38, "windowStyle": 0, "menuFill": 0,
        "storyEra": 2, "landingPlace": 0xFFFF, "equipment": bytes(12), "money": bytes.fromhex("393000" "a08601" "e80300" "4b0000"), "moneyPurse": 3,
        "setFormulas": b"\xff" * 9}
INPUTS = """wait 600
press Start 4 60
wait 300
press B 4 200
press B 4 400
"""


def example(path):
    owned = bytearray(0x92)                      # 7E:2258-22E9: formulas from the first byte on, charms, weapons
    for i in (*range(8), 9, 10, 11, 12):
        owned[i] = 0xFF
    owned[0x82:0x84] = b"\xFE\x3F"
    free = b"\xff\xff\0\0\0\0" * 4
    what = {"place": "Test", "boyName": "Boy", "dogName": "Dog", "boyHitPoints": 90, "dogHitPoints": 80, "boyMaxHitPoints": 100, "dogMaxHitPoints": 100,
            "boyAttack": 30, "boyDefense": 20, "boyLevel": 5, "dogLevel": 5, "dogAttack": 20, "mapNumber": 0x26, "storyEra": 2, "landingPlace": 0xFFFF,
            "dogAttackLevel": 0x100, "menuFill": 0x1924, "variables2258": owned, "ingredients": b"\x0a" * 22, "itemCounts": b"\3" * 8,
            "equipmentCounts": b"\1" * 40, "tradeGoods": b"\3\0" * 13, "weaponLevels": b"\0\1" * 13, "formulaLevels": b"\1\0" * 35,
            "money": b"\x10\x27\0" * 4, "setFormulas": bytes((0, 2, 4, 6, 8, 16, 18, 20, 22)), "equipment": b"\2" + bytes(11),
            "boyStatuses": free, "dogStatuses": free}
    with open(path, "wb") as f:
        f.write(bytes(FILE_SIZE))
    return change(path, 1, ["%s=%s" % (n, v.hex() if isinstance(v, (bytes, bytearray)) else v) for n, v in what.items()])


def prove(out):
    os.makedirs(out, exist_ok=True)
    slot = bytearray((i * 7 + 13 * (i >> 8) + 1) & 0x7F for i in range(SIZE))
    for name, at, size in fields():
        if name in REAL:
            v = REAL[name]
            v = v.encode() + b"\0" if isinstance(v, str) else v.to_bytes(size, "little") if isinstance(v, int) else v
            slot[at:at + len(v)] = v
    close(slot)
    data = bytearray(FILE_SIZE)
    data[1] = 2                                  # the cursor starts at slot 2
    a, b = slot_range(1)
    data[a:b] = slot
    battery, inputs = os.path.join(out, "proof.srm"), os.path.join(out, "proof.inp")
    with open(battery, "wb") as f:
        f.write(data)
    with open(inputs, "w", encoding="utf-8", newline="\n") as f:
        f.write(INPUTS)
    run = os.path.join(out, "run")

    def play(*more):
        r = subprocess.run([sys.executable, "tools/emu/run.py", "--rom", "baserom.sfc", "--inputs", inputs, "--sram", battery, "--out", run,
                            "--no-apu", "--no-spc", *more], cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        if r.returncode:
            raise SystemExit("the run failed:\n" + r.stdout[-2000:])
    play("--watch", "7E2210:2,7E2212:2", "--shot-every", "30")
    want = [int.from_bytes(REAL["boyName"].encode()[i:i + 2], "little") for i in (0, 2)]
    with open(os.path.join(run, "watch.tsv"), encoding="utf-8") as f:
        rows = [line.split() for line in f if line[0].isdigit()]
    at = next((int(r[0]) for r in rows if [int(x, 16) for x in r[1:3]] == want), None)
    if at is None:
        raise SystemExit("NOT PROVED: the slot was not loaded")
    play("--dump-wram-at", str(at))
    ram = open(os.path.join(run, "wram_f%06d.bin" % at), "rb").read()
    bad, lost, good, n, base = [], [], 0, 0, None
    for name, place, size in fields():
        if name in ("checksum", "place"):
            continue
        who, what = re.match(r"(boy|dog|)(.*)", name).groups()
        if name in MAP:
            base = MAP[name] - place
        where = base + place
        if who and what in OBJECT:
            where = (BOY if who == "boy" else DOG) + OBJECT[what]
        elif who and what in KIND:
            where = (BOY_KIND if who == "boy" else DOG_KIND) + KIND[what]
        used = slot[place:place + size].index(0) + 1 if name in TEXTS else size
        same = ram[where:where + used] == slot[place:place + used]
        if LOST.match(name):
            if same:
                bad.append(name + " is loaded after all")
            lost.append(name)
        elif same:
            good, n = good + used, n + 1
        else:
            bad.append("%s (7E:%04X)" % (name, where))
    print("loaded at frame %d; %d fields with %d bytes stand in RAM as in the slot; not loaded: %d fields" % (at, n, good, len(lost)))
    print("PROVED" if not bad else "NOT PROVED: " + ", ".join(bad))
    return int(bool(bad))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="command", required=True)
    sub.add_parser("show").add_argument("file")
    sub.add_parser("example").add_argument("file")
    p = sub.add_parser("set")
    p.add_argument("file")
    p.add_argument("slot", type=int)
    p.add_argument("field", nargs="+")
    sub.add_parser("prove").add_argument("--out", default=os.path.join(ROOT, "build", "saveslot"))
    a = ap.parse_args()
    if a.command == "example":
        return example(a.file)
    return show(a.file) if a.command == "show" else change(a.file, a.slot, a.field) if a.command == "set" else prove(a.out)


if __name__ == "__main__":
    sys.exit(main())
