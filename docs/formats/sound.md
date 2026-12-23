# Sound

The sound of the game is a program for the sound CPU (SPC700), 70 songs, 90 effects and 91 samples. All of it is extracted to
`assets/sound/` and built from there:

| Files | Contents |
|---|---|
| `songs/song_NN.txt` | a song: the effects it needs, its tracks |
| `effects.txt`, `instruments.txt`, `envelopes.txt`, `echoes.txt` | the objects that songs and effects share |
| `samples/NN.wav`, `NN.blocks` | a sample |
| `settings.txt` | effects that are always in memory, start of the echo buffer |
| `program/boot`, `program/loader`, `program/driver` | source of the programs of the sound CPU |

The tools are in `tools/formats/sound/`, the ranges in `db/assets/sound.txt`, the 65816 code in `db/modules/sound/`. What is said here was
read from the code of the driver and of the game; the numbers come from these commands:

    python tools/formats/sound/cli.py verify             extract, build, compare every range with the ROM
    python tools/formats/sound/cli.py stats              the counts of this document
    python tools/formats/sound/selftest.py errors        edits that must be refused
    python tools/formats/sound/where.py [--maps]         the songs in the scripts of the maps

- [In the ROM](#in-the-rom)
- [Main CPU](#main-cpu)
- [Commands of the main CPU](#commands-of-the-main-cpu)
- [The sound CPU](#the-sound-cpu)
- [Songs](#songs)
- [Effects, instruments, envelopes, echo](#effects-instruments-envelopes-echo)
- [Samples](#samples)
- [Where the songs play](#where-the-songs-play)
- [Editing](#editing)
- [Check of a longer song](#check-of-a-longer-song)

## In the ROM

| Address | Contents |
|---|---|
| C1:8000 | `Sound_BootBlocks`: 212 bytes for $0700, with the loader inside |
| C1:80DC | `Sound_DriverBlocks`: 6,112 bytes for $0700 |
| C1:98C4 | unused, $FF |
| C1:9900 | `Sound_LastPack` 70, `Sound_SongCount` 70, `Sound_EffectCount` 90: one byte each |
| C1:9903 | `Sound_PackTable`: 71 addresses of 3 bytes |
| C1:99D8 | `Sound_SongPacks`: the pack of each song, one byte. Song n has pack n + 1 |
| C1:9A1E | `Sound_EffectPacks`: the last pack that has the effect, 0 for pack 0. Only unused code reads it |
| C1:9A78 | 4 bytes nothing reads |
| C1:9B30 | `Sound_Directory`: 16 words for $1EE0, the addresses of the tables in sound memory |
| C1:9B50 | song table for $2EB8, then 2,940 free bytes ($57) |
| behind them | table entries by kind, then the objects: samples, envelopes, tracks... |
| CA:A7BE | the packs: `Sound_Pack00` to `Sound_Pack70` |
| CB:8EF2 | end |

`verify` prints the sum: 13 ranges, 331,446 bytes. From C1:9900 on the data is one stream through the upper halves of the banks: behind
xx:FFFF comes xx+1:8000, also in the middle of an object. The labels of all objects are in `db/assets/labels/sound/labels.txt`.

**Pack** (what is sent for a song): number of blocks (word), then 7 bytes for each block:

| Offset | Size | Contents |
|---|---|---|
| 0 | 2 | length |
| 2 | 3 | address in the ROM |
| 5 | 2 | address in sound memory |

A pack holds pointers only; an object that several songs need is in the ROM once. Pack 0 has what is always in memory: directory, song table,
62 effects and everything they use. The pack of a song brings its tracks, the effects that belong to it, and the instruments, envelopes and
samples of both, each with its entry in the table of its kind. 71 packs have 3,754 blocks; with the table of packs that makes 3,825 pointers, which the codec
reports to the build as pointer fields.

**Order of the data.** The codec calculates all addresses. The order of the objects is the order in which a walk through song or effect,
instrument, envelope and sample meets them for the first time, and in memory every pack puts its objects behind pack 0 in the same order. That these rules are
the original ones is proved by the result: all bytes are equal.

## Main CPU

All code is in CC:8000-CC:8658 and runs in bank $8C.

| Routine | What it does |
|---|---|
| `Sound_UploadLoader` CC:8000 | after a reset: the loader to the IPL ROM. It waits 3 seconds before it takes the driver |
| `Sound_StartDriver` CC:801F | the driver to the loader, then pack 0, then `SND_INIT` |
| `Sound_UploadPack` CC:805B | a pack: the list and its blocks, wherever they lie |
| `Sound_UploadBlocks` CC:810E | blocks that lie one behind the other: length, address, bytes; length 0 starts the program |
| `Sound_SendBlock` CC:819E | the bytes of one block |
| `Sound_WaitReady` CC:81D4, `Sound_SendCommand` CC:81FD | the command protocol. 43 places in used code call the second |
| `Sound_LoadPack` CC:8236 | a pack, unless it is there |
| `Sound_PlaySong` CC:828F, `Sound_PlayEffect` CC:82DC | by number |
| `Sound_StepFade` CC:8619 | one step of a fade, once in a frame |
| `Sound_LoadAndPlayEffect` CC:82E3, `Sound_FindPack` CC:8328, `Sound_PlaceOwner` CC:8589 | nothing calls them |

**Upload.** Both upload routines speak the protocol of the IPL ROM: $BBAA in ports 0 and 1, then for each block the address in ports 2 and 3, a number that is
not 0 in port 1 and a counter in port 0; each byte in port 1 with its counter in port 0, which the other side answers. The driver has no upload of its own
in use: for a new pack `SND_STOP_DRIVER` sends the sound CPU back to the IPL ROM, and the driver is started again at $0700. All its variables are then as after a reset.

**From a number to data.** `Sound_PlaySong` stops all voices, reads the pack of the song from `Sound_SongPacks`, loads it (`soundPack` 7E:0E4B is the one in
memory) and sends `SND_PLAY_SONG` with the number of the song; the driver finds the tracks through its song table. `Sound_PlayEffect` only sends the number.
28 of the 90 effects are in the packs of some songs only (the line `effects` of a song file). Nothing in the game checks that such an effect is in memory.

**Scripts** use numbers of their own, which are offsets of words:

| Table | Entries | Read by |
|---|---|---|
| `Sound_ScriptEffects` CC:8362 | 112, 10 of them $FFFF (none) | script command $30 (CC:D6A7), animations and actors (CF:B9EB, D0:893F, D0:8975, D1:9A01, D1:A1B0, D1:A3B6, D1:A56D, D1:C6D2; fixed entries CF:8ABB, CF:8CBD, CF:8E4B) |
| `Sound_ScriptSongs` CC:8442 | 73, 3 of them $FFFF | script command $33 (CC:D6D6) |
| `Sound_VolumeByDistance` CC:84D4 | 181 bytes | `Sound_PlaceOwner`; other code has its own way to do it (C0:C44B) |

**A new map** does not load sound by itself: the script that runs on entering the map plays its song with command $33, and that loads the pack. All maps but $15 have
such a command in that script. Command $33 sends `SND_STOP_OWNED`, switches the NMI off, sets tick length and pitch of songs back to normal and calls
`Sound_PlaySong`. Before that the old song fades: `musicFadeStep` 7E:009B is $F0 (script command, CC:DC74) or $F8 (CE:E1B5), and `Sound_StepFade` sends the volume in
each frame. At the end it stops all sound.

RAM: `musicVolume` 7E:009A, `soundTag` 7E:009F, `soundPack` 7E:0E4B, `songNumber` 7E:0E4D, `effectNumber` 7E:0E4F, `scriptEffectPitch` 7E:243B (pitch of the next
effect of a script, sent before it with `SND_NEXT_PITCH`). The others are in `db/modules/sound/ram.txt`.

## Commands of the main CPU

`Sound_SendCommand` writes the parameter (Y) to ports 0 and 1, then a number that is never 0 to port 2 and the command (A, even) to port 3. The driver puts the number into
port 2 as its answer and queues up to 16 commands; it carries out one in each turn of its main loop. $02, $0C, $0E, $1E and $22 are carried out at once.
"Owner" is a number from 0 to 127 that an effect can get, so that it can be addressed later; without one it has 0. The voices of a song have $80 + track.

| | Constant | Parameter |
|---|---|---|
| $02 | `SND_INIT` | none: starts to work |
| $04 | `SND_PLAY_EFFECT` | effect |
| $06 | `SND_PLAY_SONG` | song |
| $08 | `SND_PLAY_HELD` | effect, owner (bits 0-6): sounds until `SND_RELEASE` |
| $0A | `SND_RELEASE` | owner |
| $0C | `SND_READ_MEMORY` | address: the answer is 3 bytes of sound memory in ports 0, 1 and 3 |
| $0E | `SND_STOP_DRIVER` | none: back to the IPL ROM |
| $10 | `SND_FADE_OUT` | time between two steps in 20 ms, change of the main volume in each |
| $12 | `SND_FADE_IN` | the same |
| $14 | `SND_CANCEL_FADE` | none |
| $16 | `SND_MONO` | pan of all voices; 0: stereo |
| $18 | `SND_REPLACE_EFFECT` | effect that the next effect takes the place of |
| $1A | `SND_STOP_OWNED` | none: ends the song and all voices but those of owner $FF. No voice ever has that owner, so it ends everything |
| $1C | `SND_STOP` | effect, what: $80 everything, $FF as $1A, 0 this effect, else all effects |
| $1E, $22 | `SND_SET_ADDRESS`, `SND_RECEIVE` | address; then a transfer by the driver. The game does not use them |
| $24 | `SND_FADE_OUT_STOP` | as $10; at the end the song stops |
| $26 | `SND_PLAY_PANNED` | effect, pan |
| $28 | `SND_MUSIC_VOLUME` | volume of the songs, 0-255 |
| $2A | `SND_TICK_LENGTH` | 1/8 ms units of the timer of the songs; $A0 = 20 ms |
| $2C | `SND_SONG_PITCH` | word added to the pitch of all notes of the songs |
| $2E | `SND_EFFECT_VOLUME` | volume of the effects |
| $30, $32, $34, $3C | `SND_NEXT_PITCH`, `_OWNER`, `_VOLUME`, `_PAN` | for the next effect only |
| $36, $3E | `SND_OWNER_VOLUME`, `SND_OWNER_PAN` | owner, value |
| $38, $3A | `SND_PITCH_ARG`, `SND_OWNER_PITCH` | word; then the owner that gets it |
| $40 | `SND_ECHO` | echo setting instead of the one of the instruments |
| $42, $44 | `SND_MUTE_TRACK`, `SND_UNMUTE_TRACK` | track |
| $46 | `SND_MUTE_SONGS` | not 0: songs start with all tracks muted |

A pan is 0 (right) to 100 (left), 50 the middle. Pitches are counted in 1/20 half tones, 240 for an octave.

## The sound CPU

The source of the driver has names for everything; `tools/formats/sound/driver.map` holds them, together with the comments (196 labels, no automatic names).

| Sound memory | Contents |
|---|---|
| $0000-$010B | variables of the main loop, host commands, notes |
| $011B-$024D | voices; $0200 is the sample directory of the DSP, with one entry for each voice |
| $024E-$068C | tracks (20) and envelopes (32: volume, pitch, wave and pan of 8 voices) |
| $0700-$1EDF | driver |
| $1ED7 | sample 0, silence |
| $1EE0 | directory: 16 words, addresses of the tables below |
| $1F00 | samples: start and loop point, 4 bytes each |
| $2070 | effects, a word each |
| $2124 | instruments |
| $227E, $2282, $2304, $2346 | envelopes: wave, volume, pitch, pan |
| $2350 | echo settings |
| $2EB8 | songs: a word each |
| $3AC0-$678D | objects of pack 0 |
| $678E-$D3FF | objects of the song's pack; the largest is pack 59 with its end at $D3E6 |
| $D400-$FBFF | echo buffer |
| $FC04-$FF83 | variables: loops of the tracks (5 levels), values of the envelopes |

Timers 0 and 1 run at 20 ms (timer 1 is the clock of the songs and can be changed), timer 2 at 0.5 ms; with it volumes glide to their new value in single steps.
The main loop takes a host command, moves the envelopes, lets the tracks read on and writes the DSP. A note of a track looks for a voice: a free one, or the
one with the lowest priority below its own. Effects do the same, so an effect with a higher priority takes voices from the song.

## Songs

A song in memory is the number of its tracks and the address of each. 70 songs have 483 tracks, 1 to 8 each. 402 tracks end with `restart`, 81 with `end`; in 58 songs all
tracks start again.

    track 0:
        volume 127; instrument 67;
    t0_1:
        c4:12 d4:12 r24
    t0_2:
        play t0_1..t0_2 x3 transpose=40
        restart;

| Bytes | Text | Meaning |
|---|---|---|
| $00-$7F | `c4:3` | note 8 below to 7 above the last one (bits 3-6), 1-8 ticks (bits 0-2) |
| $80-$BF, n | `c4:12` | note $20-$5F, n ticks (0 = 256) |
| $C0-$DF | `r1`-`r32` | lets the note go and waits |
| $E0, word | `detune` | added to the value for the DSP pitch |
| $E1, $E2, $E3, $E4, n | `volume_env_rate`, `pan_`, `wave_`, `pitch_` | speed of the envelopes in 1/32, 0 = as they are |
| $E5, 3 bytes | `voice_search` | how a voice is looked for, the first one, the voices allowed |
| $E6 | `voice_own` | only the voice with the number of the track |
| $E7 | `reset` | all values of the track as at the start |
| $E9, n | `effect_voices` | voices that effects may take, one bit each |
| $EA | `release` | lets the note go |
| $EB ... | `bend` | moves the pitch while the note sounds: by 1-7 up or down with a wait of 0-15 ticks in one byte, or a signed byte. $00 is the end |
| $EC ... | `release_bend` | the same after letting the note go |
| $ED, n | `level` | the following notes get n / 256 of the volume |
| $EF, note, n | `c1:12` | any note |
| $F0 | `end` | the track is over |
| $F1, 2 bytes | `volume_scale` | volume * (second byte + first byte / 128) |
| $F2, n | `volume` | 0-127 |
| $F3, n | `priority` | in the search for a voice |
| $F4 | `slur` | the next note only changes the pitch |
| $F5, n | `instrument` | |
| $F6, from, to, count, word, 2 bytes, k, k bytes | `play A..B xN` | plays the part between two labels N times (0: for ever), with `transpose=`, a volume factor `volume=` as in $F1, and `instruments=`: numbers for its instrument commands in turn, `keep` leaves one as it is. Five levels |
| $F7, word | `transpose` | added to the pitch, 20 for a half tone |
| $F8, $FD, $FE, $FF | `h32`, `h64`, `h128`, `h256` | waits; the note goes on |
| $F9 | `restart` | the track starts again |
| $FA, n | `tempo` | of the song: 0 = a tick each 20 ms, else n / 256 of that |
| $FB, n | `pan` | signed, added to the pan of the instrument |
| $FC | `legato` | the next note gets instrument and pitch, but is not keyed |

$E8 does nothing, $EE has a second command byte, but its jump table is read with the wrong index; no song has either.
These commands are in the driver and in no song: `bend`, `legato`, `level`, `release`, `release_bend`, `reset`, `effect_voices`, `slur`, `transpose`, `voice_own`, `voice_search` and
the four speeds of the envelopes. The text takes them all.

A length above 256 is written as one number; the bytes are the note and as many $FF. The writer takes the shortest form; `c4:4!` keeps a longer one.

**Sounds of a place.** The driver has no separate format for them. They are of two kinds:

- songs with a few tracks that hold or repeat one sound and start again: 22, 45 and 53 (3 or 4 tracks, notes of 144 to 2,688 ticks, that is 3 to 54 seconds), 38 (4 tracks of
  three short notes), 63 and 69 (one sound again and again). They are not mixed with music: while they play there is no other song;
- effects from scripts and actors on top of the song. Song 39 has one track without a note: silence, whose pack only brings effects. Maps play it when only effects are to be heard.

## Effects, instruments, envelopes, echo

**Effect**: number of voices, then for each voice 8 bytes. It is no sequence: each voice plays one note.

| Offset | Size | Field |
|---|---|---|
| 0 | 1 | instrument |
| 1 | 1 | volume |
| 2 | 2 | time in units of 20 ms, then the sound is released |
| 4 | 2 | pitch |
| 6 | 1 | priority |
| 7 | 1 | voices it may take, one bit each |

**Instrument**, 6 bytes. The bits of the first byte say whether the others are values or numbers of envelopes:

| Offset | Without the bit | With it |
|---|---|---|
| 0 | flags | |
| 1 | volume | bit 0: volume envelope |
| 2 | sample | bit 1: wave envelope (its values are samples) |
| 3 | 0 | bit 2: pitch envelope |
| 4 | pan | bit 3: pan envelope |
| 5 | 0 | bit 4: echo setting |

Bit 5: pitch modulation by the voice before; bit 6: the pitch goes to the DSP as it is; bit 7: the note ends with its sample.

**Envelope**: 8 bytes, then the values (words for pitch, bytes for the others).

| Offset | Field |
|---|---|
| 0, 1 | first and last value of the loop, $FF: none. A last value behind the end of the list never loops |
| 2 | length of the release: so many steps before the end of an effect the loop is left; $FF: none |
| 3 | steps of 20 ms for each value |
| 4 | 1: the values between are calculated |
| 5 | number of values |
| 6 | bytes for each value; the driver does not read it |
| 7 | 1: the direction changes (pan: every second note is mirrored) |

In a pitch envelope 1200 is the middle.

**Echo setting**, 12 bytes: delay (16 ms units), volume left and right, feedback, 8 filter values, as the DSP takes them.

Counts: 173 instruments, 65 volume, 33 pitch, 5 pan and 2 wave envelopes, 2 echo settings. Effects whose volume envelope loops: 56, 57, 65, 87, 89.

## Samples

91 samples, 229,098 bytes; 35 have a loop. In the ROM a sample starts with 3 bytes: tuning (signed word, added to the pitch) and flags, then come its BRR blocks.

| Flag | Meaning |
|---|---|
| bit 7 | noise instead of the sample; bits 0-4 are its clock |
| bit 6 | keyed again when it follows another sample inside a note |
| bit 5 | not keyed again when a new note has the same sample |

The WAV has the values the DSP decodes, at 32,000 Hz (pitch $1000). `NN.blocks` keeps what a WAV cannot hold: tuning, flags, loop, shift and filter of each block. A changed WAV is
encoded with the nearest values, and the build says how many blocks are not exact.

## Where the songs play

`python tools/formats/sound/where.py` lists for each song the maps whose scripts play it. Songs 12, 21, 23 and 38 are in no script of a map, but in the
code. A name (`tools/formats/sound/songs.txt`) has only a song that was seen or read at one place:

| Song | Name | Seen |
|---|---|---|
| 0 | Intro | first song after power-on (`inputs/power_on.inp`, frame 480); only map $61 plays it |
| 21 | Start_Menu | C0:8C0D and C0:8C51; the run enters the name with it (frame 902) |
| 23 | Defeat | CE:E124, which runs when 7E:143C is set: D0:8554 sets it when the boy falls |
| 24 | Raptors_Fight | fight in the jungle after the landing; only map $5C plays it |
| 25 | Fight_Won | when both guards of the first fight have fallen |
| 38 | Flight | C0:BDE1; the ship over the land |
| 39 | Silence | see above |
| 44 | Guards_Fight | the first fight, two guards; also fights of other maps |
| 60 | Thing_Found | when the bazooka is received |

Song 12 belongs to the same view as song 38 (C0:BD7C, C0:BDA3), with 1 or 5 in 7E:0E70.

    python tools/formats/sound/portlog.py ROM INPUTS.inp [--notes [VOICE]] [--count]

prints every command of a run with its caller, and with `--notes` every key-on of the DSP.

## Editing

    python tools/build.py --build-dir build/sound-mod --mod --assets DIR

All tables, packs and pointers are made new. Limits, all of them errors that say by how much:

- the ROM has 2,940 free bytes for the stream (C1:9900-CB:8EF2);
- the largest pack may end at the echo buffer, $D400: a new sample in pack 0 has 26 bytes of room, one in the pack of a short song thousands. A higher `echo_buffer` in
  `settings.txt` gives more, if the echo settings have a shorter delay;
- songs 0-69, effects 0-89, 20 tracks for each song, 8 of which can sound at once;
- a source of the driver may change, not grow.

Pointers inside the data go with it when other code or data moves; the codec's hooks (`tools/formats/sound/hooks.py`) name them for the build.

## Check of a longer song

`python tools/formats/sound/editproof.py` does all of this and compares the notes. Step by step:

    python tools/formats/sound/selftest.py longer build/sound/modtree
    python tools/build.py --build-dir build/sound-mod --mod --assets build/sound/modtree
    python tools/formats/sound/portlog.py baserom.sfc inputs/power_on.inp --notes 0
    python tools/formats/sound/portlog.py build/sound-mod/evermore.sfc inputs/power_on.inp --notes 0

Song 21 gets a phrase of eight notes, 128 times, in front of its track 0. All tracks and packs behind it move. In the original voice 0 is keyed at frame 906 with pitch $100C (g4) and
then 229 frames later; in the changed ROM from frame 908 on every 6 to 8 frames, with the pitches $156B, $1AFC, $2018, $2AD7, $2018, $1AFC, $156B, $100C: c5 e5 g5 c6 g5 e5 c5 g4.
The song starts two frames later, because the longer pack takes longer to send.
