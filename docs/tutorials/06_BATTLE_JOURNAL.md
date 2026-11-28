# 6. Battle Journal: a bigger coded mod

A journal of the battles in each playthrough: how many won and lost, and the last twelve, day by day. It opens with **J** or a **Journal** button on the map. Along the way you use most of the kit:

| Part | Kit feature |
|---|---|
| count each battle | an **event**, `battle_end` |
| keep the count with the save | **save data** |
| open it with J | a **key** players can change |
| a button on the map | **attach_screen** |
| the journal window | a **screen** of your own, in the kit's look |
| English and Russian | **translation files** |
| three switches | a **settings page** |

The finished mod is `examples\BattleJournal`. Do [Second Wind](../code/TUTORIAL.md) first if Python in Ren'Py is new to you.

## 1. The mod's folder

```
python -I tools\scmk_new.py BattleJournal --from MyMod --author "your name" --out C:\mods
```

Then empty `battlejournal_10_main.rpy` (we write it from scratch) and delete the other `.rpy` the template made. Keep `mod.json` and `README.txt`, and write in `README.txt` what the mod does.

We use the prefix `journal_` and the handle `JOURNAL` (shorter than the generated `battlejournal_`; any prefix works if it's yours alone).

## 2. Texts first
Players see words, so put them in files, one per language. The game loads every `translation/<lang>/*.json` it finds, mods' too.

`translation/en/mod_BattleJournal.json`:

```json
{
  "title": "Battle Journal",
  "button": "Journal",
  "totals": "Won: {won}    Lost: {lost}",
  "empty": "No battles yet in this playthrough.",
  "line_won": "Day {day}: won",
  "line_lost": "Day {day}: lost",
  "notify_won": "Journal: a battle won.",
  "notify_lost": "Journal: a battle lost.",
  "only_in_game": "The journal opens during a playthrough.",
  "close": "Close",
  "opt_on": "Keep the journal",
  "opt_on_tip": "Counts every battle won and lost in this playthrough.",
  "opt_notify": "A notice after each battle",
  "opt_button": "Journal button on the map",
  "opt_button_tip": "The button under the day panel. The J key works either way.",
  "key_open": "Open the journal"
}
```

`translation/ru/mod_BattleJournal.json` has the same keys in Russian (see the example). A language without a file shows English. The file name must be `mod_<your id>.json`, and an English one must exist.

`{won}`, `{day}` are filled in by the code.

## 3. Register, and a text helper

```python
init 10 python:

    if "scmk" in globals():
        JOURNAL = scmk.register("BattleJournal", version="0.1.0", game=">=0.15")

        def journal_t(key, **kw):
            # a text of this mod in the player's language, with {names} filled in
            text = JOURNAL.text(key)
            return text.format(**kw) if kw else text
```

`JOURNAL.text("title")` reads `mod_BattleJournal.title` in the player's language.

## 4. Count each battle (event + save data)

```python
        def journal_after_battle(e):
            if not JOURNAL.get("journal_on"):
                return
            result = "won" if e.won else "lost"
            JOURNAL.save_set(result, JOURNAL.save_get(result, 0) + 1)
            entries = list(JOURNAL.save_get("entries", []))
            entries.append([scmk.game.day, result])
            JOURNAL.save_set("entries", entries[-12:])          # the last 12 battles
            if JOURNAL.get("journal_notify"):
                renpy.notify(journal_t("notify_" + result))
```

- `e.won` is True for a win (also a compromised one). See [Events](../code/EVENTS.md).
- `save_get` / `save_set` keep values **in the save**: load an older save and the journal is as it was then. Only plain values (numbers, text, lists): a save still loads if your mod is removed.
- `scmk.game.day` is the day number.

## 5. Open it (a key)

```python
        def journal_open():
            if scmk.game.in_game():
                renpy.show_screen("journal_window")
                renpy.restart_interaction()
            else:
                renpy.notify(journal_t("only_in_game"))
```

On the main menu there's no playthrough, so no journal: `scmk.game.in_game()` checks.

## 6. Set it all up

```python
        @JOURNAL.init
        def journal_setup():
            page = JOURNAL.settings(lambda: journal_t("title"))
            page.toggle("journal_on", lambda: journal_t("opt_on"), default=True, at_once=True,
                        tip=lambda: journal_t("opt_on_tip"))
            page.toggle("journal_notify", lambda: journal_t("opt_notify"), default=True, at_once=True,
                        show_if="journal_on")
            page.toggle("journal_button", lambda: journal_t("opt_button"), default=True, at_once=True,
                        tip=lambda: journal_t("opt_button_tip"))
            JOURNAL.key("open", "K_j", journal_open, lambda: journal_t("key_open"))
            JOURNAL.on("battle_end", journal_after_battle)
            JOURNAL.attach_screen("map_screen", "journal_map_button", when=lambda: JOURNAL.get("journal_button"))
```

- Labels are **functions** (`lambda: ...`), so they follow the language when the player changes it.
- `JOURNAL.key("open", "K_j", ...)`: J by default. If another mod wants J, the second gets none until the player picks one on the Keys page.
- `attach_screen("map_screen", ...)`: our button shows while the game's map does, and while the switch is on.

![The settings page](../img/tutorials/t06_page.jpg)

## 7. The button on the map
Screens go outside `init python`, at the left edge of the file:

```python
screen journal_map_button():
    style_prefix "scmk"
    zorder 50
    button:
        pos (24, 205)
        xysize (230, 50)
        padding (0, 0)
        background scmk.ui.art("button_secondary", (230, 50))
        hover_background scmk.ui.art("button_secondary", (230, 50), True)
        action Function(journal_open)
        text journal_t("button") style scmk.ui.button_style() size 22 align (0.5, 0.5)
```

- `pos (24, 205)`: under the game's day panel. The game's screen is 1920 x 1080.
- `scmk.ui.art("button_secondary", ...)` is the game's own button picture; `scmk.ui.button_style()` the game's button font (all languages, Chinese too).

![The Journal button on the map](../img/tutorials/t06_map.jpg)

## 8. The journal window

```python
screen journal_window():
    style_prefix "scmk"
    modal True
    zorder 1500
    key "K_ESCAPE" action Hide("journal_window")

    add Solid("#000a")
    frame:
        align (0.5, 0.5)
        xsize 760
        background scmk.ui.panel()
        padding (50, 40)
        vbox:
            spacing 10
            text journal_t("title") size 32 color "#ffc866"
            text journal_t("totals", won=JOURNAL.save_get("won", 0), lost=JOURNAL.save_get("lost", 0)) size 22 color "#e2d6c4"
            null height 6
            $ journal_entries = list(reversed(JOURNAL.save_get("entries", [])))
            if not journal_entries:
                text journal_t("empty") size 19 color "#8a7f70"
            for journal_day, journal_result in journal_entries:
                text journal_t("line_" + journal_result, day=journal_day) size 19 color ("#9fd49a" if journal_result == "won" else "#e0846a")
            null height 10
            textbutton journal_t("close") action Hide("journal_window") text_size 20 text_color "#c9b9a4" text_hover_color "#ffc866"
```

- `modal True`: clicks don't reach the game behind it. `zorder 1500`: above the game, under the kit's window (2000).
- `scmk.ui.panel()`: the game's framed panel.
- Escape closes it.

![The journal](../img/tutorials/t06_window.jpg)

## 9. Try it
Copy the folder into the game's `mods`, tick it with SC Mod Kit, restart. Win and lose a few battles, press J.

Test runner, without playing (`start:` needs a small label that starts a playthrough; see [Getting started](../code/GETTING_STARTED.md)). The kit's events can be sent by hand to see your code react:

```
--steps "set:scmk.emit('battle_end', result='win', won=True)||log:JOURNAL.save_get('won')"
```

Check the **Keys** tab: "Battle Journal: Open the journal = J".

![The Keys tab with the journal's key](../img/tutorials/t06_keys.jpg)

## 10. Where to go from here
- A **hook** for something no event covers: [Hooks](../code/HOOKS.md).
- Count more: listen to `orgasm` or `new_day` too.
- Let other mods know: `scmk.emit("BattleJournal.recorded", result=result)`.
- Every function of the kit: [the reference](../reference/API_REFERENCE.md).
