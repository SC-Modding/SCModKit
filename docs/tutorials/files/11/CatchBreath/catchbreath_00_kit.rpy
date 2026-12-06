#=============================================================================
# catchbreath_00_kit.rpy  (Catch Breath, made by SC Mod Kit's scmk_convert.py)
#=============================================================================
# Registers the mod with SC Mod Kit and makes its options page (Modifications > Catch Breath > Options).
# Without the kit the mod still loads, without its hooks and settings, and the player gets one notice.

init -899 python:
    CATCHBREATH_KIT = "scmk" in globals()
    CATCHBREATH = scmk.register("CatchBreath", version="1.0.0", name="Catch Breath", author="you", game=">=0.15", kit=">=0.9.20") if CATCHBREATH_KIT else None

    def catchbreath_setting(key, default):
        # the player's value from the options page, or the mod's own default without the kit
        return CATCHBREATH.get("catchbreath_" + key, default) if CATCHBREATH_KIT else default

    def catchbreath_t(key, default):
        # a text in the player's language (translation/<lang>/mod_CatchBreath.json), or the English one
        return CATCHBREATH.text(key, default) if CATCHBREATH_KIT else default

    def catchbreath_apply(name):
        # a setting that applies at once: a change goes straight into the mod's own variable
        def apply(value):
            globals()[name] = value
        return apply

    if CATCHBREATH_KIT:
        @CATCHBREATH.init
        def catchbreath_options():
            page = CATCHBREATH.settings("Catch Breath")
            page.slider("catchbreath_catchbreath_stamina", "Stamina", 0, 400, step=1, default=100, at_once=True, on_change=catchbreath_apply("CATCHBREATH_STAMINA"), tip="stamina she gets back")
            page.toggle("catchbreath_catchbreath_notice", "Notice", default=True, at_once=True, on_change=catchbreath_apply("CATCHBREATH_NOTICE"), tip="say so on screen")
            page.toggle("catchbreath_on", "On", default=True, at_once=True)

    # without the kit: one notice once the main menu (or a game) is up
    _CATCHBREATH_NOTICE = {"shown": False}

    def _catchbreath_no_kit_notice(*args, **kwargs):
        if not renpy.get_screen("main_menu") and "hero" not in renpy.store.__dict__:
            return
        if not _CATCHBREATH_NOTICE["shown"]:
            _CATCHBREATH_NOTICE["shown"] = True
            renpy.notify("Catch Breath needs SC Mod Kit: install it and tick it in Modifications.")

    if not CATCHBREATH_KIT:
        config.start_interact_callbacks.append(_catchbreath_no_kit_notice)
