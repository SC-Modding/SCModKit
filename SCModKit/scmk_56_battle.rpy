#=============================================================================
# scmk_56_battle.rpy  (SC Mod Kit)
#=============================================================================
#
# What is going on in a battle, and the events of a battle's turns.
#
#   scmk.battle.turn()             the turn number, or None outside a battle
#   scmk.battle.enemies()          the enemies in it (a list, empty outside a battle)
#   scmk.battle.current_enemy()    the one the heroine faces, or None
#   scmk.battle.sex_event()        None, or what is on now: .scene .desire .position .enemy
#
# Events (MYMOD.on(...), see scmk_55_events.rpy):
#   turn_start     the heroine's turn begins             e.turn
#   turn_end       her turn ends (the enemies act next)  e.turn
#   lewd_shown     an arousal close-up is shown           e.label, e.image, e.enemy
#   cum_shown      a cum close-up is shown                e.label, e.image, e.enemy
#   sex_start      a sex event (an event scene) begins    e.scene, e.desire, e.enemy
#   sex_end        it ended                               e.scene
#   hero_hit       her attack landed or missed            e.enemy, e.kind ("light", "heavy", "mass", "counter",
#                                                         "secondary"), e.skill, e.hit, e.critical, e.damage
#                                                         (after his defence), e.raw (before it)
#   hero_skill     she used a skill                       e.skill (its key), e.target (the enemy she faces)
#   enemy_hit      his hit landed on her                  e.enemy, e.damage (what she took), e.raw (about what it
#                                                         was before her defence), e.critical, e.down, e.lewd
#                                                         (True: the damage of his lewd attack)
#   enemy_lewd_attack  an enemy goes for a soft or hard lewd attack   e.enemy, e.action, e.down
#   enemies_made   a fight's enemies were made (a new expedition)     e.enemies (a list you may change),
#                                                         e.room, e.location, e.encounter
#
# The close-ups are the game's lewd_animation screen, in fights and everywhere else the game shows one.

## api-section: Battles
## api: scmk.battle
## What is going on in a battle: `turn`, `enemies`, `current_enemy` and `sex_event` below.
## api: scmk.battle.turn() -> int or None
## The turn number of the battle or event scene that is on, None outside one (or outside a playthrough).
## api: scmk.battle.enemies() -> list
## The enemies in it now, an empty list outside a battle.
## api: scmk.battle.current_enemy() -> enemy or None
## The enemy the heroine faces (the one her skills hit), or None.
## api: scmk.battle.sex_event() -> object or None
## None, or what is on now: `.scene` (the scene's folder name, like `"sex_event_type_bandit"`), `.desire` (the game's desire key, or None), `.position` (the key of the main enemy's position, or None) and `.enemy` (the main enemy).

