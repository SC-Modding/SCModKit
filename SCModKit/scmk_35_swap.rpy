#=============================================================================
# scmk_35_swap.rpy  (SC Mod Kit)
#=============================================================================
#
# Picture (or any file) swaps that a setting can turn on and off.
# A picture at the game's own path replaces it for good. To let players
# switch it, keep yours under assets/<id>/ and swap it in:
#
#   MYMOD.swap_file("images/scenes/battle/attack_0_25.png",
#                   MYMOD.asset("battle/attack_0_25.png"),
#                   when=lambda: MYMOD.get("mypics_on"))
#
# Ren'Py has one file-open hook (config.file_open_callback); the kit owns it
# and chains a hook another mod set before, so swaps from several mods work
# together. When two mods swap the same file, the first one registered wins
# and the clash is logged. When a swap's condition changes, the kit drops
# those pictures from memory, so the new look shows the next time they are
# drawn. With prefix=True every file whose path starts with game_path is
# swapped; scmk.BLANK is an empty picture that comes with the kit.

## api-section: Pictures and files
## api: MOD.swap_file(game_path, our_path, when=None, prefix=False) -> bool
## Uses your file instead of the game's while `when()` is True (always, without `when`). Keep yours under `assets/<id>/`. When two mods swap the same file, the first one registered wins and the other gets a quiet warning.
## With `prefix=True`, `game_path` is the start of the paths: every file whose path begins with it is swapped (`"images/interface/chat_"`).
## When `when()` changes, the kit drops those pictures from memory, so the new look shows the next time they are drawn.
## api: scmk.BLANK
## The path of an empty (fully see-through) picture that comes with the kit: `MOD.swap_file("images/some/box.png", scmk.BLANK, when=...)` hides one of the game's pictures.

