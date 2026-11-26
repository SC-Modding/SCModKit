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
            self.tip = kw.get("tip")                  # one line shown at the bottom while the mouse is on the row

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
    SCMK_UI = {"tab": None, "catch": None,      # open tab, key being changed on the Keys page
               "keys_clash": False,                 # Keys page: only keys with a clash
               "keys_mod": None,                    # Keys page: only this mod's keys (None = all)
               "details": False}                    # Mods page: details for mod authors

    def scmk_tabs():
        # [(tab id, title)]: every mod on the kit (its info, and its settings if it has some), then Keys and Mods
        tabs = [(m.id, m.page.title if m.page is not None else m.name) for m in scmk.mods.values() if m is not scmk.me]
        return tabs + [("_keys", scmk_t("tab_keys")), ("_mods", scmk_t("tab_mods"))]

    def scmk_open(tab=None):
        _scmk_keys_apply()          # key notes in the current language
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

    def scmk_reset(page):
        # every setting of the page back to its default
        for item in page.items:
            if item.key is None:
                continue
            if getattr(persistent, item.key, None) is not None:
                setattr(persistent, item.key, None)
                if item.on_change is not None:
                    try:
                        item.on_change(item.default)
                    except Exception as e:
                        page.mod.log("ERROR in on_change of {}: {}".format(item.key, e))
        renpy.save_persistent()
        page.mod.log("settings reset to defaults")
        renpy.restart_interaction()

    def scmk_keys_shown():
        keys = SCMK_KEYS
        if SCMK_UI["keys_clash"]:
            keys = [k for k in keys if k.clash]
        if SCMK_UI["keys_mod"]:
            keys = [k for k in keys if k.mod.id == SCMK_UI["keys_mod"]]
        return keys

    def scmk_keys_mods():
        seen = []
        for k in SCMK_KEYS:
            if k.mod not in seen:
                seen.append(k.mod)
        return seen

    def scmk_keys_next_mod():
        ids = [None] + [m.id for m in scmk_keys_mods()]
        cur = SCMK_UI["keys_mod"]
        SCMK_UI["keys_mod"] = ids[(ids.index(cur) + 1) % len(ids)] if cur in ids else None
        renpy.restart_interaction()

    def scmk_keys_mod_label():
        if not SCMK_UI["keys_mod"]:
            return scmk_t("tab_mods") + ": " + scmk_t("keys_all")
        m = scmk.mods.get(SCMK_UI["keys_mod"])
        return scmk_t("tab_mods") + ": " + (m.name if m else SCMK_UI["keys_mod"])

    def scmk_about(mod):
        # (line with version and author, description) for the info at the top of a mod's tab, read once
        if getattr(mod, "_about", None) is None:
            desc = ""
            meta = scmk.active_mods().get(mod.folder or "", {})
            root = meta.get("path")
            if root:
                import os as _o
                names = sorted(f for f in _o.listdir(root) if f.lower().endswith((".txt", ".md")))
                names.sort(key=lambda f: not f.lower().startswith("readme"))
                for f in names:
                    try:
                        with open(_o.path.join(root, f), encoding="utf-8-sig", errors="replace") as fh:
                            text = fh.read().strip()
                    except Exception:
                        continue
                    paras = [" ".join(p.split()) for p in text.replace("\r", "").split("\n\n") if p.strip()]
                    # the first paragraph is usually "Name version by author": take the next one too
                    desc = " ".join(paras[1:2] if len(paras) > 1 and len(paras[0]) < 60 else paras[:1])
                    break
            if len(desc) > 400:
                desc = desc[:397].rsplit(" ", 1)[0] + "..."
            line = scmk_t("about_line", version=mod.version, author=mod.author or meta.get("author", "?"))
            mod._about = (line, desc)
        return mod._about

    def scmk_flip_ui(name):
        SCMK_UI[name] = not SCMK_UI[name]
        renpy.restart_interaction()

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
        return "scmk_btn_text"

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
        out.append(("head", scmk_t("mods_kit", kit=scmk.version, game=scmk.game_version())))
        out.append(("head", scmk_t("mods_on_kit")))
        for m in scmk.mods.values():
            state = scmk_t("mods_on") if m.enabled else scmk_t("mods_off")
            out.append(("row", "{}  {}  ({})".format(m.name, m.version, state)))
            for w in m.warnings:
                out.append(("warn", "    " + w))
        kit_folders = set(m.folder for m in scmk.mods.values() if m.folder)
        others = [(f, meta) for f, meta in scmk.active_mods().items() if f not in kit_folders]
        if others:
            out.append(("head", scmk_t("mods_other")))
            for f, meta in others:
                out.append(("row", "{}  {}".format(meta.get("name", f), meta.get("version", ""))))
        out.append(("dim", scmk_t("mods_logs")))
        return out

    def scmk_mods_details():
        # for mod authors only: code changed by more than one mod, hooks switched off
        out = []
        rep = _scmk_hooks_report()
        if rep:
            out.append(("head", scmk_t("mods_hooks")))
            for name, ids in rep:
                out.append(("row", "{}: {}".format(name, " > ".join(ids))))
        for h in SCMK_HOOKS:
            if not h.active:
                out.append(("warn", "{}.{} ({}): off, {}".format(h.owner, h.attr, h.mod, h.error)))
        if not out:
            out.append(("dim", "-"))
        return out

