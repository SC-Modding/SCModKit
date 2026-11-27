#=============================================================================
# scmk_62_saves.rpy  (SC Mod Kit)
#=============================================================================
#
# Autosaves, quick save and quick load, on normal difficulty only (the game
# has no saves on hard, on purpose). They go in the game's own Save / Load
# list, named "Autosave", "Quick save" and "Crash save", with the game's own
# picture, day and stats; there is no list of the kit's own.
#
# - Autosave each time the player comes back to the map (label "map"), once
#   the map is on screen: between events and battles, never in the middle.
# - Autosave on the daily report after sleeping (the game's sleep_screen), once
#   it is on screen: the start of a new day. Loading it shows the report again.
# - Autosave when leaving: the game's Quit and Main menu buttons ask Ren'Py
#   for an autosave, which the game has switched off; the kit lets it through.
# - Quick save / quick load: kit keys (F5, F6 by default).
#
# The player's own saves are never written over. A save the kit makes is marked
# as the kit's in the save itself (scmk_kind, and the name it was given). A new
# one goes in the first empty slot; once there are as many as the player keeps,
# the oldest of that kind is replaced. A kit save the player renamed, or saved
# over with Save Game, is the player's from then on. With every slot taken by the
# player's saves, no autosave is made, and the player is told once.

init -900 python:

    SCMK_SAVE = {"map_at": None, "screen_at": None, "screen_seen": False, "kind": None, "full_told": False}
    SCMK_AUTOSAVE_SCREENS = ("sleep_screen",)          # the game's screens that are a good moment to save
    SCMK_GAME_SLOTS = (1, 50)                          # the game's list: page 1, slots 1 to 50

    def scmk_key_bound_text(full):
        for k in SCMK_KEYS:
            if k.full == full:
                return scmk_key_text(k.bound)
        return "-"

    # ---- the kit's saves in the game's slots -----------------------------------------------
    def _scmk_slot(n):
        return "{}-{}".format(SCMK_GAME_SLOTS[0], n)

    def _scmk_save_json(d):
        # marks a save the kit makes as the kit's (config.save_json_callbacks)
        if SCMK_SAVE["kind"]:
            d["scmk_kind"] = SCMK_SAVE["kind"]
            d["scmk_name"] = d.get("_save_name", "")

    config.save_json_callbacks.append(_scmk_save_json)

    def scmk_kit_slots(kind):
        # [(time, n)] of the slots that hold the kit's own save of this kind, oldest first
        out = []
        have = set(renpy.list_slots(regexp=r"^{}-\d+$".format(SCMK_GAME_SLOTS[0])))
        for n in range(1, SCMK_GAME_SLOTS[1] + 1):
            s = _scmk_slot(n)
            if s not in have:
                continue
            j = renpy.slot_json(s) or {}
            if j.get("scmk_kind") == kind and j.get("_save_name") == j.get("scmk_name"):
                out.append((renpy.slot_mtime(s) or 0, n))
        return sorted(out)

    def _scmk_free_slot():
        have = set(renpy.list_slots(regexp=r"^{}-\d+$".format(SCMK_GAME_SLOTS[0])))
        for n in range(1, SCMK_GAME_SLOTS[1] + 1):
            if _scmk_slot(n) not in have:
                return n
        return None

    def scmk_kit_save(kind, keep, name, screenshot=True):
        # a save of the kit's in the game's list; its slot number, or None
        if not scmk_can_save(in_menu_ok=True):
            return None
        mine = scmk_kit_slots(kind)
        n = None
        if len(mine) < keep:
            n = _scmk_free_slot()
        if n is None and mine:
            n = mine[0][1]                              # the oldest of its kind
        if n is None:
            scmk.log("{}: every save slot holds a save of the player's, none made".format(kind))
            if not SCMK_SAVE["full_told"]:
                SCMK_SAVE["full_told"] = True
                renpy.notify(scmk_t("n_slots_full"))
            return None
        if screenshot:
            try:
                renpy.take_screenshot()
            except Exception:
                pass
        t0 = _scmk_time.time()
        SCMK_SAVE["kind"] = kind
        try:
            renpy.save(_scmk_slot(n), extra_info=name)
        finally:
            SCMK_SAVE["kind"] = None
        # fewer kept now than before: the kit's own extra ones of this kind go
        for _t, old in scmk_kit_slots(kind)[:-keep] if keep > 0 else []:
            if old != n:
                renpy.unlink_save(_scmk_slot(old))
        scmk.log("{} in slot {} ({:.0f} ms)".format(kind, n, (_scmk_time.time() - t0) * 1000))
        return n

    def scmk_autosave(screenshot=True):
        # an autosave now, if the game allows saving here; True if one was made
        keep = int(scmk_get("scmk_g_autosave_slots", 3))
        return scmk_kit_save("auto", keep, scmk_t("save_name_auto"), screenshot) is not None

    _scmk_force_autosave = renpy.force_autosave

    def _scmk_autosave_on_leave(*args, **kwargs):
        # the game's Quit and Main menu buttons call this (Ren'Py's force_autosave)
        if config.has_autosave:
            return _scmk_force_autosave(*args, **kwargs)
        if scmk_get("scmk_g_autosave", True) and scmk_get("scmk_g_autosave_quit", True):
            scmk_autosave(screenshot=bool(kwargs.get("take_screenshot", args[0] if args else False)))

    renpy.force_autosave = _scmk_autosave_on_leave

    # ---- autosave on the map and on the daily report -----------------------------------------
    def _scmk_save_label(label, abnormal):
        if label == "map":
            SCMK_SAVE["map_at"] = _scmk_time.time()

    def _scmk_save_screen_tick():
        # a save point screen (the daily report) that just came up: save once, when it has stayed a moment
        showing = any(renpy.get_screen(s) for s in SCMK_AUTOSAVE_SCREENS)
        if not showing:
            SCMK_SAVE["screen_seen"], SCMK_SAVE["screen_at"] = False, None
            return
        if SCMK_SAVE["screen_seen"]:
            return
        if SCMK_SAVE["screen_at"] is None:
            SCMK_SAVE["screen_at"] = _scmk_time.time()
            return
        if _scmk_time.time() - SCMK_SAVE["screen_at"] < 0.8 or _scmk_kit_window_open():
            return
        SCMK_SAVE["screen_seen"] = True
        if scmk_get("scmk_g_autosave", True):
            try:
                scmk_autosave(screenshot=True)
            except Exception as e:
                scmk.log("autosave failed: {}".format(e))

    def _scmk_save_tick(*args, **kwargs):
        try:
            _scmk_save_screen_tick()
        except Exception:
            pass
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
        n = scmk_kit_save("quick", 1, scmk_t("save_name_quick"))
        if n is None:
            return False
        renpy.notify(scmk_t("n_quicksaved"))
        return True

    def scmk_quickload():
        if getattr(renpy.store, "_in_replay", None):
            return False
        mine = scmk_kit_slots("quick")
        if not mine:
            renpy.notify(scmk_t("n_no_quick"))
            return False
        scmk.log("quick load, slot {}".format(mine[-1][1]))
        # the game's own FileLoad, which handles a save that fails to load
        renpy.run(FileLoad(mine[-1][1], page=str(SCMK_GAME_SLOTS[0]), confirm=not renpy.store.main_menu))
        return True

init -899 python:
    scmk.me.key("quicksave", "K_F5", lambda: scmk_quicksave(), lambda: scmk_t("key_quicksave"))
    scmk.me.key("quickload", "K_F6", lambda: scmk_quickload(), lambda: scmk_t("key_quickload"))
