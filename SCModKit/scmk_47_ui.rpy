#=============================================================================
# scmk_47_ui.rpy  (SC Mod Kit)
#=============================================================================
#
# Windows, HUDs and widgets for coders, in the game's look, without screen language. Three classes to
# subclass, overriding only what you need (like a base class in Java):
#
#   class JournalWindow(scmk.ui.Window):            a window in the middle of the screen: a list of rows
#       title = "Battle Journal"
#       def rows(self):
#           return [scmk.ui.line("Won 3, lost 1"), scmk.ui.line("Day 4: won", "good")]
#   JOURNAL.window("journal", JournalWindow())
#   JOURNAL.open_window("journal")                    (a key, a button: Function(JOURNAL.open_window, "journal"))
#
#   class JournalHud(scmk.ui.Hud):                    rows on one of the game's screens (the map), always there
#       screen = "map_screen"
#       pos = (24, 205)
#       def rows(self): ...
#       def on_click(self): JOURNAL.open_window("journal")
#   JOURNAL.hud("journal_hud", JournalHud())
#
#   class Compass(scmk.ui.Widget):                    draw it yourself: animation, dragging
#       size = (160, 160)
#       draggable = True
#       animate = True
#       def draw(self, c, t):                         c: a canvas (image, text, rect, panel, bar, art)
#           c.panel(0, 0, 160, 160)
#           c.image("images/x.png", 80, 80, rotate=t * 90, center=True)
#   JOURNAL.widget("compass", Compass())              (screen = "map_screen" to sit on the map by itself)
#
# Rows: scmk.ui.line(text, tone), heading(text), gap(height), pair(label, value, tone), bar(value, max, label),
# button(text, fn), image(path, size). Tones: "dim", "good", "bad", "warn", "accent" (None: the usual text).
# A text can be a function (called when drawn), so it follows the player's language.
#
# Your own screens (level 2): `use scmk_dialog(title):` gives the panel, the dark backdrop, Escape and a Close button;
# the styles scmk_title, scmk_heading, scmk_line, scmk_dim, scmk_good, scmk_bad, scmk_warn, scmk_accent give the
# kit's sizes and colors; `use scmk_game_button(text, action)` is a button in the game's art.
#
# Every method you override runs guarded: an error is logged, warned once, and only that window, HUD or widget stops.
# When the kit switches your mod off, its windows, HUDs and widgets close.

## api-section: Windows, HUDs and widgets
## api: MOD.window(name, window=None, title=None, rows=None, width=760)
## Registers a window: a `scmk.ui.Window` (an instance or a subclass), or `title=` and `rows=` (a function returning rows) without a class. Open it with `MOD.open_window(name)`.
## api: MOD.open_window(name) -> bool
## Shows a window registered with `MOD.window` (calls its `on_open`). Escape and its Close button close it.
## api: MOD.close_window(name)
## Hides it (calls its `on_close`).
## api: MOD.window_open(name) -> bool
## True while that window shows.
## api: MOD.hud(name, hud)
## Shows a `scmk.ui.Hud` on the game's screen `hud.screen` (the map...) while `hud.when()` is True, hidden while the kit's window is open.
## api: MOD.widget(name, widget)
## Registers a `scmk.ui.Widget` you draw yourself. With `widget.screen` set it sits on that game screen by itself; otherwise open and close it.
## api: MOD.open_widget(name) -> bool
## Shows a widget that has no `screen` of its own.
## api: MOD.close_widget(name) -> bool
## Hides it.
## api: scmk.ui.Window
## Override `rows()`, and if you need them `title`, `width`, `buttons()`, `on_open()`, `on_close()`.
## api: scmk.ui.Hud
## Override `rows()`, and `screen`, `pos`, `width`, `panel` (False: no background), `when()`, `on_click()`.
## api: scmk.ui.Widget
## Override `draw(c, t)` (c: a canvas, t: seconds since shown), and `size`, `pos`, `screen`, `draggable`, `remember` (keep where it was dragged), `animate` (draw every frame), `tick(dt)`, `when()`, `on_click(x, y)`, `on_drop(x, y)`.
## api: scmk.ui.show(screen, *args)
## Shows your own screen above the game's screens: for a screen made with `use scmk_dialog`. `scmk.ui.Show(screen)` is the same as a button action.
## api-skip: scmk.ui.Show
## api: scmk.ui.line(text, tone=None)
## A row of text. Tones: "dim", "good", "bad", "warn", "accent" (None: the usual text). A text can be a function.
## api: scmk.ui.heading(text)
## A heading row.
## api: scmk.ui.gap(height=10)
## Empty space.
## api: scmk.ui.pair(label, value, tone=None)
## A label on the left, its value on the right.
## api: scmk.ui.bar(value, max, label=None)
## A filled bar, with an optional label above it.
## api: scmk.ui.button(text, fn)
## A button in the game's art; `fn()` runs guarded. Also what `Window.buttons()` returns.
## api: scmk.ui.image(path, size=None)
## A picture, fitted into `size` (w, h) when given.
## api-skip: SCMKRow, SCMKCanvas, SCMKWidgetView, SCMKUIEntry

