#=============================================================================
# scmk_59_skill.rpy  (SC Mod Kit)
#=============================================================================
#
# Skills of a mod's own in the heroine's battle menus.
#
#   def calming_word(e):
#       scmk.stats.set(e.enemy, "arousal", scmk.stats.get(e.enemy, "arousal", 0) - 15)
#       e.message(MYMOD.text("calming_word_done"))
#
#   MYMOD.skill("mymod_calming_word", menu="willpower", cost=30, cost_type="willpower", target="enemy",
#               run=calming_word, cutin=MYMOD.asset("cutin.png"))
#
# The skill is the game's own Skill: the game shows it in the menu (name, tooltip, cost, greyed out when she can't
# pay or `condition` says no), takes the cost and ends the action. The kit runs `run(e)` from one label of its
# own, after the cut-in (shown the game's way for BATTLE_ANIMATION_DURATION). Texts: "skill.<key>_text" (the
# name in the menu) and "skill.<key>_tooltip" in the mod's texts. Battles only in 0.6 (not down, not sex events).
#
# The game checks every skill when it starts (init 100) and stops on a key used twice: the kit refuses a key the
# game or another mod already has, with a plain warning, so the game still starts.

## api-section: Skills
## api: MOD.skill(key, menu, cost, cost_type, target, run, cutin=None, condition=None, icon=None, attack=None, include_arousal=None) -> Skill
## Puts a skill in the heroine's battle menu (None, with a warning, if the key is taken or the game has changed).
## - `menu`: `"willpower"` (the Willpower menu) or `"stamina"` (the Attack menu). `cost` and `cost_type` (`"willpower"`, `"stamina"`, `"energy"`, `"momentum"`): what it costs; the game takes it and greys the skill out when she can't pay.
## - `target`: `"enemy"` (needs an enemy to face) or `"none"`.
## - `run(e)`: what it does (`e.hero`, `e.enemy` the one she faces, `e.skill`, `e.message(text)` adds a line to the battle chat). An error gives a plain warning and the turn goes on.
## - `cutin`: a picture (`MOD.asset("cutin.png")`) or a displayable shown the game's way before `run`. `icon`: a small picture next to the name in the menu.
## - `condition(hero, event_manager)`: False greys it out.
## - `include_arousal`: True makes the cost grow with her arousal, as the game's own attacks do. Left out: True for a skill with `attack`, else False.
## - `attack`: makes it one of her attacks, the game's way: `{"kind": "light"|"heavy"|"mass", "multiplier": 0.4, "accuracy": 0.1, "traits": ()}` (`multiplier` on her damage, `accuracy` a share better or worse, `traits` the game's attack traits). Needs `target="enemy"`. A mass attack hits every enemy once. `run(e)` comes after the hits, with `e.resolution` (the game's last hit: `.hit`, `.damage`, `.critical`). The hits fire `hero_hit` with the skill's key.
## - Texts: `skill.<key>_text` (its name in the menu) and `skill.<key>_tooltip` in your mod's texts. Battles only for now (not down, not sex events).

