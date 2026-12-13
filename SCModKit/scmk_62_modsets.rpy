#=============================================================================
# scmk_62_modsets.rpy  (SC Mod Kit)
#=============================================================================
#
# Mod sets. On the kit's Game page a player saves the mods that are on now,
# with their kit settings, as a named set; switches to another set (the game
# restarts with those mods and settings); deletes one.
#
# The sets live in one small file beside the game's own list of enabled mods,
# mods/mod_sets.json, so other tools (SCModStore) can read it too
# (docs/code/MOD_SETS.md):
#   {"schema_version": 1, "sets": [{"name", "saved", "kit", "mods": [{"id",
#    "name", "version", "folder"}, ...] (in load order), "settings": {mod id:
#    {setting key: value}}}]}
# Fields the kit doesn't know are kept when it writes the file. A file it
# can't read is never overwritten: the next save keeps it aside first.
#
# Switching goes through the game's own apply (mod_support.apply, or
# SCModStore's replacement of it), never by writing enabled.json here, so the
# game's checks, or the store's, always run. The kit itself always stays on,
# and the kit's own Game page isn't part of a set (it's about this PC).

init -900 python:

    import json as _scmk_ms_json
    import re as _scmk_ms_re
    import builtins as _scmk_ms_builtins

    # in Ren'Py's store dict and list are its own revertable types; json gives the builtins, so check against those
    _SCMK_MS_DICT, _SCMK_MS_LIST = _scmk_ms_builtins.dict, _scmk_ms_builtins.list
    _SCMK_MS_SEQ = (_scmk_ms_builtins.list, _scmk_ms_builtins.tuple)

    _scmk_re_modsets_key = _scmk_ms_re.compile(r"[A-Za-z][A-Za-z0-9_]*\Z")

    SCMK_MODSETS_SCHEMA = 1
    SCMK_MODSETS_NAME_MAX = 40
    SCMK_MODSETS = {"kept": None}
    SCMK_MODSETS_KEEP_ON = ("SCModStore",)    # mod managers that stay on in a switch while they're on (by id or folder)
    SCMK_MODSETS_KINDS = ("toggle", "slider", "choice", "custom", "value")    # the page rows a set keeps

    def _scmk_modsets_support():
        return getattr(renpy.store, "mod_support", None)

    def scmk_modsets_path():
        # <mods>/mod_sets.json, or None without the game's mod list (mobile)
        ms = _scmk_modsets_support()
        root = getattr(ms, "root", None) if ms is not None else None
        if root is None:
            return None
        return _scmk_os.path.join(str(root), "mod_sets.json")

    def _scmk_modsets_empty():
        return {"schema_version": SCMK_MODSETS_SCHEMA, "sets": []}

    def scmk_modsets_read():
        # (data, "ok"), or (None, "broken") / (None, "newer") / (None, "none": no mod list). A missing file is empty.
        path = scmk_modsets_path()
        if path is None:
            return None, "none"
        if not _scmk_os.path.exists(path):
            return _scmk_modsets_empty(), "ok"
        try:
            with open(path, "rb") as f:
                data = _scmk_ms_json.loads(f.read().decode("utf-8-sig"))
        except Exception:
            return None, "broken"
        if not isinstance(data, _SCMK_MS_DICT):
            return None, "broken"
        schema = data.get("schema_version")
        if isinstance(schema, bool) or not isinstance(schema, int):
            return None, "broken"
        if schema > SCMK_MODSETS_SCHEMA:
            return None, "newer"
        if schema < 1 or not isinstance(data.get("sets", []), _SCMK_MS_LIST):
            return None, "broken"
        data.setdefault("sets", [])
        return data, "ok"

    def scmk_modsets_write(data):
        # the whole file at once (a temp file, then replaced); False when it can't be written
        path = scmk_modsets_path()
        if path is None:
            return False
        tmp = path + ".tmp"
        try:
            text = _scmk_ms_json.dumps(data, ensure_ascii=False, indent=2)
            with open(tmp, "w", encoding="utf-8") as f:
                f.write(text)
            _scmk_os.replace(tmp, path)
            return True
        except Exception as e:
            scmk.log("mod sets: {} can't be written ({})".format(path, e))
            try:
                if _scmk_os.path.exists(tmp):
                    _scmk_os.remove(tmp)
            except Exception:
                pass
            return False

    def _scmk_modsets_order():
        # the folders in enabled.json's order (the load order when SCModStore is installed)
        ms = _scmk_modsets_support()
        try:
            with open(_scmk_os.path.join(str(ms.root), "enabled.json"), "rb") as f:
                names = _scmk_ms_json.loads(f.read().decode("utf-8-sig"))
            return [n for n in names if isinstance(n, str)] if isinstance(names, _SCMK_MS_LIST) else []
        except Exception:
            return []

    def scmk_modsets_current():
        # [{"id", "name", "version", "folder"}] of the enabled mods, in enabled.json's order (others after, A to Z)
        now = scmk_save_mods_now()
        by_folder = dict((e["folder"], (key, e)) for key, e in now.items())
        order = [f for f in _scmk_modsets_order() if f in by_folder]
        order += sorted((f for f in by_folder if f not in order), key=lambda f: (f.casefold(), f))
        out = []
        for folder in order:
            key, e = by_folder[folder]
            out.append({"id": key, "name": e.get("name") or folder, "version": e.get("version") or "",
                        "folder": folder})
        return out

    def _scmk_modsets_plain(v, depth=0):
        # (True, v) for plain JSON (Ren'Py's own lists and dicts count), else (False, None)
        if v is None or isinstance(v, (bool, str)):
            return True, v
        if isinstance(v, int):
            return True, int(v)
        if isinstance(v, float):
            return (v == v and v not in (float("inf"), float("-inf"))), v
        if depth > 8:
            return False, None
        if isinstance(v, _SCMK_MS_SEQ):
            out = []
            for x in v:
                ok, x = _scmk_modsets_plain(x, depth + 1)
                if not ok:
                    return False, None
                out.append(x)
            return True, out
        if isinstance(v, _SCMK_MS_DICT):
            out = {}
            for key, x in v.items():
                ok, x = _scmk_modsets_plain(x, depth + 1)
                if not ok or not isinstance(key, str):
                    return False, None
                out[key] = x
            return True, out
        return False, None

    def _scmk_modsets_mod_key(m):
        # a kit mod's key in a set: the same id its entry in "mods" has (its mod.json id, else its folder), so tools
        # can match settings to mods; its register id when its folder isn't known
        for key, e in scmk_save_mods_now().items():
            if m.folder and e.get("folder") == m.folder:
                return key
        return m.id

    def _scmk_modsets_owner(mod_id):
        # the kit mod loaded now that a set's settings key names (by mods-list id, folder or register id), or None
        for key, e in scmk_save_mods_now().items():
            if key == mod_id:
                found = [m for m in scmk.mods.values() if m.folder and m.folder == e.get("folder")]
                if found:
                    return found[0]
        return scmk.mods.get(mod_id) or next((m for m in scmk.mods.values() if m.folder == mod_id), None)

    def scmk_modsets_settings():
        # {mod id: {key: value}} of every enabled kit mod's page but the kit's own, by its id in the set's "mods"
        out = {}
        for m in scmk.mods.values():
            if m is scmk.me or not m.enabled or m.page is None:
                continue
            values = {}
            for it in m.page.items:
                if it.key is None or it.kind not in SCMK_MODSETS_KINDS:
                    continue
                ok, v = _scmk_modsets_plain(m.page.get(it.key))
                if not ok:
                    scmk.log("mod sets: {} of {} isn't kept (not a plain value)".format(it.key, m.id))
                elif v is not None:
                    values[it.key] = v
            if values:
                out[_scmk_modsets_mod_key(m)] = values
        return out

    def scmk_modsets_name(text):
        # the name trimmed and cut to 40 characters, or None when nothing is left
        if not isinstance(text, str):
            return None
        text = text.strip()[:SCMK_MODSETS_NAME_MAX].strip()
        return text or None

    def _scmk_modsets_named(s, name):
        return (isinstance(s, _SCMK_MS_DICT) and isinstance(s.get("name"), str)
                and s["name"].casefold() == name.casefold())

    def scmk_modsets_save(name):
        # saves the mods on now and their settings under name (a set with that name is replaced, in its place)
        SCMK_MODSETS["kept"] = None
        name = scmk_modsets_name(name)
        path = scmk_modsets_path()
        if name is None or path is None:
            return False
        data, state = scmk_modsets_read()
        if state == "newer":
            scmk.log("mod sets: {} was written by a newer version; not changed".format(path))
            return False
        if state == "broken":
            kept = "mod_sets.broken-{}.json".format(_scmk_time.strftime("%Y%m%d-%H%M%S"))
            try:
                _scmk_os.replace(path, _scmk_os.path.join(_scmk_os.path.dirname(path), kept))
            except Exception as e:
                scmk.log("mod sets: the unreadable {} can't be kept aside ({}); not changed".format(path, e))
                return False
            scmk.log("mod sets: the unreadable file was kept as " + kept)
            SCMK_MODSETS["kept"] = kept
            data = _scmk_modsets_empty()
        entry = {"name": name, "saved": _scmk_time.strftime("%Y-%m-%dT%H:%M:%S"), "kit": str(scmk.version),
                 "mods": scmk_modsets_current(), "settings": scmk_modsets_settings()}
        sets = data["sets"]
        for i, s in enumerate(sets):
            if _scmk_modsets_named(s, name):
                sets[i] = entry
                break
        else:
            sets.append(entry)
        if not scmk_modsets_write(data):
            return False
        scmk.log("mod sets: saved {!r} ({} mods)".format(name, len(entry["mods"])))
        return True

    def scmk_modsets_delete(name):
        data, state = scmk_modsets_read()
        if state != "ok" or not isinstance(name, str):
            return False
        keep = [s for s in data["sets"] if not _scmk_modsets_named(s, name)]
        if len(keep) == len(data["sets"]):
            return False
        data["sets"] = keep
        ok = scmk_modsets_write(data)
        if ok:
            scmk.log("mod sets: deleted {!r}".format(name))
        return ok

    def scmk_modsets_find(name):
        # the set named so (any case), or None
        data, state = scmk_modsets_read()
        if state != "ok":
            return None
        return next((s for s in data["sets"] if _scmk_modsets_named(s, name)), None)

    def _scmk_modsets_kit_folder(installed):
        return scmk.me.folder or (installed.get(scmk.me.id) or {}).get("folder") or "SCModKit"

    def scmk_modsets_resolve(entry):
        # (folders, missing): the installed folders of the set's mods in its order (by id, else by folder), the
        # kit's own always included; the set's mods that aren't installed
        installed = scmk_save_mods_off()
        installed.update(scmk_save_mods_now())
        folders, missing = [], []
        mods = entry.get("mods") if isinstance(entry, _SCMK_MS_DICT) else None
        for m in mods if isinstance(mods, _SCMK_MS_LIST) else []:
            if not isinstance(m, _SCMK_MS_DICT):
                continue
            key = m.get("id") if isinstance(m.get("id"), str) and m.get("id") else m.get("folder")
            have = _scmk_save_mods_find(key, m, installed) if isinstance(key, str) else None
            if have is None:
                missing.append(m)
            elif have["folder"] not in folders:
                folders.append(have["folder"])
        kit = _scmk_modsets_kit_folder(installed)
        if kit not in folders:
            folders.append(kit)
        # a mod manager that's on now stays on (switching SCModStore off from a set would leave its start-up hook
        # behind with nothing to say why); one that's installed but off isn't switched on
        for key, e in sorted(scmk_save_mods_now().items()):
            if (key in SCMK_MODSETS_KEEP_ON or e.get("folder") in SCMK_MODSETS_KEEP_ON) and e["folder"] not in folders:
                folders.append(e["folder"])
        return folders, missing

    def scmk_modsets_list():
        # [{"name", "on_now", "missing"}] of the sets with a name, in the file's order
        data, state = scmk_modsets_read()
        if state != "ok":
            return []
        ms = _scmk_modsets_support()
        active = set(ms.active) if ms is not None else set()
        out = []
        for s in data["sets"]:
            if not isinstance(s, _SCMK_MS_DICT) or not isinstance(s.get("name"), str):
                continue
            folders, missing = scmk_modsets_resolve(s)
            out.append({"name": s["name"], "on_now": set(folders) == active and _scmk_modsets_same_settings(s),
                        "missing": len(missing)})
        return out

    def scmk_modsets_note():
        # the row's line under "Save a set": the file is newer, can't be read, or holds no set yet; None with sets
        state = scmk_modsets_read()[1]
        if state == "newer":
            return scmk_t("sets_newer")
        if state == "broken":
            return scmk_t("sets_broken")
        if not scmk_modsets_list():
            return scmk_t("sets_none")
        return None

    def _scmk_modsets_same_settings(s):
        # do the set's settings match the values now? (keys no mod on now declares don't count)
        declared = _scmk_modsets_declared()
        settings = s.get("settings") if isinstance(s.get("settings"), _SCMK_MS_DICT) else {}
        for values in settings.values():
            if not isinstance(values, _SCMK_MS_DICT):
                continue
            for key, v in values.items():
                item = declared.get(key)
                if item is not None and scmk_get(key, item.default) != v:
                    return False
        return True

    # ---- switching ------------------------------------------------------------------------
    def _scmk_modsets_key_ok(key):
        # a setting key a set may write: a plain name, not the kit's own (scmk_...) and not private (_...)
        return (isinstance(key, str) and _scmk_re_modsets_key.match(key) is not None
                and not key.startswith("scmk_"))

    def _scmk_modsets_option(item, value):
        # (True, the choice's own option value) for value (a JSON list stands for a tuple), else (False, None)
        ok, plain = _scmk_modsets_plain(value)
        if not ok:
            return False, None
        for v, _label in item.options:
            same, pv = _scmk_modsets_plain(v)
            if same and pv == plain and type(pv) is type(plain):
                return True, v
        return False, None

    def _scmk_modsets_value_ok(item, value):
        # can this page row take value?
        if item.kind == "toggle":
            return isinstance(value, bool)
        if item.kind == "slider":
            # a whole-number slider (whole lo and step, as its row rounds) takes whole numbers only
            whole = isinstance(item.step, int) and isinstance(item.lo, int)
            return (isinstance(value, (int, float)) and not isinstance(value, bool)
                    and (isinstance(value, int) or not whole) and item.lo <= value <= item.hi)
        if item.kind == "choice":
            return _scmk_modsets_option(item, value)[0]
        return item.kind in ("custom", "value")

    def _scmk_modsets_declared():
        # {key: page row} of every enabled kit mod's page
        out = {}
        for m in scmk.mods.values():
            if not m.enabled or m.page is None:
                continue
            for it in m.page.items:
                if it.key is not None and it.kind in SCMK_MODSETS_KINDS:
                    out.setdefault(it.key, it)
        return out

    def _scmk_modsets_put_back(old):
        for key, v in old.items():
            setattr(persistent, key, v)

    def _scmk_modsets_cancel(old, why):
        _scmk_modsets_put_back(old)
        persistent.scmk_modset_undo = None
        renpy.save_persistent()
        scmk.log("mod sets: the mods weren't switched ({}); the settings were put back".format(why))

    def scmk_modsets_switch(name):
        # writes the set's settings (the old values kept), then the game's own apply, which restarts the game.
        # Ren'Py's restart is an exception (one of renpy.game.CONTROL_EXCEPTIONS) and always passes through. If the
        # apply returns (SCModStore refusing, the game unable to write its list) or fails, the settings go back.
        s = scmk_modsets_find(name)
        ms = _scmk_modsets_support()
        if s is None or ms is None:
            scmk.log("mod sets: no set {!r} to switch to".format(name))
            return
        folders, missing = scmk_modsets_resolve(s)
        mods = s.get("mods") if isinstance(s.get("mods"), _SCMK_MS_LIST) else []
        on_ids = set(folders) | set(m.get("id") for m in mods if isinstance(m, _SCMK_MS_DICT) and m not in missing)
        on_ids |= set(key for key, e in scmk_save_mods_now().items() if e.get("folder") in folders)
        on_ids |= set(m.id for m in scmk.mods.values() if m.folder in folders)
        declared = _scmk_modsets_declared()
        settings = s.get("settings") if isinstance(s.get("settings"), _SCMK_MS_DICT) else {}
        old = {}
        for mod_id, values in settings.items():
            if mod_id not in on_ids or not isinstance(values, _SCMK_MS_DICT):
                continue
            owner = _scmk_modsets_owner(mod_id)
            if owner is scmk.me:
                scmk.log("mod sets: the kit's own settings aren't part of a set; {} skipped".format(mod_id))
                continue
            # a mod loaded now: only keys its own page declares; one the set turns on: checked at the next start
            own = None
            if owner is not None:
                own = dict((it.key, it) for it in (owner.page.items if owner.page is not None else [])
                           if it.key is not None and it.kind in SCMK_MODSETS_KINDS)
            for key, v in values.items():
                ok, v = _scmk_modsets_plain(v)
                item = own.get(key) if own is not None else declared.get(key)
                if (not _scmk_modsets_key_ok(key) or not ok or v is None
                        or (own is not None and item is None)
                        or (item is not None and not _scmk_modsets_value_ok(item, v))):
                    scmk.log("mod sets: {} of {} not written".format(key, mod_id))
                    continue
                if item is not None and item.kind == "choice":
                    v = _scmk_modsets_option(item, v)[1]      # the option itself (a tuple, not the JSON list)
                if key not in old:
                    old[key] = getattr(persistent, key, None)
                setattr(persistent, key, v)
        persistent.scmk_modset_undo = {"name": s["name"], "old": old}
        renpy.save_persistent()
        scmk.log("mod sets: switching to {!r}: {}{}".format(
            s["name"], ", ".join(folders),
            "; not installed: " + ", ".join(str(m.get("id") or m.get("folder")) for m in missing) if missing else ""))
        # Ren'Py's notify calls config.notify: watched during the apply, so the game's own notice (it couldn't write
        # its list) isn't replaced by the kit's
        told, notify = [], getattr(renpy.config, "notify", None)
        if notify is not None:
            renpy.config.notify = lambda message: (told.append(message), notify(message))
        try:
            ms.apply(set(folders))
        except renpy.game.CONTROL_EXCEPTIONS:
            raise                       # the restart
        except Exception as e:
            _scmk_modsets_cancel(old, "the apply failed: {}".format(e))
            raise
        finally:
            if notify is not None:
                renpy.config.notify = notify
        # still here: the game didn't restart
        _scmk_modsets_cancel(old, "no restart")
        if not told:
            renpy.notify(scmk_t("sets_refused"))

    def _scmk_modsets_next_start():
        # after a switch: a written key no loaded mod declares, or a value its row can't take, goes back
        undo = persistent.scmk_modset_undo
        if not isinstance(undo, _SCMK_MS_DICT):
            return
        declared = _scmk_modsets_declared()
        old = undo.get("old") if isinstance(undo.get("old"), _SCMK_MS_DICT) else {}
        for key, v in old.items():
            if not _scmk_modsets_key_ok(key):
                continue
            item = declared.get(key)
            now = getattr(persistent, key, None)
            if item is None or (now is not None and not _scmk_modsets_value_ok(item, now)):
                setattr(persistent, key, v)
                scmk.log("mod sets: {} put back (no mod on now takes {!r})".format(key, now))
        persistent.scmk_modset_undo = None
        renpy.save_persistent()
        scmk.log("mod sets: switched to {!r}".format(undo.get("name")))

    # ---- the Game page's section and its dialogs ---------------------------------------------
    SCMK_MODSETS["typed"] = ""          # the name dialog's text
    SCMK_MODSETS_LINES = 8              # the switch dialog lists this many missing mods, then "and N more"

    def scmk_modsets_esc(text):
        # a name or line shown with substitute False: only text tags need escaping
        return str(text).replace("{", "{{")

    def scmk_modsets_missing_lines(missing):
        lines = [scmk_t("sets_missing", name=str(m.get("name") or m.get("id") or m.get("folder") or "?"),
                        version=str(m.get("version") or "")).strip() for m in missing]
        lines = [scmk_modsets_esc(l) for l in lines]
        if len(lines) > SCMK_MODSETS_LINES:
            rest = len(lines) - SCMK_MODSETS_LINES
            lines = lines[:SCMK_MODSETS_LINES] + [scmk_t("save_mods_more", n=rest)]
        return lines

    def scmk_modsets_ask_name():
        SCMK_MODSETS["typed"] = ""
        renpy.show_screen("scmk_modsets_name")
        renpy.restart_interaction()

    def scmk_modsets_save_typed():
        name = scmk_modsets_name(SCMK_MODSETS["typed"])
        if name is None:
            return
        ok = scmk_modsets_save(name)
        renpy.hide_screen("scmk_modsets_name")
        if SCMK_MODSETS["kept"] and not ok:
            # kept aside, then the new file couldn't be written: both
            renpy.notify(scmk_t("sets_kept", file=SCMK_MODSETS["kept"]) + "\n" + scmk_t("sets_not_saved"))
        elif SCMK_MODSETS["kept"]:
            renpy.notify(scmk_t("sets_kept", file=SCMK_MODSETS["kept"]))
        elif not ok:
            renpy.notify(scmk_t("sets_not_saved"))
        renpy.restart_interaction()

    def scmk_modsets_ask(kind, name):
        renpy.show_screen("scmk_modsets_confirm", kind=kind, name=name)
        renpy.restart_interaction()

    def scmk_modsets_confirmed(kind, name):
        renpy.hide_screen("scmk_modsets_confirm")
        if kind == "delete":
            scmk_modsets_delete(name)
            renpy.restart_interaction()
        else:
            scmk_modsets_switch(name)

    def scmk_modsets_missing_of(name):
        s = scmk_modsets_find(name)
        return scmk_modsets_resolve(s)[1] if s is not None else []

