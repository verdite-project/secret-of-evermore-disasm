"""The sound data as a set of numbered objects, and the image of the ROM made of them.

Kinds of objects, in the order of their tables: samples, effects, instruments, four kinds of envelopes, echo
settings, songs. An object names others by number. The ROM holds each object once, behind the one that names it
first (walk()). A pack is a list of upload blocks: for each object the entry of its table and the object itself.
A pack holds what its song and its effects need and pack 0 does not have.
"""
import soundlayout as L


class SoundError(Exception):
    pass


SAMPLE, EFFECT, INSTRUMENT, WAVE_ENV, VOLUME_ENV, PITCH_ENV, PAN_ENV, ECHO = range(8)
KINDS = ("sample", "effect", "instrument", "wave_envelope", "volume_envelope", "pitch_envelope", "pan_envelope", "echo")
# word of the directory that holds the start of the table (the sample table has a fixed place)
DIRECTORY_SLOT = {INSTRUMENT: 1, VOLUME_ENV: 2, PITCH_ENV: 3, PAN_ENV: 4, WAVE_ENV: 5, ECHO: 6, EFFECT: 7}
SONG_SLOT = 13
INSTRUMENT_ENVELOPES = ((1, 1, VOLUME_ENV), (2, 2, WAVE_ENV), (3, 4, PITCH_ENV), (4, 8, PAN_ENV), (5, 16, ECHO))   # byte, flag, kind


def le16(v):
    return bytes((v & 0xFF, v >> 8 & 0xFF))


def le24(v):
    return le16(v & 0xFFFF) + bytes((v >> 16,))


def word(b, at):
    return b[at] | b[at + 1] << 8


