# Screens

Ren'Py draws menus, buttons and overlays with **screens**. The game has its own (`main_menu`, `load`, `map_screen`, `battle_screen` ...; your game index lists them all). A mod can show its own windows and panels, add to the game's screens, replace them, or add to the kit window.

Most mods need no screen language at all: subclass one of the kit's three classes and override what you need, like a base class in Java. The kit draws it in the game's look (its panel and buttons, its fonts in every language, a dark backdrop, Escape and Close in the player's language).

| You want | Subclass | Override |
|---|---|---|
| a window in the middle of the screen (a journal, a list, stats) | `scmk.ui.Window` | `rows()`; `title`, `width`, `buttons()`, `on_open()`, `on_close()` |
| a panel on a game screen, always there (the map) | `scmk.ui.Hud` | `rows()`; `screen`, `pos`, `width`, `panel`, `when()`, `on_click()` |
| something you draw yourself: animated, draggable | `scmk.ui.Widget` | `draw(c, t)`; `size`, `pos`, `screen`, `draggable`, `animate`, `tick(dt)`, `on_click(x, y)`, `on_drop(x, y)` |

## A window: scmk.ui.Window

```python
init 10 python:
    if "scmk" in globals():
        MYMOD = scmk.register("MyMod", version="1.0.0")

        class StatsWindow(scmk.ui.Window):
            width = 700

            def title(self):                        # a method, so it follows the player's language
                return MYMOD.text("stats_title")

            def rows(self):                         # called each time it's drawn: always the latest numbers
                ui = scmk.ui
                hero = scmk.game.hero
                return [ui.heading("Today"),
                        ui.pair("Stamina", hero.stamina),
                        ui.bar(hero.arousal, 100, "Arousal"),
                        ui.line("Rested", "good") if hero.fatigue < 20 else ui.line("Tired", "warn"),
                        ui.button("Reset my counter", lambda: MYMOD.save_set("count", 0))]

        MYMOD.window("stats", StatsWindow())
        MYMOD.key("stats", "K_s", lambda: MYMOD.open_window("stats"), "My stats")
```

- `MYMOD.open_window("stats")`, `MYMOD.close_window("stats")`, `MYMOD.window_open("stats")`. Escape and Close close it.
- Without a class: `MYMOD.window("stats", title=lambda: "My stats", rows=my_rows_function)`.
- `buttons()` returns more buttons next to Close: `[scmk.ui.button("Reset", fn)]`.
- `on_open()` / `on_close()` run when it opens and closes.
- More than 16 rows scroll.

### The rows

| Row | What it shows |
|---|---|
| `scmk.ui.line(text, tone=None)` | a line of text; tones `"dim"`, `"good"`, `"bad"`, `"warn"`, `"accent"` |
| `scmk.ui.heading(text)` | a heading |
| `scmk.ui.gap(height=10)` | space |
| `scmk.ui.pair(label, value, tone=None)` | a label on the left, its value on the right |
| `scmk.ui.bar(value, max, label=None)` | a filled bar |
| `scmk.ui.button(text, fn)` | a button in the game's art; `fn()` runs when clicked |
| `scmk.ui.image(path, size=None)` | a picture, fitted into `size` (w, h) |

A text can be a function (`lambda: MYMOD.text("key")`): it is called when drawn.

## A panel on a game screen: scmk.ui.Hud

```python
        class CountHud(scmk.ui.Hud):
            screen = "map_screen"                   # shows while the game's map shows
            pos = (24, 270)
            width = 260

            def when(self):                         # and while this says so
                return MYMOD.get("mymod_hud_on")

            def rows(self):
                return [scmk.ui.pair("Battles", MYMOD.save_get("battles", 0))]

            def on_click(self):                     # optional: the whole panel becomes a button
                MYMOD.open_window("stats")

        MYMOD.hud("count", CountHud())
```

- It hides while the kit's window is open and when your mod is switched off.
- `panel = False`: no background, only the rows.

## Draw it yourself: scmk.ui.Widget

```python
        class Compass(scmk.ui.Widget):
            screen = "map_screen"                   # sits on the map by itself (None: MYMOD.open_widget("compass"))
            pos = (1600, 700)
            size = (180, 180)
            draggable = True                        # the player can move it; where it was left is remembered
            animate = True                          # draw() every frame

            def draw(self, c, t):                   # c: the canvas, (0, 0) at the widget's top left; t: seconds
                c.panel(0, 0, 180, 180)
                c.image(MYMOD.asset("needle.png"), 90, 90, rotate=t * 30, center=True)
                c.text("N", 90, 24, size=20, tone="accent", center=True)

            def on_click(self, x, y):               # x, y inside the widget
                MYMOD.open_window("stats")

            def on_drop(self, x, y):                # after a drag: its new place
                MYMOD.log("compass moved to {} {}".format(x, y))

        MYMOD.widget("compass", Compass())
```

The canvas:

| Call | Draws |
|---|---|
| `c.image(img, x, y, zoom=1.0, alpha=1.0, rotate=None, size=None, center=False)` | a picture (a path or any displayable) |
| `c.text(s, x, y, size=22, tone=None, color=None, center=False, width=None)` | text in the game's font |
| `c.rect(x, y, w, h, color)` | a filled box (`"#rrggbbaa"`) |
| `c.panel(x, y, w, h)` | the game's framed panel |
| `c.art(name, x, y, w, h, hover=False)` | one of the game's interface pictures (`"button_primary"`, `"row_normal"`...) |
| `c.bar(x, y, w, h, value, maximum)` | a filled bar |

- `tick(dt)` runs before each frame while `animate` is on: move things there, draw them in `draw`.
- `remember = False`: it starts at `pos` every time instead of where it was dragged.

Every method you override runs **guarded**: if one raises, only that window, HUD or widget stops (a window shows a line saying so), the error goes to your log, the player gets one notice, and the game goes on.

## Your own screen, without the boilerplate
When the rows aren't enough, write the screen, but let the kit do the frame:

```python
screen mymod_window():
    use scmk_dialog(MYMOD.text("title"), width=700):
        text "Ready" style "scmk_good"
        hbox:
            spacing 16
            text "Power" style "scmk_dim"
            text str(MYMOD.get("mymod_power")) style "scmk_accent"
        use scmk_game_button("Do it", Function(mymod_do), primary=True)
```

- Show it with `scmk.ui.show("mymod_window")` (or the button action `scmk.ui.Show("mymod_window")`), so it comes above the game's screens.
- `scmk_dialog(title, width=760, close=None, buttons=())`: the panel, the dark backdrop that takes the clicks, Escape and Close. `close` is the action that closes it (default: hide this screen); `buttons` are `scmk.ui.button(...)` rows shown next to Close.
- Text styles with the kit's sizes and colors, in the game's font: `scmk_title`, `scmk_heading`, `scmk_line`, `scmk_dim`, `scmk_good`, `scmk_bad`, `scmk_warn`, `scmk_accent`.
- `use scmk_game_button(label, action, size=(230, 56), primary=False, text_size=22, pos=None)`: a button in the game's art, anywhere (`pos=(x, y)` on a game screen).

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
- Prefer this to replacing: several mods can attach to the same screen.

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

In these screens, the kit's text styles (`scmk_line`, `scmk_dim`, `scmk_good`...) and `use scmk_game_button(...)` work too.
