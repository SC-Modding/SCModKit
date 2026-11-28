#=============================================================================
# battlejournal_10.rpy  (Battle Journal, an SC Mod Kit example)
#=============================================================================
# Counts the battles won and lost in this playthrough and lists the last ones.
# Made in docs/tutorials/06_BATTLE_JOURNAL.md, step by step. It shows:
# - an event (battle_end) instead of hooking the game;
# - save data: the journal goes with each save, and a save still loads without the mod;
# - a key (J) and a button on the map (attach_screen), both changeable;
# - its own window, in the kit's look;
# - texts in two languages (translation/en and translation/ru).

init 10 python:

    if "scmk" in globals():
        JOURNAL = scmk.register("BattleJournal", version="0.1.0", game=">=0.15")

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

        def journal_open():
            if scmk.game.in_game():
                renpy.show_screen("journal_window")
                renpy.restart_interaction()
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
            JOURNAL.key("open", "K_j", journal_open, lambda: journal_t("key_open"))
            JOURNAL.on("battle_end", journal_after_battle)
            JOURNAL.attach_screen("map_screen", "journal_map_button", when=lambda: JOURNAL.get("journal_button"))

# a button on the map, under the game's day panel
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

# the journal itself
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
