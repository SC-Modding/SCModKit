#=============================================================================
# scmk_59_status.rpy  (SC Mod Kit)
#=============================================================================
#
# Statuses of a mod's own, made the game's way, and giving, taking and checking any status.
#
#   CALM = MYMOD.status("calm", icon=MYMOD.asset("calm.png"), duration=3,
#                       stats={PERK_STAT_EVADE_MODIFIER: 0.1}, every_turn=calm_tick)
#   scmk.status.give("hero", CALM)        on her, or back to 3 turns if she already has it
#   scmk.status.has("hero", "calm")       True while it is on
#   scmk.status.take("hero", "calm")      takes it off
#
# The status is the game's own Status: the game shows its icon and tooltip, counts its turns and applies its
# stats. Texts: "status.<key>" (the tooltip, like the game's: a name in {size=+3}...{/size}, then the text) and
# "status.<key>_abbreviation" (optional) in the mod's texts. every_turn(e) runs once a turn while it is on, at
# the game's own tick; the heroine still acts. skips_turn=True makes it a status like the game's stun instead.
#
# When a save has a status of a mod that is no longer installed, the kit takes it off as the save loads.

## api-section: Statuses
## api: MOD.status(key, icon, duration, stats=None, every_turn=None, group=None, tags=(), infinite=False, skips_turn=False, when="post") -> Status
## Makes a status the game shows and counts like its own (None, with a warning, if the game has changed or another mod already has `key`).
## - `icon`: one of the game's icons by name (`"debuff"`, `"defence"`, `"stun"`, `"arousal"`... in `images/interface/status/`) or your own picture (`MOD.asset("calm.png")`, 50 x 50).
## - `duration`: turns. `infinite=True`: until taken off. `stats`: the game's stat names and amounts, like its own statuses (`{PERK_STAT_EVADE_MODIFIER: 0.1}`).
## - `every_turn(e)`: runs once a turn while it is on (`e.who`, `e.hero` True on the heroine, `e.status`, `e.turns_left` counting this turn). The heroine still acts; `skips_turn=True` makes her (or the enemy) lose the turn, like the game's stun.
## - `group`: a new status of the same group replaces the old one. `tags`: the game's status tags (`STATUS_TAG_BATTLE` takes it off when the battle ends).
## - `when`: the game's tick it counts down on, `"post"` (after an enemy acts; for the heroine both come at the start of her turn) or `"pre"`.
## - Texts: `status.<key>` (its tooltip) and `status.<key>_abbreviation` (optional) in your mod's texts.
## api: scmk.status
## Giving, taking and checking statuses, the mods' and the game's own: `give`, `take` and `has` below.
## api: scmk.status.give(who, status, refresh=True) -> status or None
## Puts `status` (the object, or a mod status's key) on `who` (`"hero"`, or an enemy). Unlike the game, a status already on gets its full duration back; `refresh=False` leaves it as it is (the game's way). Returns the status on `who`.
## api: scmk.status.take(who, key) -> bool
## Takes the status `key` off `who`. False if it wasn't on.
## api: scmk.status.has(who, key) -> bool
## True while `who` has the status `key`.
## api: scmk.status.set_stat(who, key, stat, value, number=None) -> bool
## Changes one stat of the status `key` while it is on `who` (that one only, not the status everyone gets): `scmk.status.set_stat(enemy, "mymod_armour", PERK_STAT_DEFENCE_MODIFIER, 0.1, number=12)`. `number` shows on its icon in place of its short name (None: its short name again). False when `who` hasn't it.

