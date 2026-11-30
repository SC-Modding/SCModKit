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
        JOURNAL = scmk.register("BattleJournal", version="0.3.0", game=">=0.15", kit=">=0.5.1")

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

## 5. The journal window (a class, no screen language)
The kit draws the window: the game's framed panel, a dark backdrop, Escape and a Close button in the player's language, the game's fonts. You only say what is in it, by overriding `rows()` of `scmk.ui.Window`:

```python
        class JournalWindow(scmk.ui.Window):
            width = 760

            def title(self):                    # a method, so it follows the player's language
                return journal_t("title")

            def rows(self):
                ui = scmk.ui
                rows = [ui.line(journal_t("totals", won=JOURNAL.save_get("won", 0), lost=JOURNAL.save_get("lost", 0))),
                        ui.gap(6)]
                entries = list(reversed(JOURNAL.save_get("entries", [])))
                if not entries:
                    rows.append(ui.line(journal_t("empty"), "dim"))
                for day, result in entries:
                    rows.append(ui.line(journal_t("line_" + result, day=day), "good" if result == "won" else "bad"))
                return rows
```

- `rows()` runs each time the window is drawn, so it always shows the latest numbers.
- `ui.line(text, tone)`: tones `"dim"`, `"good"`, `"bad"`, `"warn"`, `"accent"`. Other rows: `ui.heading`, `ui.gap`, `ui.pair(label, value)`, `ui.bar(value, max)`, `ui.button(text, fn)`, `ui.image(path)`. See [Screens](../code/SCREENS.md).
- If `rows()` raises, the window shows one line saying so and the game goes on; the details are in your log.

## 6. Open it (a key)

```python
        def journal_open():
            if scmk.game.in_game():
                JOURNAL.open_window("journal")
            else:
                renpy.notify(journal_t("only_in_game"))
```

On the main menu there's no playthrough, so no journal: `scmk.game.in_game()` checks.

## 7. Set it all up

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
            JOURNAL.window("journal", JournalWindow())
            JOURNAL.key("open", "K_j", journal_open, lambda: journal_t("key_open"))
            JOURNAL.on("battle_end", journal_after_battle)
            JOURNAL.attach_screen("map_screen", "journal_map_button", when=lambda: JOURNAL.get("journal_button"))
```

- Labels are **functions** (`lambda: ...`), so they follow the language when the player changes it.
- `JOURNAL.window("journal", JournalWindow())`: the window, by name. `JOURNAL.open_window("journal")` shows it, `JOURNAL.close_window("journal")` hides it.
- `JOURNAL.key("open", "K_j", ...)`: J by default. If another mod wants J, the second gets none until the player picks one on the Keys page.
- `attach_screen("map_screen", ...)`: our button shows while the game's map does, and while the switch is on.

![The settings page](../img/tutorials/t06_page.jpg)

## 8. The button on the map
A button in the game's own art, under its day panel. Screens go outside `init python`, at the left edge of the file:

```python
screen journal_map_button():
    zorder 50
    use scmk_game_button(journal_t("button"), Function(journal_open), size=(230, 50), pos=(24, 205))
```

- `pos=(24, 205)`: under the game's day panel. The game's screen is 1920 x 1080.
- `scmk_game_button` is the game's own button picture and font (all languages, Chinese too). `primary=True` gives the red one.
- A panel of rows on the map instead of a button: `scmk.ui.Hud`, and something you draw yourself (animated, draggable): `scmk.ui.Widget`. Both in [Screens](../code/SCREENS.md).

![The Journal button on the map](../img/tutorials/t06_map.jpg)

![The journal](../img/tutorials/t06_window.jpg)

## 9. Try it
Copy the folder into the game's `mods`, tick it with SC Mod Kit, restart. Win and lose a few battles, press J.

Test runner, without playing (`start:` needs a small label that starts a playthrough; see [Getting started](../code/GETTING_STARTED.md)). The kit's events can be sent by hand to see your code react:

```
--steps "set:scmk.emit('battle_end', result='win', won=True)||log:JOURNAL.save_get('won')"
```

Check the **Keys** tab: "Battle Journal: Open the journal = J".

![The Keys tab with the journal's key](../img/tutorials/t06_keys.jpg)

## 10. Going further: what happened in each battle
The example's second file, `battlejournal_20_battles.rpy`, adds to the journal without changing the first one. Each entry also gets how many turns the battle took, how many enemies were in it, and the sex event if there was one ("Day 3: won, 6 turns, 2 enemies, with a sex event"). It uses the battle helpers of SC Mod Kit 0.6.2:

- `scmk.battle.turn()`, `scmk.battle.enemies()` and `scmk.battle.sex_event()` read what is going on;
- the events `turn_start`, `turn_end`, `sex_start` and `sex_end` say when it changes;
- `class JournalWindowMore(JournalWindow)` takes the first file's window and changes only its `rows()`; `JOURNAL.window("journal", JournalWindowMore())` puts it in place of the first one;
- its `battle_end` function runs after the first file's (functions run in the order they were added), so the entry it adds to is already written.

Entries saved before keep their two parts and show as before. With an older kit the file does nothing. More in [the API](../code/API.md#battles).

## 11. Where to go from here
- A **hook** for something no event covers: [Hooks](../code/HOOKS.md).
- Count more: listen to `orgasm` or `new_day` too.
- Let other mods know: `scmk.emit("BattleJournal.recorded", result=result)`.
- Every function of the kit: [the reference](../reference/API_REFERENCE.md).
