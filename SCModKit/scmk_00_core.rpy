#=============================================================================
# scmk_00_core.rpy  (SC Mod Kit)
# Author: gAmb1t
#=============================================================================
#
# The kit's core: the registry of mods built on the kit, versions, logs,
# notices, the error guard, files and content checks.
#
# Everything runs at init -900, so it is ready before any mod, whatever the
# folder order. Mods use it from init -899 or later.
#
#   MYMOD = scmk.register("MyMod", version="1.0.0", game=">=0.15")
#   MYMOD.log("hello")                      -> mod_logs/MyMod.txt and log.txt
#   MYMOD.warn("pictures missing")          -> notice once, top of the mod's page, log
#   @MYMOD.init                             -> runs now; if it fails the mod is switched off
#   def setup(): ...
#
# See docs/code/API.md and docs/reference/API_REFERENCE.md for everything.

## api-section: Mods and the game
## api: scmk.register(mod_id, version="0", name=None, author=None, game=None, needs=None, log_file=None, kit=None) -> MOD
## Registers your mod with the kit and gives you its handle. Call it once, at `init -899` or later (the templates use `init 10`).
## - `mod_id`: your mod folder's name (letters, digits, `_` and `-`).
## - `version`: your mod's version, like `"1.0.0"`.
## - `name`, `author`: shown on your tab. `name` defaults to the name in your `mod.json`.
## - `game`: the game versions you made it for, like `">=0.15"`. A player on another version gets a plain warning. Put it in your `mod.json` instead (below).
## - `needs`: other mods you need, like `{"GalleryMotion": ">=1.3"}`. Missing ones get a plain warning. Put them in your `mod.json` instead (below).
## - `log_file`: your log, under the game folder. Default `mod_logs/<mod_id>.txt`.
## - `kit`: the kit versions your mod needs, like `">=0.3"`. With an older kit the player is told to update it and your mod stays switched off (`MOD.enabled` is False), so none of its hooks, keys or pictures are set up.
## Your `mod.json` (`"schema_version": 1`, the format SCModStore reads too) is where your requirements live: `"game"`, and `"needs"` with every mod you need by its id, `"SCModKit"` included. When it has them, they win over `game`, `needs` and `kit` here; those stay as the fallback for older mods, and a difference is written to your log. Keep `kit` only so kits before 0.9.20 (which can't read `mod.json`) switch your mod off too, and keep it equal to `mod.json`'s.
## Registering twice returns the same handle with a warning that the mod is installed twice.
## api: scmk.mod(mod_id) -> MOD or None
## The handle of another mod on the kit, or None.
## api: scmk.active_mods() -> dict
## Every enabled mod, with or without the kit: `{folder: {"name", "version", "author", "path"}}`.
## api: scmk.has_mod(name, spec=None) -> bool
## True if a mod is enabled (by kit id, folder name, or its `mod.json` id or name, any case) and, with `spec`, its version matches (`">=1.0"`). A mod the kit switched off after an error counts as not there.
## api: scmk.mod_info(name) -> dict or None
## Another enabled mod's `mod.json`, as read (keys the kit doesn't know are kept): `{}` if it has none or a broken one, None if it isn't enabled (or the kit switched it off).
## api: scmk.mod_version(name) -> str or None
## Another mod's version, or None if it isn't enabled (or the kit switched it off).
## api: scmk.game_version() -> str
## The game's version, like `"0.15"`.
## api: scmk.version_ok(have, spec) -> bool
## Compares versions: `scmk.version_ok("0.16", ">=0.15,<1")`. Parts: `>=`, `<=`, `==`, `!=`, `>`, `<`, separated by commas.
## api: scmk.has_label(label) -> bool
## True if the game has that label. Use it to show something only in builds that have it.
## api: scmk.has_replay(entry_id) -> bool
## True if the game's gallery has that entry.
## api: scmk.log(msg)
## Writes to the kit's own log. For your mod, use `MOD.log`.
## api: MOD.log(msg)
## Writes a line to your log (`mod_logs/<id>.txt`) and to the game's `log.txt`. A log over 1 MB is cut at the next start.
## api: MOD.warn(msg, notify=True)
## Tells the player about a problem in plain words: in the notice list at start (unless `notify=False`), at the top of your tab, and in your log. Each text is shown once.
## api: MOD.fail(where, exc=None)
## Switches your mod off after an error, with a plain warning; the details go to your log. The game goes on.
## Everything the kit set up for it is undone: hooks come off, file swaps and replaced pictures go back to the game's, its keys are freed and its screens are hidden.
## api: MOD.init(fn)
## A decorator: runs `fn` now. If it raises, your mod is switched off with a warning and the game goes on.
## ```python
## @MYMOD.init
## def mymod_setup():
##     ...
## ```
## api: MOD.guard(fn)
## A decorator for callbacks and actions: on an error it is logged and warned, and that function is switched off (later calls return None); the rest of your mod and the game go on.
## api: MOD.asset(rel) -> str
## The path of a file of yours: `MOD.asset("pics/a.png")` gives `"assets/<id>/pics/a.png"`. Keep your files under `assets/<id>/`, since every mod shares one file space.
## api: MOD.loadable(path) -> bool
## True if the game can open that file (in any mod or archive).
## api: MOD.read(path) -> bytes
## The bytes of a file the game can open.
## api: MOD.read_text(path, default=None) -> str
## The text of a file (UTF-8), or `default` if it can't be read.
## api: MOD.image(path, fallback=None) -> displayable
## A picture, or `fallback` (an empty one by default) with a log line when the file is missing.
## api: MOD.check_file_version(path, need, missing_msg=None, wrong_msg=None, optional=False) -> None or str
## For files packed apart from your scripts: `path` is a small text file holding their version. Returns None when it matches `need`, otherwise the message, which is also warned.
## With `optional=True` (an add-on players may leave out), a missing file is only logged and it returns `"missing"`.
## api: MOD.every_interaction(fn)
## Calls `fn()` each time the game waits for the player (a new screen, a click). Keep it quick. It stops while your mod is switched off, and an error switches it off with a warning.
## api: MOD.enabled
## False when your mod is switched off (after an error, or on a kit version it can't run on).
## api: MOD.id
## Your mod id, as given to `scmk.register`.
## api: MOD.name
## Your mod's name, from `scmk.register` or your `mod.json`.
## api: MOD.folder
## Your mod's folder in `mods/`, or None if the kit can't tell.
## api: scmk.version
## The kit's version, like `"0.5.0"`.

