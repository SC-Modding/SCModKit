#=============================================================================
# scmk_70_datamods.rpy  (SC Mod Kit)
#=============================================================================
#
# Mods without code. A mod folder with a file named scmk.json is read by the
# kit: no .rpy needed. The file can hold
#
#   "game", "needs"   the game versions it is made for, the mods it needs
#   "title"           the title of its page in the kit window
#   "settings"        switches, sliders, choices, headings and notes on that page
#   "pictures"        a picture pack: assets/<folder>/images/... replaces images/...
#   "texts"           changes to the game's own texts, per language
#   "numbers"         new values for the game's numbers (from the game index)
#   "rules"           "when X happens, change Y": after an orgasm, add stamina
#   "statuses"        statuses of the mod's own (icon, turns, what they do each turn)
#   "skills"          skills in the heroine's battle menus (cost, target, what they do)
#   "scenes"          whole new sex events, made of the game's pictures by reference (MOD.scene)
#
# The full guides are docs/nocode/NUMBERS_AND_RULES.md and SKILLS_AND_STATUSES.md, with examples. A mistake
# in the file is shown to the mod's author in plain words with its line, in
# the mod's log; the player sees a short notice, and that mod stays off.
#
# The checker (scmk_json_check) is plain Python with no Ren'Py in it, so the
# in-game Mod Maker, SC Mod Studio and the self-tests use the very same one.

## api-section: Mods and the game
## api: scmk.mod_json_check(text) -> (data, errors)
## Checks the text of a `mod.json`. Returns the data (None if it can't be read) and a list of mistakes in plain words. A file with `"schema_version": 1` (SCModStore's and the kit's shared format) needs `id`, `name`, `version` and `author`; `game` and `needs` (`{"OtherModId": ">=1.0"}`, `"SCModKit"` included) are ranges: `>=`, `>`, `<=`, `<`, `==`, `!=`, joined by commas; a bare version means `>=`, an empty one any. Versions are digits and dots. Keys it doesn't know are fine. A file without `schema_version` (an older mod) only needs to be an object. SC Mod Studio uses the same check. (Also there as `scmk_mod_json_check`.)

init -901 python:

    # mod.json, the file SCModStore and the kit both read (issue #1, schema 1). Plain Python, no Ren'Py and nothing
    # from the kit (it runs before the kit's core, which uses it), so SC Mod Studio's sidecar loads it as it is.
    import builtins as _scmk_mj_builtins
    import json as _scmk_mj_json

    # Ren'Py's store names its revertable classes dict and list: a json.loads result is the plain ones
    _SCMK_MJ_DICT = _scmk_mj_builtins.dict
    import re as _scmk_mj_re

    _SCMK_MJ_ID = _scmk_mj_re.compile(r"^[A-Za-z0-9_\-]+$")
    _SCMK_MJ_VERSION = _scmk_mj_re.compile(r"^\d+(\.\d+)*$")
    _SCMK_MJ_PART = _scmk_mj_re.compile(r"^(>=|<=|==|!=|>|<)?\s*(\S+)$")

    def scmk_mod_json_range_ok(spec):
        # ">=0.8,<1", "0.15" (>=), "" (any): True if the kit and SCModStore can read it
        if not isinstance(spec, str):
            return False
        if not spec.strip():
            return True
        for part in spec.split(","):
            m = _SCMK_MJ_PART.match(part.strip())
            if not m or not _SCMK_MJ_VERSION.match(m.group(2)):
                return False
        return True

    def scmk_mod_json_check(text):
        # (data, errors): data None if it isn't JSON; errors in plain words, for the mod's author
        if isinstance(text, bytes):
            text = text.decode("utf-8", "replace")
        text = text.lstrip("﻿")
        try:
            data = _scmk_mj_json.loads(text)
        except ValueError as e:
            return None, ["it isn't valid JSON ({})".format(e)]
        if not isinstance(data, _SCMK_MJ_DICT):
            return data, ["it must be an object: {...}"]
        errors = []
        schema = data.get("schema_version", 0)
        if not isinstance(schema, int) or isinstance(schema, bool) or schema < 0:
            return data, ["\"schema_version\" must be a whole number, like 1"]
        if schema < 1:
            return data, []
        for k in ("id", "name", "version", "author"):
            if not isinstance(data.get(k), str) or not data.get(k).strip():
                errors.append("\"{}\" is missing (a schema 1 file needs id, name, version and author)".format(k))
        if isinstance(data.get("id"), str) and data["id"].strip() and not _SCMK_MJ_ID.match(data["id"]):
            errors.append("\"id\" may only use letters, digits, _ and - (no spaces): {}".format(data["id"]))
        if isinstance(data.get("version"), str) and data["version"].strip() and not _SCMK_MJ_VERSION.match(data["version"]):
            errors.append("\"version\" is digits and dots only, like 1.2.0 (no -beta): {}".format(data["version"]))
        if "game" in data and not scmk_mod_json_range_ok(data["game"]):
            errors.append("\"game\" must be a range like \">=0.15\": {}".format(data["game"]))
        if "needs" in data:
            needs = data["needs"]
            if not isinstance(needs, _SCMK_MJ_DICT):
                errors.append("\"needs\" must look like {\"OtherModId\": \">=1.0\"}")
            else:
                for other, spec in needs.items():
                    if not _SCMK_MJ_ID.match(str(other)):
                        errors.append("\"needs\": \"{}\" is not a mod id (letters, digits, _ and -)".format(other))
                    elif not scmk_mod_json_range_ok(spec):
                        errors.append("\"needs\": \"{}\" must be a range like \">=1.0\": {}".format(other, spec))
        return data, errors

## api-section: Data mods (scmk.json)
## api: scmk.json_check(text, known_events=None, known_statuses=None) -> (data, errors)
## Checks the text of an `scmk.json`. Returns the data (None if it can't be read) and a list of mistakes in plain words, each with its line when known. With `known_statuses` (all status keys there are, like `scmk_known_statuses()` in the game), a status named but not there is a mistake too. The kit, the in-game Mod Maker and the desktop app all use it. (Also there as `scmk_json_check`, for the desktop app.)

