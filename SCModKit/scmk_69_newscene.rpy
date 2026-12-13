#=============================================================================
# scmk_69_newscene.rpy  (SC Mod Kit)
#=============================================================================
#
# Whole new sex events from a mod, made of the game's pictures by reference (nothing is copied):
#
#   MYMOD.scene("mymod_grind", {
#       "title": "Grind", "desire": "pussy", "enemies": ["bandit"],
#       "layers": ["body", "head", "penis"],
#       "pictures": {"body": "images/scenes/sex_event_type_bandit/body.png", ...},
#       "positions": [{"key": "main", "main": True, "cum": ["pussy_in"],
#                      "steps": [{"status": "vaginal_sex", "act": "pussy_fuck", "pictures": {...}}]}],
#       "gallery": {"location": "landingbay", "enemies": ["bandit"]}})
#
# How it runs on the game's own machinery, with no labels of its own per scene (Ren'Py can't make labels):
#   - the scene's profile names the label prepare_<key>_event, as the game's do; it doesn't exist, and the kit's
#     config.missing_label_callback sends it to the kit's scmk_scene_prepare, which reads the scene from
#     str_transition_label (in a fight) or str_gallery_scene (in a replay);
#   - one scene class for every mod scene, SCMKNewScene, kept by the kit under that name so saves load;
#   - the game shows <key>_sprite and <key>_screen: both are made here, drawing the kit's two screens.
# The game's names are known only once it has started (its images at init 500): a scene is checked against them
# then (init 1001); until then MOD.scene checks the spec's own shape.

## api-section: New scenes
## api: MOD.scene(key, spec) -> bool
## Adds a whole new sex event made of the game's pictures (or yours) by reference. `key` is lower case and starts with your mod id (`"mymod_grind"`): it is also the scene's folder name, its gallery id and its profile key, so `scmk.scene.start` works on it (its pictures are its spec's; its `"enemies"` put it in those enemy types' choice). False, with the field named in your log, when the spec is wrong; the game's names (statuses, enemy types, pictures) are checked when the game starts, and a wrong one switches the scene off with a plain warning. A spec changed between a save and its load: a scene going on in the save plays on as saved, a new layer shows from the next scene, and a position key renamed meanwhile sends the main man to jerk turns for the rest of that scene. The spec is described in API.md, "New scenes".
## api: scmk_scene_check(key, spec, mod_id, known=None) -> list
## The mistakes in a scene's spec, as `(field, message)` pairs; empty when it's right. With `known` (the game's names) it checks them too. `scmk.json`'s `"scenes"` and SC Mod Studio use it.

