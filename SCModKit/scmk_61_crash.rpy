#=============================================================================
# scmk_61_crash.rpy  (SC Mod Kit)
#=============================================================================
#
# Crash help. When an error comes while the game runs, the kit looks at where
# it happened. If that was in a mod's files, the player gets a plain window:
# which mod, a crash save (normal difficulty only), and three choices:
#
#   Keep playing          skip the step that failed (offered when Ren'Py can)
#   Turn the mod off      the game's own Modifications list without that mod, then a restart
#   Show the full error   Ren'Py's usual error screen, with the traceback for the mod's author
#
# Errors in the game's own code are left to the game's usual error screen, so
# the game's creator still gets real reports. Errors while the game starts
# (before the main menu) can't show a window yet and also go the usual way.

init -900 python:

    SCMK_CRASH = {"prev": None, "seen": {}}

    def _scmk_path_folder(fn):
        # the enabled mod folder a file belongs to, or None (the game, Ren'Py)
        if not fn:
            return None
        f = str(fn).replace("\\", "/")
        if f.startswith(("renpy/", "common/", "<")) or "/renpy/" in f:
            return None
        for folder, meta in scmk.active_mods().items():
            root = meta.get("path", "").replace("\\", "/").rstrip("/")
            if not root:
                continue
            if f.startswith(root + "/") or ("/mods/" + folder + "/") in ("/" + f):
                return folder
            if not _scmk_os.path.isabs(f):
                try:
                    if _scmk_os.path.isfile(_scmk_os.path.join(root, f)) and not _scmk_os.path.isfile(
                            _scmk_os.path.join(renpy.config.gamedir, f)):
                        return folder
                except Exception:
                    pass
        return None

    def scmk_blame(filenames):
        # the mod to tell the player about, from the files of a traceback (outermost first).
        # The innermost file that is a mod's; when the error is in the game's code but a mod
        # (other than the kit) called it, that mod.
        folders = [_scmk_path_folder(f) for f in filenames]
        if not folders:
            return None
        if folders[-1]:
            return folders[-1]
        kit = scmk.me.folder
        for f in reversed(folders):
            if f and f != kit:
                return f
        return None

    def scmk_mod_name(folder):
        for m in scmk.mods.values():
            if m.folder == folder:
                return m.name
        return scmk.active_mods().get(folder, {}).get("name") or folder

    def _scmk_te_files(te):
        out = []
        try:
            for fr in te.stack:
                out.append(getattr(fr, "filename", None))
        except Exception:
            pass
        return [f for f in out if f]

    def _scmk_crash_save():
        if not scmk_get("scmk_g_crash_save", True) or not scmk_can_save(in_menu_ok=True):
            return False
        try:
            try:
                renpy.take_screenshot()
            except Exception:
                pass
            renpy.save("crash-1", extra_info=getattr(renpy.store, "save_name", "") or "")
            scmk.log("crash save made")
            return True
        except Exception as e:
            scmk.log("crash save failed: {}".format(e))
            return False

    def scmk_mod_screens(folder):
        # names of the screens defined in a mod's files
        out = set()
        try:
            for (name, variant), scr in renpy.renpy.display.screen.screens.items():
                loc = getattr(scr, "location", None) or getattr(getattr(scr, "ast", None), "location", None)
                if loc and _scmk_path_folder(loc[0]) == folder:
                    out.add(name)
        except Exception as e:
            scmk.log("crash help: could not list screens: {}".format(e))
        return sorted(out)

    def _scmk_hide_mod_screens(folder):
        # Keep playing: a screen of that mod that fails would fail again at once, so it goes away
        hidden = []
        for name in scmk_mod_screens(folder):
            if renpy.get_screen(name):
                renpy.hide_screen(name)
                hidden.append(name)
        if hidden:
            scmk.log("crash help: hid the screens of {}: {}".format(folder, ", ".join(hidden)))

    def _scmk_turn_off(folder):
        scmk.log("crash help: turning off {} and restarting".format(folder))
        ms = renpy.store.mod_support
        ms.apply(set(ms.active) - {folder})         # the game's own way; it restarts the game

    def _scmk_exception_handler(te):
        prev = SCMK_CRASH["prev"]
        def usual():
            if prev is not None:
                try:
                    return bool(prev(te))
                except Exception:
                    return False
            return False
        try:
            if not scmk_get("scmk_g_crash", True) or renpy.game.context().init_phase:
                return usual()
            files = _scmk_te_files(te)
            folder = scmk_blame(files)
            scmk.log("error: {}  (from {})".format(te, folder or "the game"))
            if folder is None:
                return usual()
            saved = _scmk_crash_save()
            key = (folder, str(te))
            SCMK_CRASH["seen"][key] = SCMK_CRASH["seen"].get(key, 0) + 1
            can_keep = renpy.game.context().next_node is not None and SCMK_CRASH["seen"][key] <= 3
            # the way Ren'Py shows its own error screen: a fresh widget stack (the error may have
            # come while a screen was half built), a new context, the other layers cleared
            renpy.renpy.ui.reset()
            choice = renpy.game.invoke_in_new_context(
                renpy.renpy.display.error.call_exception_screen, "scmk_crash", mod=scmk_mod_name(folder),
                saved=saved, can_keep=can_keep, again=SCMK_CRASH["seen"][key] > 3)
            scmk.log("crash help: player chose {}".format(choice))
            if choice == "keep" and can_keep:
                _scmk_hide_mod_screens(folder)
                return True
            if choice == "off":
                _scmk_turn_off(folder)
                return True
            return usual()
        except renpy.game.CONTROL_EXCEPTIONS:
            raise
        except Exception as e:
            try:
                scmk.log("crash help failed: {}".format(e))
                scmk.log(_scmk_traceback.format_exc())
            except Exception:
                pass
            return False

