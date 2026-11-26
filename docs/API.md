# SC Mod Kit API (0.1.0)

## Picture-only mods: no code needed

If your mod only replaces pictures, you don't need the kit or any code. The game puts every enabled mod folder on its search path, so a file in your mod with the same path as the game's file replaces it:

```
mods/MyPics/
  mod.json                                  {"name": "My Pics", "version": "1.0", "author": "you"}
  README.txt                                shown as the description in Modifications
  images/scenes/battle/attack_0_25.png      replaces the game's picture
```

Two optional extras:
- **Version warning:** to warn players when the game updates and your pictures may no longer match, add one small `.rpy` (your mod then also shows on the kit's Mods tab):
  ```python
  init 10 python:
      MYPICS = scmk.register("MyPics", version="1.0", game="==0.15")
  ```
- **On/off switch:** to let players switch your pictures in the game without unticking the mod, keep them under `assets/<YourId>/` and use `MYMOD.swap_file` (below, in Files). The template `template/MyPictures` does it for every picture in a folder.

Everything below is for mods with code.

## Basics

The kit runs at `init -900`. Use it from `init -899` or later.

Everything in `init python` shares one namespace with the game and with every other mod, so prefix your own names (`mymod_...`, `MYMOD_...`). A test mod that named a variable `_p` replaced Ren'Py's own `_p()`, and the game crashed at start-up.

## Register

```python
init 10 python:
    MYMOD = scmk.register("MyMod", version="1.0.0", game=">=0.15",
                          needs={"Raise Arms": ">=1.0"})   # optional
```

- **id**: use your mod folder name (letters, digits, `_` and `-`).
- **name**: by default, the `name` from your mod.json.
- **game** and **needs** take version specs: `">=0.15"`, `">=1.0,<2"`, `"==0.15"`. A spec that doesn't match only warns, so the player knows why something may not work.

## The game and other mods

| Call | Gives |
|---|---|
| `scmk.has_mod("Raise Arms", ">=1.0")` | True if enabled (kit id, folder or mod.json name, any case) and the version matches |
| `scmk.mod_version("RaiseArms")` | its version or None |
| `scmk.game_version()` | `"0.15"` |
| `scmk.has_label("some_label")` | the game has this label |
| `scmk.has_replay("some_entry")` | the gallery has this entry (content only some builds have) |
| `scmk.version_ok(have, spec)` | compare versions yourself |

## Logs, warnings, the error guard

```python
MYMOD.log("text")                  # mod_logs/MyMod.txt and log.txt
MYMOD.warn("pictures missing")     # in the notice list at start, top of your page, log

@MYMOD.init                        # runs now; if it raises, your mod is switched off,
def mymod_setup():                 # the player gets a notice, the game keeps running
    ...

@MYMOD.guard                       # for callbacks and actions: an error is logged and warned once
def mymod_on_start():
    ...
config.start_callbacks.append(mymod_on_start)
```

Check `MYMOD.enabled` before doing work in code that runs later.

The guard only covers code run through the kit. An error directly in `init python` still stops the game, so put your setup in a `@MYMOD.init` function.

## Files

Every mod folder is on the same search path, so two mods with `images/a.png` collide. Keep your files under `assets/<YourId>/`.

```python
MYMOD.asset("cutin.png")           # "assets/MyMod/cutin.png"
MYMOD.loadable(path)               # True / False
MYMOD.read(path)                   # bytes
MYMOD.read_text(path, default)     # text
MYMOD.image(path)                  # a displayable, Null() + log line if missing
MYMOD.check_file_version("assets/MyMod/art_version.txt", "1.2.0")   # for art packed in an .rpa
```

Swap a game file for yours while a setting is on:

```python
MYMOD.swap_file("images/scenes/battle/attack_0_25.png", MYMOD.asset("battle/attack_0_25.png"),
                when=lambda: MYMOD.get("mymod_pics_on"))
```

- The kit owns Ren'Py's one file-open hook (`config.file_open_callback`) and shares it, so swaps from several mods work together. It also chains a hook another mod set.
- When two mods swap the same file, the first one registered wins. The other gets a warning on its page.
- Pictures already shown keep their look until they're loaded again, so tell players the switch applies after a restart.

## Hooks

```python
def mymod_apply_status(original, self, status):
    result = original(self, status)     # the game's version, or the previous mod's
    ...
    return result
MYMOD.wrap(Hero, "apply_status", mymod_apply_status)
MYMOD.wrap(store, "some_function", fn)      # store functions too
```

- Every mod's hook runs, in the order they were added. The Mods tab lists functions changed by more than one mod.
- If your hook raises before it called `original`, the kit switches that hook off, calls `original` instead, logs it and warns.
- Static and class methods and properties are not supported.

## Keys

```python
MYMOD.key("open", "K_SLASH", mymod_open, "Open my window")
```

- Key names are Ren'Py's: `"K_F8"`, `"K_SLASH"`, `"K_a"`, `"shift_K_F8"`, `"ctrl_K_s"`.
- When two mods want the same key, the first in load order keeps it. The other gets no key until the player picks one on the **Keys** page, where the clash is shown.
- Keys the game or a mod without the kit put in `config.keymap` are reported there too, except Ren'Py's developer-only keys.

## Settings

```python
page = MYMOD.settings("My Mod")                 # one page in the kit window
page.toggle("mymod_fast", "Fast mode", default=False)
page.toggle("mymod_a", "Option A", half=True, show_if="mymod_fast")   # two half-width toggles share a row
page.slider("mymod_power", "Power", 0, 100, step=5, default=20)
page.choice("mymod_side", "Side", [("l", "Left"), ("r", "Right")], default="l")
page.note("Changes apply after a restart.")      # color "dim", "warn" or "#hex"
page.section("Experimental")                     # a heading that groups the rows below it
page.button("Do something", mymod_action)

if MYMOD.get("mymod_fast"):
    ...
MYMOD.open_settings()                            # open the window on your page
```

- Values are saved in `persistent` under the key you give, so use your prefix.
- `at_once=True` marks a setting that applies without a restart. Use `on_change=fn` to apply it.
- `tip="..."` on a toggle, slider, choice or button shows that line at the bottom of the window while the mouse is on the row. Use it to say what a setting does.
- Your tab starts with your mod's version, author and description. The description is the second paragraph of your `README.txt` (the first if it's long). Every mod on the kit gets a tab, even without settings.
- The window opens from your mod's **Options** button in the game's Modifications menu, or from a key you bind to `MYMOD.open_settings`.
- Every page gets a **Reset to defaults** button by itself. It clears the saved values and calls each `on_change` with the default.

