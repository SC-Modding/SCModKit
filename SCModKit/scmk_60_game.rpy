#=============================================================================
# scmk_60_game.rpy  (SC Mod Kit)
#=============================================================================
#
# The kit's own page, "Game": a few extra comforts for playing, each
# with its own switch. The game's design stays as it is: nothing here saves
# on hard difficulty (the game has no saves there on purpose), and the start
# warning is always shown.
#
#   Safety       crash help, a save before the error window   (scmk_61_crash.rpy)
#   Saving       autosaves, quick save and load keys            (scmk_62_saves.rpy)
#   Speed        start warning, long pauses                     (scmk_63_speed.rpy)
#   Performance  picture memory, loading ahead, frame rate, power saving (here)

init -900 python:

    # ---- when may the kit save for the player? -------------------------------
    def scmk_in_game():
        # True while a playthrough runs (not the main menu, not a gallery replay)
        s = renpy.store
        return (not s.main_menu) and (not getattr(s, "_in_replay", None)) and getattr(s, "game", None) is not None

    def scmk_can_save(in_menu_ok=False):
        # the game's own rule (normal difficulty only), and not in a replay or the main menu.
        # in_menu_ok: also from the game menu (quit, main menu); otherwise only while playing.
        if not scmk_in_game():
            return False
        try:
            if not renpy.store.game.is_normal_difficulty():
                return False
        except Exception:
            return False
        if not in_menu_ok and renpy.context_nesting_level() > 0:
            return False
        try:
            if not renpy.store.config.save:
                return False
        except Exception:
            pass
        return True

    # ---- performance: read at start ---------------------------------------
    SCMK_CACHE_MB = {"normal": None, "more": 800, "most": 1200}     # None: leave the game's setting
    SCMK_PREDICT = {"normal": None, "more": 64}

    def _scmk_perf_apply_prefs(*args):
        # frame rate and power saving are Ren'Py preferences: they apply at once
        fps = scmk_get("scmk_g_fps", "game")
        if fps == "screen":
            renpy.game.preferences.gl_framerate = None
        elif fps in (60, 30):
            renpy.game.preferences.gl_framerate = fps
        power = scmk_get("scmk_g_power", "game")
        if power in ("auto", True, False):
            renpy.game.preferences.gl_powersave = power

init -899 python:

    def _scmk_game_page():
        page = scmk.me.settings(lambda: scmk_t("tab_game"))
        T = scmk_t

        page.section(lambda: T("g_sec_safety"))
        page.toggle("scmk_g_crash", lambda: T("g_crash"), default=True, at_once=True, tip=lambda: T("g_crash_tip"))
        page.toggle("scmk_g_crash_save", lambda: T("g_crash_save"), default=True, at_once=True,
                    show_if="scmk_g_crash", tip=lambda: T("g_crash_save_tip"))

        page.section(lambda: T("g_sec_bugs"))
        page.note(lambda: T("g_bug_note", key=scmk_key_bound_text("SCModKit.bugreport")))
        page.choice("scmk_g_bug_mode", lambda: T("g_bug_mode"),
                    [("ask", lambda: T("g_bug_ask")), ("auto", lambda: T("g_bug_auto")), ("off", lambda: T("g_bug_off"))],
                    default="ask", at_once=True, tip=lambda: T("g_bug_mode_tip"))
        page.button(lambda: T("g_bug_open"), lambda: scmk_bug_open_folder())

        page.section(lambda: T("g_sec_saving"))
        page.note(lambda: T("g_saving_note"))
        page.toggle("scmk_g_autosave", lambda: T("g_autosave"), default=True, at_once=True, tip=lambda: T("g_autosave_tip"))
        page.slider("scmk_g_autosave_slots", lambda: T("g_autosave_slots"), 1, 10, default=3, at_once=True,
                    show_if="scmk_g_autosave", tip=lambda: T("g_autosave_slots_tip"))
        page.toggle("scmk_g_autosave_quit", lambda: T("g_autosave_quit"), default=True, at_once=True,
                    show_if="scmk_g_autosave", tip=lambda: T("g_autosave_quit_tip"))
        page.note(lambda: T("g_quick_note", save=scmk_key_bound_text("SCModKit.quicksave"),
                            load=scmk_key_bound_text("SCModKit.quickload")))

        page.section(lambda: T("g_sec_speed"))
        page.toggle("scmk_g_splash", lambda: T("g_splash"), default=False, at_once=True,
                    on_change=lambda v: _scmk_splash_apply(), tip=lambda: T("g_splash_tip"))
        page.slider("scmk_g_pauses", lambda: T("g_pauses"), 25, 100, step=25, default=100, fmt="{}%",
                    at_once=True, on_change=_scmk_pause_install, tip=lambda: T("g_pauses_tip"))

        page.section(lambda: T("g_sec_perf"))
        page.choice("scmk_g_cache", lambda: T("g_cache"),
                    [("normal", lambda: T("g_normal")), ("more", lambda: T("g_more")), ("most", lambda: T("g_most"))],
                    default="normal", tip=lambda: T("g_cache_tip"))
        page.choice("scmk_g_predict", lambda: T("g_predict"),
                    [("normal", lambda: T("g_normal")), ("more", lambda: T("g_more"))],
                    default="normal", tip=lambda: T("g_predict_tip"))
        page.choice("scmk_g_fps", lambda: T("g_fps"),
                    [("game", lambda: T("g_auto")), ("screen", lambda: T("g_fps_screen")), (60, "60"), (30, "30")],
                    default="game", at_once=True, on_change=_scmk_perf_apply_prefs, tip=lambda: T("g_fps_tip"))
        page.choice("scmk_g_power", lambda: T("g_power"),
                    [("game", lambda: T("g_auto")), (True, lambda: T("g_on")), (False, lambda: T("g_off"))],
                    default="game", at_once=True, on_change=_scmk_perf_apply_prefs, tip=lambda: T("g_power_tip"))

        page.section(lambda: T("g_sec_making"))
        page.toggle("scmk_g_maker", lambda: T("g_maker"), default=False, at_once=True, tip=lambda: T("g_maker_tip"))
        return page

    scmk.me.init(_scmk_game_page)

init 999 python:
    # after the game's own settings, before the display starts
    _scmk_mb = SCMK_CACHE_MB.get(scmk_get("scmk_g_cache", "normal"))
    if _scmk_mb:
        config.image_cache_size_mb = max(config.image_cache_size_mb or 0, _scmk_mb)
        scmk.log("performance: picture memory {} MB".format(config.image_cache_size_mb))
    _scmk_pred = SCMK_PREDICT.get(scmk_get("scmk_g_predict", "normal"))
    if _scmk_pred:
        config.predict_statements = max(config.predict_statements or 0, _scmk_pred)
        scmk.log("performance: load ahead {} statements".format(config.predict_statements))
    try:
        _scmk_perf_apply_prefs()
    except Exception as e:
        scmk.log("performance: preferences not applied: {}".format(e))