init -900 python:

    SCMK_SWAPS = {}             # game path -> (mod, our path, when)
    SCMK_SWAP_PREFIXES = []     # (prefix, mod, our path, when), in the order registered
    SCMK_SWAP_STATE = {"prev": None, "installed": False, "on": {}, "files": None,
                       "served": {}}      # a file read in another state than the watch last saw -> whether ours was served
    SCMKKit.BLANK = "assets/SCModKit/blank.png"

    def _scmk_swap_find(name):
        s = SCMK_SWAPS.get(name)
        if s is not None or not SCMK_SWAP_PREFIXES:
            return s
        n = name.replace("\\", "/")
        for prefix, mod, ours, when in SCMK_SWAP_PREFIXES:
            if n.startswith(prefix):
                return (mod, ours, when)
        return None

    def _scmk_swap_key(name):
        # the watch's key for the swap that covers `name`: (game path, False) or (prefix, True)
        if name in SCMK_SWAPS:
            return (name, False)
        for prefix, mod, ours, when in SCMK_SWAP_PREFIXES:
            if name.startswith(prefix):
                return (prefix, True)
        return None

    def _scmk_swap_note(name, served):
        # only a read the watch can't see coming is kept: one in another state than its last check saw
        name = name.replace("\\", "/")
        seen = SCMK_SWAP_STATE["on"].get(_scmk_swap_key(name))
        if bool(seen) != served:
            SCMK_SWAP_STATE["served"][name] = served

    def _scmk_file_open(name):
        s = _scmk_swap_find(name)
        if s is not None:
            mod, ours, when = s
            try:
                on = mod.enabled and (when is None or when())
            except Exception as e:
                mod.log("swap: condition for {} failed: {}".format(name, e))
                on = False
            if on:
                try:
                    f = renpy.loader.load(ours)
                    if when is not None:
                        _scmk_swap_note(name, True)
                    return f
                except Exception as e:
                    mod.log("swap: could not open {} for {}: {}".format(ours, name, e))
            if when is not None:
                _scmk_swap_note(name, False)
        prev = SCMK_SWAP_STATE["prev"]
        if prev is not None:
            return prev(name)
        return None

    def _scmk_loadable(name):
        # a swapped file counts as there even when the game has no file of that name (a mod's status icon)
        s = SCMK_SWAPS.get(name.replace("\\", "/"))
        if s is not None:
            mod, ours, when = s
            try:
                if mod.enabled and (when is None or when()):
                    return True
            except Exception:
                pass
        prev = SCMK_SWAP_STATE.get("prev_loadable")
        return bool(prev(name)) if prev is not None else False

    def _scmk_swap_install():
        if not SCMK_SWAP_STATE["installed"]:
            cur = config.file_open_callback
            if cur is not _scmk_file_open:
                SCMK_SWAP_STATE["prev"] = cur
            config.file_open_callback = _scmk_file_open
            cur = getattr(config, "loadable_callback", None)
            if cur is not _scmk_loadable:
                SCMK_SWAP_STATE["prev_loadable"] = cur
            config.loadable_callback = _scmk_loadable
            SCMK_SWAP_STATE["installed"] = True

    def _scmk_swap_file(mod, game_path, our_path, when=None, prefix=False):
        if not mod.enabled:
            return False
        game_path = game_path.replace("\\", "/")
        if prefix:
            other = next((m for p, m, o, w in SCMK_SWAP_PREFIXES
                          if m is not mod and (p.startswith(game_path) or game_path.startswith(p))), None)
        else:
            other = SCMK_SWAPS[game_path][0] if game_path in SCMK_SWAPS else None
            if other is mod:
                other = None
        if other is not None:
            mod.log("swap clash: {} is already swapped by {}, this one is skipped".format(game_path, other.id))
            mod.warn(scmk_t("w_swap_taken", other=other.name), notify=False)
            return False
        if not renpy.loadable(our_path):
            mod.log("swap file missing: " + our_path)
            mod.warn(scmk_t("w_file"))
            return False
        if prefix:
            SCMK_SWAP_PREFIXES.append((game_path, mod, our_path, when))
        else:
            SCMK_SWAPS[game_path] = (mod, our_path, when)
        _scmk_swap_install()
        return True

    def _scmk_swap_files_under(prefix):
        if SCMK_SWAP_STATE["files"] is None:
            try:
                SCMK_SWAP_STATE["files"] = [f.replace("\\", "/") for f in renpy.list_files()]
            except Exception:
                SCMK_SWAP_STATE["files"] = []
        return [f for f in SCMK_SWAP_STATE["files"] if f.startswith(prefix)]

    def _scmk_swap_flush(paths):
        for p in paths:
            try:
                renpy.flush_cache_file(p)
            except Exception:
                pass

    def _scmk_swap_watch(*args, **kwargs):
        # a swap whose condition changed: its pictures leave the picture memory, so the next draw loads the other file
        if not SCMK_SWAP_STATE["installed"]:
            return
        on = SCMK_SWAP_STATE["on"]
        items = [(p, s[0], s[2], False) for p, s in SCMK_SWAPS.items()]
        items += [(p, m, w, True) for p, m, o, w in SCMK_SWAP_PREFIXES]
        for path, mod, when, is_prefix in items:
            if when is None:
                continue
            try:
                now = bool(mod.enabled and when())
            except Exception:
                now = False
            key = (path, is_prefix)
            if on.get(key, now) != now:
                _scmk_swap_flush(_scmk_swap_files_under(path) if is_prefix else [path])
            on[key] = now
        # a file read in the other state than now (the condition went there and back between two checks)
        served = SCMK_SWAP_STATE["served"]
        for name, was in list(served.items()):
            s = _scmk_swap_find(name)
            if s is None or s[2] is None:
                del served[name]
                continue
            try:
                now = bool(s[0].enabled and s[2]())
            except Exception:
                now = False
            del served[name]                # checked now: from here on the watch sees any change
            if was != now:
                _scmk_swap_flush([name])

    def _scmk_swaps_undo(mod):
        gone = [p for p, s in SCMK_SWAPS.items() if s[0] is mod]
        for p in gone:
            del SCMK_SWAPS[p]
        flush = list(gone)
        for entry in [e for e in SCMK_SWAP_PREFIXES if e[1] is mod]:
            SCMK_SWAP_PREFIXES.remove(entry)
            flush += _scmk_swap_files_under(entry[0])
        _scmk_swap_flush(flush)

    SCMK_UNDO.append(_scmk_swaps_undo)
    _scmk_interact_add(_scmk_swap_watch, restarts=True)       # also on a restart: a change made in a screen action

    SCMKMod.swap_file = lambda self, game_path, our_path, when=None, prefix=False: _scmk_swap_file(self, game_path, our_path, when, prefix)

init 1000 python:
    # a mod that sets config.file_open_callback after the kit would replace it: take it back and chain it
    if config.file_open_callback is not _scmk_file_open and SCMK_SWAP_STATE["installed"]:
        SCMK_SWAP_STATE["prev"] = config.file_open_callback
        config.file_open_callback = _scmk_file_open
        scmk.log("swap: another mod set config.file_open_callback, chained it after the kit's")
    if SCMK_SWAP_STATE["installed"] and config.loadable_callback is not _scmk_loadable:
        SCMK_SWAP_STATE["prev_loadable"] = config.loadable_callback
        config.loadable_callback = _scmk_loadable
        scmk.log("swap: another mod set config.loadable_callback, chained it after the kit's")