init 1000 python:
    # last, so a handler another mod set is kept and asked when the error isn't from a mod
    if config.exception_handler is not _scmk_exception_handler:
        SCMK_CRASH["prev"] = config.exception_handler
        config.exception_handler = _scmk_exception_handler

screen scmk_crash(mod, saved, can_keep, again):
    style_prefix "scmk"
    zorder 5000
    modal True

    add Solid("#000c")

    frame:
        align (0.5, 0.5)
        xsize 1060
        background scmk_panel()
        padding (60, 50)
        vbox:
            spacing 16
            text scmk_t("crash_title") size 32 color "#ffc866"
            text scmk_t("crash_mod", mod=mod) size 22 color "#e2d6c4" xsize 880 substitute False
            if saved:
                text scmk_t("crash_saved") size 18 color "#c9b9a4" xsize 880
            if again:
                text scmk_t("crash_again") size 18 color "#e0846a" xsize 880
            elif can_keep:
                text scmk_t("crash_keep_note") size 18 color "#8a7f70" xsize 880
            null height 10
            hbox:
                spacing 24
                xalign 0.5
                if can_keep:
                    button:
                        xysize (260, 64)
                        padding (0, 0)
                        background scmk_art("button_primary", (260, 64))
                        hover_background scmk_art("button_primary", (260, 64), True)
                        action Return("keep")
                        text scmk_t("crash_keep") style scmk_btn_style() size 22 align (0.5, 0.5)
                button:
                    xysize (340, 64)
                    padding (0, 0)
                    background scmk_art("button_secondary", (340, 64))
                    hover_background scmk_art("button_secondary", (340, 64), True)
                    action Return("off")
                    text scmk_t("crash_off") style scmk_btn_style() size 20 align (0.5, 0.5)
                button:
                    xysize (260, 64)
                    padding (0, 0)
                    background scmk_art("button_secondary", (260, 64))
                    hover_background scmk_art("button_secondary", (260, 64), True)
                    action Return("full")
                    text scmk_t("crash_full") style scmk_btn_style() size 20 align (0.5, 0.5)
