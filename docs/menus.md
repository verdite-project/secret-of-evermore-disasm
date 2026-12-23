# Menus, shops and saved games

- [Screens](#screens)
- [Printing a text](#printing-a-text)
- [Names](#names)
- [How the two fight](#how-the-two-fight)
- [Windows and pad](#windows-and-pad)
- [Weapons and values](#weapons-and-values)
- [Alchemy](#alchemy)
- [Trade goods and charms](#trade-goods-and-charms)
- [Shops](#shops)
- [Saving](#saving)
- [A saved game](#a-saved-game)
- [The battery file](#the-battery-file)

The texts themselves and their codes: [formats/text.md](formats/text.md). Prices and goods: [formats/tables.md](formats/tables.md).

## Screens

The ring menu opens the screens (`ring/open_menus.s`), scripts open some of them (`enter_name`, `choose_formulas`, `save_game`), the start of the game the
choice of a saved one. Each screen has two routines:

1. The screen is dark. `Menu_SetUpPpu` (CC:B743) sets mode 4, the stone background and the colours and stops the messages.
2. `..._Open` draws the boxes (`Menu_DrawBox` CC:B647 writes their frames into textMap), opens windows of text over them and prints.
3. `..._Run` brightens the screen and is the loop: `Menu_WaitFrame` (CC:B63B), read the pad, change something, draw the sprites. It comes back when the
   player leaves. Y and Start leave nearly everywhere.

A screen has up to eight windows, `messageWindow` 7E:034D and `window1`-`window7` ($2C bytes each, record `Window` in `db/global/structs.txt`), and
one more for the page of a saved game. Cursors are sprites that `..._Run` draws in every frame. A chosen box is drawn once more, turned by
180 degrees, so that light and shadow change places and it looks pressed in (CC:B6C5).

| Screen | Open | Run | Opened by |
|---|---|---|---|
| name | CD:8000 | CD:82CB | start of a new game, script |
| how the two fight | CD:82F0 | CD:862A | ring |
| weapons: swords, axes, spears | CD:896C and 8C26, 8DFF, 8FD6 | CD:91AF, 94A7, 9792 | ring; R turns the page |
| windows | CD:9B2A | CD:9CD1 | ring |
| pad and sound | CD:9DB4 | CD:9FB6 | ring |
| boy, dog | CD:A0E9, CD:A9A0 | CD:A6F6, CD:AFDA | ring; R turns the page |
| formulas, choosing nine | CD:B7D6 | CD:B98F | script |
| formulas, levels | CD:C321 | CD:C803 | ring; L or R turns the page |
| ingredients | CD:BF71 | CD:C233 | the same |
| trade goods, charms | CC:BC42, CC:BF01 | CC:BE28, CC:C16C | ring; R and L turn the page |
| start: which saved game | CD:C953 | CD:CD5E | start of the game |
| save | CD:CF1A | CD:D303 | script |
| details of a saved game | CD:D94F | CD:DF07 | the two above |

## Printing a text

`Text_Print` (CC:9E03) prints a text into an open window, line by line, in three steps:

1. Measure: the width of the next word; if it goes over the margin the line ends.
2. Copy: the word goes to textLine. Codes that stand for a name, a number or another text put it in here.
3. Draw: the finished line, letter by letter with `Text_PutChar` (CC:A3AF), into the pixels of the window in 7F and from there to VRAM; pauses and waiting
   happen here.

Each step has its own table of routines for the codes from $80 on (CC:9EFA, CC:9F8F, CC:A1CB; `TextPutCodes` CC:A3C7, read by `Text_PutChar`). A script's text is
found by `Text_Find` (CC:CCF5), which unpacks it to textBuffer; messages of `notify` go to one of eight small buffers (CC:CD33) and wait in a queue that
CC:C436 shows one after the other.

## Names

`boyName` 7E:2210 and `dogName` 7E:2234, $24 bytes each. The width in pixels limits a name, not the number of letters: `NameEntry_AddLetter` (CC:B9A7) takes a letter only if it
fits into the window. `NameScreen_Run` asks again as long as the name has no letter, then looks for one four-letter word in it
(`Text_FindSwearWord`): it sets bit 5 of 7E:22E9.

## How the two fight

What the one of the two does who is not led by the player:

| RAM | | |
|---|---|---|
| 7E:0B09 | boyDistance | 0-6: how near he goes to an enemy; 0 = he does not attack |
| 7E:0B0B | boyChargeGoal | 2 * level (0-3): he waits until his weapon is charged to this level; at most the level of the weapon in his hand |
| 7E:0B0D, 7E:0B0F | dogDistance, dogChargeGoal | the same for the dog; the limit is the level of its attack |

B goes from field to field, the direction pad changes the value.

## Windows and pad

| Setting | RAM | Values |
|---|---|---|
| background of the menus | menuFill 7E:0B15 | 9, tiles of 16 bytes at C4:1924 |
| frame and colours of the windows | windowStyle | 11: tiles listed at CC:AC5E, colours at CC:AC74 |
| pad | controlSetting 7E:0B21 | two: `Control_ApplySetting` (CD:A07F) sets attackButton (B or A) and runButton from it. It is not saved |
| sound | soundSetting 30:6000 | bit 0: mono or stereo. It stands in the battery RAM in front of the slots, so it holds for all games |

## Weapons and values

- `weaponsOwned` 7E:22DA has a bit for each weapon, 1-4 the swords, 5-8 axes, 9-12 spears (`WeaponFlagCells`, `WeaponFlagMasks` in C4).
- `weaponLevels` 7E:0ADD has a word for each weapon: high byte level, low byte progress. The page shows it as level:hundredths; `dogAttackLevel` 7E:0B07 is the same for the dog.
- The pages of boy and dog show the values of `boyKind` and `dogKind` (record `ObjectKind`), which level and equipment change. The gauges stop at
  255 for attack, 199 for defence, 99 for magic defence, 100 for evade and hit rate.

## Alchemy

| RAM | | |
|---|---|---|
| 7E:0AD2 | setFormulas | nine bytes, the formulas in the ring; negative = free |
| 7E:0D1D | formulaList | while choosing: the known formulas, 2 * number, $FFFF at the end |
| 7E:22FF | ingredients | 22 bytes, number of each, at most 99 |
| 7E:2F52 | formulaProgress | 35 words by formula |
| 7E:2F98 | formulaLevels | 35 words by formula |
| 7E:2FDE | ingredientsUsed | 22 bytes |

The known formulas are bits from 7E:2258 on. The page of the levels says for each formula how often the ingredients are enough for it.

## Trade goods and charms

The numbers of the 13 trade goods are words from 7E:2517 on, in the order of `TradeGoodNames` (CC:BC00); the 20 charms and rare items are bits, listed in
`CharmFlagCells` (CC:BBB0) and `CharmFlagMasks` (CC:BBD8). Two lists of texts in CC and one of pictures (C4:5A12) go with them.

## Shops

A script fills a list and opens it:

    shop_clear
    shop_add 0, 15
    s16[$23B9] = shopBuy(s16[$2455])

| RAM | | |
|---|---|---|
| 7E:0B95 | shopGoods | numbers of the goods within their kind, a byte each, $FF ends the list |
| 7E:0BA1 | goodsRing | the ring made of it: number of entries, chosen one, then the entries |
| 7E:0BC5 | shopPrices | price of each, words |
| 7E:0BF5 | sellPrice | what the shop pays for the chosen thing |
| 7E:0AC6 | money | four purses of 3 bytes; `purse` 7E:2348 is the offset of the one in use |

- The first B makes the thing blink (its place in the ring goes to 7E:0BF9), the second B on the same thing buys or sells it, Y takes the choice back.
- B buys one piece of an item or of equipment, at most 6 of each, or five pieces of an ingredient at once, at most 99 (CE:8E39, CE:8F06, CE:8D6C).
- `shopBuy` gives 0 when the player leaves, 1 when no more can be carried, 2 without enough money; `shopSell` 1 when
  the last thing is sold, 2 when there is nothing to sell from the start, 3 for the last piece of something that is worn. The script says it and opens the ring again.
- For a thing he sells himself a trader pays half of his price, for others the price of the table in C4 (`assets/tables/prices.txt`).

The market is made of scripts alone: `python tools/formats/tables/cli.py shops` lists all shops and trades.

## Saving

`save_game` opens `SaveScreen_Open`/`_Run` with the name of the place. The start of the game first compares the checksums of the four slots
(`SaveSlot_FindValid`, CD:C905: bits 0-3 of validSlots 7E:0B39). If none is right it starts with the name; otherwise it shows the slots. `SaveSlot_Write` CD:B1D2 and `SaveSlot_Read` CD:B4FA copy
field by field and range by range. `SaveSlot_StartGame` CD:B492 first sets everything as for a new game and then loads the slot over it, so what the slot
does not hold has its first value. The place on the map is not in the slot; the script of the map puts the two where they belong (flag `$22EE.0` is set after loading).

## A saved game

Battery RAM 30:6000-7FFF:

| Address | |
|---|---|
| 30:6000 | soundSetting |
| 30:6001 | lastSlot, 2 * number of the slot used last (0-3): the cursor starts there |
| 30:6002, 6333, 6664, 6995 | four slots of $331 bytes |
| 30:6CC6-7FFF | not used |

A slot (record `SaveSlot` in `db/modules/save/structs.txt`, which has every field):

| Offset | Bytes | From | |
|---|---|---|---|
| $000 | 2 | | checksum of the bytes $002-$330 |
| $002 | $24 | text of the script | name of the place |
| $026, $04A | $24 each | 7E:2210, 2234 | names of boy and dog |
| $06E | 2 | boy +$2A | hit points |
| $070 | $18 | boy +$46 | effects that last (four records of 6 bytes) |
| $088 | 6 | boy +$9A | why his colours flash |
| $08E | 12 | boyKind | most hit points, attack, defence, magic defence, evade, hit rate |
| $09A | 3 | boyKind +$23 | experience |
| $09D | 4 | boyKind +$2A | level, limit of the charge |
| $0A1 | 14 | | meant for the bonus of formulas, last damage, coming back to life; lost, see below |
| $0AF-$0EF | $41 | dog, dogKind | the same for the dog |
| $0F0 | 12 | 7E:0ABA | weapon, a word nothing uses, collar, armour, helmet, arm guard |
| $0FC | 12 | 7E:0AC6 | the four purses |
| $108 | 9 | 7E:0AD2 | formulas in the ring |
| $111 | 2 | 7E:0ADB | mapNumber |
| $113 | $1A | 7E:0ADD | levels of the weapons |
| $12D | 16 | 7E:0AF7 | nothing names these cells |
| $13D | 2 | 7E:0B07 | level of the dog's attack |
| $13F | 8 | 7E:0B09 | how the two fight |
| $147 | 4 | 7E:0B11 | nothing names these cells |
| $14B, $14D | 2 each | 7E:0B15, 0B17 | background of the menus, style of the windows |
| $14F | 4 | 7E:0B19 | frameClock |
| $153 | 2 | 7E:0B1D | smallMapOn |
| $155, $19B | $46 each | 7E:2F52, 2F98 | progress and level of the formulas |
| $1E1 | $16 | 7E:2FDE | ingredientsUsed |
| $1F7 | $92 | 7E:2258-22E9 | script variables: flags of the story, weapons and charms owned, formulas known |
| $289 | $5C | 7E:22FF-235A | ingredients, items ($29F), equipment ($2A7), purse ($2D2), shotKind ($2D3) |
| $2E5 | $2C | 7E:2361-238C | storyEra ($2E7), landingPlace ($301) and other script variables |
| $311 | $20 | 7E:2513-2532 | trade goods ($315) |

Script variables outside these four ranges are lost, although they live until the end of the game.

**A mistake of the game**: the 14 bytes at $0A1 and $0E2 are read and written with `lda $4F29` and the like while the data bank is $30. Work RAM is
visible there only up to $1FFF, so nothing arrives; the slot gets $4F4F, what the bus still holds. Bonuses of formulas and the coming back to life are not saved.

**Addresses in the slot**: menuFill ($14B) and the collar, armour, helmet and arm guard ($0F4-$0FB) are addresses in bank C4, not numbers. A saved game of the
original therefore does not fit a ROM in which these data stand elsewhere: the windows get a wrong background and the equipment is not found.

**Checksum** (`SaveSlot_Checksum`, CD:B478): the sum starts at $043F. The first byte is added to its low half. For each of the other $32E bytes the
sum goes one bit to the left; then the byte and the bit that fell out at the top are added to the low half, without a carry into the high half.

## The battery file

    python tools/game/saveslot.py show FILE.srm                          every slot field by field
    python tools/game/saveslot.py set FILE.srm 2 boyLevel=20             changes fields and the checksum
    python tools/game/saveslot.py prove                                  the layout, on the running game

`prove` makes a file whose slot 2 has a number in every byte that depends on its place, lets the game load it and compares the work RAM of that frame. It prints: loaded at
frame 1186; 65 fields with 691 bytes stand in RAM as in the slot; not loaded: 14 fields; PROVED. The game takes the checksum and shows place, names, levels, hit points,
experience and the four purses as they are in the file.

`python tools/formats/tables/editproof.py` proves the way back: a changed game buys, sells and saves, and the file that it writes has the right
checksum, counts and money.

Every screen in one run, also for the comparison of a moved ROM:

    python tools/game/saveslot.py example build/example.srm
    python tools/emu/run.py --rom baserom.sfc --inputs inputs/menus.inp --sram build/example.srm --shot-every 60 --out build/menus-run
    python tools/emu/compare.py --a baserom.sfc --b build/x/evermore.sfc --inputs inputs/menus.inp --sram build/example.srm --name menus --channels video,apu,spc,ppu

A build with `--shift rotate` moves the tiles of the backgrounds. Its run needs a file of its own, with the new address of C4:1924:
`python tools/game/saveslot.py set FILE.srm 1 menuFill=$xxxx`.
