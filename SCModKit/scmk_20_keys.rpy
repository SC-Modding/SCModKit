#=============================================================================
# scmk_20_keys.rpy  (SC Mod Kit)
#=============================================================================
#
# Keys that don't fight. A mod asks for a key by name with a default:
#
#   MYMOD.key("open", "K_SLASH", my_function, "Open my window")
#
# When two mods ask for the same key, the first one in load order keeps it and
# the other gets no key until the player picks one on the Keys page of the
# kit window. The clash is logged and shown there. Keys the game or a mod
# without the kit set in config.keymap are reported too (they can't be moved).
#
# Key names are Ren'Py's: "K_F8", "K_SLASH", "K_a", "shift_K_F8", "ctrl_K_s".

## api-section: Keys
## api: MOD.key(name, default, action, label=None, when=None) -> key
## Asks for a key. `default` is a Ren'Py key name (`"K_F8"`, `"K_SLASH"`, `"shift_K_F8"`, `"ctrl_K_s"`), `action` a function with no arguments, `label` the text on the Keys page (text, or a function giving it, to follow the language).
## `when`: a function; the key only works while it returns True (in a replay, while your screen shows). At other times the key does what it did without your mod.
## When two mods want the same key, the first in load order keeps it and the other gets none until the player picks one on the Keys page.