init 1001 python:
    # when the game starts, after every mod's init code (SC Motion declares rows at init 9999), so their pages exist
    def _scmk_modsets_next_start_safe():
        try:
            _scmk_modsets_next_start()
        except Exception as e:
            scmk.log("mod sets: the check after a switch failed ({})".format(e))

    config.start_callbacks.append(_scmk_modsets_next_start_safe)

screen scmk_modsets_row(page, item, width):
    style_prefix "scmk"
    $ _sets_state = scmk_modsets_read()[1]
    $ _sets = scmk_modsets_list()
    vbox:
        spacing 6
        if _sets_state == "newer":
            text scmk_t("sets_newer") size 16 color "#e0846a" xsize width
        else:
            textbutton scmk_t("sets_save") action Function(scmk_modsets_ask_name) text_size 20
        $ _sets_note = scmk_modsets_note()
        if _sets_note and _sets_state != "newer":
            text _sets_note size 16 color "#8a7f70" xsize width
        for _s in _sets:
            frame:
                xsize width
                padding (26, 9, 20, 9)
                background scmk_art_frame("row_normal")
                hbox:
                    spacing 14
                    frame:
                        background None
                        padding (0, 0)
                        xsize int(width * 0.42)
                        yalign 0.5
                        text scmk_modsets_esc(_s["name"]) size 20 color "#e2d6c4" substitute False xsize int(width * 0.42) language "anywhere"
                    frame:
                        background None
                        padding (0, 0)
                        xsize 90
                        yalign 0.5
                        if _s["on_now"]:
                            text scmk_t("sets_on_now") size 16 color "#ffc866"
                        else:
                            null height 1      # an empty frame would stretch to fill the page
                    textbutton scmk_t("sets_switch") action Function(scmk_modsets_ask, "switch", _s["name"]) sensitive (not _s["on_now"]) text_size 17 yalign 0.5
                    textbutton scmk_t("sets_delete") action Function(scmk_modsets_ask, "delete", _s["name"]) text_size 17 yalign 0.5

