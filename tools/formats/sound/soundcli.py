"""Sound data of Secret of Evermore: extract to editable files, rebuild, verify.

    python tools/formats/sound/cli.py extract [--rom baserom.sfc] [--assets assets/sound]
    python tools/formats/sound/cli.py build   [--build-dir build/sound] [--assets assets/sound]
    python tools/formats/sound/cli.py verify  [--build-dir build/sound] [--rom baserom.sfc]
    python tools/formats/sound/cli.py stats   [--rom baserom.sfc]
    python tools/formats/sound/cli.py labels

extract  writes the asset tree (not tracked):
             program/boot, loader, driver/*.s   the programs of the sound CPU
             songs/song_NN.txt                  one song each: its effects and its tracks
             effects.txt, instruments.txt, envelopes.txt, echoes.txt, settings.txt
             samples/NN.wav, NN.blocks          one sample each
build    makes the binaries named in db/assets/sound.txt, under <build-dir>/assets/sound/. A missing or empty asset
         tree is extracted first; an existing one is never changed.
verify   extracts into <build-dir>/verify/, builds from that copy and compares each range with the ROM.
stats    counts what the ROM holds.
labels   rewrites db/assets/labels/sound/labels.txt from the ROM.

All tables, addresses and upload lists are calculated. What grows moves everything behind it; the unused bytes in
front of the objects are the room for it. What does not fit or cannot be encoded is an error.
"""
import argparse
import collections
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
sys.path.append(os.path.join(ROOT, "tools"))

import sounddriver as driver     # noqa: E402
import soundlayout as L          # noqa: E402
import soundmodel as M           # noqa: E402
import soundnames as names       # noqa: E402
import soundsamples as smp       # noqa: E402
import soundtexts as texts       # noqa: E402
import soundtrack as track       # noqa: E402
from soundmodel import SoundError # noqa: E402

MAX_TRACKS = 20


def write_text(path, lines):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines).strip("\n") + "\n")


# ---------------------------------------------------------------------------------- ROM -> files
def extract(rom, out):
    d = M.parse(rom)
    os.makedirs(os.path.join(out, "samples"), exist_ok=True)
    for n, (data, loop) in sorted(d.objects[M.SAMPLE].items()):
        try:
            smp.write_files(os.path.join(out, "samples", "%02d" % n), data, loop)
        except SoundError as e:
            raise SoundError("sample %d: %s" % (n, e)) from None
    title = names.songs()
    for n, tracks in sorted(d.songs.items()):
        lines = ["// song %d%s" % (n, ": " + title[n].replace("_", " ") if n in title else "")]
        lines.append("effects %s        // that pack 0 does not have" % " ".join(str(e) for e in d.song_effects[n]) if d.song_effects[n] else "effects")
        try:
            lines += track.write_song(tracks)
        except SoundError as e:
            raise SoundError("song %d: %s" % (n, e)) from None
        write_text(os.path.join(out, "songs", "song_%02d.txt" % n), lines)
    for name, kinds in texts.FILES.items():
        lines = []
        for kind in kinds:
            for n, b in sorted(d.objects[kind].items()):
                lines += texts.write(kind, n, b)
            lines.append("")
        write_text(os.path.join(out, name), lines)
    write_text(os.path.join(out, "settings.txt"), texts.write_settings(d))
    auto = driver.extract(rom, os.path.join(out, "program"))
    if auto:
        raise SoundError("the maps of the sound programs lack names for %s" % ", ".join(auto))
    return d


