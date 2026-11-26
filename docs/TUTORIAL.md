# Tutorial: your first mod

We'll make **Second Wind**: after an orgasm in battle the heroine catches her breath and gets some stamina back, with a slider for how much. It takes about an hour, and you need no modding experience. The finished mod is in `examples/SecondWind` if you want to compare.

You'll learn:
- making a mod from a template;
- changing what the game does with a hook;
- adding a setting;
- testing in a throwaway copy of the game;
- releasing it.

## 0. What you need
- **Saintly Corruption** 0.15 or newer, on PC.
- **SC Mod Kit**:
  - the player download (the `SCModKit` folder) goes in the game's `mods` folder;
  - the modder download (this repo) goes anywhere, for example `C:\modkit`.
- **Python 3** from python.org, for the tools. In a terminal, `python --version` should answer.
- A text editor (Notepad works; VS Code is nicer).
- Optional, for the last step: **git**.

In the commands below, change `C:\modkit` and `C:\Games\SaintlyCorruption` to where yours are.

## 1. Make the mod from a template
Our idea changes a game rule with a setting, so `MyTweak` fits:

```
cd C:\modkit
python -I tools/scmk_new.py SecondWind --from MyTweak --author "your name" --out C:\mods
```

You now have `C:\mods\SecondWind` with `mod.json`, `README.txt` and `secondwind_10.rpy`. Every name is already changed to yours:
- the id `SecondWind`;
- the name "Second Wind";
- the code prefix `secondwind_` / `SECONDWIND`.

The id is the folder name. Keep it short, with letters only.

## 2. Find what to change in the game
We want to act when the heroine has an orgasm. [GAME_REFERENCE.md](GAME_REFERENCE.md) says:
- every status she gets goes through `apply_status`, and we hook `Hero.apply_status`;
- an orgasm gives her `orgasm_status`;
- `hero.stamina` is her stamina. Setting it is safe, because the game keeps it between 0 and her maximum.

So: after `apply_status`, if the status is the orgasm one and it's the heroine, add stamina.

## 3. Write the code
Open `secondwind_10.rpy`. Replace the function `secondwind_apply_status` and the setup with:

```python
        def secondwind_apply_status(original, self, status):
            applied = original(self, status)                  # let the game do its part first
            if SECONDWIND.get("secondwind_on") and self is hero and status.key == orgasm_status.key:
                self.stamina += SECONDWIND.get("secondwind_stamina")
            return applied

        @SECONDWIND.init
        def secondwind_setup():
            page = SECONDWIND.settings("Second Wind")
            page.toggle("secondwind_on", "Second wind after an orgasm", default=True, at_once=True,
                        tip="After an orgasm in battle she gets some stamina back.")
            page.section("How much", show_if="secondwind_on")
            page.slider("secondwind_stamina", "Stamina back", 0, 300, step=25, default=100,
                        show_if="secondwind_on", at_once=True,
                        tip="Stamina is her health in battle. She can't go over her maximum.")
            SECONDWIND.wrap(Hero, "apply_status", secondwind_apply_status)
```

What each part does:
- `original(self, status)` runs the game's own `apply_status`, and any other mod's change to it. Always call it, unless you mean to replace the game's behaviour.
- `SECONDWIND.get(...)` reads the setting each time, so changes apply at once (`at_once=True`).
- `page.toggle`, `page.section` and `page.slider` build your page in the kit window. `tip` is the line shown while the mouse is on the row.
- `SECONDWIND.wrap(...)` adds your hook. Other mods' hooks on the same function still run.
- `@SECONDWIND.init` runs the setup now. If it fails, only your mod is switched off, with a notice.

Then write what the mod does in `README.txt`. Its second paragraph is what players read on your page and in Modifications.

## 4. Try it in the game
1. Copy `C:\mods\SecondWind` into the game's `mods` folder.
2. In the game: Modifications, tick **SC Mod Kit** and **Second Wind**, then Apply and Restart.
3. Pick Second Wind in Modifications. The **Options** button opens your page.

![The Options button in Modifications](img/tutorial_modmenu.jpg)

![Second Wind's page in the kit window](img/tutorial_page.jpg)

Your log is `mod_logs\SecondWind.txt` in the game folder. Write to it with `SECONDWIND.log("...")` to see what happens.

## 5. Test it without touching your game
The test runner copies the game once, runs it with your mod, and reports:

```
python -I tools/scmk_test/scmk_test.py --game "C:\Games\SaintlyCorruption" --work C:\temp\swtest --mod C:\mods\SecondWind ^
       --steps "set:store.hero = Hero(); hero.stamina = 500||set:hero.apply_status(orgasm_status)||log:hero.stamina||open:SecondWind||shot:page"
```

It makes a heroine, gives her an orgasm and logs her stamina. Expect `hero.stamina = 600`: 500 plus the default 100. The report also shows any warning, and `C:\temp\swtest\out\page.png` is your page.

The **Mods** tab of the kit window lists your mod and its version:

![The Mods tab](img/tutorial_mods.jpg)

Test with other popular mods too: add another `--mod` for each.

## 6. Count something across a playthrough (optional)
Want to know how many times she got her second wind in this playthrough? Use the kit's save data. It only takes plain values, so a save never breaks when your mod is removed:

```python
SECONDWIND.save_set("count", SECONDWIND.save_get("count", 0) + 1)
```

## 7. Release it
In the mod folder, start git once, then commit:

```
cd C:\mods\SecondWind
git init
git add -A
git commit -m "Second Wind 0.1.0"
```

Then tag and zip it:

```
pwsh C:\modkit\tools\scmk_release.ps1 -Repo C:\mods\SecondWind -Tag v0.1.0 -Message "First version"
```

The zip has one `SecondWind` folder, ready to unzip into `mods`. For the next version, raise `"version"` in `mod.json`, commit, and tag again.

## 8. Before you share it
Read the rules of the road in [WHY.md](WHY.md):
- credit the game's creator;
- ask before shipping edits of their art;
- never repost paid content;
- say which game version you tested.

When the game updates, `tools/scmk_update_check.py` tells you what your mod uses that changed.

## Where next
- [RECIPES.md](RECIPES.md): short answers for common tasks.
- [API.md](API.md): everything the kit can do.
- [TROUBLESHOOTING.md](TROUBLESHOOTING.md): when something goes wrong.
- The other templates: pictures, translations, add-ons for other mods.
