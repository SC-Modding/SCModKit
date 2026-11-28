# My Mod needs SC Mod Kit. Without it the mod does nothing and the player gets one notice.
# Keep this file as it is (only rename MyMod / MYMOD to your own names).

init -899 python:
    MYMOD_KIT = "scmk" in globals()
    _MYMOD_NOTICE = {"shown": False}

    def _mymod_no_kit_notice(*args, **kwargs):
        # after the main menu (or a running game) is up: they clear notices shown before them
        if not renpy.get_screen("main_menu") and "hero" not in renpy.store.__dict__:
            return
        if not _MYMOD_NOTICE["shown"]:
            _MYMOD_NOTICE["shown"] = True
            renpy.notify("My Mod needs SC Mod Kit: install it and tick it in Modifications.")

    if not MYMOD_KIT:
        config.start_interact_callbacks.append(_mymod_no_kit_notice)
