#=============================================================================
# scmk_80_maker.rpy  (SC Mod Kit)
#=============================================================================
#
# The Mod Maker, inside the game: for people who make mods without code.
# Switched on with "I make mods" on the kit's Game page; it adds a "Make mods"
# tab to the kit window:
#
# - Make a new mod: pick a kind (rules, numbers, pictures), a name and your
#   name. The kit writes the mod's folder in mods/ (mod.json, README.txt,
#   scmk.json), switches it on and restarts the game.
# - Picture finder: the names and sizes of the pictures on screen (open the
#   window, or press its key, where the picture is). For each one:
#   "Link my picture" puts a picture of yours in its place (any name), and
#   "Edit in the game" changes the game's own picture in memory (colour, flip,
#   a picture of yours on top) with a live preview. Both are saved in the
#   mod's scmk.json as references to the game's picture. The game's art is
#   never copied or written anywhere: it belongs to the game's creator, and
#   some of it is paid content.
# - Text finder: search the game's texts in your language, change one, and it
#   is saved in your mod's scmk.json (and shown at once).
# - Skills and statuses: the mod's skills and statuses in one line each, what
#   the checker says about them, and a short form for a new skill (name, menu,
#   cost, one change to the enemy or to her, a wait of N turns). Every field is
#   in SC Mod Studio, the desktop app; both make entries with the same functions
#   (scmk_form_skill, in scmk_70_datamods.rpy).
# - Check my mods: every scmk.json checked, mistakes in plain words.
#
# The five parts are shown one at a time, picked with the buttons at the top
# of the tab (F7 opens the picture finder's part).
#
# The kinds are the same as the modder download's templates NoCodeRules,
# NoCodeBalance and NoCodePictures (the self-tests make sure of it).

