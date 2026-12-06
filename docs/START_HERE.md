# Start here

SC Mod Kit helps you change Saintly Corruption: its pictures, its texts, its numbers, what happens in battle, and much more. You don't need to know how to code for most of it.

**Learning by doing?** The [tutorials](tutorials/README.md) go step by step, with pictures: a tour for players, a picture pack, texts, a balance mod in SC Mod Studio, two coded mods, a battle skill without code, and your first rig.

**What do you want to do?**

| I want to... | Code? | Read |
|---|---|---|
| Replace some of the game's pictures | no | [Pictures](nocode/PICTURES.md) |
| Let players switch my pictures on and off | no | [Pictures](nocode/PICTURES.md), part 2 |
| Change the game's texts, or fix a translation | no | [Texts](nocode/TEXTS.md) |
| Change the game's numbers (pauses, costs, rewards) | no | [Numbers and rules](nocode/NUMBERS_AND_RULES.md) |
| Make something happen in battle ("after an orgasm, she gets stamina back") | no | [Numbers and rules](nocode/NUMBERS_AND_RULES.md) |
| Give the heroine a new skill or status in battle | no | [Skills and statuses](nocode/SKILLS_AND_STATUSES.md) |
| Give players switches and sliders for my mod | no | [Numbers and rules](nocode/NUMBERS_AND_RULES.md), "Settings" |
| Do all of that with buttons, not by writing a file | no | [SC Mod Studio and the in-game Mod Maker](nocode/MOD_STUDIO.md) |
| Make a picture move: bones, a wave, a breath | no | [Your first rig](tutorials/08_FIRST_RIG.md), then [Rigs](nocode/MOD_STUDIO.md#rigs) |
| Make a whole new scene from the game's pictures, with its own gallery card | no | [A new scene by reference](tutorials/09_NEW_SCENE.md) |
| Make one of the game's pictures move, played by SC Motion | ten lines | [Rigging a game scene for SC Motion](tutorials/10_RIG_A_GAME_SCENE.md) |
| Every key of a rig's files (skeleton, skin, springs, scene.json) | some | [Rig files](code/RIG_FORMAT.md) |
| Read which mods a save was made with | some | [A save's mods](code/SAVE_RECORD.md) |
| Read or apply a player's mod sets from a tool | some | [Mod sets](code/MOD_SETS.md) |
| Share my mod | no | [Sharing](nocode/SHARING.md) |
| New skills, screens, scenes, my own game systems | yes, Python | [Your first coded mod](code/TUTORIAL.md), then [Getting started](code/GETTING_STARTED.md) |
| Move a mod I made without the kit onto it | reads code | [Move your mod onto the kit](tutorials/11_MOVE_ONTO_THE_KIT.md), then [Moving your mod onto the kit](code/CONVERT.md) |
| Look up a function of the kit | yes | [The kit reference](reference/API_REFERENCE.md) |

Words you don't know? See the [glossary](GLOSSARY.md).

## The two ways to make a mod

**Without code.** Your mod is a folder with a few small text files. The main one, `scmk.json`, lists what your mod changes: its settings, its pictures, its texts, its rules. SC Mod Kit reads it and does the work. You can write it in Notepad, or let the Mod Maker (in the game) or SC Mod Studio (on your desktop) write it for you:
- **in the game:** SC Mod Kit's Options, Game page, switch on **I make mods**. A **Make mods** tab appears, with a picture finder and a text finder;
- **on your desktop:** SC Mod Studio (`tools/SCModStudio/app/sc-mod-studio.exe`), a window with forms for every part.

**With code.** Ren'Py and Python, with the kit's tools: events ("when she has an orgasm, call my function"), hooks on the game's functions, keys, screens, save data. Anything the game can do, your mod can do. Start with the [tutorial](code/TUTORIAL.md).

Both kinds can be mixed: a coded mod can have an `scmk.json` too.

## What you need
- **Saintly Corruption** 0.15 or newer, on PC (the game loads no mods on Android).
- **SC Mod Kit** in the game's `mods` folder, ticked in Modifications.
- For mods without code: nothing else. Notepad is enough.
- SC Mod Studio needs nothing else. For the other tools: **Python 3** from python.org.
- For coded mods: a text editor that shows spaces well (VS Code is free).

## Why the kit exists
To help the game grow: more mods, mods that work together, mods that survive game updates, always respecting the game's creator. See [WHY.md](WHY.md), and its "rules of the road" before you share a mod.
