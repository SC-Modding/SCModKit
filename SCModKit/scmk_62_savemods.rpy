#=============================================================================
# scmk_62_savemods.rpy  (SC Mod Kit)
#=============================================================================
#
# A save's mods. Every save (the player's and the kit's) records which mods
# were on and their versions. A save whose mods differ from now is marked in
# the game's Save / Load list ("Mods changed", before its date), and loading it
# shows what's not installed, switched off or older, with "Load anyway" and
# "Cancel". It warns, never blocks. Saves made before this have no record and
# load as before.
#
# The record, in the save's json (docs/code/SAVE_RECORD.md):
#   "scmk_mods": {"format": 1, "mods": {key: {"name", "version", "folder"}}}
# key is the mod's mod.json "id", or its folder name when it has none. A mod
# matches by key or by folder, so one that gained a mod.json or moved to
# another folder still counts as the same mod.
#
# A mod added since the save, or a newer version of one, doesn't warn: the
# save loads, and mods handle their own newer versions.

init -900 python:

    import json as _scmk_sm_json
    import builtins as _scmk_sm_builtins

    # in Ren'Py's store dict is its RevertableDict; json gives the builtin one (a subclass check would miss it)
    _SCMK_SM_DICT = _scmk_sm_builtins.dict

    SCMK_SAVEMODS = {"now": None, "off": None, "cache": {}, "ok": None, "hooked": set(), "unknown": False}
    SCMK_SAVEMODS_FORMAT = 1

    def _scmk_save_mods_support():
        return getattr(renpy.store, "mod_support", None)

    def _scmk_save_mods_id(path):
        # the "id" of a mod folder's mod.json, or None (none, broken, or not a string)
        try:
            with open(_scmk_os.path.join(str(path), "mod.json"), "rb") as f:
                data = _scmk_sm_json.loads(f.read().decode("utf-8-sig"))
            i = data.get("id") if isinstance(data, _SCMK_SM_DICT) else None
            return i.strip() if isinstance(i, str) and i.strip() else None
        except Exception:
            return None

    def _scmk_save_mods_entries(folders):
        # {key: {"name", "version", "folder"}} of {folder: path}
        ms = _scmk_save_mods_support()
        out = {}
        for folder in sorted(folders):
            path = folders[folder]
            try:
                meta = dict(ms.metadata(path)) if ms is not None else {}
            except Exception:
                meta = {}
            version = meta.get("version") or ""
            if not version:
                for m in scmk.mods.values():
                    if m.folder == folder and m.version and m.version != "0":
                        version = str(m.version)
            key = _scmk_save_mods_id(path) or folder
            out[key] = {"name": meta.get("name") or folder, "version": version, "folder": folder}
        return out

    def scmk_save_mods_now():
        # the enabled mods (read once: they only change with a restart); {} without the game's mod list
        if SCMK_SAVEMODS["now"] is None:
            ms = _scmk_save_mods_support()
            SCMK_SAVEMODS["unknown"] = False
            try:
                SCMK_SAVEMODS["now"] = _scmk_save_mods_entries(dict(ms.active)) if ms is not None else {}
            except Exception as e:
                scmk.log("a save's mods: the enabled mods can't be read ({}); no save is checked or "
                         "recorded".format(e))
                SCMK_SAVEMODS["now"] = {}
                SCMK_SAVEMODS["unknown"] = True
        return dict(SCMK_SAVEMODS["now"])

    def scmk_save_mods_known():
        # False when the enabled mods can't be read: then every mod would look missing, so nothing is compared
        scmk_save_mods_now()
        return not SCMK_SAVEMODS.get("unknown")

    def scmk_save_mods_off():
        # the mods installed in mods/ but not enabled
        if SCMK_SAVEMODS["off"] is None:
            ms = _scmk_save_mods_support()
            try:
                active = set(ms.active) if ms is not None else set()
                found = dict(ms.discover()) if ms is not None and hasattr(ms, "discover") else {}
                SCMK_SAVEMODS["off"] = _scmk_save_mods_entries({f: p for f, p in found.items() if f not in active})
            except Exception as e:
                scmk.log("a save's mods: the installed mods can't be read ({})".format(e))
                SCMK_SAVEMODS["off"] = {}
        return dict(SCMK_SAVEMODS["off"])

    def _scmk_save_mods_find(key, entry, mods):
        # the entry of mods that is the same mod as (key, entry): by key, else by folder
        if key in mods:
            return mods[key]
        folder = entry.get("folder")
        for m in mods.values():
            if folder and m.get("folder") == folder:
                return m
        return None

    def _scmk_save_mods_vkey(v):
        # a version's order: its release part first, then a pre-release ("-beta.2") before its release, so
        # 1.0.0-beta.2 < 1.0.0 < 1.0.1; build data after "+" doesn't count (the needs' version_ok keeps its own rule)
        # only a known label makes a pre-release (dev < alpha < beta < rc); another suffix ("-hotfix", "-fix1") is a
        # release of its own, after the plain one when it has numbers
        v = str(v).split("+", 1)[0]
        release, _, suffix = v.partition("-")
        m = _scmk_re.match(r"(dev|alpha|a|beta|b|pre|rc|c)(?![a-z])", suffix.strip().lower())
        if m:
            rank = {"dev": 0, "alpha": 1, "a": 1, "beta": 2, "b": 2, "pre": 3, "rc": 3, "c": 3}[m.group(1)]
            return (_scmk_vtuple(release), 0, rank, _scmk_vtuple(suffix))
        return (_scmk_vtuple(release), 1, 0, _scmk_vtuple(suffix))

    def _scmk_save_mods_name(m):
        return str(m.get("name") or m.get("folder") or "?")

    def scmk_save_mods_diff(record, now, off):
        # {"missing": [entry], "off": [entry], "older": [(entry, now_version)]}, or None when nothing differs or the
        # record isn't one this kit knows (no record: a save from before; another format: a later kit's)
        if not isinstance(record, _SCMK_SM_DICT) or record.get("format") != SCMK_SAVEMODS_FORMAT:
            return None
        mods = record.get("mods")
        if not isinstance(mods, _SCMK_SM_DICT):
            return None
        missing, switched_off, older = [], [], []
        for key, entry in mods.items():
            if not isinstance(entry, _SCMK_SM_DICT):
                continue
            have = _scmk_save_mods_find(key, entry, now)
            if have is None:
                (switched_off if _scmk_save_mods_find(key, entry, off) is not None else missing).append(entry)
                continue
            saved_v, now_v = str(entry.get("version") or ""), str(have.get("version") or "")
            if saved_v and now_v and _scmk_vtuple(saved_v) and _scmk_vtuple(now_v) \
                    and _scmk_save_mods_vkey(now_v) < _scmk_save_mods_vkey(saved_v):
                older.append((entry, now_v))
        if not (missing or switched_off or older):
            return None
        by_name = lambda m: _scmk_save_mods_name(m).casefold()
        return {"missing": sorted(missing, key=by_name), "off": sorted(switched_off, key=by_name),
                "older": sorted(older, key=lambda p: by_name(p[0]))}

    def _scmk_save_mods_json(d):
        # every save gets the record (config.save_json_callbacks); none without the game's mod list
        if _scmk_save_mods_support() is None or not scmk_save_mods_known():
            return
        d["scmk_mods"] = {"format": SCMK_SAVEMODS_FORMAT, "mods": scmk_save_mods_now()}

    config.save_json_callbacks.append(_scmk_save_mods_json)

    # ---- the check of one save, the warning and the mark ---------------------------------
    SCMK_SAVEMODS_LINES = 8          # the warning lists this many mods, then "and N more"

    def scmk_save_mods_check(filename):
        # the diff of a save in the list (by its file name, "1-3"), or None: empty slot, same mods, no record
        try:
            mtime = renpy.slot_mtime(filename)
        except Exception:
            mtime = None
        if mtime is None or not scmk_save_mods_known():
            return None
        hit = SCMK_SAVEMODS["cache"].get(filename)
        if hit is not None and hit[0] == mtime:
            return hit[1]
        try:
            record = (renpy.slot_json(filename) or {}).get("scmk_mods")
            diff = scmk_save_mods_diff(record, scmk_save_mods_now(), scmk_save_mods_off())
        except Exception as e:
            scmk.log("a save's mods: {} can't be checked ({})".format(filename, e))
            diff = None
        SCMK_SAVEMODS["cache"][filename] = (mtime, diff)
        return diff

    def scmk_save_mods_lines(diff):
        # the warning's lines, one per mod (not installed, switched off, older), text tags escaped
        lines = []
        for m in diff.get("missing", []):
            lines.append(scmk_t("save_mods_missing", name=_scmk_save_mods_name(m),
                                version=str(m.get("version") or "")).strip())
        for m in diff.get("off", []):
            lines.append(scmk_t("save_mods_off", name=_scmk_save_mods_name(m)))
        for m, now_v in diff.get("older", []):
            lines.append(scmk_t("save_mods_older", name=_scmk_save_mods_name(m), saved=str(m.get("version") or ""),
                                now=now_v))
        lines = [l.replace("{", "{{") for l in lines]
        if len(lines) > SCMK_SAVEMODS_LINES:
            rest = len(lines) - SCMK_SAVEMODS_LINES
            lines = lines[:SCMK_SAVEMODS_LINES] + [scmk_t("save_mods_more", n=rest)]
        return lines

    def _scmk_save_mods_load(original, filename, *args, **kwargs):
        # every load goes through renpy.load (the list, F6, the game's own question): a save whose mods differ
        # shows the warning instead, once; "Load anyway" loads it
        if SCMK_SAVEMODS["ok"] == filename:
            SCMK_SAVEMODS["ok"] = None
            return original(filename, *args, **kwargs)
        if str(filename).startswith("_"):
            # Ren'Py's own saves (Shift+R's "_reload-1"): renamed right after this call, never the player's
            return original(filename, *args, **kwargs)
        diff = scmk_save_mods_check(filename)
        if diff is None:
            return original(filename, *args, **kwargs)
        scmk.log("a save's mods: {} was made with other mods, asking first".format(filename))
        renpy.show_screen("scmk_save_mods", filename=filename, diff=diff)
        renpy.restart_interaction()
        return None

    def scmk_save_mods_load_anyway(filename):
        renpy.hide_screen("scmk_save_mods")
        SCMK_SAVEMODS["ok"] = filename
        scmk.log("a save's mods: {} loaded anyway".format(filename))
        # the game's own FileLoad (as the kit's quick load): it catches a save that fails to load (the likeliest
        # here: a removed mod's things in it) and shows the game's message, instead of a crash window
        renpy.run(renpy.store.FileLoad(filename, confirm=False, slot=True))

    def _scmk_save_mods_time(original, name, *args, **kwargs):
        # the date on a save's card, with "Mods changed" before it when its mods differ; an empty slot stays empty
        out = original(name, *args, **kwargs)
        if not out:
            return out
        page = kwargs.get("page", args[2] if len(args) > 2 else None)
        slot = kwargs.get("slot", args[3] if len(args) > 3 else False)
        if slot:
            filename = str(name)
        else:
            if page is None:
                page = renpy.store.FileCurrentPage()
            filename = "{}-{}".format(page, name)
        if scmk_save_mods_check(filename) is None:
            return out
        # on the date's own line, before it: a second line would touch the card's delete button
        mark = scmk_t("save_mods_mark").replace("{", "{{")
        return u"{{color=#a8321e}}{}{{/color}}  ·  {}".format(mark, out)

    def _scmk_save_mods_live(owner, attr, fn):
        # True while fn is in the chain that is really installed on owner.attr (not replaced since by a mod
        # without the kit, or by the tests' stand-ins)
        chain = SCMK_CHAINS.get((id(owner), attr))
        try:
            installed = chain is not None and _scmk_inspect.getattr_static(owner, attr) is chain.installed
        except AttributeError:
            return False
        return installed and any(h.fn is fn and h.active for h in chain.hooks)

    def _scmk_save_mods_hook():
        # the two hooks, once each while they hold (the tests call it again once their stand-ins exist)
        for owner, attr, fn in ((renpy, "load", _scmk_save_mods_load),
                                (renpy.store, "FileTime", _scmk_save_mods_time)):
            if not hasattr(owner, attr) or _scmk_save_mods_live(owner, attr, fn):
                continue
            if scmk.me.wrap(owner, attr, fn):
                SCMK_SAVEMODS["hooked"].add(attr)

    _scmk_save_mods_hook()

screen scmk_save_mods(filename, diff):
    style_prefix "scmk"
    zorder 5000
    modal True

    key "K_ESCAPE" action Hide("scmk_save_mods")
    add Solid("#000c")

    frame:
        align (0.5, 0.5)
        xsize 1120
        background scmk_panel()
        padding (60, 50)
        vbox:
            spacing 14
            text scmk_t("save_mods_title") size 32 color "#ffc866"
            for _l in scmk_save_mods_lines(diff):
                text _l size 22 color "#e2d6c4" xsize 1000 substitute False
            text scmk_t("save_mods_note") size 18 color "#c9b9a4" xsize 1000
            null height 10
            hbox:
                spacing 24
                xalign 0.5
                use scmk_crash_button(scmk_t("save_mods_cancel"), Hide("scmk_save_mods"), True, 300)
                use scmk_crash_button(scmk_t("save_mods_load"), Function(scmk_save_mods_load_anyway, filename), False, 300)
