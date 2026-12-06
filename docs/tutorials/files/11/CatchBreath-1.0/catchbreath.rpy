#=============================================================================
# catchbreath.rpy  (Catch Breath, the mod of SC Mod Kit's tutorial 11)
#=============================================================================
# After an orgasm in battle the heroine catches her breath: she gets some stamina back.
# Written the way mods were written before SC Mod Kit, on purpose: tutorial 11 moves it onto the kit.
# F9 opens its little window, with its one switch.

default persistent.catchbreath_on = True

init 10 python:
    CATCHBREATH_STAMINA = 100      # stamina she gets back
    CATCHBREATH_NOTICE = True      # say so on screen

    _catchbreath_keep = Hero.apply_status

    def _catchbreath_apply(self, status):
        result = _catchbreath_keep(self, status)
        if persistent.catchbreath_on and self is hero and getattr(status, "key", None) == orgasm_status.key:
            self.stamina += CATCHBREATH_STAMINA
            persistent.catchbreath_times = (persistent.catchbreath_times or 0) + 1
            if CATCHBREATH_NOTICE:
                renpy.notify("She catches her breath")
        return result

    Hero.apply_status = _catchbreath_apply

    def catchbreath_window():
        renpy.show_screen("catchbreath_prefs")

    config.keymap["catchbreath_open_window"] = ["K_F9"]
    config.underlay.append(renpy.Keymap(catchbreath_open_window=Function(catchbreath_window)))

screen catchbreath_prefs():
    modal True
    zorder 200
    frame:
        align (0.5, 0.5)
        padding (30, 20)
        vbox:
            spacing 12
            text "Catch Breath"
            textbutton "Catch breath after an orgasm" action ToggleField(persistent, "catchbreath_on")
            text "Caught her breath [persistent.catchbreath_times] times"
            textbutton "Close" action Hide("catchbreath_prefs")
