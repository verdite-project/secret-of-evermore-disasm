"""Tests of the names in the script files (scriptnames.py, docs/script.md, "Names"): python tools/formats/script/test_names.py"""
import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, HERE)

import scriptfiles as T       # noqa: E402
import scriptlang as L        # noqa: E402
import scriptnames as N       # noqa: E402
import scriptrom as S         # noqa: E402

CONSTANTS = "[kind]\n1 KIND_DOG\n$17 KIND_BLIMP\n[purse]\n3 PURSE_JEWELS\n[object bits]\n2 OBJ_NO_FIGHT\n$20 OBJ_SCRIPTED\n[mode]\n26 SET_STILL_ON\n"


class Case(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir, True)

    def write(self, name, text):
        path = os.path.join(self.dir, *name.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        return path

    def fails(self, parts, what, *args):
        with self.assertRaises(L.ScriptError) as e:
            what(*args)
        for part in parts:
            self.assertIn(part, str(e.exception))


class Labels(Case):
    def read(self):
        return N.read_labels(self.dir)

    def test_name_and_comment(self):
        self.write("map_25.txt", "# of the file\n\n; first line\n; second line\nD4:8123  Village_Enter\nD4:9000 Village_Leave\n")
        got = self.read()["map_25"]
        self.assertEqual(got[0xD48123][:2], ("Village_Enter", ["first line", "second line"]))
        self.assertEqual(got[0xD49000][:2], ("Village_Leave", []))

    def test_twice(self):
        self.write("map_25.txt", "D4:8123 Village_Enter\n")
        self.write("map_26.txt", "\nD4:9123 Village_Enter\n")
        self.fails(["map_26.txt:2", "Village_Enter", "map_25.txt:1"], self.read)
        self.write("map_26.txt", "D4:8123 Clearing_Enter\n")
        self.fails(["map_26.txt:1", "D4:8123", "map_25.txt:1"], self.read)

    def test_form(self):
        for line in ("D4:8123 village_enter", "D4:8123 VillageEnter", "D4:8123 Village_Enter now", "D4:7123 Village_Enter", "map_25_enter Village_Enter", "D4:8123"):
            self.write("map_25.txt", "\n%s\n" % line)
            self.fails(["map_25.txt:2"], self.read)
        self.write("map_25.txt", "; a comment\n\nD4:8123 Village_Enter\n")
        self.fails(["map_25.txt:2", "comment"], self.read)

    def test_written_again(self):
        labels = {"map_25": {0xD49000: N.Label("Village_Leave", [], ""), 0xD48123: N.Label("Village_Enter", ["one", "two"], "")}}
        N.write_labels(labels, ["map_25"], self.dir)
        first = self.read()["map_25"]
        self.assertEqual({a: x[:2] for a, x in first.items()}, {a: x[:2] for a, x in labels["map_25"].items()})
        N.write_labels({"map_25": first}, ["map_25"], self.dir)
        self.assertEqual(self.read()["map_25"], first)


class InTheRom(Case):
    """Labels against the scripts of the ROM."""

    @classmethod
    def setUpClass(cls):
        with open(os.path.join(ROOT, "baserom.sfc"), "rb") as f:
            cls.rom = f.read()
        r = S.Rom(cls.rom)
        cls.start = {n: S.address(v) for v, n in S.entries(r, True)}

    def extract(self, file, at, name, comment=()):
        return T.Extractor(self.rom, L.Names(), {file: {at: N.Label(name, list(comment), "labels/%s.txt:7" % file)}})

    def test_every_file_has_the_new_name(self):
        e = self.extract("common", self.start["script_036"], "Map_Arrive", ["how they come in"])
        texts = {r.name: e.tables() if r.name == T.TABLES else e.script(r) for r in e.ranges}
        self.assertIn("; how they come in\n; script_036\nMap_Arrive:\n", texts["common"])
        self.assertIn("script  Map_Arrive ", texts["tables"])
        for text in texts.values():
            self.assertNotIn("script_036", "\n".join(line.split(";")[0] for line in text.splitlines()))
        self.assertGreater(sum(t.count("call Map_Arrive()") for t in texts.values()), 5)

    def test_no_label(self):
        at = self.start["map_25_enter"]
        self.fails(["labels/map_25.txt:7", "Village_Enter", "nothing starts"], self.extract, "map_25", at + 1, "Village_Enter")
        self.fails(["labels/map_26.txt:7", "map_25"], self.extract, "map_26", at, "Village_Enter")
        self.fails(["labels/map_99.txt:7", "map_99"], self.extract, "map_99", at, "Village_Enter")


class Variables(Case):
    def load(self, **files):
        self.write("constants.txt", CONSTANTS)
        for name, text in files.items():
            self.write(name.replace("__", "/") + ".txt", text)
        return N.load(self.dir, songs=None)

    def test_one_cell_one_name(self):
        for second in ("$2391 s16 present\n", "$2393 s16 gift\n"):
            self.fails(["village.txt:1", "names.txt:2"], lambda: self.load(names="\n$2391 s16 gift\n", names__village=second))

    def test_form(self):
        for line in ("$2391 s16 Gift", "$2391 gift", "$2391.3 s16 gift", "$2391.9 gift", "$2391 s16 self", "$2391 s16 gift :nothing", "2391 s16 gift"):
            self.fails(["village.txt:2"], lambda: self.load(names__village="\n%s\n" % line))

    def test_names_of_some_files(self):
        n = self.load(names__volcano="[map_3B map_3C]\n$2834 s16 rock\n[map_3D]\n$2834 s16 lid\n[all]\n$2836 s16 other\n")
        shown = [L.show_variable(L.parse_variable("2834", "s16"), n.of(f)) for f in ("map_3B", "map_3C_part2", "map_3D", "map_01")]
        self.assertEqual(shown, ["rock", "rock", "lid", "s16[$2834]"])
        self.fails(["village.txt:2"], lambda: self.load(names__village="[map_25]\n$2836 s16 mine\n"))


class Numbers(Case):
    def setUp(self):
        super().setUp()
        self.write("constants.txt", CONSTANTS)
        self.write("maps.txt", "$25 VILLAGE prehistoria   # huts\n")
        self.write("names.txt", "$2348 u8 purse :purse\n")
        self.names = N.load(self.dir, songs=None)

    def code(self, text):
        return L.encode(*L.parse(text, self.names)[:2]) if hasattr(L, "encode") else L.parse(text, self.names)

    def test_name_and_number_are_the_same(self):
        for name, number in (("spawn_tile KIND_BLIMP, OBJ_NO_FIGHT | OBJ_SCRIPTED, 3, 4", "spawn_tile 23, 34, 3, 4"), ("load_map 1, 2, MAP_VILLAGE", "load_map 1, 2, 37"),
                             ("purse = PURSE_JEWELS", "u8[$2348] = 3"), ("set_mode boy, SET_STILL_ON", "set_mode boy, 26")):
            self.assertEqual(self.code(name), self.code(number), name)
        self.fails(["KIND_NOBODY"], self.code, "spawn_tile KIND_NOBODY, 3, 4")

    def test_twice(self):
        self.write("constants.txt", CONSTANTS + "[more]\n1 KIND_DOG\n")
        self.fails(["constants.txt:12", "KIND_DOG", "constants.txt:2"], N.load, self.dir, None)
        self.write("constants.txt", "[kind]\n1 KIND_DOG\n1 KIND_CAT\n")
        self.fails(["constants.txt:3", "KIND_DOG"], N.load, self.dir, None)

    def test_maps(self):
        self.assertEqual(self.names.maps[0x25][:3], ("VILLAGE", "prehistoria", "huts"))
        self.write("maps.txt", "$25 VILLAGE prehistoria\n$26 VILLAGE prehistoria\n")
        self.fails(["maps.txt:2", "VILLAGE"], N.load, self.dir, None)
        self.write("maps.txt", "$7F VILLAGE prehistoria\n")
        self.fails(["maps.txt:1"], N.load, self.dir, None)

    def test_the_real_files(self):
        names = N.load()
        self.assertEqual(sorted(names.maps), list(range(N.MAPS)))
        self.assertEqual(names.constants.values["SONG_FIGHT_WON"], 50)


if __name__ == "__main__":
    unittest.main()
