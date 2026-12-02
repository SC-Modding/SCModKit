"""SC Mod Maker: make Saintly Corruption mods without code.

Double-click SCModMaker.pyw (Python 3 from python.org), or SCModMaker.exe from the modder download.
Make a new mod or open one, fill in its settings, rules, statuses, skills, numbers, texts and pictures, check it, try it
in the game and make the zip to share. Everything is saved in the mod's scmk.json, which the kit reads.
Guide: docs/nocode/MOD_MAKER.md
"""
import os
import subprocess
import sys
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk

# the core lives with SC Mod Studio's sidecar since 0.9.8 (the same file, moved); in the .exe it is bundled
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "SCModStudio", "sidecar"))
import scmk_maker_core as core  # noqa: E402

# ---- dark and light ------------------------------------------------------------------
# Dark is the default (the game's own look is dark). The button at the top right switches; it's remembered.
THEMES = {
    "dark": {"bg": "#1e1b18", "panel": "#26221e", "field": "#2f2a25", "fg": "#e8ddd0", "muted": "#9c9083",
             "accent": "#d7a65a", "select": "#5a3a24", "select_fg": "#fff4e6", "border": "#4a4038",
             "button": "#3a322b", "button_active": "#4b4037", "msg": "#171512", "bad": "#ff8a70", "good": "#9fd49a"},
    "light": {"bg": "#f3efe9", "panel": "#ebe5dc", "field": "#ffffff", "fg": "#231f1b", "muted": "#6e665d",
              "accent": "#8a5a1c", "select": "#e7c99b", "select_fg": "#1b1712", "border": "#c9beb0",
              "button": "#e2dacf", "button_active": "#d6ccbf", "msg": "#fbf8f3", "bad": "#a03020", "good": "#2f6f2a"},
}
THEME = dict(THEMES["dark"])


def dark_title_bar(win, dark):
    # Windows 10/11 draw the window's title bar dark too (ignored elsewhere)
    try:
        import ctypes
        win.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(win.winfo_id())
        value = ctypes.c_int(1 if dark else 0)
        for attr in (20, 19):          # DWMWA_USE_IMMERSIVE_DARK_MODE (and its older number)
            if ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(value), ctypes.sizeof(value)) == 0:
                break
    except Exception:
        pass


def apply_theme(root, name):
    THEME.clear()
    THEME.update(THEMES.get(name, THEMES["dark"]))
    THEME["name"] = name if name in THEMES else "dark"
    c = THEME
    st = ttk.Style(root)
    st.theme_use("clam")
    st.configure(".", background=c["bg"], foreground=c["fg"], fieldbackground=c["field"], bordercolor=c["border"],
                 darkcolor=c["bg"], lightcolor=c["bg"], troughcolor=c["panel"], focuscolor=c["accent"],
                 selectbackground=c["select"], selectforeground=c["select_fg"], insertcolor=c["fg"],
                 font=("Segoe UI", 10))
    st.configure("TFrame", background=c["bg"])
    st.configure("TLabel", background=c["bg"], foreground=c["fg"])
    st.configure("Muted.TLabel", background=c["bg"], foreground=c["muted"])
    st.configure("TLabelframe", background=c["bg"], bordercolor=c["border"])
    st.configure("TLabelframe.Label", background=c["bg"], foreground=c["accent"], font=("Segoe UI", 10, "bold"))
    st.configure("TButton", background=c["button"], foreground=c["fg"], bordercolor=c["border"], padding=(8, 3))
    st.map("TButton", background=[("pressed", c["select"]), ("active", c["button_active"])],
           foreground=[("disabled", c["muted"])])
    st.configure("TCheckbutton", background=c["bg"], foreground=c["fg"], indicatorbackground=c["field"],
                 indicatorforeground=c["accent"])
    st.map("TCheckbutton", background=[("active", c["bg"])], indicatorbackground=[("selected", c["field"])])
    st.configure("TEntry", fieldbackground=c["field"], foreground=c["fg"], bordercolor=c["border"], insertcolor=c["fg"])
    st.configure("TCombobox", fieldbackground=c["field"], background=c["button"], foreground=c["fg"],
                 arrowcolor=c["fg"], bordercolor=c["border"])
    st.map("TCombobox", fieldbackground=[("readonly", c["field"])], foreground=[("readonly", c["fg"])],
           selectbackground=[("readonly", c["field"])], selectforeground=[("readonly", c["fg"])])
    st.configure("TNotebook", background=c["bg"], bordercolor=c["border"], tabmargins=(0, 4, 0, 0))
    st.configure("TNotebook.Tab", background=c["panel"], foreground=c["muted"], padding=(12, 5), bordercolor=c["border"])
    st.map("TNotebook.Tab", background=[("selected", c["bg"])], foreground=[("selected", c["accent"])])
    st.configure("Treeview", background=c["field"], fieldbackground=c["field"], foreground=c["fg"],
                 bordercolor=c["border"], rowheight=24)
    st.map("Treeview", background=[("selected", c["select"])], foreground=[("selected", c["select_fg"])])
    st.configure("Treeview.Heading", background=c["panel"], foreground=c["accent"], bordercolor=c["border"],
                 font=("Segoe UI", 10, "bold"))
    st.map("Treeview.Heading", background=[("active", c["button_active"])])
    for sb in ("Vertical.TScrollbar", "Horizontal.TScrollbar"):
        st.configure(sb, background=c["button"], troughcolor=c["panel"], arrowcolor=c["fg"], bordercolor=c["border"])
    # the drop-down lists of the comboboxes are plain Tk
    root.option_add("*TCombobox*Listbox.background", c["field"])
    root.option_add("*TCombobox*Listbox.foreground", c["fg"])
    root.option_add("*TCombobox*Listbox.selectBackground", c["select"])
    root.option_add("*TCombobox*Listbox.selectForeground", c["select_fg"])
    root.configure(background=c["bg"])
    dark_title_bar(root, THEME["name"] == "dark")


def theme_text(widget, mono=False):
    widget.configure(background=THEME["msg"] if not mono else THEME["field"], foreground=THEME["fg"],
                     insertbackground=THEME["fg"], selectbackground=THEME["select"],
                     selectforeground=THEME["select_fg"], highlightthickness=1,
                     highlightbackground=THEME["border"], highlightcolor=THEME["accent"], relief="flat")


KINDS = [("NoCodeRules", "Rules: when something happens, change the heroine's numbers"),
         ("NoCodeBalance", "Numbers: give some of the game's numbers new values"),
         ("NoCodePictures", "Pictures: a picture pack with an on/off switch")]


def ask_form(parent, title, fields, values=None):
    """A small form. fields: [(key, label, kind, choices)], kind "text", "int", "num", "check", "combo",
    "pic" (choices: (names, pick), pick(window) gives a name or None) or "change" (choices: (hows, whats); key N
    gives howN, whatN and byN in one row). Returns {key: value} or None."""
    values = values or {}
    win = tk.Toplevel(parent)
    win.title(title)
    win.configure(background=THEME["bg"])
    win.transient(parent)
    dark_title_bar(win, THEME.get("name") == "dark")
    win.grab_set()
    win.resizable(False, False)
    frm = ttk.Frame(win, padding=14)
    frm.pack(fill="both", expand=True)
    vars_ = {}
    for row, (key, label, kind, choices) in enumerate(fields):
        ttk.Label(frm, text=label).grid(row=row, column=0, sticky="w", pady=3, padx=(0, 10))
        if kind == "check":
            v = tk.BooleanVar(value=bool(values.get(key, False)))
            ttk.Checkbutton(frm, variable=v).grid(row=row, column=1, sticky="w")
        elif kind == "change":
            hows, whats = choices
            line = ttk.Frame(frm)
            line.grid(row=row, column=1, sticky="we")
            for part, options, width in (("how", [""] + list(hows), 6), ("what", list(whats), 22), ("by", None, 12)):
                pv = tk.StringVar(value="" if values.get(part + key) is None else str(values.get(part + key)))
                w = (ttk.Combobox(line, textvariable=pv, values=options, width=width) if options is not None
                     else ttk.Entry(line, textvariable=pv, width=width))
                w.pack(side="left", padx=(0, 6))
                vars_[part + key] = (pv, "text")
            continue
        else:
            v = tk.StringVar(value="" if values.get(key) is None else str(values.get(key)))
            if kind == "combo":
                w = ttk.Combobox(frm, textvariable=v, values=choices or [], width=44)
            elif kind == "pic":
                names, pick = choices
                w = ttk.Frame(frm)
                ttk.Combobox(w, textvariable=v, values=names, width=33).pack(side="left")

                def choose(v=v, pick=pick):
                    name = pick(win)
                    if name:
                        v.set(name)
                ttk.Button(w, text="Choose...", command=choose).pack(side="left", padx=(6, 0))
            else:
                w = ttk.Entry(frm, textvariable=v, width=47)
            w.grid(row=row, column=1, sticky="we")
        vars_[key] = (v, kind)
    out = {}

    def ok():
        for key, (v, kind) in vars_.items():
            val = v.get()
            if kind == "check":
                out[key] = bool(val)
                continue
            val = val.strip()
            if kind in ("int", "num") and val != "":
                try:
                    val = float(val)
                    if kind == "int" or val.is_integer():
                        val = int(val)
                except ValueError:
                    messagebox.showerror(title, "\"{}\" must be a number.".format(dict((f[0], f[1]) for f in fields)[key]), parent=win)
                    return
            out[key] = val
        win.destroy()

    def cancel():
        out.clear()
        out["_cancel"] = True
        win.destroy()

    bar = ttk.Frame(frm)
    bar.grid(row=len(fields), column=0, columnspan=2, pady=(12, 0), sticky="e")
    ttk.Button(bar, text="OK", command=ok).pack(side="right")
    ttk.Button(bar, text="Cancel", command=cancel).pack(side="right", padx=6)
    win.bind("<Return>", lambda e: ok())
    win.bind("<Escape>", lambda e: cancel())
    parent.wait_window(win)
    return None if out.get("_cancel") or not out else out