init -900 python:

    SCMK_UI_TONES = {None: "#e2d6c4", "line": "#e2d6c4", "dim": "#8a7f70", "good": "#9fd49a", "bad": "#e0846a",
                     "warn": "#ffb35c", "accent": "#ffc866", "title": "#ffc866", "heading": "#ffc866"}

    def _scmk_ui_text(v):
        # a text, or a function giving one (so it follows the player's language)
        try:
            v = v() if callable(v) else v
        except Exception:
            v = "?"
        return "" if v is None else str(v)

    # ---- rows ----------------------------------------------------------------------------------------------
    class SCMKRow(object):
        def __init__(self, kind, text=None, tone=None, value=None, max=None, fn=None, path=None, size=None, height=0):
            self.kind, self.text, self.tone = kind, text, tone
            self.value, self.max, self.fn, self.path, self.size, self.height = value, max, fn, path, size, height

        def shown(self):
            return _scmk_ui_text(self.text)

        def style(self):
            return "scmk_" + (self.tone if self.tone in SCMK_UI_TONES and self.tone else "line")

    SCMKUI.line = staticmethod(lambda text, tone=None: SCMKRow("line", text, tone))
    SCMKUI.heading = staticmethod(lambda text: SCMKRow("heading", text, "heading"))
    SCMKUI.gap = staticmethod(lambda height=10: SCMKRow("gap", height=height))
    SCMKUI.pair = staticmethod(lambda label, value, tone=None: SCMKRow("pair", label, tone, value=value))
    SCMKUI.bar = staticmethod(lambda value, max, label=None: SCMKRow("bar", label, value=value, max=max))
    SCMKUI.button = staticmethod(lambda text, fn: SCMKRow("button", text, fn=fn))
    SCMKUI.image = staticmethod(lambda path, size=None: SCMKRow("image", path=path, size=size))

    # ---- the classes to subclass -----------------------------------------------------------------------------
    class SCMKWindow(object):
        title = ""
        width = 760
        def rows(self):
            return []
        def buttons(self):
            return []                   # more buttons next to Close: [scmk.ui.button(text, fn)]
        def on_open(self):
            pass
        def on_close(self):
            pass

    class SCMKHud(object):
        screen = "map_screen"
        pos = (40, 260)
        width = 280
        panel = True
        def rows(self):
            return []
        def when(self):
            return True
        def on_click(self):
            pass

    class SCMKWidget(object):
        screen = None
        pos = (100, 100)
        size = (200, 120)
        draggable = False
        remember = True
        animate = False
        def draw(self, c, t):
            pass
        def tick(self, dt):
            pass
        def when(self):
            return True
        def on_click(self, x, y):
            pass
        def on_drop(self, x, y):
            pass

    SCMKUI.Window, SCMKUI.Hud, SCMKUI.Widget = SCMKWindow, SCMKHud, SCMKWidget

    # ---- the registry ----------------------------------------------------------------------------------------
    class SCMKUIEntry(object):
        def __init__(self, mod, name, kind, obj):
            self.mod, self.name, self.kind, self.obj = mod, name, kind, obj
            self.off = False
            self.tag = "scmk_{}_{}_{}".format({"window": "mw", "hud": "mh", "widget": "mg"}[kind], mod.id, name)
            self.down = None            # a widget: where the mouse went down (and where the widget was)
            self.moved = False
            self.last_st = None

    SCMK_UI_ENTRIES = {}                # (mod id, name, kind) -> SCMKUIEntry
    SCMK_UI_TAGS = {}                   # screen tag -> SCMKUIEntry

    def _scmk_ui_entry(mod_id, name, kind):
        e = SCMK_UI_ENTRIES.get((mod_id, name, kind))
        return e if e is not None and e.mod.enabled else None

    def _scmk_ui_call(e, what, *args):
        # one of the methods a coder overrides, guarded: the first error stops only this window, HUD or widget
        if e is None or e.off:
            return None
        try:
            return getattr(e.obj, what)(*args)
        except Exception as ex:
            e.off = True
            e.mod.log("ERROR in {} {} ({}.{}): {}".format(e.kind, e.name, type(e.obj).__name__, what, ex))
            e.mod.log(_scmk_traceback.format_exc())
            e.mod.warn(scmk_t("w_part_off", log=e.mod._log_name()))
            return None

    def _scmk_ui_register(mod, name, kind, obj, base):
        if isinstance(obj, type):
            obj = obj()
        if not isinstance(obj, base):
            raise TypeError("{}: {} {!r} must be a scmk.ui.{}".format(mod.id, kind, name, base.__name__[4:]))
        e = SCMKUIEntry(mod, name, kind, obj)
        old = SCMK_UI_ENTRIES.get((mod.id, name, kind))
        if old is not None:
            SCMK_UI_TAGS.pop(old.tag, None)
        SCMK_UI_ENTRIES[(mod.id, name, kind)] = e
        SCMK_UI_TAGS[e.tag] = e
        return e

    def scmk_ui_rows(e):
        # the rows to draw, or one line saying it stopped
        if e is None:
            return []
        if not e.off:
            rows = _scmk_ui_call(e, "rows")
            if not e.off:
                return [r for r in (rows or []) if isinstance(r, SCMKRow)]
        return [SCMKRow("line", scmk_t("w_part_off", log=e.mod._log_name()), "bad")]

    def scmk_ui_buttons(e):
        if e is None or e.off or not hasattr(e.obj, "buttons"):
            return []
        return [r for r in (_scmk_ui_call(e, "buttons") or []) if isinstance(r, SCMKRow) and r.kind == "button"]

    def scmk_ui_click(e, row):
        # a button row: its function runs guarded (an error stops only this window)
        if e is None or e.off or row.fn is None:
            return
        try:
            row.fn()
        except Exception as ex:
            e.off = True
            e.mod.log("ERROR in a button of {} {}: {}".format(e.kind, e.name, ex))
            e.mod.log(_scmk_traceback.format_exc())
            e.mod.warn(scmk_t("w_part_off", log=e.mod._log_name()))
        renpy.restart_interaction()

    # ---- windows ---------------------------------------------------------------------------------------------
    def _scmk_window(mod, name, window=None, title=None, rows=None, width=None):
        if window is None:
            window = SCMKWindow()
            if title is not None:
                window.title = title
            if rows is not None:
                window.rows = rows          # an instance attribute: called without self
        if width is not None:
            window.width = width
        _scmk_ui_register(mod, name, "window", window, SCMKWindow)
        mod.log("window {} ready".format(name))
        return window

    def _scmk_open_window(mod, name):
        e = _scmk_ui_entry(mod.id, name, "window")
        if e is None:
            if (mod.id, name, "window") not in SCMK_UI_ENTRIES:
                mod.log("open_window: no window {!r} (register it with MOD.window first)".format(name))
            return False
        _scmk_ui_call(e, "on_open")
        renpy.show_screen("scmk_mod_window", mod.id, name, _tag=e.tag, _zorder=SCMK_UI_ZORDER)
        renpy.restart_interaction()
        return True

    # Your own screen made with `use scmk_dialog`: show it with these, so it comes above the game's screens (a screen
    # taken in with `use` can't set its own zorder)
    SCMK_UI_ZORDER = 1500

    def _scmk_ui_show(name, *args, **kw):
        kw.setdefault("_zorder", SCMK_UI_ZORDER)
        renpy.show_screen(name, *args, **kw)
        renpy.restart_interaction()

    SCMKUI.show = staticmethod(_scmk_ui_show)
    SCMKUI.Show = staticmethod(lambda name, *args, **kw: Show(name, None, *args, _zorder=kw.pop("_zorder", SCMK_UI_ZORDER), **kw))

    def _scmk_close_window(mod_id, name):
        e = SCMK_UI_ENTRIES.get((mod_id, name, "window"))
        if e is None:
            return
        if renpy.get_screen(e.tag):
            renpy.hide_screen(e.tag)
            _scmk_ui_call(e, "on_close")
            renpy.restart_interaction()

    # ---- HUDs and widgets on game screens ------------------------------------------------------------------
    def _scmk_hud(mod, name, hud):
        e = _scmk_ui_register(mod, name, "hud", hud, SCMKHud)
        _scmk_attach(mod, e.obj.screen, "scmk_mod_hud", when=lambda: bool(_scmk_ui_call(e, "when")) and not e.off,
                     args=(mod.id, name), tag=e.tag)
        return e.obj

    def scmk_hud_click(e):
        _scmk_ui_call(e, "on_click")
        renpy.restart_interaction()

    def scmk_hud_clickable(e):
        return e is not None and type(e.obj).on_click is not SCMKHud.on_click

    def _scmk_widget(mod, name, widget):
        e = _scmk_ui_register(mod, name, "widget", widget, SCMKWidget)
        if e.obj.screen:
            _scmk_attach(mod, e.obj.screen, "scmk_mod_widget", when=lambda: bool(_scmk_ui_call(e, "when")) and not e.off,
                         args=(mod.id, name), tag=e.tag)
        return e.obj

    def _scmk_open_widget(mod, name, show=True):
        e = _scmk_ui_entry(mod.id, name, "widget")
        if e is None:
            return False
        if show:
            renpy.show_screen("scmk_mod_widget", mod.id, name, _tag=e.tag)
        elif renpy.get_screen(e.tag):
            renpy.hide_screen(e.tag)
        renpy.restart_interaction()
        return True

    def _scmk_widget_key(e):
        return "{}.{}".format(e.mod.id, e.name)

    def scmk_widget_pos(e):
        if e.obj.remember:
            p = (renpy.store.persistent.scmk_widget_pos or {}).get(_scmk_widget_key(e))
            if p:
                return (int(p[0]), int(p[1]))
        return tuple(e.obj.pos)

    def _scmk_widget_keep(e, x, y):
        e.obj.pos = (int(x), int(y))
        if e.obj.remember:
            d = dict(renpy.store.persistent.scmk_widget_pos or {})
            d[_scmk_widget_key(e)] = [int(x), int(y)]
            renpy.store.persistent.scmk_widget_pos = d

    # ---- switched off: everything of that mod closes ---------------------------------------------------------
    def _scmk_ui_undo(mod):
        for key, e in list(SCMK_UI_ENTRIES.items()):
            if e.mod is mod:
                try:
                    if renpy.get_screen(e.tag):
                        renpy.hide_screen(e.tag)
                except Exception:
                    pass
                SCMK_UI_TAGS.pop(e.tag, None)
                del SCMK_UI_ENTRIES[key]

    SCMK_UNDO.append(_scmk_ui_undo)

    SCMKMod.window = lambda self, name, window=None, title=None, rows=None, width=None: _scmk_window(self, name, window, title, rows, width)
    SCMKMod.open_window = lambda self, name: _scmk_open_window(self, name)
    SCMKMod.close_window = lambda self, name: _scmk_close_window(self.id, name)
    SCMKMod.window_open = lambda self, name: bool(SCMK_UI_ENTRIES.get((self.id, name, "window")) and
                                                  renpy.get_screen(SCMK_UI_ENTRIES[(self.id, name, "window")].tag))
    SCMKMod.hud = lambda self, name, hud: _scmk_hud(self, name, hud)
    SCMKMod.widget = lambda self, name, widget: _scmk_widget(self, name, widget)
    SCMKMod.open_widget = lambda self, name: _scmk_open_widget(self, name, True)
    SCMKMod.close_widget = lambda self, name: _scmk_open_widget(self, name, False)

    # ---- a widget: the canvas it draws on, and the displayable that holds it -------------------------------------
    class SCMKCanvas(object):
        """What draw(c, t) gets: the widget's own area, (0, 0) at its top left."""

        def __init__(self, size, st, at):
            self.w, self.h = int(size[0]), int(size[1])
            self.st, self.at = st, at
            self.render = renpy.Render(self.w, self.h)

        def _blit(self, d, x, y, center=False, w=None, h=None):
            cr = renpy.render(d, w or self.w, h or self.h, self.st, self.at)
            if center:
                x, y = x - cr.width / 2.0, y - cr.height / 2.0
            self.render.blit(cr, (int(x), int(y)))
            return cr.width, cr.height

        def image(self, img, x=0, y=0, zoom=1.0, alpha=1.0, rotate=None, size=None, center=False):
            d = renpy.displayable(img)
            kw = {}
            if zoom != 1.0:
                kw["zoom"] = zoom
            if alpha != 1.0:
                kw["alpha"] = alpha
            if rotate:
                kw["rotate"] = rotate
            if size:
                kw["xysize"] = (int(size[0]), int(size[1]))
                kw["fit"] = "contain"
            if kw:
                d = Transform(d, **kw)
            return self._blit(d, x, y, center)

        def text(self, s, x=0, y=0, size=22, tone=None, color=None, center=False, width=None):
            d = Text(_scmk_ui_text(s), style="scmk_text", size=size, color=color or SCMK_UI_TONES.get(tone, SCMK_UI_TONES[None]))
            return self._blit(d, x, y, center, w=width)

        def rect(self, x, y, w, h, color="#000a"):
            return self._blit(Solid(color), x, y, w=int(w), h=int(h))

        def panel(self, x=0, y=0, w=None, h=None):
            return self._blit(scmk_panel(), x, y, w=int(w or self.w), h=int(h or self.h))

        def art(self, name, x, y, w, h, hover=False):
            return self._blit(scmk_art(name, (int(w), int(h)), hover), x, y, w=int(w), h=int(h))

        def bar(self, x, y, w, h, value, maximum, color="#c99a52", back="#2a221c"):
            self.rect(x, y, w, h, back)
            part = min(1.0, max(0.0, float(value) / float(maximum))) if maximum else 0.0
            if part > 0:
                self.rect(x, y, max(1, int(w * part)), h, color)

    class SCMKWidgetView(renpy.Displayable):
        """The whole screen, so a dragged widget can go anywhere; it only takes the clicks on the widget."""

        def __init__(self, mod_id, name, **kw):
            super(SCMKWidgetView, self).__init__(**kw)
            self.mod_id, self.name = mod_id, name

        def _e(self):
            return _scmk_ui_entry(self.mod_id, self.name, "widget")

        def render(self, width, height, st, at):
            r = renpy.Render(width, height)
            e = self._e()
            if e is None or e.off:
                return r
            w = e.obj
            dt = 0.0 if e.last_st is None or st < e.last_st else st - e.last_st
            e.last_st = st
            if w.animate:
                _scmk_ui_call(e, "tick", dt)
            c = SCMKCanvas(w.size, st, at)
            _scmk_ui_call(e, "draw", c, st)
            if e.off:
                return r
            x, y = scmk_widget_pos(e)
            r.blit(c.render, (x, y))
            if w.animate:
                renpy.redraw(self, 0)
            return r

        def event(self, ev, x, y, st):
            import pygame_sdl2 as _pg
            e = self._e()
            if e is None or e.off:
                return None
            px, py = scmk_widget_pos(e)
            sw, sh = e.obj.size
            inside = px <= x < px + sw and py <= y < py + sh
            if ev.type == _pg.MOUSEBUTTONDOWN and getattr(ev, "button", 0) == 1 and inside:
                e.down, e.moved = (x, y, px, py), False
                raise renpy.display.core.IgnoreEvent()
            if ev.type == _pg.MOUSEMOTION and e.down is not None:
                dx, dy = x - e.down[0], y - e.down[1]
                if e.obj.draggable and (e.moved or abs(dx) + abs(dy) > 6):
                    e.moved = True
                    nx = min(max(0, e.down[2] + dx), renpy.config.screen_width - sw)
                    ny = min(max(0, e.down[3] + dy), renpy.config.screen_height - sh)
                    e.obj.pos = (int(nx), int(ny))
                    if e.obj.remember:
                        _scmk_widget_keep(e, nx, ny)
                    renpy.redraw(self, 0)
                raise renpy.display.core.IgnoreEvent()
            if ev.type == _pg.MOUSEBUTTONUP and getattr(ev, "button", 0) == 1 and e.down is not None:
                dx, dy = x - e.down[0], y - e.down[1]
                moved = e.moved or (e.obj.draggable and abs(dx) + abs(dy) > 6)   # also when no move came between
                if moved and not e.moved:
                    e.obj.pos = (int(min(max(0, e.down[2] + dx), renpy.config.screen_width - sw)),
                                 int(min(max(0, e.down[3] + dy), renpy.config.screen_height - sh)))
                e.down = None
                if moved:
                    nx, ny = e.obj.pos
                    _scmk_widget_keep(e, nx, ny)
                    _scmk_ui_call(e, "on_drop", nx, ny)
                elif inside:
                    _scmk_ui_call(e, "on_click", x - px, y - py)
                renpy.redraw(self, 0)
                renpy.restart_interaction()
                raise renpy.display.core.IgnoreEvent()
            return None

        def visit(self):
            return []

