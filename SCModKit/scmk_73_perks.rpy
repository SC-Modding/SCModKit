#=============================================================================
# scmk_73_perks.rpy  (SC Mod Kit)
#=============================================================================
#
# Perks of a mod's own, bought on the game's skill page under a tab of the mod's own.
#
#   B1 = MYMOD.perk("mymod_breaker_1", "defence_stance", {"_mymod_breaker": 1}, 300,
#                   title={"en": "Armour Breaker", ...}, help={"en": "Strips more.\n\n• +25% stripping", ...})
#   B2 = MYMOD.perk("mymod_breaker_2", "defence_stance_1", {"_mymod_breaker": 1}, 450, title=..., help=...,
#                   required=[B1])
#   MYMOD.perk_set("mymod_armour", "images/interface/church/perks/holy.png", {"en": "Armour", ...}, [B1, B2])
#
# The perks are the game's own Perk: bought as the game's are (held, with faith, the price going up with each
# perk she has), kept in the save, their stats added to her (hero.get_perk_value("_mymod_breaker") reads 2 with
# both). The tab is a diamond under the game's six; it shows the set in the game's own panel.

## api-section: Perks
## api: MOD.perk(key, icon, stats, price, title, help, required=None) -> Perk
## Makes one of the game's perks (None, with a warning, if the key is taken). `icon`: a game perk icon's name (`images/interface/perks/hero/<icon>.png`; a rank suffix `_1`, `_2` is the game's way). `stats`: what she gets, `{stat: amount}`; your own stats start with `_<your mod id in lower case>_`. `price`: in faith. `title`, `help`: six-language texts (or functions, as for `MOD.game_text`), its name and its card's text (after `\n\n• ` the effect lines). `required`: perks (or keys) she needs first: ranks are perks each requiring the one before.
## api: MOD.perk_set(key, picture, title, perks, layout="vertical") -> tree
## A tab of your own on the game's skill page: a diamond with `picture` (a picture by path, 150 x 150 is best) and `title` (six languages) that shows `perks` in the game's panel, bought the game's way. Ranks get the I, II, III badges. `layout`: the game's tree layouts, `"vertical"`, `"binary"` or `"circle"`.

