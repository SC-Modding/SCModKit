#=============================================================================
# scmk_15_hooks.rpy  (SC Mod Kit)
#=============================================================================
#
# Hooks that chain. When two mods patch the same game function directly, the
# second one silently replaces the first. With wrap() every mod's patch runs,
# in the order they were added, and the kit keeps a list of who patched what.
#
#   def my_apply_status(original, self, status):
#       result = original(self, status)      # call the game's (or the previous mod's) version
#       ...
#       return result
#   MYMOD.wrap(Hero, "apply_status", my_apply_status)
#
# Works for plain functions on a class (methods), on a module or object, and
# for store functions: MYMOD.wrap(store, "play_battle_hero_arousal_reaction", fn).
# If your function raises before it called original, the kit logs it, switches
# that one hook off and calls original instead, so the game keeps running.

init -900 python:

    import inspect as _scmk_inspect

    class SCMKHookInfo(object):
        def __init__(self, owner_name, attr, mod_id, fn_name):
            self.owner = owner_name
            self.attr = attr
            self.mod = mod_id
            self.fn = fn_name
            self.active = True
            self.error = None

    SCMK_HOOKS = []        # SCMKHookInfo, in the order they were added

    def _scmk_owner_name(owner):
        if owner is renpy.store:
            return "store"
        return getattr(owner, "__name__", None) or type(owner).__name__

    def _scmk_wrap(mod, owner, attr, fn):
        if not mod.enabled:
            mod.log("hook skipped (mod is switched off): {}.{}".format(_scmk_owner_name(owner), attr))
            return False
        try:
            raw = _scmk_inspect.getattr_static(owner, attr)
        except AttributeError:
            mod.log("cannot hook {}.{}: it does not exist in this game version".format(_scmk_owner_name(owner), attr))
            mod.warn(scmk_t("w_part_missing", log=mod._log_name()))
            return False
        if isinstance(raw, (staticmethod, classmethod, property)):
            mod.log("cannot hook {}.{}: static/class methods and properties are not supported".format(_scmk_owner_name(owner), attr))
            mod.warn(scmk_t("w_part_missing", log=mod._log_name()))
            return False

        previous = getattr(owner, attr) if not isinstance(owner, type) else raw
        info = SCMKHookInfo(_scmk_owner_name(owner), attr, mod.id, getattr(fn, "__name__", "?"))
        SCMK_HOOKS.append(info)

        def hooked(*args, **kwargs):
            if not info.active or not mod.enabled:
                return previous(*args, **kwargs)
            called = {"done": False, "result": None}
            def original(*a, **kw):
                called["done"] = True
                called["result"] = previous(*a, **kw)
                return called["result"]
            try:
                return fn(original, *args, **kwargs)
            except Exception as e:
                info.active = False
                info.error = str(e)
                mod.log("ERROR in hook {}.{} ({}): {}".format(info.owner, attr, info.fn, e))
                mod.log(_scmk_traceback.format_exc())
                mod.warn(scmk_t("w_part_off", log=mod._log_name()))
                if called["done"]:
                    return called["result"]
                return previous(*args, **kwargs)

        hooked.__name__ = attr
        hooked.__doc__ = getattr(previous, "__doc__", None)
        hooked._scmk_hook = info
        setattr(owner, attr, hooked)
        mod.log("hooked {}.{} with {}".format(info.owner, attr, info.fn))
        return True

    def _scmk_hooks_report():
        # [(owner.attr, [mod ids in order])] for hooks added by more than one mod
        by = {}
        for h in SCMK_HOOKS:
            by.setdefault("{}.{}".format(h.owner, h.attr), []).append(h.mod)
        return sorted((k, v) for k, v in by.items() if len(set(v)) > 1)

    SCMKMod.wrap = lambda self, owner, attr, fn: _scmk_wrap(self, owner, attr, fn)
