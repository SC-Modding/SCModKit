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
## api: MOD.skill(key, menu, cost, cost_type, target, run, cutin=None, condition=None, icon=None) -> Skill
## Puts a skill in the heroine's battle menu (None, with a warning, if the key is taken or the game has changed).
## - `menu`: `"willpower"` (the Willpower menu) or `"stamina"` (the Attack menu). `cost` and `cost_type` (`"willpower"`, `"stamina"`, `"energy"`, `"momentum"`): what it costs; the game takes it and greys the skill out when she can't pay.
## - `target`: `"enemy"` (needs an enemy to face) or `"none"`.
## - `run(e)`: what it does (`e.hero`, `e.enemy` the one she faces, `e.skill`, `e.message(text)` adds a line to the battle chat). An error gives a plain warning and the turn goes on.
## - `cutin`: a picture (`MOD.asset("cutin.png")`) or a displayable shown the game's way before `run`. `icon`: a small picture next to the name in the menu.
## - `condition(hero, event_manager)`: False greys it out.
## - Texts: `skill.<key>_text` (its name in the menu) and `skill.<key>_tooltip` in your mod's texts. Battles only for now (not down, not sex events).

init -880 python:

    SCMK_SKILLS = {}                    # key -> {"mod", "skill", "menu", "run", "condition", "cutin"}
    SCMK_SKILL_LABEL = "scmk_skill_run"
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

    def _scmk_skill_make(mod, key, menu, cost, cost_type, target, run, cutin=None, condition=None, icon=None):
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
        skill = Skill(key=key, label=SCMK_SKILL_LABEL, return_menu_id=getattr(s, "MAIN_MENU_ID"), cost=cost,
                      cost_type=getattr(s, names[0]), target_type=getattr(s, names[1]),
                      contexts=(getattr(s, "BATTLE_LABEL"),)).bind_action()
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
                            "condition": mod.guard(condition) if condition is not None else None}
        mod.log("skill {} made ({} menu, {} {}, target {}{})".format(key, menu, cost, cost_type, target,
                                                                     ", cut-in" if cutin is not None else ""))
        return skill

    SCMKMod.skill = (lambda self, key, menu, cost, cost_type, target, run, cutin=None, condition=None, icon=None:
                     _scmk_skill_make(self, key, menu, cost, cost_type, target, run, cutin, condition, icon))

    def _scmk_skill_now():
        em = getattr(renpy.store, SCMK_EVENT_MANAGER, None)
        skill = getattr(em, "skill", None)
        return SCMK_SKILLS.get(getattr(skill, "key", None))

    def scmk_skill_cutin():
        # the cut-in of the mod skill being used, or None (kit label)
        reg = _scmk_skill_now()
        return reg["cutin"] if reg is not None and reg["mod"].enabled else None

    def scmk_skill_run_now():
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
                                "skill": reg["skill"], "message": lambda text: lines.append(str(text))})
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