class Data:
    """objects[kind][number] = bytes. A sample is (bytes with its 3-byte head, loop offset). A song is a list of
    track.Track (bytes that depend on where they lie)."""

    def __init__(self):
        self.objects = {k: {} for k in range(8)}
        self.songs = {}             # number -> [Track]
        self.song_effects = {}      # number -> [effect numbers]
        self.common = []            # effects of pack 0
        self.echo_page = 0          # low byte: never read; high byte: first page of the echo buffer
        self.skip = 0               # ticks to run ahead when a song starts
        self.unused = {}            # words of the directory that no code reads
        self.tail = b""             # bytes behind the effect table

    # ---------------------------------------------------------------- what names what
    def uses(self, kind, n):
        """Objects that an object names, in the order in which the ROM has them."""
        if kind == EFFECT:
            b = self.get(kind, n)
            return [(INSTRUMENT, b[1 + 8 * i]) for i in range(b[0])]
        if kind == INSTRUMENT:
            b, out = self.get(kind, n), []
            for at, flag, k in INSTRUMENT_ENVELOPES:
                if b[0] & flag:
                    out.append((k, b[at]))
                elif k == WAVE_ENV:
                    out.append((SAMPLE, b[at]))
            return out
        if kind == WAVE_ENV:
            return [(SAMPLE, v) for v in self.get(kind, n)[8:]]
        return []

    def get(self, kind, n):
        try:
            return self.objects[kind][n]
        except KeyError:
            raise SoundError("%s %d is used, but not defined" % (KINDS[kind], n)) from None

    def walk(self, roots, seen, place):
        """Depth first from the roots; place(kind, number) for each object met for the first time. Kind "song" and
        "track" stand for the parts of a song."""
        def visit(kind, n):
            if (kind, n) in seen:
                return
            seen.add((kind, n))
            place(kind, n)
            if kind == "song":
                for i in range(len(self.songs[n])):
                    visit("track", (n, i))
            elif kind == "track":
                for v in self.songs[n[0]][n[1]].instruments():
                    visit(INSTRUMENT, v)
            else:
                for k, v in self.uses(kind, n):
                    visit(k, v)
        for k, n in roots:
            visit(k, n)

    def roots(self, pack):
        if pack == 0:
            return [(EFFECT, n) for n in self.common]
        return [("song", pack - 1)] + [(EFFECT, n) for n in self.song_effects[pack - 1]]

    # ---------------------------------------------------------------- the image
    def tables(self):
        """Start of each table in sound memory; they lie one behind the other."""
        out, at = {SAMPLE: L.SAMPLE_TABLE}, L.SAMPLE_TABLE + 4 * (max(self.objects[SAMPLE], default=0) + 1)
        for k in range(1, 8):
            out[k] = at
            at += 2 * (max(self.objects[k], default=-1) + 1)
        if at > L.ARAM_SONGS:
            raise SoundError("the tables in sound memory end at $%04X, more than $%04X" % (at, L.ARAM_SONGS))
        return out

    def directory(self, tables):
        words = [0] * 16
        words[0], words[14] = self.echo_page, self.skip
        for k, slot in DIRECTORY_SLOT.items():
            words[slot] = tables[k]
        words[SONG_SLOT] = L.ARAM_SONGS
        for slot, v in self.unused.items():
            words[slot] = v
        return b"".join(le16(w) for w in words)

    def build(self):
        """-> (bytes from L.DATA to L.DATA_END, [(position, target position)] of the pointers, {object: position},
        summary)."""
        for n in range(L.SONGS):
            if n not in self.songs:
                raise SoundError("song %d is missing" % n)
        tables = self.tables()
        order, seen = [], set()
        for p in range(L.PACKS):
            self.walk(self.roots(p), seen, lambda k, n: order.append((k, n)))
        lost = [(k, n) for k in range(8) for n in self.objects[k] if (k, n) not in seen]
        if lost:
            raise SoundError("no song and no effect uses %s" % ", ".join("%s %d" % (KINDS[k], n) for k, n in lost[:8]))

        members, base, common, layouts, sizes = [], L.ARAM_OBJECTS, set(), [], []
        for p in range(L.PACKS):
            met, own = [], set()
            self.walk(self.roots(p), own, lambda k, n: met.append((k, n)))
            if p == 0:
                common = own
            else:
                met = [m for m in met if m not in common]
            rank = {k: k for k in range(8)}
            rank.update(song=8, track=9)
            met.sort(key=lambda m: rank[m[0]])             # stable: inside a kind as they were met
            at, place = base, {}
            for m in met:
                place[m] = at
                at += self.size(m)
            limit = (self.echo_page >> 8) << 8 or 0x10000
            if at > limit:
                raise SoundError("pack %d fills sound memory up to $%04X; the echo buffer starts at $%04X" % (p, at, limit))
            if p == 0:
                base = at
            members.append(met)
            layouts.append(place)
            sizes.append(at)

        # entries of the tables, by kind, then by pack
        blobs, position = [], {}
        head = 3 + 3 * L.PACKS + L.SONGS + L.EFFECTS
        at = L.linear(L.STREAM)
        if head + len(self.tail) > at:
            raise SoundError("the tables at the start of the sound data are too long")

        def put(key, data):
            nonlocal at
            position[key] = at
            blobs.append(data)
            at += len(data)
        put("directory", self.directory(tables))
        for p in range(1, L.PACKS):
            put(("entry", p, "song", p - 1), le16(layouts[p]["song", p - 1]))
        gap_at, blobs_before = at, blobs
        blobs = []
        at = 0
        put(("entry", 0, SAMPLE, 0), 2 * le16(L.SILENCE))
        for k in range(8):
            for p in range(L.PACKS):
                for m in members[p]:
                    if m[0] == k:
                        a = layouts[p][m]
                        if k == SAMPLE:
                            put(("entry", p) + m, le16(a + 3) + le16(a + 3 + self.get(*m)[1]))
                        else:
                            put(("entry", p) + m, le16(a))
        home = {}                                              # the pack whose layout a song's bytes are made for
        for p in range(1, L.PACKS):
            home[p - 1] = layouts[p]
        for m in order:
            put(m, self.data(m, home))
        lists_at = {}
        for p in range(L.PACKS):
            lists_at[p] = at
            count = (p == 0) + sum(1 if m[0] == "track" else 2 for m in members[p])
            put(("pack", p), bytes(2 + 7 * count))
        room = L.linear(L.DATA_END - 1) + 1 - gap_at - at
        if room < 0:
            raise SoundError("the sound data is %d bytes too long for its place in the ROM" % -room)
        shift = gap_at + room
        fixed = {"directory"} | {("entry", p, "song", p - 1) for p in range(1, L.PACKS)}
        position = {k: v if k in fixed else v + shift for k, v in position.items()}
        body = bytearray(b"".join(blobs_before) + bytes([L.FILL]) * room + b"".join(blobs))

        pointers, start = [], L.linear(L.STREAM)

        def source(pos, key):
            target = position[key]
            body[pos - start:pos - start + 3] = le24(L.stored(L.address(target)))
            pointers.append((pos, target))
        for p in range(L.PACKS):
            pos = position["pack", p]
            blocks = [(L.DIRECTORY, "directory", 32)] if p == 0 else []
            for m in members[p]:
                if m[0] == SAMPLE:
                    blocks.append((L.SAMPLE_TABLE + 4 * m[1], ("entry", p) + m, 4))
                elif m[0] == "song":
                    blocks.append((L.ARAM_SONGS + 2 * m[1], ("entry", p) + m, 2))
                elif m[0] != "track":
                    blocks.append((tables[m[0]] + 2 * m[1], ("entry", p) + m, 2))
                blocks.append((layouts[p][m], m, self.size(m)))
            body[pos - start:pos - start + 2] = le16(len(blocks))
            pos += 2
            for dest, key, size in blocks:
                body[pos - start:pos - start + 7] = le16(size) + bytes(3) + le16(dest)
                source(pos + 2, key)
                pos += 7

        front = bytearray((L.PACKS - 1, L.SONGS, L.EFFECTS))
        for p in range(L.PACKS):
            pointers.append((len(front), position["pack", p]))
            front += le24(L.stored(L.address(position["pack", p])))
        front += bytes(range(1, L.SONGS + 1))
        front += bytes(max((p for p in range(L.PACKS) if (EFFECT, e) in members[p]), default=0) for e in range(L.EFFECTS))
        front += self.tail
        front += bytes(start - len(front))
        return bytes(front + body), sorted(pointers), position, {"room": room, "ends": sizes, "members": members, "layouts": layouts, "tables": tables}

    def size(self, m):
        kind, n = m
        if kind == "song":
            return 1 + 2 * len(self.songs[n])
        if kind == "track":
            return self.songs[n[0]][n[1]].size()
        if kind == SAMPLE:
            return len(self.get(kind, n)[0])
        return len(self.get(kind, n))

    def data(self, m, home):
        kind, n = m
        if kind == "song":
            tracks = self.songs[n]
            return bytes([len(tracks)]) + b"".join(le16(home[n]["track", (n, i)]) for i in range(len(tracks)))
        if kind == "track":
            starts = [home[n[0]]["track", (n[0], i)] for i in range(len(self.songs[n[0]]))]
            return self.songs[n[0]][n[1]].bytes(self.songs[n[0]], starts)
        if kind == SAMPLE:
            return self.get(kind, n)[0]
        return self.get(kind, n)