init -900 python:

    import json as _scmk_json
    import builtins as _scmk_builtins

    # Ren'Py's store has its own dict and list (they follow rollback); what json reads is Python's own
    _scmk_bdict = _scmk_builtins.dict
    _scmk_blist = _scmk_builtins.list

    # ---- the checker and the Mod Maker's forms (no Ren'Py below this line, until "end of the checker") ----
    SCMK_DATA_EVENTS = ("game_start", "game_load", "map", "new_day", "battle_start", "battle_end",
                        "status_gained", "orgasm")
    SCMK_DATA_EFFECTS = ("set", "add", "sub", "mult", "give_status", "notify", "start_scene")
    SCMK_DATA_TOP = ("kit", "game", "needs", "title", "settings", "pictures", "texts", "numbers", "rules", "statuses",
                     "skills", "scenes")
    SCMK_DATA_STATUS = ("key", "icon", "turns", "infinite", "stats", "group", "battle_only", "every_turn", "tooltip", "short")
    SCMK_DATA_SKILL = ("key", "name", "tooltip", "menu", "cost", "cost_type", "target", "cutin", "icon", "not_while",
                       "does", "message")
    SCMK_DATA_KINDS = ("toggle", "slider", "choice", "section", "note")

    def _scmk_json_line(text, needle):
        # the line of the first `needle` in the text, or None
        i = text.find(needle)
        return text.count("\n", 0, i) + 1 if i >= 0 else None

    def _scmk_json_syntax(e):
        # a json error in plain words
        msg = e.msg
        plain = {
            "Expecting ',' delimiter": "a comma is missing (between two entries, after a value)",
            "Expecting property name enclosed in double quotes": "a name must be in \"double quotes\", or there is one comma too many before a } or ]",
            "Expecting value": "a value is missing or not valid (texts need \"double quotes\", yes/no is true/false, and no comma before } or ])",
            "Expecting ':' delimiter": "a : is missing after a name",
            "Unterminated string starting at": "a text has no closing \"",
            "Extra data": "there is more after the end of the file's last }",
            "Invalid control character at": "a text runs over two lines; keep it on one line",
        }.get(msg, msg)
        return "line {}: {}".format(e.lineno, plain)

    def _scmk_is_text(v):
        # a text, or a text per language {"en": "...", "ru": "..."}
        if isinstance(v, str):
            return True
        return isinstance(v, _scmk_bdict) and v and all(isinstance(k, str) and isinstance(x, str) for k, x in v.items())

    def _scmk_is_num(v):
        return isinstance(v, (int, float)) and not isinstance(v, bool)

    SCMK_PIC_EDIT_KEYS = ("tint", "brightness", "saturation", "contrast", "opacity", "flip", "crop", "layer", "layer_opacity")
    SCMK_PIC_FLIPS = ("horizontal", "vertical", "both")

    def scmk_check_picture_edits(edits):
        # [mistakes in plain words] of one picture's edits (scmk.json "pictures" > "edit", and MOD.edit_picture)
        import re as _re
        out = []
        for k, v in edits.items():
            num = isinstance(v, (int, float)) and not isinstance(v, bool)
            if k not in SCMK_PIC_EDIT_KEYS:
                out.append("unknown edit \"{}\" (edits: {})".format(k, ", ".join(SCMK_PIC_EDIT_KEYS)))
            elif k == "tint" and not (isinstance(v, str) and _re.match(r"^#?([0-9a-fA-F]{3}|[0-9a-fA-F]{6})$", v)):
                out.append("\"tint\" is a colour like \"#80a0ff\"")
            elif k == "flip" and v not in SCMK_PIC_FLIPS:
                out.append("\"flip\" is \"horizontal\", \"vertical\" or \"both\"")
            elif k == "crop" and not (isinstance(v, (_scmk_blist, tuple)) and len(v) == 4
                                      and all(isinstance(n, int) and not isinstance(n, bool) and n >= 0 for n in v)
                                      and v[2] > 0 and v[3] > 0):
                out.append("\"crop\" is [x, y, width, height] in whole pixels")
            elif k == "layer" and not (isinstance(v, str) and v):
                out.append("\"layer\" is the name of a picture of yours")
            elif k in ("brightness", "saturation", "contrast", "opacity", "layer_opacity") and not num:
                out.append("\"{}\" is a number".format(k))
            elif k == "brightness" and not -1 <= v <= 1:
                out.append("\"brightness\" goes from -1 to 1 (0: as it is)")
            elif k in ("saturation", "contrast") and not 0 <= v <= 3:
                out.append("\"{}\" goes from 0 to 3 (1: as it is)".format(k))
            elif k in ("opacity", "layer_opacity") and not 0 <= v <= 1:
                out.append("\"{}\" goes from 0 to 1".format(k))
        return out

    def scmk_json_check(text, known_events=None, known_statuses=None, own_prefix=None):
        # known_statuses: every status key the game and the other mods have (in the game); own_prefix: this mod's
        # "<id>_" (the desktop app, which can't see the game): a status key named but not there is a mistake
        events = tuple(known_events or SCMK_DATA_EVENTS)
        errors = []
        try:
            data = _scmk_json.loads(text)
        except ValueError as e:
            return None, [_scmk_json_syntax(e)] if hasattr(e, "lineno") else ["the file can't be read: {}".format(e)]
        if not isinstance(data, _scmk_bdict):
            return None, ["line 1: the file must start with { and end with }"]

        def err(where, msg, needle=None):
            line = _scmk_json_line(text, needle) if needle else None
            errors.append("{}{}: {}".format("line {}, ".format(line) if line else "", where, msg))

        for k in data:
            if k.startswith("_"):
                continue                    # "_comment" and the like: notes for people
            if k in ("version", "name", "author"):
                err(k, "\"{}\" goes in mod.json, not in scmk.json".format(k), '"{}"'.format(k))
            elif k not in SCMK_DATA_TOP:
                err(k, "unknown part \"{}\". Parts: {}".format(k, ", ".join(SCMK_DATA_TOP)), '"{}"'.format(k))

        for k in ("game", "kit", "title"):
            if k in data and not (_scmk_is_text(data[k]) if k == "title" else isinstance(data[k], str)):
                err(k, "must be a text in \"double quotes\"", '"{}"'.format(k))
        if "needs" in data and not (isinstance(data["needs"], _scmk_bdict) and all(isinstance(v, str) for v in data["needs"].values())):
            err("needs", "must look like {\"Other Mod\": \">=1.0\"}", '"needs"')

        # settings
        keys = {}
        settings = data.get("settings", [])
        if not isinstance(settings, _scmk_blist):
            err("settings", "must be a list: [ {...}, {...} ]", '"settings"')
            settings = []
        for n, it in enumerate(settings, 1):
            where = "settings, row {}".format(n)
            if not isinstance(it, _scmk_bdict):
                err(where, "each row is { ... }")
                continue
            kinds = [k for k in SCMK_DATA_KINDS if k in it]
            if len(kinds) != 1:
                err(where, "a row has one of {} (it has {})".format(", ".join(SCMK_DATA_KINDS), ", ".join(kinds) or "none"))
                continue
            kind = kinds[0]
            row_parts = {"toggle": ("label", "default", "half"), "slider": ("label", "min", "max", "step", "default", "format"),
                         "choice": ("label", "options", "default"), "section": (), "note": ()}[kind]
            allowed = (kind, "show_if") + row_parts + (("tip", "at_once") if row_parts else ())
            for k in it:
                if not k.startswith("_") and k not in allowed:
                    err(where, "unknown part \"{}\" (a {} has: {})".format(k, kind, ", ".join(allowed)), '"{}"'.format(k))
            if kind in ("toggle", "slider", "choice"):
                key = it[kind]
                if not (isinstance(key, str) and key and key.replace("_", "").isalnum() and key[0].isalpha()):
                    err(where, "the name of a {} is letters, digits and _ (like \"mymod_power\")".format(kind), '"{}"'.format(kind))
                    continue
                if key in keys:
                    err(where, "the name \"{}\" is used twice".format(key), '"{}"'.format(key))
                if "label" not in it or not _scmk_is_text(it["label"]):
                    err(where, "\"label\" (the text shown) is missing", '"{}"'.format(key))
                keys[key] = kind
                if kind == "toggle" and "default" in it and not isinstance(it["default"], bool):
                    err(where, "\"default\" of a toggle is true or false", '"{}"'.format(key))
                if kind == "slider":
                    if not (_scmk_is_num(it.get("min")) and _scmk_is_num(it.get("max")) and it["min"] < it["max"]):
                        err(where, "a slider needs \"min\" and \"max\" numbers, min smaller than max", '"{}"'.format(key))
                    elif "default" in it and not (_scmk_is_num(it["default"]) and it["min"] <= it["default"] <= it["max"]):
                        err(where, "\"default\" must be a number from min to max", '"{}"'.format(key))
                    if "step" in it and not (_scmk_is_num(it["step"]) and it["step"] > 0):
                        err(where, "\"step\" must be a number above 0", '"{}"'.format(key))
                if kind == "choice":
                    opts = it.get("options")
                    if not (isinstance(opts, _scmk_blist) and opts and all(isinstance(o, _scmk_blist) and len(o) == 2 and _scmk_is_text(o[1]) for o in opts)):
                        err(where, "\"options\" looks like [[\"easy\", \"Easy\"], [\"hard\", \"Hard\"]]", '"{}"'.format(key))
                    elif "default" in it and it["default"] not in [o[0] for o in opts]:
                        err(where, "\"default\" must be one of the options' values", '"{}"'.format(key))
            elif not _scmk_is_text(it[kind]):
                err(where, "a {} is a text".format(kind))
            for f in ("tip",):
                if f in it and not _scmk_is_text(it[f]):
                    err(where, "\"{}\" must be a text".format(f))
            if "show_if" in it and not (isinstance(it["show_if"], str) and it["show_if"].lstrip("!") in keys):
                err(where, "\"show_if\" names a toggle above it (\"!name\" for: while it is off)", '"show_if"')

        def check_effects(where, r, need_one=False, on_her=False):
            # the changes a rule, a skill's "does" or a status's "every_turn" (on_her: no enemy, no scene) makes
            if not isinstance(r, _scmk_bdict):
                err(where, "the changes are { ... }, like {\"add\": {\"stamina\": 5}}")
                return
            if need_one:
                for k in r:
                    if not k.startswith("_") and k not in SCMK_DATA_EFFECTS:
                        err(where, "unknown change \"{}\" (changes: {})".format(k, ", ".join(SCMK_DATA_EFFECTS)), '"{}"'.format(k))
            if (need_one or where.endswith("every_turn")) and not any(e in r for e in SCMK_DATA_EFFECTS):
                err(where, "needs at least one change: {}".format(", ".join(SCMK_DATA_EFFECTS)))
            for e in ("set", "add", "sub", "mult"):
                if e in r:
                    if not isinstance(r[e], _scmk_bdict) or not r[e]:
                        err(where, "\"{}\" looks like {{\"stamina\": 50}}".format(e))
                        continue
                    for target, v in r[e].items():
                        if not (isinstance(target, str) and target.replace("_", "").replace(".", "").isalnum()):
                            err(where, "\"{}\": what to change is a name like \"stamina\", \"enemy.arousal\" or \"game.day\"".format(target))
                        if on_her and isinstance(target, str) and target.startswith("enemy."):
                            err(where, "\"{}\": a status changes the one who has it (or \"game.\"), not the enemy".format(target),
                                '"{}"'.format(target))
                        if isinstance(v, str) and v.startswith("$"):
                            check_key_ref(where, v[1:])
                        elif not _scmk_is_num(v) and not (e == "set" and isinstance(v, (bool, str))):
                            err(where, "\"{}\": the value is a number, or \"$setting\" for a setting's value".format(target))
            if "give_status" in r:
                g = r["give_status"]
                if not (isinstance(g, str) or (isinstance(g, _scmk_blist) and all(isinstance(x, str) for x in g))):
                    err(where, "\"give_status\" is a status key like \"orgasm\", or a list of them")
            if "notify" in r and not _scmk_is_text(r["notify"]):
                err(where, "\"notify\" is a text, or a text per language")
            if on_her and "start_scene" in r:
                err(where, "\"start_scene\" isn't for a status (a rule can start a scene)", '"start_scene"')
            elif "start_scene" in r and not isinstance(r["start_scene"], str):
                err(where, "\"start_scene\" is one of the game's sex events, like \"vaginal\" (it starts only when the heroine is down)")

        def check_key_ref(where, ref, needle=None):
            name = ref.lstrip("!")
            if name not in keys:
                err(where, "\"{}\" is not a setting of this file".format(name), needle or '"{}"'.format(ref))

        # pictures
        pics = data.get("pictures")
        if pics is not None:
            if pics is True:
                pass
            elif isinstance(pics, _scmk_bdict):
                for k in pics:
                    if not k.startswith("_") and k not in ("folder", "switch", "link", "edit"):
                        err("pictures", "unknown part \"{}\" (pictures has: folder, switch, link, edit)".format(k), '"{}"'.format(k))
                if "folder" in pics and not isinstance(pics["folder"], str):
                    err("pictures", "\"folder\" is a text, like \"images\"", '"pictures"')
                if "switch" in pics:
                    check_key_ref("pictures", pics["switch"])
                link = pics.get("link", {})
                if not (isinstance(link, _scmk_bdict) and all(isinstance(a, str) and isinstance(b, str) and b for a, b in link.items())):
                    err("pictures", "\"link\" looks like {\"images/the/game's.png\": \"my_picture.png\"}", '"link"')
                edit = pics.get("edit", {})
                if not (isinstance(edit, _scmk_bdict) and all(isinstance(a, str) and isinstance(b, _scmk_bdict) for a, b in edit.items())):
                    err("pictures", "\"edit\" looks like {\"images/the/game's.png\": {\"tint\": \"#80a0ff\"}}", '"edit"')
                else:
                    for path, edits in edit.items():
                        for mistake in scmk_check_picture_edits(edits):
                            err("pictures, edit of {}".format(path), mistake, '"{}"'.format(path))
            else:
                err("pictures", "is true, or {\"switch\": \"mymod_on\"}", '"pictures"')

        # texts
        texts = data.get("texts")
        if texts is not None:
            if not (isinstance(texts, _scmk_bdict) and all(isinstance(v, _scmk_bdict) and all(isinstance(x, str) for x in v.values()) for v in texts.values())):
                err("texts", "looks like {\"en\": {\"ui.some.key\": \"New text\"}, \"ru\": {...}}", '"texts"')

        # numbers
        nums = data.get("numbers")
        if nums is not None:
            if not isinstance(nums, _scmk_bdict):
                err("numbers", "looks like {\"SOME_NUMBER\": 2}", '"numbers"')
            else:
                for name, v in nums.items():
                    if name == "switch":
                        check_key_ref("numbers", v)
                    elif not (name.replace("_", "").isalnum() and name.upper() == name and name[0].isalpha()):
                        err("numbers", "\"{}\": the game's numbers have names in CAPITALS (see the game index)".format(name), '"{}"'.format(name))
                    elif not isinstance(v, (int, float, str, bool)):
                        err("numbers", "\"{}\": the value is a number, a text or true/false".format(name), '"{}"'.format(name))

        # rules
        rules = data.get("rules", [])
        if not isinstance(rules, _scmk_blist):
            err("rules", "must be a list: [ {...}, {...} ]", '"rules"')
            rules = []
        for n, r in enumerate(rules, 1):
            where = "rules, rule {}".format(n)
            if not isinstance(r, _scmk_bdict):
                err(where, "each rule is { ... }")
                continue
            on = r.get("on")
            if on not in events:
                err(where, "\"on\" is when it happens, one of: {}".format(", ".join(events)), '"on": "{}"'.format(on) if on else None)
            allowed = ("on", "if", "chance", "status", "who", "won", "difficulty") + SCMK_DATA_EFFECTS
            for k in r:
                if not k.startswith("_") and k not in allowed:
                    err(where, "unknown part \"{}\" (a rule has: {})".format(k, ", ".join(allowed)), '"{}"'.format(k))
            conds = r.get("if", [])
            for c in (conds if isinstance(conds, _scmk_blist) else [conds]):
                if not isinstance(c, str):
                    err(where, "\"if\" names a setting, like \"mymod_on\" (or \"!mymod_on\" for off)")
                else:
                    check_key_ref(where, c)
            if "chance" in r and not (_scmk_is_num(r["chance"]) and 0 <= r["chance"] <= 100):
                err(where, "\"chance\" is a number from 0 to 100")
            if "status" in r and (on != "status_gained" or not isinstance(r["status"], str)):
                err(where, "\"status\" (a status key, like \"orgasm\") only goes with \"on\": \"status_gained\"")
            if "won" in r and (on != "battle_end" or not isinstance(r["won"], bool)):
                err(where, "\"won\" (true or false) only goes with \"on\": \"battle_end\"")
            if "who" in r and r["who"] not in ("heroine", "anyone"):
                err(where, "\"who\" is \"heroine\" or \"anyone\"")
            if "difficulty" in r and r["difficulty"] not in ("normal", "hard"):
                err(where, "\"difficulty\" is \"normal\" or \"hard\"")
            if not any(e in r for e in SCMK_DATA_EFFECTS):
                err(where, "a rule needs at least one change: {}".format(", ".join(SCMK_DATA_EFFECTS)))
            check_effects(where, r)

        # statuses and skills
        def check_list(part, fields, needs):
            items = data.get(part, [])
            if not isinstance(items, _scmk_blist):
                err(part, "must be a list: [ {...}, {...} ]", '"{}"'.format(part))
                return []
            out = []
            seen = set()
            for n, it in enumerate(items, 1):
                where = "{}, {} {}".format(part, {"statuses": "status", "skills": "skill"}[part], n)
                if isinstance(it, _scmk_bdict) and isinstance(it.get("key"), str):
                    if it["key"] in seen:
                        err(where, "the key \"{}\" is twice in this file: give each one its own".format(it["key"]),
                            '"key": "{}"'.format(it["key"]))
                    seen.add(it["key"])
                if not isinstance(it, _scmk_bdict):
                    err(where, "each one is { ... }")
                    continue
                needle = '"key": "{}"'.format(it["key"]) if isinstance(it.get("key"), str) else '"{}"'.format(part)
                for k in it:
                    if not k.startswith("_") and k not in fields:
                        err(where, "unknown part \"{}\" (it has: {})".format(k, ", ".join(fields)), '"{}"'.format(k))
                for k in needs:
                    if k not in it:
                        err(where, "\"{}\" is missing".format(k), needle)
                if "key" in it and not (isinstance(it["key"], str) and it["key"].replace("_", "").isalnum()):
                    err(where, "\"key\" is a name of letters, digits and _, with your mod's prefix (\"mymod_calm\")", needle)
                for k in ("tooltip", "name", "short", "message"):
                    if k in it and not _scmk_is_text(it[k]):
                        err(where, "\"{}\" is a text, or a text per language".format(k), needle)
                out.append((where, needle, it))
            return out

        for where, needle, st in check_list("statuses", SCMK_DATA_STATUS, ("key", "icon")):
            if "turns" not in st and not st.get("infinite"):
                err(where, "\"turns\" (how many) is missing, or \"infinite\": true", needle)
            if "turns" in st and not (isinstance(st["turns"], int) and not isinstance(st["turns"], bool) and st["turns"] > 0):
                err(where, "\"turns\" is a whole number above 0", needle)
            if "icon" in st and not isinstance(st["icon"], str):
                err(where, "\"icon\" is your picture (\"calm.png\", under assets/<your folder>/) or one of the game's icons (\"debuff\")", needle)
            if "stats" in st and not (isinstance(st["stats"], _scmk_bdict) and all(_scmk_is_num(v) for v in st["stats"].values())):
                err(where, "\"stats\" looks like {\"_evade_modifier\": 0.1} (the game's stat names)", needle)
            if "every_turn" in st:
                check_effects(where + ", every_turn", st["every_turn"], need_one=True, on_her=True)
            if "infinite" in st and not isinstance(st["infinite"], bool):
                err(where, "\"infinite\" is true or false", needle)
            if "group" in st and not isinstance(st["group"], str):
                err(where, "\"group\" is a name in \"double quotes\"", needle)

        for where, needle, sk in check_list("skills", SCMK_DATA_SKILL, ("key", "menu", "cost", "cost_type", "target", "does")):
            if "menu" in sk and sk["menu"] not in ("willpower", "stamina"):
                err(where, "\"menu\" is \"willpower\" (the Willpower menu) or \"stamina\" (the Attack menu)", needle)
            if "cost_type" in sk and sk["cost_type"] not in ("willpower", "stamina", "energy", "momentum"):
                err(where, "\"cost_type\" is \"willpower\", \"stamina\", \"energy\" or \"momentum\"", needle)
            if "target" in sk and sk["target"] not in ("enemy", "none"):
                err(where, "\"target\" is \"enemy\" (the one she faces) or \"none\"", needle)
            if "cost" in sk and not (_scmk_is_num(sk["cost"]) and sk["cost"] >= 0):
                err(where, "\"cost\" is a number", needle)
            for k in ("cutin", "icon", "not_while"):
                if k in sk and not isinstance(sk[k], str):
                    err(where, "\"{}\" is a name in \"double quotes\"".format(k), needle)
            does = sk.get("does")
            if does is not None:
                if not isinstance(does, _scmk_blist) or not does:
                    err(where, "\"does\" is a list of changes: [ {\"sub\": {\"enemy.arousal\": 15}} ]", needle)
                else:
                    for i, block in enumerate(does, 1):
                        check_effects("{}, does {}".format(where, i), block, need_one=True)

        # scenes: key -> spec, each checked as MOD.scene does (the game's names wait for the game)
        scenes = data.get("scenes")
        if scenes is not None:
            if not isinstance(scenes, _scmk_bdict):
                err("scenes", "a {} of scene key -> scene, like {}".format("{ }", '{"mymod_grind": { ... }}'),
                    '"scenes"')
            else:
                for key, spec in scenes.items():
                    mod_id = own_prefix[:-1] if own_prefix else str(key).split("_")[0]
                    for field, msg in scmk_scene_check(key, spec, mod_id):
                        err("scenes, {}".format(key), "{}: {}".format(field, msg), '"{}"'.format(key))

        # the statuses named in skills, statuses and rules: this file's, or (when it can be known) the game's
        if known_statuses is not None or own_prefix:
            mine = set(e.get("key") for e in data.get("statuses") or [] if isinstance(e, _scmk_bdict))

            def named(where, g):
                for k in ([g] if isinstance(g, str) else g if isinstance(g, _scmk_blist) else []):
                    if not isinstance(k, str) or k in mine:
                        continue
                    if known_statuses is not None and k not in known_statuses:
                        err(where, "there is no status \"{}\" in this file or the game".format(k), '"{}"'.format(k))
                    elif known_statuses is None and k.startswith(own_prefix):
                        err(where, "there is no status \"{}\" in this file".format(k), '"{}"'.format(k))
            blocks = []
            for n, r in enumerate(data.get("rules") or [], 1):
                blocks.append(("rules, rule {}".format(n), r))
            for part, word, ch in (("statuses", "status", "every_turn"), ("skills", "skill", "does")):
                for n, e in enumerate(data.get(part) or [], 1):
                    if not isinstance(e, _scmk_bdict):
                        continue
                    where = "{}, {} {}".format(part, word, n)
                    if part == "skills":
                        named(where, e.get("not_while"))
                    b = e.get(ch)
                    for x in ([b] if isinstance(b, _scmk_bdict) else b if isinstance(b, _scmk_blist) else []):
                        blocks.append((where, x))
            for where, b in blocks:
                if isinstance(b, _scmk_bdict):
                    named(where, b.get("give_status"))
        return data, errors
    # ---- the Mod Maker's forms ---------------------------------------------------
    # The desktop app (SC Mod Studio) and the in-game form make statuses and skills from a form's answers
    # with these, so both write the same scmk.json. A form is a dict of answers: "name", "text", "turns",
    # "how1"/"what1"/"by1" (a change: add, stamina, 5)... An answer the form doesn't have keeps the old value.
    SCMK_FORM_HER = ("stamina", "energy", "willpower", "arousal", "corruption", "fatigue", "momentum")
    SCMK_FORM_ENEMY = ("enemy.arousal", "enemy.stamina", "enemy.fatigue")
    SCMK_FORM_GAME_ICONS = ("debuff", "defence", "stun", "arousal")
    SCMK_FORM_OPS = ("add", "sub", "set", "mult")
    _SCMK_FORM_NAME_CHARS = "abcdefghijklmnopqrstuvwxyz0123456789_"

    def scmk_form_prefix(mod_id):
        # "MyMod" -> "mymod_": what this mod's keys start with
        return "".join(c if c in _SCMK_FORM_NAME_CHARS else "_" for c in mod_id.lower()) + "_"

    def scmk_form_key(mod_id, name, key="", taken=(), kind="new"):
        # the key as typed, or the mod's name and the entry's name: "mymod_calming_word". A name with no Latin
        # letters gives "mymod_<kind>"; a made key another entry has gets _2, _3 ...
        key = (key or "").strip()
        if key:
            return key
        prefix = scmk_form_prefix(mod_id)[:-1]
        slug = "_".join("".join(c if c in _SCMK_FORM_NAME_CHARS else " " for c in (name or "").lower()).split())
        base = prefix + "_" + (slug or kind)
        out, n = base, 1
        while out in taken:
            n += 1
            out = "{}_{}".format(base, n)
        return out

    def _scmk_form_vt(v):
        out = []
        for part in str(v).strip().split("."):
            digits = "".join(c for c in part if c.isdigit())
            out.append(int(digits) if digits else 0)
        while len(out) > 1 and out[-1] == 0:
            out.pop()
        return tuple(out)

    def scmk_form_kit_need(spec, need="0.7.2"):
        # a mod's "kit" with its lowest version raised to `need` (skills and statuses came in 0.7.2); an upper
        # bound stays: ">=0.6.8,<1" -> ">=0.7.2,<1", "0.6.8" -> ">=0.7.2", ">=0.8" stays
        parts = [p.strip() for p in str(spec or "").split(",") if p.strip()]
        out, low = [], False
        for p in parts:
            op = next((o for o in (">=", "<=", "==", "!=", ">", "<") if p.startswith(o)), "")
            ver = p[len(op):].strip()
            if op in ("", ">=", ">", "=="):
                low = True
                out.append(">=" + need if _scmk_form_vt(ver) < _scmk_form_vt(need) else (p if op else ">=" + ver))
            else:
                out.append(p)
        if not low:
            out.insert(0, ">=" + need)
        return ",".join(out)

    def _scmk_form_en(v):
        if isinstance(v, _scmk_bdict):
            return v.get("en") or next(iter(v.values()), "")
        return v or ""

    def _scmk_form_keep(old, new):
        # a text in several languages keeps them while its English stays the same
        return old if isinstance(old, _scmk_bdict) and old.get("en") == new else new

    def scmk_form_tooltip(name, text):
        if not name:
            return text
        t = "{size=+3}" + name + "{/size}"
        return t + "\n{i}" + text + "{/i}" if text else t

    def scmk_form_tooltip_parts(tooltip):
        # (name, text) of a tooltip made by scmk_form_tooltip; any other tooltip is all text
        t = _scmk_form_en(tooltip)
        if t.startswith("{size=+3}") and "{/size}" in t:
            name, text = t[9:].split("{/size}", 1)
            text = text[1:] if text.startswith("\n") else text
            if text.startswith("{i}") and text.endswith("{/i}"):
                text = text[3:-4]
            if scmk_form_tooltip(name, text) == t:
                return name, text
        return "", t

    def scmk_form_name(entry):
        # a status's or a skill's name in English, for lists: its "name", the name in its tooltip, or its key
        return (_scmk_form_en(entry.get("name")) or scmk_form_tooltip_parts(entry.get("tooltip"))[0]
                or entry.get("key", "?"))

    def _scmk_form_number(v):
        if isinstance(v, str):
            v = v.strip()
            if v.startswith("$"):
                return v
            if v.lower() in ("true", "false"):
                return v.lower() == "true"
            try:
                n = float(v)
            except ValueError:
                return v
            return int(n) if n.is_integer() else n
        return v

    def _scmk_form_changes(f, n, old):
        # the form's rows how1/what1/by1 .. howN into a copy of `old`; the changes the form doesn't show are kept
        if "how1" not in f:
            return _scmk_bdict(old or {})
        out = _scmk_bdict((k, v) for k, v in (old or {}).items() if k not in SCMK_FORM_OPS + ("give_status",))
        for i in range(1, n + 1):
            how, what, by = f.get("how%d" % i), (f.get("what%d" % i) or "").strip(), f.get("by%d" % i)
            if how in SCMK_FORM_OPS and what and by not in ("", None):
                out.setdefault(how, _scmk_bdict())[what] = _scmk_form_number(by)
        for how, what, by in _scmk_form_ops(old)[n:]:          # more changes than the form has rows: kept
            out.setdefault(how, _scmk_bdict()).setdefault(what, by)
        give = [g.strip() for g in (f.get("give") or "").split(",") if g.strip()] if "give" in f else None
        if give is None and old and "give_status" in old:
            out["give_status"] = old["give_status"]
        elif give:
            out["give_status"] = give[0] if len(give) == 1 else give
        ordered = _scmk_bdict((k, out[k]) for k in SCMK_FORM_OPS + ("give_status",) if k in out)
        ordered.update(out)
        return ordered

    def _scmk_form_ops(old):
        # (how, what, by) of a change block, in the order the form's rows show them
        return [(op, t, v) for op in SCMK_FORM_OPS for t, v in ((old or {}).get(op) or {}).items()]

    def _scmk_form_change_rows(old, n):
        # an entry's first change block back into rows: how1/what1/by1 .. (more than n: the rest is kept on save)
        rows = _scmk_form_ops(old)[:n]
        rows += [("", "", "")] * (n - len(rows))
        out = _scmk_bdict()
        for i, (op, t, v) in enumerate(rows, 1):
            by = "" if v == "" else ("true" if v is True else "false" if v is False else str(v))
            out["how%d" % i], out["what%d" % i], out["by%d" % i] = op, t, by
        g = (old or {}).get("give_status")
        out["give"] = ", ".join(g) if isinstance(g, _scmk_blist) else (g or "")
        return out

    def _scmk_form_texts(f, old, out, text_key):
        # "name" and "text" into the entry's tooltip (and "name" for a skill)
        if "name" not in f and "text" not in f:
            return
        name = (f.get("name") or "").strip()
        text = (f.get("text") or "").strip()
        if text_key and name:
            out[text_key] = _scmk_form_keep(old.get(text_key), name)
        old_tip = old.get("tooltip")
        if old_tip and not scmk_form_tooltip_parts(old_tip)[0] and text == _scmk_form_en(old_tip).strip():
            out["tooltip"] = old_tip            # written by hand (no name in it), and its text not changed
        elif name or text:
            out["tooltip"] = _scmk_form_keep(old_tip, scmk_form_tooltip(name, text))

    def _scmk_form_entry(fields, values, old):
        # the entry in the checker's order, with the old one's other parts (notes like "_help") after
        out = _scmk_bdict((k, values[k]) for k in fields if values.get(k) not in (None, "", {}, []))
        for k, v in (old or {}).items():
            if k not in fields:
                out[k] = v
        return out

    def scmk_form_status(f, mod_id, old=None, taken=()):
        # a status from the form's answers: key, name, text, icon, turns, infinite, battle_only, group, short,
        # stats ("_evade_modifier=0.1; ..."), how1/what1/by1 and how2.. (what it does every turn)
        old = old or {}
        v = _scmk_bdict((k, old.get(k)) for k in SCMK_DATA_STATUS)
        v["key"] = scmk_form_key(mod_id, f.get("name"), f.get("key", old.get("key")), taken, "status")
        if "icon" in f:
            v["icon"] = (f.get("icon") or "").strip() or "debuff"
        if "turns" in f or "infinite" in f:
            infinite = bool(f.get("infinite"))
            turns = _scmk_form_number(f.get("turns", ""))
            v["infinite"] = True if infinite else None
            v["turns"] = None if infinite or turns in ("", 0) else turns
        for k in ("battle_only",):
            if k in f:
                v[k] = True if f.get(k) else None
        for k in ("group", "short"):
            if k in f:
                v[k] = _scmk_form_keep(old.get(k), (f.get(k) or "").strip())
        if "stats" in f:
            stats = _scmk_bdict()
            for part in (f.get("stats") or "").split(";"):
                if "=" in part:
                    a, b = part.split("=", 1)
                    stats[a.strip()] = _scmk_form_number(b)
            v["stats"] = stats
        v["every_turn"] = _scmk_form_changes(f, 2, old.get("every_turn")) if ("how1" in f or old.get("every_turn")) else None
        _scmk_form_texts(f, old, v, None)
        return _scmk_form_entry(SCMK_DATA_STATUS, v, old)

    def scmk_form_skill(f, mod_id, old=None, taken=()):
        # a skill from the form's answers: key, name, text, menu, cost, cost_type, target, cutin, icon, not_while,
        # how1/what1/by1 .. how3 and give (what it does), message
        old = old or {}
        v = _scmk_bdict((k, old.get(k)) for k in SCMK_DATA_SKILL)
        v["key"] = scmk_form_key(mod_id, f.get("name"), f.get("key", old.get("key")), taken, "skill")
        for k in ("menu", "cost_type", "target", "cutin", "icon", "not_while"):
            if k in f:
                v[k] = (f.get(k) or "").strip() or None
        if "cost" in f:
            v["cost"] = _scmk_form_number(f.get("cost")) if f.get("cost") not in ("", None) else 0
        v["menu"] = v["menu"] or "willpower"
        v["cost_type"] = v["cost_type"] or v["menu"]
        does = old.get("does") if isinstance(old.get("does"), _scmk_blist) else []
        first = _scmk_form_changes(f, 3, does[0] if does and isinstance(does[0], _scmk_bdict) else None)
        v["does"] = ([first] if first else []) + list(does[1:])
        if not v["target"]:
            v["target"] = "enemy" if any(t.startswith("enemy.") for op in SCMK_FORM_OPS
                                         for t in (first.get(op) or {})) else "none"
        if "message" in f:
            v["message"] = _scmk_form_keep(old.get("message"), (f.get("message") or "").strip())
        _scmk_form_texts(f, old, v, "name")
        if v["cost"] is None:
            v["cost"] = 0
        return _scmk_form_entry(SCMK_DATA_SKILL, v, old)

    def scmk_form_status_values(st):
        # a status's answers, to fill the form for editing it
        name, text = scmk_form_tooltip_parts(st.get("tooltip"))
        out = _scmk_bdict(key=st.get("key", ""), name=name, text=text, icon=st.get("icon", ""),
                          turns=st.get("turns", ""), infinite=bool(st.get("infinite")),
                          battle_only=bool(st.get("battle_only")), group=st.get("group", ""),
                          short=_scmk_form_en(st.get("short")),
                          stats="; ".join("{}={}".format(a, b) for a, b in (st.get("stats") or {}).items()))
        out.update(_scmk_form_change_rows(st.get("every_turn"), 2))
        return out

    def scmk_form_skill_values(sk):
        # a skill's answers, to fill the form for editing it
        name, text = scmk_form_tooltip_parts(sk.get("tooltip"))
        does = sk.get("does") if isinstance(sk.get("does"), _scmk_blist) else []
        out = _scmk_bdict(key=sk.get("key", ""), name=_scmk_form_en(sk.get("name")) or name, text=text,
                          menu=sk.get("menu", "willpower"), cost=sk.get("cost", 0), cost_type=sk.get("cost_type", ""),
                          target=sk.get("target", ""), cutin=sk.get("cutin", ""), icon=sk.get("icon", ""),
                          not_while=sk.get("not_while", ""), message=_scmk_form_en(sk.get("message")))
        out.update(_scmk_form_change_rows(does[0] if does and isinstance(does[0], _scmk_bdict) else None, 3))
        return out

    def _scmk_form_change_words(block, names):
        out = []
        for op, sign in (("add", "+"), ("sub", "-"), ("set", "= "), ("mult", "x")):
            for t, v in ((block or {}).get(op) or {}).items():
                out.append("{} {}{}".format(t.replace(".", " "), sign, v))
        g = (block or {}).get("give_status")
        for k in ([g] if isinstance(g, str) else (g or [])):
            out.append("gives " + names.get(k, k))
        if (block or {}).get("start_scene"):
            out.append("starts the {} scene".format(block["start_scene"]))
        if (block or {}).get("notify"):
            out.append("a notice")
        return out

    def scmk_form_status_words(st):
        # one line for the lists: "Calm: 3 turns, stamina +5 each turn, battle only"
        parts = ["until taken off" if st.get("infinite") else "{} turns".format(st.get("turns", "?"))]
        parts += [w + " each turn" for w in _scmk_form_change_words(st.get("every_turn"), {})]
        if st.get("battle_only"):
            parts.append("battle only")
        return "{}: {}".format(scmk_form_name(st), ", ".join(parts))

    def scmk_form_skill_words(sk, statuses=()):
        # one line for the lists: "Calming Word: willpower 30, enemy arousal -15, gives Calm"
        names = _scmk_bdict((s.get("key"), scmk_form_name(s)) for s in statuses if isinstance(s, _scmk_bdict))
        parts = ["{} {}".format(sk.get("cost_type", sk.get("menu", "?")), sk.get("cost", 0))]
        does = sk.get("does") if isinstance(sk.get("does"), _scmk_blist) else []
        for block in does:
            parts += _scmk_form_change_words(block if isinstance(block, _scmk_bdict) else {}, names)
        return "{}: {}".format(scmk_form_name(sk), ", ".join(parts))

    # ---- end of the checker ----------------------------------------------------

