#=============================================================================
# scmk_59_scene.rpy  (SC Mod Kit)
#=============================================================================
#
# The game's sex events, from a mod: which there are, starting one, which an enemy type picks, and other pictures
# in a scene's poses. A thin layer over what the game does itself, so its own rules (desire limits, where an event
# can start) still apply.
#
#   scmk.scene.profiles()                       the game's sex events: key, label, scene, desire, limit
#   scmk.scene.start("vaginal")                 starts one on the enemy she faces, when the game could (she is down)
#   MYMOD.scene_pool("bandit", add=["mouth"], weight={"vaginal": 2})
#   MYMOD.scene_picture("sex_event_ass_1", "head", MYMOD.asset("head.png"), when=lambda: MYMOD.get("on"))
#
# A scene's pictures are of two kinds: images the game names (image_<scene>_<part> or <scene>_<part>; the part
# is what you give) and files its screens show by path (images/scenes/<scene>/<file>.png; give the file name).
# scmk.scene.parts(scene) lists both. Nothing is copied: your picture, or another of the game's, is shown instead.

## api-section: Scenes
## api: scmk.scene
## The game's sex events: `profiles`, `can_start`, `start` and `parts` below; `MOD.scene_pool` and `MOD.scene_picture` change them.
## api: scmk.scene.profiles() -> list
## The game's sex events, each a dict: `key` (like `"vaginal"`), `label` (the game's label that sets it up), `scene` (its folder, like `"sex_event_type_bandit"`), `desire` (the desire it needs) and `limit` (how high that desire must be).
## api: scmk.scene.can_start() -> bool
## True where the game itself could start a sex event now: the heroine is down and none is on.
## api: scmk.scene.start(key, enemy=None) -> bool
## Starts the sex event `key` with `enemy` (the one she faces if not given), the game's way. False, with a line in the kit's log, when it can't start now (`can_start()` is False) or `key` isn't one of the game's.
## api: scmk.scene.parts(scene) -> list
## What can be shown differently in `scene` with `MOD.scene_picture`: the parts of the game's image names and the file names under `images/scenes/<scene>/`.
## api: MOD.scene_pool(enemy_type, add=(), remove=(), weight=None) -> bool
## Changes which sex events enemies of `enemy_type` (like `"bandit"`) can pick, and how likely each is: `add` and `remove` profile keys, `weight` a dict of key to a number (1 is the game's, 2 twice as likely, 0 never). The game's desire limits still decide which can be picked at all. Several mods' adds and removes add up; for a key's weight, the mod that loads last wins. A key the game doesn't have gives a plain warning and the rest still applies.
## api: MOD.scene_picture(scene, part, our_path, when=None) -> bool
## Shows `our_path` (your picture, or a game path) for `part` of `scene` (a part from `scmk.scene.parts`): a file name like `"body_25.png"`, or the part of an image name like `"head"`. `when` as in `MOD.replace_image`. A part the scene doesn't have gives a plain warning: at once (False) when the game's images are known, or once the game has started when they aren't yet (True until then).

