#=============================================================================
# scmk_15_hooks.rpy  (SC Mod Kit)
#=============================================================================
#
# Hooks that chain. When two mods patch the same game function directly, the
# second one silently replaces the first. With wrap() every mod's patch runs
# and the kit keeps a list of who patched what.
#
#   def my_apply_status(original, self, status):
#       result = original(self, status)      # the game's version (or the next mod's hook)
#       ...
#       return result
#   MYMOD.wrap(Hero, "apply_status", my_apply_status)
#
# What can be hooked:
#   methods            MYMOD.wrap(Hero, "apply_status", fn)       fn(original, self, ...)
#   static methods     MYMOD.wrap(Thing, "make", fn)              fn(original, ...)
#   class methods      MYMOD.wrap(Thing, "load", fn)              fn(original, cls, ...)
#   properties (read)  MYMOD.wrap(Hero, "max_stamina", fn)        fn(original, self)
#   functions          MYMOD.wrap(store, "some_function", fn)     fn(original, ...)
#
# Order: the hook added last runs first (it is the outermost). To run before
# or after another mod's hook on the same function, name it:
#   MYMOD.wrap(Hero, "apply_status", fn, before=["OtherMod"])    # mine runs first
#   MYMOD.wrap(Hero, "apply_status", fn, after=["OtherMod"])     # theirs runs first
#
# Errors: if your function raises, the kit logs it, switches that one hook off
# and calls original instead (unless it already ran), so the game keeps
# running. Errors and Ren'Py jumps that come from inside original pass through
# as they would without the hook.
#
# MYMOD.unwrap(Hero, "apply_status") takes your hooks off that function again.

## api-section: Hooks
## api: MOD.wrap(owner, attr, fn, before=None, after=None) -> bool
## Hooks a game function so your `fn` runs around it. `fn` gets `original` first, then the call's own arguments:
## - methods `fn(original, self, ...)`, static methods `fn(original, ...)`, class methods `fn(original, cls, ...)`,
##   properties (read) `fn(original, self)`, functions in the game's store `MOD.wrap(store, "name", fn)`.
## Call `original(...)` to run the game's version (and other mods' hooks). Return what the call should return.
## The newest hook runs first; `before=["OtherMod"]` / `after=["OtherMod"]` put yours before or after theirs.
## If your function raises, that hook is switched off with a warning and the game's version runs. Errors and Ren'Py jumps from inside `original` pass through.
## Returns False (with a warning) if the function doesn't exist in this game version.
## An order set with `before` / `after` still holds when other mods hook the same function later.
## api: MOD.unwrap(owner, attr, fn=None) -> bool
## Takes your hooks (or just `fn`) off that function again. With no hook left, the game's own function is put back.
## api: MOD.call_original(owner, attr, *args, **kwargs)
## Calls what lies under your own hooks on that function: the other mods' hooks that run after yours, then the game's version. Use it where your own code must skip what your hook does (a property: pass the object as the one argument).
## api: scmk.caller(depth=1) -> frame or None
## Inside your hook: the Python frame of the code that called the hooked function, with the kit's own frames left out (`depth=2` is its caller, and so on). Read `frame.f_code.co_filename` to see which game file it was.