init -900 python:

    # ---- the templates (kept the same as template/NoCode*; tools/scmk_maker_sync.py writes this) ----
    # SCMK_MAKER_TEMPLATES-BEGIN
    SCMK_MAKER_TEMPLATES = {
        'NoCodeRules': {
            'README.txt': 'No Code Rules 0.1.0 by you\n\nAfter an orgasm in battle the heroine gets some stamina back. How much is set on its options page (Modifications > No Code Rules > Options), and applies at once. Needs SC Mod Kit. Made for game 0.15.\n\nInstall: unzip so you have mods\\NoCodeRules\\mod.json, then Modifications, tick SC Mod Kit and No Code Rules, Apply and Restart.\n\nMade with the SC Mod Kit template NoCodeRules: no code, only scmk.json.\n',
            'mod.json': '{\n  "schema_version": 1,\n  "id": "NoCodeRules",\n  "name": "No Code Rules",\n  "version": "0.1.0",\n  "author": "you",\n  "game": ">=0.15",\n  "needs": {\n    "SCModKit": ">=0.3"\n  }\n}\n',
            'scmk.json': '{\n  "_help": "A rule says: when this happens, change that. \\"on\\" is when, \\"if\\" names a switch that must be on, \\"add\\" / \\"sub\\" / \\"set\\" / \\"mult\\" change the heroine\'s numbers, \\"$name\\" is a setting\'s value. Guide: docs/nocode/NUMBERS_AND_RULES.md",\n  "kit": ">=0.3",\n  "title": "No Code Rules",\n  "settings": [\n    {\n      "toggle": "nocoderules_on",\n      "label": "Stamina back after an orgasm",\n      "default": true,\n      "tip": "After an orgasm in battle she catches her breath and gets some stamina back."\n    },\n    {\n      "section": "How much",\n      "show_if": "nocoderules_on"\n    },\n    {\n      "slider": "nocoderules_stamina",\n      "label": "Stamina back",\n      "min": 0,\n      "max": 300,\n      "step": 25,\n      "default": 100,\n      "show_if": "nocoderules_on",\n      "tip": "Stamina is her health in battle. She can\'t go over her maximum."\n    }\n  ],\n  "rules": [\n    {\n      "on": "orgasm",\n      "if": "nocoderules_on",\n      "add": {\n        "stamina": "$nocoderules_stamina"\n      }\n    }\n  ]\n}\n',
        },
        'NoCodeBalance': {
            'README.txt': "No Code Balance 0.1.0 by you\n\nChanges some of Saintly Corruption's numbers: shorter close-up pauses in battle. Switch it on or off on its options page (Modifications > No Code Balance > Options). Needs SC Mod Kit. Made for game 0.15.\n\nInstall: unzip so you have mods\\NoCodeBalance\\mod.json, then Modifications, tick SC Mod Kit and No Code Balance, Apply and Restart.\n\nMade with the SC Mod Kit template NoCodeBalance: no code, only scmk.json.\n",
            'mod.json': '{\n  "schema_version": 1,\n  "id": "NoCodeBalance",\n  "name": "No Code Balance",\n  "version": "0.1.0",\n  "author": "you",\n  "game": ">=0.15",\n  "needs": {\n    "SCModKit": ">=0.3"\n  }\n}\n',
            'scmk.json': '{\n  "_help": "\\"numbers\\" gives some of the game\'s numbers new values. Find the names and the game\'s values in your game index (tools/scmk_game_index.py). Numbers are set when the game starts, so the switch needs a restart. Guide: docs/nocode/NUMBERS_AND_RULES.md",\n  "kit": ">=0.3",\n  "title": "No Code Balance",\n  "settings": [\n    {\n      "toggle": "nocodebalance_on",\n      "label": "Use my numbers",\n      "default": true,\n      "at_once": false,\n      "tip": "Shorter pauses for the close-ups in battle. Applies after a restart."\n    },\n    {\n      "note": "Changes apply after a restart."\n    }\n  ],\n  "numbers": {\n    "switch": "nocodebalance_on",\n    "LEWD_ANIMATION_PAUSE": 0.5,\n    "ANIMATION_PAUSE": 0.4\n  }\n}\n',
        },
        'NoCodePictures': {
            'README.txt': 'No Code Pictures 0.1.0 by you\n\nA picture pack for Saintly Corruption with an on/off switch on its options page (Modifications > No Code Pictures > Options). Needs SC Mod Kit. Made for game 0.15 exactly: on another game version the player gets a warning, since its pictures may have changed. Check them, then raise "game" in mod.json.\n\nInstall: unzip so you have mods\\NoCodePictures\\mod.json, then Modifications, tick SC Mod Kit and No Code Pictures, Apply and Restart.\n\nMade with the SC Mod Kit template NoCodePictures: no code, only scmk.json and pictures.\n',
            'mod.json': '{\n  "schema_version": 1,\n  "id": "NoCodePictures",\n  "name": "No Code Pictures",\n  "version": "0.1.0",\n  "author": "you",\n  "game": "==0.15",\n  "needs": {\n    "SCModKit": ">=0.3"\n  }\n}\n',
            'scmk.json': '{\n  "_help": "Your pictures go in assets/NoCodePictures/images/, at the same path as the game\'s picture they replace: images/scenes/battle/attack_0_25.png -> assets/NoCodePictures/images/scenes/battle/attack_0_25.png. Guide: docs/nocode/PICTURES.md",\n  "kit": ">=0.3",\n  "title": "No Code Pictures",\n  "settings": [\n    {\n      "toggle": "nocodepictures_on",\n      "label": "Use my pictures",\n      "default": true,\n      "at_once": false,\n      "tip": "Turns the whole pack on or off. Applies after a restart."\n    },\n    {\n      "note": "Changes apply after a restart."\n    }\n  ],\n  "pictures": {\n    "switch": "nocodepictures_on"\n  }\n}\n',
            'assets/NoCodePictures/images/PUT_PICTURES_HERE.txt': 'Put your pictures in this folder, in the same folders and with the same names as the game\'s pictures:\n\n    images/scenes/battle/attack_0_25.png   (the game\'s picture)\n    assets/NoCodePictures/images/scenes/battle/attack_0_25.png   (yours)\n\nSame size as the game\'s picture. Share only pictures you made.\nThe in-game picture finder (SC Mod Kit, Game page, "I make mods", then F7 where the picture is) shows the\nname and size of any picture on screen. From there, "Link my picture" puts a picture of yours (any name) in\nits place, and "Edit in the game" changes the game\'s own picture while it loads (colour, flip, your layer\non top), saved as settings in scmk.json: the game\'s art is never copied.\n',
        },
    }
    # SCMK_MAKER_TEMPLATES-END

    SCMK_MAKER_KINDS = [("NoCodeRules", "mk_kind_rules"), ("NoCodeBalance", "mk_kind_numbers"),
                        ("NoCodePictures", "mk_kind_pictures")]
    SCMK_MAKER_NAMES = {"NoCodeRules": "No Code Rules", "NoCodeBalance": "No Code Balance",
                        "NoCodePictures": "No Code Pictures"}

    def scmk_maker_spaced(mod_id):
        return _scmk_re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", mod_id).replace("_", " ").replace("-", " ").strip()

    def scmk_maker_files(template, mod_id, name=None, author="you"):
        # {path in the mod folder: text}: the template with every name changed to the new mod's
        # (the same renaming as tools/scmk_new.py)
        old_name = SCMK_MAKER_NAMES[template]
        old_prefix = template.lower()
        new_name = name or scmk_maker_spaced(mod_id)
        new_prefix = _scmk_re.sub(r"[^a-z0-9_]", "_", mod_id.lower())

        def rename(text):
            text = text.replace(template, mod_id)
            text = text.replace(template.upper(), new_prefix.upper())
            text = text.replace(old_prefix, new_prefix)
            return text.replace(old_name, new_name)

        out = {}
        for rel, text in SCMK_MAKER_TEMPLATES[template].items():
            text = rename(text)
            if rel == "mod.json":
                text = _scmk_re.sub(r'("author"\s*:\s*")[^"]*(")', r"\g<1>{}\g<2>".format(author.replace('"', "'")), text)
            elif rel == "README.txt":
                text = _scmk_re.sub(r"\bby you\b", "by " + author, text, count=1)
            out[rename(rel)] = text
        return out

    def scmk_maker_make(template, mod_id, name, author, mods_root):
        # writes the new mod's folder; returns its path. A mistake raises ValueError in the player's words.
        if not _scmk_re.match(r"^[A-Za-z][A-Za-z0-9_\-]*$", mod_id or ""):
            raise ValueError(scmk_t("mk_bad_id"))
        dst = _scmk_os.path.join(str(mods_root), mod_id)
        if _scmk_os.path.exists(dst):
            raise ValueError(scmk_t("mk_exists", id=mod_id))
        for rel, text in scmk_maker_files(template, mod_id, name or None, author or "you").items():
            path = _scmk_os.path.join(dst, *rel.split("/"))
            d = _scmk_os.path.dirname(path)
            if not _scmk_os.path.isdir(d):
                _scmk_os.makedirs(d)
            with open(path, "w", encoding="utf-8", newline="\n") as f:
                f.write(text)
        return dst

    # ---- state of the tab ----------------------------------------------------
    SCMK_MAKER = {"kind": 0, "name": "", "author": "", "target": None, "msg": "", "pics": None,
                  "search": "", "found": None, "pick": None, "newtext": "", "check": None,
                  "section": "new",         # the part of the tab on show: new, pics, texts, skills, check
                  "q": {"name": "", "menu": "willpower", "cost": "", "what": "enemy.arousal", "how": "sub", "by": "",
                        "turns": ""},       # the short skill form
                  "skill_rows": None, "skill_errors": None,
                  "pic_mode": None,         # None (the list), "link" or "edit"
                  "pic": None,              # the game picture being linked or edited
                  "link_file": "",
                  "ed": {"brightness": 0.0, "saturation": 1.0, "contrast": 1.0, "tint": "", "flip": "", "layer": ""}}
    SCMK_MAKER_SECTIONS = [("new", "mk_new"), ("pics", "mk_pics"), ("texts", "mk_texts"), ("skills", "mk_skills"),
                           ("check", "mk_check")]

    def scmk_maker_section(name):
        SCMK_MAKER["section"] = name
        SCMK_MAKER["msg"] = ""
        if name == "skills":
            scmk_maker_skills_load()
        renpy.restart_interaction()

    def scmk_maker_on():
        return bool(scmk_get("scmk_g_maker", False))

    def scmk_maker_root():
        try:
            return renpy.store.mod_support.root
        except Exception:
            return _scmk_os.path.join(renpy.config.basedir, "mods")

    def scmk_maker_targets():
        # the enabled mods that have an scmk.json: the ones the finders can write to
        out = []
        for folder, meta in sorted(scmk.active_mods().items()):
            if folder != scmk.me.folder and _scmk_os.path.isfile(_scmk_os.path.join(meta.get("path", ""), "scmk.json")):
                out.append(folder)
        return out

    def scmk_maker_target():
        t = scmk_maker_targets()
        if SCMK_MAKER["target"] not in t:
            SCMK_MAKER["target"] = t[0] if t else None
        return SCMK_MAKER["target"]

    def scmk_maker_next_target():
        t = scmk_maker_targets()
        if t:
            cur = scmk_maker_target()
            SCMK_MAKER["target"] = t[(t.index(cur) + 1) % len(t)]
        if SCMK_MAKER["section"] == "skills":
            scmk_maker_skills_load()
        renpy.restart_interaction()

    def scmk_maker_next_kind():
        SCMK_MAKER["kind"] = (SCMK_MAKER["kind"] + 1) % len(SCMK_MAKER_KINDS)
        renpy.restart_interaction()

    def scmk_maker_say(msg):
        SCMK_MAKER["msg"] = msg
        renpy.restart_interaction()

    def scmk_maker_new():
        template = SCMK_MAKER_KINDS[SCMK_MAKER["kind"]][0]
        mod_id = _scmk_re.sub(r"[^A-Za-z0-9_\-]", "", SCMK_MAKER["name"].title().replace(" ", ""))
        try:
            dst = scmk_maker_make(template, mod_id, SCMK_MAKER["name"].strip() or None,
                                  SCMK_MAKER["author"].strip() or "you", scmk_maker_root())
        except ValueError as e:
            return scmk_maker_say(str(e))
        except Exception as e:
            scmk.log("mod maker: could not write the mod: {}".format(e))
            return scmk_maker_say(scmk_t("mk_failed"))
        scmk.log("mod maker: made {} from {}".format(dst, template))
        try:
            ms = renpy.store.mod_support
            renpy.save_persistent()
            ms.apply(set(ms.active) | {mod_id})       # the game's own way: switches it on and restarts
        except renpy.game.CONTROL_EXCEPTIONS:
            raise
        except Exception as e:
            scmk.log("mod maker: could not switch it on: {}".format(e))
            scmk_maker_say(scmk_t("mk_made_off", id=mod_id))

    def _scmk_maker_json(folder, change):
        # reads the mod's scmk.json, lets `change(data)` edit it, writes it back (2-space indent)
        meta = scmk.active_mods().get(folder, {})
        path = _scmk_os.path.join(meta.get("path", ""), "scmk.json")
        with open(path, encoding="utf-8-sig") as f:
            data = _scmk_json.loads(f.read())
        change(data)
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(_scmk_json.dumps(data, ensure_ascii=False, indent=2) + "\n")
        return meta.get("path", "")

    def _scmk_maker_mod_json_kit(folder, kit):
        # mod.json's "SCModKit" set to the kit range scmk.json now asks (it wins, and SCModStore reads only it),
        # in place, the rest as written; a legacy mod.json (no schema_version) is left alone
        path = _scmk_os.path.join(scmk.active_mods().get(folder, {}).get("path", ""), "mod.json")
        if not kit or not _scmk_os.path.isfile(path):
            return
        with open(path, "rb") as f:
            raw = f.read().decode("utf-8-sig")
        data = _scmk_json.loads(raw)
        if not isinstance(data, _scmk_bdict) or not isinstance(data.get("schema_version"), int) or data["schema_version"] < 1:
            return
        needs = data.get("needs") if isinstance(data.get("needs"), _scmk_bdict) else _scmk_bdict()
        key = next((k for k in needs if k.casefold() == "scmodkit"), None)
        if key is None:
            needs = _scmk_bdict([("SCModKit", kit)] + list(needs.items()))
        else:
            needs[key] = kit
        data["needs"] = needs
        nl = "\r\n" if "\r\n" in raw else "\n"
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write(_scmk_json.dumps(data, ensure_ascii=False, indent=2).replace("\n", nl) + nl)

    # ---- picture finder --------------------------------------------------------
    _SCMK_PIC_EXT = (".png", ".jpg", ".jpeg", ".webp", ".avif", ".gif", ".bmp")

    def scmk_maker_pictures():
        # the picture files of everything on screen (not the kit's own windows)
        found, seen = [], set()

        def walk(d, depth):
            if d is None or id(d) in seen or depth > 30:
                return
            seen.add(id(d))
            fn = getattr(d, "filename", None)
            if isinstance(fn, str) and fn.lower().endswith(_SCMK_PIC_EXT) and fn not in found:
                found.append(fn)
            try:
                kids = d.visit()
            except Exception:
                kids = []
            for k in kids or []:
                walk(k, depth + 1)

        try:
            sl = renpy.game.context().scene_lists
            for layer in renpy.config.layers:
                for e in sl.layers.get(layer, []):
                    if getattr(e, "tag", None) in SCMK_KIT_WINDOWS or str(getattr(e, "name", "")).startswith("scmk_"):
                        continue
                    walk(getattr(e, "displayable", None), 0)
        except Exception as e:
            scmk.log("picture finder failed: {}".format(e))
        return found

    def scmk_maker_find_pictures():
        SCMK_MAKER["pics"] = scmk_maker_pictures()
        SCMK_MAKER["section"] = "pics"
        SCMK_MAKER["msg"] = ""
        renpy.restart_interaction()

    def scmk_maker_picture_size(path):
        # "1920 x 1080", or "" if it can't be read
        try:
            w, h = renpy.image_size(path)
            return "{} x {}".format(int(w), int(h))
        except Exception:
            return ""

    SCMK_TINTS = [("", "mk_tint_none"), ("#ffd9a8", "mk_tint_warm"), ("#a8c8ff", "mk_tint_cold"), ("#ff9a9a", "mk_tint_red"),
                  ("#a8ffa8", "mk_tint_green"), ("#8a9cff", "mk_tint_blue"), ("#ffe27a", "mk_tint_gold"), ("#d6a8ff", "mk_tint_purple")]
    SCMK_FLIP_CHOICES = [("", "mk_flip_none"), ("horizontal", "mk_flip_h"), ("vertical", "mk_flip_v"), ("both", "mk_flip_both")]
    SCMK_ED_DEFAULTS = {"brightness": 0.0, "saturation": 1.0, "contrast": 1.0, "tint": "", "flip": "", "layer": ""}

    def _scmk_maker_pictures_part(folder):
        # the mod's "pictures" part, as a dict (true becomes {})
        meta = scmk.active_mods().get(folder, {})
        path = _scmk_os.path.join(meta.get("path", ""), "scmk.json")
        try:
            with open(path, encoding="utf-8-sig") as f:
                pics = _scmk_json.loads(f.read()).get("pictures")
        except Exception:
            pics = None
        return pics if isinstance(pics, _scmk_bdict) else {}

    def _scmk_maker_open_dir(d):
        try:
            renpy.run(OpenDirectory(d))
        except Exception:
            try:
                _scmk_os.startfile(d)
            except Exception:
                pass

    def scmk_maker_pic_back():
        SCMK_MAKER["pic_mode"] = None
        SCMK_MAKER["pic"] = None
        renpy.restart_interaction()

    # ---- link: the game's picture -> a picture of yours ----
    def scmk_maker_link_open(path):
        folder = scmk_maker_target()
        if not folder:
            return scmk_maker_say(scmk_t("mk_no_target"))
        SCMK_MAKER["pic_mode"], SCMK_MAKER["pic"], SCMK_MAKER["msg"] = "link", path, ""
        SCMK_MAKER["link_file"] = _scmk_maker_pictures_part(folder).get("link", {}).get(path) or path.rsplit("/", 1)[-1]
        renpy.restart_interaction()

    def scmk_maker_link_save():
        folder, path = scmk_maker_target(), SCMK_MAKER["pic"]
        mine = SCMK_MAKER["link_file"].strip().replace("\\", "/").lstrip("/")
        if not folder or not path or not mine or ".." in mine.split("/"):
            return scmk_maker_say(scmk_t("mk_failed"))
        try:
            meta = scmk.active_mods().get(folder, {})
            dst_dir = _scmk_os.path.join(meta.get("path", ""), "assets", folder, *mine.split("/")[:-1])
            if not _scmk_os.path.isdir(dst_dir):
                _scmk_os.makedirs(dst_dir)

            def add_link(j):
                pics = j.get("pictures")
                pics = pics if isinstance(pics, _scmk_bdict) else {}
                pics.setdefault("link", {})[path] = mine
                j["pictures"] = pics
            _scmk_maker_json(folder, add_link)
            scmk.log("mod maker: {} links {} to its {}".format(folder, path, mine))
            _scmk_maker_open_dir(dst_dir)
            SCMK_MAKER["pic_mode"] = None
            scmk_maker_say(scmk_t("mk_link_done", name=mine.rsplit("/", 1)[-1], size=scmk_maker_picture_size(path),
                                  path="mods/{}/assets/{}/{}".format(folder, folder, "/".join(mine.split("/")[:-1])).rstrip("/")))
        except Exception as e:
            scmk.log("mod maker: saving the link failed: {}".format(e))
            scmk_maker_say(scmk_t("mk_failed"))

    # ---- edit: the game's picture, changed in memory ----
    def scmk_maker_edit_open(path):
        folder = scmk_maker_target()
        if not folder:
            return scmk_maker_say(scmk_t("mk_no_target"))
        saved = _scmk_maker_pictures_part(folder).get("edit", {}).get(path) or {}
        ed = SCMK_MAKER["ed"]
        ed.clear()
        ed.update(SCMK_ED_DEFAULTS)
        for k in SCMK_ED_DEFAULTS:
            if saved.get(k) is not None:
                ed[k] = saved[k]
        SCMK_MAKER["pic_mode"], SCMK_MAKER["pic"], SCMK_MAKER["msg"] = "edit", path, ""
        renpy.restart_interaction()

    def scmk_maker_ed_spec(resolve_layer=False):
        # the edits as saved in scmk.json: only what differs from the game's picture
        ed, out = SCMK_MAKER["ed"], {}
        for k in ("brightness", "saturation", "contrast"):
            v = round(float(ed.get(k, SCMK_ED_DEFAULTS[k])), 2)
            if v != SCMK_ED_DEFAULTS[k]:
                out[k] = v
        for k in ("tint", "flip"):
            if ed.get(k):
                out[k] = ed[k]
        layer = (ed.get("layer") or "").strip().replace("\\", "/").lstrip("/")
        if layer:
            out["layer"] = layer
            if resolve_layer:
                full = "assets/{}/{}".format(scmk_maker_target(), layer)
                if renpy.loadable(full):
                    out["layer"] = full
                else:
                    del out["layer"]
        return out

    def scmk_maker_ed_cycle(key, choices):
        vals = [v for v, _ in choices]
        cur = SCMK_MAKER["ed"].get(key) or ""
        SCMK_MAKER["ed"][key] = vals[(vals.index(cur) + 1) % len(vals)] if cur in vals else vals[0]
        renpy.restart_interaction()

    def scmk_maker_ed_label(key, choices):
        cur = SCMK_MAKER["ed"].get(key) or ""
        for v, text in choices:
            if v == cur:
                return scmk_t(text)
        return cur

    def scmk_maker_preview(path, size=(400, 225)):
        # the game's picture with the edits on show, for the preview (in memory, like in the game)
        try:
            w, h = renpy.image_size(path)
            d = scmk_picture_edited(SCMKRawPicture(path), scmk_maker_ed_spec(resolve_layer=True), (int(w), int(h)))
            return Transform(d, xysize=size, fit="contain")
        except Exception as e:
            scmk.log("mod maker: preview failed: {}".format(e))
            return Null(size[0], size[1])

    def scmk_maker_edit_save():
        folder, path = scmk_maker_target(), SCMK_MAKER["pic"]
        if not folder or not path:
            return scmk_maker_say(scmk_t("mk_failed"))
        spec = scmk_maker_ed_spec()
        try:
            def add_edit(j):
                pics = j.get("pictures")
                pics = pics if isinstance(pics, _scmk_bdict) else {}
                edits = pics.setdefault("edit", {})
                if spec:
                    edits[path] = spec
                else:
                    edits.pop(path, None)
                    if not edits:
                        pics.pop("edit")
                j["pictures"] = pics
            _scmk_maker_json(folder, add_edit)
            scmk.log("mod maker: {} edits {}: {}".format(folder, path, spec))
            SCMK_MAKER["pic_mode"] = None
            scmk_maker_say(scmk_t("mk_ed_saved" if spec else "mk_ed_removed"))
        except Exception as e:
            scmk.log("mod maker: saving the edit failed: {}".format(e))
            scmk_maker_say(scmk_t("mk_failed"))

    def scmk_maker_edit_remove():
        SCMK_MAKER["ed"].update(SCMK_ED_DEFAULTS)
        scmk_maker_edit_save()

    # ---- text finder -------------------------------------------------------------
    def scmk_maker_find_texts(query, limit=40):
        # [(key, text)] of the game's texts in the player's language that contain query (in the key or the text)
        q = (query or "").strip().casefold()
        if len(q) < 2:
            return []
        out = []
        tr = getattr(renpy.store, "translation", None)
        for k, v in (vars(tr).items() if tr is not None else []):
            if "." in k and isinstance(v, str) and (q in v.casefold() or q in k.casefold()):
                out.append((k, v))
        out.sort(key=lambda kv: (len(kv[1]), kv[0]))      # short texts (buttons, names) first
        return out[:limit]

    def scmk_maker_short(text, n=180):
        # a long text cut for the list, with Ren'Py's {tags} taken out
        plain = _scmk_re.sub(r"\{+[^{}]*\}+", "", text).replace("\n", " ")       # {tags} and {{escaped}} ones
        return plain if len(plain) <= n else plain[:n - 3].rsplit(" ", 1)[0] + "..."

    def scmk_maker_search():
        SCMK_MAKER["found"] = scmk_maker_find_texts(SCMK_MAKER["search"])
        SCMK_MAKER["pick"] = None
        SCMK_MAKER["section"] = "texts"
        SCMK_MAKER["msg"] = ""
        renpy.restart_interaction()

    def scmk_maker_pick(key, text):
        SCMK_MAKER["pick"] = key
        SCMK_MAKER["newtext"] = text
        renpy.restart_interaction()

    def scmk_maker_save_text():
        folder, key, text = scmk_maker_target(), SCMK_MAKER["pick"], SCMK_MAKER["newtext"]
        if not folder:
            return scmk_maker_say(scmk_t("mk_no_target"))
        if not key:
            return
        lang = _scmk_lang()
        try:
            def add_text(j):
                j.setdefault("texts", {}).setdefault(lang, {})[key] = text
            _scmk_maker_json(folder, add_text)
            tr = getattr(renpy.store, "translation", None)
            if tr is not None:
                setattr(tr, key, text)          # shown at once; the mod applies it from now on
            scmk.log("mod maker: {} text {} saved in {}".format(lang, key, folder))
            SCMK_MAKER["pick"] = None
            SCMK_MAKER["found"] = scmk_maker_find_texts(SCMK_MAKER["search"])
            scmk_maker_say(scmk_t("mk_text_saved", mod=folder))
        except Exception as e:
            scmk.log("mod maker: saving the text failed: {}".format(e))
            scmk_maker_say(scmk_t("mk_failed"))

    # ---- skills and statuses ---------------------------------------------------------
    SCMK_MAKER_Q_MENUS = ("willpower", "stamina")
    SCMK_MAKER_Q_HOWS = ("sub", "add")
    SCMK_MAKER_Q_WHATS = SCMK_FORM_ENEMY + SCMK_FORM_HER

    def scmk_maker_q_cycle(key, choices):
        q = SCMK_MAKER["q"]
        q[key] = choices[(list(choices).index(q[key]) + 1) % len(choices)] if q[key] in choices else choices[0]
        renpy.restart_interaction()

    def scmk_maker_skills_load():
        # the target mod's statuses and skills in one line each, and what the checker says about its scmk.json
        folder, rows, errors = scmk_maker_target(), [], []
        if folder:
            path = _scmk_os.path.join(scmk.active_mods()[folder].get("path", ""), "scmk.json")
            try:
                with open(path, encoding="utf-8-sig") as f:
                    data, errors = scmk_json_check(f.read(), known_statuses=scmk_known_statuses())
                data = data if isinstance(data, _scmk_bdict) else {}
                statuses = [s for s in data.get("statuses") or [] if isinstance(s, _scmk_bdict)]
                rows = [scmk_form_status_words(s) for s in statuses]
                rows += [scmk_form_skill_words(s, statuses) for s in data.get("skills") or [] if isinstance(s, _scmk_bdict)]
            except Exception as e:
                errors = ["the file can't be read: {}".format(e)]
        SCMK_MAKER["skill_rows"], SCMK_MAKER["skill_errors"] = rows, errors

    def scmk_maker_quick_save():
        # the short form into the target mod's scmk.json: a skill, and a status for its wait
        folder = scmk_maker_target()
        if not folder:
            return scmk_maker_say(scmk_t("mk_no_target"))
        q = SCMK_MAKER["q"]
        name = q["name"].strip()
        if not name:
            return scmk_maker_say(scmk_t("mk_q_no_name"))
        cost, by = _scmk_form_number(q["cost"] or "0"), _scmk_form_number(q["by"])
        turns = _scmk_form_number(q["turns"] or "0")
        if not (_scmk_is_num(cost) and cost >= 0 and _scmk_is_num(by) and isinstance(turns, int) and turns >= 0):
            return scmk_maker_say(scmk_t("mk_q_numbers"))
        f = {"name": name, "menu": q["menu"], "cost": q["cost"], "cost_type": q["menu"],
             "target": "enemy" if q["what"].startswith("enemy.") else "none",
             "how1": q["how"], "what1": q["what"], "by1": q["by"]}
        made = {}

        def add(j):
            entries = [e for part in ("statuses", "skills") for e in j.get(part) or [] if isinstance(e, _scmk_bdict)]
            if any(scmk_form_name(e) == name for e in j.get("skills") or [] if isinstance(e, _scmk_bdict)):
                raise ValueError(scmk_t("mk_q_taken", name=name))      # the same name twice: refused
            taken = [e.get("key") for e in entries]
            key = scmk_form_key(folder, name, taken=taken, kind="skill")
            if turns:
                wait = key + "_wait"
                st = scmk_form_status({"key": wait, "name": name, "icon": "debuff", "turns": turns,
                                       "battle_only": True}, folder)
                f.update(not_while=wait, give=wait)
                j.setdefault("statuses", []).append(st)
            made["sk"] = sk = scmk_form_skill(dict(f, key=key), folder)
            j.setdefault("skills", []).append(sk)
            j["kit"] = scmk_form_kit_need(j.get("kit"))     # skills came in kit 0.7.2: an older kit says so
            made["kit"] = j["kit"]                           # and mod.json's "SCModKit", which wins
        try:
            _scmk_maker_json(folder, add)
            _scmk_maker_mod_json_kit(folder, made.get("kit"))
        except ValueError as e:
            return scmk_maker_say(str(e))
        except Exception as e:
            scmk.log("mod maker: saving the skill failed: {}".format(e))
            return scmk_maker_say(scmk_t("mk_failed"))
        scmk.log("mod maker: skill {} saved in {}".format(made["sk"]["key"], folder))
        scmk_maker_skills_load()
        scmk_maker_say(scmk_t("mk_q_saved", mod=folder))

    # ---- check my mods -------------------------------------------------------------
    def scmk_maker_check_all():
        out = []
        for folder in scmk_maker_targets():
            path = _scmk_os.path.join(scmk.active_mods()[folder].get("path", ""), "scmk.json")
            try:
                with open(path, encoding="utf-8-sig") as f:
                    _, errors = scmk_json_check(f.read(), known_statuses=scmk_known_statuses())
            except Exception as e:
                errors = ["the file can't be read: {}".format(e)]
            out.append((folder, errors))
        SCMK_MAKER["check"] = out
        SCMK_MAKER["section"] = "check"
        SCMK_MAKER["msg"] = ""
        renpy.restart_interaction()

    def scmk_maker_key():
        # the picture finder's key: the window on the Make mods tab, with the pictures that were on screen
        if not scmk_maker_on():
            return
        pics = scmk_maker_pictures()
        SCMK_MAKER["pics"] = pics
        SCMK_MAKER["section"] = "pics"
        SCMK_MAKER["msg"] = ""
        scmk_open("_maker")

    # inputs on the tab (only one types at a time; a click on a field picks it)
    SCMK_IN_NAME = DictInputValue(SCMK_MAKER, "name", default=False)
    SCMK_IN_AUTHOR = DictInputValue(SCMK_MAKER, "author", default=False)
    SCMK_IN_SEARCH = DictInputValue(SCMK_MAKER, "search", default=False, returnable=False)
    SCMK_IN_TEXT = DictInputValue(SCMK_MAKER, "newtext", default=False)
    SCMK_IN_LINK = DictInputValue(SCMK_MAKER, "link_file", default=False)
    SCMK_IN_LAYER = DictInputValue(SCMK_MAKER["ed"], "layer", default=False)
    SCMK_IN_Q = {k: DictInputValue(SCMK_MAKER["q"], k, default=False) for k in ("name", "cost", "by", "turns")}