init -900 python:

    SCMKKit.json_check = (lambda self, text, known_events=None, known_statuses=None:
                          scmk_json_check(text, known_events, known_statuses))
    SCMK_DATA = {"numbers": [], "texts": [], "hooked_texts": False, "status_cache": None, "battle": [],
                 "scenes": []}

    def _scmk_data_text(v):
        # a text, or the player's language from {"en": ..., "ru": ...}
        if isinstance(v, _scmk_bdict):
            lang = _scmk_lang()
            return v.get(lang) or v.get("en") or next(iter(v.values()), "")
        return v

    def _scmk_data_label(v):
        return (lambda: _scmk_data_text(v)) if isinstance(v, _scmk_bdict) else v

    def _scmk_data_cond(m, c):
        neg = c.startswith("!")
        on = bool(m.get(c.lstrip("!")))
        return (not on) if neg else on

    def _scmk_data_value(m, v):
        if isinstance(v, str) and v.startswith("$"):
            return m.get(v[1:])
        return v

    def _scmk_game_statuses(fresh=False):
        # {key: status} of the game's own statuses (found once, after the game has made them; fresh: look again)
        if fresh or SCMK_DATA["status_cache"] is None:
            found = {}
            for name, v in list(renpy.store.__dict__.items()):
                if "Status" in type(v).__name__ and isinstance(getattr(v, "key", None), str):
                    found.setdefault(v.key, v)
            SCMK_DATA["status_cache"] = found
        return SCMK_DATA["status_cache"]

    def scmk_known_statuses():
        # every status key there is now: the game's and every mod's
        return set(_scmk_game_statuses(fresh=True)) | set(globals().get("SCMK_STATUSES", {}))

    def _scmk_data_status(key):
        reg = globals().get("SCMK_STATUSES", {}).get(key)
        if reg is not None:
            return reg["status"]                        # a mod's own status (scmk.json "statuses" or MOD.status)
        s = _scmk_game_statuses().get(key)
        if s is None:
            raise ValueError("there is no status with the key {!r} in this game (see the game index)".format(key))
        return s

    def _scmk_data_target(name, who=None, enemy=None):
        # "stamina" -> (the heroine, or who has the status, "stamina"); "game.day" -> (the game, "day");
        # "enemy.arousal" -> (the enemy she faces, "arousal")
        if "." in name:
            first, attr = name.split(".", 1)
            obj = {"game": getattr(renpy.store, "game", None), "hero": getattr(renpy.store, "hero", None),
                   "enemy": enemy}.get(first)
        else:
            obj, attr = (who if who is not None else getattr(renpy.store, "hero", None)), name
        if obj is None or "." in attr or not hasattr(obj, attr):
            raise ValueError("there is nothing named {!r} to change here (see the game index)".format(name))
        return obj, attr

    def _scmk_data_effects(m, r, who=None, enemy=None, lines=None):
        # makes the changes of a rule, a skill's "does" or a status's "every_turn"
        for op in ("set", "add", "sub", "mult"):
            for target, v in r.get(op, {}).items():
                if target.startswith("enemy.") and enemy is None:
                    m.log("{}: no enemy to change, skipped".format(target))     # nobody to face: the rest still happens
                    continue
                obj, attr = _scmk_data_target(target, who, enemy)
                v = _scmk_data_value(m, v)
                cur = getattr(obj, attr)
                if op == "set":
                    new = v
                else:
                    if not isinstance(cur, (int, float)) or isinstance(cur, bool):
                        raise ValueError("{!r} is not a number, it can't be changed with {}".format(target, op))
                    new = cur + v if op == "add" else cur - v if op == "sub" else cur * v
                    if isinstance(cur, int) and not isinstance(new, int):
                        new = int(round(new))
                setattr(obj, attr, new)
        g = r.get("give_status")
        if g:
            hero = getattr(renpy.store, "hero", None)
            for key in (g if isinstance(g, _scmk_blist) else [g]):
                hero.apply_status(_scmk_data_status(key))
        if "notify" in r:
            renpy.notify(_scmk_data_text(r["notify"]))
        if "start_scene" in r:
            scmk.scene.start(r["start_scene"])

    def _scmk_data_rule(m, n, r):
        def run(e):
            if r.get("who", "heroine") == "heroine" and r["on"] == "status_gained" and not getattr(e, "hero", False):
                return
            if "status" in r and getattr(getattr(e, "status", None), "key", None) != r["status"]:
                return
            if "won" in r and bool(getattr(e, "won", False)) != r["won"]:
                return
            conds = r.get("if", [])
            if not all(_scmk_data_cond(m, c) for c in (conds if isinstance(conds, _scmk_blist) else [conds])):
                return
            if "difficulty" in r and scmk.game.normal_difficulty() != (r["difficulty"] == "normal"):
                return
            if "chance" in r and renpy.random.random() * 100 >= r["chance"]:
                return
            _scmk_data_effects(m, r)
        run.__name__ = "rule_{}".format(n)
        return run

    def _scmk_data_apply_texts(tr):
        lang = getattr(tr, "lang", None)
        for m, by_lang in SCMK_DATA["texts"]:
            if not m.enabled:
                continue
            fixes = by_lang.get(lang) or {}
            for key, value in fixes.items():
                setattr(tr, key, value)
            if fixes:
                m.log("{} game text(s) changed for {}".format(len(fixes), lang))

    def _scmk_data_text_hook(original, self, *args, **kwargs):
        r = original(self, *args, **kwargs)
        _scmk_data_apply_texts(self)
        return r

    def _scmk_data_load(folder, meta):
        import os as _o
        path = _o.path.join(meta.get("path", ""), "scmk.json")
        try:
            with open(path, encoding="utf-8-sig") as f:
                text = f.read()
        except Exception as e:
            scmk.log("data mod {}: scmk.json can't be read: {}".format(folder, e))
            return None
        mod_id = _scmk_re.sub(r"[^A-Za-z0-9_\-]", "", folder) or "DataMod"
        data, errors = scmk_json_check(text)
        good = data if not errors else {}
        # the kit it needs is read even when the file has mistakes: a mod made for a later kit uses parts this one
        # doesn't know, and its player should read "update SC Mod Kit", not "it has a mistake"
        # (mod.json's "SCModKit" first: issue #1)
        kit = data.get("kit") if isinstance(data, _scmk_bdict) and isinstance(data.get("kit"), str) else None
        too_new = (lambda k: bool(k) and not _scmk_version_ok(scmk.version, k))(scmk._requirements(folder, kit)["kit"])
        m = scmk._register(mod_id, version=meta.get("version", "0"), name=meta.get("name") or folder,
                           author=meta.get("author"), game=good.get("game"), needs=good.get("needs"),
                           kit=kit if too_new else good.get("kit"), folder=folder)
        m.folder = folder
        m._data = data or {}
        if errors:
            for e in errors:
                m.log("scmk.json, " + e)
            m.enabled = False
            if not too_new:
                m.warn(scmk_t("w_data", log=m._log_name()))
            return m
        m.log("data mod: {}".format(", ".join(k for k in SCMK_DATA_TOP if k in data) or "nothing in scmk.json"))

        # settings
        if data.get("settings"):
            page = m.settings(_scmk_data_label(data.get("title") or m.name))
            for it in data["settings"]:
                show_if = it.get("show_if")
                if show_if and show_if.startswith("!"):
                    k = show_if[1:]
                    show_if = (lambda k=k: not m.get(k))
                # a switch for the game's numbers or a picture pack is read at start: "after restart" unless told
                restart_keys = set()
                for part in (data.get("numbers"), data.get("pictures")):
                    if isinstance(part, _scmk_bdict) and part.get("switch"):
                        restart_keys.add(part["switch"])
                row_key = it.get("toggle") or it.get("slider") or it.get("choice")
                kw = dict(at_once=it.get("at_once", row_key not in restart_keys), show_if=show_if, tip=_scmk_data_label(it["tip"]) if "tip" in it else None)
                if "toggle" in it:
                    page.toggle(it["toggle"], _scmk_data_label(it["label"]), default=it.get("default", True), half=it.get("half", False), **kw)
                elif "slider" in it:
                    page.slider(it["slider"], _scmk_data_label(it["label"]), it["min"], it["max"], step=it.get("step", 1),
                                default=it.get("default"), fmt=it.get("format", "{}"), **kw)
                elif "choice" in it:
                    page.choice(it["choice"], _scmk_data_label(it["label"]),
                                [(o[0], _scmk_data_label(o[1])) for o in it["options"]], default=it.get("default"), **kw)
                elif "section" in it:
                    page.section(_scmk_data_label(it["section"]), show_if=show_if)
                elif "note" in it:
                    page.note(_scmk_data_label(it["note"]), show_if=show_if)
        elif data.get("title"):
            m.settings(_scmk_data_label(data["title"]))

        # pictures: assets/<folder>/<pictures folder>/x -> <pictures folder>/x
        pics = data.get("pictures")
        if pics:
            pics = pics if isinstance(pics, _scmk_bdict) else {}
            sub = pics.get("folder", "images").strip("/")
            root = "assets/{}/".format(folder)
            switch = pics.get("switch")
            when = (lambda: bool(m.get(switch))) if switch else None
            count = 0
            for f in renpy.list_files():
                if f.startswith(root + sub + "/") and not f.lower().endswith((".txt", ".md")):
                    if m.swap_file(f[len(root):], f, when=when):
                        count += 1
            # "link": the game's picture -> a picture of yours, any name, under assets/<folder>/
            for game_path, mine in pics.get("link", {}).items():
                if m.swap_file(game_path, root + mine.lstrip("/"), when=when):
                    count += 1
            # "edit": the game's picture, changed in memory (nothing copied); a layer is a picture of yours
            for game_path, edits in pics.get("edit", {}).items():
                edits = dict(edits)
                if edits.get("layer"):
                    edits["layer"] = root + edits["layer"].lstrip("/")
                if m.edit_picture(game_path, when=when, **edits):
                    count += 1
            m.log("{} picture(s) ready".format(count))
            if not count:
                m.warn(scmk_t("w_no_pictures", folder=root + sub + "/"), notify=False)    # a new pack: on its page only

        # texts of the game: applied each time the game loads its texts (hooked at init 999)
        if data.get("texts"):
            SCMK_DATA["texts"].append((m, data["texts"]))

        # numbers: applied at the end of the game's own setup (init 999)
        if data.get("numbers"):
            SCMK_DATA["numbers"].append((m, data["numbers"]))

        # rules
        for n, r in enumerate(data.get("rules", []), 1):
            m.on(r["on"], _scmk_data_rule(m, n, r))

        # scenes: registered once MOD.scene exists (scmk_69, init -869)
        if data.get("scenes"):
            SCMK_DATA["scenes"].append((m, data["scenes"]))

        # statuses and skills: made once the game has made its own classes (_scmk_data_make_battle, init 50)
        if data.get("statuses") or data.get("skills"):
            SCMK_DATA["battle"].append((m, folder, data))
        return m

    def _scmk_data_asset(folder, name):
        # a picture of the mod (under assets/<folder>/), or one of the game's icon names as it is
        return "assets/{}/{}".format(folder, name.lstrip("/")) if "." in name else name

    def _scmk_data_texts(m, entry, fields):
        texts = {}
        for field, text_key in fields:
            if field in entry:
                for lang, t in (entry[field].items() if isinstance(entry[field], _scmk_bdict) else [("en", entry[field])]):
                    texts.setdefault(lang, {})[text_key] = t
        m.add_text(texts)

    def _scmk_data_make_status(m, folder, st):
        key = st["key"]
        _scmk_data_texts(m, st, (("tooltip", "status." + key), ("short", "status." + key + "_abbreviation")))
        block = st.get("every_turn")
        every = (lambda e, b=block, m=m: _scmk_data_effects(m, b, who=e.who)) if block else None   # m=m: this mod's, not the loop's last
        tags = [getattr(renpy.store, "STATUS_TAG_BATTLE", "battle")] if st.get("battle_only") else []
        m.status(key, icon=_scmk_data_asset(folder, st["icon"]), duration=st.get("turns", 1),
                 stats=st.get("stats"), every_turn=every, group=st.get("group"), tags=tags,
                 infinite=bool(st.get("infinite")))

    def _scmk_data_make_skill(m, folder, sk, known):
        key = sk["key"]
        does = sk["does"] if isinstance(sk["does"], _scmk_blist) else [sk["does"]]
        named = [sk.get("not_while")] + [g for b in does if isinstance(b, _scmk_bdict)
                                         for g in ([b.get("give_status")] if isinstance(b.get("give_status"), str)
                                                   else b.get("give_status") or [])]
        missing = [n for n in named if n and n not in known]
        if missing:
            m.log("skill {} left out: there is no status {} in this game or its mods".format(key, ", ".join(missing)))
            m.warn(scmk_t("w_part_off", log=m._log_name()))
            return
        _scmk_data_texts(m, sk, (("name", "skill." + key + "_text"), ("tooltip", "skill." + key + "_tooltip")))

        def run(e, does=does, message=sk.get("message"), m=m):     # m=m: this mod's, not the loop's last
            for block in does:
                _scmk_data_effects(m, block, enemy=e.enemy)
            if message is not None:
                e.message(_scmk_data_text(message))
        run.__name__ = "skill_" + key
        not_while = sk.get("not_while")
        cond = (lambda hero, em, k=not_while: not scmk.status.has("hero", k)) if not_while else None
        m.skill(key, menu=sk["menu"], cost=sk["cost"], cost_type=sk["cost_type"], target=sk["target"], run=run,
                cutin=_scmk_data_asset(folder, sk["cutin"]) if sk.get("cutin") else None, condition=cond,
                icon=_scmk_data_asset(folder, sk["icon"]) if sk.get("icon") else None)

    def _scmk_data_make_one(m, what, make, *args):
        # one status or skill; an error leaves that one out with a notice, never stops the game from starting
        try:
            make(m, *args)
        except Exception as e:
            m.log("{} could not be made: {}".format(what, e))
            m.log(_scmk_traceback.format_exc())
            m.warn(scmk_t("w_part_off", log=m._log_name()))

    def _scmk_data_make_battle():
        # every data mod's statuses first (a skill may give another mod's), then their skills
        for m, folder, data in SCMK_DATA["battle"]:
            if m.enabled:
                for st in data.get("statuses", []):
                    _scmk_data_make_one(m, "status " + str(st.get("key")), _scmk_data_make_status, folder, st)
        known = scmk_known_statuses()
        for m, folder, data in SCMK_DATA["battle"]:
            if m.enabled:
                for sk in data.get("skills", []):
                    _scmk_data_make_one(m, "skill " + str(sk.get("key")), _scmk_data_make_skill, folder, sk, known)

    def _scmk_data_scan():
        import os as _o
        for folder, meta in sorted(scmk.active_mods().items()):
            if folder == scmk.me.folder:
                continue
            if _o.path.isfile(_o.path.join(meta.get("path", ""), "scmk.json")):
                try:
                    _scmk_data_load(folder, meta)
                except Exception as e:
                    scmk.log("data mod {} failed: {}".format(folder, e))
                    scmk.log(_scmk_traceback.format_exc())

