# Getting started

From nothing to a released mod. You need the game (0.15 or newer), SC Mod Kit, a text editor, Python 3 for the tools, and git if you want the release tool.

Only replacing pictures? You need none of this: see "Picture-only mods" at the top of [API.md](API.md).

## 1. Make your mod from the template

1. Copy `template/MyMod` to a folder of your own, for example `C:\mods\Lewdbell` (one git repo per mod is handy).
2. Rename:
   - the folder;
   - `"MyMod"` in `scmk.register(...)`, which must equal the folder name;
   - `"name"` in `mod.json`;
   - `translation/en/mod_MyMod.json`;
   - `assets/MyMod/`;
   - every `mymod_` / `MYMOD` name in the `.rpy` files.

   Everything in `init python` shares one namespace with the game and all other mods, so a unique prefix is not optional.
3. Write what your mod does in `README.txt`. The game's Modifications menu shows it.

## 2. Try it in the game

1. Put your mod folder and `SCModKit` in the game's `mods` folder.
2. Modifications: tick SC Mod Kit and your mod, then Apply and Restart.
3. Pick your mod in Modifications and press **Options**: your page is there. F6 says hello.
4. Your log is `mod_logs/<YourId>.txt` in the game folder. Errors are there too.

Change something, restart the game (delete your `.rpyc` files if a change doesn't show).

## 3. Test it in a throwaway copy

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

Screenshots go in `C:\temp\mytest\out`. Add `--mod` for other popular mods to test with them. Steps are listed in `tools/scmk_test/zz_scmk_test.rpy`.

Note: the game loads no mods for Ren'Py's "lint", so lint can't check a mod. The test runner does.

## 4. Release it

Commit, set `"version"` in `mod.json`, then:

```
pwsh tools/scmk_release.ps1 -Repo C:\mods\Lewdbell -Tag v1.0.0 -Message "First version"
```

This tags the commit and builds `Lewdbell<tag>.zip` from the tag, with one `Lewdbell` folder ready to unzip into `mods`.

- `-Pack img -Rpa lewdbell_img.rpa` also builds a zip with those folders inside an archive.
- Files for content only some builds of the game have can be locked to that content with `scmk_pack.py lock` (see [API.md](API.md), "Content only some builds have").

## 5. When the game updates

```
python -I tools/scmk_update_check.py --old "C:\Games\SC-0.15-extracted" --new "C:\Games\SC-0.16-extracted" --mod C:\mods\Lewdbell
```

It lists what the new game removed or changed that your mod uses: hooked functions, labels, gallery entries, files it names, and pictures it replaces. The game folders must be extracted (readable `.rpy`). Then test with the runner again.

## Before you share it

Read the rules of the road in [WHY.md](WHY.md): credit, permission for the creator's art, no reposting paid content, your files under your own folder, test with other popular mods, say which game version you tested.
