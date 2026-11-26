#=============================================================================
# scmk_62_saves.rpy  (SC Mod Kit)
#=============================================================================
#
# Autosaves, quick save and quick load, on normal difficulty only (the game
# has no saves on hard, on purpose).
#
# - Autosave each time the player comes back to the map (label "map"), once
#   the map is on screen: between events and battles, never in the middle.
# - Autosave when leaving: the game's Quit and Main menu buttons ask Ren'Py
#   for an autosave, which the game has switched off; the kit lets it through.
# - Quick save / quick load: kit keys (F5, F6 by default).
# - The game's load screen only lists its 50 slots, so a button there opens
#   the kit's list of autosaves, quick saves and the crash save. Loading goes
#   through the game's own FileLoad, which handles a save that fails to load.

init -900 python:

    SCMK_SAVE = {"map_at": None, "quick_slots": 3}
    SCMK_SAVE_PAGES = [("auto", "saves_auto"), ("quick", "saves_quick"), ("crash", "saves_crash")]

    def scmk_key_bound_text(full):
        for k in SCMK_KEYS:
            if k.full == full:
                return scmk_key_text(k.bound)
        return "-"

    def _scmk_loadsave():
        return renpy.renpy.loadsave

    _scmk_force_autosave = renpy.force_autosave

    def scmk_autosave(screenshot=True):
        # an autosave now, if the game allows saving here; True if one was started
        if not scmk_can_save(in_menu_ok=True):
            return False
        # block=True: saved here and now. Ren'Py's background autosave gives up when anything
        # in the game changes while it writes, which on the map (moving stars) is most of the time.
        config.autosave_slots = int(scmk_get("scmk_g_autosave_slots", 5))
        was = config.has_autosave
        config.has_autosave = True
        t0 = _scmk_time.time()
        try:
            _scmk_force_autosave(take_screenshot=screenshot, block=True)
        finally:
            config.has_autosave = was
        scmk.log("autosave ({:.0f} ms)".format((_scmk_time.time() - t0) * 1000))
        return True

    def _scmk_autosave_on_leave(*args, **kwargs):
        # the game's Quit and Main menu buttons call this (Ren'Py's force_autosave)
        if config.has_autosave:
            return _scmk_force_autosave(*args, **kwargs)
        if scmk_get("scmk_g_autosave", True) and scmk_get("scmk_g_autosave_quit", True):
            scmk_autosave(screenshot=bool(kwargs.get("take_screenshot", args[0] if args else False)))

    renpy.force_autosave = _scmk_autosave_on_leave

    # ---- autosave on the map ------------------------------------------------
    def _scmk_save_label(label, abnormal):
        if label == "map":
            SCMK_SAVE["map_at"] = _scmk_time.time()

    def _scmk_save_tick(*args, **kwargs):
        t = SCMK_SAVE["map_at"]
        if t is None or _scmk_time.time() - t < 0.8:
            return
        if not renpy.get_screen("map_screen") or _scmk_kit_window_open():
            if _scmk_time.time() - t > 30:
                SCMK_SAVE["map_at"] = None          # left the map again before it showed
            return
        SCMK_SAVE["map_at"] = None
        if scmk_get("scmk_g_autosave", True):
            try:
                scmk_autosave(screenshot=True)
            except Exception as e:
                scmk.log("autosave failed: {}".format(e))
                scmk.log(_scmk_traceback.format_exc())

    config.label_callbacks.append(_scmk_save_label)
    config.periodic_callbacks.append(_scmk_save_tick)

    # ---- quick save and quick load ---------------------------------------
    def scmk_quicksave():
        if not scmk_can_save():
            renpy.notify(scmk_t("n_no_save_here"))
            return False
        ls = _scmk_loadsave()
        try:
            renpy.take_screenshot()
        except Exception:
            pass
        ls.cycle_saves("quick-", SCMK_SAVE["quick_slots"])
        renpy.save("quick-1", extra_info=getattr(renpy.store, "save_name", "") or "")
        scmk.log("quick save")
        renpy.notify(scmk_t("n_quicksaved"))
        return True

    def scmk_quickload():
        if getattr(renpy.store, "_in_replay", None):
            return False
        if not renpy.can_load("quick-1"):
            renpy.notify(scmk_t("n_no_quick"))
            return False
        scmk.log("quick load")
        renpy.run(FileLoad(1, page="quick", confirm=not renpy.store.main_menu))
        return True

    # ---- the list --------------------------------------------------------
    def scmk_saves_rows():
        # [(page, slot, title)] of the autosaves, quick saves and crash save that exist, newest first per kind
        rows = []
        for page, text in SCMK_SAVE_PAGES:
            for n in range(1, 11):
                if renpy.can_load("{}-{}".format(page, n)):
                    title = scmk_t(text, n=n)
                    rows.append((page, n, title))
        return rows

    def scmk_saves_card(page, n):
        # (date text, stats text or "", compatible)
        date = FileTime(n, format="%d.%m.%Y · %H:%M", page=page) or ""
        meta = FileJson(n, page=page) or {}
        try:
            ok = is_save_slot_compatible(bool(date), meta)
        except Exception:
            ok = True
        stats = ""
        card = meta.get("save_card")
        if ok and card:
            try:
                stats = save_card_stats(card)
            except Exception:
                stats = ""
        return date, stats, ok

    def scmk_saves_open():
        renpy.hide_screen("scmk_window")
        renpy.show_screen("scmk_saves")
        renpy.restart_interaction()

