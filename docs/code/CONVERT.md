# Moving your mod onto the kit

Already have a mod that works without the kit? `tools/scmk_convert.py` makes a copy of it that runs on the kit. It changes the plumbing and leaves what your mod does alone. Your own mod is never changed. The easiest way is SC Mod Studio's **Convert**, change by change: [tutorial 11](../tutorials/11_MOVE_ONTO_THE_KIT.md) walks through it with an example. This page is every rule the converter follows.

```
python -I tools/scmk_convert.py C:\mods\MyOldMod
```

It writes the copy to `C:\mods\MyOldMod_kit\<id>`, and `CONVERT_REPORT.txt` next to it, which lists every change (each with an id like `hook-1`) and what is left for you. Line numbers in the report are the copy's. The copy's folder is named after your mod's id, so its `mod.json` id and its folder match, as SC Mod Kit and SCModStore expect. When a line the converter can't rewrite names your old folder (an `image` statement, a screen, an f-string), the copy keeps the old folder name so that line still works, and the report lists those lines.

The converter leaves alone any `init python` block that runs before its own file (`init -899` or earlier, `python early`): its helpers don't exist yet there. The report lists such blocks. A mod that already registers with the kit (`scmk.register`) is refused: there's nothing to convert. Want to see the report first? Add `--report-only`: nothing is written. Without the command line: SC Mod Studio's **Convert** does the same, change by change ([SC Mod Studio](../nocode/MOD_STUDIO.md#convert-a-mod)).

| Option | What it does |
|---|---|
| `--id MyOldMod` | The mod's id for the kit. Default: the `"id"` your `mod.json` already has, else its name without spaces, else the folder's name. Keep an id you have: saves, other mods' needs and mod sets know your mod by it. |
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

**Persistent values the player sets become settings too.** A value with a plain default that only your own screens change:

```renpy
default persistent.tweak_fast = False

screen tweak_prefs():
    textbutton "Fast" action ToggleField(persistent, "tweak_fast")
```

gets a switch on your options page with the same key, `page.toggle("tweak_fast", "Fast", default=False, at_once=True)`. The player's value stays where it was, and your code that reads `persistent.tweak_fast` works as before. A value your code writes while playing (`$ persistent.tweak_wins += 1`) is data, not a setting: the report lists it, with why.

**Keys become kit keys.** The usual pair:

```python
config.keymap["tweak_toggle"] = ["K_F9"]
config.underlay.append(renpy.Keymap(tweak_toggle=Function(tweak_toggle)))
```

becomes:

```python
if not TESTTWEAK_KIT: config.keymap["tweak_toggle"] = ["K_F9"]
TESTTWEAK.key("tweak_toggle", "K_F9", lambda: renpy.run(Function(tweak_toggle)), label="Toggle") if TESTTWEAK_KIT else config.underlay.append(renpy.Keymap(tweak_toggle=Function(tweak_toggle)))
```

With the kit, the key is on the kit's Keys page: the player can change it, and two mods never take the same key. Without the kit, it works as before. One difference: the kit runs the key's action and drops what it returns, so an action that ends the interaction by returning a value (`Return()`) doesn't end it from a kit key as it does from `renpy.Keymap`; call what you need in the action instead. A pair with several keys, or whose name is used anywhere else (a screen's `key "tweak_toggle"` statement needs the keymap entry), is left as it is and reported. So is a line holding more than one statement, and anything inside a `for` or `while` loop.

**Ren'Py callbacks become kit events** where the kit uses the same list, so they run at the same moment:

| Your line | With the kit |
|---|---|
| `config.start_interact_callbacks.append(f)` | `MOD.every_interaction(f)` |
| `config.after_load_callbacks.append(f)` | `MOD.on("game_load", lambda e: f())` |
| `config.label_callbacks.append(f)` | `MOD.on("label", lambda e: f(e.label, False))`, only when `f` never uses its second argument (`abnormal`, which the kit's event doesn't give) |

An error in one then switches off only that one, with a notice. Without the kit, the line runs as before. A callback your code also handles through that list elsewhere (`config.start_interact_callbacks.remove(f)`) is left as it is.

**Your mod's folder name works under any name.** Players often unzip a mod into another folder (a download named `MyMod-main`). A constant or a path naming your folder:

```python
TWEAK_FOLDER = "Tweak-1.0"
tweak_pic = os.path.join(config.basedir, "mods", "Tweak-1.0", "pic.png")
```