init -900 python:

    import inspect as _scmk_inspect

    class SCMKHookInfo(object):
        def __init__(self, owner_name, attr, mod, fn):
            self.owner = owner_name
            self.attr = attr
            self.mod = mod.id
            self.mod_obj = mod
            self.fn = fn
            self.fn_name = getattr(fn, "__name__", "?")
            self.active = True
            self.error = None
            self.chain = None
            self.before = []
            self.after = []

    SCMK_HOOKS = []         # SCMKHookInfo, in the order they were added
    SCMK_CHAINS = {}        # (id(owner), attr) -> SCMKChain

    def _scmk_owner_name(owner):
        if owner is renpy.store:
            return "store"
        return getattr(owner, "__name__", None) or type(owner).__name__

    class SCMKChain(object):
        # every kit hook on one function; hooks[0] runs first and calls hooks[1] as its original, ...
        # the last one calls the game's own function
        def __init__(self, owner, attr, raw, kind, base):
            self.owner = owner
            self.attr = attr
            self.raw = raw              # what was there before the kit (restored when no hook is left)
            self.kind = kind            # "function", "static", "class", "property"
            self.base = base            # the callable the last hook calls
            self.hooks = []
            self.installed = None       # what the kit put there
            self.own = (not isinstance(owner, type)) or attr in owner.__dict__   # False: inherited from a base class

        def call(self, i, args, kwargs):
            while i < len(self.hooks) and not (self.hooks[i].active and self.hooks[i].mod_obj.enabled):
                i += 1
            if i >= len(self.hooks):
                return self.base(*args, **kwargs)
            info = self.hooks[i]
            mod = info.mod_obj
            chain = self
            called = {"done": False, "result": None, "raised": False}

            def original(*a, **kw):
                called["done"] = True
                try:
                    called["result"] = chain.call(i + 1, a, kw)
                except BaseException:
                    # the game's own code (or Ren'Py's jumps, returns and loads): not this hook's fault
                    called["raised"] = True
                    raise
                return called["result"]

            try:
                return info.fn(original, *args, **kwargs)
            except renpy.game.CONTROL_EXCEPTIONS:
                raise
            except Exception as e:
                if called["raised"]:
                    raise
                info.active = False
                info.error = str(e)
                mod.log("ERROR in hook {}.{} ({}): {}".format(info.owner, info.attr, info.fn_name, e))
                mod.log(_scmk_traceback.format_exc())
                mod.warn(scmk_t("w_part_off", log=mod._log_name()))
                if called["done"]:
                    return called["result"]
                return chain.call(i + 1, args, kwargs)

        def install(self):
            chain = self
            if self.kind == "property":
                raw = self.raw
                def fget(obj):
                    return chain.call(0, (obj,), {})
                new = property(fget, raw.fset, raw.fdel, raw.__doc__)
            else:
                def hooked(*args, **kwargs):
                    return chain.call(0, args, kwargs)
                hooked.__name__ = self.attr
                hooked.__doc__ = getattr(self.base, "__doc__", None)
                hooked._scmk_chain = self
                if self.kind == "static":
                    new = staticmethod(hooked)
                elif self.kind == "class":
                    def hooked_cls(cls, *args, **kwargs):
                        return chain.call(0, (cls,) + args, kwargs)
                    hooked_cls.__name__ = self.attr
                    hooked_cls._scmk_chain = self
                    new = classmethod(hooked_cls)
                else:
                    new = hooked
            setattr(self.owner, self.attr, new)
            self.installed = new
            # kept through a reload of the scripts, which keeps Ren'Py's own modules as they are: the next boot takes
            # this off before it hooks again (scmk_71_live.rpy), or the hooks would stack
            try:
                renpy.session.setdefault("_scmk_installed", []).append(
                    (self.owner, self.attr, self.raw, new, self.own))
            except Exception:
                pass

        def restore(self):
            if self.own:
                setattr(self.owner, self.attr, self.raw)
            else:
                delattr(self.owner, self.attr)      # it was the base class's: show that one again

    def _scmk_chain_for(mod, owner, attr):
        key = (id(owner), attr)
        chain = SCMK_CHAINS.get(key)
        if chain is not None:
            try:
                ours = _scmk_inspect.getattr_static(owner, attr) is chain.installed
            except AttributeError:
                ours = False
            if ours:
                return chain
            # someone replaced it after the kit (a mod without the kit): start a new chain on top of theirs
            del SCMK_CHAINS[key]
        try:
            raw = _scmk_inspect.getattr_static(owner, attr)
        except AttributeError:
            mod.log("cannot hook {}.{}: it does not exist in this game version".format(_scmk_owner_name(owner), attr))
            mod.warn(scmk_t("w_part_missing", log=mod._log_name()))
            return None
        if isinstance(raw, staticmethod):
            kind, base = "static", raw.__func__
        elif isinstance(raw, classmethod):
            kind = "class"
            base = getattr(owner, attr).__func__ if isinstance(owner, type) else raw.__func__
        elif isinstance(raw, property):
            if raw.fget is None:
                mod.log("cannot hook {}.{}: the property can't be read".format(_scmk_owner_name(owner), attr))
                mod.warn(scmk_t("w_part_missing", log=mod._log_name()))
                return None
            kind, base = "property", raw.fget
        else:
            kind = "function"
            base = raw if isinstance(owner, type) else getattr(owner, attr)
            if not callable(base):
                mod.log("cannot hook {}.{}: it is not a function".format(_scmk_owner_name(owner), attr))
                mod.warn(scmk_t("w_part_missing", log=mod._log_name()))
                return None
        chain = SCMKChain(owner, attr, raw, kind, base)
        SCMK_CHAINS[key] = chain
        chain.install()
        return chain

    def _scmk_wrap(mod, owner, attr, fn, before=None, after=None):
        if not mod.enabled:
            mod.log("hook skipped (mod is switched off): {}.{}".format(_scmk_owner_name(owner), attr))
            return False
        chain = _scmk_chain_for(mod, owner, attr)
        if chain is None:
            return False
        info = SCMKHookInfo(_scmk_owner_name(owner), attr, mod, fn)
        info.chain = chain
        info.before = list(before or [])
        info.after = list(after or [])
        # where it goes: first by default (the newest runs first), moved by its own before/after
        # and by the before/after of the hooks already there, so their order still holds
        lo, hi = 0, len(chain.hooks)
        for j, h in enumerate(chain.hooks):
            if h.mod in info.after or mod.id in h.before:
                lo = max(lo, j + 1)
            if h.mod in info.before or mod.id in h.after:
                hi = min(hi, j)
        if lo > hi:
            mod.log("hook order for {}.{} can't be kept (before={}, after={}): it runs first".format(
                info.owner, attr, before, after))
            pos = 0
        else:
            pos = lo
        chain.hooks.insert(pos, info)
        SCMK_HOOKS.append(info)
        mod.log("hooked {}.{} with {}{}".format(info.owner, attr, info.fn_name,
                                                " ({} hook)".format(chain.kind) if chain.kind != "function" else ""))
        return True

    def _scmk_unwrap(mod, owner, attr, fn=None):
        chain = SCMK_CHAINS.get((id(owner), attr))
        if chain is None:
            return False
        gone = [h for h in chain.hooks if h.mod_obj is mod and (fn is None or h.fn is fn)]
        for h in gone:
            chain.hooks.remove(h)
            if h in SCMK_HOOKS:
                SCMK_HOOKS.remove(h)
        if not chain.hooks:
            chain.restore()
            del SCMK_CHAINS[(id(owner), attr)]
        if gone:
            mod.log("unhooked {}.{}".format(_scmk_owner_name(owner), attr))
        return bool(gone)

    def _scmk_hooks_report():
        # [(owner.attr, [mod ids in the order they run])] for functions hooked by more than one mod
        out = []
        for chain in SCMK_CHAINS.values():
            ids = [h.mod for h in chain.hooks]
            if len(set(ids)) > 1:
                out.append(("{}.{}".format(_scmk_owner_name(chain.owner), chain.attr), ids))
        return sorted(out)

    def _scmk_call_original(mod, owner, attr, *args, **kwargs):
        # what lies under this mod's own hooks: the other mods' hooks that run after it, then the game's
        chain = SCMK_CHAINS.get((id(owner), attr))
        if chain is None:
            return getattr(owner, attr)(*args, **kwargs)
        mine = [j for j, h in enumerate(chain.hooks) if h.mod_obj is mod]
        return chain.call(mine[-1] + 1 if mine else 0, args, kwargs)

    _SCMK_HOOK_FRAMES = ("call", "hooked", "hooked_cls", "fget", "original")

    def _scmk_caller(depth=1):
        # the frame that called the function your hook is on: depth 1 is the caller of the code
        # that called scmk.caller(), with the kit's own hook frames left out
        import sys as _sys
        f = _sys._getframe(2)
        while f is not None:
            fn = f.f_code.co_filename.replace("\\", "/")
            if fn.endswith("scmk_15_hooks.rpy") and f.f_code.co_name in _SCMK_HOOK_FRAMES:
                f = f.f_back
                continue
            depth -= 1
            if depth <= 0:
                return f
            f = f.f_back
        return None

    def _scmk_hooks_undo(mod):
        for chain in list(SCMK_CHAINS.values()):
            if any(h.mod_obj is mod for h in chain.hooks):
                _scmk_unwrap(mod, chain.owner, chain.attr)

    SCMK_UNDO.append(_scmk_hooks_undo)

    SCMKMod.wrap = lambda self, owner, attr, fn, before=None, after=None: _scmk_wrap(self, owner, attr, fn, before, after)
    SCMKMod.unwrap = lambda self, owner, attr, fn=None: _scmk_unwrap(self, owner, attr, fn)
    SCMKMod.call_original = lambda self, owner, attr, *args, **kwargs: _scmk_call_original(self, owner, attr, *args, **kwargs)
    SCMKKit.caller = lambda self, depth=1: _scmk_caller(depth + 1)