init -899 python:
    # the spec's check: before the data mods are read (scmk_70, init -898), which check their "scenes" with it

    import re as _scmk_ns_re
    import copy as _scmk_ns_copy
    import builtins as _scmk_ns_builtins

    # Python's own kinds: in the game's store dict and list are Ren'Py's revertable ones, which a spec read
    # from scmk.json (plain JSON) is not
    _SCMK_NS_DICT, _SCMK_NS_LIST = _scmk_ns_builtins.dict, _scmk_ns_builtins.list

    SCMK_NEWSCENES = {}            # key -> {"mod", "spec", "ready"}
    SCMK_NEWSCENE_STATE = {"finished": False, "route": False, "prev": None}
    SCMK_NEWSCENE_FIELDS = ("title", "hint", "desire", "limit", "enemies", "layers", "pictures", "positions",
                            "orgasm", "cum_pictures", "end", "gallery", "rig")
    SCMK_NEWSCENE_LABEL = "scmk_scene_prepare"
    SCMK_NEWSCENE_REPLAY = "scmk_scene_replay"

    def _scmk_ns_is_text(v):
        if isinstance(v, str):
            return bool(v.strip())
        return isinstance(v, _SCMK_NS_DICT) and bool(v) and all(isinstance(t, str) and t.strip() for t in v.values())

    def _scmk_ns_texts(v):
        # a text, one or per language -> {lang: text}
        if v is None:
            return {}
        if isinstance(v, str):
            return {"en": v}
        out = dict(v)
        if out and "en" not in out:
            out["en"] = next(iter(out.values()))      # English players get the first language given, not a placeholder
        return out

    def _scmk_ns_num(v):
        return isinstance(v, (int, float)) and not isinstance(v, bool)

    def _scmk_ns_strs(v):
        return isinstance(v, _SCMK_NS_LIST) and all(isinstance(x, str) and x for x in v)

    def scmk_scene_check(key, spec, mod_id, known=None):
        errs = []

        def e(field, msg):
            errs.append((field, msg))

        mine = scmk_form_prefix(mod_id or "")        # the kit's rule for ids: "Example-Mod" -> "example_mod_"
        if not isinstance(key, str) or not _scmk_ns_re.match(r"^[a-z0-9_]+$", key) or not key.startswith(mine) \
                or key == mine:
            e("key", "{!r} must be lower case letters, numbers and _, starting with the mod's id: {}...".format(
                key, mine))
        if not isinstance(spec, _SCMK_NS_DICT):
            e("spec", "a scene is a dict")
            return errs
        extra = sorted(k for k in spec if k not in SCMK_NEWSCENE_FIELDS)
        if extra:
            e("parts", "unknown part(s): {} (it takes: {})".format(", ".join(extra), ", ".join(SCMK_NEWSCENE_FIELDS)))
        if not _scmk_ns_is_text(spec.get("title")):
            e("title", "a text is needed (one, or one per language)")
        if spec.get("hint") is not None and not _scmk_ns_is_text(spec.get("hint")):
            e("hint", "a text (one, or one per language)")
        if spec.get("desire") not in SCMK_SCENE_DESIRES:
            e("desire", "{!r} isn't one of the game's: {}".format(spec.get("desire"), ", ".join(SCMK_SCENE_DESIRES)))
        limit = spec.get("limit", 80)
        if not _scmk_ns_num(limit) or not 0 <= limit <= 100:
            e("limit", "a number from 0 to 100 (the desire she needs), not {!r}".format(limit))
        if not _scmk_ns_strs(spec.get("enemies", [])):
            e("enemies", "a list of enemy types, like [\"bandit\"]")
        layers = spec.get("layers")
        if not _scmk_ns_strs(layers) or not layers or len(set(layers)) != len(layers):
            e("layers", "a list of the scene's layer names, each once, in drawing order")
            layers = []
        pics = []               # (field, picture)

        def layer_pics(field, d):
            if d is None:
                return
            if not isinstance(d, _SCMK_NS_DICT) or not all(isinstance(p, str) and p for p in d.values()):
                e(field, "a dict of layer -> picture (a game path or image name)")
                return
            wrong = sorted(l for l in d if l not in layers)
            if wrong:
                e(field, "no layer {} (the layers: {})".format(", ".join(wrong), ", ".join(layers)))
            pics.extend((field, p) for p in d.values())

        layer_pics("pictures", spec.get("pictures", {}))
        layer_pics("orgasm", spec.get("orgasm"))
        places = [p for p in SCMK_SCENE_CUM if p != "miss"]
        cp = spec.get("cum_pictures")
        if cp is not None:
            if not isinstance(cp, _SCMK_NS_DICT) or not all(isinstance(p, str) and p for p in cp.values()):
                e("cum_pictures", "a dict of place -> picture")
            else:
                wrong = sorted(p for p in cp if p not in places)
                if wrong:
                    e("cum_pictures", "no place {} (the places: {})".format(", ".join(wrong), ", ".join(places)))
                pics.extend(("cum_pictures", p) for p in cp.values())
        statuses = []           # (position, status)
        pos = spec.get("positions")
        if not isinstance(pos, _SCMK_NS_LIST) or not pos or not all(isinstance(p, _SCMK_NS_DICT) for p in pos):
            e("positions", "a list of positions, one of them \"main\": true")
            pos = []
        elif len([p for p in pos if p.get("main") is True]) != 1:
            e("positions", "exactly one position needs \"main\": true (it has {})".format(
                len([p for p in pos if p.get("main") is True])))
        keys = [p.get("key") for p in pos]
        if pos and (not all(isinstance(k, str) and k for k in keys) or len(set(keys)) != len(keys)):
            e("positions", "each position needs its own \"key\"")
        for n, p in enumerate(pos, 1):
            steps = p.get("steps")
            if not isinstance(steps, _SCMK_NS_LIST) or not steps or not all(isinstance(s, _SCMK_NS_DICT) for s in steps):
                e("steps", "position {}: a list of steps, each {{\"status\", \"act\"}}".format(n))
                steps = []
            for m, s in enumerate(steps, 1):
                if not isinstance(s.get("status"), str) or not s.get("status"):
                    e("status", "position {}, step {}: the game's status name, like \"vaginal_sex\"".format(n, m))
                else:
                    statuses.append((n, s["status"]))
                if s.get("act") not in SCMK_SCENE_ACTS:
                    e("act", "position {}, step {}: {!r} isn't one of the game's acts ({})".format(
                        n, m, s.get("act"), ", ".join(SCMK_SCENE_ACTS)))
                layer_pics("pictures", s.get("pictures"))
            cum = p.get("cum", ["miss"])
            if not _scmk_ns_strs(cum) or not cum or any(c not in SCMK_SCENE_CUM for c in cum):
                e("cum", "position {}: a list of places from {}".format(n, ", ".join(SCMK_SCENE_CUM)))
        shared = sorted(set(s for n, s in statuses if len(set(m for m, t in statuses if t == s)) > 1))
        if shared:
            e("status", "{} is in two positions: the game tells the men apart by their status".format(", ".join(shared)))
        end = spec.get("end", "down")
        if not isinstance(end, str) or not end:
            e("end", "\"down\" (back to the fight) or a label of the mod's")
        g = spec.get("gallery")
        if g is not None:
            if not isinstance(g, _SCMK_NS_DICT):
                e("gallery", "a dict: location, enemies, preview")
            else:
                if g.get("location") not in SCMK_SCENE_LOCATIONS:
                    e("location", "{!r} isn't one the gallery knows: {}".format(
                        g.get("location"), ", ".join(SCMK_SCENE_LOCATIONS)))
                if not _scmk_ns_strs(g.get("enemies")) or not g.get("enemies"):
                    e("gallery", "\"enemies\": a list of enemy types for the replay")
                if g.get("preview") is not None:
                    if not isinstance(g["preview"], str):
                        e("gallery", "\"preview\": a picture")
                    else:
                        pics.append(("gallery", g["preview"]))
        if spec.get("rig") is not None and not (isinstance(spec["rig"], str) and spec["rig"]):
            e("rig", "the path of a rig scene of the mod's")
        if known is None or errs:
            return errs
        # the game's names
        for n, s in statuses:
            if not known["status"](s):
                e("status", "position {}: the game has no status {!r}".format(n, s))
        types_ = list(spec.get("enemies") or []) + list((g or {}).get("enemies") or [])
        for t in sorted(set(types_)):
            if not known["enemy"](t):
                e("enemies", "the game has no enemy type {!r}".format(t))
        for field, p in pics:
            if not known["picture"](p):
                e("pictures", "{}: no picture {!r} (a game path or image name)".format(field, p))
        if end != "down" and not known["label"](end):
            e("end", "there is no label {!r}".format(end))
        return errs

