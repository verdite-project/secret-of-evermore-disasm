"""Proves on the running game: a changed price, what a shop does with the prices of a script, and what is saved.

    python tools/formats/tables/editproof.py [--build-dir build/tables-edit]

Item 1 gets the price 1234 in prices.txt. A script of map $26 gets a shop for item 0 (price 15), one for ingredient 49 (price 30), a trader who buys and sells item 0
for 15, and the screen for saving. The game starts from the example of tools/game/saveslot.py, buys one thing in each shop, sells items 0 and 1 and
saves in slot 2. The battery file that the game writes must have a right checksum, and in it: item 0 as before (+1, -1), item 1 one less, five pieces more of the
ingredient, and the money - 15 - 30 + 7 + 1234. The bonus cells must have $4F4F, the value the bus holds after `lda $4Fxx` in a bank without memory.
The pictures are left in <build-dir>/run/shots.
"""
import argparse
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "game"))
import saveslot as S          # noqa: E402

PRICE = 1234
SHOP = "sleep 300|shop_clear|shop_add 0, 15|s16[$23B9] = shopBuy(boy)|shop_clear|shop_add 49, 30|s16[$23B9] = shopBuy(boy)|" \
       "shop_clear|shop_add 0, 15|s16[$23B9] = shopSell(boy)|sleep 60|save_game 252|end"
EMPTY = ("map_26_look_00", "map_26_look_01", "map_26_look_02")          # make room; the bank is full
WITH_SHOP, ENTER = "script_0A3", "map_26_enter"
TWICE = "press B 4 90\npress B 4 90\n"             # the first one makes the thing blink, the second one buys or sells it
LEAVE = "press Y 4 200\n"
INPUTS = "wait 600\npress Start 4 60\nwait 300\npress B 4 200\npress B 4 1000\n" + 2 * (TWICE + LEAVE) + \
         TWICE + "press Left 4 60\n" + TWICE + LEAVE + "wait 200\npress Down 4 60\npress B 4 400\nwait 200\n"


def run(*args):
    r = subprocess.run([sys.executable, *args], cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        raise SystemExit("%s failed:\n%s" % (" ".join(args), r.stdout[-3000:]))


def edit(path, change):
    with open(path, encoding="utf-8") as f:
        text = change(f.read())
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def body(text, name, commands):
    new, n = re.subn(r"(?ms)^%s:\n.*?^    end$" % name, lambda m: "%s:\n    %s" % (name, "\n    ".join(commands)), text)
    if n != 1:
        raise SystemExit("map_26.txt has no %s" % name)
    return new


def script(text):
    sys.path.append(os.path.join(ROOT, "tools", "formats", "script"))
    import scriptrom
    with open(os.path.join(ROOT, "baserom.sfc"), "rb") as f:
        now = scriptrom.names_now(scriptrom.Rom(f.read()))
    for name in EMPTY:
        text = body(text, now[name], ["end"])
    text = body(text, now[WITH_SHOP], SHOP.split("|"))
    return re.sub(r"(?ms)^(%s:\n.*?)^    end$" % now[ENTER], r"\1    start %s()\n    end" % now[WITH_SHOP], text)


def slot(path, n):
    a, b = S.slot_range(n)
    with open(path, "rb") as f:
        data = f.read()[a:b]
    return data if S.valid(data) else None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--build-dir", default="build/tables-edit")
    a = ap.parse_args()
    out = os.path.join(ROOT, a.build_dir)
    tree, battery, inputs, played = (os.path.join(out, n) for n in ("tree", "example.srm", "proof.inp", "run"))
    run("tools/build.py", "--build-dir", a.build_dir)
    for d in (tree, played):
        shutil.rmtree(d, ignore_errors=True)
    shutil.copytree(os.path.join(ROOT, "assets"), tree)
    edit(os.path.join(tree, "tables", "prices.txt"), lambda t: re.sub(r"(?m)^1 +\d+", "1 %d" % PRICE, t, count=1))
    edit(os.path.join(tree, "script", "map_26.txt"), script)
    run("tools/build.py", "--build-dir", a.build_dir, "--mod", "--assets", tree)
    S.example(battery)
    with open(inputs, "w", encoding="utf-8", newline="\n") as f:
        f.write(INPUTS)
    game = [p for p in os.listdir(out) if p.endswith(".sfc")][0]
    run("tools/emu/run.py", "--rom", os.path.join(out, game), "--inputs", inputs, "--sram", battery, "--out", played, "--shot-every", "60", "--no-apu", "--no-spc")
    written = [os.path.join(d, f) for d, _s, files in os.walk(played) for f in files if f.endswith(".srm")]
    old, new = slot(battery, 0), slot(written[0], 1) if written else None
    if new is None:
        raise SystemExit("NOT PROVED: no saved game in slot 2")
    at = {name: place for name, place, _size in S.fields()}

    def number(data, name, i=0, size=1):
        return int.from_bytes(data[at[name] + i:at[name] + i + size], "little")
    tests = (("item 0", number(new, "itemCounts"), number(old, "itemCounts")), ("item 1", number(new, "itemCounts", 1), number(old, "itemCounts", 1) - 1),
             ("ingredient 49", number(new, "ingredients", 1), number(old, "ingredients", 1) + 5),
             ("money", number(new, "money", 0, 3), number(old, "money", 0, 3) - 15 - 30 + 15 // 2 + PRICE), ("bonus", number(new, "boyAttackBonus", 0, 2), 0x4F4F))
    for name, is_, want in tests:
        print("%-14s %6d, expected %6d" % (name, is_, want))
    ok = all(x == y for _n, x, y in tests)
    print("PROVED" if ok else "NOT PROVED")
    return int(not ok)


if __name__ == "__main__":
    sys.exit(main())