# ---------------------------------------------------------------------------------- ROM -> objects
def parse(rom):
    import soundtrack as track
    data = L.read_data(rom)
    if tuple(data[:3]) != (L.PACKS - 1, L.SONGS, L.EFFECTS):
        raise SoundError("other counts than expected")
    d, tables = Data(), None

    def at(addr):
        return L.linear(addr & 0x3FFFFF | 0xC00000)
    for p in range(L.PACKS):
        t = 3 + 3 * p
        pos = at(data[t] | data[t + 1] << 8 | data[t + 2] << 16)
        blocks = []
        for i in range(word(data, pos)):
            r = data[pos + 2 + 7 * i:pos + 9 + 7 * i]
            src = at(r[2] | r[3] << 8 | r[4] << 16)
            blocks.append((word(r, 5), data[src:src + word(r, 0)]))
        if p == 0:
            _dest, b = blocks.pop(0)
            words = [word(b, 2 * i) for i in range(16)]
            tables = {k: words[s] for k, s in DIRECTORY_SLOT.items()}
            tables[SAMPLE] = L.SAMPLE_TABLE
            d.echo_page, d.skip = words[0], words[14]
            known = set(DIRECTORY_SLOT.values()) | {0, 14, SONG_SLOT}
            d.unused = {i: w for i, w in enumerate(words) if i not in known and w}
        effects, i, song, tracks = [], 0, None, []
        while i < len(blocks):
            dest, b = blocks[i]
            if dest >= L.ARAM_OBJECTS:
                tracks.append((dest, b))
                i += 1
                continue
            where, obj = blocks[i + 1]
            i += 2
            if dest >= L.ARAM_SONGS:
                song = (dest - L.ARAM_SONGS) // 2
                continue
            kind = max((k for k in tables if tables[k] <= dest), key=lambda k: tables[k])
            n = (dest - tables[kind]) // (4 if kind == SAMPLE else 2)
            if kind == SAMPLE:
                obj = (obj, word(b, 2) - word(b, 0))
            if d.objects[kind].setdefault(n, obj) != obj:
                raise SoundError("%s %d: two versions" % (KINDS[kind], n))
            if kind == EFFECT:
                effects.append(n)
        if p == 0:
            d.common = effects
        else:
            d.songs[song] = track.parse_song(tracks)
            d.song_effects[song] = effects
    t = 3 + 3 * L.PACKS + L.SONGS + L.EFFECTS
    d.tail = data[t:L.linear(L.STREAM)].rstrip(b"\0")
    return d