# ---- machine translation (tools/scmk_translate.py, offline) -----------------------------------------------
LANG_NAMES = [("ru", "Russian"), ("fr", "French"), ("es", "Spanish"), ("de", "German"), ("zh-Hans", "Chinese")]


def translator():
    """The translate tool (bundled in the .exe, in tools/ next to the app otherwise), or None."""
    if core.TOOLS_DIR not in sys.path:
        sys.path.insert(0, core.TOOLS_DIR)
    try:
        import scmk_translate
        return scmk_translate
    except Exception:
        return None


class TranslateWindow(object):
    """Translates the open mod's README.txt, its texts and the texts of its scmk.json into the game's other
    languages, on this PC. The work runs in a thread; the window shows what it does."""

    def __init__(self, app):
        import queue
        self.app, self.tr = app, translator()
        self.q = queue.Queue()
        self.busy = False
        win = self.win = tk.Toplevel(app.root)
        win.title("Translate")
        win.configure(background=THEME["bg"])
        win.transient(app.root)
        dark_title_bar(win, THEME.get("name") == "dark")
        win.resizable(False, False)
        frm = ttk.Frame(win, padding=14)
        frm.pack(fill="both", expand=True)
        ttk.Label(frm, wraplength=560, justify="left", text=(
            "Machine-translates README.txt, your texts and the labels of your settings into the game's other "
            "languages, on this PC: nothing is sent anywhere. It uses the game's own words for its menus and "
            "buttons, marks what it wrote \"(ML)\" like the game's own machine-translated languages, and never "
            "changes what someone wrote by hand. Read the result, or ask a player who knows the language.")
        ).grid(row=0, column=0, columnspan=3, sticky="w", pady=(0, 10))
        self.models = self.tr.models_dir() if self.tr else ""
        self.langs, self.state = {}, {}
        for row, (code, name) in enumerate(LANG_NAMES, start=1):
            v = tk.BooleanVar(value=True)
            ttk.Checkbutton(frm, text="{} ({})".format(name, code), variable=v, command=self.refresh).grid(
                row=row, column=0, sticky="w")
            lab = ttk.Label(frm, style="Muted.TLabel")
            lab.grid(row=row, column=1, columnspan=2, sticky="w", padx=(10, 0))
            self.langs[code], self.state[code] = v, lab
        r = len(LANG_NAMES) + 1
        self.game = tk.StringVar(value=app.settings.get("game") or "")
        ttk.Label(frm, text="Game folder").grid(row=r, column=0, sticky="w", pady=(10, 0))
        ttk.Entry(frm, textvariable=self.game, width=48).grid(row=r, column=1, sticky="we", pady=(10, 0), padx=(10, 0))
        ttk.Button(frm, text="Choose...", command=self.choose_game).grid(row=r, column=2, sticky="w", pady=(10, 0), padx=(6, 0))
        ttk.Label(frm, text="(for the game's own words; empty: without them)", style="Muted.TLabel").grid(
            row=r + 1, column=1, columnspan=2, sticky="w", padx=(10, 0))
        self.force = tk.BooleanVar(value=False)
        ttk.Checkbutton(frm, text="Make my earlier machine translations again (after changing the English)",
                        variable=self.force).grid(row=r + 2, column=0, columnspan=3, sticky="w", pady=(8, 0))
        self.bar = ttk.Progressbar(frm, mode="determinate", length=560)
        self.bar.grid(row=r + 3, column=0, columnspan=3, sticky="we", pady=(12, 4))
        self.status = ttk.Label(frm, wraplength=560, justify="left", text="")
        self.status.grid(row=r + 4, column=0, columnspan=3, sticky="w")
        btns = ttk.Frame(frm)
        btns.grid(row=r + 5, column=0, columnspan=3, sticky="e", pady=(12, 0))
        ttk.Button(btns, text="Close", command=self.close).pack(side="right")
        self.go_btn = ttk.Button(btns, text="Translate", command=self.translate)
        self.go_btn.pack(side="right", padx=6)
        self.dl_btn = ttk.Button(btns, text="Download the models...", command=self.download)
        self.dl_btn.pack(side="right")
        win.protocol("WM_DELETE_WINDOW", self.close)
        self.refresh()
        self.win.after(100, self.poll)

    def chosen(self):
        return [c for c, _ in LANG_NAMES if self.langs[c].get()]

    def missing(self):
        return [c for c in self.chosen() if not self.tr.find_model(self.models, c)]

    def refresh(self):
        if self.tr is None or self.tr.engine_ready():
            why = "the translate tool is missing" if self.tr is None else self.tr.engine_ready()
            self.status.configure(text="Machine translation can't run here: {}.".format(why))
            for w in (self.go_btn, self.dl_btn):
                w.state(["disabled"])
            return
        for code, _ in LANG_NAMES:
            ready = self.tr.find_model(self.models, code)
            self.state[code].configure(text="ready" if ready else "needs a download of {} MB".format(self.tr.MODEL_MB[code]))
        miss = self.missing()
        self.dl_btn.state(["!disabled"] if miss and not self.busy else ["disabled"])
        self.go_btn.state(["!disabled"] if self.chosen() and not miss and not self.busy else ["disabled"])

    def choose_game(self):
        d = filedialog.askdirectory(title="Your game folder (the one with the game's .exe)", parent=self.win)
        if d:
            self.game.set(d)

    def run(self, work):
        import threading
        self.busy = True
        self.refresh()

        def job():
            try:
                work()
            except BaseException as e:        # a SystemExit from the tool too
                self.q.put(("error", str(e)))
            self.q.put(("done", None))
        threading.Thread(target=job, daemon=True).start()

    def download(self):
        miss = self.missing()
        total = sum(self.tr.MODEL_MB[c] for c in miss)
        if not messagebox.askyesno("Download the models", (
                "Download the free Argos Translate models for {} ({} MB in all) from argos-net.com into\n{}?\n\n"
                "Once is enough: every later translation runs on this PC.").format(
                    ", ".join(dict(LANG_NAMES)[c] for c in miss), total, self.models), parent=self.win):
            return
        prog = lambda lang, done, all_: self.q.put(("progress", (lang, done, all_)))
        self.run(lambda: self.tr.setup(miss, self.models, log=lambda s: self.q.put(("say", s)), progress=prog))

    def translate(self):
        langs, game, force, folder = self.chosen(), self.game.get().strip(), self.force.get(), self.app.mod.folder

        def work():
            tr = self.tr
            words = {}
            if game:
                self.q.put(("say", "Reading the game's own words..."))
                texts = tr.game_texts(game)
                words = {l: tr.game_glossary(texts, l) for l in langs}
            engines = {}
            for i, l in enumerate(langs):
                self.q.put(("say", "Loading the {} model...".format(dict(LANG_NAMES)[l])))
                engines[l] = tr.Engine(tr.find_model(self.models, l))
            done = []
            for i, l in enumerate(langs):
                self.q.put(("step", (i, len(langs), "Translating into {}...".format(dict(LANG_NAMES)[l]))))
                done += tr.translate_mod(folder, [l], engines, words, force, log=lambda s: None)
            self.q.put(("result", done))
        if game:
            self.app.settings["game"] = game
            core.save_settings(self.app.settings)
        self.run(work)

    def poll(self):
        try:
            while True:
                kind, v = self.q.get_nowait()
                if kind == "say":
                    self.status.configure(text=v)
                elif kind == "progress":
                    lang, done, total = v
                    self.bar.configure(maximum=max(total, 1), value=done)
                    self.status.configure(text="Downloading {}: {:.0f} of {:.0f} MB".format(dict(LANG_NAMES)[lang], done, total))
                elif kind == "step":
                    i, n, text = v
                    self.bar.configure(maximum=n, value=i)
                    self.status.configure(text=text)
                elif kind == "result":
                    self.bar.configure(value=self.bar["maximum"])
                    names = sorted(set(os.path.relpath(p, self.app.mod.folder) for p, _ in v))
                    self.status.configure(text="Done. Written: {}".format(", ".join(names)) if names else
                                          "Nothing to do: every language already has its texts.")
                    self.app.open_mod(self.app.mod.folder)        # scmk.json may have new languages
                    self.app.say("Machine translation done: {}. Read it, or ask a player who knows the language "
                                 "to correct it.".format(", ".join(names) or "nothing new"))
                elif kind == "error":
                    self.status.configure(text="It stopped: {}".format(v))
                elif kind == "done":
                    self.busy = False
                    self.refresh()
        except Exception:
            pass
        if self.win.winfo_exists():
            self.win.after(100, self.poll)

    def close(self):
        if self.busy and not messagebox.askyesno("Translate", "It is still working. Close anyway?", parent=self.win):
            return
        self.win.destroy()


