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
# mod's prefix. The window has a tab per mod, a Keys tab and a Mods tab.
# It opens from the mod's Options button in the game's Modifications menu,
# from any key a mod binds to scmk.open(...), or with the kit's own key
# (none by default, set one on the Keys page).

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

        def toggle(self, key, label, default=True, at_once=False, show_if=None, half=False, on_change=None):
            return self._add(SCMKItem("toggle", key, label, default=bool(default), at_once=at_once,
                                      show_if=show_if, half=half, on_change=on_change))

        def slider(self, key, label, lo, hi, step=1, default=None, fmt="{}", at_once=False, show_if=None, on_change=None):
            return self._add(SCMKItem("slider", key, label, lo=lo, hi=hi, step=step,
                                      default=lo if default is None else default, fmt=fmt,
                                      at_once=at_once, show_if=show_if, on_change=on_change))

        def choice(self, key, label, options, default=None, at_once=False, show_if=None, on_change=None):
            return self._add(SCMKItem("choice", key, label, options=list(options),
                                      default=options[0][0] if default is None else default,
                                      at_once=at_once, show_if=show_if, on_change=on_change))

        def note(self, text, color="dim", show_if=None):
            # color: "dim" (grey), "warn" (orange) or a #color
            return self._add(SCMKItem("note", None, text, color=color, show_if=show_if))

        def button(self, label, fn, show_if=None):
            return self._add(SCMKItem("button", None, label, fn=fn, show_if=show_if))

        def get(self, key):
            return scmk_get(key, self.defaults.get(key))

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

    def scmk_get(key, default=None):
        v = getattr(persistent, key, None)
        return default if v is None else v

    def scmk_set(page, item, value):
        setattr(persistent, item.key, value)
        renpy.save_persistent()
        page.mod.log("setting {} = {}".format(item.key, value))
        if item.on_change is not None:
            try:
                item.on_change(value)
            except Exception as e:
                page.mod.log("ERROR in on_change of {}: {}".format(item.key, e))
                page.mod.log(_scmk_traceback.format_exc())
        renpy.restart_interaction()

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
                return label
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
                scmk_set(self.page, self.item, val)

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

    #-----------------------------------------------------------------------
    # The window
    #-----------------------------------------------------------------------
    SCMK_UI = {"tab": None, "catch": None}      # open tab, key being changed on the Keys page

    def scmk_tabs():
        # [(tab id, title)]: mods with a page, then Keys and Mods
        tabs = [(m.id, m.page.title) for m in scmk.mods.values() if m.page is not None]
        return tabs + [("_keys", "Keys"), ("_mods", "Mods")]

    def scmk_open(tab=None):
        if tab is None or tab not in [t for t, _ in scmk_tabs()]:
            tab = SCMK_UI["tab"] or scmk_tabs()[0][0]
        SCMK_UI["tab"] = tab
        SCMK_UI["catch"] = None
        renpy.show_screen("scmk_window")
        renpy.restart_interaction()

    def scmk_tab(tab):
        SCMK_UI["tab"] = tab
        SCMK_UI["catch"] = None
        renpy.restart_interaction()

    def scmk_close():
        SCMK_UI["catch"] = None
        renpy.hide_screen("scmk_window")
        renpy.restart_interaction()

    def scmk_restart():
        renpy.save_persistent()
        renpy.exports.quit(relaunch=True)

    def scmk_catch(full):
        SCMK_UI["catch"] = full
        renpy.restart_interaction()

    def scmk_catch_done(result=None):
        SCMK_UI["catch"] = None
        renpy.restart_interaction()

    SCMKMod.open_settings = lambda self: scmk_open(self.id)

    # ---- the game's own look, flat colors when its files are missing --------
    SCMK_PANEL = "images/interface/chuch_menu/container.png"

    def scmk_panel():
        try:
            if renpy.loadable(SCMK_PANEL):
                return Frame(SCMK_PANEL, 40, 40, tile=False)
        except Exception:
            pass
        return Solid("#1b1713f5")

    def scmk_art(name, size, hover=False):
        try:
            art = renpy.store.MOD_MENU_ART[name]
        except Exception:
            p = "images/interface/mods_menu/{}.png".format(name)
            art = p if renpy.loadable(p) else None
        if art is None:
            return Solid("#4a3b2e" if hover else "#3d3027")
        if hover:
            return Transform(art, xysize=size, fit="fill", matrixcolor=BrightnessMatrix(0.08))
        return Transform(art, xysize=size, fit="fill")

    def scmk_color(c):
        return {"dim": "#8a7f70", "warn": "#e0846a"}.get(c, c)

    def scmk_btn_style():
        try:
            return "mods_menu_button_text" if "mods_menu_button_text" in renpy.style.styles else "default"
        except Exception:
            return "default"

    def scmk_page_rows(page):
        # [("one", item) or ("pair", [item, item])]: half width toggles go two by two
        rows, items, i = [], page.visible_items(), 0
        while i < len(items):
            it = items[i]
            if it.kind == "toggle" and it.half:
                pair = [it]
                if i + 1 < len(items) and items[i + 1].kind == "toggle" and items[i + 1].half:
                    pair.append(items[i + 1])
                rows.append(("pair", pair))
                i += len(pair)
            else:
                rows.append(("one", it))
                i += 1
        return rows

    def scmk_mods_lines():
        # text lines for the Mods tab
        out = []
        out.append(("head", "SC Mod Kit {}   game {}".format(scmk.version, scmk.game_version())))
        out.append(("head", "Mods built on the kit"))
        for m in scmk.mods.values():
            state = "on" if m.enabled else "SWITCHED OFF"
            out.append(("row", "{}  {}  ({})".format(m.name, m.version, state)))
            for w in m.warnings:
                out.append(("warn", "    " + w))
        kit_folders = set(m.folder for m in scmk.mods.values() if m.folder)
        others = [(f, meta) for f, meta in scmk.active_mods().items() if f not in kit_folders]
        if others:
            out.append(("head", "Other enabled mods"))
            for f, meta in others:
                out.append(("row", "{}  {}".format(meta.get("name", f), meta.get("version", ""))))
        rep = _scmk_hooks_report()
        if rep:
            out.append(("head", "Game functions changed by more than one mod (all run, in this order)"))
            for name, ids in rep:
                out.append(("row", "{}: {}".format(name, " > ".join(ids))))
        out.append(("dim", "Logs: the mod_logs folder in the game folder."))
        return out

