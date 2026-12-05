#=============================================================================
# battlejournal_10.rpy  (Battle Journal, an SC Mod Kit example)
#=============================================================================
# Counts the battles won and lost in this playthrough and lists the last ones.
# Made in docs/tutorials/06_BATTLE_JOURNAL.md, step by step. It shows:
# - an event (battle_end) instead of hooking the game;
# - save data: the journal goes with each save, and a save still loads without the mod;
# - a key (J) and a button on the map (attach_screen), both changeable;
# - its own window, in the game's look, as a class with rows: no screen language;
# - texts in two languages (translation/en and translation/ru).

init 10 python:

    if "scmk" in globals():
        # kit=: only for kits before 0.9.20 (they can't read mod.json); keep it equal to mod.json's "SCModKit"
        JOURNAL = scmk.register("BattleJournal", version="0.3.0", kit=">=0.5.1")

        def journal_t(key, **kw):
            # a text of this mod in the player's language, with {names} filled in
            text = JOURNAL.text(key)
            return text.format(**kw) if kw else text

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

        # the journal: the kit draws the window (panel, Escape, Close, the game's fonts); this says what is in it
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

        def journal_open():
            if scmk.game.in_game():
                JOURNAL.open_window("journal")
            else:
                renpy.notify(journal_t("only_in_game"))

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

# a button on the map, under the game's day panel, in the game's art
screen journal_map_button():
    zorder 50
    use scmk_game_button(journal_t("button"), Function(journal_open), size=(230, 50), pos=(24, 205))
