# Texts and fonts

Everything the player reads: the texts of the event scripts, the names and explanations in menus, the messages between routines, and the two fonts.
The codec in `tools/formats/text/` turns them into text files and back.

    python tools/formats/text/cli.py extract | build | verify | stats | manifest [--check]
    python tools/formats/text/editproof.py

`verify` prints: 70 ranges, 135945 bytes: all as in the ROM. `stats` prints: 3002 script texts, 2858 of them packed, 172781 bytes as they are,
106882 stored; 404 menu texts of 5999 bytes; 113 texts between routines in 54 blocks of 1626 bytes; and how often each code occurs.

## Files

| File in `assets/text/` | Content | Range |
|---|---|---|
| `texts_0000.txt` ... `texts_3000.txt` | texts of the event scripts by number, 250 in a file | lower halves of C0, C1, C2; C3:0000-2DB3; directory D1:D000 |
| `words.txt` | the dictionary of the packing | D1:F32E-FE87 |
| `menu.txt` | names of weapons, items, formulas, persons and monsters, and their explanations | C4:60AE-781C |
| `code.txt` | texts that stand between the routines that show them | `tools/formats/text/places.txt` |
| `font_normal.txt`, `font_small.txt` | the fonts as pictures of `#` and `.` | C4:0000, C4:0C82 |

An entry:

    ; map_12_look_3: print
    text 40
      | {byLetter}The first line.{pause 30}
      | The second line.{page}
      > A new page.{wait}

`text 40` is the number that a script gives to `print` ([../script.md](../script.md)); in `menu.txt` it is `menu 4`, in `code.txt` the address,
`code CD:8264`. A line with `|` starts a new line of the text, one with `>` goes on with the line in front, for texts that would be too long to read
in one. A line with `;` in front is a comment; the comments that the tool writes say which script or which routine names the text. A blank at the end
of a line is written `{ }`.

`print 40` in a script stands in the ROM as 120: three times the number, the place in the directory.

## Codes

| In the file | Byte | |
|---|---|---|
| a new line | $0A | |
| `{pause 60}` | $80 and a word | waits so many frames; a button ends it. The word is 2 * frames + $8001, so that none of its bytes is 0 |
| `{boy}`, `{dog}` | $81, $82 | the names that the player chose |
| `{player3}`, `{player4}` | $83, $84 | two constant texts |
| `{wait}` | $85 | waits for a button, with a mark that blinks |
| `{page}` | $86 | ends the line, waits for a button, empties the window |
| `{clear}` | $87 | empties the window at once |
| `{choiceLeft}`, `{choice}` | $8A, $8B | a place the cursor can go to, with a hand that points left or right |
| `{shadow}`, `{noShadow}` | $8E, $8F | |
| `{bold}`, `{thin}` | $90, $91 | |
| `{center}`, `{left}`, `{right}` | $92-$94 | how the lines stand |
| `{byLetter}`, `{atOnce}` | $96, $97 | one letter after the other, or all together |
| `{swapColors}`, `{normalColors}` | $98, $99 | letter and shadow change colours |
| `{number1}` ... `{number7}` | $A1-$A7 | a variable as a number, with commas: 7E:2537, 2539 ... 2543. $A8 is the one at 7E:2535 |
| `{ok}` | $7E | one letter that shows OK |
| `{code 1F}` | | any other byte |

The fonts have their own letters at a few places; the files use the signs × → … ‘ “ ” ←. The characters * ^ _ ` { } cannot be shown.

$88, $89 and $95 never go on, $8C, $8D and $9A-$A0 have no routine: a text must not have them. Some letters $7F-$87 of the fonts (hands, arrows) can be shown
only by routines, because the bytes from $80 on are codes.

How a text is printed: [../menus.md](../menus.md).

## Longer texts

The build keeps the ROM as it was as long as nothing changed: each text one behind the other in the order of the numbers. A text that is
not packed stands there twice, and the end of a full bank holds the start of the next text; both are left over from the tool that the makers used, and
nothing reads them. If the changed texts do not fit in that way, the build puts them close together: equal texts once, no copies. That gives
9171 bytes of room (`stats`). If it is not enough either, the build says how many bytes are too many.

- A text has at most 1023 bytes unpacked; it goes through a buffer of $400 bytes. A text for `notify` has at most 79: eight of them wait in buffers of $50.
- The window decides how much is seen; a text that is longer scrolls.
- New texts may follow number 3001; the directory grows, as far as bank D1 has room.
- `menu.txt` and `code.txt` stand in full banks. A text there may get longer if others in the same bank get shorter by as much. In `menu.txt` the last 16 texts
  and all with the comment `nothing names it` may be shortened or deleted.

`editproof.py` proves it: it makes text 0 longer by 900 letters, which moves nearly all the others, makes a text of the opening longer and moves a
text between two routines, and compares the pictures with those of the original.

## Packing

The directory entry has 3 bytes: bits 0-14 address in the lower half of a bank, bits 15-22 bank - $C0, bit 23 packed. `Text_Find` (CC:CCF5) reads it.

A packed text consists of codes of one or two bytes:

| Byte | Meaning |
|---|---|
| $00-$3F | a letter from D1:F3AE |
| $40-$7F | that many bytes - $40 follow as they are |
| $80-$BF | a pair of letters from D1:F32E |
| $C0 n | word n of the long list: 256 offsets at D1:F46C, words from D1:F7D5 |
| $C1-$FF | word 1 to 63 of the short list: offsets at D1:F3EE, words from D1:F66C |

The code that gives the 0 ends the text. A 0 more follows, which nothing reads. "Letters" are bytes; words and pairs hold control codes too.

The packer decides by rule, and the rule gives every packed text of the ROM:

1. From left to right: at each place the longest word of both lists that fits, but never directly behind another word.
2. What is left between the words, from left to right: a pair if the next two bytes are one, else a letter, else the byte itself.
3. The result is taken if it is not longer than the text, else the text stands as it is.

## Fonts

$C82 bytes each: height (12), columns of 8 pixels (2), then 128 pictures of 24 bytes for the codes $20 to $9F (12 lines of the left column, 12 of the
right one), then 128 widths. The routine at CC:9DAF selects one; its table is `ScriptFonts`.
