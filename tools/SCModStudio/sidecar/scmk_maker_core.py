"""SC Mod Maker, the part without a window: read, check, save, install and zip a data mod.

The window (SCModMaker.pyw) uses these; the self-tests too. The checker is the kit's own
(scmk_json_check in SCModKit/scmk_70_datamods.rpy), so the app and the game always agree.
"""
import json
import os
import re
import shutil
import sys
import textwrap
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
# in the .exe the kit's files are next to the program (PyInstaller unpacks them to sys._MEIPASS)
BASE = getattr(sys, "_MEIPASS", os.path.normpath(os.path.join(HERE, "..", "..", "..")))
KIT_DIR = os.path.join(BASE, "SCModKit")
TOOLS_DIR = os.path.join(BASE, "tools")
TEMPLATE_DIR = os.path.join(BASE, "template")
SETTINGS_FILE = os.path.join(os.path.expanduser("~"), ".scmk_maker.json")

LANGS = ["en", "ru", "de", "fr", "es", "zh-Hans"]
# the heroine's numbers a rule can change (the game index lists them all)
TARGETS = ["stamina", "energy", "willpower", "arousal", "corruption", "fatigue", "momentum",
           "max_stamina", "max_energy", "max_willpower", "game.day"]
OPS = ["add", "sub", "set", "mult"]
# a new skill's form starts with these; no "target": it comes from the changes, as in the in-game form
SKILL_FORM_DEFAULTS = {"menu": "willpower", "cost": 20, "cost_type": "willpower", "how1": "sub", "what1": "enemy.arousal"}


def _read(path):
    with open(path, encoding="utf-8-sig") as f:
        return f.read()


