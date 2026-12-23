"""Checks the documents: every name, file and link in them exists, and they quote no text of the game.

    python tools/docscheck.py [file.md ...]        without files: README.md, CLAUDE.md and all of docs/

names    a name in `backticks` stands somewhere in db/ or in the sources of tools/. In the pages of docs/story/ it has to be a script, a
         flag, a variable, a constant or a map of db/script/. `Pipes_GoUnder...` is the beginning of a name, `camp...Found` its two ends,
         `_OpenChest` the end of one.
files    a path in backticks (not the picture of a frame, f001900.png), or behind `python` in a block, exists. Files that a build makes are looked for in assets/; NN and the like
         stand for any number.
links    the file of a link exists, and the heading that it names.
texts    no seven words in a row are those of a text of the game, here and in the comments of db/script/. Needs the files of assets/;
         without them this part is left out, and the last line says so.
places   no path of a single computer.

The exit status is 1 when something is wrong; each line names file and line.
"""
import argparse
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MADE = ("assets/", "build/")                     # not tracked; what is in them depends on the build
ELSEWHERE = {"docs/playbook.md": "manuals of the toolkit", "docs/database.md": "", "docs/relocation.md": "", "docs/emulator.md": "",
             "tools/emu/joblists/foes.jsonl": "jobs of the emulator, not in every copy", "tools/emu/joblists/weapons.jsonl": "",
             "tools/emu/joblists/spells.jsonl": ""}
VERBS = {"SetUp"}                              # of docs/names.md, only a part of names
EXAMPLES = {"lowerCase", "lang.py", "other.s", "FILE.s",      # stand for something else, or are said not to be used
            "Village_TalkToFireEyes", "metStrongHeart",       # show the form of a name in docs/script.md
            "Menu_NextFrame"}                                 # docs/menus.md: CC:B63B has another name
WORDS_IN_A_ROW = 7
SPAN, LINK = re.compile(r"`([^`]+)`"), re.compile(r"\[[^\]]*\]\(([^)\s]+)\)")
IDENT = re.compile(r"\w+")
# what has to be a name: Place_Verb, camelCase, CamelCase, UPPER_CASE
NAMELIKE = re.compile(r"[A-Z]\w*_\w+|[a-z]+\d*[A-Z]\w*|[A-Z][a-z]+\d*[A-Z]\w*|[A-Z][A-Z0-9]*_\w+")
FILE = re.compile(r"(?:[\w.<>*-]+/)+[\w.<>*-]*|[\w<>*-]+\.(?:py|txt|md|toml|inc|cfg|json|csv|wav|png|tmx|tsx|bin|inp|map|sfc|s)\b")
PLACE = re.compile(r"(?<![\w$])[A-Za-z]:\\|(?<![\w$:])[A-Z]:/\w|(?<![\w.])/(?:[a-z]/code|home|Users|mnt)/")


def read(path):
    return path.read_text(encoding="utf-8")


