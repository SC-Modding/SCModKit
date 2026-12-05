#=============================================================================
# mytweak_10.rpy  (My Tweak, made from the SC Mod Kit template)
#=============================================================================
# A gameplay tweak: settings on a page, one hook on a game method, read each time so it applies at once.
# The kit adds "Reset to defaults" to the page by itself.
# Change what it tweaks: find the method in docs/code/GAME_REFERENCE.md, your game index (tools/scmk_game_index.py) and the game's code, hook it the same way:
# call original first (or last), change the result, return it. Rename MyTweak / mytweak_ / MYTWEAK to yours.

init 10 python:

    if "scmk" not in globals():
        # without SC Mod Kit the mod does nothing, and the player gets one notice
        def _mytweak_no_kit(*args, **kwargs):
            # after the main menu (or a running game) is up: they clear notices shown before them
            if not renpy.get_screen("main_menu") and "hero" not in renpy.store.__dict__:
                return
            if _mytweak_no_kit in config.start_interact_callbacks:
                config.start_interact_callbacks.remove(_mytweak_no_kit)
                renpy.notify("My Tweak needs SC Mod Kit: install it and tick it in Modifications.")
        config.start_interact_callbacks.append(_mytweak_no_kit)

    if "scmk" in globals():
        # kit=: only for kits before 0.9.20 (they can't read mod.json); keep it equal to mod.json's "SCModKit"
        MYTWEAK = scmk.register("MyTweak", version="0.1.0", kit=">=0.3")

        def mytweak_apply_status(original, self, status):
            had_it = self.get_status(status.key) is not None      # the game returns the one she has: change new ones only
            applied = original(self, status)
            percent = MYTWEAK.get("mytweak_duration")
            if MYTWEAK.get("mytweak_on") and self is hero and not had_it and percent != 100 and not applied.is_infinite:
                applied.duration = max(1, int(round(applied.duration * percent / 100.0)))
            return applied

        @MYTWEAK.init
        def mytweak_setup():
            page = MYTWEAK.settings("My Tweak")
            page.toggle("mytweak_on", "Change status length", default=True, at_once=True)
            page.slider("mytweak_duration", "Status length on the heroine", 50, 200, step=10, default=100,
                        fmt="{}%", show_if="mytweak_on", at_once=True)
            page.note("100% is the game's own length.")
            MYTWEAK.wrap(Hero, "apply_status", mytweak_apply_status)