init -900 python:

    if persistent._scmk_keys is None:
        persistent._scmk_keys = {}      # "mod.name" -> keysym the player picked ("" = no key)

    class SCMKKey(object):
        def __init__(self, mod, name, default, action, label, when=None):
            self.mod = mod
            self.when = when            # None, or a function: the key works only while it is True
            self.full = "{}.{}".format(mod.id, name)
            self.keymap_name = "scmk_" + _scmk_re.sub(r"[^A-Za-z0-9_]", "_", self.full)
            self.default = default or ""
            self.action = action
            self.label = label or name          # text, or a function giving the text (to follow the language)
            self.bound = ""             # the key in use now
            self.note = ""              # why it has no key / what else uses it (player words)
            self.clash = False          # True when another mod or the game wants the same key

    SCMK_KEYS = []                      # SCMKKey, in registration order

    def _scmk_key_label(k):
        try:
            return k.label() if callable(k.label) else k.label
        except Exception:
            return k.full

    SCMKKey.label_text = _scmk_key_label
    # Ren'Py keys that only work in developer mode: not a clash in a released game
    SCMK_DEV_KEYS = {"profile_once", "memory_profile", "developer", "reload_game", "inspector",
                     "full_inspector", "director", "console", "console_older", "console_newer",
                     "dump_styles", "image_load_log", "progress_screen", "accessibility",
                     "performance", "bubble_editor", "launch_editor", "help"}
    SCMK_KEYS_STATE = {"ready": False}

    def _scmk_key(mod, name, default, action, label=None, when=None):
        k = SCMKKey(mod, name, default, action, label, when)
        SCMK_KEYS.append(k)
        if SCMK_KEYS_STATE["ready"]:
            _scmk_keys_apply()
        return k

    def _scmk_key_wanted(k):
        v = persistent._scmk_keys.get(k.full)
        return k.default if v is None else v

    def _scmk_keys_apply():
        # work out who gets which key, then (re)build the keymap
        taken = {}
        for k in SCMK_KEYS:
            k.note = ""
            k.clash = False
            k.bound = ""
            want = _scmk_key_wanted(k)
            if not want:
                k.note = scmk_t("key_unset")
                continue
            if not k.mod.enabled:
                k.note = scmk_t("key_mod_off")
                continue
            if want in taken:
                other = taken[want]
                k.note = scmk_t("key_taken", key=scmk_key_text(want), mod=other.mod.name, label=other.label_text())
                k.clash = True
                k.mod.log("key clash: {} wants {} but {} has it, it gets no key".format(k.full, want, other.full))
                continue
            taken[want] = k
            k.bound = want
            # keys the game or mods without the kit already use
            others = [n for n, keys in renpy.config.keymap.items()
                      if want in (keys or []) and not n.startswith("scmk_")
                      and (renpy.config.developer or n not in SCMK_DEV_KEYS)]
            if others:
                k.note = scmk_t("key_shared", key=scmk_key_text(want))
                k.clash = True
                k.mod.log("key {} for {} is also in the keymap as {}".format(want, k.full, others))
        for k in SCMK_KEYS:
            renpy.config.keymap[k.keymap_name] = [k.bound] if k.bound else []
        try:
            renpy.clear_keymap_cache()
        except Exception:
            pass

    def _scmk_key_when(k):
        if k.when is None:
            return True
        try:
            return bool(k.when())
        except Exception as e:
            k.when = lambda: False
            k.mod.log("ERROR in the condition of key {}: {}".format(k.full, e))
            k.mod.log(_scmk_traceback.format_exc())
            k.mod.warn(scmk_t("w_key_off", log=k.mod._log_name()))
            return False

    def _scmk_keys_undo(mod):
        if SCMK_KEYS_STATE["ready"] and any(k.mod is mod for k in SCMK_KEYS):
            _scmk_keys_apply()

    SCMK_UNDO.append(_scmk_keys_undo)

    def _scmk_key_run(k):
        if not k.mod.enabled:
            return
        try:
            k.action()
        except Exception as e:
            k.mod.log("ERROR in key {}: {}".format(k.full, e))
            k.mod.log(_scmk_traceback.format_exc())
            k.mod.warn(scmk_t("w_key_off", log=k.mod._log_name()))

    class _SCMKKeymap(renpy.Displayable):
        # one underlay for all kit keys; it looks the actions up when a key is pressed,
        # so keys added or changed later need no new underlay
        def render(self, width, height, st, at):
            return renpy.Render(0, 0)

        def event(self, ev, x, y, st):
            for k in SCMK_KEYS:
                if k.bound and renpy.map_event(ev, k.keymap_name):
                    if not _scmk_key_when(k):
                        continue
                    _scmk_key_run(k)
                    renpy.restart_interaction()
                    raise renpy.IgnoreEvent()
            return None

    def scmk_set_key(full, keysym):
        # keysym "" = no key, None = back to the mod's default
        d = dict(persistent._scmk_keys)
        if keysym is None:
            d.pop(full, None)
        else:
            d[full] = keysym
        persistent._scmk_keys = d
        renpy.save_persistent()
        _scmk_keys_apply()
        renpy.restart_interaction()

    def scmk_key_text(keysym):
        # "shift_K_F8" -> "Shift + F8"
        if not keysym:
            return "-"
        parts = keysym.split("_K_")
        mods_, key = (parts[0].split("_"), parts[1]) if len(parts) == 2 else ([], keysym[2:] if keysym.startswith("K_") else keysym)
        names = {"SLASH": "/", "BACKSLASH": "\\", "PERIOD": ".", "COMMA": ",", "MINUS": "-",
                 "EQUALS": "=", "SEMICOLON": ";", "QUOTE": "'", "LEFTBRACKET": "[", "RIGHTBRACKET": "]",
                 "BACKQUOTE": "`", "SPACE": "Space", "RETURN": "Enter", "TAB": "Tab", "LEFT": "Left", "RIGHT": "Right",
                 "UP": "Up", "DOWN": "Down", "ESCAPE": "Esc", "BACKSPACE": "Backspace", "DELETE": "Delete",
                 "INSERT": "Insert", "HOME": "Home", "END": "End", "PAGEUP": "Page Up", "PAGEDOWN": "Page Down"}
        key = names.get(key, key.upper() if len(key) == 1 else key)
        return " + ".join([m.capitalize() for m in mods_ if m] + [key])

    # ---- catching a key on the Keys page ------------------------------------
    import pygame_sdl2 as _scmk_pygame
    _SCMK_KNAMES = {}
    for _n in dir(_scmk_pygame):
        if _n.startswith("K_"):
            _SCMK_KNAMES.setdefault(getattr(_scmk_pygame, _n), _n)
    _SCMK_MODKEYS = {_scmk_pygame.K_LSHIFT, _scmk_pygame.K_RSHIFT, _scmk_pygame.K_LCTRL, _scmk_pygame.K_RCTRL,
                     _scmk_pygame.K_LALT, _scmk_pygame.K_RALT, _scmk_pygame.K_LGUI, _scmk_pygame.K_RGUI}

    class SCMKKeyCatcher(renpy.Displayable):
        # while shown, the next key press becomes the new key of `full`.
        # Escape cancels, Delete or Backspace removes the key.
        def __init__(self, full, **kw):
            super(SCMKKeyCatcher, self).__init__(**kw)
            self.full = full

        def render(self, width, height, st, at):
            return renpy.Render(0, 0)

        def event(self, ev, x, y, st):
            # never returns a value (that would end the game's interaction): handles the key and eats it
            if ev.type != _scmk_pygame.KEYDOWN or ev.key in _SCMK_MODKEYS:
                return None
            if ev.key == _scmk_pygame.K_ESCAPE:
                SCMK_UI["catch"] = None
            elif ev.key in (_scmk_pygame.K_DELETE, _scmk_pygame.K_BACKSPACE):
                SCMK_UI["catch"] = None
                scmk_set_key(self.full, "")
            else:
                name = _SCMK_KNAMES.get(ev.key)
                if not name:
                    return None
                prefix = ""
                if ev.mod & _scmk_pygame.KMOD_CTRL:
                    prefix += "ctrl_"
                if ev.mod & _scmk_pygame.KMOD_ALT:
                    prefix += "alt_"
                if ev.mod & _scmk_pygame.KMOD_SHIFT:
                    prefix += "shift_"
                SCMK_UI["catch"] = None
                scmk_set_key(self.full, prefix + name)
            renpy.restart_interaction()
            raise renpy.IgnoreEvent()

    SCMKMod.key = lambda self, name, default, action, label=None, when=None: _scmk_key(self, name, default, action, label, when)
    config.underlay.append(_SCMKKeymap())

init 1000 python:
    # every mod has registered its keys by now; later ones are applied as they come
    SCMK_KEYS_STATE["ready"] = True
    _scmk_keys_apply()
