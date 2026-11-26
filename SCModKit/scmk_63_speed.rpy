#=============================================================================
# scmk_63_speed.rpy  (SC Mod Kit)
#=============================================================================
#
# Speed, all off by default:
# - The start warning: the game shows it for 10 seconds that can't be clicked
#   away. With the switch on, the same warning shows and a click goes on.
# - Long pauses: the game's pauses that can't be clicked through (hard pauses,
#   mostly battle playback) get shorter, down to 25%.

init -900 python:

    def _scmk_splash_apply():
        # the kit's copy of the start warning replaces the game's while the switch is on
        on = scmk_get("scmk_g_splash", False) and renpy.has_label("splashscreen")
        if on:
            config.label_overrides["splashscreen"] = "scmk_splashscreen"
        elif config.label_overrides.get("splashscreen") == "scmk_splashscreen":
            del config.label_overrides["splashscreen"]

    def _scmk_pause(original, *args, **kwargs):
        pct = scmk_get("scmk_g_pauses", 100)
        if pct < 100 and kwargs.get("hard"):
            f = max(25, pct) / 100.0
            if args and isinstance(args[0], (int, float)) and args[0]:
                args = (args[0] * f,) + tuple(args[1:])
            elif isinstance(kwargs.get("delay"), (int, float)) and kwargs["delay"]:
                kwargs["delay"] = kwargs["delay"] * f
        return original(*args, **kwargs)

    SCMK_PAUSE = {"hooked": False}

    def _scmk_pause_install(*args):
        # the hook goes in only once a player shortens pauses, so at 100% Ren'Py's pause is untouched
        # (and error reports show no kit lines for it)
        if not SCMK_PAUSE["hooked"] and scmk_get("scmk_g_pauses", 100) < 100:
            SCMK_PAUSE["hooked"] = scmk.me.wrap(renpy, "pause", _scmk_pause)

init 999 python:
    _scmk_splash_apply()
    _scmk_pause_install()

# The game's start warning (label splashscreen in script.rpy), the same steps,
# with a pause a click can end instead of `with Pause(10.2)`.
label scmk_splashscreen:
    if renpy.is_in_test():
        return

    call load_translation

    play music "sound/background/main_menu_splashscreen.ogg" fadein 0.5 noloop
    queue music config.main_menu_music loop

    scene black
    show text "[translation.get_value('main.nsfw_warning')]" with dissolve
    $ renpy.pause(10.2)
    scene black with dissolve

    return