#-----------------------------------------------------------------------
# Screens
#-----------------------------------------------------------------------
screen scmk_row_toggle(page, item, width):
    button:
        xysize (width, 42)
        padding (0, 0)
        background scmk_art("row_normal", (width, 42))
        hover_background scmk_art("row_normal", (width, 42), True)
        action Function(scmk_flip, page, item)
        hbox:
            xpos 14
            yalign 0.5
            spacing 14
            add scmk_art("checkbox_on" if page.get(item.key) else "checkbox_off", (30, 30)) yalign 0.5
            text item.label size (20 if item.half else 22) color "#e2d6c4" yalign 0.5

screen scmk_row_choice(page, item, width):
    button:
        xysize (width, 42)
        padding (0, 0)
        background scmk_art("row_normal", (width, 42))
        hover_background scmk_art("row_normal", (width, 42), True)
        action Function(scmk_cycle, page, item)
        text item.label size 22 color "#e2d6c4" xpos 14 yalign 0.5
        text scmk_choice_label(page, item) size 22 color "#ffc866" xalign 1.0 xoffset -16 yalign 0.5

screen scmk_row_slider(page, item, width):
    frame:
        xysize (width, 42)
        padding (14, 0)
        background scmk_art("row_normal", (width, 42))
        hbox:
            yalign 0.5
            spacing 14
            text item.label size 22 color "#e2d6c4" yalign 0.5 xsize int(width * 0.42)
            bar value SCMKSliderValue(page, item) xsize int(width * 0.38) ysize 16 yalign 0.5:
                left_bar Solid("#c99a52")
                right_bar Solid("#2a221c")
                thumb Solid("#ffc866", xsize=6)
            text item.fmt.format(page.get(item.key)) size 22 color "#ffc866" yalign 0.5