def _write(path, text):
    d = os.path.dirname(path)
    if d:
        os.makedirs(d, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


# ---- the kit's checker ----------------------------------------------------------
_CHECKER = {}


def checker():
    """The kit's scmk_json_check and its lists of events and effects."""
    if not _CHECKER:
        ns = {}
        # the game's names (scmk_10), the scene checker (scmk_69, for "scenes"), then the checker itself (scmk_70)
        # and mod.json's checker (scmk_70's init -901 block)
        for fn, header in (("scmk_10_gamemap.rpy", "init -900 python:"), ("scmk_69_newscene.rpy", "init -899 python:"),
                           ("scmk_70_datamods.rpy", "init -901 python:"), ("scmk_70_datamods.rpy", "init -900 python:")):
            lines = _read(os.path.join(KIT_DIR, fn)).splitlines()
            start = lines.index(header)
            body = []
            for line in lines[start + 1:]:
                if not line.strip() or line.startswith((" ", "\t")):
                    body.append(line)
                elif line.startswith("#"):
                    continue                # a comment at the start of a line doesn't end the block
                else:
                    break
            exec(compile(textwrap.dedent("\n".join(body)), fn, "exec"), ns)
        _CHECKER.update(check=ns["scmk_json_check"], events=list(ns["SCMK_DATA_EVENTS"]),
                        effects=list(ns["SCMK_DATA_EFFECTS"]), ns=ns)
    return _CHECKER


def _form(name):
    return checker()["ns"][name]


def check_text(text, **kw):
    """The kit's checker. own_prefix="<id>_": a status key of this mod named but not in the file is a mistake
    (the app can't see the game's statuses, which the in-game check also knows)."""
    data, errors = checker()["check"](text, **kw)
    return data, errors


# ---- a mod on disk ----------------------------------------------------------------
MOD_JSON_FIRST = ("schema_version", "id", "name", "version", "author", "game", "needs")


class Mod(object):
    """A mod folder: mod.json (schema 1: id, name, version, author, game, needs) and scmk.json (everything else).
    issue #1: the requirements live in mod.json; scmk.json keeps "kit", equal to mod.json's "SCModKit", only as the
    guard for kits before 0.9.20, which can't read mod.json."""

    def __init__(self, folder):
        self.folder = os.path.abspath(folder)
        self.id = os.path.basename(self.folder)
        mj = os.path.join(self.folder, "mod.json")
        self.info = json.loads(_read(mj).lstrip("\ufeff")) if os.path.isfile(mj) else {"name": self.id, "author": "you", "version": "0.1.0"}
        sj = os.path.join(self.folder, "scmk.json")
        self.data = json.loads(_read(sj).lstrip("\ufeff")) if os.path.isfile(sj) else {}
        self.to_schema_1()

    def to_schema_1(self):
        """Moves scmk.json's "game", "needs" and "kit" into mod.json's fields (mod.json's own win); "kit" stays in
        scmk.json as the guard. Keeps the key order: schema_version, id, name, version, author, game, needs, the rest."""
        info, data = dict(self.info), self.data
        needs = dict(info.get("needs") or {}) if isinstance(info.get("needs"), dict) else {}
        game = data.pop("game", None)
        if info.get("game") is None and game:
            # mod.json's own "game" wins, "" (any game) too; a mod with none gets none
            info["game"] = game
        old_needs = data.pop("needs", None)
        for other, spec in (old_needs.items() if isinstance(old_needs, dict) else ()):
            needs.setdefault(other, spec)
        kit_key = next((k for k in needs if k.casefold() == "scmodkit"), None)
        if kit_key is None and data.get("kit"):
            needs["SCModKit"] = data["kit"]
        elif kit_key is not None and data.get("kit") != needs[kit_key]:
            # the guard, first in scmk.json (after its "_help" notes), where the templates have it
            had = "kit" in data
            data["kit"] = needs[kit_key]
            if not had:
                keys = [k for k in data if k.startswith("_")] + ["kit"]
                rest = [(k, data[k]) for k in list(data) if k not in keys]
                head = [(k, data[k]) for k in keys]
                data.clear()
                data.update(head + rest)
        info["needs"] = needs
        info["schema_version"] = max(info.get("schema_version", 0) if isinstance(info.get("schema_version"), int) else 0, 1)
        info["id"] = info.get("id") or self.id
        self.info = {k: info[k] for k in MOD_JSON_FIRST if k in info}
        self.info.update((k, v) for k, v in info.items() if k not in MOD_JSON_FIRST)
        if not self.info["needs"]:
            del self.info["needs"]

    # -- reading parts, always as lists/dicts
    def settings(self):
        return self.data.setdefault("settings", [])

    def rules(self):
        return self.data.setdefault("rules", [])

    def numbers(self):
        return self.data.setdefault("numbers", {})

    def texts(self, lang):
        return self.data.setdefault("texts", {}).setdefault(lang, {})

    def toggles(self):
        return [s["toggle"] for s in self.data.get("settings", []) if "toggle" in s]

    def statuses(self):
        return self.data.setdefault("statuses", [])

    def skills(self):
        return self.data.setdefault("skills", [])

    def setting_names(self):
        return [s[k] for s in self.data.get("settings", []) for k in ("toggle", "slider", "choice") if k in s]

    def clean(self):
        """The data without empty parts, as it is saved."""
        out = {}
        for k, v in self.data.items():
            if v in ({}, [], None, ""):
                continue
            if k == "texts":
                v = {lang: t for lang, t in v.items() if t}
                if not v:
                    continue
            if k == "numbers" and list(v) == ["switch"]:
                continue
            out[k] = v
        if out.get("statuses") or out.get("skills"):
            # they came in kit 0.7.2: an older kit gets "needs SC Mod Kit 0.7.2" instead of a mistake
            out["kit"] = _form("scmk_form_kit_need")(out.get("kit"))
        if out.get("scenes"):
            # scenes work without code from kit 0.9.21 (0.9.19 and 0.9.20 turned such a mod off in the game): raised
            # here as skills are, so save writes it into mod.json's "SCModKit" too
            out["kit"] = _form("scmk_form_kit_need")(out.get("kit"), "0.9.21")
        return out

    def json_text(self):
        return json.dumps(self.clean(), ensure_ascii=False, indent=2) + "\n"

    def check(self):
        errors = check_text(self.json_text(), own_prefix=_form("scmk_form_prefix")(self.id))[1]
        errors += ["mod.json: " + e for e in _form("scmk_mod_json_check")(json.dumps(self.info))[1]]
        mid = self.info.get("id")
        if isinstance(mid, str) and mid and mid.casefold() != self.id.casefold():
            # the kit's w_folder notice (scmk_05_texts.rpy), in its words
            errors.append("{} is in the folder {}, but its id is {}: rename the folder to {}.".format(
                self.info.get("name") or self.id, self.id, mid, mid))
        return errors

    def save(self):
        self.to_schema_1()                       # the window may have put game or needs back into scmk.json
        text = self.json_text()
        kit = json.loads(text).get("kit")        # raised for skills and statuses (kit 0.7.2): mod.json's too
        if kit:
            needs = self.info.setdefault("needs", {})
            for k in [k for k in needs if k.casefold() == "scmodkit"]:
                del needs[k]
            needs["SCModKit"] = kit
            self.data["kit"] = kit
        if _form("scmk_mod_json_check")(json.dumps(self.info))[1]:
            # mod.json has mistakes (Check names them): the kit then reads it as an older mod's and falls back to
            # scmk.json, so "game" and "needs" stay there too until it's right
            out = json.loads(text)
            keep = [(k, v) for k, v in (("game", self.info.get("game")),
                                        ("needs", {n: r for n, r in (self.info.get("needs") or {}).items()
                                                   if n.casefold() != "scmodkit"})) if v]
            head = [(k, out.pop(k)) for k in [k for k in out if k.startswith("_")]]
            text = json.dumps(dict(head + keep + list(out.items())), ensure_ascii=False, indent=2) + "\n"
        _write(os.path.join(self.folder, "mod.json"), json.dumps(self.info, ensure_ascii=False, indent=2) + "\n")
        _write(os.path.join(self.folder, "scmk.json"), text)

    def picture_files(self):
        pics = self.data.get("pictures")
        sub = pics.get("folder", "images") if isinstance(pics, dict) else "images"
        root = os.path.join(self.folder, "assets", self.id, sub)
        out = []
        for r, _, fs in os.walk(root):
            for f in fs:
                if not f.lower().endswith((".txt", ".md")):
                    out.append(os.path.relpath(os.path.join(r, f), root).replace(os.sep, "/"))
        return root, sorted(out)


def new_mod(template, mod_id, name, author, out):
    """Makes a mod from a template (the same as tools/scmk_new.py). Returns its folder."""
    sys.path.insert(0, TOOLS_DIR)
    try:
        import scmk_new
    finally:
        sys.path.pop(0)
    scmk_new.TEMPLATES = TEMPLATE_DIR
    dst, made, left = scmk_new.make_mod(template, mod_id, name or None, author or "you", out)
    return dst


# ---- rules in words (for the list) --------------------------------------------------
EVENT_WORDS = {"game_start": "a new game starts", "game_load": "a save is loaded", "map": "she is back on the map",
               "new_day": "a new day begins", "battle_start": "a battle starts", "battle_end": "a battle ends",
               "status_gained": "she gets a status", "orgasm": "she has an orgasm"}


def rule_words(r):
    when = EVENT_WORDS.get(r.get("on"), r.get("on", "?"))
    extra = []
    if "status" in r:
        extra.append("status " + r["status"])
    if "won" in r:
        extra.append("won" if r["won"] else "lost")
    conds = r.get("if", [])
    for c in (conds if isinstance(conds, list) else [conds]):
        extra.append(("while {} is off" if c.startswith("!") else "while {} is on").format(c.lstrip("!")))
    if "chance" in r:
        extra.append("{}% of the time".format(r["chance"]))
    changes = []
    for op in OPS:
        for t, v in r.get(op, {}).items():
            changes.append("{} {} {}".format(op, t, v))
    if r.get("give_status"):
        g = r["give_status"]
        changes.append("give " + (", ".join(g) if isinstance(g, list) else g))
    if r.get("notify"):
        changes.append("show a notice")
    return "when {}{}: {}".format(when, " ({})".format(", ".join(extra)) if extra else "", "; ".join(changes) or "nothing")


# ---- statuses and skills (the forms are the kit's, so the in-game form writes the same) -------
def status_from_form(f, mod_id, old=None, taken=()):
    return _form("scmk_form_status")(f, mod_id, old, taken)


def skill_from_form(f, mod_id, old=None, taken=()):
    return _form("scmk_form_skill")(f, mod_id, old, taken)


def status_form_values(st):
    return dict(_form("scmk_form_status_values")(st))


def skill_form_values(sk):
    return dict(_form("scmk_form_skill_values")(sk))


def status_words(st):
    return _form("scmk_form_status_words")(st)


def skill_words(sk, statuses=()):
    return _form("scmk_form_skill_words")(sk, statuses)


def form_lists():
    """(her numbers, the enemy's numbers, the game's status icons) for the forms' lists."""
    ns = checker()["ns"]
    return list(ns["SCMK_FORM_HER"]), list(ns["SCMK_FORM_ENEMY"]), list(ns["SCMK_FORM_GAME_ICONS"])


def _game_root(path):
    """The Ren'Py game folder `path` is in (one with game/ and renpy/ in it), or None."""
    d = os.path.dirname(os.path.abspath(path))
    while True:
        if os.path.isdir(os.path.join(d, "game")) and os.path.isdir(os.path.join(d, "renpy")):
            return d
        up = os.path.dirname(d)
        if up == d:
            return None
        d = up


def _inside(path, folder):
    path, folder = os.path.normcase(os.path.abspath(path)), os.path.normcase(os.path.abspath(folder))
    return path == folder or path.startswith(folder.rstrip(os.sep) + os.sep)


def take_picture(mod, src):
    """A picture of the modder's for a status icon or a skill's cut-in: copied into assets/<id>/ and its name
    there returned ("calm.png"). A file in the game's folder is refused, so no game art is ever copied (other
    mods' pictures there included: some are made from it). The mod's own pictures are fine wherever it is."""
    assets = os.path.join(mod.folder, "assets", mod.id)
    if _inside(src, assets):
        return os.path.relpath(os.path.abspath(src), assets).replace(os.sep, "/")
    if _game_root(src):
        # the game's files, and other mods' in its mods folder (some are made from the game's art): never copied
        raise ValueError("That picture is in the game's folder ({}). Pick a picture you made, from outside the "
                         "game's folder: the game's art can't be put in a mod.".format(src))
    with open(src, "rb") as f:
        data = f.read()
    base, ext = os.path.splitext(os.path.basename(src))
    n = 1
    while True:
        name = base + ext if n == 1 else "{}_{}{}".format(base, n, ext)
        dst = os.path.join(assets, name)
        if not os.path.exists(dst):
            os.makedirs(assets, exist_ok=True)
            with open(dst, "wb") as f:
                f.write(data)
            return name
        with open(dst, "rb") as f:
            if f.read() == data:
                return name
        n += 1


# ---- the game ------------------------------------------------------------------------
def load_settings():
    try:
        return json.loads(_read(SETTINGS_FILE))
    except Exception:
        return {}


def save_settings(d):
    try:
        _write(SETTINGS_FILE, json.dumps(d, indent=2))
    except Exception:
        pass


def game_exe(game):
    exes = [f for f in os.listdir(game) if f.lower().endswith(".exe") and "python" not in f.lower()]
    return os.path.join(game, sorted(exes, key=len)[0]) if exes else None


def install(mod_folder, game):
    """Copies the mod into the game's mods folder and switches it (and SC Mod Kit) on.
    Returns a list of what happened, in words."""
    said = []
    mods = os.path.join(game, "mods")
    if not os.path.isdir(game) or not game_exe(game):
        raise ValueError("this is not a game folder (no .exe in it): " + game)
    os.makedirs(mods, exist_ok=True)
    mod_id = os.path.basename(os.path.abspath(mod_folder))
    dst = os.path.join(mods, mod_id)
    if os.path.abspath(dst) != os.path.abspath(mod_folder):
        if os.path.isdir(dst):
            shutil.rmtree(dst)
        shutil.copytree(mod_folder, dst, ignore=shutil.ignore_patterns(".git", "*.rpyc", "__pycache__", "mod_logs"))
        said.append("copied {} into the game's mods folder".format(mod_id))
    if not os.path.isdir(os.path.join(mods, "SCModKit")):
        if os.path.isdir(KIT_DIR):
            shutil.copytree(KIT_DIR, os.path.join(mods, "SCModKit"), ignore=shutil.ignore_patterns("*.rpyc", "__pycache__"))
            said.append("SC Mod Kit was missing: copied it too")
        else:
            said.append("SC Mod Kit is missing from the game's mods folder: install it, or the mod does nothing")
    path = os.path.join(mods, "enabled.json")
    try:
        enabled = json.loads(_read(path))
        if not isinstance(enabled, list):
            enabled = []
    except Exception:
        enabled = []
    for name in ("SCModKit", mod_id):
        if name not in enabled and os.path.isdir(os.path.join(mods, name)):
            enabled.append(name)
            said.append("switched {} on".format(name))
    _write(path, json.dumps(sorted(enabled), ensure_ascii=False, indent=2))
    return said


def release_zip(mod_folder, out_dir):
    """<id>-<version>.zip with one <id> folder in it. Refuses a mod whose scmk.json has mistakes."""
    m = Mod(mod_folder)
    if os.path.isfile(os.path.join(m.folder, "scmk.json")):
        _, errors = check_text(_read(os.path.join(m.folder, "scmk.json")))
        if errors:
            raise ValueError("fix the mistakes first:\n" + "\n".join(errors))
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "{}-{}.zip".format(m.id, m.info.get("version", "0")))
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for r, ds, fs in os.walk(m.folder):
            # (rigs stage 2) a rig's fill pictures are made from the game's art: they go only packed, in the
            # <mod id>_fills.rpa SC Mod Studio's core writes first, never loose
            rig = os.path.isfile(os.path.join(r, "skin.json")) and os.path.isfile(os.path.join(r, "skeleton.json"))
            # (1.4.5 part 2) its pieces' art likewise (art/, packed with the fills); a PSD is a working file: never
            ds[:] = sorted(d for d in ds if d not in (".git", "__pycache__", "mod_logs")
                           and not (rig and d in ("fill", "art")))
            for f in sorted(fs):
                if f.endswith(".rpyc") or f.lower().endswith(".psd"):
                    continue
                # the mod's own release zips at its top (this one, when the zip goes into the mod's folder, and older
                # ones): never part of the mod
                if os.path.normcase(r) == os.path.normcase(m.folder) and f.lower().startswith(m.id.lower() + "-") \
                        and f.lower().endswith(".zip"):
                    continue
                full = os.path.join(r, f)
                z.write(full, os.path.join(m.id, os.path.relpath(full, m.folder)).replace(os.sep, "/"))
    return path
