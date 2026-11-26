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
# - Picture finder: the files of the pictures on screen (open the window, or
#   press its key, where the picture is). "Copy to my mod" puts the game's
#   picture at the right place in your mod, ready to edit.
# - Text finder: search the game's texts in your language, change one, and it
#   is saved in your mod's scmk.json (and shown at once).
# - Check my mods: every scmk.json checked, mistakes in plain words.
#
# The kinds are the same as the modder download's templates NoCodeRules,
# NoCodeBalance and NoCodePictures (the self-tests make sure of it).

init -900 python:

    # ---- the templates (kept the same as template/NoCode*; tools/scmk_maker_sync.py writes this) ----
    # SCMK_MAKER_TEMPLATES-BEGIN
    SCMK_MAKER_TEMPLATES = {
        'NoCodeRules': {
            'README.txt': 'No Code Rules 0.1.0 by you\n\nAfter an orgasm in battle the heroine gets some stamina back. How much is set on its options page (Modifications > No Code Rules > Options), and applies at once. Needs SC Mod Kit. Made for game 0.15.\n\nInstall: unzip so you have mods\\NoCodeRules\\mod.json, then Modifications, tick SC Mod Kit and No Code Rules, Apply and Restart.\n\nMade with the SC Mod Kit template NoCodeRules: no code, only scmk.json.\n',
            'mod.json': '{\n  "name": "No Code Rules",\n  "author": "you",\n  "version": "0.1.0"\n}\n',
            'scmk.json': '{\n  "_help": "A rule says: when this happens, change that. \\"on\\" is when, \\"if\\" names a switch that must be on, \\"add\\" / \\"sub\\" / \\"set\\" / \\"mult\\" change the heroine\'s numbers, \\"$name\\" is a setting\'s value. Guide: docs/nocode/NUMBERS_AND_RULES.md",\n  "game": ">=0.15",\n  "title": "No Code Rules",\n  "settings": [\n    {\n      "toggle": "nocoderules_on",\n      "label": "Stamina back after an orgasm",\n      "default": true,\n      "tip": "After an orgasm in battle she catches her breath and gets some stamina back."\n    },\n    {\n      "section": "How much",\n      "show_if": "nocoderules_on"\n    },\n    {\n      "slider": "nocoderules_stamina",\n      "label": "Stamina back",\n      "min": 0,\n      "max": 300,\n      "step": 25,\n      "default": 100,\n      "show_if": "nocoderules_on",\n      "tip": "Stamina is her health in battle. She can\'t go over her maximum."\n    }\n  ],\n  "rules": [\n    {\n      "on": "orgasm",\n      "if": "nocoderules_on",\n      "add": {\n        "stamina": "$nocoderules_stamina"\n      }\n    }\n  ]\n}\n',
        },
        'NoCodeBalance': {
            'README.txt': "No Code Balance 0.1.0 by you\n\nChanges some of Saintly Corruption's numbers: shorter close-up pauses in battle. Switch it on or off on its options page (Modifications > No Code Balance > Options). Needs SC Mod Kit. Made for game 0.15.\n\nInstall: unzip so you have mods\\NoCodeBalance\\mod.json, then Modifications, tick SC Mod Kit and No Code Balance, Apply and Restart.\n\nMade with the SC Mod Kit template NoCodeBalance: no code, only scmk.json.\n",
            'mod.json': '{\n  "name": "No Code Balance",\n  "author": "you",\n  "version": "0.1.0"\n}\n',
            'scmk.json': '{\n  "_help": "\\"numbers\\" gives some of the game\'s numbers new values. Find the names and the game\'s values in your game index (tools/scmk_game_index.py). Numbers are set when the game starts, so the switch needs a restart. Guide: docs/nocode/NUMBERS_AND_RULES.md",\n  "game": ">=0.15",\n  "title": "No Code Balance",\n  "settings": [\n    {\n      "toggle": "nocodebalance_on",\n      "label": "Use my numbers",\n      "default": true,\n      "at_once": false,\n      "tip": "Shorter pauses for the close-ups in battle. Applies after a restart."\n    },\n    {\n      "note": "Changes apply after a restart."\n    }\n  ],\n  "numbers": {\n    "switch": "nocodebalance_on",\n    "LEWD_ANIMATION_PAUSE": 0.5,\n    "ANIMATION_PAUSE": 0.4\n  }\n}\n',
        },
        'NoCodePictures': {
            'README.txt': 'No Code Pictures 0.1.0 by you\n\nA picture pack for Saintly Corruption with an on/off switch on its options page (Modifications > No Code Pictures > Options). Needs SC Mod Kit. Made for game 0.15.\n\nInstall: unzip so you have mods\\NoCodePictures\\mod.json, then Modifications, tick SC Mod Kit and No Code Pictures, Apply and Restart.\n\nMade with the SC Mod Kit template NoCodePictures: no code, only scmk.json and pictures.\n',
            'mod.json': '{\n  "name": "No Code Pictures",\n  "author": "you",\n  "version": "0.1.0"\n}\n',
            'scmk.json': '{\n  "_help": "Your pictures go in assets/NoCodePictures/images/, at the same path as the game\'s picture they replace: images/scenes/battle/attack_0_25.png -> assets/NoCodePictures/images/scenes/battle/attack_0_25.png. Guide: docs/nocode/PICTURES.md",\n  "game": "==0.15",\n  "title": "No Code Pictures",\n  "settings": [\n    {\n      "toggle": "nocodepictures_on",\n      "label": "Use my pictures",\n      "default": true,\n      "at_once": false,\n      "tip": "Turns the whole pack on or off. Applies after a restart."\n    },\n    {\n      "note": "Changes apply after a restart."\n    }\n  ],\n  "pictures": {\n    "switch": "nocodepictures_on"\n  }\n}\n',
            'assets/NoCodePictures/images/PUT_PICTURES_HERE.txt': 'Put your pictures in this folder, in the same folders and with the same names as the game\'s pictures:\n\n    images/scenes/battle/attack_0_25.png   (the game\'s picture)\n    assets/NoCodePictures/images/scenes/battle/attack_0_25.png   (yours)\n\nSame size as the game\'s picture. Ask the game\'s creator before you share edits of its art.\nThe in-game picture finder (SC Mod Kit, Game page, "I make mods") shows the file of any picture on screen\nand copies it here for you.\n',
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
                  "search": "", "found": None, "pick": None, "newtext": "", "check": None}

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
        renpy.restart_interaction()

    def scmk_maker_copy_picture(path):
        folder = scmk_maker_target()
        if not folder:
            return scmk_maker_say(scmk_t("mk_no_target"))
        try:
            meta = scmk.active_mods().get(folder, {})
            dst = _scmk_os.path.join(meta.get("path", ""), "assets", folder, *path.split("/"))
            if _scmk_os.path.exists(dst):
                return scmk_maker_say(scmk_t("mk_pic_there", path="assets/{}/{}".format(folder, path)))
            data = scmk.me.read(path)
            d = _scmk_os.path.dirname(dst)
            if not _scmk_os.path.isdir(d):
                _scmk_os.makedirs(d)
            with open(dst, "wb") as f:
                f.write(data)

            def add_pictures(j):
                pics = j.get("pictures")
                sub = (pics.get("folder", "images") if isinstance(pics, _scmk_bdict) else "images")
                if not pics:
                    j["pictures"] = True
                if not path.startswith(sub.strip("/") + "/"):
                    scmk.log("mod maker: {} is outside the {} folder the mod swaps".format(path, sub))
            _scmk_maker_json(folder, add_pictures)
            scmk.log("mod maker: copied {} to {}".format(path, dst))
            scmk_maker_say(scmk_t("mk_pic_copied", path="mods/{}/assets/{}/{}".format(folder, folder, path)))
        except Exception as e:
            scmk.log("mod maker: copy failed: {}".format(e))
            scmk_maker_say(scmk_t("mk_failed"))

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
        plain = _scmk_re.sub(r"\{[^{}]*\}", "", text).replace("\n", " ")
        return plain if len(plain) <= n else plain[:n - 3].rsplit(" ", 1)[0] + "..."

    def scmk_maker_search():
        SCMK_MAKER["found"] = scmk_maker_find_texts(SCMK_MAKER["search"])
        SCMK_MAKER["pick"] = None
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

    # ---- check my mods -------------------------------------------------------------
    def scmk_maker_check_all():
        out = []
        for folder in scmk_maker_targets():
            path = _scmk_os.path.join(scmk.active_mods()[folder].get("path", ""), "scmk.json")
            try:
                with open(path, encoding="utf-8-sig") as f:
                    _, errors = scmk_json_check(f.read())
            except Exception as e:
                errors = ["the file can't be read: {}".format(e)]
            out.append((folder, errors))
        SCMK_MAKER["check"] = out
        renpy.restart_interaction()

    def scmk_maker_key():
        # the picture finder's key: the window on the Make mods tab, with the pictures that were on screen
        if not scmk_maker_on():
            return
        pics = scmk_maker_pictures()
        scmk_open("_maker")
        SCMK_MAKER["pics"] = pics

    # inputs on the tab (only one types at a time; a click on a field picks it)
    SCMK_IN_NAME = DictInputValue(SCMK_MAKER, "name", default=False)
    SCMK_IN_AUTHOR = DictInputValue(SCMK_MAKER, "author", default=False)
    SCMK_IN_SEARCH = DictInputValue(SCMK_MAKER, "search", default=False, returnable=False)
    SCMK_IN_TEXT = DictInputValue(SCMK_MAKER, "newtext", default=False)

init -899 python:
    scmk.me.key("picfinder", "K_F7", lambda: scmk_maker_key(), lambda: scmk_t("key_picfinder"))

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

screen scmk_maker_btn(label, act):
    style_prefix "scmk"
    textbutton label action act text_size 19 text_color "#c9b9a4" text_hover_color "#ffc866"

screen scmk_maker_page(width):
    style_prefix "scmk"
    vbox:
        spacing 8
        if SCMK_MAKER["msg"]:
            text SCMK_MAKER["msg"] size 18 color "#80d080" xsize width substitute False

        # ---- new mod
        text scmk_t("mk_new") size 21 color "#ffc866"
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

        # ---- my mod
        null height 8
        text scmk_t("mk_target") size 21 color "#ffc866"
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

        # ---- pictures
        null height 8
        text scmk_t("mk_pics") size 21 color "#ffc866"
        text scmk_t("mk_pics_help", key=scmk_key_bound_text("SCModKit.picfinder")) size 16 color "#8a7f70" xsize width
        use scmk_maker_btn(scmk_t("mk_pics_find"), Function(scmk_maker_find_pictures))
        if SCMK_MAKER["pics"] is not None:
            if not SCMK_MAKER["pics"]:
                text scmk_t("mk_pics_none") size 17 color "#e2d6c4"
            for p in SCMK_MAKER["pics"]:
                hbox:
                    spacing 14
                    text p size 16 color "#e2d6c4" xsize width - 200 yalign 0.5 substitute False
                    textbutton scmk_t("mk_pic_copy") action Function(scmk_maker_copy_picture, p) text_size 16 yalign 0.5 text_color "#c9b9a4" text_hover_color "#ffc866"

        # ---- texts
        null height 8
        text scmk_t("mk_texts") size 21 color "#ffc866"
        text scmk_t("mk_texts_help") size 16 color "#8a7f70" xsize width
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

        # ---- check
        null height 8
        text scmk_t("mk_check") size 21 color "#ffc866"
        use scmk_maker_btn(scmk_t("mk_check_go"), Function(scmk_maker_check_all))
        if SCMK_MAKER["check"] is not None:
            if not SCMK_MAKER["check"]:
                text scmk_t("mk_no_target") size 17 color "#e2d6c4"
            for folder, errors in SCMK_MAKER["check"]:
                text "{}: {}".format(folder, scmk_t("mk_check_ok") if not errors else "") size 18 color ("#80d080" if not errors else "#e0846a") substitute False
                for e in errors:
                    text "    " + e size 16 color "#e0846a" xsize width substitute False
