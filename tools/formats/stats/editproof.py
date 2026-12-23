"""Proves that edited numbers work: a changed copy of the files, built with --mod and played.

    python tools/formats/stats/editproof.py [--build-dir build/stats-edit]

Edits: the kind KIND gets other hit points and no defences, weapon 1 another attack; formula 13 (Fireball) more power. The original and the edited game play the same fight, the boy with weapon 1 against one of that kind. From the work RAM come the
figures of the boy, the hit points of the foe when it appears, and each damage it takes from him. The power is his attack by his charge, less a
quarter of the defence; a damage has to lie between 3/4 and 3/2 of it (docs/battle.md). Then the same with the formula:
one of the damages has to be power * (64 - magic defence) / 64, with the power that stands in the record of the effect.

Needs a start state: python tools/emu/mkstate.py --rom baserom.sfc --states build/emu/states
"""
import argparse
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
sys.path[:0] = [os.path.join(ROOT, "tools"), HERE]
KIND, RECORD, WEAPON, FORMULA = 37, 137, 1, 13
FIRST_OBJECT, BOY, BOY_KIND, FULL = 0x3DDF, 0x4E89, 0x0A26, 999
NEXT, OBJECT_KIND, LIFE, CHARGE, DAMAGE, ATTACKER = 0x5E, 0x60, 0x2A, 0x2E, 0x76, 0x36
ATTACK, DEFENSE, MAGIC_DEFENSE = 0x19, 0x1B, 0x1D
EFFECTS = [0x3364 + 0x40 * i for i in range(8)] + [0x3564 + 0x76 * i for i in range(8)]
CASTER, POWER = 0x28, 0x2A
EDITS = [("kinds.txt", "record %d" % RECORD, {"life": 7777, "defense": 0, "magic_defense": 0}), ("weapons.txt", "weapon %d" % WEAPON, {"attack": 200}),
         ("formulas.txt", "formula %d" % FORMULA, {"power": 200})]


def look(rom, formula):
    """Prints what the fight shows."""
    import stattables as T
    from snesdis.emu import jobs, mesen
    with open(rom, "rb") as f:
        image = f.read()
    kind = T.get(image, 0xCEB55A + 2 * KIND)
    defense = T.get(image, 0xCE0000 + kind + DEFENSE)
    found = {"first": 0, "before": 0, "hits": [], "power": 0}
    word = lambda w, a: w[a] | w[a + 1] << 8                    # noqa: E731

    def frame(_m, _f, w):
        for e in EFFECTS:
            if word(w, e + CASTER) == BOY:
                found["power"] = found["power"] or word(w, e + POWER)
        a, n = word(w, FIRST_OBJECT), 0
        while a and n < 40:
            if word(w, a + OBJECT_KIND) == kind:
                life, damage = word(w, a + LIFE), word(w, a + DAMAGE)
                found["first"] = found["first"] or life
                if damage and not found["before"] and (formula or word(w, a + ATTACKER) == BOY):
                    charge = word(w, BOY + CHARGE)
                    attack = word(w, BOY_KIND + ATTACK)
                    power = attack // 4 if charge < 0x200 else attack // 2 if charge < 0x400 else attack * (1 if charge < 0x800 else 2 if charge < 0xC00 else 4)
                    found["hits"].append((damage, attack, max(1, power - defense // 4)))
                found["before"] = damage
            a, n = word(w, a + NEXT), n + 1
    keep = [["7E%04X" % a, "%02X%02X" % (FULL & 0xFF, FULL >> 8)] for a in (BOY_KIND + 0xF, BOY + LIFE)]
    action = {"spawn": [[KIND, 32, 48]]}
    job = {"id": "stats", "state": "build/emu/states/field.mss", "steady": 12, "frames": 900, "set": "forced", "seed": 1, "input_after": 1,
           "repoke": keep, "require": []}
    if formula:
        job.update(action=dict(action, formulas=[FORMULA]), profile="ring", profile_opt={"ring": "formulas", "slot": 0, "then": "- B - - - B", "times": 1})
    else:
        job.update(action=dict(action, weapon=WEAPON), profile="fight", profile_opt={"hold": 60})
    m = mesen.Mesen(os.path.join(ROOT, "build", "emu", "stats-edit"))
    try:
        m.load(os.path.abspath(rom))
        jobs.run_job(m, job, None, on_frame_extra=frame)
    finally:
        m.close()
    hits = found["hits"]
    if formula:
        magic, damage = T.get(image, 0xCE0000 + kind + MAGIC_DEFENSE), [h[0] for h in hits]
        expected = max(1, found["power"] * (64 - magic) // 64)
        print("the formula with power %d: foe with %d hit points and magic defence %d takes %s; expected %d" % (
            found["power"], found["first"], magic, " ".join(map(str, damage)) or "nothing", expected))
        return int(expected not in damage)
    good = [h for h, _a, n in hits if n * 3 // 4 <= h <= n * 3 // 2]
    print("attack of the boy %d, foe with %d hit points and defence %d; damage (power): %s; %d of %d in the bounds" % (
        hits[-1][1] if hits else 0, found["first"], defense, " ".join("%d (%d)" % (h, n) for h, _a, n in hits), len(good), len(hits)))
    return int(not hits or len(good) != len(hits))


def edit(path, block, values):
    with open(path, encoding="utf-8") as f:
        text = f.read()
    m = re.search(r"(?ms)^%s\b.*?(?=^\S|\Z)" % block, text)
    part = m[0]
    for field, v in values.items():
        part, n = re.subn(r"(?<=\b%s=)\S+" % field, str(v), part, count=1)
        if not n:
            raise SystemExit("%s: no %s in %s" % (path, field, block))
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text[:m.start()] + part + text[m.end():])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--build-dir", default="build/stats-edit")
    ap.add_argument("--look", nargs=2, help=argparse.SUPPRESS)
    a = ap.parse_args()
    if a.look:
        return look(a.look[0], a.look[1] == "formula")
    tree = os.path.join(ROOT, a.build_dir, "tree")
    shutil.rmtree(tree, ignore_errors=True)
    shutil.copytree(os.path.join(ROOT, "assets"), tree)
    for name, block, values in EDITS:
        edit(os.path.join(tree, "stats", name), block, values)
        print("%s, %s: %s" % (name, block, ", ".join("%s=%s" % v for v in values.items())))
    r = subprocess.run([sys.executable, "tools/build.py", "--build-dir", a.build_dir, "--mod", "--assets", tree], cwd=ROOT, stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        raise SystemExit(r.stdout[-3000:])
    out = os.path.join(ROOT, a.build_dir)
    edited = os.path.join(out, next(p for p in os.listdir(out) if p.endswith(".sfc")))
    bad = 0
    for what in ("weapon", "formula"):
        for name, rom in (("original", os.path.join(ROOT, "baserom.sfc")), ("edited", edited)):     # the emulator runs once in a process
            sys.stdout.write("%-9s " % name)
            sys.stdout.flush()
            bad |= subprocess.run([sys.executable, os.path.abspath(__file__), "--look", rom, what], cwd=ROOT).returncode
    print("NOT PROVED" if bad else "PROVED")
    return bad


if __name__ == "__main__":
    sys.exit(main())
