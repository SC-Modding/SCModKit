#=============================================================================
# scmk_45_modmenu.rpy  (SC Mod Kit)
#=============================================================================
#
# An "Options" button in the game's Modifications menu. It shows while a mod
# built on the kit is picked in the list (and that mod has a settings page,
# or it is the kit itself) and opens the kit window on that mod's tab.
# The menu (screen "modifications") has no place for mod buttons, so a small
# screen is drawn over it. With SCModStore its load order arrows sit there,
# so the button moves left of them.

init -900 python:

    SCMK_MODMENU = "modifications"           # the game's mods screen
    SCMK_BTN_POS = (1600, 222)               # top right of the details panel
    SCMK_BTN_POS_STORE = (1400, 234)         # with SCModStore: left of its arrows
    SCMK_BTN_SIZE = (200, 56)
    SCMK_BTN_SIZE_STORE = (178, 48)
    SCMK_MODMENU_STATE = {"last": None, "tab": None}

    def _scmk_store_on():
        return renpy.has_screen("scmodstore_shop_entry")

    def scmk_btn_pos():
        return SCMK_BTN_POS_STORE if _scmk_store_on() else SCMK_BTN_POS

    def scmk_btn_size():
        return SCMK_BTN_SIZE_STORE if _scmk_store_on() else SCMK_BTN_SIZE

    def scmk_btn_background(hover=False):
        return scmk_art("button_secondary", scmk_btn_size(), hover)

    def _scmk_modmenu_pick():
        try:
            return renpy.get_screen_variable("str_preview", screen=SCMK_MODMENU)
        except Exception:
            pass
        try:
            return renpy.get_screen(SCMK_MODMENU).scope.get("str_preview")
        except Exception:
            return None

    def _scmk_tab_for_folder(folder):
        # the window tab for the mod in that folder, None if it has none
        for m in scmk.mods.values():
            if m.folder and folder and m.folder == folder:
                if m is scmk.me:
                    return m.id if m.page is not None else "_mods"
                return m.id if m.page is not None else None
        return None

    def _scmk_modmenu_watch(*args, **kwargs):
        # every interaction: show or hide the button
        try:
            open_ = bool(renpy.get_screen(SCMK_MODMENU))
            tab = None
            if open_ and not renpy.get_screen("scmk_window"):
                tab = _scmk_tab_for_folder(_scmk_modmenu_pick())
            SCMK_MODMENU_STATE["tab"] = tab
            have = bool(renpy.get_screen("scmk_modmenu_button"))
            if tab and not have:
                renpy.show_screen("scmk_modmenu_button")
                renpy.restart_interaction()
            elif have and not tab:
                renpy.hide_screen("scmk_modmenu_button")
                renpy.restart_interaction()
            state = (open_, tab)
            if state != SCMK_MODMENU_STATE["last"]:
                SCMK_MODMENU_STATE["last"] = state
                scmk.log("modmenu: open={} tab={}".format(open_, tab))
        except Exception as e:
            scmk.log("modmenu: watch failed: {}".format(e))

    def _scmk_modmenu_tick(*args, **kwargs):
        # the list's pick can change without a new interaction of ours, so look a few times a second
        now = _scmk_time.time()
        if now - SCMK_MODMENU_STATE.get("t", 0) >= 0.25:
            SCMK_MODMENU_STATE["t"] = now
            _scmk_modmenu_watch()

    config.start_interact_callbacks.append(_scmk_modmenu_watch)
    config.interact_callbacks.append(_scmk_modmenu_watch)
    config.periodic_callbacks.append(_scmk_modmenu_tick)

screen scmk_modmenu_button():
    style_prefix "scmk"
    zorder 3000
    button:
        pos scmk_btn_pos()
        xysize scmk_btn_size()
        padding (0, 0)
        background scmk_btn_background()
        hover_background scmk_btn_background(True)
        action Function(scmk_open, SCMK_MODMENU_STATE["tab"])
        text scmk_t("options"):
            style scmk_btn_style()
            size 28
            align (0.5, 0.5)