init -900 python:

    import os as _scmk_os
    import re as _scmk_re
    import time as _scmk_time
    import traceback as _scmk_traceback

    SCMK_VERSION = "1.4.0"
    SCMK_LOG_DIR = "mod_logs"            # under the game folder
    SCMK_LOG_MAX = 1000000               # a log over this size is cut to its last part at the next start

    #-----------------------------------------------------------------------
    # Versions: "1.2.20", "0.15", "1.2.8b" -> (1, 2, 20), (0, 15), (1, 2, 8)
    #-----------------------------------------------------------------------
    def _scmk_vtuple(v):
        nums = [int(x) for x in _scmk_re.findall(r"\d+", str(v or ""))]
        while len(nums) > 1 and nums[-1] == 0:
            nums.pop()
        return tuple(nums)

    def _scmk_version_ok(have, spec):
        # spec: ">=0.15", ">=1.0,<2", "==0.15", "0.15" (same as >=). None or "" is always ok.
        if not spec:
            return True
        h = _scmk_vtuple(have)
        for part in str(spec).split(","):
            part = part.strip()
            if not part:
                continue
            m = _scmk_re.match(r"(>=|<=|==|!=|>|<)?\s*(.+)", part)
            op, want = (m.group(1) or ">="), _scmk_vtuple(m.group(2))
            ok = {">=": h >= want, "<=": h <= want, "==": h == want,
                  "!=": h != want, ">": h > want, "<": h < want}[op]
            if not ok:
                return False
        return True

    def _scmk_need_key(name):
        # two names of one mod in "needs": "SC Motion" and "SCMotion" (no case, spaces, _ or -)
        return _scmk_re.sub(r"[\s_\-]", "", str(name)).casefold()

    #-----------------------------------------------------------------------
    # One mod built on the kit
    #-----------------------------------------------------------------------
    class SCMKMod(object):

        def __init__(self, kit, mod_id, version, name, author, game, needs, log_file):
            self.kit = kit
            self.id = mod_id
            self.version = str(version)
            self.name = name or mod_id
            self.author = author or ""
            self.game = game
            self.needs = dict(needs or {})
            self.enabled = True
            self.warnings = []          # shown at the top of the mod's page
            self.errors = []            # short texts of what failed
            self.page = None            # SCMKPage, made by .settings()
            self.folder = None          # the mod's folder name in mods/, None if unknown
            self.log_file = log_file    # None: mod_logs/<id>.txt
            self._log_started = False

        def __repr__(self):
            return "<SCMKMod {} {}>".format(self.id, self.version)

        # ---- logs -------------------------------------------------------
        def _log_path(self):
            base = renpy.config.basedir
            if self.log_file:
                return _scmk_os.path.join(base, self.log_file)
            return _scmk_os.path.join(base, SCMK_LOG_DIR, self.id + ".txt")

        def log(self, msg):
            line = "{}  {}".format(_scmk_time.strftime("%H:%M:%S"), msg)
            try:
                renpy.log("[{}] {}".format(self.id, msg))
            except Exception:
                pass
            try:
                path = self._log_path()
                if not self._log_started:
                    self._log_started = True
                    d = _scmk_os.path.dirname(path)
                    if d and not _scmk_os.path.isdir(d):
                        _scmk_os.makedirs(d)
                    if _scmk_os.path.isfile(path) and _scmk_os.path.getsize(path) > SCMK_LOG_MAX:
                        with open(path, "rb") as f:
                            f.seek(-SCMK_LOG_MAX // 5, 2)
                            tail = f.read()
                        with open(path, "wb") as f:
                            f.write(b"... (older lines cut)\n" + tail)
                    with open(path, "a", encoding="utf-8") as f:
                        f.write("\n==== {} {}  {}\n".format(self.name, self.version, _scmk_time.strftime("%Y-%m-%d %H:%M:%S")))
                with open(path, "a", encoding="utf-8") as f:
                    f.write(line + "\n")
            except Exception:
                pass

        # ---- problems ---------------------------------------------------
        def warn(self, msg, notify=True):
            # a problem the player should know about: logged, at the top of the mod's page,
            # and shown once as a notice when the game starts
            if msg in self.warnings:
                return
            self.warnings.append(msg)
            self.log("WARNING: " + msg)
            if notify:
                self.kit._notice("{}: {}".format(self.name, msg))

        def fail(self, where, exc=None):
            # switch the mod off after an error, keep the game running
            text = "{} failed".format(where)
            if exc is not None:
                text += ": {}".format(exc)
            self.errors.append(text)
            self.enabled = False
            self.log("ERROR: " + text)
            self.log(_scmk_traceback.format_exc())
            self.warn(scmk_t("w_off", log=self._log_name()))
            _scmk_undo(self)

        def _log_name(self):
            return self.log_file or "{}/{}.txt".format(SCMK_LOG_DIR, self.id)

        # ---- the error guard --------------------------------------------
        def init(self, fn):
            # decorator: runs fn now. If it raises, the mod is switched off and the game goes on.
            #   @MYMOD.init
            #   def setup(): ...
            if not self.enabled:
                self.log("skipped {} (mod is switched off)".format(getattr(fn, "__name__", "setup")))
                return fn
            try:
                fn()
            except Exception as e:
                self.fail(getattr(fn, "__name__", "setup"), e)
            return fn

        def guard(self, fn):
            # decorator for callbacks and actions: an error is logged and warned once, the game goes on
            mod = self
            state = {"failed": False}
            def guarded(*args, **kwargs):
                if not mod.enabled or state["failed"]:
                    return None             # off after its first error, as the warning says
                try:
                    return fn(*args, **kwargs)
                except Exception as e:
                    if not state["failed"]:
                        state["failed"] = True
                        mod.log("ERROR in {}: {}".format(getattr(fn, "__name__", "callback"), e))
                        mod.log(_scmk_traceback.format_exc())
                        mod.warn(scmk_t("w_part_off", log=mod._log_name()))
                    return None
            guarded.__name__ = getattr(fn, "__name__", "guarded")
            return guarded

        # ---- files ------------------------------------------------------
        # All mods share one file space (every mod folder is on the search path),
        # so a mod keeps its files under assets/<id>/.
        def asset(self, rel):
            return "assets/{}/{}".format(self.id, rel.lstrip("/"))

        def loadable(self, path):
            try:
                return renpy.loadable(path)
            except Exception:
                return False

        def read(self, path):
            f = renpy.file(path)
            try:
                return f.read()
            finally:
                f.close()

        def read_text(self, path, default=None):
            try:
                return self.read(path).decode("utf-8-sig", "replace")
            except Exception:
                return default

        def image(self, path, fallback=None):
            # a displayable for a picture, or fallback (Null()) with a warning if it is missing
            if self.loadable(path):
                return Image(path)
            self.log("missing picture: " + path)
            return fallback if fallback is not None else Null()

        def check_file_version(self, path, need, missing_msg=None, wrong_msg=None, optional=False):
            # for art packed apart from the scripts (an .rpa): a small text file holds its version.
            # Returns None when fine, otherwise the message (also warned).
            # optional: an add-on players may leave out, so a missing file is only logged.
            if not self.loadable(path):
                self.log("file version check: {} not found".format(path))
                if optional:
                    return "missing"
                msg = missing_msg or scmk_t("w_file")
                self.warn(msg)
                return msg
            have = (self.read_text(path, "?") or "?").strip()
            if have != str(need):
                msg = (wrong_msg or scmk_t("w_file")).format(have=have, need=need)
                self.log("file version check: {} is {}, the scripts need {}".format(path, have, need))
                self.warn(msg)
                return msg
            self.log("files found: {} version {}".format(path, have))
            return None

        # ---- each interaction -------------------------------------------
        def every_interaction(self, fn):
            # fn() each time the game waits for the player; it stops while the mod is off
            SCMK_EVERY.append((self, self.guard(fn)))
            return fn

    SCMK_EVERY = []             # (mod, guarded fn), run at each interaction
    SCMK_UNDO = []              # fn(mod): each part of the kit takes back what it set up for a mod switched off

    def _scmk_every_tick(*args, **kwargs):
        for mod, fn in list(SCMK_EVERY):
            if mod.enabled:
                fn()

    # ---- the kit's one tick --------------------------------------------
    # Every part of the kit that looks at the game on its own puts its check here, instead of each adding
    # Ren'Py callbacks: one periodic callback (each check at its own pace, 4 times a second by default) and one
    # for each interaction. A check that fails is logged once and keeps its place; one that returns "done" leaves.
    SCMK_TICKS = []             # [fn, every seconds (0 = each periodic call), last time]
    SCMK_ON_INTERACT = []       # [fn, also when the interaction restarts]
    SCMK_TICK_FAILED = set()

    def _scmk_tick_add(fn, every=0.25):
        SCMK_TICKS.append([fn, every, 0.0])
        return fn

    def _scmk_interact_add(fn, restarts=False):
        SCMK_ON_INTERACT.append([fn, restarts])
        return fn

    def _scmk_tick_run(entry, fn, where):
        try:
            if fn() == "done":
                where.remove(entry)
        except renpy.game.CONTROL_EXCEPTIONS:
            raise                       # Ren'Py's own jumps and restarts (the live link's reload of the scripts)
        except Exception as e:
            name = getattr(fn, "__name__", "?")
            if name not in SCMK_TICK_FAILED:
                SCMK_TICK_FAILED.add(name)
                try:
                    scmk.log("ERROR in the kit's check {}: {}".format(name, e))
                    scmk.log(_scmk_traceback.format_exc())
                except Exception:
                    pass

    def _scmk_periodic(*args, **kwargs):
        now = _scmk_time.time()
        for entry in list(SCMK_TICKS):
            if not entry[1] or now - entry[2] >= entry[1]:
                entry[2] = now
                _scmk_tick_run(entry, entry[0], SCMK_TICKS)

    def _scmk_on_interact(*args, **kwargs):
        for entry in list(SCMK_ON_INTERACT):
            _scmk_tick_run(entry, entry[0], SCMK_ON_INTERACT)

    def _scmk_on_restart(*args, **kwargs):
        for entry in list(SCMK_ON_INTERACT):
            if entry[1]:
                _scmk_tick_run(entry, entry[0], SCMK_ON_INTERACT)

    def _scmk_undo(mod):
        for undo in list(SCMK_UNDO):
            try:
                undo(mod)
            except Exception as e:
                try:
                    mod.log("switching off: {} failed: {}".format(getattr(undo, "__name__", "?"), e))
                except Exception:
                    pass

    #-----------------------------------------------------------------------
    # The kit
    #-----------------------------------------------------------------------
    class SCMKKit(object):

        def __init__(self):
            self.version = SCMK_VERSION
            self.mods = {}              # id -> SCMKMod, in registration order
            self.notices = []           # texts shown once at the first interaction
            self._notified = False
            self.me = None              # the kit's own SCMKMod
            self._active = None         # active_mods(), read once
            self._active_failed = False
            self._mod_jsons = {}        # folder -> (mod.json's data, its mistakes), read once
            self._plain_checked = False # mods without the kit: their mod.json checked at the first screen

        # ---- registry ---------------------------------------------------
        def register(self, mod_id, version="0", name=None, author=None, game=None, needs=None, log_file=None, kit=None):
            return self._register(mod_id, version, name, author, game, needs, log_file, kit)

        def _register(self, mod_id, version="0", name=None, author=None, game=None, needs=None, log_file=None, kit=None,
                      folder=None):
            # mod_id: use your mod folder name (letters, digits, _ and -); folder: the data mods' own
            if not _scmk_re.match(r"^[A-Za-z0-9_\-]+$", str(mod_id)):
                raise ValueError("SC Mod Kit: mod id {!r} may only use letters, digits, _ and -".format(mod_id))
            if mod_id in self.mods:
                m = self.mods[mod_id]
                if getattr(m, "_data", None) is not None and not getattr(m, "_code", False):
                    # registered from its scmk.json first; now its code registers too: the same mod
                    m._code = True
                    m.version = str(version) if version not in (None, "0") else m.version
                    m.name = name or m.name
                    m.author = author or m.author
                    req = self._requirements(m.folder, None, needs, game)
                    game, needs = req["game"], req["needs"]
                    for note in req["notes"]:
                        m.log(note)
                    if game and not _scmk_version_ok(self.game_version(), game):
                        m.warn(scmk_t("w_game", spec=game, have=self.game_version()))
                    for other, spec in dict(needs or {}).items():
                        # a need its data registration already warned about (under mod.json's id) isn't said twice
                        if any(self._same_mod(other, w) for w in getattr(m, "_needs_warned", ())):
                            continue
                        if not self.has_mod(other, spec):
                            m.warn(self._need_text(other, spec))
                    return m
                m.warn(scmk_t("w_twice"))
                return m
            folder = folder or self._find_folder(mod_id)
            req = self._requirements(folder, kit, needs, game)
            kit, game = req["kit"], req["game"]
            m = SCMKMod(self, mod_id, version, name, author, game, req["needs"], log_file)
            m.folder = folder
            if name is None and m.folder:
                m.name = self.active_mods().get(m.folder, {}).get("name") or mod_id
            self.mods[mod_id] = m
            m.log("registered, version {}, folder {}, kit {}, game {}".format(m.version, m.folder, self.version, self.game_version()))
            for note in req["notes"]:
                m.log(note)
            if game and not _scmk_version_ok(self.game_version(), game):
                m.warn(scmk_t("w_game", spec=game, have=self.game_version()))
            m._needs_warned = []
            for other, spec in m.needs.items():
                if not self.has_mod(other, spec):
                    m.warn(self._need_text(other, spec))
                    m._needs_warned.append(other)
            if kit and not _scmk_version_ok(self.version, kit):
                m.enabled = False
                m.log("needs SC Mod Kit {}, this is {}: switched off".format(kit, self.version))
                m.warn(scmk_t("w_kit", spec=kit, have=self.version))
            return m

        def mod(self, mod_id):
            return self.mods.get(mod_id)

        def _find_folder(self, mod_id):
            # the folder in mods/ that holds the calling script, or mod_id if such a folder is active
            active = self.active_mods()
            try:
                fn = renpy.get_filename_line()[0]
            except Exception:
                fn = None
            if fn:
                fn_norm = fn.replace("\\", "/")
                in_mods = "/" + fn_norm.casefold()          # Ren'Py names a mod's script mods/<folder>/<file>.rpy
                for folder, meta in active.items():
                    root = meta.get("path", "").replace("\\", "/").rstrip("/")
                    if root and (fn_norm.startswith(root + "/") or _scmk_os.path.isfile(_scmk_os.path.join(root, fn))
                                 or "/mods/{}/".format(folder.casefold()) in in_mods):
                        return folder
            return mod_id if mod_id in active else None

        # ---- mod.json (issue #1: SCModStore and the kit read the same file) ----
        def _mod_json(self, folder):
            # (data, mistakes) of an enabled mod's mod.json: ({}, []) without one, ({}, [mistakes]) for a broken one
            if folder in self._mod_jsons:
                return self._mod_jsons[folder]
            out = ({}, [])
            path = self.active_mods().get(folder, {}).get("path") if folder else None
            if path:
                fn = _scmk_os.path.join(path, "mod.json")
                if _scmk_os.path.isfile(fn):
                    try:
                        with open(fn, "rb") as f:
                            raw = f.read()
                    except Exception as e:
                        out = ({}, ["it can't be read ({})".format(e)])
                    else:
                        data, errors = scmk_mod_json_check(raw)
                        out = (data if isinstance(data, _SCMK_MJ_DICT) and not errors else {}, errors)
            self._mod_jsons[folder] = out
            return out

        def _mod_json_id(self, folder):
            data = self._mod_json(folder)[0] if folder else {}
            mid = data.get("id") if data.get("schema_version", 0) >= 1 else None
            return mid.casefold() if isinstance(mid, str) and mid else None

        def _which(self, name):
            # the enabled mod a name means (kit id, name, folder or mod.json id), as its folder or id; None if none
            key = str(name).casefold()
            for m in self.mods.values():
                if key in (m.id.casefold(), m.name.casefold()) or (m.folder and key in (m.folder.casefold(), self._mod_json_id(m.folder))):
                    return (m.folder or m.id).casefold()
            for folder, meta in self.active_mods().items():
                if key in (folder.casefold(), meta.get("name", "").casefold(), self._mod_json_id(folder)):
                    return folder.casefold()
            return None

        def _same_mod(self, a, b):
            if _scmk_need_key(a) == _scmk_need_key(b):
                return True
            wa = self._which(a)
            return wa is not None and wa == self._which(b)

        def _requirements(self, folder, kit=None, needs=None, game=None):
            # a mod's requirements: its mod.json (schema 1) first, the code's or scmk.json's as the fallback
            # (issue #1). {"kit", "needs", "game", "notes"}: notes are log lines for the mod's author.
            notes = []
            data, errors = self._mod_json(folder)
            if errors:
                notes.append("mod.json has mistakes, so the requirements in the code are used: " + "; ".join(errors))
            mj = data if data.get("schema_version", 0) >= 1 else {}
            mj_needs = dict(mj.get("needs") or {})
            kit_key = next((k for k in mj_needs if _scmk_need_key(k) == "scmodkit"), None)
            if kit_key is not None:
                mj_kit = mj_needs.pop(kit_key)
                if kit and str(kit).strip() != str(mj_kit).strip():
                    notes.append("mod.json needs SC Mod Kit {}, the code says {}: following mod.json".format(mj_kit or "(any)", kit))
                kit = mj_kit
            elif kit:
                notes.append("SC Mod Kit {} is asked for the old way: move it into mod.json \"needs\" (\"SCModKit\")".format(kit))
            out = dict(mj_needs)
            for other, spec in dict(needs or {}).items():
                same = next((k for k in mj_needs if self._same_mod(k, other)), None)
                if same is None:
                    out[other] = spec
                    notes.append("needs {} {} only in the code: move it into mod.json \"needs\"".format(other, spec or "").replace("  ", " "))
                else:
                    # one mod: mod.json's range under the code's name, which players read ("SC Motion", not its id)
                    if other != same and same in out:
                        out[other] = out.pop(same)
                    if str(spec or "").strip() != str(mj_needs[same] or "").strip():
                        notes.append("mod.json needs {} {}, the code says {} {}: following mod.json".format(same, mj_needs[same], other, spec))
            if "game" in mj:
                if game and str(game).strip() != str(mj["game"]).strip():
                    notes.append("mod.json says game {}, the code says {}: following mod.json".format(mj["game"], game))
                game = mj["game"]
            return {"kit": kit, "needs": out, "game": game, "notes": notes}

        def mod_json_check(self, text):
            return scmk_mod_json_check(text)

        def mod_info(self, name):
            # another enabled mod's mod.json, as read
            key = str(name).casefold()
            for m in self.mods.values():
                if key in (m.id.casefold(), m.name.casefold()) or (m.folder and key in (m.folder.casefold(), self._mod_json_id(m.folder))):
                    return dict(self._mod_json(m.folder)[0]) if m.enabled else None
            for folder, meta in self.active_mods().items():
                if key in (folder.casefold(), meta.get("name", "").casefold(), self._mod_json_id(folder)):
                    return dict(self._mod_json(folder)[0])
            return None

        def _check_plain_mods(self):
            # at the first screen: the folder of every enabled mod with a schema 1 mod.json against its id, and the
            # needs and game of those that never registered with the kit (it can't switch them off: notices only)
            claimed = set(m.folder for m in self.mods.values() if m.folder)
            for folder, meta in sorted(self.active_mods().items()):
                data = self._mod_json(folder)[0]
                if data.get("schema_version", 0) < 1:
                    continue
                name = meta.get("name") or data.get("name") or folder
                mid = data.get("id")
                if isinstance(mid, str) and mid and mid.casefold() != folder.casefold():
                    self._notice(scmk_t("w_folder", name=name, folder=folder, id=mid))
                if folder in claimed:
                    continue
                game = data.get("game")
                if game and not _scmk_version_ok(self.game_version(), game):
                    self._notice("{}: {}".format(name, scmk_t("w_game", spec=game, have=self.game_version())))
                for other, spec in sorted((data.get("needs") or {}).items()):
                    if _scmk_need_key(other) == "scmodkit":
                        # the kit is here: only its version can fall short (and the kit can't switch this mod off)
                        if not _scmk_version_ok(self.version, spec):
                            self._notice("{}: {}".format(name, scmk_t("w_kit_plain", spec=spec, have=self.version)))
                        continue
                    if not self.has_mod(other, spec):
                        self._notice("{}: {}".format(name, self._need_text(other, spec)))

        # ---- the game's mods (built on the kit or not) -------------------
        def active_mods(self):
            # {folder: {"name", "version", "author", "path"}} of the enabled mods, {} if unknown.
            # Read once: the enabled mods only change with a restart.
            if self._active is not None:
                return dict(self._active)
            out = {}
            try:
                ms = renpy.store.mod_support
                for folder, path in ms.active.items():
                    meta = dict(ms.metadata(path))
                    meta["path"] = str(path)
                    out[folder] = meta
            except Exception as e:
                if not self._active_failed:
                    self._active_failed = True
                    try:
                        self.me.log("WARNING: the game's list of enabled mods can't be read ({}): mod folders, "
                                    "crash help naming a mod and mods without code won't work".format(e))
                    except Exception:
                        pass
                return out
            self._active = out
            return dict(out)

        def has_mod(self, name, spec=None):
            # True if a mod is enabled, by kit id, folder name or its mod.json name (any case),
            # and its version matches spec (">=1.0") when given
            key = str(name).casefold()
            for m in self.mods.values():
                if key in (m.id.casefold(), m.name.casefold()) or (m.folder and key in (m.folder.casefold(), self._mod_json_id(m.folder))):
                    return m.enabled and _scmk_version_ok(m.version, spec)
            for folder, meta in self.active_mods().items():
                if key in (folder.casefold(), meta.get("name", "").casefold(), self._mod_json_id(folder)):
                    return _scmk_version_ok(meta.get("version", "0"), spec)
            return False

        def _need_text(self, other, spec):
            # the warning for a need not met; a mod that is there at a version that would do but switched itself off
            # says so (its own notice says why), not "install or update it"
            key = str(other).casefold()
            for m in self.mods.values():
                if key in (m.id.casefold(), m.name.casefold()) or (m.folder and key in (m.folder.casefold(), self._mod_json_id(m.folder))):
                    if not m.enabled and _scmk_version_ok(m.version, spec):
                        return scmk_t("w_needs_off", other=other)
                    break
            return scmk_t("w_needs", other=other, spec=spec or "").replace("  ", " ")

        def mod_version(self, name):
            key = str(name).casefold()
            for m in self.mods.values():
                if key in (m.id.casefold(), m.name.casefold()) or (m.folder and key in (m.folder.casefold(), self._mod_json_id(m.folder))):
                    return m.version if m.enabled else None
            for folder, meta in self.active_mods().items():
                if key in (folder.casefold(), meta.get("name", "").casefold(), self._mod_json_id(folder)):
                    return meta.get("version")
            return None

        # ---- the game ---------------------------------------------------
        def game_version(self):
            return str(getattr(renpy.config, "version", "") or "?")

        def version_ok(self, have, spec):
            return _scmk_version_ok(have, spec)

        def has_label(self, label):
            try:
                return renpy.has_label(label)
            except Exception:
                return False

        def has_replay(self, entry_id):
            # True if the game's gallery has this entry (for example content only some builds have)
            try:
                return any(e.get("id") == entry_id for e in renpy.store.REPLAY_MENU_DATA)
            except Exception:
                return False

        # ---- notices ----------------------------------------------------
        def _notice(self, text):
            if text not in self.notices:
                self.notices.append(text)
            if self._notified:
                try:
                    renpy.notify(text)
                except Exception:
                    pass

        def _show_notices(self, *args, **kwargs):
            # at the first screen: every notice in one list the player closes (later ones as a short notice)
            if self._notified:
                return "done"
            if not self._plain_checked:
                self._plain_checked = True
                try:
                    self._check_plain_mods()
                except Exception as e:
                    self.log("mods' mod.json not checked: {}".format(e))
            if not self.notices:
                return
            # the main menu (or a running game) clears screens shown before it: wait for it
            if not renpy.get_screen(SCMK_MAIN_MENU) and "hero" not in renpy.store.__dict__:
                return
            self._notified = True
            try:
                renpy.show_screen("scmk_notices")
                renpy.restart_interaction()
            except Exception:
                try:
                    renpy.notify("\n".join(self.notices[:3]))
                except Exception:
                    pass
            return "done"

        def log(self, msg):
            self.me.log(msg)

    scmk = SCMKKit()
    scmk.me = scmk.register("SCModKit", version=SCMK_VERSION, name="SC Mod Kit", author="gAmb1t")
    config.periodic_callbacks.append(_scmk_periodic)
    config.start_interact_callbacks.append(_scmk_on_interact)
    config.interact_callbacks.append(_scmk_on_restart)
    _scmk_interact_add(scmk._show_notices)
    _scmk_tick_add(scmk._show_notices)
    _scmk_interact_add(_scmk_every_tick)