init -880 python:

    SCMK_SKILLS = {}                    # key -> {"mod", "skill", "menu", "run", "condition", "cutin"}
    SCMK_SKILL_LABEL = "scmk_skill_run"
    SCMK_SKILL_ATTACK_LABEL = "scmk_skill_attack"          # a skill with attack=: her attack the game's way, then run(e)
    SCMK_SKILL_ATTACK_SPEC = "AttackSpec"
    SCMK_SKILL_ATTACK_KINDS = {"light": "ATTACK_KIND_LIGHT", "heavy": "ATTACK_KIND_HEAVY", "mass": "ATTACK_KIND_MASS"}
    SCMK_SKILL_STATE = {"installed": False}
    SCMK_SKILL_COST = {"willpower": "WILLPOWER_LABEL", "stamina": "STAMINA_LABEL", "energy": "ENERGY_LABEL",
                       "momentum": "MOMENTUM_LABEL"}
    SCMK_SKILL_TARGET = {"none": "SKILL_TARGET_NONE", "enemy": "SKILL_TARGET_CURRENT_ENEMY"}
    SCMK_SKILL_MENUS = {"willpower": "get_basic_willpower_skills", "stamina": "get_basic_stamina_skills"}

    def _scmk_skill_reachable():
        # every Skill the game's own init 100 scan would find in the store (globals, and inside dicts and lists)
        Skill = getattr(renpy.store, SCMK_SKILL_CLASS, None)
        if Skill is None:
            return []
        out, seen, todo = [], set(), list(renpy.store.__dict__.values())
        while todo:
            v = todo.pop()
            if id(v) in seen:
                continue
            seen.add(id(v))
            if isinstance(v, Skill):
                out.append(v)
            elif isinstance(v, dict):
                todo.extend(v.values())
            elif isinstance(v, (list, tuple, set, frozenset)):
                todo.extend(v)
        return out

    def _scmk_skill_menu(menu):
        def add_ours(original, *args, **kwargs):
            r = original(*args, **kwargs)
            if menu == "willpower" and (args[0] if args else kwargs.get("source")) != getattr(renpy.store, "BATTLE_LABEL", None):
                return r
            ours = [reg["skill"] for reg in SCMK_SKILLS.values() if reg["menu"] == menu and reg["mod"].enabled]
            if not ours:
                return r
            r = list(r)
            return r + [s for s in ours if s not in r]
        add_ours.__name__ = "scmk_skill_menu_" + menu
        return add_ours

    def _scmk_skill_available(original, self, hero_object, *args, **kwargs):
        r = original(self, hero_object, *args, **kwargs)
        reg = SCMK_SKILLS.get(getattr(self, "key", None))
        if r and reg is not None and reg["condition"] is not None and reg["skill"] is self:
            em = args[0] if args else kwargs.get("event_manager")
            return bool(reg["condition"](hero_object, em))
        return r

    def _scmk_skill_text(rest):
        # the game's "skill.<key>_text", "_tooltip" and "_tooltip_alt" for a mod's skill, from its texts
        for suffix in ("_tooltip_alt", "_tooltip", "_text"):
            if rest.endswith(suffix):
                key = rest[:-len(suffix)]
                reg = SCMK_SKILLS.get(key)
                if reg is None:
                    return None
                missing = object()
                t = reg["mod"].text("skill." + rest, missing)
                if t is missing and suffix == "_tooltip_alt":
                    t = reg["mod"].text("skill." + key + "_tooltip", missing)
                if t is missing:
                    return key if suffix == "_text" else ""
                return t
        return None

    def _scmk_skill_install():
        if SCMK_SKILL_STATE["installed"]:
            return True
        s = renpy.store
        Skill = getattr(s, SCMK_SKILL_CLASS, None)
        if Skill is None or any(getattr(s, n, None) is None for n in SCMK_SKILL_MENUS.values()):
            return False
        ok = scmk.me.wrap(Skill, "check_available", _scmk_skill_available)
        for menu, name in SCMK_SKILL_MENUS.items():
            ok = scmk.me.wrap(s, name, _scmk_skill_menu(menu)) and ok
        ok = scmk_game_text_source("skill.", _scmk_skill_text) and ok
        SCMK_SKILL_STATE["installed"] = ok
        return ok

    def _scmk_skill_attack_spec(mod, key, attack, target):
        # (AttackSpec, the attack's numbers) or None after a log line
        kind = attack.get("kind") if isinstance(attack, dict) else None
        const = SCMK_SKILL_ATTACK_KINDS.get(kind)
        spec_class = getattr(renpy.store, SCMK_SKILL_ATTACK_SPEC, None)
        if const is None or target != "enemy" or spec_class is None or getattr(renpy.store, const, None) is None:
            mod.log("skill {}: attack kind must be one of {} with target='enemy' (got {!r}, {!r}){}".format(
                key, sorted(SCMK_SKILL_ATTACK_KINDS), kind, target,
                "" if spec_class is not None else "; this game version has no " + SCMK_SKILL_ATTACK_SPEC))
            return None
        try:
            numbers = {"kind": kind, "multiplier": float(attack.get("multiplier", 1.0)),
                       "accuracy": float(attack.get("accuracy", 0.0))}
            spec = spec_class(getattr(renpy.store, const), "skill.{}_text".format(key),
                              traits=tuple(attack.get("traits", ())))
        except Exception as e:
            mod.log("skill {}: attack: {}".format(key, e))
            return None
        return spec, numbers

    def _scmk_skill_make(mod, key, menu, cost, cost_type, target, run, cutin=None, condition=None, icon=None,
                         attack=None, include_arousal=None):
        if not mod.enabled:
            return None
        s = renpy.store
        Skill = getattr(s, SCMK_SKILL_CLASS, None)
        names = [SCMK_SKILL_COST.get(cost_type), SCMK_SKILL_TARGET.get(target), "MAIN_MENU_ID", "BATTLE_LABEL"]
        if menu not in SCMK_SKILL_MENUS or None in names[:2]:
            mod.log("skill {}: menu must be one of {}, cost_type one of {}, target one of {} (got {!r}, {!r}, {!r})".format(
                key, sorted(SCMK_SKILL_MENUS), sorted(SCMK_SKILL_COST), sorted(SCMK_SKILL_TARGET), menu, cost_type, target))
            mod.warn(scmk_t("w_part_off", log=mod._log_name()))
            return None
        attack_spec = None
        if attack is not None:
            attack_spec = _scmk_skill_attack_spec(mod, key, attack, target)
            if attack_spec is None:
                mod.warn(scmk_t("w_part_off", log=mod._log_name()))
                return None
        if Skill is None or any(not hasattr(s, n) for n in names) or not _scmk_skill_install():
            mod.log("skill {}: this game version has no {} (or its skill menus changed)".format(key, SCMK_SKILL_CLASS))
            mod.warn(scmk_t("w_part_missing", log=mod._log_name()))
            return None
        other = SCMK_SKILLS.get(key)
        if other is not None or any(getattr(v, "key", None) == key for v in _scmk_skill_reachable()):
            name = other["mod"].name if other is not None else "Saintly Corruption"
            mod.log("skill {}: {} already has a skill with this key, this one is left out".format(key, name))
            mod.warn(scmk_t("w_skill_taken", other=name), notify=False)
            return None
        extra = {"attack": attack_spec[0]} if attack_spec is not None else {}
        if include_arousal is None:
            include_arousal = attack_spec is not None           # her attacks cost more as her arousal grows
        extra["include_arousal"] = bool(include_arousal)
        skill = Skill(key=key, label=SCMK_SKILL_ATTACK_LABEL if attack_spec is not None else SCMK_SKILL_LABEL,
                      return_menu_id=getattr(s, "MAIN_MENU_ID"), cost=cost,
                      cost_type=getattr(s, names[0]), target_type=getattr(s, names[1]),
                      contexts=(getattr(s, "BATTLE_LABEL"),), **extra).bind_action()
        if icon is not None:
            if mod.loadable(icon):
                _scmk_swap_file(scmk.me, SCMK_SKILL_ICONS + key + ".png", icon)
            else:
                mod.log("skill {}: icon file missing: {}".format(key, icon))
                mod.warn(scmk_t("w_file"))
        if isinstance(cutin, str) and not mod.loadable(cutin):
            mod.log("skill {}: cut-in file missing: {}".format(key, cutin))
            mod.warn(scmk_t("w_file"))
            cutin = None
        SCMK_SKILLS[key] = {"mod": mod, "skill": skill, "menu": menu, "run": mod.guard(run), "cutin": cutin,
                            "condition": mod.guard(condition) if condition is not None else None,
                            "attack": attack_spec[1] if attack_spec is not None else None}
        mod.log("skill {} made ({} menu, {} {}, target {}{}{})".format(
            key, menu, cost, cost_type, target, ", cut-in" if cutin is not None else "",
            ", a {} attack".format(attack_spec[1]["kind"]) if attack_spec is not None else ""))
        return skill

    SCMKMod.skill = (lambda self, key, menu, cost, cost_type, target, run, cutin=None, condition=None, icon=None,
                     attack=None, include_arousal=None:
                     _scmk_skill_make(self, key, menu, cost, cost_type, target, run, cutin, condition, icon, attack,
                                      include_arousal))

    def scmk_skill_attack_kind():
        # "light", "heavy" or "mass" while a mod's attack skill is being used, else None (kit label)
        reg = _scmk_skill_now()
        return reg["attack"]["kind"] if reg is not None and reg.get("attack") and reg["mod"].enabled else None

    def scmk_skill_attack_values():
        # the game's numbers for her attack, as its own skills get them, with the skill's multiplier and accuracy
        reg = _scmk_skill_now()
        a = reg["attack"]
        values = getattr(renpy.store.hero, a["kind"] + "_attack")(a["multiplier"])
        if a["accuracy"]:
            values = (values[0], values[1], int(round(values[2] * (1.0 + a["accuracy"]))), values[3])
        return tuple(values)

    def _scmk_skill_now():
        em = getattr(renpy.store, SCMK_EVENT_MANAGER, None)
        skill = getattr(em, "skill", None)
        return SCMK_SKILLS.get(getattr(skill, "key", None))

    def scmk_skill_cutin():
        # the cut-in of the mod skill being used, or None (kit label)
        reg = _scmk_skill_now()
        return reg["cutin"] if reg is not None and reg["mod"].enabled else None

    def scmk_skill_run_now(resolution=None):
        # runs the mod skill being used; the lines it asked for, for the battle chat (kit label)
        reg = _scmk_skill_now()
        if reg is None:
            em = getattr(renpy.store, SCMK_EVENT_MANAGER, None)
            scmk.log("skill {}: no mod has it now (removed since the save?), nothing done".format(
                getattr(getattr(em, "skill", None), "key", "?")))
            return []
        if not reg["mod"].enabled:
            return []
        lines = []
        e = SCMKEvent("skill", {"hero": getattr(renpy.store, "hero", None), "enemy": scmk.battle.current_enemy(),
                                "skill": reg["skill"], "message": lambda text: lines.append(str(text)),
                                "resolution": resolution})
        reg["run"](e)
        return lines