init -870 python:
    # MOD.scene and the rest: after scmk.scene (scmk_59, init -880)

    def _scmk_ns_enemy(enemy_type):
        # the game's enemy config of this type (ENEMY_BANDIT and so on)
        for name, v in list(renpy.store.__dict__.items()):
            if name.startswith(SCMK_SCENE_ENEMY_PREFIX) and isinstance(v, _SCMK_NS_DICT) and v.get("enemy_type") == enemy_type:
                return v
        return None

    def _scmk_ns_picture(p):
        if "/" in p or "." in p:
            return bool(renpy.loadable(p))
        try:
            return tuple(p.split()) in renpy.display.image.images
        except Exception:
            return False

    def _scmk_ns_known():
        return {"status": lambda s: getattr(renpy.store, SCMK_SCENE_STATUS.format(s), None) is not None,
                "enemy": lambda t: _scmk_ns_enemy(t) is not None,
                "picture": _scmk_ns_picture,
                "label": lambda l: renpy.has_label(l)}

    def _scmk_ns_refuse(mod, key, errs):
        for field, msg in errs:
            mod.log("scene {}: {}: {}".format(key, field, msg))
        mod.warn(scmk_t("w_part_off", log=mod._log_name()))

    def _scmk_ns_add(mod, key, spec):
        if not mod.enabled:
            return False
        errs = scmk_scene_check(key, spec, mod.id)
        if not errs and (key in SCMK_NEWSCENES or key in _scmk_scene_profiles()):
            errs = [("key", "{!r} is taken (by the game or another scene)".format(key))]
        if errs:
            _scmk_ns_refuse(mod, key, errs)
            return False
        SCMK_NEWSCENES[key] = {"mod": mod, "spec": _scmk_ns_copy.deepcopy(spec), "ready": False}
        mod.log("scene {}: registered".format(key))
        if SCMK_NEWSCENE_STATE["finished"]:
            _scmk_ns_settle(key)
        return True

    def scmk_scene_ok(key):
        # a mod scene that can run now: registered, settled, its mod on
        sc = SCMK_NEWSCENES.get(key)
        return sc is not None and sc["ready"] and sc["mod"].enabled

    # ---- settled once the game's names are known --------------------------------------------------------------
    def _scmk_ns_route(name):
        # config.missing_label_callback: the kit's scenes' prepare_<key>_event (it answers nothing else), then the
        # callback that was there before (asked once: two callbacks that chain each other don't loop)
        key = _scmk_scene_folder(name)
        if key is not None and key in SCMK_NEWSCENES:
            return SCMK_NEWSCENE_LABEL
        prev = SCMK_NEWSCENE_STATE["prev"]
        if prev is None or SCMK_NEWSCENE_STATE.get("asking"):
            return None
        SCMK_NEWSCENE_STATE["asking"] = True
        try:
            return prev(name) or None
        except Exception:
            return None
        finally:
            SCMK_NEWSCENE_STATE["asking"] = False

    def _scmk_ns_keep_route(*args):
        # at the game's start and after a load: a mod that set the callback later without keeping the kit's gets it
        # back, with that mod's behind it
        if not SCMK_NEWSCENE_STATE["route"]:
            return
        cur = getattr(config, "missing_label_callback", None)
        if cur is not _scmk_ns_route:
            SCMK_NEWSCENE_STATE["prev"] = cur
            config.missing_label_callback = _scmk_ns_route

    config.start_callbacks.append(_scmk_ns_keep_route)
    config.after_load_callbacks.append(_scmk_ns_keep_route)

    def _scmk_ns_sprite(**kwargs):
        renpy.use_screen("scmk_scene_sprite")

    def _scmk_ns_ui(**kwargs):
        renpy.use_screen("scmk_scene_ui")

    def _scmk_ns_set_texts(mod, by_lang):
        # the game's texts: English on Translate (every language until a translation is given), the others as
        # MOD.game_texts
        Translate = getattr(renpy.store, "Translate", None)
        if Translate is not None:
            for k, v in by_lang.get("en", {}).items():
                setattr(Translate, k, v)
        _scmk_game_texts(mod, {l: t for l, t in by_lang.items() if l != "en"})

    def _scmk_ns_settle(key):
        sc = SCMK_NEWSCENES[key]
        mod, spec = sc["mod"], sc["spec"]
        if not mod.enabled:
            return False
        errs = scmk_scene_check(key, spec, mod.id, _scmk_ns_known())
        if errs:
            _scmk_ns_refuse(mod, key, errs)
            del SCMK_NEWSCENES[key]
            return False
        title_key = "{}{}_title".format(SCMK_SCENE_GALLERY_TEXTS, key)
        hint_key = "{}{}_hint".format(SCMK_SCENE_GALLERY_TEXTS, key)
        by_lang = {}
        for lang, t in _scmk_ns_texts(spec.get("title")).items():
            by_lang.setdefault(lang, {})[title_key] = t
        for lang, t in _scmk_ns_texts(spec.get("hint")).items():
            by_lang.setdefault(lang, {})[hint_key] = t
        _scmk_ns_set_texts(mod, by_lang)
        profiles = getattr(renpy.store, SCMK_SCENE_PROFILES)
        profiles[key] = {"label": SCMK_SCENE_PREPARE.format(key), "desire_key": spec["desire"],
                         "desire_limit": spec.get("limit", 80), "scene_name_key": title_key}
        for t in spec.get("enemies") or ():
            _scmk_scene_pool(mod, t, add=[key])
        renpy.define_screen(key + "_sprite", _scmk_ns_sprite, tag="event_sprite", zorder="-1")
        renpy.define_screen(key + "_screen", _scmk_ns_ui, tag="event_ui", zorder="10")
        g = spec.get("gallery")
        if g:
            _scmk_gallery_entry(mod, {"id": key, "label": SCMK_NEWSCENE_REPLAY, "title_key": title_key,
                                      "tooltip_key": hint_key, "preview": g.get("preview") or "",
                                      "location": g["location"],
                                      "enemies": tuple(_scmk_ns_enemy(t) for t in g["enemies"])}, unlock=False)
        if spec.get("rig"):
            # on only while this scene is: its pictures are the game's, which the game's own scene shows too
            sc["rig"] = scmk.motion.rig_scene(spec["rig"], mod=mod, active=lambda k=key: scmk_scene_ok(k) and getattr(
                getattr(renpy.store, "current_scene", None), "scmk_key", None) == k)
            if sc["rig"] is None:
                mod.log("scene {}: rig: the rig scene {!r} didn't load; the scene plays without it".format(key, spec["rig"]))
        if not SCMK_NEWSCENE_STATE["route"]:
            SCMK_NEWSCENE_STATE["prev"] = getattr(config, "missing_label_callback", None)
            config.missing_label_callback = _scmk_ns_route
            SCMK_NEWSCENE_STATE["route"] = True
        sc["ready"] = True
        mod.log("scene {}: ready (profile, {} enemy type(s), {})".format(
            key, len(spec.get("enemies") or ()), "a gallery entry" if g else "no gallery entry"))
        return True

    def _scmk_newscene_finish():
        SCMK_NEWSCENE_STATE["finished"] = True
        for key in [k for k, sc in SCMK_NEWSCENES.items() if not sc["ready"]]:
            _scmk_ns_settle(key)

    # ---- in a scene: what the kit's labels and screens use ------------------------------------------------------
    def _scmk_ns_spec(scene):
        sc = SCMK_NEWSCENES.get(getattr(scene, "scmk_key", None))
        return sc["spec"] if sc else None

    def _scmk_scene_pics(scene, orgasm=False):
        # every layer's picture now: the start, then each position's steps played so far, then her orgasm's
        spec = _scmk_ns_spec(scene) or {}
        pics = dict((spec.get("pictures") or {}))
        for p in spec.get("positions") or ():
            played = scene.steps.get(p["key"], -1)
            for s in p["steps"][:played + 1]:
                pics.update(s.get("pictures") or {})
        if orgasm:
            pics.update(spec.get("orgasm") or {})
        return {l: pics.get(l) for l in scene.pics}

    def _scmk_ns_draw(scene):
        # what the sprite screen adds, in order: the layers, then each place she's cummed at that has a picture
        spec = _scmk_ns_spec(scene) or {}
        layers = [l for l in (spec.get("layers") or scene.pics) if l in scene.pics]
        out = [scene.pics[l] for l in layers if scene.pics.get(l)]
        hero = getattr(renpy.store, "hero", None)
        for place, pic in (spec.get("cum_pictures") or {}).items():
            if hero is not None and hero.is_cummed(place):
                out.append(pic)
        return out

    def _scmk_ns_orgasm_by(act):
        return getattr(renpy.store, "STATISTIC_KEY_ORGASM_BY_" + SCMK_SCENE_ORGASM_BY.get(act, "PETTING"), None)

    def _scmk_scene_step(enemy):
        # this man's turn: his position's next step (the last repeats), or the game's jerk without a place;
        # None when the scene's mod is no longer on
        st = renpy.store
        scene = getattr(st, "current_scene", None)
        key = getattr(scene, "scmk_key", None)
        if not scmk_scene_ok(key):
            return None
        spec = SCMK_NEWSCENES[key]["spec"]
        where = getattr(st, SCMK_EVENT_MANAGER).get_event_scene_position(enemy)
        p = next((x for x in spec["positions"] if where and x["key"] == where.get("key")), None)
        if p is None:
            j = SCMK_SCENE_JERK
            status, act, cum = j["status"], j["act"], j["cum"]
            others = []
        else:
            i = min(scene.steps.get(p["key"], -1) + 1, len(p["steps"]) - 1)
            scene.steps[p["key"]] = i
            status, act, cum = p["steps"][i]["status"], p["steps"][i]["act"], p.get("cum") or ["miss"]
            others = [s["status"] for s in p["steps"] if s["status"] != status]
        lines = SCMK_SCENE_LINES[act in SCMK_SCENE_SEX_ACTS]
        return {"position": p["key"] if p else None, "status": getattr(st, SCMK_SCENE_STATUS.format(status)),
                "act": "arousal_event." + act, "pictures": _scmk_scene_pics(scene),
                "drop": [getattr(st, SCMK_SCENE_STATUS.format(o)) for o in sorted(set(others))],
                "cum": [SCMK_SCENE_CUM[c] for c in cum], "orgasm_by": _scmk_ns_orgasm_by(act),
                "enemy_line": getattr(st, lines[0], None), "hero_line": getattr(st, lines[1], None)}

    def _scmk_ns_entering():
        # which scene the game is starting: the replay's entry, or the label it jumped to
        st = renpy.store
        if scmk.game.in_replay():
            return getattr(st, "str_gallery_scene", None)
        return _scmk_scene_folder(getattr(st, "str_transition_label", None) or "")

    def _scmk_ns_gone(key):
        scmk.me.log("scene {}: its mod is no longer on, back to the fight".format(key))
        scmk._notice(scmk_t("n_scene_gone"))

    def _scmk_ns_positions(key):
        st = renpy.store
        out = []
        for p in SCMK_NEWSCENES[key]["spec"]["positions"]:
            sts = []
            for s in p["steps"]:
                o = getattr(st, SCMK_SCENE_STATUS.format(s["status"]))
                if o not in sts:
                    sts.append(o)
            out.append({"key": p["key"], "is_main": p.get("main") is True, "initial_status": sts[0],
                        "statuses": tuple(sts)})
        return tuple(out)

    def _scmk_ns_begin(key):
        # the Python part of scmk_scene_prepare, after the game's scene check: the labels, the men's turns
        st = renpy.store
        spec = SCMK_NEWSCENES[key]["spec"]
        em = getattr(st, SCMK_EVENT_MANAGER)
        menu = getattr(st, "SEX_EVENT_MENU_ID")
        em.update({
            "anchor_label": "event_core.default_anchor_label", "wait_label": "event_core.wait_for_action",
            "main_label": "main_event.main_loop", "after_action_calculation_label": "",
            "end_turn_label": "main_event.end_turn", "enemy_turn_label": "event_scene_enemy_turn",
            "enemy_calc_state_label": "event_scene_enemy_calc_state", "enemy_action_label": "scmk_scene_turn",
            "monitoring_label": "scmk_scene_monitor", "resource_cost_label": "main_event.calc_skill_resource_cost",
            "cooldowns_label": "", "action_menu_id": menu, "default_action_menu_id": menu})
        positions = _scmk_ns_positions(key)
        jerk = getattr(st, SCMK_SCENE_STATUS.format(SCMK_SCENE_JERK["status"]))
        amap = {jerk: "scmk_scene_turn"}
        for p in positions:
            for s in p["statuses"]:
                amap[s] = "scmk_scene_turn"
        st.event_scene_default_action_label = "scmk_scene_turn"
        st.event_scene_action_map = amap
        end = spec.get("end", "down")
        return positions, jerk, (SCMK_SCENE_DOWN_LABEL if end == "down" else end)

    def _scmk_ns_leave(key):
        # the scene's mod is no longer on: a plain notice, the men's position statuses off (as the game's own ends
        # do), back to the fight
        em = getattr(renpy.store, SCMK_EVENT_MANAGER)
        _scmk_ns_gone(key)
        em.clean_configured_event_scene_enemies(em.enemies.values())
        em.request_transition(SCMK_SCENE_DOWN_LABEL)

    def _scmk_ns_after_load():
        # a save from inside a scene whose mod is no longer on: a plain notice and back to the fight. Only a sex event
        # the kit's monitor label watches: a map save after a scene with its own "end" still has it in current_scene
        st = renpy.store
        scene = getattr(st, "current_scene", None)
        if getattr(scene, "scmk_key", None) is None or scmk_scene_ok(scene.scmk_key):
            return
        em = getattr(st, SCMK_EVENT_MANAGER, None)
        if em is None or not getattr(em, "is_sex_event", False) or \
                getattr(em, "monitoring_label", None) != "scmk_scene_monitor":
            return
        _scmk_ns_leave(scene.scmk_key)

    config.after_load_callbacks.append(_scmk_ns_after_load)

    def _scmk_ns_undo(mod):
        for key, sc in list(SCMK_NEWSCENES.items()):
            if sc["mod"] is mod:
                sc["ready"] = False

    SCMK_UNDO.append(_scmk_ns_undo)

    SCMKMod.scene = lambda self, key, spec: _scmk_ns_add(self, key, spec)

    def _scmk_ns_data_register():
        # the data mods' "scenes" (scmk.json), read at init -898 before MOD.scene existed
        for m, scenes in SCMK_DATA["scenes"]:
            if m.enabled:
                for key, spec in scenes.items():
                    m.scene(key, spec)