init -880 python:

    import re as _scmk_scene_re

    SCMK_SCENE_POOLS = []           # (mod, enemy_type, add, remove, weight), in the order registered
    SCMK_SCENE_PICS = []            # (mod, scene, part, our_path, when) waiting for the game's image names
    SCMK_SCENE_STATE = {"hooked": False, "said": set()}

    def _scmk_scene_profiles():
        return getattr(renpy.store, SCMK_SCENE_PROFILES, None) or {}

    def _scmk_scene_folder(label):
        m = _scmk_scene_re.match(r"^prepare_(.+)_event$", label or "")
        return m.group(1) if m else None

    def _scmk_scene_say(msg):
        if msg not in SCMK_SCENE_STATE["said"]:
            SCMK_SCENE_STATE["said"].add(msg)
            scmk.me.log(msg)

    # ---- which events an enemy picks ---------------------------------------------------------------------------
    class SCMKSceneChoice(object):
        # what the game's choose_enemy_sex_event calls .choice(choices) on: the pick, weighed by the mods
        def __init__(self, weights):
            self.weights = weights

        def choice(self, choices):
            by_label = {p.get("label"): k for k, p in _scmk_scene_profiles().items()}
            ws = [max(0.0, float(self.weights.get(by_label.get(c[0]), 1.0))) for c in choices]
            total = sum(ws)
            if total <= 0:
                return None
            r = renpy.random.random() * total
            acc = 0.0
            for c, w in zip(choices, ws):
                acc += w
                if r < acc and w > 0:
                    return c
            return [c for c, w in zip(choices, ws) if w > 0][-1]

    def _scmk_scene_changes(enemy_type):
        adds, removes, weights = [], set(), {}
        for mod, etype, add, remove, weight in SCMK_SCENE_POOLS:
            if etype != enemy_type or not mod.enabled:
                continue
            adds += [k for k in add if k not in adds]
            removes.update(remove)
            weights.update(weight)
        return adds, removes, weights

    def _scmk_scene_choose(original, enemy, *args, **kwargs):
        adds, removes, weights = _scmk_scene_changes(getattr(enemy, "enemy_type", None))
        if not (adds or removes or weights):
            return original(enemy, *args, **kwargs)
        own = getattr(enemy, "sex_event_pool", [])
        pool = [k for k in list(own) + adds if k not in removes]
        pool = [k for i, k in enumerate(pool) if k not in pool[:i]]
        if weights and kwargs.get("rng") is None and (len(args) < 4 or args[3] is None):
            kwargs["rng"] = SCMKSceneChoice(weights)
        enemy.sex_event_pool = pool
        try:
            return original(enemy, *args, **kwargs)
        finally:
            enemy.sex_event_pool = own

    def _scmk_scene_pool(mod, enemy_type, add=(), remove=(), weight=None):
        if not mod.enabled:
            return False
        if getattr(renpy.store, SCMK_SCENE_CHOOSE, None) is None:
            mod.log("scene_pool: this game version has no {}".format(SCMK_SCENE_CHOOSE))
            mod.warn(scmk_t("w_part_missing", log=mod._log_name()))
            return False
        known = _scmk_scene_profiles()
        weight = dict(weight or {})
        wrong = [k for k in list(add) + list(remove) + list(weight) if k not in known]
        if wrong:
            mod.log("scene_pool {}: the game has no sex event {} (it has: {})".format(
                enemy_type, ", ".join(sorted(set(wrong))), ", ".join(sorted(known))))
            mod.warn(scmk_t("w_part_off", log=mod._log_name()))
        add = [k for k in add if k in known]
        remove = [k for k in remove if k in known]
        weight = {k: v for k, v in weight.items() if k in known}
        if not SCMK_SCENE_STATE["hooked"]:
            SCMK_SCENE_STATE["hooked"] = scmk.me.wrap(renpy.store, SCMK_SCENE_CHOOSE, _scmk_scene_choose)
        SCMK_SCENE_POOLS.append((mod, enemy_type, add, remove, weight))
        mod.log("scene_pool {}: add {}, remove {}, weight {}".format(enemy_type, add, remove, weight))
        return SCMK_SCENE_STATE["hooked"]

    # ---- pictures in a scene -------------------------------------------------------------------------------------
    def _scmk_scene_image_names(scene, part=None):
        # the game's image names of this scene: image_<scene>_<part> or <scene>_<part>
        out = {}
        try:
            names = [k[0] for k in renpy.display.image.images.keys() if len(k) == 1]
        except Exception:
            names = []
        for n in names:
            for prefix in ("image_{}_".format(scene), "{}_".format(scene)):
                if n.startswith(prefix):
                    out.setdefault(n[len(prefix):], n)
        return out if part is None else out.get(part)

    def _scmk_scene_files(scene):
        prefix = "{}{}/".format(SCMK_SCENE_FILES, scene)
        try:
            files = renpy.list_files()
        except Exception:
            files = []
        return [f.replace("\\", "/")[len(prefix):] for f in files
                if f.replace("\\", "/").startswith(prefix) and "/" not in f.replace("\\", "/")[len(prefix):]]

    def _scmk_scene_picture(mod, scene, part, our_path, when=None):
        if not mod.enabled:
            return False
        if "." in part:                                    # a file the scene's screens show by path
            game_path = "{}{}/{}".format(SCMK_SCENE_FILES, scene, part)
            if not renpy.loadable(game_path):
                mod.log("scene_picture {}: no file {}".format(scene, game_path))
                mod.warn(scmk_t("w_part_off", log=mod._log_name()))
                return False
            return _scmk_swap_file(mod, game_path, our_path, when)
        names = _scmk_scene_image_names(scene)
        if part in names:
            return _scmk_replace_image(mod, names[part], our_path, when)
        if names or SCMK_SCENE_STATE.get("finished"):
            mod.log("scene_picture {}: no part {!r} (it has: {})".format(scene, part, ", ".join(_scmk_scene_parts(scene))))
            mod.warn(scmk_t("w_part_off", log=mod._log_name()))
            return False
        # the game defines its images later in start-up (after the mods' init code): settled then
        SCMK_SCENE_PICS.append((mod, scene, part, our_path, when))
        mod.log("scene_picture {} {}: waiting for the game's images".format(scene, part))
        return True

    def _scmk_scene_parts(scene):
        return sorted(_scmk_scene_image_names(scene)) + sorted(_scmk_scene_files(scene))

    def _scmk_scene_pictures_finish():
        # after the game has defined its images: the parts waiting are settled, or the mod is told
        SCMK_SCENE_STATE["finished"] = True
        waiting = list(SCMK_SCENE_PICS)
        del SCMK_SCENE_PICS[:]
        for mod, scene, part, our_path, when in waiting:
            if not mod.enabled:
                continue
            name = _scmk_scene_image_names(scene, part)
            if name is None:
                mod.log("scene_picture {}: no part {!r} (it has: {})".format(scene, part, ", ".join(_scmk_scene_parts(scene))))
                mod.warn(scmk_t("w_part_off", log=mod._log_name()))
                continue
            _scmk_replace_image(mod, name, our_path, when)

    # ---- the helper object -----------------------------------------------------------------------------------
    class SCMKScene(object):
        def profiles(self):
            out = []
            for key, p in _scmk_scene_profiles().items():
                out.append({"key": key, "label": p.get("label"), "scene": _scmk_scene_folder(p.get("label")),
                            "desire": p.get("desire_key"), "limit": p.get("desire_limit")})
            return out

        def can_start(self):
            if not scmk_in_game():
                return False
            em = getattr(renpy.store, SCMK_EVENT_MANAGER, None)
            down = getattr(renpy.store, SCMK_SCENE_DOWN, None)
            return (em is not None and down is not None and getattr(em, "source", None) == down
                    and not getattr(em, "is_sex_event", False))

        def start(self, key, enemy=None):
            p = _scmk_scene_profiles().get(key)
            if p is None:
                _scmk_scene_say("scene.start: the game has no sex event {!r}".format(key))
                return False
            if not self.can_start():
                _scmk_scene_say("scene.start {}: a sex event can only start when the heroine is down and none is on".format(key))
                return False
            enemy = enemy if enemy is not None else scmk.battle.current_enemy()
            if enemy is None:
                _scmk_scene_say("scene.start {}: no enemy".format(key))
                return False
            # the game's own rules for who: an event this enemy has (its own, or one a mod's scene_pool added
            # for its type), and an enemy the game lets into sex events at all
            adds, removes, _w = _scmk_scene_changes(getattr(enemy, "enemy_type", None))
            pool = [k for k in list(getattr(enemy, "sex_event_pool", [])) + adds if k not in removes]
            if key not in pool:
                _scmk_scene_say("scene.start {}: a {} doesn't have this event (it has: {})".format(
                    key, getattr(enemy, "enemy_type", "?"), ", ".join(pool) or "none"))
                return False
            allows = getattr(renpy.store, SCMK_SCENE_ALLOWS, None)
            if allows is not None and not allows(enemy):
                _scmk_scene_say("scene.start {}: this enemy takes no part in sex events".format(key))
                return False
            em = getattr(renpy.store, SCMK_EVENT_MANAGER)
            em.request_event_scene_transition(p.get("label"), enemy, p.get("desire_key"))
            scmk.me.log("scene.start {}: asked the game for {}".format(key, p.get("label")))
            return True

        def parts(self, scene):
            return _scmk_scene_parts(scene)

    SCMK_SCENE = SCMKScene()
    SCMKKit.scene = SCMK_SCENE
    SCMKMod.scene_pool = (lambda self, enemy_type, add=(), remove=(), weight=None:
                          _scmk_scene_pool(self, enemy_type, add, remove, weight))
    SCMKMod.scene_picture = (lambda self, scene, part, our_path, when=None:
                             _scmk_scene_picture(self, scene, part, our_path, when))

init 1001 python:
    _scmk_scene_pictures_finish()
