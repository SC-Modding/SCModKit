#=============================================================================
# scmk_55_events.rpy  (SC Mod Kit)
#=============================================================================
#
# Events: "tell me when X happens", without finding and hooking the game's
# code yourself. The kit knows where each event happens in the game, and
# when the game changes, the kit is updated, not every mod.
#
#   def mymod_after_orgasm(e):
#       e.hero.stamina += 50
#   MYMOD.on("orgasm", mymod_after_orgasm)
#
# Your function gets one event object `e`: e.name and the event's data as
# attributes (below). It runs after the game did its part.
#
#   game_start     a new playthrough: the game's objects exist, before the difficulty choice
#   game_load      a save was loaded
#   map            the heroine is back on the map (between events and battles)
#   new_day        a new day began                         e.day
#   battle_start   a battle began                          e.encounter (the game's battle state)
#   battle_end     a battle ended                          e.result (the game's BATTLE_RESULT_...), e.won
#   status_gained  someone got a status                    e.who, e.status, e.hero (True if it is the heroine)
#   orgasm         the heroine had an orgasm               e.hero (the heroine), e.status
#   label          the game reached a label                e.label
#   turn_start, turn_end, lewd_shown, cum_shown, sex_start, sex_end: a battle's turns and close-ups,
#                  see scmk_56_battle.rpy
#
# Your own events, for other mods to listen to (use your mod id as a prefix):
#   scmk.emit("MyMod.boss_beaten", boss=enemy)
#
# If your function raises, it is logged, switched off and warned once; the
# game and the other mods' functions go on. Functions run in the order they
# were added (load order).
#
# Game helpers, for checks every mod needs:
#   scmk.game.in_game()            a playthrough runs (not the main menu, not a gallery replay)
#   scmk.game.hero                 the heroine, or None outside a playthrough
#   scmk.game.day                  the day number, or None
#   scmk.game.in_battle()          a battle is on screen
#   scmk.game.normal_difficulty()  True on normal, False on hard (or outside a playthrough)
#   scmk.game.can_save()           saving is allowed here and now (the game's rules)

## api-section: Events and game helpers
## api: MOD.on(event, fn) -> listener
## Calls `fn(e)` when `event` happens. Built in: `game_start`, `game_load`, `map`, `new_day` (`e.day`), `battle_start` (`e.encounter`), `battle_end` (`e.result`, `e.won`), `status_gained` (`e.who`, `e.status`, `e.hero`), `orgasm` (`e.hero`, `e.status`), `label` (`e.label`), and a battle's `turn_start` / `turn_end` (`e.turn`), `lewd_shown` / `cum_shown` (`e.label`, `e.image`, `e.enemy`), `sex_start` (`e.scene`, `e.desire`, `e.enemy`) and `sex_end` (`e.scene`), and the fight's `hero_hit` (`e.enemy`, `e.kind`, `e.skill`, `e.hit`, `e.critical`, `e.damage`, `e.raw`), `hero_skill` (`e.skill`, `e.target`), `enemy_hit` (`e.enemy`, `e.damage`, `e.raw`, `e.critical`, `e.down`, `e.lewd`), `enemy_lewd_attack` (`e.enemy`, `e.action`, `e.down`) and `enemies_made` (`e.enemies`, `e.room`, `e.location`, `e.encounter`, `e.config`). Other mods' events look like `"SomeMod.something"`.
## A function that raises is switched off with a warning; the others go on.
## api: MOD.off(event, fn=None) -> bool
## Stops listening (to `fn` only, or every function of yours for that event).
## api: scmk.emit(name, **data) -> e
## Sends your own event to the mods listening. Name it with your mod id: `scmk.emit("MyMod.boss_beaten", boss=enemy)`.
## api: scmk.game.in_game() -> bool
## A playthrough runs (not the main menu, not a gallery replay).
## api: scmk.game.hero
## The heroine, or None outside a playthrough.
## api: scmk.game.day
## The day number, or None outside a playthrough.
## api: scmk.game.in_battle() -> bool
## A battle is on screen.
## api: scmk.game.normal_difficulty() -> bool
## True on normal difficulty, False on hard or outside a playthrough.
## api: scmk.game.can_save() -> bool
## Saving is allowed here and now, by the game's rules (normal difficulty, not in a replay or a menu).
## api-skip: scmk.game