init -898 python:
    # after the kit's own page; before the game's and other mods' scripts, so code mods can use data mods
    _scmk_data_scan()

init 50 python:
    # the data mods' statuses and skills: after the game's own classes (init -3 to 0), before its skill check (init 100)
    _scmk_data_make_battle()

init 999 python:
    # the game's numbers, after the game set them
    for _scmk_m, _scmk_nums in SCMK_DATA["numbers"]:
        _scmk_sw = _scmk_nums.get("switch")
        if not _scmk_m.enabled or (_scmk_sw and not _scmk_m.get(_scmk_sw)):
            continue
        for _scmk_k, _scmk_v in _scmk_nums.items():
            if _scmk_k == "switch":
                continue
            if _scmk_k not in renpy.store.__dict__:
                _scmk_m.log("numbers: the game has no {}".format(_scmk_k))
                _scmk_m.warn(scmk_t("w_part_missing", log=_scmk_m._log_name()))
                continue
            _scmk_m.log("numbers: {} = {!r} (was {!r})".format(_scmk_k, _scmk_v, renpy.store.__dict__[_scmk_k]))
            setattr(renpy.store, _scmk_k, _scmk_v)
    # texts: each time the game loads them (start, language change), and once now
    if SCMK_DATA["texts"] and getattr(renpy.store, "Translate", None) is not None:
        SCMK_DATA["hooked_texts"] = scmk.me.wrap(renpy.store.Translate, "load", _scmk_data_text_hook)
    if SCMK_DATA["texts"] and "translation" in renpy.store.__dict__:
        try:
            _scmk_data_apply_texts(renpy.store.translation)
        except Exception as e:
            scmk.log("data mods: texts not applied: {}".format(e))
