# SC Mod Kit reference

Generated from the kit's files by `tools/scmk_docs.py`. Don't edit it by hand: change the `## api:` notes in
`SCModKit/*.rpy` and run the tool again.

Names used below:
- `scmk`: the kit, ready from `init -899`. Check `"scmk" in globals()` first, so your mod still loads without it.
- `MOD`: what `scmk.register(...)` gave you, for example `MYMOD`.
- `page`: what `MOD.settings(...)` gave you.
- `lock`: what `MOD.lock(...)` gave you.
- `e`: the event your function gets from `MOD.on(...)`.

For how to use these together, see the guides in `docs/code/`.

## Contents

- [Mods and the game](#mods-and-the-game)
- [Hooks](#hooks)
- [Mods talking to each other](#mods-talking-to-each-other)
- [Keys](#keys)
- [Texts](#texts)
- [Locked content](#locked-content)
- [Pictures and files](#pictures-and-files)
- [Picture edits](#picture-edits)
- [Game images by name](#game-images-by-name)
- [Settings](#settings)
- [The kit window](#the-kit-window)
- [Mod descriptions](#mod-descriptions)
- [Screens](#screens)
- [Windows, HUDs and widgets](#windows-huds-and-widgets)
- [Save data](#save-data)
- [Events and game helpers](#events-and-game-helpers)
- [Battles](#battles)
- [Gallery and the game's texts](#gallery-and-the-games-texts)
- [Stats](#stats)
- [Scenes](#scenes)
- [Skills](#skills)
- [Statuses](#statuses)
- [Pauses](#pauses)
- [Motion](#motion)
- [New scenes](#new-scenes)
- [Sound](#sound)
- [Data mods (scmk.json)](#data-mods-scmkjson)
- [Enemy types](#enemy-types)
- [Perks](#perks)
- [Her pictures](#her-pictures)

## Mods and the game

_From `SCModKit/scmk_00_core.rpy`._

### `scmk.register(mod_id, version="0", name=None, author=None, game=None, needs=None, log_file=None, kit=None) -> MOD`

Registers your mod with the kit and gives you its handle. Call it once, at `init -899` or later (the templates use `init 10`).
- `mod_id`: your mod folder's name (letters, digits, `_` and `-`).
- `version`: your mod's version, like `"1.0.0"`.
- `name`, `author`: shown on your tab. `name` defaults to the name in your `mod.json`.
- `game`: the game versions you made it for, like `">=0.15"`. A player on another version gets a plain warning. Put it in your `mod.json` instead (below).
- `needs`: other mods you need, like `{"GalleryMotion": ">=1.3"}`. Missing ones get a plain warning. Put them in your `mod.json` instead (below).
- `log_file`: your log, under the game folder. Default `mod_logs/<mod_id>.txt`.
- `kit`: the kit versions your mod needs, like `">=0.3"`. With an older kit the player is told to update it and your mod stays switched off (`MOD.enabled` is False), so none of its hooks, keys or pictures are set up.
Your `mod.json` (`"schema_version": 1`, the format SCModStore reads too) is where your requirements live: `"game"`, and `"needs"` with every mod you need by its id, `"SCModKit"` included. When it has them, they win over `game`, `needs` and `kit` here; those stay as the fallback for older mods, and a difference is written to your log. Keep `kit` only so kits before 0.9.20 (which can't read `mod.json`) switch your mod off too, and keep it equal to `mod.json`'s.
Registering twice returns the same handle with a warning that the mod is installed twice.

### `scmk.mod(mod_id) -> MOD or None`

The handle of another mod on the kit, or None.

### `scmk.active_mods() -> dict`

Every enabled mod, with or without the kit: `{folder: {"name", "version", "author", "path"}}`.

### `scmk.has_mod(name, spec=None) -> bool`

True if a mod is enabled (by kit id, folder name, or its `mod.json` id or name, any case) and, with `spec`, its version matches (`">=1.0"`). A mod the kit switched off after an error counts as not there.

### `scmk.mod_info(name) -> dict or None`

Another enabled mod's `mod.json`, as read (keys the kit doesn't know are kept): `{}` if it has none or a broken one, None if it isn't enabled (or the kit switched it off).

### `scmk.mod_version(name) -> str or None`

Another mod's version, or None if it isn't enabled (or the kit switched it off).

### `scmk.game_version() -> str`

The game's version, like `"0.15"`.

### `scmk.version_ok(have, spec) -> bool`

Compares versions: `scmk.version_ok("0.16", ">=0.15,<1")`. Parts: `>=`, `<=`, `==`, `!=`, `>`, `<`, separated by commas.

### `scmk.has_label(label) -> bool`

True if the game has that label. Use it to show something only in builds that have it.

### `scmk.has_replay(entry_id) -> bool`

True if the game's gallery has that entry.

### `scmk.log(msg)`

Writes to the kit's own log. For your mod, use `MOD.log`.

### `MOD.log(msg)`

Writes a line to your log (`mod_logs/<id>.txt`) and to the game's `log.txt`. A log over 1 MB is cut at the next start.

### `MOD.warn(msg, notify=True)`

Tells the player about a problem in plain words: in the notice list at start (unless `notify=False`), at the top of your tab, and in your log. Each text is shown once.

### `MOD.fail(where, exc=None)`

Switches your mod off after an error, with a plain warning; the details go to your log. The game goes on.
Everything the kit set up for it is undone: hooks come off, file swaps and replaced pictures go back to the game's, its keys are freed and its screens are hidden.

### `MOD.init(fn)`

A decorator: runs `fn` now. If it raises, your mod is switched off with a warning and the game goes on.
```python
@MYMOD.init
def mymod_setup():
...
```

### `MOD.guard(fn)`

A decorator for callbacks and actions: on an error it is logged and warned, and that function is switched off (later calls return None); the rest of your mod and the game go on.

### `MOD.asset(rel) -> str`

The path of a file of yours: `MOD.asset("pics/a.png")` gives `"assets/<id>/pics/a.png"`. Keep your files under `assets/<id>/`, since every mod shares one file space.

### `MOD.loadable(path) -> bool`

True if the game can open that file (in any mod or archive).

### `MOD.read(path) -> bytes`

The bytes of a file the game can open.

### `MOD.read_text(path, default=None) -> str`

The text of a file (UTF-8), or `default` if it can't be read.

### `MOD.image(path, fallback=None) -> displayable`

A picture, or `fallback` (an empty one by default) with a log line when the file is missing.

### `MOD.check_file_version(path, need, missing_msg=None, wrong_msg=None, optional=False) -> None or str`

For files packed apart from your scripts: `path` is a small text file holding their version. Returns None when it matches `need`, otherwise the message, which is also warned.
With `optional=True` (an add-on players may leave out), a missing file is only logged and it returns `"missing"`.

### `MOD.every_interaction(fn)`

Calls `fn()` each time the game waits for the player (a new screen, a click). Keep it quick. It stops while your mod is switched off, and an error switches it off with a warning.

### `MOD.enabled`

False when your mod is switched off (after an error, or on a kit version it can't run on).

### `MOD.id`

Your mod id, as given to `scmk.register`.

### `MOD.name`

Your mod's name, from `scmk.register` or your `mod.json`.

### `MOD.folder`

Your mod's folder in `mods/`, or None if the kit can't tell.

### `scmk.version`

The kit's version, like `"0.5.0"`.

## Hooks

_From `SCModKit/scmk_15_hooks.rpy`._

### `MOD.wrap(owner, attr, fn, before=None, after=None) -> bool`

Hooks a game function so your `fn` runs around it. `fn` gets `original` first, then the call's own arguments:
- methods `fn(original, self, ...)`, static methods `fn(original, ...)`, class methods `fn(original, cls, ...)`,
properties (read) `fn(original, self)`, functions in the game's store `MOD.wrap(store, "name", fn)`.
Call `original(...)` to run the game's version (and other mods' hooks). Return what the call should return.
The newest hook runs first; `before=["OtherMod"]` / `after=["OtherMod"]` put yours before or after theirs.
If your function raises, that hook is switched off with a warning and the game's version runs. Errors and Ren'Py jumps from inside `original` pass through.
Returns False (with a warning) if the function doesn't exist in this game version.
An order set with `before` / `after` still holds when other mods hook the same function later.

### `MOD.unwrap(owner, attr, fn=None) -> bool`

Takes your hooks (or just `fn`) off that function again. With no hook left, the game's own function is put back.

### `MOD.call_original(owner, attr, *args, **kwargs)`

Calls what lies under your own hooks on that function: the other mods' hooks that run after yours, then the game's version. Use it where your own code must skip what your hook does (a property: pass the object as the one argument).

### `scmk.caller(depth=1) -> frame or None`

Inside your hook: the Python frame of the code that called the hooked function, with the kit's own frames left out (`depth=2` is its caller, and so on). Read `frame.f_code.co_filename` to see which game file it was.

## Mods talking to each other

_From `SCModKit/scmk_16_offers.rpy`._

### `MOD.offer(name, fn) -> None`

Offers your function `fn` under `name`, so other mods can hook it with `wrap_offered`. Call it yourself through `MOD.offered(name)`, so their hooks run.

### `MOD.offered(name) -> callable`

Your offered function with every other mod's hook on it. Raises KeyError if you never offered `name`.

### `MOD.wrap_offered(mod_id, name, fn, before=None, after=None) -> bool`

Hooks the function another mod offers, like `MOD.wrap`: `fn(original, ...)`. True when it is on now. False when that mod hasn't offered it (yet): it goes on when the mod offers it, and if it never does, you get a plain warning when the game has started.

### `scmk.offers(mod_id) -> list`

The names that mod offers.

## Keys

_From `SCModKit/scmk_20_keys.rpy`._

### `MOD.key(name, default, action, label=None, when=None) -> key`

Asks for a key. `default` is a Ren'Py key name (`"K_F8"`, `"K_SLASH"`, `"shift_K_F8"`, `"ctrl_K_s"`), `action` a function with no arguments, `label` the text on the Keys page (text, or a function giving it, to follow the language).
`when`: a function; the key only works while it returns True (in a replay, while your screen shows). At other times the key does what it did without your mod.
When two mods want the same key, the first in load order keeps it and the other gets none until the player picks one on the Keys page.

## Texts

_From `SCModKit/scmk_25_text.rpy`._

### `MOD.text(key, default=None) -> str`

A text in the player's language: from `translation/<lang>/mod_<id>.json`, then `MOD.add_text`, then English, then `default` (or the key).

### `MOD.add_text(by_lang)`

Adds texts in code: `MOD.add_text({"en": {"hello": "Hello"}, "ru": {"hello": "Привет"}})`.

## Locked content

_From `SCModKit/scmk_30_lock.rpy`._

### `MOD.lock(key_files, check, check_text, salt=b"GMX1") -> lock`

Files your mod ships for content only some game builds have, locked to that content: the key comes from the game's own `key_files`, never from the mod. Lock the files with `tools/scmk_pack.py lock`. Use it to keep paid content gated, never to unlock it.

### `lock.ready() -> bool`

True when the player's game opens the lock (tried once, logged).

### `lock.loadable(path) -> bool`

True if the locked file `path` (`path.gmx` on disk) exists.

### `lock.data(path) -> bytes`

A locked file, opened in memory.

### `lock.image(path) -> displayable`

A locked picture, opened in memory and made once.

## Pictures and files

_From `SCModKit/scmk_35_swap.rpy`._

### `MOD.swap_file(game_path, our_path, when=None, prefix=False) -> bool`

Uses your file instead of the game's while `when()` is True (always, without `when`). Keep yours under `assets/<id>/`. When two mods swap the same file, the first one registered wins and the other gets a quiet warning.
With `prefix=True`, `game_path` is the start of the paths: every file whose path begins with it is swapped (`"images/interface/chat_"`).
When `when()` changes, the kit drops those pictures from memory, so the new look shows the next time they are drawn.

### `scmk.BLANK`

The path of an empty (fully see-through) picture that comes with the kit: `MOD.swap_file("images/some/box.png", scmk.BLANK, when=...)` hides one of the game's pictures.

## Picture edits

_From `SCModKit/scmk_36_picedit.rpy`._

### `MOD.edit_picture(game_path, when=None, tint=None, brightness=0, saturation=1, contrast=1, opacity=1, flip=None, crop=None, layer=None, layer_opacity=1) -> bool`

Changes one of the game's pictures in memory while the game loads it: nothing is copied. `tint` is a `"#rrggbb"` colour the picture is multiplied by; `brightness` -1 to 1 (0: as it is); `saturation` 0 (grey) to 3 (1: as it is); `contrast` 0 to 3 (1: as it is); `opacity` 0 to 1; `flip` `"horizontal"`, `"vertical"` or `"both"`; `crop` `[x, y, width, height]`, scaled back to the picture's size; `layer` a picture of yours drawn on top (a path like `MOD.asset("stars.png")`), with `layer_opacity`. Applies while `when()` is True; changes show after a restart.

## Game images by name

_From `SCModKit/scmk_37_images.rpy`._

### `MOD.replace_image(name, picture=None, when=None, make=None) -> bool`

Shows `picture` (a file path or a displayable) wherever the game shows its image `name` (the name used in `show` / `scene`, like `"image_some_event_frame"`).
- `when`: a function; while it returns False the game's own image shows.
- `make`: instead of `picture`, a function `make(game_image)` that builds yours from the game's (None if the game has no such image yet). It runs again each time the game defines the image anew.
Calling it again for the same image adds a layer: `make` then gets your previous layer as its image.
When two mods replace the same image, the first one registered keeps it and the other gets a quiet warning. Returns False if it can't be used.

### `MOD.restore_image(name) -> bool`

Gives the game its own image back (all your layers on it).

## Settings

_From `SCModKit/scmk_40_settings.rpy`._

### `MOD.settings(title=None) -> page`

Your settings page in the kit window (made once). `title` may be text or a function giving it.
Values are kept in `persistent` under the keys you give, so start them with your mod's prefix.

### `MOD.get(key, default=None)`

A setting's value, or its default from your page.

### `page.toggle(key, label, default=True, at_once=False, show_if=None, half=False, on_change=None, tip=None)`

An on/off switch. `half=True` puts two switches side by side.
Common to every row:
- `label`, `tip`: text, or a function giving it (to follow the language). `tip` shows at the bottom of the window while the mouse is on the row.
- `at_once=True`: the change applies now (else after a restart). Use `on_change(value)` to apply it.
- `show_if`: a key (the row shows while that switch is on) or a function.

### `page.slider(key, label, lo, hi, step=1, default=None, fmt="{}", at_once=False, show_if=None, on_change=None, tip=None)`

A number from `lo` to `hi`. `fmt` shows it, like `"{}%"`.

### `page.choice(key, label, options, default=None, at_once=False, show_if=None, on_change=None, tip=None)`

One of a list: `options` is `[(value, label), ...]`; a click goes to the next one.

### `page.section(title, show_if=None)`

A heading over the rows below it.

### `page.note(text, color="dim", show_if=None)`

A line of text. `color`: `"dim"`, `"warn"` or a `"#rrggbb"` color.

### `page.button(label, fn, show_if=None, tip=None)`

A button that calls `fn()`.

### `page.custom(screen, key=None, default=None, show_if=None)`

A row drawn by your own screen: `screen mymod_row(page, item, width)`. With a `key`, the value is saved like the others and Reset sets it back to `default`.

### `page.value(key, default=None)`

A value of yours saved with the settings but not shown on the page (a list the player builds elsewhere, for example). Read it with `page.get`, change it with `page.set`; Reset sets it back to `default`.

### `page.get(key)`

A value of this page (or its default).

### `page.set(key, value)`

Saves a value of this page as if the player changed it (its `on_change` runs). For custom rows.

## The kit window

_From `SCModKit/scmk_41_window.rpy`._

### `MOD.open_settings()`

Opens the kit window on your tab.

### `MOD.tab(screen)`

Your own screen at the bottom of your tab, under your settings: `screen mymod_tab(width)`.

### `scmk.ui.open(tab=None)`

Opens the kit window, on a mod's id, `"_keys"` or `"_mods"`.

### `scmk.ui.close()`

Closes the kit window.

### `scmk.ui.text(name, **kw) -> str`

One of the kit's own texts in the player's language.

### `scmk.ui.restart()`

Saves the settings and restarts the game.

### `scmk.ui.panel() -> displayable`

The game's own window background (a flat color if the game's file is missing), for your screens.

### `scmk.ui.art(name, size, hover=False) -> displayable`

One of the game's Modifications-menu pictures (`"button_primary"`, `"button_secondary"`, ...) at `size`, brighter with `hover=True`.

### `scmk.ui.art_frame(name) -> displayable`

The same picture as a frame that stretches with its content.

### `scmk.ui.button_style() -> str`

The style name for text on those buttons, in the game's font for every language.

## Mod descriptions

_From `SCModKit/scmk_45_modmenu.rpy`._

### `scmk_readme_pick(names, lang)`

The description file of a mod for a language, from the file names in its folder: `README.<lang>.txt` or `.md`
first (`README.zh.txt` also serves `zh-Hans`), then the game's usual pick (README first) among the files without a
language, then `README.en.txt`. None if the folder has no .txt or .md file.

## Screens

_From `SCModKit/scmk_46_attach.rpy`._

### `MOD.attach_screen(game_screen, screen, when=None)`

Shows your `screen` while the game's `game_screen` is showing (and `when()` is True), hidden while the kit's windows are open. The way to add a button to a game screen without replacing it.

### `MOD.replace_screen(name, mine) -> bool`

Uses your screen `mine` everywhere the game shows or uses `name`. One mod per screen: the first in load order wins, the others get a notice. Prefer `attach_screen` when adding is enough.

## Windows, HUDs and widgets

_From `SCModKit/scmk_47_ui.rpy`._

### `MOD.window(name, window=None, title=None, rows=None, width=760)`

Registers a window: a `scmk.ui.Window` (an instance or a subclass), or `title=` and `rows=` (a function returning rows) without a class. Open it with `MOD.open_window(name)`.

### `MOD.open_window(name) -> bool`

Shows a window registered with `MOD.window` (calls its `on_open`). Escape and its Close button close it.

### `MOD.close_window(name)`

Hides it (calls its `on_close`).

### `MOD.window_open(name) -> bool`

True while that window shows.

### `MOD.hud(name, hud)`

Shows a `scmk.ui.Hud` on the game's screen `hud.screen` (the map...) while `hud.when()` is True, hidden while the kit's window is open.

### `MOD.widget(name, widget)`

Registers a `scmk.ui.Widget` you draw yourself. With `widget.screen` set it sits on that game screen by itself; otherwise open and close it.

### `MOD.open_widget(name) -> bool`

Shows a widget that has no `screen` of its own.

### `MOD.close_widget(name) -> bool`

Hides it.

### `scmk.ui.Window`

Override `rows()`, and if you need them `title`, `width`, `buttons()`, `on_open()`, `on_close()`.

### `scmk.ui.Hud`

Override `rows()`, and `screen`, `pos`, `width`, `panel` (False: no background), `when()`, `on_click()`.

### `scmk.ui.Widget`

Override `draw(c, t)` (c: a canvas, t: seconds since shown), and `size`, `pos`, `screen`, `draggable`, `remember` (keep where it was dragged), `animate` (draw every frame), `tick(dt)`, `when()`, `on_click(x, y)`, `on_drop(x, y)`.

### `scmk.ui.show(screen, *args)`

Shows your own screen above the game's screens: for a screen made with `use scmk_dialog`. `scmk.ui.Show(screen)` is the same as a button action.

### `scmk.ui.line(text, tone=None)`

A row of text. Tones: "dim", "good", "bad", "warn", "accent" (None: the usual text). A text can be a function.

### `scmk.ui.heading(text)`

A heading row.

### `scmk.ui.gap(height=10)`

Empty space.

### `scmk.ui.pair(label, value, tone=None)`

A label on the left, its value on the right.

### `scmk.ui.bar(value, max, label=None)`

A filled bar, with an optional label above it.

### `scmk.ui.button(text, fn)`

A button in the game's art; `fn()` runs guarded. Also what `Window.buttons()` returns.

### `scmk.ui.image(path, size=None)`

A picture, fitted into `size` (w, h) when given.

## Save data

_From `SCModKit/scmk_50_data.rpy`._

### `MOD.save_get(key, default=None)`

A value your mod saved in this playthrough, or `default` (also outside a playthrough).

### `MOD.save_set(key, value) -> bool`

Saves a value with the game. Only plain values (numbers, text, True/False/None, lists, tuples and dicts of them), so saves still load when your mod is removed; anything else raises `TypeError`. Does nothing outside a playthrough (returns False).

## Events and game helpers

_From `SCModKit/scmk_55_events.rpy`._

### `MOD.on(event, fn) -> listener`

Calls `fn(e)` when `event` happens. Built in: `game_start`, `game_load`, `map`, `new_day` (`e.day`), `battle_start` (`e.encounter`), `battle_end` (`e.result`, `e.won`), `status_gained` (`e.who`, `e.status`, `e.hero`), `orgasm` (`e.hero`, `e.status`), `label` (`e.label`), and a battle's `turn_start` / `turn_end` (`e.turn`), `lewd_shown` / `cum_shown` (`e.label`, `e.image`, `e.enemy`), `sex_start` (`e.scene`, `e.desire`, `e.enemy`) and `sex_end` (`e.scene`), and the fight's `hero_hit` (`e.enemy`, `e.kind`, `e.skill`, `e.hit`, `e.critical`, `e.damage`, `e.raw`), `hero_skill` (`e.skill`, `e.target`), `enemy_hit` (`e.enemy`, `e.damage`, `e.raw`, `e.critical`, `e.down`, `e.lewd`), `enemy_lewd_attack` (`e.enemy`, `e.action`, `e.down`) and `enemies_made` (`e.enemies`, `e.room`, `e.location`, `e.encounter`, `e.config`). Other mods' events look like `"SomeMod.something"`.
A function that raises is switched off with a warning; the others go on.

### `MOD.off(event, fn=None) -> bool`

Stops listening (to `fn` only, or every function of yours for that event).

### `scmk.emit(name, **data) -> e`

Sends your own event to the mods listening. Name it with your mod id: `scmk.emit("MyMod.boss_beaten", boss=enemy)`.

### `scmk.game.in_game() -> bool`

A playthrough runs (not the main menu, not a gallery replay).

### `scmk.game.hero`

The heroine, or None outside a playthrough.

### `scmk.game.day`

The day number, or None outside a playthrough.

### `scmk.game.in_battle() -> bool`

A battle is on screen.

### `scmk.game.normal_difficulty() -> bool`

True on normal difficulty, False on hard or outside a playthrough.

### `scmk.game.can_save() -> bool`

Saving is allowed here and now, by the game's rules (normal difficulty, not in a replay or a menu).

## Battles

_From `SCModKit/scmk_56_battle.rpy`._

### `scmk.battle`

What is going on in a battle: `turn`, `enemies`, `current_enemy` and `sex_event` below.

### `scmk.battle.turn() -> int or None`

The turn number of the battle or event scene that is on, None outside one (or outside a playthrough).

### `scmk.battle.enemies() -> list`

The enemies in it now, an empty list outside a battle.

### `scmk.battle.current_enemy() -> enemy or None`

The enemy the heroine faces (the one her skills hit), or None.

### `scmk.battle.sex_event() -> object or None`

None, or what is on now: `.scene` (the scene's folder name, like `"sex_event_type_bandit"`), `.desire` (the game's desire key, or None), `.position` (the key of the main enemy's position, or None) and `.enemy` (the main enemy).

## Gallery and the game's texts

_From `SCModKit/scmk_57_gallery.rpy`._

### `scmk.game.in_replay() -> bool`

A gallery replay is running.

### `scmk.game.replay_id() -> str or None`

The id of the gallery entry that is replaying, or None.

### `scmk.game.replay_hero`

The heroine during a replay, or None. (`scmk.game.hero` is None in replays.)

### `MOD.gallery_redirect(entry_id, label) -> bool`

Makes the game's gallery entry `entry_id` play your `label` instead of the game's replay. `label=None` gives the entry its own label back. When two mods redirect the same entry, the first keeps it. Returns False if the entry or label doesn't exist.

### `MOD.gallery_entry(entry, show=True, unlock=True, texts=None) -> bool`

Adds your own entry to the game's gallery (`show=False` takes it out again). `entry` is a dict like the game's: `id` (start it with your mod id), `label`, `preview` (a picture), and the game's other keys if you need them.
- `unlock`: the entry can be played without being seen in the story first.
- `texts`: `{"en": {"title": "...", "hint": "..."}, "ru": {...}}`. Missing languages show English.

### `MOD.game_texts(by_lang) -> None`

Changes the game's own texts (the keys in its `translation` files), per language: `MOD.game_texts({"en": {"ui.some.key": "New text"}})`. The same as `"texts"` in `scmk.json`.

## Stats

_From `SCModKit/scmk_58_stats.rpy`._

### `scmk.stats`

The heroine's and the enemies' numbers, safe across game updates: `get`, `set` and `max` below.

### `scmk.stats.get(who, name, default=None) -> value`

A number of the heroine (`who="hero"`) or of any heroine or enemy object (`scmk.battle.current_enemy()`), like `"stamina"`, `"willpower"`, `"arousal"`, `"corruption"`. If the game has no such number (or there is no heroine), you get `default`, and the kit's log says so once.

### `scmk.stats.set(who, name, value) -> bool`

Sets it through the game's own setter, so the game's limits apply (stamina never goes over its maximum). False if the game has no such number.

### `scmk.stats.max(who, name) -> number or None`

The most that number can be now: the game's `max_<name>` (which shrinks with fatigue), 100 for momentum and for an enemy's arousal (the game's own limits), None if the game has neither.

## Scenes

_From `SCModKit/scmk_59_scene.rpy`._

### `scmk.scene`

The game's sex events: `profiles`, `can_start`, `start` and `parts` below; `MOD.scene_pool` and `MOD.scene_picture` change them.

### `scmk.scene.profiles() -> list`

The game's sex events, each a dict: `key` (like `"vaginal"`), `label` (the game's label that sets it up), `scene` (its folder, like `"sex_event_type_bandit"`), `desire` (the desire it needs) and `limit` (how high that desire must be).

### `scmk.scene.can_start() -> bool`

True where the game itself could start a sex event now: the heroine is down and none is on.

### `scmk.scene.start(key, enemy=None) -> bool`

Starts the sex event `key` with `enemy` (the one she faces if not given), the game's way. False, with a line in the kit's log, when it can't start now (`can_start()` is False) or `key` isn't one of the game's.

### `scmk.scene.parts(scene) -> list`

What can be shown differently in `scene` with `MOD.scene_picture`: the parts of the game's image names and the file names under `images/scenes/<scene>/`.

### `MOD.scene_pool(enemy_type, add=(), remove=(), weight=None) -> bool`

Changes which sex events enemies of `enemy_type` (like `"bandit"`) can pick, and how likely each is: `add` and `remove` profile keys, `weight` a dict of key to a number (1 is the game's, 2 twice as likely, 0 never). The game's desire limits still decide which can be picked at all. Several mods' adds and removes add up; for a key's weight, the mod that loads last wins. A key the game doesn't have gives a plain warning and the rest still applies.

### `MOD.scene_picture(scene, part, our_path, when=None) -> bool`

Shows `our_path` (your picture, or a game path) for `part` of `scene` (a part from `scmk.scene.parts`): a file name like `"body_25.png"`, or the part of an image name like `"head"`. `when` as in `MOD.replace_image`. A part the scene doesn't have gives a plain warning: at once (False) when the game's images are known, or once the game has started when they aren't yet (True until then).

## Skills

_From `SCModKit/scmk_59_skill.rpy`._

### `MOD.skill(key, menu, cost, cost_type, target, run, cutin=None, condition=None, icon=None, attack=None, include_arousal=None) -> Skill`

Puts a skill in the heroine's battle menu (None, with a warning, if the key is taken or the game has changed).
- `menu`: `"willpower"` (the Willpower menu) or `"stamina"` (the Attack menu). `cost` and `cost_type` (`"willpower"`, `"stamina"`, `"energy"`, `"momentum"`): what it costs; the game takes it and greys the skill out when she can't pay.
- `target`: `"enemy"` (needs an enemy to face) or `"none"`.
- `run(e)`: what it does (`e.hero`, `e.enemy` the one she faces, `e.skill`, `e.message(text)` adds a line to the battle chat). An error gives a plain warning and the turn goes on.
- `cutin`: a picture (`MOD.asset("cutin.png")`) or a displayable shown the game's way before `run`. `icon`: a small picture next to the name in the menu.
- `condition(hero, event_manager)`: False greys it out.
- `include_arousal`: True makes the cost grow with her arousal, as the game's own attacks do. Left out: True for a skill with `attack`, else False.
- `attack`: makes it one of her attacks, the game's way: `{"kind": "light"|"heavy"|"mass", "multiplier": 0.4, "accuracy": 0.1, "traits": ()}` (`multiplier` on her damage, `accuracy` a share better or worse, `traits` the game's attack traits). Needs `target="enemy"`. A mass attack hits every enemy once. `run(e)` comes after the hits, with `e.resolution` (the game's last hit: `.hit`, `.damage`, `.critical`). The hits fire `hero_hit` with the skill's key.
- Texts: `skill.<key>_text` (its name in the menu) and `skill.<key>_tooltip` in your mod's texts. Battles only for now (not down, not sex events).

## Statuses

_From `SCModKit/scmk_59_status.rpy`._

### `MOD.status(key, icon, duration, stats=None, every_turn=None, group=None, tags=(), infinite=False, skips_turn=False, when="post") -> Status`

Makes a status the game shows and counts like its own (None, with a warning, if the game has changed or another mod already has `key`).
- `icon`: one of the game's icons by name (`"debuff"`, `"defence"`, `"stun"`, `"arousal"`... in `images/interface/status/`) or your own picture (`MOD.asset("calm.png")`, 50 x 50).
- `duration`: turns. `infinite=True`: until taken off. `stats`: the game's stat names and amounts, like its own statuses (`{PERK_STAT_EVADE_MODIFIER: 0.1}`).
- `every_turn(e)`: runs once a turn while it is on (`e.who`, `e.hero` True on the heroine, `e.status`, `e.turns_left` counting this turn). The heroine still acts; `skips_turn=True` makes her (or the enemy) lose the turn, like the game's stun.
- `group`: a new status of the same group replaces the old one. `tags`: the game's status tags (`STATUS_TAG_BATTLE` takes it off when the battle ends).
- `when`: the game's tick it counts down on, `"post"` (after an enemy acts; for the heroine both come at the start of her turn) or `"pre"`.
- Texts: `status.<key>` (its tooltip) and `status.<key>_abbreviation` (optional) in your mod's texts.

### `scmk.status`

Giving, taking and checking statuses, the mods' and the game's own: `give`, `take` and `has` below.

### `scmk.status.give(who, status, refresh=True) -> status or None`

Puts `status` (the object, or a mod status's key) on `who` (`"hero"`, or an enemy). Unlike the game, a status already on gets its full duration back; `refresh=False` leaves it as it is (the game's way). Returns the status on `who`.

### `scmk.status.take(who, key) -> bool`

Takes the status `key` off `who`. False if it wasn't on.

### `scmk.status.has(who, key) -> bool`

True while `who` has the status `key`.

### `scmk.status.set_stat(who, key, stat, value, number=None) -> bool`

Changes one stat of the status `key` while it is on `who` (that one only, not the status everyone gets): `scmk.status.set_stat(enemy, "mymod_armour", PERK_STAT_DEFENCE_MODIFIER, 0.1, number=12)`. `number` shows on its icon in place of its short name (None: its short name again). False when `who` hasn't it.

## Pauses

_From `SCModKit/scmk_63_speed.rpy`._

### `scmk.pause(delay=None, hard=False, ...)`

The same as `renpy.pause`, but never made shorter by the player's "long pauses" setting on the Game page. Use it where your pictures are timed to the pause. (Pauses in gallery replays are never shortened.)

## Motion

_From `SCModKit/scmk_66_motion.rpy`, `SCModKit/scmk_67_rig.rpy`, `SCModKit/scmk_68_rigscene.rpy`._

### `scmk.motion`

Motion for pictures: `Clock`, `frames`, `once_done` and `slide` below. General: a mod says which pictures move.

### `scmk.motion.Clock(period=0.8, mode="smooth", time=None) -> clock`

One clock for a scene's moving parts. `period`: seconds for a whole stroke (in and out). `mode`: "smooth" (eased) or "step" (snaps). It counts real time from when it's made, so a screen the game rebuilds doesn't restart it. `time`: where it reads the time (for tests).

### `clock.set_speed(speed)`

From now on the clock runs `speed` times as fast (1 = as made, 2 = twice), with no jump: every part on it stays in step. `clock.speed` is the speed now; `clock.t()` the clock's own seconds.

### `clock.follow(fn, speed=(0.7, 1.6), force=(0.85, 1.15), every=0.25, glide=0.15)`

From now on the clock's speed and force follow `fn()`, a value from 0 to 1 (her arousal, say; None: as made). The speed goes from `speed[0]` at 0 to `speed[1]` at 1, the force from `force[0]` to `force[1]`, both along `value ** 1.5` (slow to start, so the middle doesn't race). `fn` is asked at most every `every` seconds, and each answer moves them by at most `glide`, so a sudden drop slows the clock down over a moment, never at once. After a rest (nothing read the clock for a second, or a new follow), it starts at its target: nothing was moving. The speed is `set_speed`'s times this times an ease's (below); every change keeps the clock going from where it is, with no jump. `clock.follow(None)` stops following at once.

### `clock.amount() -> float`

The force now (1 = as made): how much of its made motion a part moves. The kit's `slide` and rigs scale by it themselves; scale your own layers' moves by it.

### `clock.ease(to, seconds)`

Eases one more factor on the speed from where it is to `to` over `seconds` (smoothly), and keeps it there: `clock.ease(0.3, 1.0)` slows to 0.3 times in a second, `clock.ease(1.0, 1.0)` goes back. For a climax's slow-down.

### `clock.phase(t=None) -> float`

Where in the stroke it is, 0 to 1 (`t`: seconds since the clock started; now if not given).

### `clock.stroke(t=None) -> int`

How many whole strokes have gone by.

### `clock.depth(t=None) -> float`

How far in, 0 (out) to 1 (deepest), eased in "smooth" mode: 0 at a quarter of the stroke, 1 at three quarters.

### `scmk.motion.frames(paths, fps=None, mode="loop", clock=None, time=None) -> displayable`

Plays pictures (paths or displayables): `mode` "loop" (0,1,2,0,1,2), "pingpong" (0,1,2,1,0) or "once" (to the last, which stays). Timing: `clock` (the whole sequence takes one stroke and stays in step with the clock's other parts), or `fps` (counted from when it's shown). A "once" counts each frame from when it's first drawn, so a pause in the game delays a frame, never skips it.

### `scmk.motion.once_done(d) -> bool`

True when a "once" player has reached its last frame.

### `scmk.motion.slide(moving, static, dx, clock, mask=None, dy=(0, 0), hold=None, size=None) -> displayable`

A layer that slides with the clock's depth: `moving` goes `dx` pixels left at the deepest point (and from `dy[0]` to `dy[1]` down), `static` stays on top. `mask`: a picture whose clear parts hide `moving`. `hold`: a function giving a depth to stay at (0 to 1), or None to follow the clock. `size`: the layers' size, the game's screen if not given.

### `scmk.motion.breathe(rise=2.0, fall=1.5, amount=0.01, paused=None, height=None, pivot=1.0) -> transform`

A slight rise and fall, as the game's own `breath` but settable: the zoom grows by `amount` over `rise` seconds (easing in) and comes back over `fall` (easing out), again and again. Use it where the game uses its breath (`at`): it places the picture as that does (truecenter). `rise`, `fall`, `amount` and `height` may be functions, asked each frame. `paused()` True brings it back to rest within half a second and holds it there; it starts again from rest. `height` (the picture's height in pixels) and `pivot` (0 its top, 1 its bottom edge) keep that point still under the game's centred zoom: a body whose head is a layer of its own breathes about its neck (0.2). In a save it goes as None (the game's screen sets its breath again on its next redraw), so a save never needs the kit or your mod to load.

### `scmk_breath_at(t, rise, fall, amount, height, pivot=1.0) -> (zoom, yoffset)`

The breath's zoom and offset at `t` seconds, for your own drawing.

### `scmk.motion.quality() -> str`

How finely rigs are drawn now: "light", "medium", "high", "ultra" or "extreme" (`SCMK_TIERS`). The player's choice on the Game page (Performance), or Auto's pick for this PC, or "high" until Auto has measured. Auto measures while a rig is drawn (a small probe times the screen's frames while a rig is on it): 1 s to warm up, 3 s on Light (the game's own pace on this PC), then 3 s a tier from Medium up, while the frames keep at 95% of that pace and 95% of them come within 1.25 times Light's. The pace is 95% of Light's frame rate, no more than the screen's rate (or the frame cap) and no less than 60 fps, so a fast screen the game itself can't fill doesn't push every tier down. A tier that doesn't pass is measured once more, and failing twice settles one below. The pick is kept with its pace, per graphics card, screen size and rate (a pick from before 1.0.1 is measured once more); if the game then runs under 80% of that pace for 5 s, one tier lower for the rest of the session.

### `scmk.motion.knobs(tier=None) -> dict`

The settings of a tier (the one now if not given), a copy: `grid` and `shaft_grid` (mesh points across and down), `max_bones` (skin bones drawn), `detail_bones` (a skin's "detail" bones drawn), `rate` (frames a second, 0 = every frame), `samples` (pose table samples a stroke, None = exact), `smooth_keys`, `cum_skinned` (layers on the body bent, or riding a bone), `outline` (fine outlines drawn), `springs` (live secondary motion). The kit's rig follows them by itself; read them for your own layers.

### `scmk.motion.plain(d, st=0, at=0) -> displayable`

The picture under `d`'s wrappers, as a plain image where it can be (Ren'Py's fast way to draw a picture, with no off-screen copy each frame): a path, an image name, a ConditionSwitch or other DynamicDisplayable (its function is called with `st` and `at`, 0 if not given), a Position that places nothing, and a Transform or ATL transform that only moves it (`xoffset`, `yoffset`, a `function`) are looked through. Anything else, or anything that fails, comes back as it was (still drawn, the slower way). For a rig, whose bones do the moving.

### `scmk.motion.rig(skeleton_path, skin_path, mod=None) -> Rig or None`

A rig (a picture bent by a skeleton, on the graphics card) from two files: `skeleton_path` (Spine-style JSON: `bones` with `name`, `parent`, `x`, `y`, `rotation`; `animations` with `translate` and `rotate` keys, straight or `"curve": "stepped"`) and `skin_path` (`size` [w, h] of the picture, `skin` {bone: [x, y, radius]} in the picture's pixels (a fourth number, the bone's strength, 1 if left out: 40 makes the points near it follow it almost alone, as a head must), the first bone holding what no other reaches, `root_floor` its least pull, 0.02 if left out, `dabs` {bone: [[x, y, radius, strength], ...]} for a bone's painting as soft circles added to its pull (SC Mod Studio's Paint makes them; 8 a bone and 32 a skin at most, each bone one with a circle in `skin`), `maps` (a file name beside the skin: each painted bone's painting at the points of the High, Ultra and Extreme grids, which those tiers draw it by instead of its dabs; SC Mod Studio writes it; a wrong one leaves the dabs, with one line in the log),`pin` {"left"/"right"/"top"/"bottom": pixels} for a picture cut off by the screen's edge (the bending fades out over that many pixels, so the edge never moves), `springs` {bone: {"follow": bone, "k": stiffness, "c": damping, "scale": [x, y], "lag": seconds}} for secondary motion: at Extreme the bone swings live on a damped spring behind the sideways move of the bone it follows (its keys below Extreme; make the keys with the same spring), `detail` [bone, ...] for skin bones a low quality tier may leave out (small moves: their points then follow the bones left), and `deep` if the deepest moment isn't where the skin moves furthest). The skeleton's origin is the picture's centre, y up as in Spine. None, with one line in `mod`'s log (the kit's if no mod), when a file is missing or wrong or the game can't draw shaders: show your old pictures then. Make it at init.

### `Rig.pose(t, anim=None, amount=1.0, samples=240, smooth=None, springs=None) -> dict`

Each bone's skin matrix at `t` seconds into `anim` (the first animation if not given), looping, the animation's moves times `amount` (0 none, 1 as made: a force setting): {bone: (a, b, c, d, tx, ty)}, a point (x, y) of the picture goes to (a x + b y + tx, c x + d y + ty), y down. Read from tables of `samples` even steps a stroke, made once (None: from the keys themselves, exact; slower). The last pose is kept, so asking again for the same moment (every layer of one frame) costs nothing: don't change the dict it gives. `smooth`: curves through the keys instead of straight lines; `springs`: the skin's live springs; both as the quality tier says (Extreme) when not given.

### `Rig.pose_mix(parts, amount=1.0, samples=240, smooth=None) -> dict`

Several animations at once, `parts` = `[(anim, t), ...]` (each its own time, looping): each one's moves from the setup pose (translate, rotate) added up, then one pose, as `pose` gives it. Two animations keying different bones move both; two keying one bone add up. No springs in a mix. Since 0.9.15.

### `Rig.at(pose, x, y) -> (x, y)`

Where the picture's point (x, y) is in `pose`, weighted as the graphics card does: to put something on a spot of the bent picture.

### `Rig.displayable(picture, parts=None, overlays=None, clock=None, hold=None, anim=None, extra=None, fallback=None, amount=1.0, redraw=None) -> displayable`

The picture bent by the rig, playing. `parts`: {bone: picture or function} riding one bone rigidly; a function is asked again each frame, so a face the game changes keeps riding. `overlays`: [picture or function] bent by the same skin (a function may give None: not drawn). `clock`: a `scmk.motion.Clock`, the animation then takes one stroke and stays in step with the clock's other parts (without one it plays from when it's shown). `hold`: a function; while it gives True the pose stays at the deepest moment, and nothing is redrawn until the game's next interaction. `extra`: a function(pose) giving more pictures on top, each frame. `fallback`: what to show if the renderer turns out to have no shaders. `amount`: as in `pose`, a number or a function asked each frame. `redraw`: seconds between frames (0: every frame the screen draws; the quality tier's rate if not given). Every picture is the rig's size.

### `Rig.skinned(picture, pose, grid=None) -> layer`

One picture bent by the skin in `pose` (for layers you put together yourself in `extra`): a displayable that keeps its mesh. Keep it and call `layer.set_pose(pose)` each frame (and `layer.set_picture(picture)` when the picture changes): that's much cheaper than a new one each frame. `grid`: the mesh's points across and down (the quality tier's if not given). The layer follows the tier: its mesh and the skin's bones drawn change when the tier does.

### `Rig.rigid(picture, matrix) -> displayable`

One picture moved by one bone's matrix from a pose (a Transform with that matrix).

### `Rig.matrix(m) -> Matrix`

A bone's matrix from a pose as Ren'Py's `Matrix`, for a `matrixtransform` (with `matrixanchor=(0, 0)`): to move a Transform you keep, from its `function`, instead of making a new one each frame.

### `scmk.motion.rig_scene(path, mod=None, active=None, clock=None, amount=None, apply=True) -> RigScene or None`

A scene on a rig from its descriptor, `path` (a `scene.json`; its rig files are named in it, next to it). The descriptor: `"format": 1`; `"skeleton"`, `"skin"` (file names); `"anim"` (the skeleton's animation, its first if left out; without a clock, its first with a length); `"images"` (the prefix of the game's image names it replaces) and `"files"` (the folder of the files the game's screen adds by path, or a `Transform` of a path); `"when"` {"store": "dotted.name", "is": value} or {"store": ..., "in": [values]} or {"shows": name or [names]} (the scene's phase where the rig draws; or `"when_fn"`, the name of a function in the store; `shows`: one of those pictures of the game is on screen, a layer of the scene drew it within the last 0.25 s, a name as a layer's `"for"` names it, one no layer catches refused); `"anims"` [{"when": ..., "anim": name, "pace": n, "deep": share}, ..., {"anim": name}] (the animation each frame: the first whose condition holds; `deep`, the share of the stroke where it is deepest, where a frozen hold stays, its furthest move if left out, one per animation; `pace`, a whole number of strokes per clock stroke, 1 if left out; or `strokes`, a whole number of clock strokes for one of its own; an entry with `"mix": true` is added on top of that one while its condition holds, each at its own pace, held at its own deepest moment); `"clock"` {"offset": strokes}; `"hold"` {"run": name, "freeze": name} (store names: while `run` is False the pose stays, at the deepest moment if `freeze` isn't None, at rest otherwise); `"needs"` {"bones": [...], "points": [...], "files": [...], "rigs": [...]} (checked when it loads); `"rigs"` {name: {"skeleton": file, "skin": file, "anim": name}} (small rigs of the scene's own, `"strokes": n` for one slower than the clock, files in its folder, each made on a picture the size of the scene's: a tongue on a skin of its own); `"pictures"` {name: {"file": path, "crop": "rig", "cut": [x, y, w, h], "at": [x, y], "matrix": [a, b, c, d, tx, ty]} or {"frames": "path{:02d}.webp", "count": n, "at": [x, y]}} (a path without a folder is the rig's folder; `at`: a smaller picture placed there; `matrix`: laid out by that fixed affine, (x, y) to (a x + b y + tx, c x + d y + ty), after `at`, in the rig picture's pixels; a set of frames: the first at rest, the last all the way in, no `matrix`); `"layers"` [{"for": {"image" | "image_prefix" | "file" | "file_prefix": name}, "when": ..., "draw": draw}] (a layer's own `"when"`: drawn by the rig only while it holds too). A draw is one of `{"skin": picture}`, `{"ride": bone, "picture": picture, "bend": true, "move": "translate", "follow": point, "edge": [x0, x1], "grid": knob}`, `{"mask": draw, "shape": draw or {"ref": n}}`, `{"cut": picture}`, `{"frames": set, "ride": bone, "offset": strokes, "loop": true, "strokes": n}` (the frame for how deep the stroke is now, or `offset` strokes on (0 to below 1) while the stroke runs, riding the bone if given; `loop`: first to last and round again; `strokes`: a stroke of its own that many clock strokes long; a held pose holds every draw at the held moment), `{"rig": name, "picture": picture, "ride": bone, "offset": strokes}` (the picture bent by one of the scene's own rigs, posed by its animation at the scene's clock, `offset` strokes on, held as the scene is; riding the main rig's bone if given), `{"group": [draw, ...]}`, each with an optional `"tier": knob` (drawn only where that quality knob is true) and `"when"` (only while that holds), `"else": draw` otherwise. The picture `"self"` is the game's own. `active`: a function, the mod's own gate (its switches, where it may run). `clock`: a `scmk.motion.Clock` (one stroke = the animation). `amount`: a function, the moves' force (1 = as made); the descriptor's `"amount_max": n` draws a force above n as n. None, with one line in `mod`'s log naming the problem, when anything in it is wrong: the game's pictures then show as they are.

### `RigScene.on() -> bool`

True while the rig draws the scene: `active()`, the descriptor's `when`, and a renderer with shaders.

### `RigScene.anims_now() -> [(anim, pace), ...]`

The animations playing now, each with its pace (strokes per clock stroke: `"pace"`'s whole number, or 1/n for an entry with `"strokes": n`, so 0.5 for two clock strokes): the one `"anims"` picks first, then each `"mix": true` entry whose condition holds, added on top. A mix whose check fails is left out (once in the log); the others still play.

### `RigScene.shows(name) -> bool`

True while the game's picture by that name (as a layer's `"for"` names it: an image name after `"images"`, or a file name) is on screen: a layer of the scene drew it within the last `SCMK_RIG_SHOWS_FOR` (0.25) seconds, or in the frame before this one however long that was (after a pause or a slow frame the picture of the frame before still counts). The condition `{"shows": ...}` asks it.

### `RigScene.subrigs -> {name: Rig}`

The scene's own small rigs (its descriptor's `"rigs"`), by name.

### `RigScene.subpose_now(name, offset=0.0) -> pose`

One of the scene's own rigs posed now: its animation at the scene's clock, `offset` strokes on, held as the scene is held (at its own deepest moment, or at rest); worked out once a frame. The `{"rig": name}` draw uses it; a draw of your own can too.

### `RigScene.ready() -> bool`

True while the rig may draw here, whatever the scene's phase: `active()` and a renderer with shaders (`on()` adds the descriptor's `when`). For a mod that picks the game's picture itself and must know beforehand whether the rig will draw it.

### `RigScene.reload() -> None or str`

The scene read again from its files into this same object (what holds it keeps working; its pictures drawn by the new layers from the next frame): None, or why not (the reason also in its mod's log), the scene then as it was. Layers added, taken out or moved (or another `"images"` or `"files"`) aren't swapped in: it gives `SCMK_RS_LAYERS_CHANGED`, and a reload of the scripts reads the scene. SC Mod Studio's live link calls it when one of its files is saved (1.1).

### `RigScene.read_files() -> set of str`

Every file the scene reads: its descriptor, its rig's skeleton and skin, its own small rigs', its pictures and frames; lower case, with "/".

## New scenes

_From `SCModKit/scmk_69_newscene.rpy`._

### `MOD.scene(key, spec) -> bool`

Adds a whole new sex event made of the game's pictures (or yours) by reference. `key` is lower case and starts with your mod id (`"mymod_grind"`): it is also the scene's folder name, its gallery id and its profile key, so `scmk.scene.start` works on it (its pictures are its spec's; its `"enemies"` put it in those enemy types' choice). False, with the field named in your log, when the spec is wrong; the game's names (statuses, enemy types, pictures) are checked when the game starts, and a wrong one switches the scene off with a plain warning. A spec changed between a save and its load: a scene going on in the save plays on as saved, a new layer shows from the next scene, and a position key renamed meanwhile sends the main man to jerk turns for the rest of that scene. The spec is described in API.md, "New scenes".

### `scmk_scene_check(key, spec, mod_id, known=None) -> list`

The mistakes in a scene's spec, as `(field, message)` pairs; empty when it's right. With `known` (the game's names) it checks them too. `scmk.json`'s `"scenes"` and SC Mod Studio use it.

## Sound

_From `SCModKit/scmk_69_sound.rpy`._

### `scmk.sound`

Sound in step with a clock: `Loop` below.

### `scmk.sound.Loop(clock, resolve, at=0.5) -> loop`

A scene's sounds in step with a clock's strokes. `resolve(key)` gives a sound's file for a key, or None (SC mods give the game's `sfx_manager.resolve`). `at`: where in the first half of a stroke its sound starts (0 the start, 1 the deepest point). Only one loop plays at a time: `play` on one stops any other.

### `loop.play(plan)`

Starts the loop, or changes what it plays. `"quiet"`: the game's own channels each part waits for while they play (`{"stroke": ("sfx_action",), "breath": ("sfx_breath",), "moan": ("sfx_reaction",)}`), so the game's one-off sounds aren't doubled. `plan`: `"stroke"` (a key, once a stroke, two channels taking turns so one doesn't cut the last off), `"around"` (a key, quieter, once a stroke: other members), `"breath"` (a key, one after another, `"breath_gap"` seconds apart, at `"breath_volume"`), `"moan"` (a function giving a key) every `"moan_every"` strokes when the last moan is over. Leave out what it shouldn't play.

### `loop.stop(fade=0.15)`

Stops every sound of the loop, fading out over `fade` seconds.

### `loop.playing`

True while the loop plays.

## Data mods (scmk.json)

_From `SCModKit/scmk_70_datamods.rpy`._

### `scmk.mod_json_check(text) -> (data, errors)`

Checks the text of a `mod.json`. Returns the data (None if it can't be read) and a list of mistakes in plain words. A file with `"schema_version": 1` (SCModStore's and the kit's shared format) needs `id`, `name`, `version` and `author`; `game` and `needs` (`{"OtherModId": ">=1.0"}`, `"SCModKit"` included) are ranges: `>=`, `>`, `<=`, `<`, `==`, `!=`, joined by commas; a bare version means `>=`, an empty one any. Versions are digits and dots. Keys it doesn't know are fine. A file without `schema_version` (an older mod) only needs to be an object. SC Mod Studio uses the same check. (Also there as `scmk_mod_json_check`.)

### `scmk.json_check(text, known_events=None, known_statuses=None) -> (data, errors)`

Checks the text of an `scmk.json`. Returns the data (None if it can't be read) and a list of mistakes in plain words, each with its line when known. With `known_statuses` (all status keys there are, like `scmk_known_statuses()` in the game), a status named but not there is a mistake too. The kit, the in-game Mod Maker and the desktop app all use it. (Also there as `scmk_json_check`, for the desktop app.)

## Enemy types

_From `SCModKit/scmk_72_enemytype.rpy`._

### `MOD.enemy_type(key, like, name, stats=None, config=None, lines=None, appears=None, when=None) -> dict or None`

Makes a new enemy type from the game's type `like` (`"bandit"`, `"robber"`, `"beggar"`, `"cultist"`...): its cards, sex events and sounds are the like type's. Returns the type's config (the game's enemy config dict), or None with a warning when `like` isn't a game type or `key` is taken.
- `name`: the type's name in the six languages (`{"en": "Voidsman", ...}`), on its card and in the enemy list.
- `stats`: the game's stats to change (`{ENDURANCE: 600}`); `config`: other keys of the game's enemy config (`"experience"`, `"actions_weights"`, `"kink_weights"`...).
- `lines`: its own battle lines by kind (`"hit"`, `"miss"`, `"bait"`, `"die"`, `"defence"`, `"harassment"`, `"sex"`, `"cum"`), each `{lang: [line, ...]}` (a line is a text, or the game's own template `{"text": ..., "main_values": {...}}`); kinds you leave out are the like type's. Also `"names"` (`{lang: [suffix, ...]}`, the "Scarred" in "Hark, the Scarred Voidsman") and `"tooltip"` (`{lang: text}`).
- `appears`: `{location key: chance}`; in a new expedition there, each ordinary enemy is one of this type with that chance, while `when()` (if given) is True.

### `MOD.game_text(key, texts)`

Answers one of the game's own text keys the game has no text for (`"perks.mymod_x_text"`), from `texts`: `{lang: text}` (English when the player's language is missing), or a function giving the text in the player's language (`lambda: MYMOD.text("x")`), asked each time.

## Perks

_From `SCModKit/scmk_73_perks.rpy`._

### `MOD.perk(key, icon, stats, price, title, help, required=None) -> Perk`

Makes one of the game's perks (None, with a warning, if the key is taken). `icon`: a game perk icon's name (`images/interface/perks/hero/<icon>.png`; a rank suffix `_1`, `_2` is the game's way). `stats`: what she gets, `{stat: amount}`; your own stats start with `_<your mod id in lower case>_`. `price`: in faith. `title`, `help`: six-language texts (or functions, as for `MOD.game_text`), its name and its card's text (after `\n\n• ` the effect lines). `required`: perks (or keys) she needs first: ranks are perks each requiring the one before.

### `MOD.perk_set(key, picture, title, perks, layout="vertical") -> tree`

A tab of your own on the game's skill page: a diamond with `picture` (a picture by path, 150 x 150 is best) and `title` (six languages) that shows `perks` in the game's panel, bought the game's way. Ranks get the I, II, III badges. `layout`: the game's tree layouts, `"vertical"`, `"binary"` or `"circle"`.

## Her pictures

_From `SCModKit/scmk_74_sprite.rpy`._

### `MOD.sprite_stage(fn) -> bool`

Lets `fn(stage)` change her outfit stage (25, 50, 75 or 100) everywhere the game reads it: her battle pictures, her suit, the stats menu, the scenes that follow it. Return a stage or None (no say). Mods are asked in their registration order, each told the stage so far; a switched-off mod isn't asked. False if the game has changed.