# every mod skill's label (the game checks at init 100 that a skill's label exists)
label scmk_skill_run:
    $ renpy.dynamic("_scmk_skill_cut", "_scmk_skill_lines")
    $ _scmk_skill_cut = scmk_skill_cutin()
    if _scmk_skill_cut is not None:
        show screen battle_animation(_scmk_skill_cut)
        with hpunch
        $ renpy.pause(BATTLE_ANIMATION_DURATION, hard=True)
        hide screen battle_animation_ui
    $ _scmk_skill_lines = scmk_skill_run_now()
    while _scmk_skill_lines:
        call send_system_message (_scmk_skill_lines.pop(0))
    return

# a mod skill with attack=: her attack as the game's own skills make it (battle_skills.heavy_attack and
# mass_attack), each hit through the game's battle_hero_turn.hit, then the mod's run(e) with e.resolution
label scmk_skill_attack:
    $ renpy.dynamic("_scmk_att_kind", "_scmk_att_action", "_scmk_att_targets", "_scmk_att_target", "_scmk_att_res",
                    "_scmk_skill_lines", "_scmk_skill_cut")
    $ _scmk_att_kind = scmk_skill_attack_kind()
    if _scmk_att_kind is None or event_manager.get_current_enemy() is None:
        return
    # its cut-in first, as for the mod skills without attack=
    $ _scmk_skill_cut = scmk_skill_cutin()
    if _scmk_skill_cut is not None:
        show screen battle_animation(_scmk_skill_cut)
        with hpunch
        $ renpy.pause(BATTLE_ANIMATION_DURATION, hard=True)
        hide screen battle_animation_ui
    $ _scmk_att_action = begin_battle_action(event_manager, skill=event_manager.skill)
    $ _scmk_att_targets = list(event_manager.enemies.values()) if _scmk_att_kind == "mass" else [event_manager.get_current_enemy()]
    $ _scmk_att_res = None
    $ hero.hide_sprite()
    show screen battle_animation("hero_attack", animation_transform=hero_attack_transform)
    while _scmk_att_targets:
        $ _scmk_att_target = _scmk_att_targets.pop(0)
        if _scmk_att_target in event_manager.enemies.values() and _scmk_att_target.stamina > 0:
            call battle_hero_turn.hit (_scmk_att_target, scmk_skill_attack_values(), _scmk_att_action.strike())
            $ _scmk_att_res = getattr(store, "obj_resolution", None)
    $ renpy.pause(BATTLE_ANIMATION_DURATION, hard=True)
    hide screen battle_animation_ui
    call hero_walk
    $ hero.show_sprite()
    $ _scmk_skill_lines = scmk_skill_run_now(_scmk_att_res)
    while _scmk_skill_lines:
        call send_system_message (_scmk_skill_lines.pop(0))
    return _scmk_att_action