init -900 python:

    import types as _scmk_types

    class SCMKBattle(object):
        def _em(self):
            if not scmk_in_game():
                return None
            return getattr(renpy.store, SCMK_EVENT_MANAGER, None)

        def turn(self):
            em = self._em()
            if em is None or not (getattr(em, "enemies", None) or getattr(em, "event_scene_positions", None)):
                return None
            return getattr(em, "turn", None)

        def enemies(self):
            em = self._em()
            try:
                return list(em.enemies.values()) if em is not None else []
            except Exception:
                return []

        def current_enemy(self):
            em = self._em()
            if em is None or not getattr(em, "enemies", None):
                return None
            try:
                return em.get_current_enemy()
            except Exception:
                return None

        def sex_event(self):
            em = self._em()
            if em is None or not getattr(em, "event_scene_positions", None):
                return None
            main, position = None, None
            for e in self.enemies():
                try:
                    p = em.get_event_scene_position(e)
                except Exception:
                    p = None
                if p and p.get("is_main"):
                    main, position = e, p.get("key")
                    break
            scene = getattr(getattr(renpy.store, "current_scene", None), "SCENE_DIRECTORY", None)
            return _scmk_types.SimpleNamespace(scene=scene, desire=getattr(em, "sex_event_desire_key", None),
                                               position=position, enemy=main)

    SCMKKit.battle = SCMKBattle()

    # ---- event sources ---------------------------------------------------------
    SCMK_CLOSEUP = {"label": None}          # the last arousal_event / cum_event label the game reached

    def _scmk_ev_closeup_label(label, abnormal):
        if label.startswith(SCMK_CLOSEUP_LABELS):
            SCMK_CLOSEUP["label"] = label

    def _scmk_ev_src_closeup():
        config.label_callbacks.append(_scmk_ev_closeup_label)

        def after_show_screen(original, _screen_name, *args, **kwargs):
            r = original(_screen_name, *args, **kwargs)
            if _screen_name == SCMK_CLOSEUP_SCREEN:
                image = args[0] if args else kwargs.get("str_animation")
                ev = "cum_shown" if str(image).startswith(SCMK_CUM_IMAGE_PREFIX) else "lewd_shown"
                if SCMK_LISTENERS.get(ev):
                    scmk.emit(ev, label=SCMK_CLOSEUP["label"], image=image, enemy=scmk.battle.current_enemy())
            return r
        return scmk.me.wrap(renpy, "show_screen", after_show_screen)

    def _scmk_ev_src_scene():
        EM = getattr(renpy.store, "EventManager", None)
        if EM is None or getattr(EM, "configure_event_scene", None) is None or getattr(EM, "clean_scene_setup", None) is None:
            return False

        def after_configure(original, self, enemies, *args, **kwargs):
            r = original(self, enemies, *args, **kwargs)
            if r:
                s = scmk.battle.sex_event()
                if s is not None:
                    SCMK_CLOSEUP["scene"] = s.scene
                    scmk.emit("sex_start", scene=s.scene, desire=s.desire, enemy=s.enemy)
            return r

        def around_clean(original, self, *args, **kwargs):
            was_on = bool(getattr(self, "event_scene_positions", None))
            scene = SCMK_CLOSEUP.get("scene")
            r = original(self, *args, **kwargs)
            if was_on:
                SCMK_CLOSEUP["scene"] = None
                scmk.emit("sex_end", scene=scene)
            return r

        ok = scmk.me.wrap(EM, "configure_event_scene", after_configure)
        return scmk.me.wrap(EM, "clean_scene_setup", around_clean) and ok

    # ---- 1.1.5: her hits, her skills, the enemies' lewd attacks, a fight's enemies ------------
    def _scmk_skill_key(skill):
        return getattr(skill, "key", None) if skill is not None else None

    def _scmk_ev_src_hero_hit():
        S = renpy.store
        if getattr(S, SCMK_FIGHT_HIT, None) is None or getattr(S, SCMK_FIGHT_SECONDARY, None) is None:
            return False
        DEF = getattr(S, SCMK_FIGHT_DEF_STAT, "_defence_modifier")

        def after_hit(original, hero_state, enemy, attack_values, intent, *args, **kwargs):
            if not SCMK_LISTENERS.get("hero_hit"):
                return original(hero_state, enemy, attack_values, intent, *args, **kwargs)
            try:
                DEF_value = float(enemy.get_status_effect(DEF) or 0)
            except Exception:
                DEF_value = 0.0
            r = original(hero_state, enemy, attack_values, intent, *args, **kwargs)
            try:
                kind = intent.attack.kind
            except Exception:
                kind = None
            try:
                skill = _scmk_skill_key(intent.action.skill)
            except Exception:
                skill = None
            damage = getattr(r, "damage", 0) or 0
            raw = int(round(damage / (1.0 - DEF_value))) if damage and DEF_value < 1 else damage
            scmk.emit("hero_hit", enemy=getattr(r, "enemy", enemy), kind=kind, skill=skill,
                      hit=bool(getattr(r, "hit", False)), critical=bool(getattr(r, "critical", False)),
                      damage=damage, raw=raw if getattr(r, "hit", False) else 0)
            return r

        def after_secondary(original, enemy, damage, *args, **kwargs):
            r = original(enemy, damage, *args, **kwargs)
            if SCMK_LISTENERS.get("hero_hit"):
                try:
                    hit_enemy, resolved = r
                except Exception:
                    return r
                scmk.emit("hero_hit", enemy=hit_enemy, kind="secondary", skill=None, hit=True, critical=False,
                          damage=resolved, raw=damage)
            return r

        ok = scmk.me.wrap(S, SCMK_FIGHT_HIT, after_hit)
        return scmk.me.wrap(S, SCMK_FIGHT_SECONDARY, after_secondary) and ok

    def _scmk_ev_src_enemy_hit():
        # his hit on her, in a fight (battle or down): what she took, and about what it was before her defence
        S = renpy.store
        if getattr(S, SCMK_FIGHT_ENEMY_HIT, None) is None:
            return False
        DEF = getattr(S, SCMK_FIGHT_DEF_STAT, "_defence_modifier")
        fight_sources = tuple(getattr(S, n, None) for n in SCMK_FIGHT_SOURCES)

        def after(original, hero_state, enemy, difficulty, stamina_multiplier=1.0, *args, **kwargs):
            r = original(hero_state, enemy, difficulty, stamina_multiplier, *args, **kwargs)
            source = getattr(getattr(S, SCMK_EVENT_MANAGER, None), "source", None)
            if not SCMK_LISTENERS.get("enemy_hit") or source not in fight_sources:
                return r
            try:
                damage, critical = r
            except Exception:
                return r
            lewd = SCMK_FIGHT_STATE["lewd_enemy"] is enemy
            SCMK_FIGHT_STATE["lewd_enemy"] = None
            try:
                cut = float(hero_state.get_status_effect(DEF) or 0)
                if hasattr(hero_state, "get_perk_value"):
                    cut += float(hero_state.get_perk_value(DEF) or 0)
            except Exception:
                cut = 0.0
            kept = (1.0 - cut) * float(stamina_multiplier or 0)
            raw = int(round(damage / kept)) if damage and kept > 0 else damage
            scmk.emit("enemy_hit", enemy=enemy, damage=damage, raw=raw, critical=bool(critical),
                      down=source == getattr(S, SCMK_FIGHT_SOURCES[1], None), lewd=lewd)
            return r

        _scmk_lewd_watch()
        return scmk.me.wrap(S, SCMK_FIGHT_ENEMY_HIT, after)

    def _scmk_ev_src_hero_skill():
        EM = getattr(renpy.store, "EventManager", None)
        if EM is None or getattr(EM, SCMK_FIGHT_SKILL_DONE, None) is None:
            return False

        fight_sources = tuple(getattr(renpy.store, n, None) for n in SCMK_FIGHT_SOURCES)
        state = {"cleaning": 0}

        def around_clean(original, self, *args, **kwargs):
            # after a skill's label in a fight (battle or down), not when the game's clean() resets a scene or the
            # next fight (a skill that jumped away, like Flee, never reached here: its key would come late)
            skill = _scmk_skill_key(getattr(self, "skill", None))
            if state["cleaning"] or getattr(self, "source", None) not in fight_sources:
                skill = None
            target = None
            started = state.get("started")
            state["started"] = None
            if skill is not None and started is not None and started[0] == skill:
                target = started[1]                     # the enemy she faced when the skill began (it may be gone now)
            elif skill is not None and SCMK_LISTENERS.get("hero_skill"):
                try:
                    target = self.get_current_enemy() if getattr(self, "enemies", None) else None
                except Exception:
                    target = None
            r = original(self, *args, **kwargs)
            if skill is not None and SCMK_LISTENERS.get("hero_skill"):
                scmk.emit("hero_skill", skill=skill, target=target)
            return r

        def around_reset(original, self, *args, **kwargs):
            state["cleaning"] += 1
            try:
                return original(self, *args, **kwargs)
            finally:
                state["cleaning"] -= 1

        def around_begin(original, em, *args, **kwargs):
            # a skill's action begins: remember whom she faces now
            skill = _scmk_skill_key(kwargs.get("skill", args[0] if args else None))
            if skill is not None:
                try:
                    state["started"] = (skill, em.get_current_enemy() if getattr(em, "enemies", None) else None)
                except Exception:
                    state["started"] = None
            return original(em, *args, **kwargs)

        ok = scmk.me.wrap(EM, SCMK_FIGHT_SKILL_DONE, around_clean)
        if getattr(EM, SCMK_FIGHT_RESET, None) is not None:
            ok = scmk.me.wrap(EM, SCMK_FIGHT_RESET, around_reset) and ok
        if getattr(renpy.store, SCMK_FIGHT_BEGIN, None) is not None:
            ok = scmk.me.wrap(renpy.store, SCMK_FIGHT_BEGIN, around_begin) and ok
        return ok

    SCMK_FIGHT_STATE = {"lewd_watch": False, "lewd_enemy": None}

    def _scmk_lewd_watch():
        # one wrap of the game's lewd attack for both events: enemy_lewd_attack, and enemy_hit's e.lewd (the enemy
        # whose lewd attack is under way: its damage comes next)
        if SCMK_FIGHT_STATE["lewd_watch"]:
            return True
        S = renpy.store
        if getattr(S, SCMK_FIGHT_LEWD, None) is None:
            return False

        def after_lewd(original, enemy, *args, **kwargs):
            r = original(enemy, *args, **kwargs)
            try:
                action = r[1] if r is not None else None
            except Exception:
                action = None
            if action in SCMK_FIGHT_LEWD_ACTIONS:
                SCMK_FIGHT_STATE["lewd_enemy"] = enemy
                if SCMK_LISTENERS.get("enemy_lewd_attack"):
                    scmk.emit("enemy_lewd_attack", enemy=enemy, action=action, down=bool(kwargs.get("is_down", False)))
            return r

        SCMK_FIGHT_STATE["lewd_watch"] = scmk.me.wrap(S, SCMK_FIGHT_LEWD, after_lewd)
        return SCMK_FIGHT_STATE["lewd_watch"]

    def _scmk_ev_src_lewd():
        return _scmk_lewd_watch()

    def _scmk_ev_src_enemies_made():
        S = renpy.store
        if getattr(S, SCMK_FIGHT_PREPARE, None) is None:
            return False

        def after_prepare(original, game_state, room, *args, **kwargs):
            before = getattr(room, "prepared_enemies", None)
            r = original(game_state, room, *args, **kwargs)
            made = getattr(room, "prepared_enemies", None)
            if before is None and made and SCMK_LISTENERS.get("enemies_made"):
                try:
                    location = game_state.level.location.key
                except Exception:
                    location = None
                enemies = list(made)
                cfg = args[0] if args else kwargs.get("encounter_config")
                scmk.emit("enemies_made", enemies=enemies, room=room, location=location,
                          encounter=getattr(room, "event", None), config=cfg)
                if enemies != list(made):
                    room.prepared_enemies = tuple(enemies)
            return r

        return scmk.me.wrap(S, SCMK_FIGHT_PREPARE, after_prepare)

    SCMK_EVENT_LABELS.update({SCMK_TURN_START_LABEL: "turn_start", SCMK_TURN_END_LABEL: "turn_end"})
    SCMK_EVENT_SOURCES.update({
        "turn_start": ("label", _scmk_ev_src_labels),
        "turn_end": ("label", _scmk_ev_src_labels),
        "lewd_shown": ("closeup", _scmk_ev_src_closeup),
        "cum_shown": ("closeup", _scmk_ev_src_closeup),
        "sex_start": ("scene", _scmk_ev_src_scene),
        "sex_end": ("scene", _scmk_ev_src_scene),
        "hero_hit": ("hero_hit", _scmk_ev_src_hero_hit),
        "hero_skill": ("hero_skill", _scmk_ev_src_hero_skill),
        "enemy_hit": ("enemy_hit", _scmk_ev_src_enemy_hit),
        "enemy_lewd_attack": ("enemy_lewd_attack", _scmk_ev_src_lewd),
        "enemies_made": ("enemies_made", _scmk_ev_src_enemies_made),
    })
    SCMK_EVENTS[:] = sorted(SCMK_EVENT_SOURCES)
    # for code only: scmk.json rules don't offer these (yet)
    SCMK_CODE_ONLY_EVENTS = ("turn_start", "turn_end", "lewd_shown", "cum_shown", "sex_start", "sex_end",
                             "hero_hit", "hero_skill", "enemy_hit", "enemy_lewd_attack", "enemies_made")
