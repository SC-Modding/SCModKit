# Tutorial: your first mod

We'll make **Second Wind**: after an orgasm in battle the heroine catches her breath and gets some stamina back, with a slider for how much. First without code (10 minutes), then the same mod in code (about an hour), so you see what code adds. The finished mods are `examples/SecondWindNoCode` and `examples/SecondWind`.

You'll learn:
- making a mod and trying it in the game;
- settings players can change;
- reacting to something in the game (an event);
- how Python code in a mod is laid out;
- testing in a throwaway copy of the game, and sharing.

## 0. What you need
- **Saintly Corruption** 0.15 or newer, on PC.
- **SC Mod Kit**: the player download (the `SCModKit` folder) in the game's `mods` folder; the modder download (this repo) anywhere, for example `C:\modkit`.
- A text editor. Notepad works for part 1. For part 2, VS Code (free) shows the spaces at the start of lines, which matter in Python.
- For part 2's tools: **Python 3** from python.org. In a terminal, `python --version` should answer.

In the commands below, change `C:\modkit` and `C:\Games\SaintlyCorruption` to where yours are.

---

# Part 1: without code

## 1. Make the mod
In the game: Modifications > SC Mod Kit > **Options**, Game page, switch on **I make mods**. On the new **Make mods** tab: Kind **Rules**, Name `Second Wind`, your name, **Make it and restart**.