init -880 python:

    SCMK_STATUSES = {}                  # key -> {"mod", "status", "every_turn"}
    SCMK_STATUS_SKIP_LABEL = "scmk_status_skip"
    SCMK_STATUS_STATE = {"installed": False, "said": set()}

    def _scmk_status_who(who):
        if isinstance(who, str):
            return getattr(renpy.store, who, None) if who == "hero" else None
        return who

    def _scmk_status_tick(original, self, time_for_calc=None, *args, **kwargs):
        # every_turn of the mods' statuses on self, at their own tick, before the game counts it down
        if time_for_calc is None:
            time_for_calc = getattr(renpy.store, "PRE_ACTION_CALC", "pre")
        for s in list(getattr(self, "statuses", None) or []):
            reg = SCMK_STATUSES.get(getattr(s, "key", None))
            if reg is None or reg["every_turn"] is None or not reg["mod"].enabled:
                continue
            if s.time_for_calc != time_for_calc:          # once a turn, at its own tick (infinite ones too)
                continue
            reg["every_turn"](SCMKEvent("every_turn", {"who": self, "hero": self is getattr(renpy.store, "hero", None),
                                                       "status": s, "turns_left": s.duration}))
        return original(self, time_for_calc, *args, **kwargs)

    def _scmk_status_text(rest):
        # the game's "ui.statuses.<key>" and "<key>_abbreviation" for a mod's status, from its texts
        short = rest.endswith("_abbreviation")
        reg = SCMK_STATUSES.get(rest[:-len("_abbreviation")] if short else rest)
        if reg is None:
            return None
        missing = object()
        t = reg["mod"].text("status." + rest, missing)
        if t is missing:
            return None if short else reg["status"].key
        return t

    def _scmk_status_install():
        if SCMK_STATUS_STATE["installed"]:
            return True
        SI = getattr(renpy.store, "StatusInterface", None)
        if SI is None or getattr(renpy.store, "Translate", None) is None:
            return False
        ok = scmk.me.wrap(SI, "check_status", _scmk_status_tick)
        ok = scmk_game_text_source(SCMK_STATUS_TEXTS, _scmk_status_text) and ok
        SCMK_STATUS_STATE["installed"] = ok
        return ok

    def _scmk_status_game_has(key):
        # a status of the game's own with this key (the game makes them at init, as globals)
        Status = getattr(renpy.store, SCMK_STATUS_CLASS, None)
        if Status is None:
            return False
        for v in list(renpy.store.__dict__.values()):
            if type(v) is Status and getattr(v, "key", None) == key and v is not SCMK_STATUSES.get(key, {}).get("status"):
                return True
        return False

    def _scmk_status_make(mod, key, icon, duration, stats=None, every_turn=None, group=None, tags=(), infinite=False,
                          skips_turn=False, when="post"):
        if not mod.enabled:
            return None
        Status = getattr(renpy.store, SCMK_STATUS_CLASS, None)
        if Status is None or not _scmk_status_install():
            mod.log("status {}: this game version has no {} (or its status code changed)".format(key, SCMK_STATUS_CLASS))
            mod.warn(scmk_t("w_part_missing", log=mod._log_name()))
            return None
        other = SCMK_STATUSES.get(key)
        if other is not None or _scmk_status_game_has(key):
            name = other["mod"].name if other is not None else "Saintly Corruption"
            mod.log("status {}: {} already has a status with this key, this one is left out".format(key, name))
            mod.warn(scmk_t("w_status_taken", other=name), notify=False)
            return None
        icon_name = icon
        if not ("/" in icon or icon.endswith(".png")) and not renpy.loadable(SCMK_STATUS_ICONS + icon + ".png"):
            mod.log("status {}: the game has no icon '{}', using 'debuff'".format(key, icon))
            icon_name = "debuff"
        elif "/" in icon or icon.endswith(".png"):
            icon_name = "scmk_{}_{}".format(mod.id, key)
            if not mod.loadable(icon):
                mod.log("status {}: icon file missing: {}".format(key, icon))
                mod.warn(scmk_t("w_file"))
                icon_name = "debuff"
            else:
                # the game shows <SCMK_STATUS_ICONS><icon>.png: the kit serves the mod's picture under that name
                _scmk_swap_file(scmk.me, SCMK_STATUS_ICONS + icon_name + ".png", icon)
        tick = getattr(renpy.store, "PRE_ACTION_CALC" if when == "pre" else "POST_ACTION_CALC", when)
        status = Status(key=key, icon=icon_name, stats=dict(stats or {}), duration=duration, is_infinite=infinite,
                        status_label=SCMK_STATUS_SKIP_LABEL if skips_turn else "", time_for_calc=tick, group=group,
                        tags=list(tags) + ["scmk:" + mod.id])
        SCMK_STATUSES[key] = {"mod": mod, "status": status,
                              "every_turn": mod.guard(every_turn) if every_turn is not None else None}
        _scmk_status_number_install()                       # a saved number shows after a load, before any set_stat
        mod.log("status {} made ({} turns{}{})".format(key, "infinite" if infinite else duration,
                                                         ", every_turn" if every_turn else "", ", skips the turn" if skips_turn else ""))
        return status

    def _scmk_status_undo(mod):
        for key in [k for k, r in SCMK_STATUSES.items() if r["mod"] is mod]:
            SCMK_STATUSES[key]["every_turn"] = None          # stays known (its texts and icon) while saves have it

    SCMK_UNDO.append(_scmk_status_undo)

    class SCMKStatus(object):
        def _status(self, status):
            if isinstance(status, str):
                reg = SCMK_STATUSES.get(status)
                return reg["status"] if reg is not None else None
            return status

        def give(self, who, status, refresh=True):
            obj, status = _scmk_status_who(who), self._status(status)
            if obj is None or status is None or not hasattr(obj, "apply_status"):
                return None
            had = obj.get_status(status.key) if hasattr(obj, "get_status") else None
            on = obj.apply_status(status)
            if had is not None and refresh and on is not None and not hasattr(on, "stacks"):
                on.duration = status.duration
            return on

        def take(self, who, key):
            obj = _scmk_status_who(who)
            if obj is None or not hasattr(obj, "get_status"):
                return False
            on = obj.get_status(key)
            if on is None:
                return False
            obj.remove_status(on)
            return True

        def has(self, who, key):
            obj = _scmk_status_who(who)
            return obj is not None and hasattr(obj, "get_status") and obj.get_status(key) is not None

        def set_stat(self, who, key, stat, value, number=None):
            # the status `key` on `who` gets stats[stat] = value (its own copy), and `number` on its icon
            obj = _scmk_status_who(who)
            on = obj.get_status(key) if obj is not None and hasattr(obj, "get_status") else None
            if on is None:
                return False
            on.stats = dict(on.stats or {})
            on.stats[stat] = value
            on._scmk_number = None if number is None else int(number)
            if number is not None:
                _scmk_status_number_install()
            if hasattr(obj, "calculate_status_effects"):
                obj.calculate_status_effects()
            return True

    def _scmk_status_abbreviation(original, self, *args, **kwargs):
        n = getattr(self, "_scmk_number", None)
        return str(n) if n is not None else original(self, *args, **kwargs)

    def _scmk_status_number_install():
        if not SCMK_STATUS_STATE.get("number"):
            S = getattr(renpy.store, SCMK_STATUS_CLASS, None)
            SCMK_STATUS_STATE["number"] = (S is not None and getattr(S, "abbreviation", None) is not None
                                           and scmk.me.wrap(S, "abbreviation", _scmk_status_abbreviation))
        return SCMK_STATUS_STATE["number"]

    SCMKKit.status = SCMKStatus()
    SCMKMod.status = (lambda self, key, icon, duration, stats=None, every_turn=None, group=None, tags=(), infinite=False,
                      skips_turn=False, when="post":
                      _scmk_status_make(self, key, icon, duration, stats, every_turn, group, tags, infinite, skips_turn, when))

    def _scmk_status_after_load():
        # a save with statuses of a mod that is gone: take them off (their icons and texts went with the mod)
        people = [getattr(renpy.store, "hero", None)]
        em = getattr(renpy.store, SCMK_EVENT_MANAGER, None)
        try:
            people += list(em.enemies.values()) if em is not None else []
            people += list(getattr(em, "enemies_list", None) or []) if em is not None else []
        except Exception:
            pass
        try:
            # the enemies waiting in an expedition's rooms
            for node in getattr(getattr(getattr(renpy.store, "game", None), "level", None), "nodes", None) or []:
                for room in getattr(node, "rooms", None) or []:
                    people += list(getattr(room, "prepared_enemies", None) or ())
        except Exception:
            pass
        for p in people:
            statuses = getattr(p, "statuses", None)
            if not statuses:
                continue
            gone = [s for s in statuses if any(str(t).startswith("scmk:") for t in (getattr(s, "tags", None) or []))
                    and getattr(s, "key", None) not in SCMK_STATUSES]
            for s in gone:
                try:
                    p.remove_status(s)
                except Exception:
                    statuses.remove(s)
                scmk.log("status {} taken off as the save loaded: its mod ({}) isn't installed".format(
                    s.key, ", ".join(str(t)[5:] for t in s.tags if str(t).startswith("scmk:"))))

    config.after_load_callbacks.append(_scmk_status_after_load)

# a status made with skips_turn=True: the game calls this label instead of the heroine's (or enemy's) turn
label scmk_status_skip:
    return
