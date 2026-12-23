# Sources

What this project says about the game comes from the ROM: from its code, from its data, and from runs of the game under an emulator.
No other disassembly of the game was used. General knowledge of the machine (65816, SPC700, PPU, DMA, BRR) is common and public.

A new fact from outside gets a line here, with the address of the page and what in the ROM confirms it.

| Fact | Page | Confirmed by |
|---|---|---|
| The LZSS program of a textbook: ring of 4096 bytes, binary search tree, place 0 as the end mark. It was the pattern for `pack_lz`. | Mark Nelson, *The Data Compression Book* (1991), known from memory, no page opened | `python tools/formats/packing.py verify`: every block of type 3 comes out byte for byte |