# ---- moving a mod made without the kit onto it (tools/scmk_convert.py) ------------------------------------
def converter():
    """The convert tool (bundled in the .exe, in tools/ next to the app otherwise), or None."""
    if core.TOOLS_DIR not in sys.path:
        sys.path.insert(0, core.TOOLS_DIR)
    try:
        import scmk_convert
        return scmk_convert
    except Exception:
        return None


class ConvertWindow(object):
    """Makes a copy of a mod written without SC Mod Kit that runs on the kit, and shows the converter's report.
    The mod itself is never changed."""

    def __init__(self, app):
        self.app, self.cv = app, converter()
        self.done = None
        self.id_for = None                        # the folder the id was filled in for
        win = self.win = tk.Toplevel(app.root)
        win.title("Convert a mod to SC Mod Kit")
        win.configure(background=THEME["bg"])
        win.transient(app.root)
        dark_title_bar(win, THEME.get("name") == "dark")
        win.geometry("820x640")
        win.minsize(700, 500)
        frm = ttk.Frame(win, padding=14)
        frm.pack(fill="both", expand=True)
        frm.columnconfigure(1, weight=1)
        frm.rowconfigure(6, weight=1)
        ttk.Label(frm, wraplength=780, justify="left", text=(
            "For a mod made with code but without SC Mod Kit. It makes a copy that runs on the kit: game functions "
            "the mod patches become kit hooks (they get along with other mods, and an error switches off only that "
            "part), and the numbers and switches at the top of its code become settings on its options page. The "
            "mod itself is never changed. Preview shows what it would do; the report also lists what is left to "
            "do by hand.")).grid(row=0, column=0, columnspan=3, sticky="w", pady=(0, 10))
        self.src = tk.StringVar()
        self.mod_id = tk.StringVar()
        self.out = tk.StringVar()
        rows = (("The mod's folder", self.src, self.choose_src),
                ("Id for the kit", self.mod_id, None),
                ("Put the copy in", self.out, self.choose_out))
        for r, (label, var, cmd) in enumerate(rows, start=1):
            ttk.Label(frm, text=label).grid(row=r, column=0, sticky="w", pady=3)
            ttk.Entry(frm, textvariable=var).grid(row=r, column=1, sticky="we", pady=3, padx=(10, 0))
            if cmd:
                ttk.Button(frm, text="Choose...", command=cmd).grid(row=r, column=2, sticky="w", pady=3, padx=(6, 0))
        ttk.Label(frm, text="(the id: empty takes the mod's name without spaces; the copy: empty puts it next to "
                            "the mod, in <folder>_kit)", style="Muted.TLabel").grid(
            row=4, column=1, columnspan=2, sticky="w", padx=(10, 0))
        btns = ttk.Frame(frm)
        btns.grid(row=5, column=0, columnspan=3, sticky="w", pady=(10, 6))
        self.preview_btn = ttk.Button(btns, text="Preview", command=lambda: self.go(write=False))
        self.preview_btn.pack(side="left")
        self.go_btn = ttk.Button(btns, text="Convert", command=lambda: self.go(write=True))
        self.go_btn.pack(side="left", padx=6)
        self.open_btn = ttk.Button(btns, text="Open the copy", command=self.open_copy)
        self.open_btn.pack(side="left")
        self.open_btn.state(["disabled"])
        box = ttk.Frame(frm)
        box.grid(row=6, column=0, columnspan=3, sticky="nsew")
        box.columnconfigure(0, weight=1)
        box.rowconfigure(0, weight=1)
        self.report = tk.Text(box, wrap="word", font=("Consolas", 10), padx=8, pady=6)
        theme_text(self.report, mono=True)
        self.report.grid(row=0, column=0, sticky="nsew")
        scroll = ttk.Scrollbar(box, orient="vertical", command=self.report.yview)
        scroll.grid(row=0, column=1, sticky="ns")
        self.report.configure(yscrollcommand=scroll.set)
        bar = ttk.Frame(frm)
        bar.grid(row=7, column=0, columnspan=3, sticky="e", pady=(10, 0))
        ttk.Button(bar, text="Close", command=win.destroy).pack(side="right")
        if self.cv is None:
            for w in (self.preview_btn, self.go_btn):
                w.state(["disabled"])
            self.show("The convert tool is missing (tools/scmk_convert.py).")
        else:
            self.show("Choose the mod's folder (the one with mod.json and its .rpy files), then Preview.")
        win.bind("<Escape>", lambda e: win.destroy())

    def show(self, text):
        self.report.configure(state="normal")
        self.report.delete("1.0", "end")
        self.report.insert("end", text)
        self.report.configure(state="disabled")

    def choose_src(self):
        d = filedialog.askdirectory(title="The mod's folder (the one with mod.json)", parent=self.win)
        if d:
            self.src.set(os.path.normpath(d))
            self.out.set("")
            self.mod_id.set("")

    def choose_out(self):
        d = filedialog.askdirectory(title="Where to put the converted copy (a new folder is made in it)", parent=self.win)
        if d:
            name = os.path.basename(self.src.get().rstrip("\\/")) or "mod"
            self.out.set(os.path.join(os.path.normpath(d), name + "_kit"))

    def go(self, write):
        src = self.src.get().strip()
        if not src or not os.path.isdir(src):
            self.show("Choose the mod's folder first.")
            return
        if self.id_for is not None and self.id_for != src:
            self.mod_id.set("")                   # filled in for another mod
            self.id_for = None
        try:
            c, dst = self.cv.convert(src, out=self.out.get().strip() or None, mod_id=self.mod_id.get().strip() or None,
                                     write=write)
        except ValueError as e:
            self.show("Not converted: {}".format(e))
            return
        except Exception as e:                    # a mod the converter didn't expect: say so, keep the app running
            self.show("The converter stopped on this mod: {}: {}".format(type(e).__name__, e))
            return
        if not self.mod_id.get().strip():
            self.mod_id.set(c.mod_id)
            self.id_for = src
        if not write:
            self.show("PREVIEW: nothing written yet. Convert makes the copy.\n\n" + c.report())
            return
        self.done = dst
        self.open_btn.state(["!disabled"])
        self.show("Made the copy: {}\nThe report is next to it: {}\n\n{}".format(
            dst, os.path.join(os.path.dirname(dst), "CONVERT_REPORT.txt"), c.report()))
        self.app.say("Converted {}: {} hook(s), {} setting(s), {} thing(s) to do by hand. The copy is in {}. Put it "
                     "in the game's mods folder instead of the old one, with SC Mod Kit, and test it.".format(
                         c.mod_id, len(c.converted), len(c.settings), len(c.manual), dst))

    def open_copy(self):
        if self.done and os.path.isdir(self.done):
            os.startfile(self.done)


def text_or_none(v):
    return v if v not in ("", None) else None


