#=============================================================================
# scmk_72_enemytype.rpy  (SC Mod Kit)
#=============================================================================
#
# New enemy types by reference: a type of a mod's own, made from one of the game's ("like"), that borrows its
# cards, sex events, sounds and lines, with its own name, numbers and (optional) lines.
#
#   VOID = MYMOD.enemy_type("voidsman", like="bandit", name={"en": "Voidsman", "ru": "..."},
#                           stats={ENDURANCE: 600}, config={"experience": 150},
#                           lines={"hit": {"en": ["Void take you!"], ...}},
#                           appears={"landingbay": 0.25, "underdecks": 0.25}, when=lambda: store.mymod_on)
#
# The type's enemies are the game's own Enemy: the game shows their cards (the "like" type's), counts them in
# its waves and plays their sex events as the like type's. In a new expedition at a place in `appears`, each
# ordinary enemy (not elite, not a boss) is one of this type with that chance, while `when()` says yes.
# A save with enemies of a type whose mod is gone (or off) loads them as the like type.

## api-section: Enemy types
## api: MOD.enemy_type(key, like, name, stats=None, config=None, lines=None, appears=None, when=None) -> dict or None
## Makes a new enemy type from the game's type `like` (`"bandit"`, `"robber"`, `"beggar"`, `"cultist"`...): its cards, sex events and sounds are the like type's. Returns the type's config (the game's enemy config dict), or None with a warning when `like` isn't a game type or `key` is taken.
## - `name`: the type's name in the six languages (`{"en": "Voidsman", ...}`), on its card and in the enemy list.
## - `stats`: the game's stats to change (`{ENDURANCE: 600}`); `config`: other keys of the game's enemy config (`"experience"`, `"actions_weights"`, `"kink_weights"`...).
## - `lines`: its own battle lines by kind (`"hit"`, `"miss"`, `"bait"`, `"die"`, `"defence"`, `"harassment"`, `"sex"`, `"cum"`), each `{lang: [line, ...]}` (a line is a text, or the game's own template `{"text": ..., "main_values": {...}}`); kinds you leave out are the like type's. Also `"names"` (`{lang: [suffix, ...]}`, the "Scarred" in "Hark, the Scarred Voidsman") and `"tooltip"` (`{lang: text}`).
## - `appears`: `{location key: chance}`; in a new expedition there, each ordinary enemy is one of this type with that chance, while `when()` (if given) is True.
## api: MOD.game_text(key, texts)
## Answers one of the game's own text keys the game has no text for (`"perks.mymod_x_text"`), from `texts`: `{lang: text}` (English when the player's language is missing), or a function giving the text in the player's language (`lambda: MYMOD.text("x")`), asked each time.

