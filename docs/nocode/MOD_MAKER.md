# The Mod Maker

Two Mod Makers write your mod's files for you: one inside the game, one on your desktop. Both make the same mods; use either, or both.

## In the game

1. Modifications > SC Mod Kit > **Options**, the **Game** page.
2. At the bottom, switch on **I make mods**. A **Make mods** tab appears on the left, in four parts: the buttons at its top pick **Make a new mod**, **Picture finder**, **Text finder** or **Check my mods**.

Step by step with pictures: [tutorial 2, a picture pack](../tutorials/02_PICTURE_PACK.md) and [tutorial 3, texts](../tutorials/03_CHANGE_TEXTS.md).

### Make a new mod
Pick the **Kind** (click to change it):
- **Rules**: when something happens, change the heroine's numbers (starts as "stamina back after an orgasm");
- **Numbers**: give some of the game's numbers new values (starts with shorter battle close-up pauses);
- **Pictures**: a picture pack with an on/off switch.

Write a **Name** in Latin letters (it becomes the folder: "Quick Fights" makes `mods/QuickFights`) and **Your name**, then **Make it and restart**. The game restarts with your mod switched on, and its page is in the kit window.

### Changes go to
The finders save into one of your enabled mods that has an `scmk.json`: the **Changes go to** row shows which. Click it to pick another.

### Picture finder
While playing, where the picture is on screen, press **F7** (change it on the Keys page): the window opens on the Picture finder. Or open it yourself and press **Find the pictures on screen**. You get the name and size of every picture that was on screen, each with two buttons:
- **Link my picture**: give your picture's name; the kit makes its folder in your mod and opens it. Put your picture there (the same size as the game's) and restart.
- **Edit in the game**: brightness, colour, contrast, tint, flip and a picture of yours on top, with a live preview. **Save the edit**; it shows after a restart.

Both are saved in your `scmk.json` as references to the game's picture: the game's art is never copied. See [Pictures](PICTURES.md).

### Text finder
Type a word you see in the game (2 letters or more) and press **Search the texts**. Short texts (buttons, names) come first. Click one, write the new text, **Save in my mod**. It shows at once, and your mod applies it from then on. See [Texts](TEXTS.md).

### Check my mods
Reads the `scmk.json` of each of your enabled mods and lists any mistake, in plain words, with its line.

For everything else (rules, sliders, numbers) edit the mod's `scmk.json` in Notepad ([Numbers and rules](NUMBERS_AND_RULES.md)) or use the desktop Mod Maker. Restart the game to see changes to `scmk.json`.

## On your desktop

`tools/SCModMaker/SCModMaker.pyw` in the modder download: double-click it (it needs Python 3 from python.org; tick "Add to PATH" when you install Python). `SCModMaker.exe`, if the download has it, needs nothing. Windows may warn that it's from an unknown publisher, because it isn't signed.

It opens dark; **Light mode** at the top right switches to light, and it remembers. Step by step with pictures: [tutorial 4](../tutorials/04_RULES_AND_NUMBERS.md).

The window:
- **New mod...**: pick a kind (rules, numbers, pictures), an id, a name and your name, and where to make the folder.
- **Open mod...**: any mod folder (the one with `mod.json`).
- **The mod** (left): name, version, author, the game versions it's made for, its page title.
- **Settings**: add switches, sliders, choices, headings and notes (**+ Switch**, **+ Slider** ...); double-click a row to edit it, ▲ and ▼ to move it.
- **Rules**: add a rule with a form: when, only while (a switch), chance, up to three changes, a status to give, a notice. The list says each rule in words.
- **Numbers**: the game's numbers and their new values. **Load a game index...** (left) offers the game's names in a list and shows the game's own value.
- **Texts**: per language, a key and its new text.
- **Pictures**: switch the pack on, pick the switch that turns it on and off, open the pictures folder, and **+ Link** / **+ Edit** the game's pictures (the same links and edits as the in-game finder, crop included).
- **scmk.json**: the file as it will be saved. You can edit it there too and press **Use this text**.
- **Save**, **Check** (mistakes in plain words, below), **Try it in the game** (copies your mod into the game, switches it and SC Mod Kit on, and starts the game), **Translate...** (below), **Make the zip** (`<id>-<version>.zip`, ready to share; it refuses a mod with mistakes), **Convert a mod...** (below).

### Translate
**Translate...** machine-translates your mod into the game's other languages (Russian, French, Spanish, German, Chinese), on your PC: nothing is sent anywhere.
- What it translates: `README.txt` (into `README.ru.txt` and so on, which players in that language see in Modifications), your page's title, the text, tip and choices of each setting, headings, notes, and the notices of your rules. The numbers and rules themselves are never touched.
- The first time, **Download the models...** gets the free translation models for the languages you ticked (65 to 200 MB each, once).
- **Game folder**: with it, the game's own words are used for its menus, buttons and stats, as players already see them in their language.
- What it wrote is marked "(ML)", like the game's own machine-translated languages, and it never changes a text someone wrote in that language by hand. After you change the English, tick **Make my earlier machine translations again**.
- Changing a setting's English text in the Mod Maker drops its other languages (they no longer match): translate again.
- Read the result, or ask a player who knows the language: free models get the gist, not every word. The same tool works without the app: [Sharing](SHARING.md#machine-translation-on-your-pc).

### Convert a mod
**Convert a mod...** is for a mod made with code but without SC Mod Kit, yours or one you maintain. It makes a copy that runs on the kit: the game functions the mod patches become kit hooks, and the numbers and switches at the top of its code become settings on its options page. The mod itself is never changed.
- **The mod's folder**: the one with its `mod.json` and `.rpy` files. **Id for the kit** and **Put the copy in** can stay empty (the mod's name without spaces, and `<folder>_kit` next to the mod).
- **Preview** shows the report: what it would convert, the settings it would make, and what is left to do by hand. **Convert** makes the copy and writes the report next to it (`CONVERT_REPORT.txt`). **Open the copy** opens its folder.
- Then put the copy in the game's mods folder instead of the old one, tick SC Mod Kit and the mod, and test it. All the details: [Moving your mod onto the kit](../code/CONVERT.md).

The game index for **Load a game index...**:

```
python -I tools/scmk_game_index.py --game "C:\Games\SaintlyCorruption" --out C:\mods\index
```

Then pick `C:\mods\index\game_index.json`.
