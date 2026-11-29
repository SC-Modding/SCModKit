# Moving your mod onto the kit

Already have a mod that works without the kit? `tools/scmk_convert.py` makes a copy of it that runs on the kit. It changes the plumbing and leaves what your mod does alone. Your own mod is never changed.

```
python -I tools/scmk_convert.py C:\mods\MyOldMod
```

It writes the copy to `C:\mods\MyOldMod_kit\MyOldMod`, and `CONVERT_REPORT.txt` next to it, which lists every change and what is left for you. Line numbers in the report are the copy's. Want to see the report first? Add `--report-only`: nothing is written. Without the command line: the desktop Mod Maker's **Convert a mod...** does the same, with a Preview button ([The Mod Maker](../nocode/MOD_MAKER.md#convert-a-mod)).

| Option | What it does |
|---|---|
| `--id MyOldMod` | The mod's id for the kit. Default: the name in `mod.json` without spaces, else the folder's name. |
| `--prefix myoldmod` | The start of every name the converter adds. Default: the id in lowercase. |
| `--out C:\somewhere` | Where to write the copy. It must not exist: the converter never writes over a folder. |
| `--report-only` | Print the report, write nothing. |

## What it converts

**Game functions you patched by hand become [hooks](HOOKS.md).** Most mods patch a game function the same way: they keep the original, write their own function, and put it in its place.

```python
_mymod_keep = Hero.apply_status

def _mymod_apply(self, status):
    result = _mymod_keep(self, status)
    ...
    return result

Hero.apply_status = _mymod_apply
```

The copy has:

```python
# the kit keeps the original Hero.apply_status (scmk_convert)

def _mymod_apply(original, self, status):
    result = original(self, status)
    ...
    return result

if MYOLDMOD_KIT: MYOLDMOD.wrap(Hero, "apply_status", _mymod_apply)
```

What you gain: your patch and other mods' patches on the same function all run, in an order the kit shows. An error in your patch switches off only that patch, with a notice, instead of the game. After a game update, `scmk_update_check.py` tells you if the function moved.

It does the same for the game's own functions (`_keep = some_function` then `def some_function(...)`): your function gets your prefix and becomes a hook on `store.some_function`.

It leaves a patch alone when changing it could change what your mod does: when the saved original is used somewhere else too, or when your function is also called directly. The report lists those, with how to make them hooks by hand.

**Numbers and switches at the top of your code become settings.** In an init python block, lines like these:

```python
MYMOD_COST = 20          # willpower it takes
MYMOD_RATE = 0.5
MYMOD_ON = True
```

become rows on your mod's options page (Modifications > your mod > Options): sliders for numbers, switches for True/False. Your value is the default and your comment is the row's tip.

- A value your code only reads while playing (inside a function) applies at once.
- A value your code reads when the game starts is marked "after restart" on the page.

The converter guesses each row's label and range. Check them in `<prefix>_00_kit.rpy`, and change them freely.

**A new file, `<prefix>_00_kit.rpy`.** It registers your mod with the kit (name, version and author from `mod.json`) and holds the options page. Without the kit, the mod still loads with your own values, and its hooks stay off. The player gets one notice: install SC Mod Kit.

## What it only reports
These need a decision from you. The report says where each one is and how to do it with the kit:

- **`persistent.` values:** a setting on the options page (`MOD.get`), or save data (`MOD.save_get` / `MOD.save_set`, never breaks a save when your mod is removed).
- **Keys** (`config.keymap`, `renpy.Keymap`): `MOD.key`. The player can change them, and two mods never take the same key.
- **Ren'Py callbacks** (`config.*_callbacks`): `MOD.every_interaction`, or an [event](EVENTS.md).
- **Paths to the mods folder:** `MOD.asset`, `MOD.image`, `MOD.loadable`. They find your files wherever the player put the mod.
- **Texts through `Translate.get_value`:** `MOD.add_text` and `MOD.text` for your own texts, `MOD.game_texts` for texts the game looks up.
- **Compiled scripts without their `.rpy`:** they can't be converted.

## Then
1. Read the changes in the copy: search for `scmk_convert`, `.wrap(` and `_setting(`.
2. Put the copy in the game's `mods` folder instead of the old one. Tick SC Mod Kit and your mod, Apply and Restart. Open your mod's Options and test what it does.
3. Do what the report lists, as much as you like. Each item is optional, the mod runs without them.
4. Raise the version in `mod.json`, and say in your post that it needs SC Mod Kit.

The converter reads your init python blocks with Python's own parser, and checks the converted blocks still parse before it writes anything. It can't test what your mod does: that's step 2.
