"""SC Mod Maker: make Saintly Corruption mods without code.

Double-click SCModMaker.pyw (Python 3 from python.org), or SCModMaker.exe from the modder download.
Make a new mod or open one, fill in its settings, rules, numbers, texts and pictures, check it, try it
in the game and make the zip to share. Everything is saved in the mod's scmk.json, which the kit reads.
Guide: docs/nocode/MOD_MAKER.md
"""
import os
import subprocess
import sys
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import scmk_maker_core as core  # noqa: E402

KINDS = [("NoCodeRules", "Rules: when something happens, change the heroine's numbers"),
         ("NoCodeBalance", "Numbers: give some of the game's numbers new values"),
         ("NoCodePictures", "Pictures: a picture pack with an on/off switch")]


def ask_form(parent, title, fields, values=None):
    """A small form. fields: [(key, label, kind, choices)], kind "text", "int", "num", "check", "combo".
    Returns {key: value} or None."""
    values = values or {}
    win = tk.Toplevel(parent)
    win.title(title)
    win.transient(parent)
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
        else:
            v = tk.StringVar(value="" if values.get(key) is None else str(values.get(key)))
            if kind == "combo":
                w = ttk.Combobox(frm, textvariable=v, values=choices or [], width=44)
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


def text_or_none(v):
    return v if v not in ("", None) else None


class App(object):
    def __init__(self, root):
        self.root = root
        self.mod = None
        self.settings = core.load_settings()
        self.index = None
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
                          ("Make the zip", self.make_zip)):
            ttk.Button(top, text=text, command=cmd).pack(side="left", padx=(0, 6))
        self.where = ttk.Label(top, text="no mod open", foreground="#666")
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
                  foreground="#666").grid(row=6, column=0, columnspan=2, sticky="w", pady=(4, 10))
        ttk.Button(info, text="Open the mod folder", command=self.open_folder).grid(row=7, column=0, columnspan=2, sticky="we")
        ttk.Button(info, text="Edit README.txt", command=lambda: self.open_file("README.txt")).grid(row=8, column=0, columnspan=2, sticky="we", pady=4)
        ttk.Button(info, text="Load a game index...", command=self.load_index).grid(row=9, column=0, columnspan=2, sticky="we")
        self.index_label = ttk.Label(info, text="(for the names of numbers\nand statuses: see the guide)", foreground="#666")
        self.index_label.grid(row=10, column=0, columnspan=2, sticky="w")

        self.tabs = ttk.Notebook(body)
        self.tabs.pack(side="left", fill="both", expand=True)
        self.lists = {}
        self.make_list_tab("settings", "Settings", ("kind", "name", "label", "default"),
                           [("Add switch", lambda: self.add_setting("toggle")), ("Add slider", lambda: self.add_setting("slider")),
                            ("Add choice", lambda: self.add_setting("choice")), ("Add heading", lambda: self.add_setting("section")),
                            ("Add note", lambda: self.add_setting("note"))],
                           "Switches and sliders on the mod's page in the game (Modifications > your mod > Options).")
        self.make_list_tab("rules", "Rules", ("rule",), [("Add rule", self.add_rule)],
                           "When something happens in the game, change the heroine's numbers. A setting's value is written $name.")
        self.make_list_tab("numbers", "Numbers", ("name", "value"), [("Add number", self.add_number)],
                           "New values for the game's numbers. They are set when the game starts: changes need a restart.")
        self.make_list_tab("texts", "Texts", ("key", "text"), [("Add text", self.add_text)],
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
        ttk.Label(row, text="(a switch from Settings; empty: always on)", foreground="#666").pack(side="left")
        ttk.Button(pics, text="Open the pictures folder", command=self.open_pictures).pack(anchor="w")
        self.pics_info = ttk.Label(pics, justify="left")
        self.pics_info.pack(anchor="w", pady=8)

        raw = ttk.Frame(self.tabs, padding=10)
        self.tabs.add(raw, text="scmk.json")
        ttk.Label(raw, text="The file as it will be saved. You can also edit it here and press Use this text.",
                  foreground="#666").pack(anchor="w")
        self.raw = tk.Text(raw, wrap="none", font=("Consolas", 10), undo=True)
        self.raw.pack(fill="both", expand=True, pady=6)
        ttk.Button(raw, text="Use this text", command=self.use_raw).pack(anchor="e")
        self.tabs.bind("<<NotebookTabChanged>>", lambda e: self.refresh_raw())

        self.msg = tk.Text(self.root, height=6, wrap="word", font=("Segoe UI", 10), background="#f7f4ee")
        self.msg.pack(fill="x", padx=10, pady=10)

    def make_list_tab(self, key, title, cols, buttons, help_text):
        frm = ttk.Frame(self.tabs, padding=10)
        self.tabs.add(frm, text=title)
        ttk.Label(frm, text=help_text, foreground="#666").pack(anchor="w")
        tree = ttk.Treeview(frm, columns=cols, show="headings", selectmode="browse")
        for c in cols:
            tree.heading(c, text=c.capitalize())
            tree.column(c, width=120 if c in ("kind", "value", "default") else 260, stretch=True)
        tree.pack(fill="both", expand=True, pady=6)
        tree.bind("<Double-1>", lambda e, k=key: self.edit_item(k))
        bar = ttk.Frame(frm)
        bar.pack(fill="x")
        for text, cmd in buttons:
            ttk.Button(bar, text=text, command=cmd).pack(side="left", padx=(0, 6))
        for text, cmd in (("Edit", lambda k=key: self.edit_item(k)), ("Delete", lambda k=key: self.delete_item(k)),
                          ("Up", lambda k=key: self.move_item(k, -1)), ("Down", lambda k=key: self.move_item(k, 1))):
            ttk.Button(bar, text=text, command=cmd).pack(side="right", padx=(6, 0))
        self.lists[key] = {"tree": tree, "bar": bar}

    # ---- messages ----------------------------------------------------------------------
    def say(self, text, bad=False):
        self.msg.configure(state="normal")
        self.msg.delete("1.0", "end")
        self.msg.insert("end", text)
        self.msg.configure(foreground="#a03020" if bad else "#222", state="disabled")

    def need_mod(self):
        if self.mod is None:
            self.say("Open a mod first, or make a new one.", bad=True)
            return False
        return True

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
            root, len(files), (":\n" + "\n".join(files[:20]) + ("\n..." if len(files) > 20 else "")) if files else "."))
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
        elif key == "rules":
            del self.mod.rules()[i]
        elif key == "numbers":
            del self.mod.numbers()[[k for k in self.mod.numbers() if k != "switch"][i]]
        elif key == "texts":
            del self.mod.texts(self.lang.get())[list(self.mod.texts(self.lang.get()))[i]]
        self.changed()

    def move_item(self, key, d):
        i = self.selected(key)
        if i is None or self.mod is None or key not in ("settings", "rules"):
            return
        items = self.mod.settings() if key == "settings" else self.mod.rules()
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
            sw = self.pics_switch.get()
            self.mod.data["pictures"] = {"switch": sw} if sw else True
        else:
            self.mod.data.pop("pictures", None)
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
    try:
        ttk.Style().theme_use("vista")
    except tk.TclError:
        pass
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
        app.open_mod(os.path.join(out, "SelfRules"))
        with open(os.path.join(tempfile.gettempdir(), "scmk_maker_selftest.txt"), "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
        root.after(1500, root.destroy)
    root.mainloop()


if __name__ == "__main__":
    main()