init -869 python:
    _scmk_ns_data_register()

init 1 python:
    # after the game's SceneManager (init -1): one class for every mod scene, kept under this name so saves load
    class SCMKNewScene(globals().get(SCMK_SCENE_BASE) or object):

        def __init__(self, key):
            sc = SCMK_NEWSCENES.get(key)
            spec = sc["spec"] if sc else {}
            self.SCENE_DIRECTORY = key
            self.SPRITE_SCREEN = key + "_sprite"
            self.scmk_key = key
            self.pics = {l: (spec.get("pictures") or {}).get(l) for l in spec.get("layers") or ()}
            self.steps = {}                 # position key -> the next step's index

        def check_directory(self):
            # the game's needs files under images/scenes/<folder>/; a scene by reference has none
            # (a scene whose mod is off is ended by scmk_scene_prepare with a notice, not here)
            return self.scmk_key in SCMK_NEWSCENES

        def update(self, data):
            unknown = set(data) - set(self.pics)
            if unknown:
                raise ValueError("Unknown SceneManager state: {}".format(", ".join(sorted(unknown))))
            self.pics.update(data)
            refresh = getattr(self, "refresh_sprite", None)
            if refresh is not None:
                refresh()

init 1001 python:
    _scmk_newscene_finish()

# ---- the kit's labels and screens for every mod scene (as the game's bandit event, events/sex_event_type_bandit.rpy) ----

