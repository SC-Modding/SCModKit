# SC Mod Studio and the in-game Mod Maker

Two tools write your mod's files for you: the Mod Maker inside the game, and SC Mod Studio on your desktop. Both make the same mods; use either, or both.

## In the game

1. Modifications > SC Mod Kit > **Options**, the **Game** page.
2. At the bottom, switch on **I make mods**. A **Make mods** tab appears on the left, in five parts: the buttons at its top pick **Make a new mod**, **Picture finder**, **Text finder**, **Skills and statuses** or **Check my mods**.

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

### Skills and statuses
Lists your mod's skills and statuses, one line each ("Calming Word: willpower 30, enemy arousal -15, gives Calm"), and any mistake in them. Below is **A new skill**, a short form for the common case:
- **Name**, the **Menu** it is in (Willpower, or Attack: click to change) and its **Cost** (paid in willpower or stamina, like the menu);
- one change: **Changes** what (the enemy's arousal, stamina or fatigue, or one of her numbers: click to change), **How** (lowers it or raises it) and **By** how much;
- **Wait (turns)**: after she uses it, how many turns before she can again. The kit makes a status of that name for the wait, which greys the skill out while it's on. 0 or empty: no wait.

**Save the skill in my mod** writes it in your `scmk.json`; restart the game to use it. A cut-in, an icon of yours, a status that does something each turn and more than one change are in SC Mod Studio, or in `scmk.json` itself: [Skills and statuses](SKILLS_AND_STATUSES.md).

### Check my mods
Reads the `scmk.json` of each of your enabled mods and lists any mistake, in plain words, with its line.

For everything else (rules, sliders, numbers) edit the mod's `scmk.json` in Notepad ([Numbers and rules](NUMBERS_AND_RULES.md)) or use SC Mod Studio. Restart the game to see changes to `scmk.json`.

## On your desktop: SC Mod Studio

`tools/SCModStudio/app/sc-mod-studio.exe` in the modder download: double-click it. Keep `scmk-sidecar.exe` next to it (its helper, which it starts by itself). It needs nothing else: Windows 11 has WebView2, which draws its window. Windows may warn that it's from an unknown publisher, because it isn't signed. SC Mod Studio replaced the desktop Mod Maker in kit 0.9.13: the mods it makes are the same, file for file.

**Look** (at the bottom left) switches between dark, light and your PC's choice, and it remembers. Step by step: [tutorial 4](../tutorials/04_RULES_AND_NUMBERS.md).

The window: a toolbar at the top, the sections on the left, the section you chose in the middle, messages at the bottom right.
- **Mod**: **Make new**: pick a kind (Rules, Numbers, Pictures) with **Choose**, then the **Folder name** (letters only: it becomes the folder), the **Name**, the **Author** and where it **Goes in**, and **Make it**. **Recent** lists the mods you opened; **Open another...** opens any mod folder (the one with `mod.json`). With a mod open: its name, version, author, the game versions it's made for and its page title.
- **Settings**: add switches, sliders, choices, headings and notes with the buttons under the list (**Switch**, **Slider**, **Choice**, **Heading**, **Note**); double-click a row or press **Edit** to change it, ▲ and ▼ to move it.
- **Rules**: **Rule** adds one with a form: when, only while (a switch), chance, up to three changes, a status to give, a notice. The list says each rule in words.
- **Statuses**: **Status** adds one with a form: its name and what it does in words (shown when the player points at it), its icon (one of the game's, or **Choose...** a picture you made), how many turns, up to two changes it makes every turn, the game's stats while it is on, a group and letters on the icon.
- **Skills**: **Skill** adds one with a form: its name and words, the menu, cost and what pays it, its target, up to three changes (`enemy.arousal` is the enemy she faces), a status it gives her, a status that greys it out, a cut-in and an icon (**Choose...**), and its line in the battle chat. Both lists say each one in words. [Skills and statuses](SKILLS_AND_STATUSES.md) has every field.
  **Choose...** copies your picture into `assets/<your mod>/`. It refuses any file in the game's folder, other mods' pictures there too (some are made from the game's art): the game's art can't go in a mod.
- **Numbers**: the game's numbers and their new values (**Number** adds one). **Load a game index...** offers the game's names in a list and shows the game's own value.
- **Texts**: a tab per language, each key and its new text (**Text** adds one).
- **Pictures**: switch the pack on, pick the switch that turns it on and off, and **Link** / **Edit** the game's pictures (the same links and edits as the in-game finder, crop included), with a preview of each: the game's picture is read where it is (choose the game in the toolbar), never copied.
- **scmk.json**: the file as it will be saved. You can edit it there too and press **Use this text**.
- **Translate** and **Convert** (under Tools): below.
- **Rigs** (under Scenes): a scene's picture on a skeleton, with its bones, reach circles, motion, a live preview, masks, and import and export. Its own guide comes with the rig docs.
- The toolbar: **New**, **Open**, **Save**, **Check** (mistakes in plain words), **Try it in the game** (saves, copies your mod into the game's mods folder, switches it and SC Mod Kit on, and starts the game: choose the game in the toolbar first, **+** adds its folder), **Make the zip** (`<id>-<version>.zip`, ready to share; it refuses a mod with mistakes). The game list in the toolbar is also what the previews and Translate read the game's words from: the Studio never changes the game's files.
- Where your mod lives: a folder of yours (`Documents/MyMods`, say). The Studio never writes in the game's folder: it refuses to make a mod there, and only **Try it in the game** copies your mod in. A mod you made in the game's `mods` folder before (with the Mod Maker or in the game): copy its folder somewhere of yours and **Open** the copy.

Your mod's `README.txt` (what it does, shown to players in Modifications) is a plain text file in your mod's folder: write it in Notepad.

### Translate
**Translate** (on the left) machine-translates your mod into the game's other languages (Russian, French, Spanish, German, Chinese), on your PC: nothing is sent anywhere.
- What it translates: `README.txt` (into `README.ru.txt` and so on, which players in that language see in Modifications), your page's title, the text, tip and choices of each setting, headings, notes, the notices of your rules, and the names, tooltips and chat lines of your skills and statuses. The numbers, rules and keys themselves are never touched.
- The first time, **Download the models...** gets the free translation models for the languages you ticked (65 to 200 MB each, once).
- With a game chosen in the toolbar, the game's own words are used for its menus, buttons and stats, as players already see them in their language.
- What it wrote is marked "(ML)", like the game's own machine-translated languages, and it never changes a text someone wrote in that language by hand. After you change the English, tick **Make my earlier machine translations again**.
- Changing a setting's English text drops its other languages (they no longer match): translate again.
- Read the result, or ask a player who knows the language: free models get the gist, not every word. The same tool works without the app: [Sharing](SHARING.md#machine-translation-on-your-pc).

### Convert a mod
**Convert** (on the left) is for a mod made with code but without SC Mod Kit, yours or one you maintain. It makes a copy that runs on the kit: the game functions the mod patches become kit hooks, and the numbers and switches at the top of its code become settings on its options page. The mod itself is never changed.
- **The mod's folder**: the one with its `mod.json` and `.rpy` files. **Id for the kit** and **Put the copy in** can stay empty (the mod's name without spaces, and `<folder>_kit` next to the mod).
- **Preview** shows the report: what it would convert, the settings it would make, and what is left to do by hand. **Convert** makes the copy and writes the report next to it (`CONVERT_REPORT.txt`).
- Then put the copy in the game's mods folder instead of the old one, tick SC Mod Kit and the mod, and test it. All the details: [Moving your mod onto the kit](../code/CONVERT.md).

The game index for **Load a game index...**:

```
python -I tools/scmk_game_index.py --game "C:\Games\SaintlyCorruption" --out C:\mods\index
```

Then pick `C:\mods\index\game_index.json`.