init 1 python:
    # the kit's text styles, in the game's fonts (all its languages): text "..." style "scmk_good"
    for _n, _size, _tone in (("title", 32, "title"), ("heading", 24, "heading"), ("line", 20, None), ("dim", 18, "dim"),
                             ("good", 20, "good"), ("bad", 20, "bad"), ("warn", 20, "warn"), ("accent", 20, "accent")):
        _s = Style(style.scmk_text)
        _s.size = _size
        _s.color = SCMK_UI_TONES[_tone]
        setattr(style, "scmk_" + _n, _s)

#-----------------------------------------------------------------------
# Level 2: your own screen, without the boilerplate
#
#   screen mymod_window():
#       use scmk_dialog(MYMOD.text("title")):
#           text "Hello" style "scmk_line"
#           use scmk_game_button("Do it", Function(mymod_do))
#-----------------------------------------------------------------------
screen scmk_dialog(title=None, width=760, close=None, buttons=()):
    style_prefix "scmk"
    $ _close = close if close is not None else Hide(renpy.current_screen().tag)
    key "K_ESCAPE" action _close
    # the dark backdrop takes the clicks, so nothing under the window reacts (a used screen can't be modal itself)
    button:
        xysize (config.screen_width, config.screen_height)
        padding (0, 0)
        background Solid("#000a")
        action NullAction()
    frame:
        align (0.5, 0.5)
        xsize width
        background scmk_panel()
        padding (50, 40)
        vbox:
            xfill True
            spacing 10
            if title:
                text title style "scmk_title"
            transclude
            null height 8
            hbox:
                xalign 0.5
                spacing 20
                for _b in buttons:
                    use scmk_game_button(_b.shown(), Function(_b.fn), primary=True)
                use scmk_game_button(scmk_t("close"), _close)

