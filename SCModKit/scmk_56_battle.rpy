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

    SCMK_EVENT_LABELS.update({SCMK_TURN_START_LABEL: "turn_start", SCMK_TURN_END_LABEL: "turn_end"})
    SCMK_EVENT_SOURCES.update({
        "turn_start": ("label", _scmk_ev_src_labels),
        "turn_end": ("label", _scmk_ev_src_labels),
        "lewd_shown": ("closeup", _scmk_ev_src_closeup),
        "cum_shown": ("closeup", _scmk_ev_src_closeup),
        "sex_start": ("scene", _scmk_ev_src_scene),
        "sex_end": ("scene", _scmk_ev_src_scene),
    })
    SCMK_EVENTS[:] = sorted(SCMK_EVENT_SOURCES)
    # for code only: scmk.json rules don't offer these (yet)
    SCMK_CODE_ONLY_EVENTS = ("turn_start", "turn_end", "lewd_shown", "cum_shown", "sex_start", "sex_end")