init -900 python:

    class SCMKEvent(object):
        def __init__(self, name, data):
            self.name = name
            self.__dict__.update(data)

        def __repr__(self):
            return "<SCMKEvent {} {}>".format(self.name, {k: v for k, v in self.__dict__.items() if k != "name"})

    class SCMKListener(object):
        def __init__(self, mod, event, fn):
            self.mod = mod
            self.event = event
            self.fn = fn
            self.fn_name = getattr(fn, "__name__", "?")
            self.active = True

    SCMK_LISTENERS = {}          # event name -> [SCMKListener]
    SCMK_EVENT_STATE = {"ready": False, "installed": set()}

    # where each built-in event comes from: installed the first time a mod listens to it,
    # so the game's code is only touched for events someone uses
    def _scmk_ev_src_labels():
        config.label_callbacks.append(_scmk_ev_on_label)
        return True

    SCMK_EVENT_LABELS = {"intro.choice_diffuculty": "game_start", "map": "map",
                         "location_core.battle_result": "battle_end"}

    def _scmk_ev_on_label(label, abnormal):
        if SCMK_LISTENERS.get("label"):
            scmk.emit("label", label=label)
        ev = SCMK_EVENT_LABELS.get(label)
        if ev == "battle_end":
            result = getattr(renpy.store, "battle_result", None)
            won = result in tuple(getattr(renpy.store, n, object()) for n in ("BATTLE_RESULT_WIN", "BATTLE_RESULT_COMPROMISED_WIN"))
            scmk.emit("battle_end", result=result, won=won)
        elif ev in ("turn_start", "turn_end"):
            if SCMK_LISTENERS.get(ev):
                scmk.emit(ev, turn=scmk.battle.turn())
        elif ev:
            scmk.emit(ev)

    def _scmk_ev_src_load():
        def on_load():
            scmk.emit("game_load")
        config.after_load_callbacks.append(on_load)
        return True

    def _scmk_ev_src_new_day():
        Game = getattr(renpy.store, "Game", None)
        if Game is None:
            return False
        def after_change_day(original, self, *args, **kwargs):
            r = original(self, *args, **kwargs)
            scmk.emit("new_day", day=getattr(self, "day", None))
            return r
        return scmk.me.wrap(Game, "change_day", after_change_day)

    def _scmk_ev_src_battle_start():
        if getattr(renpy.store, "start_battle_encounter", None) is None:
            return False
        def after_start_battle(original, *args, **kwargs):
            r = original(*args, **kwargs)
            scmk.emit("battle_start", encounter=r)
            return r
        return scmk.me.wrap(renpy.store, "start_battle_encounter", after_start_battle)

    def _scmk_ev_src_status():
        Hero = getattr(renpy.store, "Hero", None)
        if Hero is None:
            return False
        def after_apply_status(original, self, status, *args, **kwargs):
            r = original(self, status, *args, **kwargs)
            is_hero = self is getattr(renpy.store, "hero", None)
            if SCMK_LISTENERS.get("status_gained"):
                scmk.emit("status_gained", who=self, status=status, hero=is_hero)
            if is_hero and SCMK_LISTENERS.get("orgasm"):
                o = getattr(renpy.store, "orgasm_status", None)
                if o is not None and getattr(status, "key", None) == getattr(o, "key", None):
                    scmk.emit("orgasm", hero=self, status=status)
            return r
        return scmk.me.wrap(Hero, "apply_status", after_apply_status)

    SCMK_EVENT_SOURCES = {
        "game_start": ("label", _scmk_ev_src_labels),
        "map": ("label", _scmk_ev_src_labels),
        "battle_end": ("label", _scmk_ev_src_labels),
        "label": ("label", _scmk_ev_src_labels),
        "game_load": ("load", _scmk_ev_src_load),
        "new_day": ("new_day", _scmk_ev_src_new_day),
        "battle_start": ("battle_start", _scmk_ev_src_battle_start),
        "status_gained": ("status", _scmk_ev_src_status),
        "orgasm": ("status", _scmk_ev_src_status),
    }
    SCMK_EVENTS = sorted(SCMK_EVENT_SOURCES)      # the built-in event names

    def _scmk_ev_install(event):
        src = SCMK_EVENT_SOURCES.get(event)
        if src is None:
            return
        group, install = src
        if group in SCMK_EVENT_STATE["installed"]:
            return
        try:
            ok = install()
        except Exception as e:
            ok = False
            scmk.log("event {}: could not set up: {}".format(event, e))
            scmk.log(_scmk_traceback.format_exc())
        if ok:
            SCMK_EVENT_STATE["installed"].add(group)
            scmk.log("event source ready: {}".format(group))
        else:
            scmk.log("event {} is not available in this game version".format(event))
            for l in SCMK_LISTENERS.get(event, []):
                l.mod.warn(scmk_t("w_part_missing", log=l.mod._log_name()))

    def _scmk_on(mod, event, fn):
        if not mod.enabled:
            return None
        l = SCMKListener(mod, event, fn)
        SCMK_LISTENERS.setdefault(event, []).append(l)
        if event not in SCMK_EVENT_SOURCES and "." not in event:
            mod.log("listening to {!r}: not a kit event; custom events should look like 'SomeMod.something'".format(event))
        else:
            mod.log("listening to {} with {}".format(event, l.fn_name))
        if SCMK_EVENT_STATE["ready"]:
            _scmk_ev_install(event)
        return l

    def _scmk_off(mod, event, fn=None):
        ls = SCMK_LISTENERS.get(event, [])
        keep = [l for l in ls if not (l.mod is mod and (fn is None or l.fn is fn))]
        SCMK_LISTENERS[event] = keep
        return len(keep) != len(ls)

    def _scmk_emit(name, **data):
        ev = SCMKEvent(name, data)
        for l in list(SCMK_LISTENERS.get(name, [])):
            if not (l.active and l.mod.enabled):
                continue
            try:
                l.fn(ev)
            except renpy.game.CONTROL_EXCEPTIONS:
                raise
            except Exception as e:
                l.active = False
                l.mod.log("ERROR in {} (event {}): {}".format(l.fn_name, name, e))
                l.mod.log(_scmk_traceback.format_exc())
                l.mod.warn(scmk_t("w_part_off", log=l.mod._log_name()))
        return ev

    SCMKMod.on = lambda self, event, fn: _scmk_on(self, event, fn)
    SCMKMod.off = lambda self, event, fn=None: _scmk_off(self, event, fn)
    SCMKKit.emit = lambda self, name, **data: _scmk_emit(name, **data)

    # ---- game helpers --------------------------------------------------------
    class SCMKGame(object):
        def in_game(self):
            return scmk_in_game()

        @property
        def hero(self):
            return getattr(renpy.store, "hero", None) if scmk_in_game() else None

        @property
        def day(self):
            g = getattr(renpy.store, "game", None)
            return getattr(g, "day", None) if scmk_in_game() else None

        def in_battle(self):
            try:
                return scmk_in_game() and bool(renpy.get_screen(SCMK_BATTLE_SCREEN))
            except Exception:
                return False

        def normal_difficulty(self):
            try:
                return scmk_in_game() and bool(renpy.store.game.is_normal_difficulty())
            except Exception:
                return False

        def can_save(self):
            return scmk_can_save()

    SCMKKit.game = SCMKGame()

init 1000 python:
    # every mod has said what it listens to: set up those events now (later ones as they come)
    SCMK_EVENT_STATE["ready"] = True
    for _scmk_ev in list(SCMK_LISTENERS):
        _scmk_ev_install(_scmk_ev)