init -899 python:
    scmk.me.key("quicksave", "K_F5", lambda: scmk_quicksave(), lambda: scmk_t("key_quicksave"))
    scmk.me.key("quickload", "K_F6", lambda: scmk_quickload(), lambda: scmk_t("key_quickload"))

# a button on the game's load screen that opens the list: in the empty space
# under the screen's title, in the look of the game's own buttons there
init -900 python:
    SCMK_SAVES_BTN = {"pos": (16, 170), "size": (410, 85),
                      "idle": "images/interface/button_short_idle.png",
                      "hover": "images/interface/button_short_hover.png"}

    def scmk_saves_btn_bg(hover=False):
        p = SCMK_SAVES_BTN["hover" if hover else "idle"]
        if renpy.loadable(p):
            return Transform(p, xysize=SCMK_SAVES_BTN["size"])
        return scmk_art("button_secondary", SCMK_SAVES_BTN["size"], hover)

    def scmk_saves_btn_style():
        try:
            return renpy.store.translation.button_style
        except Exception:
            return scmk_btn_style()

screen scmk_saves_button():
    style_prefix "scmk"
    zorder 150
    button:
        pos SCMK_SAVES_BTN["pos"]
        xysize SCMK_SAVES_BTN["size"]
        padding (0, 0)
        background scmk_saves_btn_bg()
        hover_background scmk_saves_btn_bg(True)
        action Show("scmk_saves")
        text scmk_t("saves_button") style scmk_saves_btn_style() align (0.5, 0.5)

init -899 python:
    scmk.me.attach_screen("load", "scmk_saves_button")

screen scmk_saves():
    style_prefix "scmk"
    zorder 2000
    modal True
    key "K_ESCAPE" action Hide("scmk_saves")
    key "game_menu" action Hide("scmk_saves")

    add Solid("#000a")

    frame:
        align (0.5, 0.5)
        xysize (1180, 900)
        background scmk_panel()
        padding (50, 40)
        vbox:
            spacing 12
            text scmk_t("saves_title") size 30 color "#ffc866"
            $ save_rows = scmk_saves_rows()
            viewport:
                ysize 680
                scrollbars "vertical"
                mousewheel True
                vscrollbar_xsize 8
                vscrollbar_base_bar Solid("#2a221c")
                vscrollbar_thumb Solid("#7a6248")
                vscrollbar_unscrollable "hide"
                vbox:
                    spacing 10
                    if not save_rows:
                        text scmk_t("saves_empty") size 20 color "#e2d6c4" xsize 1040
                    for page, n, title in save_rows:
                        $ save_date, save_stats, save_ok = scmk_saves_card(page, n)
                        frame:
                            xsize 1040
                            padding (14, 10)
                            background scmk_art("row_normal", (1040, 164))
                            hbox:
                                spacing 20
                                add Transform(FileScreenshot(n, page=page), xysize=(256, 144), fit="contain") yalign 0.5
                                vbox:
                                    xsize 560
                                    yalign 0.5
                                    spacing 4
                                    text title size 22 color "#ffc866"
                                    text save_date size 18 color "#c9b9a4"
                                    if save_stats:
                                        text save_stats size 17 color "#e2d6c4" substitute False
                                    if not save_ok:
                                        text scmk_t("saves_old") size 16 color "#e0846a"
                                if save_ok:
                                    button:
                                        yalign 0.5
                                        xysize (160, 56)
                                        padding (0, 0)
                                        background scmk_art("button_primary", (160, 56))
                                        hover_background scmk_art("button_primary", (160, 56), True)
                                        action [Hide("scmk_saves"), FileLoad(n, page=page, confirm=not main_menu)]
                                        text scmk_t("saves_load") style scmk_btn_style() size 24 align (0.5, 0.5)
            button:
                xalign 0.5
                xysize (230, 64)
                padding (0, 0)
                background scmk_art("button_secondary", (230, 64))
                hover_background scmk_art("button_secondary", (230, 64), True)
                action Hide("scmk_saves")
                text scmk_t("close") style scmk_btn_style() size 26 align (0.5, 0.5)