init -899 python:
    # F7 only while "I make mods" is on, so it doesn't take the key from other mods for players
    SCMK_PICFINDER = scmk.me.key("picfinder", "K_F7" if scmk_get("scmk_g_maker", False) else "",
                                 lambda: scmk_maker_key(), lambda: scmk_t("key_picfinder"))

    def _scmk_maker_key_default(on):
        SCMK_PICFINDER.default = "K_F7" if on else ""
        _scmk_keys_apply()

screen scmk_maker_field(label, value, width):
    style_prefix "scmk"
    hbox:
        spacing 14
        fixed:
            xysize (200, 40)
            text label size 20 color "#e2d6c4" yalign 0.5
        button:
            xsize width - 214
            ysize 40
            background scmk_art("row_normal", (width - 214, 40))
            hover_background scmk_art("row_normal", (width - 214, 40), True)
            action value.Toggle()
            input value value size 20 color "#ffc866" xpos 10 yalign 0.5 length 60

screen scmk_maker_cycle(label, value, act, width):
    style_prefix "scmk"
    button:
        xysize (width, 42)
        padding (0, 0)
        background scmk_art("row_normal", (width, 42))
        hover_background scmk_art("row_normal", (width, 42), True)
        action act
        text label size 20 color "#e2d6c4" xpos 14 yalign 0.5
        text value size 20 color "#ffc866" xalign 1.0 xoffset -16 yalign 0.5 substitute False