screen scmk_page(page, width):
    vbox:
        spacing 6
        for w in page.mod.warnings:
            text w size 18 color "#e0846a" xsize width
        for kind, row in scmk_page_rows(page):
            if kind == "pair":
                hbox:
                    spacing 10
                    for p in row:
                        use scmk_row_toggle(page, p, (width - 10) // 2)
            elif row.kind == "toggle":
                use scmk_row_toggle(page, row, width)
            elif row.kind == "slider":
                use scmk_row_slider(page, row, width)
            elif row.kind == "choice":
                use scmk_row_choice(page, row, width)
            elif row.kind == "note":
                text row.label size 16 color scmk_color(row.color) xsize width
            elif row.kind == "button":
                textbutton row.label action Function(row.fn) text_size 20

screen scmk_keys_page(width):
    vbox:
        spacing 6
        text "Click Change, then press the new key. Esc cancels, Delete removes the key." size 16 color "#8a7f70"
        if not SCMK_KEYS:
            text "No mod has keys yet." size 20 color "#e2d6c4"
        for k in SCMK_KEYS:
            frame:
                xsize width
                padding (14, 8)
                background scmk_art("row_normal", (width, 42))
                vbox:
                    hbox:
                        spacing 14
                        text "[k.mod.name]: [k.label]" size 20 color "#e2d6c4" min_width int(width * 0.5) yalign 0.5
                        text ("press a key..." if SCMK_UI["catch"] == k.full else scmk_key_text(k.bound)) size 20 color "#ffc866" min_width 150 yalign 0.5
                        textbutton "Change" action Function(scmk_catch, k.full) text_size 18 yalign 0.5
                        textbutton "Default" action Function(scmk_set_key, k.full, None) text_size 18 yalign 0.5
                    if k.note:
                        text k.note size 15 color "#e0846a"
    if SCMK_UI["catch"]:
        add SCMKKeyCatcher(SCMK_UI["catch"])

screen scmk_mods_page(width):
    vbox:
        spacing 4
        for kind, line in scmk_mods_lines():
            if kind == "head":
                text line size 20 color "#ffc866"
            elif kind == "warn":
                text line size 16 color "#e0846a" xsize width
            elif kind == "dim":
                text line size 16 color "#8a7f70"
            else:
                text line size 18 color "#e2d6c4" xsize width

screen scmk_window():
    zorder 2000
    modal True
    if not SCMK_UI["catch"]:
        key "K_ESCAPE" action Function(scmk_close)

    add Solid("#000a")

    frame:
        align (0.5, 0.5)
        xysize (1180, 900)
        background scmk_panel()
        padding (50, 40)

        hbox:
            spacing 30
            # tabs
            vbox:
                xsize 240
                spacing 8
                text "Mods" size 28 color "#ffc866"
                for tab, title in scmk_tabs():
                    button:
                        xysize (240, 48)
                        padding (0, 0)
                        background scmk_art("row_selected" if SCMK_UI["tab"] == tab else "row_normal", (240, 48))
                        hover_background scmk_art("row_normal", (240, 48), True)
                        action Function(scmk_tab, tab)
                        text title size 20 color "#e2d6c4" xpos 14 yalign 0.5

            # the open page
            vbox:
                xsize 810
                spacing 10
                $ tabs = dict(scmk_tabs())
                text tabs.get(SCMK_UI["tab"], "") size 30 color "#ffc866"
                viewport:
                    ysize 640
                    scrollbars "vertical"
                    mousewheel True
                    vscrollbar_xsize 8
                    vscrollbar_base_bar Solid("#2a221c")
                    vscrollbar_thumb Solid("#7a6248")
                    vscrollbar_unscrollable "hide"
                    vbox:
                        if SCMK_UI["tab"] == "_keys":
                            use scmk_keys_page(770)
                        elif SCMK_UI["tab"] == "_mods":
                            use scmk_mods_page(770)
                        elif SCMK_UI["tab"] in scmk.mods and scmk.mods[SCMK_UI["tab"]].page:
                            use scmk_page(scmk.mods[SCMK_UI["tab"]].page, 770)
                text "Changes marked at once apply now, the others after a restart." size 16 color "#8a7f70"
                hbox:
                    xalign 0.5
                    spacing 30
                    button:
                        xysize (230, 64)
                        padding (0, 0)
                        background scmk_art("button_primary", (230, 64))
                        hover_background scmk_art("button_primary", (230, 64), True)
                        action Function(scmk_restart)
                        text "Restart now" style scmk_btn_style() size 26 align (0.5, 0.5)
                    button:
                        xysize (230, 64)
                        padding (0, 0)
                        background scmk_art("button_secondary", (230, 64))
                        hover_background scmk_art("button_secondary", (230, 64), True)
                        action Function(scmk_close)
                        text "Close" style scmk_btn_style() size 26 align (0.5, 0.5)

init -899 python:
    # the kit's own key to open the window: none by default, the player can set one on the Keys page
    scmk.me.key("window", "", lambda: scmk_open(), "Open this window")