# the profile's prepare_<key>_event comes here (config.missing_label_callback); a replay calls scmk_scene_replay
label scmk_scene_prepare:
    $ _scmk_ns_k = _scmk_ns_entering()
    if not scmk_scene_ok(_scmk_ns_k):
        $ _scmk_ns_gone(_scmk_ns_k)
        if scmk.game.in_replay():
            return
        jump expression SCMK_SCENE_DOWN_LABEL
    $ hide_scenes()
    $ event_manager.clean_scene_setup()
    $ event_manager.is_sex_event = True
    if scmk.game.in_replay():
        $ event_manager.sex_event_desire_key = SCMK_NEWSCENES[_scmk_ns_k]["spec"]["desire"]
    $ current_scene = SCMKNewScene(_scmk_ns_k)
    call location_core.check_scene_availability (current_scene)
    $ _scmk_ns_setup = _scmk_ns_begin(_scmk_ns_k)
    $ hero.hide_sprite()
    $ hero.action_points = hero.action_points_max
    call event_core.scene (bool_unlock_scene=True)
    $ event_manager.configure_event_scene(event_manager.enemies.values(), _scmk_ns_setup[0], _scmk_ns_setup[1], _scmk_ns_setup[2])
    $ renpy.jump(event_manager.main_label)

label scmk_scene_replay:
    jump scmk_scene_prepare