#-----------------------------------------------------------------------
# Styles: the game's own fonts for all its languages (FONT_TEXT_ANY and
# FONT_LABEL_ANY cover Latin, Cyrillic and Chinese). Ren'Py's default font
# has no Chinese letters, so without these Chinese would show as boxes.
#-----------------------------------------------------------------------
init 1 python:

    def _scmk_font(name):
        return globals().get(name) or style.default.font

    style.scmk_text = Style(style.default)
    style.scmk_text.font = _scmk_font("FONT_TEXT_ANY")
    style.scmk_button_text = Style(style.button_text)
    style.scmk_button_text.font = _scmk_font("FONT_TEXT_ANY")
    _scmk_btn_base = style.mods_menu_button_text if "mods_menu_button_text" in renpy.style.styles else style.default
    style.scmk_btn_text = Style(_scmk_btn_base)
    style.scmk_btn_text.font = _scmk_font("FONT_LABEL_ANY")

#-----------------------------------------------------------------------
# Screens
#-----------------------------------------------------------------------
screen scmk_row_toggle(page, item, width):
    style_prefix "scmk"
    button:
        xysize (width, 42)
        padding (0, 0)
        background scmk_art("row_normal", (width, 42))
        hover_background scmk_art("row_normal", (width, 42), True)
        action Function(scmk_flip, page, item)
        tooltip item.tip
        hbox:
            xpos 14
            yalign 0.5
            spacing 14
            add scmk_art("checkbox_on" if page.get(item.key) else "checkbox_off", (30, 30)) yalign 0.5
            text item.label size (20 if item.half else 22) color "#e2d6c4" yalign 0.5

screen scmk_row_choice(page, item, width):
    style_prefix "scmk"
    button:
        xysize (width, 42)
        padding (0, 0)
        background scmk_art("row_normal", (width, 42))
        hover_background scmk_art("row_normal", (width, 42), True)
        action Function(scmk_cycle, page, item)
        tooltip item.tip
        text item.label size 22 color "#e2d6c4" xpos 14 yalign 0.5
        text scmk_choice_label(page, item) size 22 color "#ffc866" xalign 1.0 xoffset -16 yalign 0.5

screen scmk_row_slider(page, item, width):
    style_prefix "scmk"
    button:
        xysize (width, 42)
        padding (14, 0)
        background scmk_art("row_normal", (width, 42))
        action NullAction()
        tooltip item.tip
        hbox:
            yalign 0.5
            spacing 14
            text item.label size 22 color "#e2d6c4" yalign 0.5 xsize int(width * 0.42)
            bar value SCMKSliderValue(page, item) xsize int(width * 0.38) ysize 16 yalign 0.5:
                left_bar Solid("#c99a52")
                right_bar Solid("#2a221c")
                thumb Solid("#ffc866", xsize=6)
            text item.fmt.format(page.get(item.key)) size 22 color "#ffc866" yalign 0.5

screen scmk_about(mod, width):
    style_prefix "scmk"
    $ about_line, about_desc = scmk_about(mod)
    vbox:
        spacing 4
        text about_line size 16 color "#8a7f70" substitute False
        if about_desc:
            text about_desc size 17 color "#c9b9a4" xsize width substitute False
        for w in mod.warnings:
            text w size 18 color "#e0846a" xsize width substitute False
        null height 6

screen scmk_page(page, width):
    style_prefix "scmk"
    vbox:
        spacing 6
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
            elif row.kind == "section":
                null height 6
                text row.label size 21 color "#ffc866"
            elif row.kind == "button":
                textbutton row.label action Function(row.fn) tooltip row.tip text_size 20
        if page.defaults:
            null height 10
            textbutton scmk_t("reset") action Function(scmk_reset, page) text_size 20 text_color "#c9b9a4" text_hover_color "#ffc866"

