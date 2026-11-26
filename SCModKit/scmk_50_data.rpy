#=============================================================================
# scmk_50_data.rpy  (SC Mod Kit)
#=============================================================================
#
# Save data that never breaks a save. Values a mod keeps per playthrough
# (counters, flags, choices) are saved with the game, in one plain dict per
# mod. Only plain values are allowed (numbers, text, True/False/None, and
# lists, tuples and dicts of them), so a save still loads when the mod, or
# the kit, is removed later.
#
#   MYMOD.save_set("orgasms", MYMOD.save_get("orgasms", 0) + 1)
#   n = MYMOD.save_get("orgasms", 0)
#
# Settings that are the same for every playthrough belong in the settings
# page (persistent) instead. Outside a running game (main menu) there is no
# save data: save_get gives the default and save_set does nothing.

default scmk_save_data = {}

## api-section: Save data
## api: MOD.save_get(key, default=None)
## A value your mod saved in this playthrough, or `default` (also outside a playthrough).
## api: MOD.save_set(key, value) -> bool
## Saves a value with the game. Only plain values (numbers, text, True/False/None, lists, tuples and dicts of them), so saves still load when your mod is removed; anything else raises `TypeError`. Does nothing outside a playthrough (returns False).

init -900 python:

    import builtins as _scmk_builtins2
    _SCMK_PLAIN = (int, float, str, bool, type(None))
    # Python's own list, tuple and dict: Ren'Py's store versions are subclasses of them, so both pass
    _SCMK_SEQ = (_scmk_builtins2.list, _scmk_builtins2.tuple)
    _SCMK_MAP = _scmk_builtins2.dict

    def _scmk_plain(v, depth=0):
        if depth > 20:
            return False
        if isinstance(v, _SCMK_PLAIN):
            return True
        if isinstance(v, _SCMK_SEQ):
            return all(_scmk_plain(x, depth + 1) for x in v)
        if isinstance(v, _SCMK_MAP):
            return all(isinstance(k, _SCMK_PLAIN) and _scmk_plain(x, depth + 1) for k, x in v.items())
        return False

    def _scmk_save_store():
        d = getattr(renpy.store, "scmk_save_data", None)
        return d if isinstance(d, _SCMK_MAP) else None

    def _scmk_save_get(mod, key, default=None):
        d = _scmk_save_store()
        if d is None:
            return default
        return d.get(mod.id, {}).get(key, default)

    def _scmk_save_set(mod, key, value):
        if not _scmk_plain(value):
            raise TypeError("SC Mod Kit save data takes plain values only (numbers, text, True/False/None, "
                            "lists/tuples/dicts of them), not {}".format(type(value).__name__))
        d = _scmk_save_store()
        if d is None:
            mod.log("save_set({!r}) outside a running game, ignored".format(key))
            return False
        # a new dict each time, so Ren'Py sees the change (rollback and saves)
        mine = dict(d.get(mod.id, {}))
        mine[key] = value
        new = dict(d)
        new[mod.id] = mine
        renpy.store.scmk_save_data = new
        return True

    SCMKMod.save_get = lambda self, key, default=None: _scmk_save_get(self, key, default)
    SCMKMod.save_set = lambda self, key, value: _scmk_save_set(self, key, value)