class App(object):
    def __init__(self, root):
        self.root = root
        self.mod = None
        self.settings = core.load_settings()
        self.index = None
        apply_theme(root, self.settings.get("theme", "dark"))
        root.title("SC Mod Maker")
        root.geometry("1100x720")
        root.minsize(900, 600)
        self.build()
        last = self.settings.get("last_mod")
        if last and os.path.isdir(last):
            self.open_mod(last)
        else:
            self.say("Make a new mod, or open one. Everything is saved in the mod's scmk.json.")

    # ---- layout ------------------------------------------------------------------------
    def build(self):
        top = ttk.Frame(self.root, padding=(10, 8))
        top.pack(fill="x")
        for text, cmd in (("New mod...", self.new_mod), ("Open mod...", self.ask_open), ("Save", self.save),
                          ("Check", self.check), ("Try it in the game", self.try_in_game),
                          ("Translate...", self.translate), ("Make the zip", self.make_zip),
                          ("Convert a mod...", self.convert)):
            ttk.Button(top, text=text, command=cmd).pack(side="left", padx=(0, 6))
        self.theme_btn = ttk.Button(top, command=self.switch_theme)
        self.theme_btn.pack(side="right")
        self.where = ttk.Label(top, text="no mod open", style="Muted.TLabel")
        self.where.pack(side="left", padx=10)

        body = ttk.Frame(self.root, padding=(10, 0))
        body.pack(fill="both", expand=True)
        info = ttk.LabelFrame(body, text="The mod", padding=10)
        info.pack(side="left", fill="y", padx=(0, 10))
        self.info_vars = {}
        for row, (key, label) in enumerate((("name", "Name"), ("version", "Version"), ("author", "Author"),
                                            ("game", "Made for game"), ("title", "Page title"))):
            ttk.Label(info, text=label).grid(row=row, column=0, sticky="w", pady=3)
            v = tk.StringVar()
            ttk.Entry(info, textvariable=v, width=26).grid(row=row, column=1, pady=3)
            v.trace_add("write", lambda *a, k=key: self.info_changed(k))
            self.info_vars[key] = v
        ttk.Label(info, text="\"Made for game\": >=0.15 means\n0.15 and later. ==0.15 only 0.15.",
                  style="Muted.TLabel").grid(row=6, column=0, columnspan=2, sticky="w", pady=(4, 10))
        ttk.Button(info, text="Open the mod folder", command=self.open_folder).grid(row=7, column=0, columnspan=2, sticky="we")
        ttk.Button(info, text="Edit README.txt", command=lambda: self.open_file("README.txt")).grid(row=8, column=0, columnspan=2, sticky="we", pady=4)
        ttk.Button(info, text="Load a game index...", command=self.load_index).grid(row=9, column=0, columnspan=2, sticky="we")
        self.index_label = ttk.Label(info, text="(for the names of numbers\nand statuses: see the guide)", style="Muted.TLabel")
        self.index_label.grid(row=10, column=0, columnspan=2, sticky="w")

        self.tabs = ttk.Notebook(body)
        self.tabs.pack(side="left", fill="both", expand=True)
        self.lists = {}
        self.make_list_tab("settings", "Settings", ("kind", "name", "label", "default"),
                           [("+ Switch", lambda: self.add_setting("toggle")), ("+ Slider", lambda: self.add_setting("slider")),
                            ("+ Choice", lambda: self.add_setting("choice")), ("+ Heading", lambda: self.add_setting("section")),
                            ("+ Note", lambda: self.add_setting("note"))],
                           "Switches and sliders on the mod's page in the game (Modifications > your mod > Options).")
        self.make_list_tab("rules", "Rules", ("rule",), [("+ Rule", self.add_rule)],
                           "When something happens in the game, change the heroine's numbers. A setting's value is written $name.")
        self.make_list_tab("statuses", "Statuses", ("status",), [("+ Status", self.add_status)],
                           "Icons in her row that last some turns and can change her numbers each turn. Skills and rules give them.")
        self.make_list_tab("skills", "Skills", ("skill",), [("+ Skill", self.add_skill)],
                           "Skills in her Willpower or Attack menu in battle: what they cost and what they do. "
                           "Guide: docs/nocode/SKILLS_AND_STATUSES.md")
        self.make_list_tab("numbers", "Numbers", ("name", "value"), [("+ Number", self.add_number)],
                           "New values for the game's numbers. They are set when the game starts: changes need a restart.")
        self.make_list_tab("texts", "Texts", ("key", "text"), [("+ Text", self.add_text)],
                           "Change the game's own texts. Find a text's key with the in-game text finder (Make mods tab).")
        self.lang = tk.StringVar(value="en")
        bar = self.lists["texts"]["bar"]
        ttk.Label(bar, text="Language").pack(side="left", padx=(16, 4))
        cb = ttk.Combobox(bar, textvariable=self.lang, values=core.LANGS, width=8, state="readonly")
        cb.pack(side="left")
        cb.bind("<<ComboboxSelected>>", lambda e: self.refresh())

        pics = ttk.Frame(self.tabs, padding=10)
        self.tabs.add(pics, text="Pictures")
        self.pics_on = tk.BooleanVar()
        ttk.Checkbutton(pics, text="This mod replaces some of the game's pictures", variable=self.pics_on,
                        command=self.pictures_changed).pack(anchor="w")
        row = ttk.Frame(pics)
        row.pack(anchor="w", pady=6)
        ttk.Label(row, text="Switched on and off by").pack(side="left")
        self.pics_switch = tk.StringVar()
        self.pics_switch_cb = ttk.Combobox(row, textvariable=self.pics_switch, width=28)
        self.pics_switch_cb.pack(side="left", padx=6)
        self.pics_switch_cb.bind("<<ComboboxSelected>>", lambda e: self.pictures_changed())
        ttk.Label(row, text="(a switch from Settings; empty: always on)", style="Muted.TLabel").pack(side="left")
        ttk.Button(pics, text="Open the pictures folder", command=self.open_pictures).pack(anchor="w")
        self.pics_info = ttk.Label(pics, justify="left")
        self.pics_info.pack(anchor="w", pady=8)
        ttk.Label(pics, text="Links and edits: a picture of yours in place of one of the game's, or the game's own picture "
                             "changed while it loads. Only names and settings are saved, never the game's art.",
                  style="Muted.TLabel", wraplength=740, justify="left").pack(anchor="w")
        self.pics_tree = ttk.Treeview(pics, columns=("kind", "game", "what"), show="headings", selectmode="browse", height=6)
        for c, w in (("kind", 70), ("game", 330), ("what", 330)):
            self.pics_tree.heading(c, text={"kind": "Kind", "game": "The game's picture", "what": "Yours"}[c])
            self.pics_tree.column(c, width=w, stretch=True)
        self.pics_tree.pack(fill="both", expand=True, pady=6)
        self.pics_tree.bind("<Double-1>", lambda e: self.edit_pic())
        bar = ttk.Frame(pics)
        bar.pack(fill="x")
        for text, cmd in (("+ Link", self.add_link), ("+ Edit", self.add_edit)):
            ttk.Button(bar, text=text, command=cmd, width=len(text) + 1).pack(side="left", padx=(0, 6))
        for text, cmd in (("Delete", self.delete_pic), ("Edit", self.edit_pic)):
            ttk.Button(bar, text=text, command=cmd, width=len(text) + 2).pack(side="right", padx=(6, 0))

        raw = ttk.Frame(self.tabs, padding=10)
        self.tabs.add(raw, text="scmk.json")
        ttk.Label(raw, text="The file as it will be saved. You can also edit it here and press Use this text.",
                  style="Muted.TLabel").pack(anchor="w")
        self.raw = tk.Text(raw, wrap="none", font=("Consolas", 10), undo=True)
        theme_text(self.raw, mono=True)
        self.raw.pack(fill="both", expand=True, pady=6)
        ttk.Button(raw, text="Use this text", command=self.use_raw).pack(anchor="e")
        self.tabs.bind("<<NotebookTabChanged>>", lambda e: self.refresh_raw())

        self.msg = tk.Text(self.root, height=6, wrap="word", font=("Segoe UI", 10), padx=8, pady=6)
        theme_text(self.msg)
        self.theme_btn.configure(text=self.theme_label())
        self.msg.pack(fill="x", padx=10, pady=10)

    def make_list_tab(self, key, title, cols, buttons, help_text):
        frm = ttk.Frame(self.tabs, padding=10)
        self.tabs.add(frm, text=title)
        ttk.Label(frm, text=help_text, style="Muted.TLabel").pack(anchor="w")
        tree = ttk.Treeview(frm, columns=cols, show="headings", selectmode="browse")
        for c in cols:
            tree.heading(c, text=c.capitalize())
            tree.column(c, width=120 if c in ("kind", "value", "default") else 260, stretch=True)
        tree.pack(fill="both", expand=True, pady=6)
        tree.bind("<Double-1>", lambda e, k=key: self.edit_item(k))
        bar = ttk.Frame(frm)
        bar.pack(fill="x")
        for text, cmd in buttons:
            ttk.Button(bar, text=text, command=cmd, width=len(text) + 1).pack(side="left", padx=(0, 6))
        for text, cmd in (("Edit", lambda k=key: self.edit_item(k)), ("Delete", lambda k=key: self.delete_item(k)),
                          ("▲", lambda k=key: self.move_item(k, -1)), ("▼", lambda k=key: self.move_item(k, 1))):
            ttk.Button(bar, text=text, command=cmd, width=3 if len(text) == 1 else len(text) + 2).pack(side="right", padx=(6, 0))
        self.lists[key] = {"tree": tree, "bar": bar}

    # ---- messages ----------------------------------------------------------------------
    def say(self, text, bad=False):
        self.msg.configure(state="normal")
        self.msg.delete("1.0", "end")
        self.msg.insert("end", text)
        self.msg.configure(foreground=THEME["bad"] if bad else THEME["fg"], state="disabled")
        self.msg_bad = bad

    def need_mod(self):
        if self.mod is None:
            self.say("Open a mod first, or make a new one.", bad=True)
            return False
        return True

    # ---- dark and light --------------------------------------------------------------------
    def theme_label(self):
        return "Light mode" if THEME.get("name") == "dark" else "Dark mode"

    def switch_theme(self):
        name = "light" if THEME.get("name") == "dark" else "dark"
        apply_theme(self.root, name)
        theme_text(self.msg)
        theme_text(self.raw, mono=True)
        self.msg.configure(foreground=THEME["bad"] if getattr(self, "msg_bad", False) else THEME["fg"])
        self.theme_btn.configure(text=self.theme_label())
        self.settings["theme"] = name
        core.save_settings(self.settings)

    # ---- open / new ----------------------------------------------------------------------
    def ask_open(self):
        d = filedialog.askdirectory(title="The mod's folder (the one with mod.json)")
        if d:
            self.open_mod(d)

    def open_mod(self, folder):
        try:
            self.mod = core.Mod(folder)
        except Exception as e:
            self.say("This folder can't be opened as a mod: {}".format(e), bad=True)
            return
        self.settings["last_mod"] = self.mod.folder
        core.save_settings(self.settings)
        self.where.configure(text=self.mod.folder)
        self.loading = True
        for k in ("name", "version", "author"):
            self.info_vars[k].set(self.mod.info.get(k, ""))
        self.info_vars["game"].set(self.mod.data.get("game", ""))
        t = self.mod.data.get("title", "")
        self.info_vars["title"].set(t if isinstance(t, str) else t.get("en", ""))
        self.loading = False
        self.refresh()
        errors = self.mod.check()
        self.say("Opened {}. {}".format(self.mod.id, "No mistakes." if not errors else "Mistakes:\n" + "\n".join(errors)),
                 bad=bool(errors))

    def new_mod(self):
        f = ask_form(self.root, "New mod", [
            ("kind", "Kind", "combo", [k[1] for k in KINDS]),
            ("id", "Id (letters, no spaces, becomes the folder)", "text", None),
            ("name", "Name players see (empty: from the id)", "text", None),
            ("author", "Your name", "text", None)], {"kind": KINDS[0][1], "author": self.settings.get("author", "")})
        if not f:
            return
        template = next((k for k, label in KINDS if label == f["kind"]), KINDS[0][0])
        out = filedialog.askdirectory(title="Where to make the mod's folder")
        if not out:
            return
        try:
            dst = core.new_mod(template, f["id"], f["name"], f["author"], out)
        except ValueError as e:
            self.say(str(e), bad=True)
            return
        self.settings["author"] = f["author"]
        self.open_mod(dst)
        self.say("Made {}. Fill in its parts, press Save, then Try it in the game.".format(dst))

    # ---- showing the mod ----------------------------------------------------------------
    def refresh(self):
        if self.mod is None:
            return
        m = self.mod
        t = self.lists["settings"]["tree"]
        t.delete(*t.get_children())
        for s in m.settings():
            kind = next((k for k in ("toggle", "slider", "choice", "section", "note") if k in s), "?")
            name = s.get(kind, "") if kind in ("toggle", "slider", "choice") else ""
            label = s.get("label", s.get(kind, "")) if kind in ("toggle", "slider", "choice") else s.get(kind, "")
            label = label if isinstance(label, str) else label.get("en", "")
            t.insert("", "end", values=({"toggle": "switch", "section": "heading"}.get(kind, kind), name, label, s.get("default", "")))
        t = self.lists["rules"]["tree"]
        t.delete(*t.get_children())
        for r in m.rules():
            t.insert("", "end", values=(core.rule_words(r),))
        for part, words in (("statuses", lambda e: core.status_words(e)),
                            ("skills", lambda e: core.skill_words(e, [x for x in m.statuses() if isinstance(x, dict)]))):
            t = self.lists[part]["tree"]
            t.delete(*t.get_children())
            for e in getattr(m, part)():
                t.insert("", "end", values=(words(e) if isinstance(e, dict) else str(e),))
        t = self.lists["numbers"]["tree"]
        t.delete(*t.get_children())
        for k, v in m.numbers().items():
            if k != "switch":
                t.insert("", "end", values=(k, v))
        t = self.lists["texts"]["tree"]
        t.delete(*t.get_children())
        for k, v in m.texts(self.lang.get()).items():
            t.insert("", "end", values=(k, v))
        pics = m.data.get("pictures")
        self.pics_on.set(bool(pics))
        self.pics_switch.set(pics.get("switch", "") if isinstance(pics, dict) else "")
        self.pics_switch_cb.configure(values=[""] + m.toggles())
        root, files = m.picture_files()
        self.pics_info.configure(text="Pictures go in: {}\nat the same path as the game's picture they replace.\n\n{} picture(s) there now{}".format(
            root, len(files), (":\n" + "\n".join(files[:8]) + ("\n..." if len(files) > 8 else "")) if files else "."))
        self.pics_tree.delete(*self.pics_tree.get_children())
        pd = pics if isinstance(pics, dict) else {}
        for game, mine in pd.get("link", {}).items():
            self.pics_tree.insert("", "end", values=("link", game, mine))
        for game, edits in pd.get("edit", {}).items():
            self.pics_tree.insert("", "end", values=("edit", game, ", ".join("{} {}".format(k, v) for k, v in edits.items())))
        self.refresh_raw()

    def refresh_raw(self):
        if self.mod is None:
            return
        self.raw.delete("1.0", "end")
        self.raw.insert("end", self.mod.json_text())

    def info_changed(self, key):
        if getattr(self, "loading", False) or self.mod is None:
            return
        v = self.info_vars[key].get()
        if key in ("name", "version", "author"):
            self.mod.info[key] = v
        elif key == "game":
            self.mod.data["game"] = v
        elif key == "title":
            t = self.mod.data.get("title")
            if isinstance(t, dict):
                t["en"] = v
            else:
                self.mod.data["title"] = v

    # ---- settings ----------------------------------------------------------------------
    def setting_form(self, kind, s=None):
        s = s or {}
        toggles = [""] + self.mod.toggles() + ["!" + t for t in self.mod.toggles()]
        label = s.get("label", s.get(kind, "")) if kind in ("toggle", "slider", "choice") else s.get(kind, "")
        label = label if isinstance(label, str) else label.get("en", "")
        vals = {"name": s.get(kind, "") if kind in ("toggle", "slider", "choice") else "", "label": label,
                "tip": s.get("tip", "") if isinstance(s.get("tip", ""), str) else s["tip"].get("en", ""),
                "show_if": s.get("show_if", ""), "default": s.get("default", ""), "min": s.get("min", 0),
                "max": s.get("max", 100), "step": s.get("step", 1), "format": s.get("format", ""),
                "at_once": s.get("at_once", True),
                "options": "; ".join("{}={}".format(o[0], o[1] if isinstance(o[1], str) else o[1].get("en", "")) for o in s.get("options", []))}
        prefix = self.mod.id.lower() + "_"
        name_help = "Name (like {}power)".format(prefix)
        if kind == "toggle":
            vals["default"] = s.get("default", True)
            fields = [("name", name_help, "text", None), ("label", "Text", "text", None), ("default", "On at first", "check", None),
                      ("tip", "Tip (one line)", "text", None), ("show_if", "Shown while", "combo", toggles),
                      ("at_once", "Applies at once (else after a restart)", "check", None)]
        elif kind == "slider":
            fields = [("name", name_help, "text", None), ("label", "Text", "text", None), ("min", "Lowest", "num", None),
                      ("max", "Highest", "num", None), ("step", "Step", "num", None), ("default", "At first", "num", None),
                      ("format", "Shown as (like {}%)", "text", None), ("tip", "Tip (one line)", "text", None),
                      ("show_if", "Shown while", "combo", toggles), ("at_once", "Applies at once", "check", None)]
        elif kind == "choice":
            fields = [("name", name_help, "text", None), ("label", "Text", "text", None),
                      ("options", "Options: value=Text; value=Text", "text", None), ("default", "At first (a value)", "text", None),
                      ("tip", "Tip (one line)", "text", None), ("show_if", "Shown while", "combo", toggles),
                      ("at_once", "Applies at once", "check", None)]
        else:
            fields = [("label", "Text", "text", None), ("show_if", "Shown while", "combo", toggles)]
        f = ask_form(self.root, {"toggle": "Switch", "section": "Heading"}.get(kind, kind.capitalize()), fields, vals)
        if not f:
            return None
        out = {}
        if kind in ("toggle", "slider", "choice"):
            out[kind] = f["name"]
            out["label"] = f["label"]
        else:
            out[kind] = f["label"]
        if kind == "toggle":
            out["default"] = f["default"]
        if kind == "slider":
            for k in ("min", "max", "step", "default"):
                if f.get(k) != "":
                    out[k] = f[k]
            if f.get("format"):
                out["format"] = f["format"]
        if kind == "choice":
            out["options"] = [[p.split("=", 1)[0].strip(), p.split("=", 1)[1].strip()] for p in f["options"].split(";") if "=" in p]
            if f.get("default"):
                out["default"] = f["default"]
        if f.get("tip"):
            out["tip"] = f["tip"]
        if f.get("show_if"):
            out["show_if"] = f["show_if"]
        if kind in ("toggle", "slider", "choice") and not f.get("at_once", True):
            out["at_once"] = False
        # a text in several languages keeps them while its English stays the same (a new English: translate again)
        keep = lambda old, new: old if isinstance(old, dict) and old.get("en") == new else new
        text_key = "label" if kind in ("toggle", "slider", "choice") else kind
        old_text = s.get("label", s.get(kind)) if kind in ("toggle", "slider", "choice") else s.get(kind)
        out[text_key] = keep(old_text, out[text_key])
        if "tip" in out:
            out["tip"] = keep(s.get("tip"), out["tip"])
        old_opts = dict((o[0], o[1]) for o in s.get("options", []) if isinstance(o, list) and len(o) > 1)
        for o in out.get("options", []):
            o[1] = keep(old_opts.get(o[0]), o[1])
        return out

    def add_setting(self, kind):
        if not self.need_mod():
            return
        s = self.setting_form(kind)
        if s:
            self.mod.settings().append(s)
            self.changed()

    # ---- rules ---------------------------------------------------------------------------
    def rule_form(self, r=None):
        r = r or {}
        ev = core.checker()["events"]
        conds = r.get("if", "")
        conds = conds[0] if isinstance(conds, list) and conds else conds
        changes = [(op, t, v) for op in core.OPS for t, v in r.get(op, {}).items()]
        changes += [("", "", "")] * (3 - len(changes))
        vals = {"on": r.get("on", "orgasm"), "if": conds or "", "chance": r.get("chance", ""), "status": r.get("status", ""),
                "won": {True: "won", False: "lost"}.get(r.get("won"), "either"),
                "give": ", ".join(r["give_status"]) if isinstance(r.get("give_status"), list) else r.get("give_status", ""),
                "notify": r.get("notify", "") if isinstance(r.get("notify", ""), str) else r["notify"].get("en", "")}
        targets = core.TARGETS
        values = [""] + ["$" + n for n in self.mod.setting_names()]
        fields = [("on", "When", "combo", ev), ("if", "Only while (a switch)", "combo", [""] + self.mod.toggles() + ["!" + t for t in self.mod.toggles()]),
                  ("chance", "Chance in % (empty: always)", "num", None),
                  ("status", "Status key (for status_gained)", "text", None),
                  ("won", "Battle result (for battle_end)", "combo", ["either", "won", "lost"])]
        for i, (op, t, v) in enumerate(changes[:3], 1):
            vals["op%d" % i], vals["t%d" % i], vals["v%d" % i] = op, t, v
            fields += [("op%d" % i, "Change %d: how" % i, "combo", [""] + core.OPS),
                       ("t%d" % i, "Change %d: what" % i, "combo", targets),
                       ("v%d" % i, "Change %d: by / to (number or $setting)" % i, "combo", values)]
        fields += [("give", "Give status (keys, comma between)", "text", None), ("notify", "Notice to show", "text", None)]
        f = ask_form(self.root, "Rule", fields, vals)
        if not f:
            return None
        out = {"on": f["on"]}
        if f.get("if"):
            out["if"] = f["if"]
        if f.get("chance") not in ("", None):
            out["chance"] = f["chance"]
        if f.get("status"):
            out["status"] = f["status"]
        if f.get("won") in ("won", "lost"):
            out["won"] = f["won"] == "won"
        for i in (1, 2, 3):
            op, t, v = f.get("op%d" % i), f.get("t%d" % i), f.get("v%d" % i)
            if op and t and v != "":
                if not v.startswith("$"):
                    try:
                        v = float(v)
                        v = int(v) if v.is_integer() else v
                    except ValueError:
                        pass
                out.setdefault(op, {})[t] = v
        if f.get("give"):
            g = [x.strip() for x in f["give"].split(",") if x.strip()]
            out["give_status"] = g[0] if len(g) == 1 else g
        if f.get("notify"):
            out["notify"] = f["notify"]
        return out

    def add_rule(self):
        if not self.need_mod():
            return
        r = self.rule_form()
        if r:
            self.mod.rules().append(r)
            self.changed()

    # ---- statuses and skills ----------------------------------------------------------
    def pick_picture(self, win):
        """A picture of the modder's, copied into assets/<id>/; its name there, or None."""
        path = filedialog.askopenfilename(parent=win, title="A picture you made",
                                          filetypes=[("Pictures", "*.png *.webp *.jpg *.jpeg"), ("All files", "*.*")])
        if not path:
            return None
        try:
            return core.take_picture(self.mod, path)
        except (ValueError, OSError) as e:
            messagebox.showerror("Picture", str(e), parent=win)
            return None

    def key_taken(self, part, key, index=None):
        others = [e.get("key") for i, e in enumerate(getattr(self.mod, part)()) if isinstance(e, dict) and i != index]
        if key in others:
            self.say("This mod already has {} \"{}\". Give it another name or key.".format(
                {"statuses": "a status", "skills": "a skill"}[part], key), bad=True)
            return True
        return False

    def status_form(self, st=None, index=None):
        her, enemy, icons = core.form_lists()
        vals = core.status_form_values(st) if st else {"icon": "debuff", "turns": 3, "battle_only": True}
        changes = (core.OPS, core.TARGETS)
        f = ask_form(self.root, "Status", [
            ("key", "Key (empty: from the name)", "text", None),
            ("name", "Name (shown when the player points at it)", "text", None),
            ("text", "What it does, in words", "text", None),
            ("icon", "Icon: one of the game's, or yours (50 x 50)", "pic", (icons, self.pick_picture)),
            ("turns", "Turns", "int", None),
            ("infinite", "Until something takes it off", "check", None),
            ("battle_only", "Comes off when the battle ends", "check", None),
            ("1", "Every turn: how, what, by", "change", changes),
            ("2", "Every turn: how, what, by", "change", changes),
            ("stats", "The game's stats while on (name=value; ...)", "text", None),
            ("group", "Group (a new one replaces the old)", "text", None),
            ("short", "Letters on the icon", "text", None)], vals)
        if not f:
            return None
        others = [e.get("key") for i, e in enumerate(self.mod.statuses()) if isinstance(e, dict) and i != index]
        new = core.status_from_form(f, self.mod.id, old=st, taken=others)
        return None if self.key_taken("statuses", new["key"], index) else new

    def skill_form(self, sk=None, index=None):
        her, enemy, icons = core.form_lists()
        vals = core.skill_form_values(sk) if sk else dict(core.SKILL_FORM_DEFAULTS)
        changes = (core.OPS, enemy + core.TARGETS)
        statuses = [""] + [e["key"] for e in self.mod.statuses() if isinstance(e, dict) and "key" in e]
        f = ask_form(self.root, "Skill", [
            ("key", "Key (empty: from the name)", "text", None),
            ("name", "Name in the menu", "text", None),
            ("text", "What it does, in words", "text", None),
            ("menu", "Menu (willpower, or stamina: the Attack menu)", "combo", ["willpower", "stamina"]),
            ("cost", "Cost", "num", None),
            ("cost_type", "Paid with", "combo", ["willpower", "stamina", "energy", "momentum"]),
            ("target", "Target (empty: from the changes; enemy needs one to face)", "combo", ["", "enemy", "none"]),
            ("1", "Change 1: how, what, by", "change", changes),
            ("2", "Change 2: how, what, by", "change", changes),
            ("3", "Change 3: how, what, by", "change", changes),
            ("give", "Gives her a status", "combo", statuses),
            ("not_while", "Greyed out while she has", "combo", statuses),
            ("cutin", "Cut-in picture (1920 x 1080, see-through around it)", "pic", ([], self.pick_picture)),
            ("icon", "Small icon in the menu", "pic", ([], self.pick_picture)),
            ("message", "Line in the battle chat after it works", "text", None)], vals)
        if not f:
            return None
        others = [e.get("key") for i, e in enumerate(self.mod.skills()) if isinstance(e, dict) and i != index]
        new = core.skill_from_form(f, self.mod.id, old=sk, taken=others)
        return None if self.key_taken("skills", new["key"], index) else new

    def add_status(self):
        if not self.need_mod():
            return
        st = self.status_form()
        if st:
            self.mod.statuses().append(st)
            self.changed()

    def add_skill(self):
        if not self.need_mod():
            return
        sk = self.skill_form()
        if sk:
            self.mod.skills().append(sk)
            self.changed()

    # ---- numbers and texts -------------------------------------------------------------
    def add_number(self, name="", value=""):
        if not self.need_mod():
            return
        names = sorted(self.index["numbers"]) if self.index else []
        f = ask_form(self.root, "Number", [("name", "Name (CAPITALS)", "combo", names), ("value", "New value", "text", None),
                                           ("switch", "Only while (a switch, needs a restart)", "combo", [""] + self.mod.toggles())],
                     {"name": name, "value": value, "switch": self.mod.numbers().get("switch", "")})
        if not f:
            return
        v = f["value"]
        try:
            v = float(v)
            v = int(v) if v.is_integer() else v
        except ValueError:
            v = {"true": True, "false": False}.get(v.lower(), v)
        nums = self.mod.numbers()
        if name and name != f["name"]:
            nums.pop(name, None)
        nums[f["name"]] = v
        if f.get("switch"):
            nums["switch"] = f["switch"]
        else:
            nums.pop("switch", None)
        if self.index and f["name"] in self.index["numbers"]:
            self.say("{}: the game's value is {!r}.".format(f["name"], self.index["numbers"][f["name"]]))
        self.changed()

    def add_text(self, key="", text=""):
        if not self.need_mod():
            return
        f = ask_form(self.root, "Text ({})".format(self.lang.get()), [("key", "Key (from the text finder)", "text", None),
                                                                      ("text", "New text", "text", None)], {"key": key, "text": text})
        if not f or not f["key"]:
            return
        texts = self.mod.texts(self.lang.get())
        if key and key != f["key"]:
            texts.pop(key, None)
        texts[f["key"]] = f["text"]
        self.changed()

    # ---- list buttons -------------------------------------------------------------------
    def selected(self, key):
        tree = self.lists[key]["tree"]
        sel = tree.selection()
        return tree.index(sel[0]) if sel else None

    def edit_item(self, key):
        i = self.selected(key)
        if i is None or self.mod is None:
            return
        if key == "settings":
            s = self.mod.settings()[i]
            kind = next(k for k in ("toggle", "slider", "choice", "section", "note") if k in s)
            new = self.setting_form(kind, s)
            if new:
                self.mod.settings()[i] = new
        elif key == "rules":
            new = self.rule_form(self.mod.rules()[i])
            if new:
                self.mod.rules()[i] = new
        elif key in ("statuses", "skills"):
            items = getattr(self.mod, key)()
            if not isinstance(items[i], dict):
                return self.say("This one isn't { ... }: change it on the scmk.json tab.", bad=True)
            new = (self.status_form if key == "statuses" else self.skill_form)(items[i], i)
            if not new:
                return
            items[i] = new
        elif key == "numbers":
            name = [k for k in self.mod.numbers() if k != "switch"][i]
            return self.add_number(name, str(self.mod.numbers()[name]))
        elif key == "texts":
            k = list(self.mod.texts(self.lang.get()))[i]
            return self.add_text(k, self.mod.texts(self.lang.get())[k])
        self.changed()

    def delete_item(self, key):
        i = self.selected(key)
        if i is None or self.mod is None:
            return
        if key == "settings":
            del self.mod.settings()[i]
        elif key in ("rules", "statuses", "skills"):
            del getattr(self.mod, key)()[i]
        elif key == "numbers":
            del self.mod.numbers()[[k for k in self.mod.numbers() if k != "switch"][i]]
        elif key == "texts":
            del self.mod.texts(self.lang.get())[list(self.mod.texts(self.lang.get()))[i]]
        self.changed()

    def move_item(self, key, d):
        i = self.selected(key)
        if i is None or self.mod is None or key not in ("settings", "rules", "statuses", "skills"):
            return
        items = getattr(self.mod, key)()
        j = i + d
        if 0 <= j < len(items):
            items[i], items[j] = items[j], items[i]
            self.changed()
            tree = self.lists[key]["tree"]
            tree.selection_set(tree.get_children()[j])

    # ---- pictures, raw text -------------------------------------------------------------
    def pictures_changed(self):
        if self.mod is None:
            return
        if self.pics_on.get():
            pd = self.pics_dict()
            sw = self.pics_switch.get()
            if sw:
                pd["switch"] = sw
            else:
                pd.pop("switch", None)
            self.mod.data["pictures"] = pd or True
        else:
            self.mod.data.pop("pictures", None)
        self.changed()

    def pics_dict(self):
        pd = self.mod.data.get("pictures")
        pd = dict(pd) if isinstance(pd, dict) else {}
        self.mod.data["pictures"] = pd
        return pd

    def add_link(self, game="", mine=""):
        if not self.need_mod():
            return
        names = sorted(self.index.get("pictures", [])) if self.index else []
        f = ask_form(self.root, "Link a picture of yours", [
            ("game", "The game's picture (like images/scenes/map/map_bg.png)", "combo", names),
            ("mine", "Yours, in assets/{}/ (any name)".format(self.mod.id), "text", None)], {"game": game, "mine": mine})
        if not f or not f["game"] or not f["mine"]:
            return
        pd = self.pics_dict()
        links = pd.setdefault("link", {})
        if game and game != f["game"]:
            links.pop(game, None)
        links[f["game"]] = f["mine"].replace("\\", "/").lstrip("/")
        self.pics_on.set(True)
        self.changed()
        self.say("Linked. Put your picture at {}\\assets\\{}\\{}, the same size as the game's.".format(
            self.mod.folder, self.mod.id, links[f["game"]].replace("/", "\\")))

    def add_edit(self, game="", edits=None):
        if not self.need_mod():
            return
        e = dict(edits or {})
        tints = ["", "#ffd9a8", "#a8c8ff", "#ff9a9a", "#a8ffa8", "#8a9cff", "#ffe27a", "#d6a8ff"]
        f = ask_form(self.root, "Edit one of the game's pictures", [
            ("game", "The game's picture (like images/scenes/map/map_bg.png)", "text", None),
            ("brightness", "Brightness, -1 to 1 (0: as it is)", "num", None),
            ("saturation", "Colour, 0 grey to 3 (1: as it is)", "num", None),
            ("contrast", "Contrast, 0 to 3 (1: as it is)", "num", None),
            ("tint", "Tint (a colour like #a8c8ff, empty: none)", "combo", tints),
            ("flip", "Flip", "combo", ["", "horizontal", "vertical", "both"]),
            ("crop", "Crop: x, y, width, height (empty: none)", "text", None),
            ("layer", "A picture of yours on top, in assets/{}/ (empty: none)".format(self.mod.id), "text", None),
            ("layer_opacity", "Its opacity, 0 to 1", "num", None),
            ("opacity", "Opacity of the whole picture, 0 to 1", "num", None)],
            {"game": game, "brightness": e.get("brightness", 0), "saturation": e.get("saturation", 1),
             "contrast": e.get("contrast", 1), "tint": e.get("tint", ""), "flip": e.get("flip", ""),
             "crop": ", ".join(str(n) for n in e.get("crop", [])), "layer": e.get("layer", ""),
             "layer_opacity": e.get("layer_opacity", 1), "opacity": e.get("opacity", 1)})
        if not f or not f["game"]:
            return
        out = {}
        for k, neutral in (("brightness", 0), ("saturation", 1), ("contrast", 1), ("layer_opacity", 1), ("opacity", 1)):
            if f.get(k) not in ("", None) and f[k] != neutral:
                out[k] = f[k]
        for k in ("tint", "flip", "layer"):
            if f.get(k):
                out[k] = f[k]
        if f.get("crop"):
            try:
                out["crop"] = [int(n) for n in f["crop"].replace(" ", "").split(",")]
            except ValueError:
                self.say("Crop is four whole numbers: x, y, width, height.", bad=True)
                return
        if "layer" not in out:
            out.pop("layer_opacity", None)
        pd = self.pics_dict()
        allx = pd.setdefault("edit", {})
        if game and game != f["game"]:
            allx.pop(game, None)
        if out:
            allx[f["game"]] = out
        else:
            allx.pop(f["game"], None)
        if not allx:
            pd.pop("edit")
        self.pics_on.set(True)
        self.changed()

    def selected_pic(self):
        sel = self.pics_tree.selection()
        return self.pics_tree.item(sel[0], "values") if sel else None

    def edit_pic(self):
        v = self.selected_pic()
        if not v or self.mod is None:
            return
        pd = self.pics_dict()
        if v[0] == "link":
            self.add_link(v[1], pd.get("link", {}).get(v[1], ""))
        else:
            self.add_edit(v[1], pd.get("edit", {}).get(v[1], {}))

    def delete_pic(self):
        v = self.selected_pic()
        if not v or self.mod is None:
            return
        pd = self.pics_dict()
        part = pd.get(v[0], {})
        part.pop(v[1], None)
        if not part:
            pd.pop(v[0], None)
        self.changed()

    def use_raw(self):
        if self.mod is None:
            return
        data, errors = core.check_text(self.raw.get("1.0", "end"))
        if data is None:
            self.say("The text can't be used:\n" + "\n".join(errors), bad=True)
            return
        self.mod.data = data
        self.refresh()
        self.say("Text used." + ("" if not errors else " Mistakes:\n" + "\n".join(errors)), bad=bool(errors))

    def changed(self):
        self.refresh()
        errors = self.mod.check()
        self.say("Not saved yet. " + ("No mistakes." if not errors else "Mistakes:\n" + "\n".join(errors)), bad=bool(errors))

    # ---- actions --------------------------------------------------------------------------
    def save(self):
        if not self.need_mod():
            return False
        errors = self.mod.check()
        self.mod.save()
        self.say("Saved in {}. {}".format(self.mod.folder, "No mistakes." if not errors else
                                         "It has mistakes, the game will keep it off until they are fixed:\n" + "\n".join(errors)),
                 bad=bool(errors))
        return not errors

    def check(self):
        if self.need_mod():
            errors = self.mod.check()
            self.say("No mistakes." if not errors else "Mistakes:\n" + "\n".join(errors), bad=bool(errors))

    def try_in_game(self):
        if not self.need_mod() or not self.save():
            return
        game = self.settings.get("game")
        if not game or not core.game_exe(game):
            game = filedialog.askdirectory(title="Your game folder (the one with the game's .exe)")
            if not game:
                return
        if not messagebox.askyesno("Try it in the game", "Copy {} into\n{}\\mods,\nswitch it on and start the game?".format(self.mod.id, game)):
            return
        try:
            said = core.install(self.mod.folder, game)
        except Exception as e:
            self.say(str(e), bad=True)
            return
        self.settings["game"] = game
        core.save_settings(self.settings)
        subprocess.Popen([core.game_exe(game)], cwd=game)
        self.say("Done: " + "; ".join(said or ["it was already there"]) + ".\nThe game starts. Your mod's page: Modifications > your mod > Options.")

    def translate(self):
        # saved first: the translation reads the files
        if self.need_mod() and self.save():
            TranslateWindow(self)

    def convert(self):
        # any mod folder, open or not: it is for mods made with code, without the kit
        ConvertWindow(self)

    def make_zip(self):
        if not self.need_mod() or not self.save():
            return
        out = filedialog.askdirectory(title="Where to put the zip")
        if not out:
            return
        try:
            path = core.release_zip(self.mod.folder, out)
        except ValueError as e:
            self.say(str(e), bad=True)
            return
        self.say("Made {}. Players unzip it into the game's mods folder. Credit the game's creator when you share it.".format(path))

    def open_folder(self):
        if self.need_mod():
            os.startfile(self.mod.folder)

    def open_file(self, name):
        if self.need_mod():
            p = os.path.join(self.mod.folder, name)
            if os.path.isfile(p):
                os.startfile(p)

    def open_pictures(self):
        if self.need_mod():
            root, _ = self.mod.picture_files()
            os.makedirs(root, exist_ok=True)
            os.startfile(root)

    def load_index(self):
        p = filedialog.askopenfilename(title="game_index.json (made by tools/scmk_game_index.py)",
                                       filetypes=[("game index", "game_index.json"), ("JSON", "*.json")])
        if not p:
            return
        try:
            import json
            with open(p, encoding="utf-8") as f:
                self.index = json.load(f)
        except Exception as e:
            self.say("That file can't be read: {}".format(e), bad=True)
            return
        st = sorted(k for o in self.index.get("objects", {}).get("Status", []) for k in [o[1]] if k)
        self.index_label.configure(text="game {}: {} numbers, {} statuses".format(
            self.index.get("game", "?"), len(self.index.get("numbers", {})), len(st)))
        self.say("Game index loaded. Numbers now offers the game's names. Status keys: " + ", ".join(st[:60]))