screen scmk_keys_page(width):
    style_prefix "scmk"
    vbox:
        spacing 6
        text scmk_t("keys_help") size 16 color "#8a7f70"
        hbox:
            spacing 24
            textbutton (scmk_t("keys_clash") if not SCMK_UI["keys_clash"] else scmk_t("keys_all")) action Function(scmk_flip_ui, "keys_clash") text_size 18 text_color "#c9b9a4" text_hover_color "#ffc866"
            textbutton scmk_keys_mod_label() action Function(scmk_keys_next_mod) text_size 18 text_color "#c9b9a4" text_hover_color "#ffc866"
        if not SCMK_KEYS:
            text scmk_t("keys_none") size 20 color "#e2d6c4"
        elif not scmk_keys_shown():
            text scmk_t("keys_no_clash") size 20 color "#e2d6c4"
        for k in scmk_keys_shown():
            frame:
                xsize width
                padding (14, 8)
                background scmk_art("row_normal", (width, 42))
                vbox:
                    hbox:
                        spacing 14
                        text "{}: {}".format(k.mod.name, k.label_text()) size 20 color "#e2d6c4" xsize int(width * 0.44) yalign 0.5 substitute False
                        text (scmk_t("press_key") if SCMK_UI["catch"] == k.full else scmk_key_text(k.bound)) size 20 color "#ffc866" xsize 110 yalign 0.5
                        textbutton scmk_t("change") action Function(scmk_catch, k.full) text_size 17 yalign 0.5
                        textbutton scmk_t("default") action Function(scmk_set_key, k.full, None) text_size 17 yalign 0.5
                    if k.note:
                        text k.note size 15 color "#e0846a"
    if SCMK_UI["catch"]:
        add SCMKKeyCatcher(SCMK_UI["catch"])

screen scmk_mods_lines(lines, width):
    style_prefix "scmk"
    for kind, line in lines:
        if kind == "head":
            text line size 20 color "#ffc866"
        elif kind == "warn":
            text line size 16 color "#e0846a" xsize width
        elif kind == "dim":
            text line size 16 color "#8a7f70"
        else:
            text line size 18 color "#e2d6c4" xsize width

screen scmk_mods_page(width):
    style_prefix "scmk"
    vbox:
        spacing 4
        use scmk_mods_lines(scmk_mods_lines(), width)
        null height 10
        textbutton ("[[x] " if SCMK_UI["details"] else "[[ ] ") + scmk_t("mods_details") action Function(scmk_flip_ui, "details") text_size 18 text_color "#c9b9a4" text_hover_color "#ffc866"
        if SCMK_UI["details"]:
            use scmk_mods_lines(scmk_mods_details(), width)

screen scmk_window():
    style_prefix "scmk"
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
                text scmk_t("window_title") size 28 color "#ffc866"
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
                        elif SCMK_UI["tab"] in scmk.mods:
                            use scmk_about(scmk.mods[SCMK_UI["tab"]], 770)
                            if scmk.mods[SCMK_UI["tab"]].page:
                                use scmk_page(scmk.mods[SCMK_UI["tab"]].page, 770)
                $ tip = GetTooltip()
                if tip:
                    text tip size 17 color "#ffc866" xsize 810 substitute False
                else:
                    text scmk_t("footer") size 16 color "#8a7f70"
                hbox:
                    xalign 0.5
                    spacing 30
                    button:
                        xysize (230, 64)
                        padding (0, 0)
                        background scmk_art("button_primary", (230, 64))
                        hover_background scmk_art("button_primary", (230, 64), True)
                        action Function(scmk_restart)
                        text scmk_t("restart") style scmk_btn_style() size 26 align (0.5, 0.5)
                    button:
                        xysize (230, 64)
                        padding (0, 0)
                        background scmk_art("button_secondary", (230, 64))
                        hover_background scmk_art("button_secondary", (230, 64), True)
                        action Function(scmk_close)
                        text scmk_t("close") style scmk_btn_style() size 26 align (0.5, 0.5)

init -899 python:
    # the kit's own key to open the window: none by default, the player can set one on the Keys page
    scmk.me.key("window", "", lambda: scmk_open(), lambda: scmk_t("key_window"))

# every notice at the first screen, in one list the player closes
screen scmk_notices():
    style_prefix "scmk"
    zorder 2100
    frame:
        pos (60, 50)                 # left of the game's main menu entries
        xsize 1080
        padding (36, 22)
        background Frame(Solid("#1b1713f0"), 0, 0)
        vbox:
            spacing 8
            text scmk_t("notices_title") size 22 color "#ffc866"
            for n in scmk.notices:
                text n size 18 color "#e2d6c4" xsize 1020 substitute False
            hbox:
                spacing 30
                textbutton scmk_t("notices_open") action [Hide("scmk_notices"), Function(scmk_open, "_mods")] text_size 18 text_color "#c9b9a4" text_hover_color "#ffc866"
                textbutton scmk_t("close") action Hide("scmk_notices") text_size 18 text_color "#c9b9a4" text_hover_color "#ffc866"