init -880 python:

    SCMK_ENEMY_TYPES = {}                     # key -> {"mod", "like", "config", "name", "lines", "appears", "when"}
    SCMK_GAME_TEXTS = {}                      # a game text key -> {lang: text}
    SCMK_ENEMY_TYPE_STATE = {"hooked": False, "texts": False, "listening": False}

    # ---- the game's text keys answered for things a mod made -----------------------------------------
    def _scmk_game_text_pick(texts):
        if not texts:
            return None
        if callable(texts):                         # the mod's own text in the player's language, asked each time
            try:
                return texts()
            except Exception as e:
                scmk.log("a mod's game text failed: {}".format(e))
                return None
        for lang in (_scmk_lang(), "en"):
            if lang in texts:
                return texts[lang]
        return None

    def _scmk_game_text_any(key):
        return _scmk_game_text_pick(SCMK_GAME_TEXTS.get(key))

    def _scmk_game_text_add(key, texts):
        SCMK_GAME_TEXTS[key] = texts if callable(texts) else dict(texts)
        if not SCMK_ENEMY_TYPE_STATE["texts"]:
            SCMK_ENEMY_TYPE_STATE["texts"] = scmk_game_text_source("", _scmk_game_text_any)
        return SCMK_ENEMY_TYPE_STATE["texts"]

    SCMKMod.game_text = lambda self, key, texts: _scmk_game_text_add(key, texts)

    def _scmk_like_text(key):
        # the like type's own text for one of a kit type's keys (names.x, ui.enemies.x_..., replicas_x....)
        tr = getattr(renpy.store, "translation", None)
        if tr is None:
            return None
        v = tr.get_value(key)
        return None if v == getattr(renpy.store, "NOT_FOUND_TRANSLATE", None) else v

    def _scmk_et_text(key):
        # replicas_<type>.<kind>_replica_<n>, names.<type>, ui.enemies.type_<type>, ui.enemies.<type>_tooltip
        for t, d in SCMK_ENEMY_TYPES.items():
            like = d["like"]
            if key == "names." + t:
                return _scmk_game_text_pick((d["lines"] or {}).get("names")) or _scmk_like_text("names." + like)
            if key == SCMK_ET_TYPE_TEXT.format(t):
                return _scmk_game_text_pick(d["name"])
            if key == SCMK_ET_TOOLTIP_TEXT.format(t):
                return (_scmk_game_text_pick((d["lines"] or {}).get("tooltip"))
                        or _scmk_like_text(SCMK_ET_TOOLTIP_TEXT.format(like)))
            prefix = "replicas_{}.".format(t)
            if key.startswith(prefix):
                rest = key[len(prefix):]
                kind, sep, n = rest.rpartition("_replica_")
                own = (d["lines"] or {}).get(kind) if sep else None
                lines = _scmk_game_text_pick(own)
                if lines and n.isdigit():
                    line = lines[(int(n) - 1) % len(lines)]
                    # the game reads a line as a template: {"text": ..., "main_values": {...}}
                    return line if isinstance(line, dict) else {"text": str(line)}
                return _scmk_like_text("replicas_{}.{}".format(like, rest))
        return None

    # ---- the game's lookups by type ----------------------------------------------------------------
    def _scmk_et_config_of(like):
        v = getattr(renpy.store, SCMK_SCENE_ENEMY_PREFIX + like.upper(), None)
        if isinstance(v, dict) and v.get("enemy_type") == like:
            return v
        return _scmk_ns_enemy(like)

    def _scmk_et_apply(key):
        d = SCMK_ENEMY_TYPES.get(key)
        if d is None:
            return
        like = d["like"]
        for name in SCMK_ET_TABLES:
            table = getattr(renpy.store, name, None)
            if isinstance(table, dict) and like in table and key not in table:
                table[key] = table[like]
        for name, v in list(renpy.store.__dict__.items()):
            if not (name.endswith(SCMK_ET_ENCOUNTERS_SUFFIX) and isinstance(v, dict)):
                continue
            for enc in v.values():
                rules = enc.get("wave_rules") if isinstance(enc, dict) else None
                recipes = rules.get("recipes") if isinstance(rules, dict) else None
                if not isinstance(recipes, (list, tuple)):
                    continue
                grown = [type(r)(list(r) + [key]) if isinstance(r, (list, tuple)) and like in r and key not in r else r
                         for r in recipes]
                if grown != list(recipes):
                    rules["recipes"] = type(recipes)(grown)       # the game's are tuples: a new one

    def _scmk_et_portrait(original, self, *args, **kwargs):
        r = original(self, *args, **kwargs)
        d = SCMK_ENEMY_TYPES.get(getattr(self, "enemy_type", None))
        if d is not None and isinstance(r, str):
            t = self.enemy_type
            r = r.replace(SCMK_ET_CARDS + t + "_", SCMK_ET_CARDS + d["like"] + "_", 1).replace(
                SCMK_ET_CARDS + t + "/", SCMK_ET_CARDS + d["like"] + "/", 1)
        return r

    def _scmk_et_get_enemy(original, location, enemy_config, *args, **kwargs):
        e = original(location, enemy_config, *args, **kwargs)
        d = SCMK_ENEMY_TYPES.get(enemy_config.get("enemy_type")) if isinstance(enemy_config, dict) else None
        if d is not None:
            e._scmk_like = d["like"]                # kept in the save: what it becomes without its mod
        return e

    def _scmk_et_hook():
        if SCMK_ENEMY_TYPE_STATE["hooked"]:
            return True
        S = renpy.store
        Enemy = getattr(S, SCMK_ET_ENEMY_CLASS, None)
        if Enemy is None or getattr(S, SCMK_ET_MAKE, None) is None:
            return False
        ok = scmk.me.wrap(Enemy, "get_portrait_image", _scmk_et_portrait)
        ok = scmk.me.wrap(S, SCMK_ET_MAKE, _scmk_et_get_enemy) and ok
        ok = scmk_game_text_source("", _scmk_et_text) and ok
        SCMK_ENEMY_TYPE_STATE["hooked"] = ok
        return ok

    # ---- in a new expedition: an ordinary enemy is one of a type with its chance ------------------------
    def _scmk_et_made(e):
        S = renpy.store
        for key, d in SCMK_ENEMY_TYPES.items():
            chance = (d["appears"] or {}).get(e.location)
            if not chance or not d["mod"].enabled:
                continue
            if d["when"] is not None:
                try:
                    if not d["when"]():
                        continue
                except Exception as ex:
                    d["mod"].log("enemy type {}: when() failed: {}".format(key, ex))
                    continue
            level = getattr(getattr(S, "game", None), "level", None)
            try:
                dm, hm, _n = S.get_fight_generation_values(S.game, location=level.location,
                                                           difficulty=level.difficulty,
                                                           heresy_score=level.heresy_score)
            except Exception:
                dm, hm = 1, 1
            cfg = getattr(e, "config", None)
            if isinstance(cfg, dict):
                dm = cfg.get("difficulty_modifier", dm)
            for i, enemy in enumerate(e.enemies):
                if getattr(enemy, "rarity", SCMK_ET_REGULAR) != SCMK_ET_REGULAR or getattr(enemy, "is_key_opponent", False):
                    continue
                if getattr(enemy, "enemy_type", None) in SCMK_ENEMY_TYPES:
                    continue
                if renpy.random.random() < chance:
                    e.enemies[i] = getattr(S, SCMK_ET_MAKE)(getattr(level, "location", None), d["config"], dm, hm)

    # ---- a save whose type's mod is gone ------------------------------------------------------------
    def _scmk_et_fix(enemy):
        like = getattr(enemy, "_scmk_like", None)
        if like and getattr(enemy, "enemy_type", None) not in SCMK_ENEMY_TYPES:
            enemy.enemy_type = like
            # its line counts back to the like type's: a mod's own count could ask for a line the like hasn't got
            base = _scmk_et_config_of(like) or {}
            for name, count in base.items():
                if isinstance(name, str) and name.endswith("_replica") and hasattr(enemy, name):
                    setattr(enemy, name, count)
            return 1
        return 0

    def _scmk_et_after_load():
        S = renpy.store
        n = 0
        try:
            for node in getattr(getattr(getattr(S, "game", None), "level", None), "nodes", None) or []:
                for room in getattr(node, "rooms", None) or []:
                    for enemy in getattr(room, "prepared_enemies", None) or ():
                        n += _scmk_et_fix(enemy)
            em = getattr(S, SCMK_EVENT_MANAGER, None)
            if em is not None:
                for enemy in list((getattr(em, "enemies", None) or {}).values()) + list(getattr(em, "enemies_list", None) or []):
                    n += _scmk_et_fix(enemy)
        except Exception as ex:
            scmk.log("enemy types after a load: {}".format(ex))
        if n:
            scmk.log("enemy types: {} enemy(s) of a mod no longer on loaded as their like type".format(n))

    config.after_load_callbacks.append(_scmk_et_after_load)

    # ---- MOD.enemy_type -----------------------------------------------------------------------------
    def _scmk_enemy_type(mod, key, like, name, stats=None, config=None, lines=None, appears=None, when=None):
        if not mod.enabled:
            return None
        base = _scmk_et_config_of(like) if isinstance(like, str) else None
        if base is None or not isinstance(key, str) or _scmk_et_config_of(key) is not None or key in SCMK_ENEMY_TYPES:
            mod.log("enemy type {!r}: {}".format(key, "like {!r} is not a game type".format(like) if base is None
                                                 else "the key is taken"))
            mod.warn(scmk_t("w_part_off", log=mod._log_name()))
            return None
        if not _scmk_et_hook():
            mod.log("enemy type {}: the game has changed (no {} or {})".format(key, SCMK_ET_ENEMY_CLASS, SCMK_ET_MAKE))
            mod.warn(scmk_t("w_part_missing", log=mod._log_name()))
            return None
        c = dict(base)
        c.update(stats or {})
        c.update(config or {})
        c["enemy_type"] = key
        for kind, by_lang in (lines or {}).items():
            if kind in ("names", "tooltip"):
                continue
            own = by_lang.get("en") or next(iter(by_lang.values()), None)
            if own:
                c[kind + "_replica"] = len(own)
        SCMK_ENEMY_TYPES[key] = {"mod": mod, "like": like, "config": c, "name": dict(name or {}),
                                 "lines": lines or {}, "appears": dict(appears or {}), "when": when}
        _scmk_et_apply(key)
        if appears and not SCMK_ENEMY_TYPE_STATE["listening"]:
            SCMK_ENEMY_TYPE_STATE["listening"] = _scmk_on(scmk.me, "enemies_made", _scmk_et_made) is not None
        mod.log("enemy type {} (like {})".format(key, like))
        return c

    SCMKMod.enemy_type = (lambda self, key, like, name, stats=None, config=None, lines=None, appears=None, when=None:
                          _scmk_enemy_type(self, key, like, name, stats, config, lines, appears, when))

init 1000 python:
    # tables the game made after a mod's type was registered get it too
    for _scmk_et_key in list(SCMK_ENEMY_TYPES):
        _scmk_et_apply(_scmk_et_key)