init -880 python:

    SCMK_PERKS = {}             # key -> {"mod", "perk"}
    SCMK_PERK_SETS = []         # {"key", "mod", "picture", "label", "tree"}, in the order mods made them
    SCMK_PERK_STATE = {"attached": False}
    SCMK_ROMAN = ("I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X")

    def _scmk_perk_game_keys(key):
        # True when the game already has a perk with this key (in the store, and inside its dicts and lists)
        Perk = getattr(renpy.store, SCMK_PERK_CLASS, None)
        if Perk is None:
            return False
        seen, todo = set(), list(renpy.store.__dict__.values())
        while todo:
            v = todo.pop()
            if id(v) in seen:
                continue
            seen.add(id(v))
            if isinstance(v, Perk):
                if getattr(v, "key", None) == key:
                    return True
            elif isinstance(v, dict):
                todo.extend(v.values())
            elif isinstance(v, (list, tuple, set, frozenset)):
                todo.extend(v)
        return False

    def _scmk_perk(mod, key, icon, stats, price, title, help, required=None):
        if not mod.enabled:
            return None
        Perk = getattr(renpy.store, SCMK_PERK_CLASS, None)
        if Perk is None:
            mod.log("perk {}: this game version has no {}".format(key, SCMK_PERK_CLASS))
            mod.warn(scmk_t("w_part_missing", log=mod._log_name()))
            return None
        if key in SCMK_PERKS or _scmk_perk_game_keys(key):
            other = SCMK_PERKS[key]["mod"].name if key in SCMK_PERKS else "Saintly Corruption"
            mod.log("perk {}: {} already has a perk with this key, this one is left out".format(key, other))
            mod.warn(scmk_t("w_part_off", log=mod._log_name()))
            return None
        needs = [getattr(r, "key", r) for r in (required or [])]
        perk = Perk(key, icon, dict(stats or {}), required=needs, price=price)
        perk._scmk_mod = mod.id                # kept in saves: a gone mod's perks come off at a load
        SCMK_PERKS[key] = {"mod": mod, "perk": perk}
        _scmk_game_text_add(SCMK_PERK_TITLE.format(key), title)
        _scmk_game_text_add(SCMK_PERK_HELP.format(key), help)
        mod.log("perk {} made (price {}{})".format(key, price, ", needs " + ", ".join(needs) if needs else ""))
        return perk

    def _scmk_perk_ranks(perks):
        # I, II, III... for perks in a chain (each requiring the one before), none for a perk alone
        by_key = {p.key: p for p in perks}
        rank = {}

        def depth(p, seen=()):
            if p.key in rank:
                return rank[p.key]
            parents = [by_key[r] for r in p.required if r in by_key and r not in seen]
            rank[p.key] = 1 + max([depth(q, seen + (p.key,)) for q in parents] or [0])
            return rank[p.key]

        for p in perks:
            depth(p)
        in_chain = set()
        for p in perks:
            for r in p.required:
                if r in by_key:
                    in_chain.update((p.key, r))
        return {k: SCMK_ROMAN[min(n, len(SCMK_ROMAN)) - 1] for k, n in rank.items() if k in in_chain}

    def _scmk_perk_set(mod, key, picture, title, perks, layout="vertical"):
        if not mod.enabled:
            return None
        Tree = getattr(renpy.store, SCMK_PERK_TREE, None)
        perks = [p for p in (perks or []) if p is not None]
        if Tree is None or not perks:
            mod.log("perk set {}: {}".format(key, "no perks" if Tree is not None else
                                            "this game version has no " + SCMK_PERK_TREE))
            mod.warn(scmk_t("w_part_missing" if Tree is None else "w_part_off", log=mod._log_name()))
            return None
        if any(d["key"] == key for d in SCMK_PERK_SETS):
            mod.log("perk set {}: the key is taken".format(key))
            mod.warn(scmk_t("w_part_off", log=mod._log_name()))
            return None
        try:
            tree = Tree(perks, layout=layout, rank_labels=_scmk_perk_ranks(perks))
        except Exception as e:
            mod.log("perk set {}: {}".format(key, e))
            mod.warn(scmk_t("w_part_off", log=mod._log_name()))
            return None
        label = SCMK_PERK_SET_LABEL.format(key)
        _scmk_game_text_add(label, title)
        SCMK_PERK_SETS.append({"key": key, "mod": mod, "picture": picture, "label": label, "tree": tree})
        if not SCMK_PERK_STATE["attached"]:
            _scmk_attach(scmk.me, SCMK_PERK_MENU, "scmk_perk_tabs")
            SCMK_PERK_STATE["attached"] = True
        mod.log("perk set {} made ({} perks)".format(key, len(perks)))
        return tree

    SCMKMod.perk = (lambda self, key, icon, stats, price, title, help, required=None:
                    _scmk_perk(self, key, icon, stats, price, title, help, required))
    SCMKMod.perk_set = (lambda self, key, picture, title, perks, layout="vertical":
                        _scmk_perk_set(self, key, picture, title, perks, layout))

    def _scmk_perk_after_load():
        # perks of a mod that is gone (or no longer makes them) leave her, their stats with them; a mod that is
        # only switched off keeps hers for when it is on again
        hero = getattr(renpy.store, "hero", None)
        perks = getattr(hero, "perks", None)
        if not isinstance(perks, list) or not hasattr(hero, "remove_perk"):
            return
        for perk in list(perks):
            mod_id = getattr(perk, "_scmk_mod", None)
            if mod_id is None or getattr(perk, "key", None) in SCMK_PERKS:
                continue
            mod = scmk.mods.get(mod_id)
            if mod is not None and not mod.enabled:
                continue
            try:
                hero.remove_perk(perk)
                scmk.log("perk {} of {} taken off her: the mod no longer has it".format(perk.key, mod_id))
            except Exception as e:
                scmk.log("perk {} of {}: could not take it off: {}".format(perk.key, mod_id, e))

    config.after_load_callbacks.append(_scmk_perk_after_load)

    def scmk_perk_sets_on():
        # the tabs to show, sets of mods that are on (kit screen): (key, picture, label) only. The screen's loop
        # variables are saved with the skill page while it is shown, so no mod or tree goes in them (a mod can't be
        # saved: a save with the skill page up failed on it)
        return [(d["key"], d["picture"], d["label"]) for d in SCMK_PERK_SETS if d["mod"].enabled]

    def scmk_perk_set_open(key):
        # shows the set in the game's own panel: the skill page's own two screen variables (kit screen)
        d = next((d for d in SCMK_PERK_SETS if d["key"] == key), None)
        s = renpy.get_screen(SCMK_PERK_MENU)
        if d is None or s is None:
            return
        scope = getattr(s, "scope", None)
        if not isinstance(scope, dict) or not all(v in scope for v in SCMK_PERK_MENU_VARS):
            scmk.log("perk set {}: the skill page has changed (no {})".format(key, ", ".join(SCMK_PERK_MENU_VARS)))
            return
        scope[SCMK_PERK_MENU_VARS[0]] = d["tree"]
        scope[SCMK_PERK_MENU_VARS[1]] = d["label"]
        renpy.restart_interaction()

    def scmk_perk_set_selected(key):
        s = renpy.get_screen(SCMK_PERK_MENU)
        scope = getattr(s, "scope", None) or {}
        d = next((d for d in SCMK_PERK_SETS if d["key"] == key), None)
        return d is not None and scope.get(SCMK_PERK_MENU_VARS[1]) == d["label"]

# the mods' tabs, under the game's six (attached to its skill page, over it: the page is zorder 10)
screen scmk_perk_tabs():
    zorder 20
    for _i, (_key, _picture, _label) in enumerate(scmk_perk_sets_on()):
        fixed:
            xysize (150, 150)
            pos (SCMK_PERK_TAB_POS[0] + _i * 160, SCMK_PERK_TAB_POS[1])
            use diamond_button(obj_idle=(make_selected_diamond_image(_picture) if scmk_perk_set_selected(_key) else Transform(_picture, alpha=0.8)), obj_hover=_picture, obj_action=Function(scmk_perk_set_open, _key), int_cell_size=150, str_id="scmk_perk_tab_" + _key)
            # its name at the diamond's foot, as the game writes its six
            text translation.get_value(_label):
                style translation.button_style
                pos (75, 132)
                anchor (0.5, 1.0)
                outlines DIAMOND_LABEL_DEFAULT_OUTLINES
                size DIAMOND_LABEL_DEFAULT_SIZE
