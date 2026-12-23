# Maps and their data

A map is one record in the banks DC-ED plus the pictures of its tiles, its colours and a script that puts the persons and things on it. The map loader is
`Map_Load`; it runs with the screen off. How the map then moves and changes its look: [world.md](world.md).

- [Tables](#tables)
- [One map](#one-map)
- [In memory](#in-memory)
- [Attributes of a block](#attributes-of-a-block)
- [Loading and changing](#loading-and-changing)

## Tables

The columns give what an editor needs: every table with its length and the layout of one entry.

| Address | Entries | Entry | What |
|---|---|---|---|
| DF:FDE7 | 127 | 4: address (24 bits), 0 | the maps; index mapNumber. Ends at DF:FFE3 |
| EE:0000 | 6688 | 3: address (24 bits, banks $80-$AF or $C0-$EF) | background tiles, four 8 x 8 tiles each ([packing.md](formats/packing.md#four-background-tiles)). Ends at EE:4E60, where the first data lie |
| DC:C322 | 365 | 32: 16 colours | background palettes. Ends at DC:F0C2 |
| EC:0000 | 4854 | 3: address, bank and flag | sprite pictures 16 x 16 ([packing.md](formats/packing.md#sprite-pictures)). Ends at EC:38E2 |
| D8:0000 | 6265 | 3: the same | sprite pictures 8 x 8. Ends at D8:496B |
| D0:A7EB | | 32: 2 bytes not read, then the colours 1-15 | sprite palettes; code and kind records give the address in bank $90 |
| CE:B55A | 143 | 2: address in bank $8E | kinds of persons, enemies and things; index = number of the kind * 2 in the scripts. The first two are the copies of the players' records in RAM, the last is empty |
| CE:B678 | 142 | $4A: ObjectKind ([engine.md](engine.md#kinds)) | the kinds; boy and dog first. Ends at CE:DF84, no gaps |
| D2:8019 | 127 | 5: a word, script (3 bytes) | the script that runs when a map is entered; index mapNumber. The word is 0 to 4 (1 for 82 maps, 0 for 29, 2 for 11, 3 for 2, 4 for 3); nothing reads it, and it goes with nothing in the record of the map |
| D2:8000 | | 3: script | the other scripts: the trigger records hold offsets into this table, to which the word at D2:8000 is added (`Task_Start`) |

A script address in these two tables is packed: bits 0-14 address without bit 15, the bits from 15 on the bank - $92 (CC:CF18).

Descriptors of animations have 4 bytes in bank C4: address of the animation script (24 bits) and a flag byte. The scripts name the sprite frames in the banks CA-D3.
Both layouts: [engine.md](engine.md#pictures).

`python tools/formats/packing.py list tileBlocks` prints the address of the first packed part of each map, `read_map` in that file takes a record apart.
Every part ends where the next one starts, and the last part of a map (the stamps, taken over all moving parts) where the next map starts.

## One map

Numbers are little endian. All parts follow one another without gaps.

| Offset | Bytes | Cell | Meaning |
|---|---|---|---|
| +0, +1 | 2 | 7E:0F86, 7E:0F88 | x and y that are added to a position (in blocks) before it is compared with a trigger: the map is a part of a larger one, and the triggers are written in its coordinates |
| +2, +3 | 2 | mapColumns, mapRows | size in blocks of 16 pixels |
| +4 to +7 | 4 | 7E:0F80-0F83 | values of the PPU registers TM, TS, CGADSUB, CGWSEL |
| +8 | 1 | 7E:241F | how the layers scroll: 0 together with the camera, 1 BG1 moves against the player and dissolves in mosaic, 2 BG1 and 3 BG2 at a speed of its own (`scrollFactorX`, `scrollFactorY` / 16), 4 and 5 in stripes by IRQ ([world.md](world.md#layers-that-move-by-themselves)). Tables `ScrollStarts` and `ScrollSteps` |
| +9 | 2 | 7E:0F84 | flags, 0 in all maps. Bit 14 would hold the camera above the line in 7E:0617 |
| +$B | 2 | | not read, always 0 |
| | 2 + n | 7E:1064, length 7E:1062 | **step triggers**, 6 bytes each |
| | 2 + n | 7E:1069, length 7E:1067 | **action triggers** (a button in front of them), 6 bytes each |
| | 1 + 2 n | 7E:0F9C | numbers of palettes at DC:C322. The first seven go to the background palettes 1-7; more are for exchanging them, `mapPaletteSet` tells where to start |
| | 1 + 3 n | 7E:0F9E | **colour cycles**: palette (bits 4-6) and first colour (bits 0-3); number of colours; frames for a step, below 0 = the other way round |
| | 2 + n | 7E:0FA0 | **tileBlocks**, packed: words, each the difference to the number before; the sums are numbers in the table EE:0000. They go to VRAM $2000 one after the other |
| | 1 | 7E:106C | number of animated tile blocks. They stand behind the fixed ones in VRAM |
| | 2 + n | 7E:00A7 | **animated tiles**: for each 4 bytes: group, number of pictures, offset of its list from here. A list entry has 3 bytes: frames, number in the table EE:0000 |
| | 1 + 2 n | 7E:0FA2, number 7E:0FAE | **moving parts** (doors, chests, bridges): offset of each from the last part of the record |
| | 2 + n | 7E:0FA4 | **cells**, packed as type 7. The size word of the block is also mapBlocks, the place of the block definitions behind the cells |
| | 2 + n | 7E:0FC6 | **blocks that can be cut**: see below |
| | 2 + n | 7E:0FA6 | **blocks**, packed: all words for BG1, then all for BG2, then all attributes. Number of blocks = size / 6 |
| | .. | 7E:00AA | states of the moving parts |

**Trigger**, 6 bytes: least y, least x, end y, end x (both exclusive) in blocks, then the offset of the script in the table D2:8000. The step triggers are tried when
the player's position changes; the last one is noted in 7E:2429 so that it runs once. The player's position and level go to 7E:2421-2427, where the script finds them.
The 127 maps have 1205 step triggers and 1065 action triggers. There is no list of exits: an exit is a step trigger whose script loads another map.

**Moving part**: the byte 0 of its data is the number of its last state n (state 0 is what the cells show), then n records of 5 bytes that lead from a state to the next:

| Bytes | Meaning |
|---|---|
| 1 | frames to wait |
| 2 | x, y in blocks |
| 2 | offset of a stamp from the last part of the record |

A stamp has width and height, then for each cell, row by row, one bit (from a control byte, lowest bit first, that stands where its first bit is needed);
1 = a word follows that is XORed with the address in the cell. So the same stamp leads forth and back. A script gives the part a new
state (`MapObject_SetGoal`); while the map is hidden it changes at once, else step by step (`MapObjects_Step`). A map has up to 72 of the 80 possible parts.

**Blocks that can be cut** (grass, bushes): one byte, the number of blocks that can change; these are the blocks 0 to n - 1. It is also the first new number for the
packing of the cells. Then a list for each of them, in any order: a byte 1, the address of the block, the addresses of the blocks that follow one another, 0. The attack animation
gives the place (7E:0FCA list, 7E:0FCC and 7E:0FCE position; `Cut_StepAttack`), `Cut_Step` steps up to four at a time.
The addresses count from 7F:0000 and contain mapBlocks: an editor that changes the size of the map has to change them, like the XOR words of the stamps.

## In memory

| Place | What |
|---|---|
| 7F:0000 | mapCells: a word for each cell, the address of its MapBlock in 7F. At most 26,500 bytes |
| 7F:mapBlocks | MapBlock: BG1 word, BG2 word, attributes, 0. At most 2131 blocks. Cells and blocks end at the latest at 7F:7FA8 |
| VRAM $0000, $0400 | maps of BG1 and BG2, 32 x 32 tiles of 16 x 16 pixels |
| VRAM $0800 | map of BG3, the text windows |
| VRAM $2000 | tiles of BG1 and BG2. Block k has the 16 x 16 tile number 2 (k mod 8) + 32 (k div 8) |
| VRAM $6000 | sprite pictures |

BG mode 1 with 16 x 16 tiles for BG1 and BG2 (`Screen_SetUpMap`). When the map scrolls, new columns and rows go into `vramQueue` (`Map_QueueNewEdges`); only single cells that change go into the tile queue (`tileQueueWords`, `tileQueueAddrs`).

## Attributes of a block

`Object::cellAttr` holds the word of the cell an object stands on; `Map_GetSolidShape` makes the shape that is solid for `currentObject` at `levelArg` from it.

| Bits | Meaning |
|---|---|
| 0-3 | solid part: 0 nothing, $F all, the others halves, quarters and slopes (outlines at D0:9649-97D4) |
| 4-5 | height level |
| 6 | stairs: joins levels. Solid only for an object of the same level as bits 4-5, by the shape |
| 7 | never set in the 75,203 blocks of the 127 maps, and nothing tests it |
| 8-11 | one number: 1 an attack that touches it stops there with a sound (`Attack_HitsWall`); 2 the dog can find something here (`Dog_FindSpot`); 3 keeps out all but the players, 5 the dog, 7 the players; 4 the sprites keep the priority of their parts; 8 they are not drawn; 9 no attack with the button of an action trigger |
| 12 | an object on the level of the block is in front of all layers |
| 13 | the ground moves who walks here; bits 0-3 are then not a solid part but a row of the table `WalkShapes` (`Walk_ByGround`): 1 and 2 stairs that lead up to the right or to the left, 8 to $F the ground carries in one of the 8 directions. One can come from such a block to every level; it is never solid on its own level nor on the one next to it (its shape comes from the table D0:9E73, which is all zero). 1,320 blocks in 44 maps have it |
| 14 | the step triggers are tried here; without it the last trigger is forgotten |
| 15 | the action triggers are tried here |

The levels count downwards: 0 is the highest, $30 the lowest. An object that is higher than the attribute of its cell is drawn in front of all layers, an
object on the same level behind the tiles with priority.

Of the 1205 step triggers 1078 lie completely on cells with bit 14, 1016 of the 1065 action triggers on cells with bit 15, and no cell with bit 15
is outside of a trigger: an editor has to set both, the record and the bit.

## Loading and changing

1. A script writes `mapNumber` and calls `Map_Load`. NMI uploads are locked meanwhile (vramLock, cgramLock).
2. The header is read, triggers, palettes and colour cycles are set.
3. The list of tile blocks is unpacked to 7F:C300; cells and blocks to 7F:0000 (this uses 7F:C300 up again).
   The three planes of the blocks are put into records of 8 bytes by a trip through VRAM.
4. `Tiles_Unpack` fills VRAM; the first pictures of the animated tiles follow (`TileAnim_Load`).
5. Sprites, windows and status bars are reset; the scroll mode is started.
6. The entry script (table D2:8019) makes the objects, sets the camera and turns the brightness up.

After a full-screen menu `Map_Restore` brings palettes, tiles and layers back from the same record; cells, blocks and objects have stayed in memory.

E1:FE96 holds 127 words, one for each map: offsets of the map names that stand at EC:8000. Nothing in the game reads them, and the names are in alphabetical order.