screen scmk_game_button(label, action, size=(230, 56), primary=False, text_size=22, pos=None):
    button:
        if pos is not None:
            pos pos
        xysize size
        padding (0, 0)
        background scmk_art("button_primary" if primary else "button_secondary", size)
        hover_background scmk_art("button_primary" if primary else "button_secondary", size, True)
        action action
        text label style scmk_btn_style() size text_size align (0.5, 0.5)

#-----------------------------------------------------------------------
# Level 1: what the classes draw
#-----------------------------------------------------------------------
screen scmk_rows(e, rows, width):
    for _r in rows:
        if _r.kind == "line":
            text _r.shown() style _r.style() xsize width
        elif _r.kind == "heading":
            text _r.shown() style "scmk_heading" xsize width
        elif _r.kind == "gap":
            null height _r.height
        elif _r.kind == "pair":
            hbox:
                xsize width
                text _r.shown() style "scmk_dim" yalign 0.5
                text _scmk_ui_text(_r.value) style _r.style() xalign 1.0 yalign 0.5
        elif _r.kind == "bar":
            vbox:
                spacing 4
                if _r.text:
                    text _r.shown() style "scmk_dim"
                bar:
                    value StaticValue(_r.value or 0, _r.max or 1)
                    xsize width
                    ysize 14
                    left_bar Solid("#c99a52")
                    right_bar Solid("#2a221c")
                    thumb None
        elif _r.kind == "button":
            use scmk_game_button(_r.shown(), Function(scmk_ui_click, e, _r), size=(min(width, 300), 50), text_size=20)
        elif _r.kind == "image":
            if _r.size:
                add Transform(_r.path, xysize=_r.size, fit="contain")
            else:
                add _r.path

