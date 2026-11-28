# Getting started (coded mods)

From nothing to a released mod with code. You need the game (0.15 or newer), SC Mod Kit, a text editor, Python 3 for the tools, and git if you want the release tool.

Pictures, texts, numbers or simple rules? You may need no code at all: see [Start here](../START_HERE.md). New to Python and Ren'Py? Do the [tutorial](TUTORIAL.md) first.

## 1. Make your mod from a template

Pick the template closest to your idea:

| Template | For |
|---|---|
| `MyMod` | anything: a settings page, a key, texts, a commented hook |
| `MyPictures` | a picture pack, with an in-game on/off switch |
| `MyTweak` | a gameplay tweak: sliders and one hook |
| `MyTranslation` | fixing the game's texts in a language, or translating other mods |
| `MyAddon` | an add-on for another mod (example: Raise Arms) |
| `NoCodeRules`, `NoCodeBalance`, `NoCodePictures` | no code: only `scmk.json` (see [Start here](../START_HERE.md)) |

Make your mod from it with the generator. It copies the template and renames everything for you:

```
python -I tools/scmk_new.py Lewdbell --from MyTweak --author "your name" --out C:\mods
```

It changes the folder, the id in `scmk.register`, the shown name, the author, the code prefix (`mymod_` → `lewdbell_`, `MYMOD` → `LEWDBELL`), file names, `assets/<id>/` and the translation files. Everything in `init python` shares one namespace with the game and all other mods, which is why the prefix matters.

Then write what your mod does in `README.txt`. The game's Modifications menu shows it, and your tab in the kit window starts with it. Players in other languages see `README.<lang>.txt` when you add one (`README.ru.txt`, `README.zh-Hans.txt`...): see [Sharing](../nocode/SHARING.md#descriptions-in-other-languages).

## 2. Find what to change
- **An event** may already say when it happens: [Events](EVENTS.md) (orgasm, new day, battle start and end ...).
- **Otherwise hook** the game's function: [Hooks](HOOKS.md). Where things are: [Game reference](GAME_REFERENCE.md).
- **Your game index** lists everything your copy of the game has (classes and their methods, statuses with their keys, numbers, labels, screens):
  ```
  python -I tools/scmk_game_index.py --game "C:\Games\SaintlyCorruption" --out C:\mods\index
  ```
  It describes your own copy of the game: keep it for yourself.
- **Every function of the kit**: [the reference](../reference/API_REFERENCE.md); by topic: [API.md](API.md).

## 3. Try it in the game

1. Put your mod folder and `SCModKit` in the game's `mods` folder.
2. Modifications: tick SC Mod Kit and your mod, then Apply and Restart.
3. Pick your mod in Modifications and press **Options**: your page is there.
4. Your log is `mod_logs/<YourId>.txt` in the game folder. Errors are there too.

Change something, restart the game (delete your `.rpyc` files if a change doesn't show).

## 4. Test it in a throwaway copy

The test runner starts the real game with your mod in a copy of the game, never touching your saves:

```
python -I tools/scmk_test/scmk_test.py --game "C:\Games\SaintlyCorruption" --work C:\temp\mytest ^
       --mod C:\mods\Lewdbell --steps "shot:menu||open:Lewdbell||shot:page"
```

It prints `report.txt`:
- every mod's version, warnings, settings and keys;
- hooks shared with other mods, and hooks switched off;
- any `traceback.txt`;
- the end of each mod's log.

Screenshots go in `C:\temp\mytest\out`. Add `--mod` for other popular mods to test with them. Steps are listed in `tools/scmk_test/zz_scmk_test.rpy`, among them:
- `start:label` starts a playthrough at a label (write a small label in a test-only mod that sets up what you need);
- `click:x,y` clicks, for windows that wait for the player;
- `index` writes the game index.

Note: the game loads no mods for Ren'Py's "lint", so lint can't check a mod. The test runner does.

## 5. Release it

Commit, set `"version"` in `mod.json`, then:

```
pwsh tools/scmk_release.ps1 -Repo C:\mods\Lewdbell -Tag v1.0.0 -Message "First version"
```

This tags the commit and builds `Lewdbell<tag>.zip` from the tag, with one `Lewdbell` folder ready to unzip into `mods`.

Before a release, `python tools/scmk_translate.py --mod C:\mods\Lewdbell --game "C:\Games\SaintlyCorruption"` can machine-translate your README and texts into the game's languages, offline ([Sharing](../nocode/SHARING.md#machine-translation-on-your-pc)).

- `-Pack img -Rpa lewdbell_img.rpa` also builds a zip with those folders inside an archive.
- Files for content only some builds of the game have can be locked to that content with `scmk_pack.py lock` (see [API.md](API.md), "Content only some builds have").
- No git? Zip the folder by hand, one `<YourId>` folder inside: [Sharing](../nocode/SHARING.md).

## 6. When the game updates

```
python -I tools/scmk_update_check.py --old "C:\Games\SC-0.15-extracted" --new "C:\Games\SC-0.16-extracted" --mod C:\mods\Lewdbell
```

It lists what the new game removed or changed that your mod uses: hooked functions, labels, gallery entries, files it names, and pictures it replaces. The game folders must be extracted (readable `.rpy`). Then test with the runner again.

## When something goes wrong
See [Troubleshooting](../TROUBLESHOOTING.md). The game's own names (heroine, statuses, skills, battles, scenes) are in [GAME_REFERENCE.md](GAME_REFERENCE.md). Words you don't know: the [glossary](../GLOSSARY.md).

## Before you share it

Read the rules of the road in [WHY.md](../WHY.md): credit, permission for the creator's art, no reposting paid content, your files under your own folder, test with other popular mods, say which game version you tested.