screen scmk_modsets_name():
    style_prefix "scmk"
    zorder 5000
    modal True

    key "K_ESCAPE" action Hide("scmk_modsets_name")
    key "K_RETURN" action Function(scmk_modsets_save_typed)
    key "K_KP_ENTER" action Function(scmk_modsets_save_typed)
    add Solid("#000c")

    frame:
        align (0.5, 0.5)
        xsize 900
        background scmk_panel()
        padding (60, 50)
        vbox:
            spacing 14
            text scmk_t("sets_name_title") size 32 color "#ffc866"
            frame:
                xsize 780
                padding (20, 10)
                background scmk_art_frame("row_normal")
                input value DictInputValue(SCMK_MODSETS, "typed", default=True, returnable=False) length SCMK_MODSETS_NAME_MAX size 24 color "#ffc866" copypaste True xsize 740
            text scmk_t("sets_name_note") size 18 color "#c9b9a4" xsize 780
            null height 10
            hbox:
                spacing 24
                xalign 0.5
                use scmk_crash_button(scmk_t("sets_save_ok"), If(scmk_modsets_name(SCMK_MODSETS["typed"]) is not None, Function(scmk_modsets_save_typed)), True, 260)
                use scmk_crash_button(scmk_t("sets_cancel"), Hide("scmk_modsets_name"), False, 260)

