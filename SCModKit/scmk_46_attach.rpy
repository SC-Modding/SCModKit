#=============================================================================
# scmk_46_attach.rpy  (SC Mod Kit)
#=============================================================================
#
# Show your own screen on top of one of the game's screens, while that one is
# showing. The game's screens have no place for mod buttons, so this is how a
# mod adds one without replacing the game's screen:
#
#   screen mymod_button():
#       textbutton "My button" pos (100, 100) action Function(mymod_action)
#
#   MYMOD.attach_screen("load", "mymod_button")
#   MYMOD.attach_screen("map_screen", "mymod_hud", when=lambda: MYMOD.get("mymod_hud_on"))
#
# Your screen is hidden while the kit's own windows are open, when `when`
# says no, and when your mod is switched off. If `when` raises, that one
# attachment is turned off and logged.
#
# Replacing a game screen with your own (only when adding to it isn't enough):
#
#   MYMOD.replace_screen("preferences", "mymod_preferences")
#
# Everywhere the game shows or uses "preferences", yours is used. Only one mod
# can replace a screen: the first in load order wins, the others get a notice
# and the game's screen stays theirs to attach to. If your mod is off or your
# screen is missing, the game's own screen stays.

## api-section: Screens
## api: MOD.attach_screen(game_screen, screen, when=None)
## Shows your `screen` while the game's `game_screen` is showing (and `when()` is True), hidden while the kit's windows are open. The way to add a button to a game screen without replacing it.
## api: MOD.replace_screen(name, mine) -> bool
## Uses your screen `mine` everywhere the game shows or uses `name`. One mod per screen: the first in load order wins, the others get a notice. Prefer `attach_screen` when adding is enough.

init -900 python:

    class SCMKAttach(object):
        def __init__(self, mod, game_screen, screen, when):
            self.mod = mod
            self.game_screen = game_screen
            self.screen = screen
            self.when = when
            self.active = True

    SCMK_ATTACH = []                                       # SCMKAttach, in the order they were added
    SCMK_KIT_WINDOWS = ["scmk_window", "scmk_crash", "scmk_bug_form", "scmk_notices"]   # the kit's own windows: attached screens hide while they are open
    SCMK_ATTACH_STATE = {"t": 0.0}

    def _scmk_attach(mod, game_screen, screen, when=None):
        a = SCMKAttach(mod, game_screen, screen, when)
        SCMK_ATTACH.append(a)
        mod.log("attached screen {} to {}".format(screen, game_screen))
        return a

    def _scmk_kit_window_open():
        return any(renpy.get_screen(s) for s in SCMK_KIT_WINDOWS)

    def _scmk_attach_watch(*args, **kwargs):
        if not SCMK_ATTACH:
            return
        changed = False
        kit_open = _scmk_kit_window_open()
        for a in SCMK_ATTACH:
            want = False
            if a.active and a.mod.enabled and not kit_open and renpy.get_screen(a.game_screen):
                want = True
                if a.when is not None:
                    try:
                        want = bool(a.when())
                    except Exception as e:
                        a.active = False
                        want = False
                        a.mod.log("ERROR in the condition of attached screen {}: {}".format(a.screen, e))
                        a.mod.log(_scmk_traceback.format_exc())
                        a.mod.warn(scmk_t("w_part_off", log=a.mod._log_name()))
            if want and not renpy.has_screen(a.screen):
                a.active = False
                want = False
                a.mod.log("attach_screen: there is no screen {!r}".format(a.screen))
                a.mod.warn(scmk_t("w_part_missing", log=a.mod._log_name()))
            have = bool(renpy.get_screen(a.screen))
            if want and not have:
                renpy.show_screen(a.screen)
                changed = True
            elif have and not want:
                renpy.hide_screen(a.screen)
                changed = True
        if changed:
            renpy.restart_interaction()

    def _scmk_attach_tick(*args, **kwargs):
        now = _scmk_time.time()
        if now - SCMK_ATTACH_STATE["t"] >= 0.25:
            SCMK_ATTACH_STATE["t"] = now
            _scmk_attach_watch()

    SCMKMod.attach_screen = lambda self, game_screen, screen, when=None: _scmk_attach(self, game_screen, screen, when)
    config.start_interact_callbacks.append(_scmk_attach_watch)
    config.periodic_callbacks.append(_scmk_attach_tick)

    # ---- replacing a screen ----------------------------------------------------
    SCMK_REPLACED = {}           # game screen name -> (mod, our screen name)

    def _scmk_replace_screen(mod, name, mine):
        if name in SCMK_REPLACED and SCMK_REPLACED[name][0] is not mod:
            other = SCMK_REPLACED[name][0]
            mod.log("replace_screen: {} is already replaced by {}, yours is not used".format(name, other.id))
            mod.warn(scmk_t("w_screen_taken", other=other.name))
            return False
        SCMK_REPLACED[name] = (mod, mine)
        mod.log("will replace screen {} with {}".format(name, mine))
        if SCMK_REPLACED_STATE["ready"]:
            _scmk_replace_apply()           # after start: at once
        return True

    SCMK_REPLACED_STATE = {"ready": False, "done": {}}     # done: game screen name -> {variant: the game's screen}

    def _scmk_replace_apply():
        if not SCMK_REPLACED:
            return
        sm = renpy.display.screen
        for name, (mod, mine) in SCMK_REPLACED.items():
            if not mod.enabled or name in SCMK_REPLACED_STATE["done"]:
                continue
            theirs = [v for (n, v) in list(sm.screens) if n == mine]
            if not theirs:
                mod.log("replace_screen: there is no screen {!r}, the game's {} stays".format(mine, name))
                mod.warn(scmk_t("w_part_missing", log=mod._log_name()))
                continue
            orig = {}
            for variant in theirs:
                orig[variant] = sm.screens.get((name, variant))
                scr = sm.screens[(mine, variant)]
                sm.screens[(name, variant)] = scr
                sm.screens_by_name[name][variant] = scr
            SCMK_REPLACED_STATE["done"][name] = orig
            mod.log("replaced screen {} with {}".format(name, mine))

    def _scmk_replace_undo(mod):
        # a mod switched off: the game's own screens come back
        sm = renpy.display.screen
        for name, (m, mine) in list(SCMK_REPLACED.items()):
            if m is not mod:
                continue
            for variant, scr in SCMK_REPLACED_STATE["done"].pop(name, {}).items():
                if scr is not None:
                    sm.screens[(name, variant)] = scr
                    sm.screens_by_name[name][variant] = scr
            del SCMK_REPLACED[name]
            mod.log("the game's screen {} is back".format(name))

    SCMK_UNDO.append(_scmk_replace_undo)
    SCMKMod.replace_screen = lambda self, name, mine: _scmk_replace_screen(self, name, mine)

init 1000 python:
    SCMK_REPLACED_STATE["ready"] = True
    _scmk_replace_apply()