(Or by hand: copy `template/NoCodeRules` to the game's `mods` folder as `SecondWind`, and in its three files change `NoCodeRules` to `SecondWind`, `nocoderules` to `secondwind` and `No Code Rules` to `Second Wind`. SC Mod Studio or `python -I tools/scmk_new.py SecondWind --from NoCodeRules` do the same.)

## 2. Look at scmk.json
Open `mods/SecondWind/scmk.json`:

```json
{
  "game": ">=0.15",
  "title": "Second Wind",
  "settings": [
    {"toggle": "secondwind_on", "label": "Stamina back after an orgasm", "default": true, "tip": "..."},
    {"section": "How much", "show_if": "secondwind_on"},
    {"slider": "secondwind_stamina", "label": "Stamina back", "min": 0, "max": 300, "step": 25, "default": 100,
     "show_if": "secondwind_on", "tip": "..."}
  ],
  "rules": [
    {"on": "orgasm", "if": "secondwind_on", "add": {"stamina": "$secondwind_stamina"}}
  ]
}
```

- `settings` builds the page players see: a switch, a heading, a slider.
- The rule: **on** an orgasm, **if** the switch is on, **add** the slider's value to her **stamina**.

That's the whole mod. Change the label to `Second wind after an orgasm`, save, and restart the game.

## 3. Try it
Modifications > Second Wind > **Options**: your page.

![The Options button in Modifications](../img/tutorials/t01_modmenu.jpg)

![Second Wind's page in the kit window](../img/tutorial_page.jpg)

Play a battle until she has an orgasm: her stamina goes up by the slider's value. Your log, `mod_logs/SecondWind.txt` in the game folder, says what the mod set up, and any mistake in `scmk.json` with its line.

Every part of `scmk.json` is in [Numbers and rules](../nocode/NUMBERS_AND_RULES.md). Many mods never need more.

---

# Part 2: the same mod in code

Code can do what `scmk.json` can't: any condition, any change, new screens, the game's functions themselves. Here we write Second Wind again, in Python, to learn how.

## 4. Make it from a template
Remove the part 1 folder (or make this one under another name), then:

```
cd C:\modkit
python -I tools/scmk_new.py SecondWind --from MyTweak --author "your name" --out C:\mods
```

You get `C:\mods\SecondWind` with `mod.json`, `README.txt` and `secondwind_10.rpy`. `mod.json` says who your mod is and what it needs (`"game": ">=0.15"`, `"needs": {"SCModKit": ">=0.3"}`): SC Mod Kit and SCModStore both read it. Every name is already yours:
- the id `SecondWind` (the folder's name);
- the name "Second Wind";
- the code prefix `secondwind_` / `SECONDWIND`.

## 5. How a mod's code is laid out
Open `secondwind_10.rpy`. Python reads the **spaces at the start of each line** to know what belongs to what:

```python
init 10 python:                          # 0 spaces: runs while the game starts, after the kit (init -900)

    if "scmk" in globals():              # 4 spaces: inside init. Only if SC Mod Kit is there,
        SECONDWIND = scmk.register(...)  # 8 spaces: inside the if   so the game still starts without it
```

- Always spaces, never tabs, 4 per level.
- A line ending with `:` opens a block; the lines after it go 4 spaces further in.
- A mistake in the spaces stops the game at start with an error that names the file and line.
- Everything in `init python` shares one big namespace with the game and every mod. That's why all your names start with `secondwind_` or `SECONDWIND`: a name like `power` or `_p` could replace one of the game's.

## 6. Write the code
Replace everything inside `if "scmk" in globals():` with:

```python
        SECONDWIND = scmk.register("SecondWind", version="0.2.0")

        def secondwind_after_orgasm(e):
            if not SECONDWIND.get("secondwind_on"):
                return
            e.hero.stamina += SECONDWIND.get("secondwind_stamina")

        @SECONDWIND.init
        def secondwind_setup():
            page = SECONDWIND.settings("Second Wind")
            page.toggle("secondwind_on", "Second wind after an orgasm", default=True, at_once=True,
                        tip="After an orgasm in battle she gets some stamina back.")
            page.section("How much", show_if="secondwind_on")
            page.slider("secondwind_stamina", "Stamina back", 0, 300, step=25, default=100,
                        show_if="secondwind_on", at_once=True,
                        tip="Stamina is her health in battle. She can't go over her maximum.")
            SECONDWIND.on("orgasm", secondwind_after_orgasm)
```

What each part does:
- `scmk.register(...)` tells the kit about your mod and gives you its **handle**, `SECONDWIND`. The game versions it's made for come from `mod.json`'s `"game"`: players on older ones get a warning.
- `secondwind_after_orgasm(e)` is your function. The kit calls it after each orgasm of the heroine. `e` is the **event**: `e.hero` is the heroine. ([All events](EVENTS.md).)
- `SECONDWIND.get(...)` reads a setting each time, so changes apply at once (`at_once=True`).
- `@SECONDWIND.init` runs the setup now. If it fails, only your mod is switched off, with a notice; the game goes on.
- `page.toggle`, `page.section`, `page.slider` build the same page as in part 1.
- `SECONDWIND.on("orgasm", ...)` is part 1's rule: "on orgasm, call my function".

Then write what the mod does in `README.txt`. Its second paragraph is what players read on your page and in Modifications.

## 7. Try it in the game
1. Copy `C:\mods\SecondWind` into the game's `mods` folder.
2. Modifications: tick **SC Mod Kit** and **Second Wind**, Apply and Restart.
3. Pick Second Wind in Modifications; **Options** opens your page.

Your log is `mod_logs/SecondWind.txt`. Write to it with `SECONDWIND.log("...")` to see what happens.

## 8. Test it without touching your game
The test runner copies the game once, runs it with your mod, and reports:

```
python -I tools/scmk_test/scmk_test.py --game "C:\Games\SaintlyCorruption" --work C:\temp\swtest --mod C:\mods\SecondWind ^
       --steps "set:store.hero = Hero(); hero.stamina = 500||set:hero.apply_status(orgasm_status)||log:hero.stamina||open:SecondWind||shot:page"
```

It makes a heroine, gives her an orgasm and logs her stamina: expect `hero.stamina = 600` (500 plus the default 100). The report also shows any warning, and `C:\temp\swtest\out\page.png` is your page.

The kit window's **Mods** tab lists your mod and its version:

![The Mods tab](../img/tutorial_mods.jpg)

Test with other popular mods too: add a `--mod` for each.

## 9. Count across a playthrough (optional)
How many second winds in this playthrough? Save data goes with the save file. It only takes plain values, so a save never breaks when your mod is removed:

```python
SECONDWIND.save_set("count", SECONDWIND.save_get("count", 0) + 1)
```

## 10. When there's no event for it
Events cover common moments. For anything else, hook the game's own function: your function runs around it every time the game calls it.

```python
        def secondwind_apply_status(original, self, status):
            applied = original(self, status)           # the game does its part first
            if self is hero and status.key == orgasm_status.key and SECONDWIND.get("secondwind_on"):
                self.stamina += SECONDWIND.get("secondwind_stamina")
            return applied
        SECONDWIND.wrap(Hero, "apply_status", secondwind_apply_status)
```

That's what the `orgasm` event does inside the kit. Finding the function to hook: [Game reference](GAME_REFERENCE.md), your game index, and [Hooks](HOOKS.md).

## 11. Release it
In the mod folder, start git once, then commit:

```
cd C:\mods\SecondWind
git init
git add -A
git commit -m "Second Wind 0.2.0"
```

Then tag and zip it:

```
pwsh C:\modkit\tools\scmk_release.ps1 -Repo C:\mods\SecondWind -Tag v0.2.0 -Message "First version"
```

The zip has one `SecondWind` folder, ready to unzip into `mods`. For the next version, raise `"version"` in `mod.json` and in `scmk.register`, commit, and tag again. (No git? Zip the folder by hand: [Sharing](../nocode/SHARING.md).)

## 12. Before you share it
Read the rules of the road in [WHY.md](../WHY.md):
- credit the game's creator;
- ask before shipping edits of their art;
- never repost paid content;
- say which game version you tested.

When the game updates, `tools/scmk_update_check.py` tells you what your mod uses that changed.

## Where next
- [Battle Journal](../tutorials/06_BATTLE_JOURNAL.md): a bigger mod with a key, a button on the map, its own window and save data.
- [Getting started](GETTING_STARTED.md): templates, tools and the release, in order.
- [Events](EVENTS.md), [Hooks](HOOKS.md), [Screens](SCREENS.md), [How a mod loads](LIFECYCLE.md).
- [The kit by topic](API.md) (a table of common tasks at the top), and the [full reference](../reference/API_REFERENCE.md).
- [Troubleshooting](../TROUBLESHOOTING.md).