screen scmk_mod_window(mod_id, name):
    $ _e = _scmk_ui_entry(mod_id, name, "window")
    if _e is not None:
        $ _rows = scmk_ui_rows(_e)
        use scmk_dialog(_scmk_ui_text(_e.obj.title), _e.obj.width, Function(_scmk_close_window, mod_id, name), scmk_ui_buttons(_e)):
            if len(_rows) > 16:
                viewport:
                    ysize 600
                    scrollbars "vertical"
                    mousewheel True
                    vscrollbar_xsize 8
                    vscrollbar_base_bar Solid("#2a221c")
                    vscrollbar_thumb Solid("#7a6248")
                    vbox:
                        spacing 8
                        use scmk_rows(_e, _rows, _e.obj.width - 120)
            else:
                vbox:
                    spacing 8
                    use scmk_rows(_e, _rows, _e.obj.width - 100)

screen scmk_mod_hud(mod_id, name):
    zorder 60
    $ _e = _scmk_ui_entry(mod_id, name, "hud")
    if _e is not None:
        $ _rows = scmk_ui_rows(_e)
        $ _w = _e.obj.width
        if scmk_hud_clickable(_e):
            button:
                pos _e.obj.pos
                xsize _w
                padding ((34, 26) if _e.obj.panel else (0, 0))
                background (scmk_panel() if _e.obj.panel else None)
                action Function(scmk_hud_click, _e)
                vbox:
                    spacing 4
                    use scmk_rows(_e, _rows, _w - (68 if _e.obj.panel else 0))
        else:
            frame:
                pos _e.obj.pos
                xsize _w
                padding ((34, 26) if _e.obj.panel else (0, 0))
                background (scmk_panel() if _e.obj.panel else None)
                vbox:
                    spacing 4
                    use scmk_rows(_e, _rows, _w - (68 if _e.obj.panel else 0))

screen scmk_mod_widget(mod_id, name):
    zorder 60
    add SCMKWidgetView(mod_id, name)
