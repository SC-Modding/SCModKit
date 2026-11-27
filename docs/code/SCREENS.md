# Screens

Ren'Py draws menus, buttons and overlays with **screens**. The game has its own (`main_menu`, `load`, `map_screen`, `battle_screen` ...; your game index lists them all). A mod can add to them, replace them, or add its own to the kit window.

## Add to a game screen: attach_screen
Show your screen on top of the game's, while the game's is showing:

```python
screen mymod_map_button():
    textbutton "My thing" pos (40, 900) action Function(mymod_open_thing)

init 10 python:
    if "scmk" in globals():
        MYMOD = scmk.register("MyMod", version="1.0.0")
        MYMOD.attach_screen("map_screen", "mymod_map_button")
        # or only while a setting is on:
        # MYMOD.attach_screen("map_screen", "mymod_map_button", when=lambda: MYMOD.get("mymod_button_on"))
```

- Yours shows while `map_screen` shows, and hides with it. It also hides while the kit's own windows are open, and when your mod is switched off.
- If `when` raises, that attachment is switched off and logged.
- Prefer this to replacing: several mods can attach to the same screen. The kit's Options button in the Modifications screen is made this way.

## Replace a game screen: replace_screen
When adding isn't enough:

```python
screen mymod_preferences():
    ...

init 10 python:
    if "scmk" in globals():
        MYMOD.replace_screen("preferences", "mymod_preferences")
```

- Everywhere the game shows or `use`s `preferences`, yours is used.
- One mod per screen: the first in load order wins; the others get a notice and the game's screen stays.
- If your mod is off or your screen is missing, the game's screen stays.
- Replacing a screen means keeping up with the game's changes to it. Copy the game's screen as a start, and check it after each game update.

## In the kit window
Your mod's tab can hold more than switches and sliders:

```python
screen mymod_color_row(page, item, width):      # one row of your settings page
    hbox:
        text "Color" size 22
        for c in ("#ff8080", "#80ff80", "#8080ff"):
            button:
                xysize (40, 30)
                background c
                action Function(page.set, item.key, c)        # saves it like any setting

screen mymod_tab(width):                          # anything, below your settings
    text "Second winds this playthrough: {}".format(MYMOD.save_get("count", 0)) size 20

init 10 python:
    if "scmk" in globals():
        page = MYMOD.settings("My Mod")
        page.custom("mymod_color_row", key="mymod_color", default="#ff8080")
        MYMOD.tab("mymod_tab")
```

- `page.custom(screen, key=..., default=...)`: your screen gets `(page, item, width)`. With a `key`, `page.get(key)` reads the value, `page.set(key, value)` saves it, and Reset sets it back.
- `MYMOD.tab(screen)`: your screen gets `(width)`, under your settings.

Use the kit's look in your screens: `style_prefix "scmk"`, texts in `#e2d6c4`, highlights in `#ffc866`, and the game's fonts (the kit's `scmk_text` style has them, Chinese included).

## Your own windows
Show your screen with `renpy.show_screen("mymod_window")` from a key (`MYMOD.key(...)`) or a button. Give it `modal True` and a `zorder` under 2000 (the kit window is 2000). Close it with Escape: `key "K_ESCAPE" action Hide("mymod_window")`.
