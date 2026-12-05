# Sharing your mod

## Before you share
- **Test it** with a new game and with a save, and with the popular mods switched on too.
- **Check it**: the **Check** of SC Mod Studio or the in-game Mod Maker, or your log (`mod_logs/<id>.txt`) after a start of the game.
- **Write README.txt**: the first lines are what players read in Modifications and on your page. Say what it does, that it needs SC Mod Kit, and which game version you tested.
- **In other languages too** (optional): `README.ru.txt`, `README.fr.txt`, `README.es.txt`, `README.de.txt`, `README.zh-Hans.txt` next to `README.txt`. With SC Mod Kit on, a player who plays in that language sees that file in Modifications and on your page, everyone else sees `README.txt`. A short one is enough: what it does, how to install, and a line saying the full description is in `README.txt`. Use the game's own names for its menus ("Модификации", "Appliquer et redémarrer"...). See [Descriptions in other languages](#descriptions-in-other-languages).
- **Raise the version** in `mod.json` (`0.1.0`, then `0.1.1` for a fix, `0.2.0` for something new).
- **Check mod.json**: `"id"` is your folder's name, and `"needs"` names every mod yours needs by its id, `"SCModKit"` included. SCModStore reads only this file, so a need written anywhere else is one it can't see. See [Numbers and rules](NUMBERS_AND_RULES.md).
- Read the rules of the road in [WHY.md](../WHY.md): credit the game's creator, ask before sharing edits of their art, never share paid content.

## The zip
Players unzip it into the game's `mods` folder, so the zip holds one folder, your mod's:

```
QuickFights-0.1.0.zip
  QuickFights/
    mod.json
    README.txt
    scmk.json
```

SC Mod Studio's **Make the zip** does exactly this. By hand: right-click your mod's folder > Send to > Compressed (zipped) folder.

## Where
Where the game's community shares mods: its Discord, and SCModStore's catalog (ask 0pt1mist). Say in your post:
- it needs **SC Mod Kit**, with a link;
- the game version you tested;
- how to install (unzip into `mods`, tick it and SC Mod Kit in Modifications, Apply and Restart).

## Descriptions in other languages
The game reads one description file per mod and shows it to everyone. Its own help suggests one README with a section per language, so every player scrolls past the others. With SC Mod Kit, give each language its own file instead:

```
QuickFights/
  README.txt          English, and for every language without its own file
  README.ru.txt       Russian players see this one
  README.zh-Hans.txt  Chinese (README.zh.txt works too)
```

- The language codes are the game's: `en`, `ru`, `fr`, `es`, `de`, `zh-Hans`.
- It works for every mod in the Modifications list, built on the kit or not. Without the kit, players see `README.txt`, as before.
- One file with a section per language keeps working as it is.
- A machine translation is better than none, but say so on its first line ("Machine translated, corrections welcome"), so a player who knows the language can send you a better one. The game does the same: its Russian, Spanish, French and German are marked "(ML)" in its language list.

### Machine translation on your PC
In SC Mod Studio: **Translate** ([SC Mod Studio](MOD_STUDIO.md#translate)). Without the app, `tools/scmk_translate.py` (in the modder download) translates your `README.txt`, your `translation/en/mod_<id>.json` and the texts of your `scmk.json` into the game's languages, offline:

```
python -m pip install ctranslate2 sentencepiece
python tools/scmk_translate.py --setup ru,fr,es,de,zh-Hans
python tools/scmk_translate.py --mod C:\mods\QuickFights --game "C:\Games\SaintlyCorruption"
```

- `--setup` downloads the free Argos Translate models once (65 to 200 MB a language). Translating sends nothing anywhere.
- With `--game`, the game's own words are used for its menus, buttons and stats ("Apply and Restart" becomes the game's «Применить и перезапустить»), and the kit's for its window (Keys, Options). Names, `{placeholders}`, file names, keys like F5 and version numbers stay as they are.
- Your own words: `translation/glossary.json`, for example `{"viewer": {"ru": "просмотрщик", "fr": "visionneuse"}}`.
- It writes `README.<lang>.txt` with an "(ML)" first line, and only the texts a language doesn't have yet. A file or a text someone wrote by hand is never replaced. `--force` makes its own again after you change the English.
- Read what it wrote. Free models get the gist right but not every word: a player who knows the language can fix it in minutes.
- Known weak spots: the free German model writes nouns in lowercase ("das spiel"), and Chinese is the roughest of the five. Russian, French and Spanish read best.

## After a game update
Your pictures, numbers and texts may have changed in the game. Test again; then raise `"game"` in `mod.json`. Coders can compare two game versions with `tools/scmk_update_check.py`.
