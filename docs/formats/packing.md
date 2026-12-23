# Packing

Five formats. No scripts and no sound are packed with them; texts have their own (last section).

```
python tools/formats/packing.py verify        # packs every block again and compares; the table below
python tools/formats/packing.py list cells    # address and sizes of each block of a kind
```

| kind | blocks | stored | unpacked | format |
|---|---|---|---|---|
| tileBlocks | 127 | 25,168 | 35,006 | block, type 3 or 0 |
| cells | 127 | 173,013 | 781,168 | block, type 7 |
| blocks | 127 | 255,922 | 451,218 | block, type 3 or 0 |
| splash | 3 | 8,011 | 17,408 | block, type 3 |
| perspective | 1 | 8,154 | 33,280 | block, type 3 |
| worldMap | 3 | 13,275 | 33,280 | block, type 3 or 0 |
| tiles | 6688 | 609,800 | 856,064 | four background tiles |
| picture16 | 4854 | 502,986 | 621,312 | sprite picture, 128 bytes |
| picture8 | 6264 | 142,818 | 200,448 | sprite picture, 32 bytes |
| all | 18,194 | 1,739,147 | 3,029,184 | |

**All 18,194 blocks come out byte for byte from the packers in the tool.** They follow the rules below; no choice is stored, with one
exception: the colours of the world map lie there as they are although type 3 would be shorter (`WORLD_COLORS`).

## Blocks with a header

`Data_Unpack` (CC:988D) unpacks from [packedPtr] to [unpackPtr].

| Bytes | Meaning |
|---|---|
| 1 | type |
| 2 | size of the unpacked data. Only type 0 reads it here; the map loader uses it for all of them |
| .. | data |

| Type | Meaning |
|---|---|
| 0 | the data as they are |
| 1, 2 | the machine stops (`stp`): not used |
| 3 | LZSS |
| 4 | nothing is done: not used |
| 7 | cells of a map |

The packer took type 3 when the block with its header came out shorter than the bare data, else type 0. In a map each block has a word with its
length in front (the header counts).

### Type 3

A stream of bits, from the highest of each byte on. The unpacked bytes also go into a ring of 4096 bytes (7F:A000-AFFF).

| Bits | Meaning |
|---|---|
| `1` + 8 | a byte |
| `0` + 12 + 4 | copy n + 2 bytes (2 to 17) from place p of the ring. Places count from 1 (7F:A000); a copy may overlap its own output and run over the end of the ring |
| `0` + 12 zeros | end; the rest of the last byte is 0 |

The first byte goes to place 1. So place 4096 would have the number 0, which is the end mark: no copy starts there.

The packer is the LZSS program of a well-known textbook ([sources.md](../sources.md)):

- It is greedy, with 17 bytes in view, and takes copies from 2 bytes on.
- The strings that start in the ring hang in a binary tree without balance, ordered by their bytes. A new string goes down from the root; the longest match met
  **on this way** counts, of equal ones the last. A match of the full 17 bytes takes the place of the old one in the tree.
- A string leaves the tree when its first byte is overwritten, 17 places in front of the reader.
- Node 0 stands for "none" but is also place 0 of the ring. When the ring has gone round, the program takes "none" out of the tree like any other node. Two maps (22 and 45) come
  out right only if this is done too.

### Type 7: the cells of a map

The unpacked data are words: the address of the definition of each cell's block (`MapBlock`) in 7F. The stream holds block numbers, row after row.
It needs three values from outside: columns of the map, number of blocks, and the first *new* number (first byte of `blockPatches`, see
[scene.md](../scene.md#one-map)).

For each block the coder remembers the last two different blocks that stood **below** it and the last two that stood **right** of it (at first the block itself, twice).

| Bits | Cell |
|---|---|
| `1` | what stood last below the block above |
| `000` | what stood last right of the block at the left |
| `00100` | what stood there before, below |
| `00101` | what stood there before, right |
| `0011` | the next new number |
| `01` + number | any block already used, in as many bits as the largest number so far needs |

The first row has block 0 above it, the first cell has block 0 at its left; the first row changes only the memory for "right".

The packer: a new number has `0011`; else the first line of the table that fits.
So new blocks have to appear in the order of their numbers. An editor must number them again; numbers below the first new one may stand anywhere.

## Four background tiles

`Tiles_Unpack` (CC:C88C) writes 64 words straight into VRAM: the 32 words of two tiles, and the 32 of the two below them $100 words further on. The addresses stand in
the table at EE:0000. The first byte tells the two forms apart.

**Bit 7 clear: plain.**

| Bytes | Meaning |
|---|---|
| 1 | bits 0-5: number of words - 1; bit 6: a run comes first |
| 1 | only with bit 6: length of the run (at most 32); bit 7 set: the word to repeat follows, clear: zeros |
| 2 n | the words; the last one fills what is left of the 64 |

**Bit 7 set: coded.** Bits 0-6: distance from here to the second stream. The first stream, right behind this byte, holds commands of 4 bits, high half first. The second stream
holds control bytes and data, mixed: a control byte stands where its first bit is asked for. A control bit 0 means a word from the second stream, 1 a command:

| Command | Word |
|---|---|
| 0, 1, 2, 3 | $0000, $00FF, $FF00, $FFFF |
| 4, 5 | low byte b, high byte $00 or $FF |
| 6, 7 | high byte b, low byte $00 or $FF |
| 8 | b in both halves |
| 9, A, B | the last word 1, 2 or 3 times more |
| C n | the last word n + 4 times more (4 to 19) |
| D | new high byte b, low byte as before |
| E | new low byte b, high byte as before |
| F | low byte b, high byte its inverse |

b comes from the second stream. The last word is $0000 at the start. A repetition ends at the half of the block, because the VRAM address changes there.

The packer: a repetition as long as possible (at most 19), else the first of 0-8, F, D, E that fits, else the word. Of the two forms it takes the shorter one, of equal ones
the plain one. The run in front of the plain form counts from two words on, and up to 32.

**Blocks of a tile animation are always stored plain with all 64 words** (byte $3F), because the game copies them from the ROM by DMA. Which ones these are
follows from the maps (`animated_blocks` in the tool).

## Sprite pictures

`Sprite_LoadBigPicture` (C0:96FE) and `Sprite_LoadSmallPicture` (C0:A4B5) unpack a picture into the queue for VRAM. Tables:

| Table | Entries | Picture | Bank of the data |
|---|---|---|---|
| EC:0000 | 4854 | 16 x 16, 128 bytes | $D9 + b |
| D8:0000 | 6265, number 6085 is empty | 8 x 8, 32 bytes | $D1 + b |

An entry has 3 bytes: address, then bit 7 = packed, bits 0-6 = b. Packed: for each 8 words one byte with a bit for each word, lowest first; 1 = the word is 0, else it
follows. The packer packed a picture when it became shorter.

## Texts

The texts of the scripts (table D1:D000, bit 23 of an entry = packed) use dictionaries: `Text_Unpack` (CC:CD84).

| Byte | Meaning |
|---|---|
| $00-$3F | a letter from D1:F3AE |
| $40-$7F | that many bytes - $40 follow as they are |
| $80-$BF | a pair of letters from D1:F32E |
| $C0 n | word n of the long list: offset table D1:F46C, words from D1:F7D5 |
| $C1-$FF | a word of the short list: offset table D1:F3EC, words from D1:F66C |

A letter, pair or run with the byte 0 ends the text.
