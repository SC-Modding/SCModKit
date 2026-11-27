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
# Errors in the game's own code get a window too, "The game had a problem",
# with a bug report for the game's creator (scmk_64), made by the kit as one
# text file: what happened, the player's last steps, the error, the mods that
# are on. No screenshot is taken. The Game page says whether the kit asks first (one
# click), makes it by itself, or makes none; with none, those errors go straight
# to the usual error screen. Keep playing and Ren'Py's full error screen are
# always there. Errors while the
# game starts (before the main menu) can't show a window yet and also go the
# usual way.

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
            # in the game's own Load list, named "Crash save" (scmk_62)
            return scmk_kit_save("crash", 1, scmk_t("save_name_crash")) is not None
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

    def _scmk_hide_file_screens(filenames):
        # Keep playing after a game error: the screens of the file where it happened, if shown,
        # would fail again at once, so they go away
        game = [f for f in filenames if f and not str(f).replace("\\", "/").startswith(("renpy/", "<"))]
        if not game:
            return
        last = str(game[-1]).replace("\\", "/")
        hidden = []
        try:
            for (name, variant), scr in renpy.renpy.display.screen.screens.items():
                loc = getattr(scr, "location", None) or getattr(getattr(scr, "ast", None), "location", None)
                if loc and str(loc[0]).replace("\\", "/") == last and renpy.get_screen(name):
                    renpy.hide_screen(name)
                    hidden.append(name)
        except Exception as e:
            scmk.log("crash help: could not hide screens: {}".format(e))
        if hidden:
            scmk.log("crash help: hid {} (from {})".format(", ".join(hidden), last))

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
                if scmk_bug_mode() == "off":
                    return usual()
                return _scmk_game_error(te, usual)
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

    def _scmk_game_error(te, usual):
        # an error in the game itself: a bug report for its creator, then keep playing or the full error
        onscreen = scmk_bug_onscreen()          # what the player saw, before any window of the kit
        saved = _scmk_crash_save()
        key = ("<game>", str(te))
        SCMK_CRASH["seen"][key] = SCMK_CRASH["seen"].get(key, 0) + 1
        can_keep = renpy.game.context().next_node is not None and SCMK_CRASH["seen"][key] <= 3
        others = len([f for f in scmk.active_mods() if f != scmk.me.folder])
        err = (getattr(te, "simple", None) or str(te)).rstrip()
        full = getattr(te, "full", None)
        if full:
            err += "\n\n-- Full traceback --\n" + full.rstrip()

        def report():
            return scmk_bug_make(error=err, crash_save=saved, onscreen=onscreen)

        reported = report() if scmk_bug_mode() == "auto" else None
        while True:
            renpy.renpy.ui.reset()
            choice = renpy.game.invoke_in_new_context(
                renpy.renpy.display.error.call_exception_screen, "scmk_crash", mod=None, saved=saved,
                can_keep=can_keep, again=SCMK_CRASH["seen"][key] > 3, game=True, mods=others, reported=reported,
                dup=bool(reported and SCMK_BUG["dup"]))
            scmk.log("crash help (game error): player chose {}".format(choice))
            if choice == "report":
                reported = report() or reported
            elif choice == "open":
                scmk_bug_open_folder()
            else:
                break
        if choice == "keep" and can_keep:
            _scmk_hide_file_screens(_scmk_te_files(te))
            return True
        return usual()

init 1000 python:
    # last, so a handler another mod set is kept and asked when the error isn't from a mod
    if config.exception_handler is not _scmk_exception_handler:
        SCMK_CRASH["prev"] = config.exception_handler
        config.exception_handler = _scmk_exception_handler

screen scmk_crash(mod, saved, can_keep, again, game=False, mods=0, reported=None, dup=False):
    style_prefix "scmk"
    zorder 5000
    modal True

    add Solid("#000c")

    frame:
        align (0.5, 0.5)
        xsize 1120
        background scmk_panel()
        padding (60, 50)
        vbox:
            spacing 16
            if game:
                text scmk_t("crash_title_game") size 32 color "#ffc866"
                text scmk_t("crash_game") size 22 color "#e2d6c4" xsize 1000
                if mods:
                    text scmk_t("crash_game_mods") size 18 color "#c9b9a4" xsize 1000
            else:
                text scmk_t("crash_title") size 32 color "#ffc866"
                text scmk_t("crash_mod", mod=mod) size 22 color "#e2d6c4" xsize 1000 substitute False
            if saved:
                text scmk_t("crash_saved") size 18 color "#c9b9a4" xsize 1000
            if reported:
                text scmk_t("crash_reported_dup" if dup else "crash_reported", path=reported) size 18 color "#9fd49a" xsize 1000 substitute False
                text scmk_t("bug_send") size 17 color "#c9b9a4" xsize 1000
            if again:
                text scmk_t("crash_again") size 18 color "#e0846a" xsize 1000
            elif can_keep:
                text scmk_t("crash_keep_note_game" if game else "crash_keep_note") size 18 color "#8a7f70" xsize 1000
            null height 10
            hbox:
                spacing 24
                xalign 0.5
                if game and not reported:
                    use scmk_crash_button(scmk_t("crash_report"), Return("report"), True, 300)
                if game and reported:
                    use scmk_crash_button(scmk_t("bug_open"), Return("open"), False, 260)
                if can_keep:
                    use scmk_crash_button(scmk_t("crash_keep"), Return("keep"), not game or bool(reported), 260)
                if not game:
                    use scmk_crash_button(scmk_t("crash_off"), Return("off"), False, 340)
                use scmk_crash_button(scmk_t("crash_full"), Return("full"), False, 260)

screen scmk_crash_button(label, act, primary, w):
    style_prefix "scmk"
    button:
        xysize (w, 64)
        padding (0, 0)
        background scmk_art("button_primary" if primary else "button_secondary", (w, 64))
        hover_background scmk_art("button_primary" if primary else "button_secondary", (w, 64), True)
        action act
        text label style scmk_btn_style() size (22 if primary else 20) align (0.5, 0.5)