screen scmk_maker_btn(label, act):
    style_prefix "scmk"
    textbutton label action act text_size 19 text_color "#c9b9a4" text_hover_color "#ffc866"

screen scmk_maker_target_row(width):
    style_prefix "scmk"
    if scmk_maker_target():
        button:
            xysize (width, 42)
            padding (0, 0)
            background scmk_art("row_normal", (width, 42))
            hover_background scmk_art("row_normal", (width, 42), True)
            action Function(scmk_maker_next_target)
            text scmk_t("mk_target_is") size 20 color "#e2d6c4" xpos 14 yalign 0.5
            text scmk_maker_target() size 20 color "#ffc866" xalign 1.0 xoffset -16 yalign 0.5 substitute False
    else:
        text scmk_t("mk_no_target") size 17 color "#e0846a" xsize width

screen scmk_maker_page(width):
    style_prefix "scmk"
    vbox:
        spacing 8
        # the five parts
        $ sec_w = (width - 8 * (len(SCMK_MAKER_SECTIONS) - 1)) // len(SCMK_MAKER_SECTIONS)
        hbox:
            spacing 8
            for sec, sec_text in SCMK_MAKER_SECTIONS:
                button:
                    xysize (sec_w, 44)
                    padding (0, 0)
                    background scmk_art("row_selected" if SCMK_MAKER["section"] == sec else "row_normal", (sec_w, 44))
                    hover_background scmk_art("row_normal", (sec_w, 44), True)
                    action Function(scmk_maker_section, sec)
                    text scmk_t(sec_text) size 17 color "#e2d6c4" align (0.5, 0.5) text_align 0.5 xsize sec_w - 8
        null height 4
        if SCMK_MAKER["msg"]:
            text SCMK_MAKER["msg"] size 18 color "#80d080" xsize width substitute False

        if SCMK_MAKER["section"] == "new":
            text scmk_t("mk_new_help") size 16 color "#8a7f70" xsize width
            button:
                xysize (width, 42)
                padding (0, 0)
                background scmk_art("row_normal", (width, 42))
                hover_background scmk_art("row_normal", (width, 42), True)
                action Function(scmk_maker_next_kind)
                text scmk_t("mk_kind") size 20 color "#e2d6c4" xpos 14 yalign 0.5
                text scmk_t(SCMK_MAKER_KINDS[SCMK_MAKER["kind"]][1]) size 20 color "#ffc866" xalign 1.0 xoffset -16 yalign 0.5
            use scmk_maker_field(scmk_t("mk_name"), SCMK_IN_NAME, width)
            use scmk_maker_field(scmk_t("mk_author"), SCMK_IN_AUTHOR, width)
            use scmk_maker_btn(scmk_t("mk_make"), Function(scmk_maker_new))

        elif SCMK_MAKER["section"] == "pics":
            text scmk_t("mk_pics_help", key=scmk_key_bound_text("SCModKit.picfinder")) size 16 color "#8a7f70" xsize width
            use scmk_maker_target_row(width)
            if SCMK_MAKER["pic_mode"] == "link":
                use scmk_maker_link_panel(width)
            elif SCMK_MAKER["pic_mode"] == "edit":
                use scmk_maker_edit_panel(width)
            else:
                use scmk_maker_btn(scmk_t("mk_pics_find"), Function(scmk_maker_find_pictures))
                if SCMK_MAKER["pics"] is not None:
                    if not SCMK_MAKER["pics"]:
                        text scmk_t("mk_pics_none") size 17 color "#e2d6c4"
                    for p in SCMK_MAKER["pics"]:
                        hbox:
                            spacing 12
                            text p size 15 color "#e2d6c4" xsize width - 400 yalign 0.5 substitute False
                            text scmk_maker_picture_size(p) size 14 color "#8a7f70" xsize 90 yalign 0.5
                            textbutton scmk_t("mk_pic_link_btn") action Function(scmk_maker_link_open, p) text_size 15 yalign 0.5 text_color "#c9b9a4" text_hover_color "#ffc866"
                            textbutton scmk_t("mk_pic_edit_btn") action Function(scmk_maker_edit_open, p) text_size 15 yalign 0.5 text_color "#c9b9a4" text_hover_color "#ffc866"

        elif SCMK_MAKER["section"] == "texts":
            text scmk_t("mk_texts_help") size 16 color "#8a7f70" xsize width
            use scmk_maker_target_row(width)
            use scmk_maker_field(scmk_t("mk_search"), SCMK_IN_SEARCH, width)
            use scmk_maker_btn(scmk_t("mk_search_go"), Function(scmk_maker_search))
            if SCMK_MAKER["found"] is not None:
                if not SCMK_MAKER["found"]:
                    text scmk_t("mk_texts_none") size 17 color "#e2d6c4"
                for k, v in SCMK_MAKER["found"]:
                    if SCMK_MAKER["pick"] == k:
                        text k size 14 color "#8a7f70" substitute False
                        use scmk_maker_field(scmk_t("mk_new_text"), SCMK_IN_TEXT, width)
                        use scmk_maker_btn(scmk_t("mk_text_save"), Function(scmk_maker_save_text))
                    else:
                        button:
                            xsize width
                            padding (6, 4)
                            background None
                            hover_background Solid("#ffffff10")
                            action Function(scmk_maker_pick, k, v)
                            vbox:
                                text k size 14 color "#8a7f70" substitute False
                                text scmk_maker_short(v) size 17 color "#e2d6c4" xsize width - 12 substitute False

        elif SCMK_MAKER["section"] == "skills":
            text scmk_t("mk_skills_help") size 16 color "#8a7f70" xsize width
            use scmk_maker_target_row(width)
            if SCMK_MAKER["skill_rows"]:
                for r in SCMK_MAKER["skill_rows"]:
                    text r size 16 color "#e2d6c4" xsize width substitute False
            elif SCMK_MAKER["skill_rows"] is not None and scmk_maker_target():
                text scmk_t("mk_skills_none") size 16 color "#8a7f70"
            for e in SCMK_MAKER["skill_errors"] or []:
                text e size 15 color "#e0846a" xsize width substitute False
            if scmk_maker_target():
                null height 6
                text scmk_t("mk_q_title") size 20 color "#e2d6c4"
                use scmk_maker_field(scmk_t("mk_q_name"), SCMK_IN_Q["name"], width)
                use scmk_maker_cycle(scmk_t("mk_q_menu"), scmk_t("mk_q_menu_" + SCMK_MAKER["q"]["menu"]), Function(scmk_maker_q_cycle, "menu", SCMK_MAKER_Q_MENUS), width)
                use scmk_maker_field(scmk_t("mk_q_cost"), SCMK_IN_Q["cost"], width)
                use scmk_maker_cycle(scmk_t("mk_q_what"), SCMK_MAKER["q"]["what"], Function(scmk_maker_q_cycle, "what", SCMK_MAKER_Q_WHATS), width)
                use scmk_maker_cycle(scmk_t("mk_q_how"), scmk_t("mk_q_how_" + SCMK_MAKER["q"]["how"]), Function(scmk_maker_q_cycle, "how", SCMK_MAKER_Q_HOWS), width)
                use scmk_maker_field(scmk_t("mk_q_by"), SCMK_IN_Q["by"], width)
                use scmk_maker_field(scmk_t("mk_q_turns"), SCMK_IN_Q["turns"], width)
                use scmk_maker_btn(scmk_t("mk_q_save"), Function(scmk_maker_quick_save))

        else:
            use scmk_maker_btn(scmk_t("mk_check_go"), Function(scmk_maker_check_all))
            if SCMK_MAKER["check"] is not None:
                if not SCMK_MAKER["check"]:
                    text scmk_t("mk_no_target") size 17 color "#e2d6c4"
                for folder, errors in SCMK_MAKER["check"]:
                    text "{}: {}".format(folder, scmk_t("mk_check_ok") if not errors else "") size 18 color ("#80d080" if not errors else "#e0846a") substitute False
                    for e in errors:
                        text "    " + e size 16 color "#e0846a" xsize width substitute False

