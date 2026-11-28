#=============================================================================
# scmk_40_settings.rpy  (SC Mod Kit)
#=============================================================================
#
# One settings window for all mods. Each mod adds a page:
#
#   page = MYMOD.settings()
#   page.toggle("mymod_fast", "Fast mode", default=False)
#   page.slider("mymod_power", "Power", 0, 100, step=5, default=20)
#   page.choice("mymod_side", "Side", [("left", "Left"), ("right", "Right")], default="left")
#   page.note("Changes apply after a restart.")
#   if MYMOD.get("mymod_fast"): ...
#
# Values are saved in persistent under the key you give, so give them your
# mod's prefix. Labels, tips and titles may be text or a function that gives
# the text (to follow the player's language). The window that shows the
# pages is in scmk_41_window.rpy.

## api-section: Settings
## api: MOD.settings(title=None) -> page
## Your settings page in the kit window (made once). `title` may be text or a function giving it.
## Values are kept in `persistent` under the keys you give, so start them with your mod's prefix.
## api: MOD.get(key, default=None)
## A setting's value, or its default from your page.
## api: page.toggle(key, label, default=True, at_once=False, show_if=None, half=False, on_change=None, tip=None)
## An on/off switch. `half=True` puts two switches side by side.
## Common to every row:
## - `label`, `tip`: text, or a function giving it (to follow the language). `tip` shows at the bottom of the window while the mouse is on the row.
## - `at_once=True`: the change applies now (else after a restart). Use `on_change(value)` to apply it.
## - `show_if`: a key (the row shows while that switch is on) or a function.
## api: page.slider(key, label, lo, hi, step=1, default=None, fmt="{}", at_once=False, show_if=None, on_change=None, tip=None)
## A number from `lo` to `hi`. `fmt` shows it, like `"{}%"`.
## api: page.choice(key, label, options, default=None, at_once=False, show_if=None, on_change=None, tip=None)
## One of a list: `options` is `[(value, label), ...]`; a click goes to the next one.
## api: page.section(title, show_if=None)
## A heading over the rows below it.
## api: page.note(text, color="dim", show_if=None)
## A line of text. `color`: `"dim"`, `"warn"` or a `"#rrggbb"` color.
## api: page.button(label, fn, show_if=None, tip=None)
## A button that calls `fn()`.
## api: page.custom(screen, key=None, default=None, show_if=None)
## A row drawn by your own screen: `screen mymod_row(page, item, width)`. With a `key`, the value is saved like the others and Reset sets it back to `default`.
## api: page.value(key, default=None)
## A value of yours saved with the settings but not shown on the page (a list the player builds elsewhere, for example). Read it with `page.get`, change it with `page.set`; Reset sets it back to `default`.
## api: page.get(key)
## A value of this page (or its default).
## api: page.set(key, value)
## Saves a value of this page as if the player changed it (its `on_change` runs). For custom rows.
## api-skip: page.visible, page.visible_items

