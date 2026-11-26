# Recipes

Short answers to common tasks. Each assumes `MYMOD = scmk.register(...)` from the template. Full reference: [API.md](API.md).

## Change a number when something happens
Hook the game method, call the original, then change things. Read your settings each time, so sliders apply at once. See `examples/BalanceTweak`.

```python
def mymod_apply_status(original, self, status):
    result = original(self, status)
    if self is hero and status.key == orgasm_status.key:
        self.willpower -= MYMOD.get("mymod_cost")
    return result
MYMOD.wrap(Hero, "apply_status", mymod_apply_status)
```

## Let players turn a feature on and off
```python
page = MYMOD.settings("My Mod")
page.toggle("mymod_feature", "My feature", default=True, at_once=True)
...
if MYMOD.get("mymod_feature"):
    ...
```
Without `at_once=True` the page tells players the change applies after a restart. Use that when you read the setting only at start-up.

## Experimental options
```python
page.toggle("mymod_exp", "Experimental mode", default=False)
page.note("Unfinished, can look or work wrong.", color="warn", show_if="mymod_exp")
page.toggle("mymod_exp_a", "Thing A", default=False, half=True, show_if="mymod_exp")
page.toggle("mymod_exp_b", "Thing B", default=False, half=True, show_if="mymod_exp")
```

## A key
```python
MYMOD.key("open", "K_F6", MYMOD.open_settings, "Open my options")
```
Don't worry about other mods: a clash is shown on the Keys page, and the player picks another key.

## Show your own picture
Put it in `assets/MyMod/` and use `MYMOD.image(MYMOD.asset("badge.png"))` as a displayable (for example `add` in a screen, or `renpy.show`).

## Replace a picture of the game
No code: put your picture at the game's own path in your mod (`images/scenes/battle/attack_0_25.png`). Ask the creator before sharing edits of their art.

## Only when another mod is there
```python
if scmk.has_mod("Raise Arms", ">=1.0"):
    ...
```
Or make it a requirement, so players are warned: `scmk.register(..., needs={"Raise Arms": ">=1.0"})`.

## Only in builds of the game that have some content
```python
if scmk.has_replay("some_entry"):      # a gallery entry
    ...
if scmk.has_label("some_label"):        # a label
    ...
```

## Ship files locked to that content
1. In the release, lock the folder with the game's own files as the key:
   ```
   python -I tools/scmk_pack.py lock C:\mods\MyMod out.rpa --dir assets/MyMod/extra ^
          --game "C:\Games\SC-build-with-it" --key-file images/x/a.png --key-file images/x/b.png ^
          --check assets/MyMod/check --check-text "MyMod extra, locked"
   ```
2. In the mod:
   ```python
   MYMOD_LOCK = MYMOD.lock(("images/x/a.png", "images/x/b.png"), "assets/MyMod/check", b"MyMod extra, locked")
   if MYMOD_LOCK.ready():
       pic = MYMOD_LOCK.image("assets/MyMod/extra/f00.webp")
   ```

## Texts in several languages
`translation/en/mod_MyMod.json`, `translation/ru/mod_MyMod.json` (the same keys), then `MYMOD.text("key")`. Missing languages fall back to English.

## Tell the player something went wrong
`MYMOD.warn("the pictures are missing, install the full zip")`: a notice once at start, at the top of your page, and in your log.

## Code that may fail
Put start-up code in `@MYMOD.init` and callbacks behind `@MYMOD.guard`. An error then switches off only your mod (or that callback), with a notice and the details in your log, instead of stopping the game.
