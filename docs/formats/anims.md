# Frames of the animations

A **frame** is a picture put together from sprite pictures: a person in one position, a monster, an icon of a menu, a portrait. Which frames follow one another, and for how long, is in the
[animation scripts](animation.md); the single pictures are in [graphics.md](graphics.md).

```
python tools/formats/frames/cli.py extract | build
python tools/formats/frames/cli.py sheets      # paints the sheets again from the edited files
python tools/formats/frames/cli.py verify      # 5136 frames in 14 ranges, 213903 bytes: all as in the ROM
python tools/formats/frames/cli.py stats       # the numbers below
```

5,136 frames, 8 of them empty, with 37,413 pieces, 14,690 of them 16 x 16; at most 50 in a frame. They use every sprite picture there is: 4,854 and all 6,265 numbers of the small ones.
34 frames have no user. For 3,585 frames the palette is known.

## In the ROM

The frames fill the lower halves of banks $CA to $CF and D0:0000-4409 without gaps; one byte at CA:0002 and one at CD:7FFF belong to no frame.

| Offset | |
|---|---|
| +0 | number of pieces. 0: an empty frame, which has only this byte |
| +1 | offset of the first piece: 2, or 6 with three pieces and more |
| +2, +3 | only from three pieces on: x and y of a box, with sign |
| +4, +5 | its width and height |
| then 5 bytes for each piece | attributes; x, y with sign, from the place of the thing to the upper left corner; number of the picture (2) |

| Attributes | |
|---|---|
| bit 0 | the picture is 16 x 16 (list EC:0000), else 8 x 8 (D8:0000) |
| bits 1-3 | palette bits, added to those of the thing. The second palette of a kind, where it has one |
| bits 4-5 | priority. `Sprite_DrawFrame` drops it; when the thing leaves the priority to its pieces it counts |
| bit 6, 7 | mirrored in x, in y |

The first piece is in front. When the box is inside the screen the pieces are not tested one by one; 470 of the 4,143 boxes are not exactly the outline of the pieces, so the box stands in the files.

## Who names a frame

| Where | |
|---|---|
| animation scripts, banks $C7 to $C9 | commands `frame`, `shadow`, `big`, `parts` and two lists; a `frame` command holds two bytes, and its number the bank |
| C4:5A12 | 38 addresses: menus and ring |
| CD:A0E3 | 2: the settings of the buttons |
| CF:9370, every $28 bytes | 6: shapes of the dog |
| D0:D61D | 31 words, bank $CC: digits in three sizes that fly off when something is hit, and the word for a miss |
| 37 commands `lda #` in banks $CC to $CF | menus, portrait at the start |

## Files in `assets/frames/`

`bank_CA.txt`, `bank_CA_2.txt` and so on, two for each bank:

    CA:1234  box -12 -40 24 40  # anim_12
        16   -12  -40   1204  x
        8      4  -24    198  1 +10

The name of a frame is its address in the original, as the animation scripts write it (`frame CA:1234`). It stays the name when the frame moves. Behind `#` stand its users.
A piece has size, x, y, number of the picture, then marks: `x` and `y` mirrored, `1` to `7` palette bits, `+10` `+20` `+30` priority.

`bank_CA_1.png` and so on show all frames put together, in the order of the text, with their addresses; the cross is the place of the thing. They are only for looking at. A grey frame
has no palette that the ROM tells.

## Editing

- Pieces can be added, taken out and exchanged; frames can change their order in a file. All users follow.
- A frame needs a box from three pieces on and has none with fewer.
- A frame must stay in its bank, and the banks are full: a longer frame needs room from another one of the **same file**. The frames marked `nothing leads here` can go, nearly all are in
  `bank_CC` and `bank_CC_2`.
- A new frame cannot be named by a script, as its name would be no address of the original.

`python tools/formats/frames/editproof.py` proves it: with 4,675 frames at other places both input scripts give the same pictures and the same video memory in every
frame; with a longer frame the pictures change.