label scmk_scene_monitor:
    call check_ends
    call check_sex_event_stamina_skills
    call check_sex_event_energy_skills
    call check_sex_event_willpower_skills
    return

# each man's turn: his position's step, his finish at one of his places, her orgasm
label scmk_scene_turn(enemy=None):
    $ _scmk_ns_t = _scmk_scene_step(enemy)
    if _scmk_ns_t is None:
        $ _scmk_ns_leave(getattr(current_scene, "scmk_key", None))
        return
    python:
        for _scmk_ns_s in _scmk_ns_t["drop"]:
            if _scmk_ns_s in enemy.statuses:
                enemy.remove_status(_scmk_ns_s)
    $ enemy.apply_status(_scmk_ns_t["status"])
    $ current_scene.update(_scmk_ns_t["pictures"])
    $ renpy.call(_scmk_ns_t["act"], enemy)
    if _scmk_ns_t["enemy_line"] is not None:
        call send_enemy_message (_scmk_ns_t["enemy_line"], bool_reply=True)
    if _scmk_ns_t["hero_line"] is not None:
        call send_hero_message (_scmk_ns_t["hero_line"], TAGS_SEXUAL, bool_reply=True)
    if enemy.arousal >= 100:
        call arousal_core.enemy_cum (enemy)
        $ renpy.call(renpy.random.choice(_scmk_ns_t["cum"]), enemy)
        $ renpy.call(event_manager.enemy_calc_state_label, enemy=enemy)
        if event_manager.transition_label:
            return
    if hero.arousal >= 100:
        $ current_scene.update(_scmk_scene_pics(current_scene, orgasm=True))
        call arousal_event.orgasm (_scmk_ns_t["orgasm_by"], enemy, ORGASM_CAUSE_ENEMY_INTERACTION)
    return

# the game shows <key>_sprite and <key>_screen; both are made in _scmk_ns_settle and draw these
screen scmk_scene_sprite():
    add game.room.lay_background at blur_bg
    for _scmk_ns_pic in _scmk_ns_draw(current_scene):
        add _scmk_ns_pic

screen scmk_scene_ui():
    $ tooltip = GetTooltip()
    use side_menu
    use arousal_bar
    use stats_bar
    use statuses
    use messages
    use action_points_screen
    use enemy_list
    use action_menu
    use tooltip_frame