screen scmk_modsets_confirm(kind, name):
    style_prefix "scmk"
    zorder 5000
    modal True

    key "K_ESCAPE" action Hide("scmk_modsets_confirm")
    add Solid("#000c")

    frame:
        align (0.5, 0.5)
        xsize 1120
        background scmk_panel()
        padding (60, 50)
        vbox:
            spacing 14
            if kind == "switch":
                text scmk_t("sets_switch_title", name=scmk_modsets_esc(name)) size 32 color "#ffc866" substitute False xsize 1000
                for _l in scmk_modsets_missing_lines(scmk_modsets_missing_of(name)):
                    text _l size 22 color "#e2d6c4" xsize 1000 substitute False
                text scmk_t("sets_switch_note") size 18 color "#c9b9a4" xsize 1000
            else:
                text scmk_t("sets_delete_title", name=scmk_modsets_esc(name)) size 32 color "#ffc866" substitute False xsize 1000
            null height 10
            hbox:
                spacing 24
                xalign 0.5
                use scmk_crash_button(scmk_t("sets_cancel"), Hide("scmk_modsets_confirm"), True, 300)
                use scmk_crash_button(scmk_t("sets_switch_ok" if kind == "switch" else "sets_delete"), Function(scmk_modsets_confirmed, kind, name), False, 400)
