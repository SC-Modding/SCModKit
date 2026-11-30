#=============================================================================
# battlejournal_20_battles.rpy  (Battle Journal, an SC Mod Kit example)
#=============================================================================
# More in each entry: how many turns the battle took, how many enemies were in it and the sex event if there was
# one. The end of docs/tutorials/06_BATTLE_JOURNAL.md ("Going further") explains it. It shows:
# - the battle helpers: scmk.battle.turn(), enemies() and sex_event();
# - the battle events: turn_start, turn_end, sex_start, sex_end;
# - a second file adding to a mod without changing the first: a window class made from the first one.
# With a kit older than 0.6.2 (no scmk.battle) this file does nothing and the journal works as before.

init 11 python:

    if "scmk" in globals() and hasattr(scmk, "battle") and JOURNAL.enabled:
        JOURNAL_NOW = {"turns": 0, "enemies": 0, "sex": None}      # the battle going on (not saved)

        def journal_battle_begins(e):
            JOURNAL_NOW.update(turns=0, enemies=len(scmk.battle.enemies()), sex=None)

        def journal_turn_begins(e):
            # the enemies come in during the first turns, so keep the most seen
            JOURNAL_NOW["enemies"] = max(JOURNAL_NOW["enemies"], len(scmk.battle.enemies()))

        def journal_turn_ends(e):
            JOURNAL_NOW["turns"] = e.turn or JOURNAL_NOW["turns"] + 1
            s = scmk.battle.sex_event()
            if s is not None and s.position:
                JOURNAL_NOW["sex"] = s.position                    # how far it went, as the game names it

        def journal_sex_begins(e):
            JOURNAL_NOW["sex"] = JOURNAL_NOW["sex"] or e.scene

        def journal_sex_ends(e):
            JOURNAL.log("sex event ended: {}".format(e.scene))

        def journal_add_details(e):
            # runs after journal_after_battle (added later): the entry it just wrote gets the details
            entries = list(JOURNAL.save_get("entries", []))
            if JOURNAL.get("journal_on") and entries and len(entries[-1]) == 2:
                entries[-1] = list(entries[-1]) + [JOURNAL_NOW["turns"], JOURNAL_NOW["enemies"], JOURNAL_NOW["sex"]]
                JOURNAL.save_set("entries", entries)

        class JournalWindowMore(JournalWindow):
            def rows(self):
                ui = scmk.ui
                rows = [ui.line(journal_t("totals", won=JOURNAL.save_get("won", 0), lost=JOURNAL.save_get("lost", 0))),
                        ui.gap(6)]
                entries = list(reversed(JOURNAL.save_get("entries", [])))
                if not entries:
                    rows.append(ui.line(journal_t("empty"), "dim"))
                for entry in entries:
                    day, result = entry[0], entry[1]
                    text = journal_t("line_" + result, day=day)
                    if len(entry) >= 5:                                     # entries made before 0.3.0 have two parts
                        text += journal_t("line_more", turns=entry[2], enemies=entry[3])
                        if entry[4]:
                            text += journal_t("line_sex")
                    rows.append(ui.line(text, "good" if result == "won" else "bad"))
                return rows

        @JOURNAL.init
        def journal_setup_battles():
            JOURNAL.window("journal", JournalWindowMore())
            JOURNAL.on("battle_start", journal_battle_begins)
            JOURNAL.on("turn_start", journal_turn_begins)
            JOURNAL.on("turn_end", journal_turn_ends)
            JOURNAL.on("sex_start", journal_sex_begins)
            JOURNAL.on("sex_end", journal_sex_ends)
            JOURNAL.on("battle_end", journal_add_details)