becomes `testtweak_folder("TestTweak")`: the folder the player put the mod in (`MOD.folder`), or the copy's own folder without the kit. A path written as one literal, `"mods/Tweak-1.0/pic.png"`, becomes `("mods/" + testtweak_folder("TestTweak") + "/pic.png")`, in brackets so a `.split()` or a slice after it still works on the whole path. Literals with a prefix (`f"..."`, `r"..."`) are left as they are.

**Plain texts become translatable.** `renpy.notify("Willpower drained")` in your Python, and `text "..."` / `textbutton "..."` lines in your screens, become `testtweak_t("willpower_drained", "Willpower drained")`. The copy gets `translation/en/mod_<id>.json` with every one of them:

```json
{
  "fast": "Fast",
  "tweak_options": "Tweak options",
  "willpower_drained": "Willpower drained"
}
```

If your mod already has that file, its texts stay and the new keys are added beside them (a new key never takes one of yours). A translator adds `translation/ru/mod_<id>.json` with the same keys, and the player sees them in Russian. Keep the `en` file with your mod: the game reads the other languages only when it's there. Texts with `[` `]`, `{` `}`, `%` or `\`, f-strings and say statements (dialogue, which the game's own translation handles) are left as they are.

**`mod.json` becomes format 1**, the one SC Mod Kit and SCModStore both read:

```json
{
  "schema_version": 1,
  "id": "TestTweak",
  "name": "Test Tweak",
  "version": "1.0",
  "author": "someone",
  "game": ">=0.15",
  "needs": {"SCModKit": ">=0.9.20"}
}
```

Fields it doesn't know are kept, and needs you had stay. A version that isn't digits and dots (`v1.2-beta`) becomes `1.0.0`, and the report says to set yours. Format 1 needs an author: without one in your `mod.json`, the copy keeps your `mod.json` as it was (a format 1 file without an author would be ignored), and the report says to add one and run the converter again.

**A new file, `<prefix>_00_kit.rpy`.** It registers your mod with the kit (name, version and author from `mod.json`) and holds the options page, and the small helpers `<prefix>_folder` and `<prefix>_t` when the copy uses them. Without the kit, the mod still loads with your own values, keys, callbacks and texts; its hooks and its options page stay off. The player gets one notice: install SC Mod Kit.

## What it only reports
These need a decision from you. The report says where each one is and how to do it with the kit:

- **`persistent.` values your code writes while playing:** save data (`MOD.save_get` / `MOD.save_set`, never breaks a save when your mod is removed) if it belongs to one playthrough, or keep it persistent if it belongs to every playthrough.
- **Keys of other shapes** (a lone `config.keymap` entry, a screen's `key` statement): `MOD.key`.
- **Other Ren'Py callbacks** (`interact_callbacks`, `periodic_callbacks`, `start_callbacks`, a label callback that uses `abnormal`): `MOD.every_interaction`, or an [event](EVENTS.md).
- **Other paths to the mods folder** (a search over `mods`, `open()` on a file): `MOD.asset`, `MOD.image`, `MOD.loadable`, `MOD.read`. Moving your files under `assets/<id>/` and reading them through the game is a change of how they're opened, so it's yours to make.
- **Texts through `Translate.get_value`:** `MOD.add_text` and `MOD.text` for your own texts, `MOD.game_texts` for texts the game looks up.
- **Compiled scripts without their `.rpy`:** they can't be converted.

## For tools
`scmk_convert.convert(folder, out=None, mod_id=None, prefix=None, write=True, skip=None)` returns the converter and the copy's folder. `c.changes` lists every change: `id`, `kind` (`hook`, `setting`, `persistent`, `key`, `callback`, `folder`, `text`, `mod.json`), `where`, `plain`, `before`, `after`, `applied`. The ids are the same between a preview (`write=False`) and a write, so `skip={"hook-1", ...}` leaves exactly those as they were. A change's `where` is `(file, [line indexes])` in your original file, counted from 0, while the report shows the copy's line numbers, counted from 1. SC Mod Studio's Convert uses this.

## Then
1. Read the changes in the copy: the report lists each one, and in the code search for `scmk_convert`, `.wrap(`, `_setting(`, `.key(`, `_folder(` and `_t(`.
2. Put the copy in the game's `mods` folder instead of the old one (its folder may have a new name: remove the old folder). Tick SC Mod Kit and your mod, Apply and Restart. Open your mod's Options and the kit's Keys page, and test what it does.
3. Do what the report lists, as much as you like. Each item is optional, the mod runs without them.
4. Raise the version in `mod.json` (it already says it needs SC Mod Kit), and say so in your post.

The converter reads your init python blocks with Python's own parser, and checks the converted blocks still parse before it writes anything. The `text` and `textbutton` lines it changes in your screens aren't Python, so the game checks those when it starts. It can't test what your mod does: that's step 2.
