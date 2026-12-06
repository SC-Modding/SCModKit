#=============================================================================
# catchbreath.rpy  (Catch Breath, the mod of SC Mod Kit's tutorial 11)
#=============================================================================
# After an orgasm in battle the heroine catches her breath: she gets some stamina back.
# Written the way mods were written before SC Mod Kit, on purpose: tutorial 11 moves it onto the kit.
# F9 opens its little window, with its one switch.

default persistent.catchbreath_on = True

init 10 python:
    CATCHBREATH_STAMINA = catchbreath_setting("catchbreath_stamina", 100)      # stamina she gets back
    CATCHBREATH_NOTICE = catchbreath_setting("catchbreath_notice", True)      # say so on screen

    # the kit keeps the original Hero.apply_status (scmk_convert)

    def _catchbreath_apply(original, self, status):
        result = original(self, status)
        if persistent.catchbreath_on and self is hero and getattr(status, "key", None) == orgasm_status.key:
            self.stamina += CATCHBREATH_STAMINA
            persistent.catchbreath_times = (persistent.catchbreath_times or 0) + 1
            if CATCHBREATH_NOTICE:
                renpy.notify(catchbreath_t("she_catches_her_breath", "She catches her breath"))
        return result

    if CATCHBREATH_KIT: CATCHBREATH.wrap(Hero, "apply_status", _catchbreath_apply)

    def catchbreath_window():
        renpy.show_screen("catchbreath_prefs")

    if not CATCHBREATH_KIT: config.keymap["catchbreath_open_window"] = ["K_F9"]
    CATCHBREATH.key("catchbreath_open_window", "K_F9", lambda: renpy.run(Function(catchbreath_window)), label="Open window") if CATCHBREATH_KIT else config.underlay.append(renpy.Keymap(catchbreath_open_window=Function(catchbreath_window)))

screen catchbreath_prefs():
    modal True
    zorder 200
    frame:
        align (0.5, 0.5)
        padding (30, 20)
        vbox:
            spacing 12
            text catchbreath_t("catch_breath", "Catch Breath")
            textbutton catchbreath_t("catch_breath_after_an", "Catch breath after an orgasm") action ToggleField(persistent, "catchbreath_on")
            text "Caught her breath [persistent.catchbreath_times] times"
            textbutton catchbreath_t("close", "Close") action Hide("catchbreath_prefs")
