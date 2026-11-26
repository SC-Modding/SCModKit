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
# and the clash is logged. Pictures already on screen keep their old look
# until they are loaded again, so mark the setting "after a restart".

## api-section: Pictures and files
## api: MOD.swap_file(game_path, our_path, when=None) -> bool
## Uses your file instead of the game's while `when()` is True (always, without `when`). Keep yours under `assets/<id>/`. When two mods swap the same file, the first one registered wins and the other gets a quiet warning. Pictures already on screen change when they are loaded again, so mark the setting "after a restart".

init -900 python:

    SCMK_SWAPS = {}             # game path -> (mod, our path, when)
    SCMK_SWAP_STATE = {"prev": None, "installed": False}

    def _scmk_file_open(name):
        s = SCMK_SWAPS.get(name)
        if s is not None:
            mod, ours, when = s
            try:
                on = mod.enabled and (when is None or when())
            except Exception as e:
                mod.log("swap: condition for {} failed: {}".format(name, e))
                on = False
            if on:
                try:
                    return renpy.loader.load(ours)
                except Exception as e:
                    mod.log("swap: could not open {} for {}: {}".format(ours, name, e))
        prev = SCMK_SWAP_STATE["prev"]
        if prev is not None:
            return prev(name)
        return None

    def _scmk_swap_install():
        if not SCMK_SWAP_STATE["installed"]:
            cur = config.file_open_callback
            if cur is not _scmk_file_open:
                SCMK_SWAP_STATE["prev"] = cur
            config.file_open_callback = _scmk_file_open
            SCMK_SWAP_STATE["installed"] = True

    def _scmk_swap_file(mod, game_path, our_path, when=None):
        if game_path in SCMK_SWAPS and SCMK_SWAPS[game_path][0] is not mod:
            other = SCMK_SWAPS[game_path][0]
            mod.log("swap clash: {} is already swapped by {}, this one is skipped".format(game_path, other.id))
            mod.warn(scmk_t("w_swap_taken", other=other.name), notify=False)
            return False
        if not renpy.loadable(our_path):
            mod.log("swap file missing: " + our_path)
            mod.warn(scmk_t("w_file"))
            return False
        SCMK_SWAPS[game_path] = (mod, our_path, when)
        _scmk_swap_install()
        return True

    SCMKMod.swap_file = lambda self, game_path, our_path, when=None: _scmk_swap_file(self, game_path, our_path, when)

init 1000 python:
    # a mod that sets config.file_open_callback after the kit would replace it: take it back and chain it
    if config.file_open_callback is not _scmk_file_open and SCMK_SWAP_STATE["installed"]:
        SCMK_SWAP_STATE["prev"] = config.file_open_callback
        config.file_open_callback = _scmk_file_open
        scmk.log("swap: another mod set config.file_open_callback, chained it after the kit's")
