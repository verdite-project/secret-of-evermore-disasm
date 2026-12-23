# All pages

New here? Read [tour.md](tour.md): six walks through the real code, each with a small change to try. Words that you do not know are in the [glossary](glossary.md).
How to build: [the README of the project](../README.md#build).

## What do you want to do?

**Change something.** The data is in `assets/` after the first build. Copy that directory, edit the copy, and build with `--mod`: [tour.md](tour.md#before-you-start) has the commands.

| I want to change | Read first | Then |
|---|---|---|
| a text | [formats/text.md](formats/text.md) | [tour.md, One script](tour.md#5-one-script): how a text comes to the screen |
| a map | [tour.md, One map](tour.md#3-one-map) | [formats/maps.md](formats/maps.md) for the files and the editor, [scene.md](scene.md) for walls and flags; persons and chests are in the script of the map |
| a number of an enemy, a weapon, a formula | [formats/stats.md](formats/stats.md) | [battle.md](battle.md), [alchemy.md](alchemy.md): what the number does |
| a script: who stands where, what they do, what is in a chest | [tour.md, One script](tour.md#5-one-script) | [script.md](script.md) for the language, [formats/script.md](formats/script.md#changing-a-script) for the limits, [story/README.md](story/README.md) to find the script |
| the code | [tour.md, One frame](tour.md#2-one-frame) | the page of the subject below; [survey.md](survey.md#moving) if code has to move |
| a picture, a colour | [formats/graphics.md](formats/graphics.md) | [formats/anims.md](formats/anims.md) |
| music, a sound | [formats/sound.md](formats/sound.md) | |

**Understand the engine.** [tour.md](tour.md), then [engine.md](engine.md), [scene.md](scene.md), [world.md](world.md), [script.md](script.md), [actors.md](actors.md), [battle.md](battle.md), in this order.

**Port it.** First [engine.md](engine.md): the order of one frame, the records, and what the hardware does. Then [script.md](script.md) with [script-commands.md](script-commands.md),
[formats/animation.md](formats/animation.md) and [formats/effects.md](formats/effects.md): most of the game is written in these three languages, so a port needs their three interpreters. Then
[formats/README.md](formats/README.md): the data as files that need no unpacking. [formats/sound.md](formats/sound.md) for the music. The record types, constants and variables are in `build/x/src/include/` after a build.

**Find a place in the code.** `python tools/show.py <name or address>` shows a routine with its callers, or all uses of a variable. [engine.md](engine.md#where-things-are) says which part of the game lies where.

## How the game works

| Page | Answers |
|---|---|
| [engine.md](engine.md) | What happens from the reset to one frame? What records do all parts share? How do pictures and windows come to the screen? |
| [scene.md](scene.md) | What is a map made of, and how is it loaded? What do walls, heights and flags look like in memory? |
| [world.md](world.md) | How does a map move and change: camera, doors, colours, weather, light, waves? |
| [script.md](script.md) | How does the language of the event scripts work: starts, waiting, variables, objects? |
| [script-commands.md](script-commands.md) | What does this one command do, and what are its parameters? |
| [actors.md](actors.md) | How do persons and enemies live, decide and walk? What does the dog do by itself? |
| [battle.md](battle.md) | Does a hit hit, how much does it take, what comes after it: poison, death, experience, levels? |
| [alchemy.md](alchemy.md) | How does a formula work, from the ingredients to the effect? How does the ring menu work? |
| [menus.md](menus.md) | How are texts printed? What do the menus and shops do? What is in a saved game? |
| [flight.md](flight.md) | How does the flight over the world map work? |

## The files

| Page | Answers |
|---|---|
| [formats/README.md](formats/README.md) | Which page describes this file in `assets/`? How do I add a codec? |
| [formats/text.md](formats/text.md) | How are texts and fonts written in the files? Which codes are in a text? |
| [formats/script.md](formats/script.md) | How are the script files built, and how much may they grow? |
| [formats/maps.md](formats/maps.md) | What is in the files of a map, and how do I edit them with Tiled? |
| [formats/stats.md](formats/stats.md) | Where are the numbers of enemies, weapons, armour, levels and formulas? |
| [formats/tables.md](formats/tables.md) | Where are the other tables of numbers, with prices and shops? |
| [formats/graphics.md](formats/graphics.md) | Where are the pictures and palettes, and what must I keep when I paint? |
| [formats/anims.md](formats/anims.md) | How is one picture of a person put together from small ones? |
| [formats/animation.md](formats/animation.md) | How does an animation play: order, times, steps, hits? |
| [formats/effects.md](formats/effects.md) | What does the script of a formula or a spell do? |
| [formats/sound.md](formats/sound.md) | How are songs, effects and samples stored and played? |
| [formats/packing.md](formats/packing.md) | How is the data packed in the ROM? |

## The story

[story/README.md](story/README.md) lists the maps and the variables of the whole story, and has the order of the pages. Each page tells which scripts do what in one part of the game:

- the beginning: [beginning](story/beginning.md)
- Prehistoria: [prehistoria](story/prehistoria.md), [volcano](story/volcano.md)
- Antiqua: [crustacia](story/crustacia.md), [desert](story/desert.md), [nobilia](story/nobilia.md), [market](story/market.md), [antiqua_forest](story/antiqua_forest.md), [oglin_cave](story/oglin_cave.md),
  [halls_of_collosia](story/halls_of_collosia.md), [pyramid](story/pyramid.md)
- Gothica: [gothica_towns](story/gothica_towns.md), [dark_forest](story/dark_forest.md), [ebon_keep](story/ebon_keep.md), [ivor_tower](story/ivor_tower.md)
- the end: [omnitopia](story/omnitopia.md), [ending](story/ending.md)

## About the project

| Page | Answers |
|---|---|
| [tour.md](tour.md) | How do I read this source, and how do I change something? |
| [glossary.md](glossary.md) | What does this word mean here? |
| [names.md](names.md) | Which word stands for which thing in names and comments? What does the comment above a routine say? |
| [emulator-runs.md](emulator-runs.md) | How is the game run without hands? Which cells do the runs rely on? What was proved with a moved ROM? |
| [survey.md](survey.md) | What lies in each bank of the ROM? What does nothing read? Can code and data move? |
| [sources.md](sources.md) | Which facts come from outside, and what confirms them? |