def main():
    root = tk.Tk()
    if "--selftest" in sys.argv:
        import tempfile
        core.SETTINGS_FILE = os.path.join(tempfile.gettempdir(), "scmk_maker_selftest_settings.json")   # the user's stay
    app = App(root)
    if "--selftest" in sys.argv:
        # for the build: makes a mod from each bundled template, checks it, writes the result, closes
        import tempfile
        out = tempfile.mkdtemp(prefix="scmk_maker_selftest_")
        lines = []
        for template, _ in KINDS:
            try:
                dst = core.new_mod(template, "Self" + template[6:], None, "selftest", out)
                errors = core.Mod(dst).check()
                lines.append("{}: {}".format(template, "ok" if not errors else "; ".join(errors)))
            except Exception as e:
                lines.append("{}: FAILED {}".format(template, e))
        tr = translator()
        lines.append("translate: {}".format("FAILED the tool is missing" if tr is None else
                                            (tr.engine_ready() and "FAILED " + tr.engine_ready()) or "ok"))
        cv = converter()
        try:
            old = os.path.join(out, "SelfOld")
            os.makedirs(old)
            with open(os.path.join(old, "mod.json"), "w", encoding="utf-8") as f:
                f.write('{"name": "Self Old", "version": "1.0", "author": "selftest"}')
            with open(os.path.join(old, "old.rpy"), "w", encoding="utf-8") as f:
                f.write("init -1 python:\n    SELF_COST = 5\n\ninit 10 python:\n    _self_keep = Hero.rest\n\n"
                        "    def _self_rest(self):\n        return _self_keep(self)\n\n    Hero.rest = _self_rest\n")
            c, dst = cv.convert(old)
            ok = len(c.converted) == 1 and len(c.settings) == 1 and os.path.isfile(os.path.join(dst, "selfold_00_kit.rpy"))
            lines.append("convert: {}".format("ok" if ok else "FAILED {} hook(s), {} setting(s)".format(
                len(c.converted), len(c.settings))))
        except Exception as e:
            lines.append("convert: FAILED {}".format("the tool is missing" if cv is None else e))
        app.open_mod(os.path.join(out, "SelfRules"))
        with open(os.path.join(tempfile.gettempdir(), "scmk_maker_selftest.txt"), "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
        root.after(1500, root.destroy)
    root.mainloop()


if __name__ == "__main__":
    main()