screen scmk_maker_link_panel(width):
    style_prefix "scmk"
    vbox:
        spacing 8
        text scmk_t("mk_link_title", name=SCMK_MAKER["pic"], size=scmk_maker_picture_size(SCMK_MAKER["pic"])) size 19 color "#ffc866" xsize width substitute False
        text scmk_t("mk_link_help", mod=scmk_maker_target()) size 16 color "#8a7f70" xsize width
        use scmk_maker_field(scmk_t("mk_link_file"), SCMK_IN_LINK, width)
        hbox:
            spacing 24
            use scmk_maker_btn(scmk_t("mk_link_save"), Function(scmk_maker_link_save))
            use scmk_maker_btn(scmk_t("mk_ed_back"), Function(scmk_maker_pic_back))

screen scmk_maker_slider(label, key, rng, offset, width):
    style_prefix "scmk"
    hbox:
        spacing 10
        text label size 17 color "#e2d6c4" xsize 120 yalign 0.5
        bar value DictValue(SCMK_MAKER["ed"], key, rng, offset=offset, step=0.05) xsize width - 190 ysize 14 yalign 0.5:
            left_bar Solid("#c99a52")
            right_bar Solid("#2a221c")
            thumb Solid("#ffc866", xsize=6)
        text "{:.2f}".format(float(SCMK_MAKER["ed"].get(key, 0))) size 16 color "#ffc866" yalign 0.5