def tracked():
    """The files of this repository and those of its submodule."""
    return [f for options in (["-co", "--exclude-standard"], ["--recurse-submodules", "toolkit"]) for f in
            subprocess.run(["git", "ls-files", *options], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split("\n")]


def made_files():
    """The files that the codecs wrote, and the generated sources of the last build."""
    return [f.relative_to(ROOT).as_posix() for top in ("assets", "build") for f in (ROOT / top).glob("**/*" if top == "assets" else "*/src/**/*")
            if f.suffix != ".sfc"]


def script_names():
    """The names that scripts, flags, variables, constants and maps have in db/script/."""
    names = set()
    base = ROOT / "db/script"
    for f in [base / "names.txt", base / "constants.txt", base / "maps.txt", *(base / "names").glob("*.txt"), *(base / "labels").glob("*.txt")]:
        for line in read(f).splitlines():
            line = re.sub(r"\s#.*", "", line)
            if line and line[0] not in "#;[":
                names.update(w for w in line.split()[1:] if re.fullmatch(r"\.?[A-Za-z_]\w*", w))
    for line in read(ROOT / "tools/formats/sound/songs.txt").splitlines():
        names.update("SONG_" + w.upper() for w in IDENT.findall(line.partition("#")[0]))
    names.update(IDENT.findall(read(ROOT / "tools/formats/script/scriptlang.py")) + IDENT.findall(read(ROOT / "tools/formats/script/commands.txt")))
    return {n.lstrip(".") for n in names}


def other_names(files):
    """Every word of the database and of the tools: names of routines, cells, fields, functions."""
    words = {"MAP_" + m for m in re.findall(r"^\$\w\w (\w+)", read(ROOT / "db/script/maps.txt"), re.M)}
    for f in files:
        if f.startswith(("db/", "tools/", "toolkit/snesdis/", "game.toml", "Makefile")) and f.endswith((".txt", ".py", ".toml", ".map", "Makefile", ".json", ".inc", ".lua")):
            words.update(IDENT.findall(read(ROOT / f)))
    return words


class Names:
    def __init__(self, names):
        self.names, self.text = names, "\n" + "\n".join(sorted(names)) + "\n"

    def has(self, word):
        if word in VERBS or word.endswith("_") and "\n" + word in self.text:            # `AnimCommand_` is a family of names
            return True
        if word in self.names or word in EXAMPLES or re.fullmatch(r"BANK_[0-9A-F]{2}", word):
            return True
        if "..." in word:
            parts = [re.sub("NN+", r"\\d+", p) for p in word.split("...")]
            return bool(re.search(r"\n%s%s\n" % (r"\w*" if word[0] == "_" else "", r"\w*".join(parts)), self.text)) or "NN" in word
        return word.startswith("_") and word + "\n" in self.text


def words_to_check(span):
    """The words of a span that have to be names."""
    if re.search(r"[<>]\w*[<>]|--|\s-\w", span) or FILE.fullmatch(span):
        return []
    found = re.findall(r"(?:\w|\.\.\.)+", span)
    return [w for w in found if NAMELIKE.fullmatch(w.replace("...", "X" if w.startswith("...") else "")) or
            (w.startswith("_") and re.match(r"_[A-Z][a-z]", w)) or ("..." in w and re.search(r"[A-Za-z]{3}", w))]


def slug(heading):
    heading = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", heading).replace("`", "")
    return re.sub(r"[^\w\- ]", "", heading.strip().lower()).replace(" ", "-")


def anchors(path):
    seen, out, fenced = {}, set(), False
    for line in read(path).splitlines():
        if line.lstrip().startswith("```"):
            fenced = not fenced
        m = None if fenced else re.match(r"#+\s+(.*)", line)
        if m:
            s = slug(m[1])
            out.add(s if s not in seen else "%s-%d" % (s, seen[s]))
            seen[s] = seen.get(s, 0) + 1
    return out


def path_of_game(name):
    return not name.startswith(("tools/", "db/", "docs/", "inputs/"))


def file_exists(name, files):
    name = name.rstrip("/")
    if name in ELSEWHERE or name in EXAMPLES or name.startswith("build") or name.endswith(".sfc") or re.fullmatch(r"f\d{6}\.png", name) or name + "/" in MADE or "<" in name:
        return True
    pattern = re.sub("NN+", r"\\w+", re.escape(name).replace(r"\*", "[^/]*"))
    return bool(re.search(r"(?m)(?:^|/)%s(?:/|$)" % pattern, files)) or (path_of_game(name) and not (ROOT / "assets/maps").is_dir())


def game_texts():
    """{seven words in a row: where} of all texts of the game."""
    found = {}
    for f in [*(ROOT / "assets/text").glob("**/*.txt"), *(ROOT / "assets/script").glob("*.txt")]:
        for line in read(f).splitlines():
            if line.startswith((";", "#")):
                continue
            if f.parent.name == "script":
                line = line.partition("; ")[2] if re.match(r"\s+(print|notify)\b", line) else ""
            for piece in re.split(r"[{\[][^}\]]*[}\]]|\|", line):
                w = plain(piece)
                for i in range(len(w) - WORDS_IN_A_ROW + 1):
                    found.setdefault(tuple(w[i:i + WORDS_IN_A_ROW]), f.name)
    return found


def plain(text):
    return re.findall(r"[a-z0-9]+", text.lower().replace("'", "").replace("’", ""))


def check_page(path, files, story, everything, texts):
    rel = path.relative_to(ROOT).as_posix()
    known = story if rel.startswith("docs/story/") else everything
    fenced = False
    for n, line in enumerate(read(path).splitlines(), 1):
        def wrong(text):
            return "%s:%d: %s" % (rel, n, text)
        if PLACE.search(line):
            yield wrong("a path of one computer")
        for w in quoted(line, texts):
            yield wrong("a text of the game: %s" % w)
        if line.lstrip().startswith("```"):
            fenced = not fenced
            continue
        if fenced or line.startswith("    "):
            for f in re.findall(r"\bpython (?:-I )?([\w/]+\.py)", line):
                if not file_exists(f, files):
                    yield wrong("no file %s" % f)
            continue
        for target in LINK.findall(line):
            if re.match(r"\w+:", target):
                continue
            name, _, anchor = target.partition("#")
            to = (path.parent / name).resolve() if name else path
            if not to.exists():
                yield wrong("no file for the link %s" % target)
            elif anchor and to.suffix == ".md" and anchor not in anchors(to):
                yield wrong("no heading for the link %s" % target)
        for span in SPAN.findall(line):
            for f in FILE.findall(span):
                if "." in f and not file_exists(f, files):
                    yield wrong("no file %s" % f)
            for w in words_to_check(FILE.sub(" ", span)):
                if not known.has(w):
                    yield wrong("no name %s" % w)


def quoted(line, texts):
    w = plain(line)
    for i in range(len(w) - WORDS_IN_A_ROW + 1):
        if tuple(w[i:i + WORDS_IN_A_ROW]) in texts:
            yield "%s ... (word %d)" % (texts[tuple(w[i:i + WORDS_IN_A_ROW])], i + 1)
            return


def check_comments(texts):
    base = ROOT / "db/script"
    for f in [*base.glob("*.txt"), *(base / "names").glob("*.txt"), *(base / "labels").glob("*.txt")]:
        for n, line in enumerate(read(f).splitlines(), 1):
            for w in quoted(line, texts):
                yield "%s:%d: a text of the game: %s" % (f.relative_to(ROOT).as_posix(), n, w)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("files", nargs="*")
    a = ap.parse_args()
    pages = [Path(f).resolve() for f in a.files] or [ROOT / "README.md", ROOT / "CLAUDE.md", *sorted((ROOT / "docs").rglob("*.md"))]
    tracked_files = [f for f in tracked() if f]
    files = "\n".join(tracked_files + made_files())
    names = script_names()
    story, everything, texts = Names(names), Names(names | other_names(tracked_files)), game_texts()
    wrong = [w for p in pages for w in check_page(p, files, story, everything, texts)]
    if not a.files:
        wrong += check_comments(texts)
    for w in wrong:
        print(w)
    print("docscheck: %d pages, %s%s" % (len(pages), "%d wrong" % len(wrong) if wrong else "all names, files and links exist",
                                         "" if texts else "; no assets, texts not compared"))
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
