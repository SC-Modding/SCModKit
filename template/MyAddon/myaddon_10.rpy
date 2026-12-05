#=============================================================================
# myaddon_10.rpy  (My Add-on, made from the SC Mod Kit template)
#=============================================================================
# An add-on for another mod. The pattern:
# - "needs" in mod.json ({"RaiseArms": ">=1.0"}, by its id) warns the player when the other mod is missing or too old;
# - scmk.has_mod(...) keeps the add-on doing nothing without it;
# - read and change the other mod's names only after checking they exist (getattr with a default), since the
#   other mod can change them in any version.
# Here: Raise Arms (free to build on, see its README). Its skills read RAISE_ARMS_SOFT_GAIN and
# RAISE_ARMS_HARD_GAIN each time, so changing them applies at once. Ask before building on someone's mod if its
# README doesn't say you may, and credit it.
# Rename MyAddon / myaddon_ / MYADDON to yours. Use init 20 or later, so the other mod (init 10) ran first.

init 20 python:

    if "scmk" not in globals():
        # without SC Mod Kit the mod does nothing, and the player gets one notice
        def _myaddon_no_kit(*args, **kwargs):
            # after the main menu (or a running game) is up: they clear notices shown before them
            if not renpy.get_screen("main_menu") and "hero" not in renpy.store.__dict__:
                return
            if _myaddon_no_kit in config.start_interact_callbacks:
                config.start_interact_callbacks.remove(_myaddon_no_kit)
                renpy.notify("My Add-on needs SC Mod Kit: install it and tick it in Modifications.")
        config.start_interact_callbacks.append(_myaddon_no_kit)

    if "scmk" in globals():
        # kit=: only for kits before 0.9.20 (they can't read mod.json); keep it equal to mod.json's "SCModKit"
        MYADDON = scmk.register("MyAddon", version="0.1.0", kit=">=0.3")

        def myaddon_apply(value=None):
            if "RAISE_ARMS_SOFT_GAIN" in globals():
                store.RAISE_ARMS_SOFT_GAIN = MYADDON.get("myaddon_soft")
                store.RAISE_ARMS_HARD_GAIN = MYADDON.get("myaddon_hard")

        @MYADDON.init
        def myaddon_setup():
            if not scmk.has_mod("Raise Arms"):
                MYADDON.log("Raise Arms is not enabled, nothing to do")
                return
            if "RAISE_ARMS_SOFT_GAIN" not in globals():
                MYADDON.warn("this Raise Arms version is not supported")
                return
            page = MYADDON.settings("My Add-on")
            page.slider("myaddon_soft", "Raise Arms: enemy arousal", 0, 60, step=5,
                        default=getattr(store, "RAISE_ARMS_SOFT_GAIN", 15), at_once=True, on_change=myaddon_apply)
            page.slider("myaddon_hard", "Present Self: enemy arousal", 0, 90, step=5,
                        default=getattr(store, "RAISE_ARMS_HARD_GAIN", 30), at_once=True, on_change=myaddon_apply)
            myaddon_apply()