screen scmk_maker_choice_row(label, key, choices, width):
    style_prefix "scmk"
    button:
        xysize (width, 34)
        padding (0, 0)
        background scmk_art("row_normal", (width, 34))
        hover_background scmk_art("row_normal", (width, 34), True)
        action Function(scmk_maker_ed_cycle, key, choices)
        text label size 17 color "#e2d6c4" xpos 10 yalign 0.5
        text scmk_maker_ed_label(key, choices) size 17 color "#ffc866" xalign 1.0 xoffset -12 yalign 0.5

screen scmk_maker_edit_panel(width):
    style_prefix "scmk"
    vbox:
        spacing 8
        text scmk_t("mk_ed_title", name=SCMK_MAKER["pic"]) size 19 color "#ffc866" xsize width substitute False
        hbox:
            spacing 16
            frame:
                padding (0, 0)
                background Solid("#100d0c")
                xysize (360, 203)
                add scmk_maker_preview(SCMK_MAKER["pic"], (360, 203)) align (0.5, 0.5)
            vbox:
                spacing 6
                use scmk_maker_slider(scmk_t("mk_ed_brightness"), "brightness", 1.0, -0.5, width - 376)
                use scmk_maker_slider(scmk_t("mk_ed_saturation"), "saturation", 2.0, 0.0, width - 376)
                use scmk_maker_slider(scmk_t("mk_ed_contrast"), "contrast", 1.5, 0.25, width - 376)
                use scmk_maker_choice_row(scmk_t("mk_ed_tint"), "tint", SCMK_TINTS, width - 376)
                use scmk_maker_choice_row(scmk_t("mk_ed_flip"), "flip", SCMK_FLIP_CHOICES, width - 376)
        use scmk_maker_field(scmk_t("mk_ed_layer"), SCMK_IN_LAYER, width)
        text scmk_t("mk_ed_layer_help", mod=scmk_maker_target()) size 15 color "#8a7f70" xsize width
        text scmk_t("mk_ed_note") size 15 color "#9fd49a" xsize width
        hbox:
            spacing 24
            use scmk_maker_btn(scmk_t("mk_ed_save"), Function(scmk_maker_edit_save))
            use scmk_maker_btn(scmk_t("mk_ed_remove"), Function(scmk_maker_edit_remove))
            use scmk_maker_btn(scmk_t("mk_ed_back"), Function(scmk_maker_pic_back))