## What players see

Warnings and notes on screen are for players, so keep yours in plain words: what happened and what to do, not code names. Put the technical part in your log with `MYMOD.log(...)`.
- The kit's own warnings say "a part of it stopped working" and point to the log. The code name and error go to the log only.
- The kit window follows the game's language (en, ru, fr, es, de, zh-Hans) and uses the game's fonts.
- Better translations of the kit's texts can be shipped as `translation/<lang>/mod_SCModKit.json`, with the keys from `scmk_05_texts.rpy`.

## Save data (per playthrough)

```python
MYMOD.save_set("count", MYMOD.save_get("count", 0) + 1)
n = MYMOD.save_get("count", 0)
```

- Saved with the game, one dict per mod. Only plain values are allowed: numbers, text, True/False/None, and lists, tuples and dicts of them. Anything else raises `TypeError`, so a save never holds something that breaks it when your mod is removed.
- Outside a running game (the main menu) there's no save data: `save_get` gives the default and `save_set` does nothing.
- Settings that are the same for every playthrough belong on your settings page instead.

## Texts in the player's language

Put a file per language in your mod. The game loads it itself:

```
translation/en/mod_MyMod.json    {"title": "My Mod"}
translation/ru/mod_MyMod.json    {"title": "..."}
```

```python
MYMOD.text("title")                       # current language, else English, else the key
MYMOD.text("title", "My Mod")             # with a default
MYMOD.add_text({"en": {"title": "My Mod"}})   # or texts in code
```

## Content only some builds have

Gate it:

```python
if scmk.has_replay("some_entry"):
    ...
```

Lock files you ship for paid content to that content. The key is made from the game's own files, so it is never in your mod:

```python
MYMOD_LOCK = MYMOD.lock(key_files=("images/some/a.png", "images/some/b.png"),
                        check="assets/MyMod/check", check_text=b"MyMod extra")
if MYMOD_LOCK.ready():
    pic = MYMOD_LOCK.image("assets/MyMod/extra/f00.webp")     # reads f00.webp.gmx in memory
```

Lock the files in your release with `tools/scmk_pack.py lock` (see [RECIPES.md](RECIPES.md)). Lock and gate paid content, never use this to unlock it (see WHY.md).