# ---------------------------------------------------------------------------------- files -> binaries
def read_tree(assets):
    d = M.Data()
    texts.read_settings(os.path.join(assets, "settings.txt"), "settings.txt", d)
    for name, kinds in texts.FILES.items():
        texts.read(os.path.join(assets, name), name, kinds, d.objects)
    folder = os.path.join(assets, "samples")
    for f in sorted(os.listdir(folder)):
        base, ext = os.path.splitext(f)
        if ext != ".wav":
            if not os.path.isfile(os.path.join(folder, base + ".wav")):
                raise SoundError("samples/%s has no WAV" % f)
            continue
        if not base.isdigit() or not 1 <= int(base) <= 254 or base != "%02d" % int(base):
            raise SoundError("samples/%s: want a number from 01 to 254" % f)
        data, loop, changed = smp.read_files(os.path.join(folder, base))
        if changed:
            print("sound: sample %s: %d of %d blocks are the nearest BRR can do" % (base, changed, len(data) // 9), file=sys.stderr)
        d.objects[M.SAMPLE][int(base)] = (data, loop)
    for n in range(L.SONGS):
        name = "song_%02d.txt" % n
        lines = texts.lines_of(os.path.join(assets, "songs", name), name)
        if not lines or lines[0][1].split()[0] != "effects":
            raise SoundError("%s: want `effects` first" % name)
        d.song_effects[n] = texts.effect_list(lines[0][1].split()[1:], "%s:%d" % (name, lines[0][0]))
        d.songs[n] = track.read_song(lines[1:], name)
        if not 1 <= len(d.songs[n]) <= MAX_TRACKS:
            raise SoundError("%s: %d tracks (1 to %d)" % (name, len(d.songs[n]), MAX_TRACKS))
    extra = [f for f in os.listdir(os.path.join(assets, "songs")) if f not in ["song_%02d.txt" % n for n in range(L.SONGS)]]
    if extra:
        raise SoundError("songs/%s: only the songs 00-%02d are read" % (extra[0], L.SONGS - 1))
    if sorted(d.objects[M.EFFECT]) != list(range(L.EFFECTS)):
        raise SoundError("effects.txt: want the effects 0-%d" % (L.EFFECTS - 1))
    return d


def build(assets):
    """-> ({name of the range: bytes}, what Data.build() says about the data)."""
    out = {}
    for name, (_addr, size) in L.ranges().items():
        if not name.startswith("data_"):
            out[name] = driver.build(os.path.join(assets, "program"), name)
            if len(out[name]) != size:
                raise SoundError("%s takes %d bytes, its place in the ROM has %d" % (name, len(out[name]), size))
    image, *rest = read_tree(assets).build()
    for name, _addr, size in L.data_ranges():
        out[name], image = image[:size], image[size:]
    return out, rest


def ensure_assets(rom_path, assets):
    if os.path.isdir(assets) and os.listdir(assets):
        return
    with open(rom_path, "rb") as f:
        extract(f.read(), assets)


def verify(rom, build_dir):
    tree = os.path.join(build_dir, "verify", "sound")
    if os.path.isdir(tree):
        shutil.rmtree(tree)
    extract(rom, tree)
    built, _rest = build(tree)
    ok, total = True, 0
    ranges = L.ranges()
    for name, (addr, size) in ranges.items():
        if built[name] != rom[L.offset(addr):L.offset(addr) + size]:
            print("DIFFERENT: %s at %02X:%04X" % (name, addr >> 16, addr & 0xFFFF))
            ok = False
        total += size
    print("sound: %d ranges, %d bytes: %s" % (len(ranges), total, "all equal to the ROM" if ok else "NOT equal"))
    return ok


# ---------------------------------------------------------------------------------- counts
def stats(rom):
    d = M.parse(rom)
    _image, pointers, _pos, info = d.build()
    size = collections.Counter()
    for k in range(8):
        for v in d.objects[k].values():
            size[k] += len(v[0] if k == M.SAMPLE else v)
    for k, name in enumerate(M.KINDS):
        nums = sorted(d.objects[k])
        print("%-16s %4d  numbers %d-%d  %7d bytes  table in sound memory $%04X" % (name, len(nums), nums[0], nums[-1], size[k], info["tables"][k]))
    tracks = [t for s in d.songs.values() for t in s]
    print("%-16s %4d  tracks %d (%d-%d for each song)  %7d bytes with the headers" % (
        "song", len(d.songs), len(tracks), min(map(len, d.songs.values())), max(map(len, d.songs.values())),
        sum(t.size() for t in tracks) + sum(1 + 2 * len(s) for s in d.songs.values())))
    blocks = [(p == 0) + sum(1 if m[0] == "track" else 2 for m in ms) for p, ms in enumerate(info["members"])]
    print("packs            %4d  upload blocks %d (pack 0: %d)  pointers in the data %d" % (L.PACKS, sum(blocks), blocks[0], len(pointers)))
    ends = info["ends"]
    print("sound memory: pack 0 ends at $%04X, the largest song pack (%d) at $%04X, limit $%04X" % (
        ends[0], max(range(1, L.PACKS), key=lambda p: ends[p]), max(ends), d.echo_page))
    print("effects in pack 0: %d; in packs of songs: %d" % (len(d.common), len({e for v in d.song_effects.values() for e in v})))
    print("free bytes in the ROM in front of the objects: %d" % info["room"])
    print("driver %d bytes, loader %d" % (L.DRIVER_LENGTH - 8, L.DRIVER - L.BOOT - 8))
    ops = collections.Counter()
    ends = collections.Counter()
    for t in tracks:
        last = None
        for _pos, op, _args in track.walk(t.raw):
            last = op
            name = "step of a bend" if op is None else "note from the last one" if op < 0x80 else "note" if op < 0xC0 else "rest" if op < 0xE0 \
                else "note, any number" if op == track.LONG_NOTE else "play" if op == track.PLAY \
                else "hold %d" % track.HOLDS[op] if op in track.HOLDS else track.COMMANDS[op][0]
            ops[name] += 1
        ends[last] += 1
    print("tracks that restart: %d; that end: %d" % (ends[0xF9], ends[0xF0]))
    print("songs in which every track restarts: %d" % sum(all(t.raw[-1] == 0xF9 for t in s) for s in d.songs.values()))
    for k, c in ops.most_common():
        print("  %-24s %6d" % (k, c))
    print("commands no song has: %s" % ", ".join(sorted({n for n, _f in track.COMMANDS.values()} - set(ops))))
    looped = [n for n, (_b, loop) in sorted(d.objects[M.SAMPLE].items()) if _b[-9] & 2]
    print("samples with a loop: %d, without: %d" % (len(looped), len(d.objects[M.SAMPLE]) - len(looped)))
    held = [n for n, b in sorted(d.objects[M.EFFECT].items()) if any(looping(d, b[1 + 8 * i]) for i in range(b[0]))]
    print("effects with a voice whose volume envelope loops: %s" % " ".join(map(str, held)))


def looping(d, n):
    b = d.objects[M.INSTRUMENT][n]
    return b[0] & 1 and d.objects[M.VOLUME_ENV][b[1]][1] < d.objects[M.VOLUME_ENV][b[1]][5]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["extract", "build", "verify", "stats", "labels"])
    ap.add_argument("--rom", default=os.path.join(ROOT, "baserom.sfc"))
    ap.add_argument("--assets", default=os.path.join(os.environ.get("EVERMORE_ASSETS") or os.path.join(ROOT, "assets"), "sound"))
    ap.add_argument("--build-dir", default=os.path.join(ROOT, "build", "sound"))
    args = ap.parse_args()
    try:
        if args.command == "build":
            ensure_assets(args.rom, args.assets)
            outdir = os.path.join(args.build_dir, "assets", "sound")
            os.makedirs(outdir, exist_ok=True)
            built, rest = build(args.assets)
            for name, data in built.items():
                with open(os.path.join(outdir, name + ".bin"), "wb") as f:
                    f.write(data)
            print("sound: %d bytes free" % rest[2]["room"])
            return
        with open(args.rom, "rb") as f:
            rom = f.read()
        if args.command == "extract":
            d = extract(rom, args.assets)
            print("extracted to %s: %d songs, %d effects, %d samples" % (args.assets, len(d.songs), len(d.objects[M.EFFECT]), len(d.objects[M.SAMPLE])))
        elif args.command == "stats":
            stats(rom)
        elif args.command == "labels":
            write_text(os.path.join(ROOT, "db", "assets", "labels", "sound", "labels.txt"), names.label_file(rom).split("\n"))
        elif not verify(rom, args.build_dir):
            sys.exit(1)
    except (SoundError, OSError, ValueError) as e:
        sys.exit("sound: %s" % e)