init -900 python:

    class SCMKItem(object):
        def __init__(self, kind, key=None, label="", **kw):
            self.kind = kind
            self.key = key
            self.label = label
            self.default = kw.get("default")
            self.at_once = kw.get("at_once", False)
            self.show_if = kw.get("show_if")          # None, a key (shown while that toggle is on) or a function
            self.half = kw.get("half", False)
            self.on_change = kw.get("on_change")
            self.lo = kw.get("lo", 0)
            self.hi = kw.get("hi", 1)
            self.step = kw.get("step", 1)
            self.fmt = kw.get("fmt", "{}")
            self.options = kw.get("options", [])
            self.color = kw.get("color", "dim")
            self.fn = kw.get("fn")
            self.tip = kw.get("tip")                  # one line shown at the bottom while the mouse is on the row
            self.screen = kw.get("screen")            # custom rows: the mod's screen, used with (page, item, width)

    class SCMKPage(object):
        def __init__(self, mod, title=None):
            self.mod = mod
            self.title = title or mod.name
            self.items = []
            self.defaults = {}

        def _add(self, item):
            self.items.append(item)
            if item.key is not None:
                self.defaults[item.key] = item.default
            return item

        def toggle(self, key, label, default=True, at_once=False, show_if=None, half=False, on_change=None, tip=None):
            return self._add(SCMKItem("toggle", key, label, default=bool(default), at_once=at_once,
                                      show_if=show_if, half=half, on_change=on_change, tip=tip))

        def slider(self, key, label, lo, hi, step=1, default=None, fmt="{}", at_once=False, show_if=None, on_change=None, tip=None):
            return self._add(SCMKItem("slider", key, label, lo=lo, hi=hi, step=step,
                                      default=lo if default is None else default, fmt=fmt,
                                      at_once=at_once, show_if=show_if, on_change=on_change, tip=tip))

        def choice(self, key, label, options, default=None, at_once=False, show_if=None, on_change=None, tip=None):
            return self._add(SCMKItem("choice", key, label, options=list(options),
                                      default=options[0][0] if default is None else default,
                                      at_once=at_once, show_if=show_if, on_change=on_change, tip=tip))

        def section(self, title, show_if=None):
            # a heading that groups the settings below it
            return self._add(SCMKItem("section", None, title, show_if=show_if))

        def note(self, text, color="dim", show_if=None):
            # color: "dim" (grey), "warn" (orange) or a #color
            return self._add(SCMKItem("note", None, text, color=color, show_if=show_if))

        def button(self, label, fn, show_if=None, tip=None):
            return self._add(SCMKItem("button", None, label, fn=fn, show_if=show_if, tip=tip))

        def custom(self, screen, key=None, default=None, show_if=None):
            # a row drawn by your own screen: screen mymod_row(page, item, width). With a key, its value is
            # saved like the others (page.get(key), scmk_set(page, item, value)) and Reset sets it back.
            return self._add(SCMKItem("custom", key, "", screen=screen, default=default, show_if=show_if))

        def value(self, key, default=None):
            # a value saved like the settings, with no row on the page; Reset sets it back to default
            return self._add(SCMKItem("value", key, "", default=default, show_if=lambda: False))

        def get(self, key):
            return scmk_get(key, self.defaults.get(key))

        def set(self, key, value):
            # saves a value of this page, as if the player changed it (on_change runs)
            item = next((i for i in self.items if i.key == key), None)
            if item is None:
                raise KeyError("no setting {!r} on this page".format(key))
            scmk_set(self, item, value)

        def visible(self, item):
            s = item.show_if
            if s is None:
                return True
            if callable(s):
                try:
                    return bool(s())
                except Exception:
                    return False
            return bool(self.get(s))

        def visible_items(self):
            return [i for i in self.items if self.visible(i)]

    def scmk_lbl(x):
        # labels, tips and titles may be text or a function giving the text (to follow the language)
        try:
            return x() if callable(x) else x
        except Exception:
            return ""

    def scmk_get(key, default=None):
        v = getattr(persistent, key, None)
        return default if v is None else v

    SCMK_SAVE_LATER = {"dirty": False}

    def _scmk_on_change(page, item, value):
        # the setting's own function, after its value changed (a change, or Reset)
        if item.on_change is None:
            return
        try:
            item.on_change(value)
        except Exception as e:
            page.mod.log("ERROR in on_change of {}: {}".format(item.key, e))
            page.mod.log(_scmk_traceback.format_exc())
            page.mod.warn(scmk_t("w_part_off", log=page.mod._log_name()))

    def scmk_set(page, item, value, dragging=False):
        # dragging: a slider moving; saved (and logged) once, when the window closes
        setattr(persistent, item.key, value)
        if dragging:
            SCMK_SAVE_LATER["dirty"] = True
        else:
            renpy.save_persistent()
            page.mod.log("setting {} = {}".format(item.key, value))
        _scmk_on_change(page, item, value)
        renpy.restart_interaction()

    def scmk_save_later():
        if SCMK_SAVE_LATER["dirty"]:
            SCMK_SAVE_LATER["dirty"] = False
            renpy.save_persistent()

    def scmk_flip(page, item):
        scmk_set(page, item, not page.get(item.key))

    def scmk_cycle(page, item):
        vals = [v for v, _ in item.options]
        cur = page.get(item.key)
        i = vals.index(cur) if cur in vals else -1
        scmk_set(page, item, vals[(i + 1) % len(vals)])

    def scmk_choice_label(page, item):
        cur = page.get(item.key)
        for v, label in item.options:
            if v == cur:
                return scmk_lbl(label)
        return str(cur)

    class SCMKSliderValue(BarValue, DictEquality):
        def __init__(self, page, item):
            self.page = page
            self.item = item

        def changed(self, v):
            val = self.item.lo + v
            if isinstance(self.item.step, int) and isinstance(self.item.lo, int):
                val = int(round(val))
            if val != self.page.get(self.item.key):
                scmk_set(self.page, self.item, val, dragging=True)

        def get_adjustment(self):
            cur = self.page.get(self.item.key)
            return ui.adjustment(range=self.item.hi - self.item.lo, value=cur - self.item.lo,
                                 step=self.item.step, changed=self.changed)

    def _scmk_settings(mod, title=None):
        if mod.page is None:
            mod.page = SCMKPage(mod, title)
        return mod.page

    SCMKMod.settings = lambda self, title=None: _scmk_settings(self, title)
    SCMKMod.get = lambda self, key, default=None: scmk_get(key, self.page.defaults.get(key, default) if self.page else default)
