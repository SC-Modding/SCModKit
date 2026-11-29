#=============================================================================
# scmk_63_speed.rpy  (SC Mod Kit)
#=============================================================================
#
# Speed, all off by default:
# - The start warning: the game shows it for 10 seconds that can't be clicked
#   away. With the switch on, the same warning shows and a click goes on.
# - Long pauses: the game's pauses that can't be clicked through (hard pauses,
#   mostly battle playback) get shorter, down to 25%. Not in gallery replays,
#   and not for scmk.pause (mods whose pictures are timed to a pause).

## api-section: Pauses
## api: scmk.pause(delay=None, hard=False, ...)
## The same as `renpy.pause`, but never made shorter by the player's "long pauses" setting on the Game page. Use it where your pictures are timed to the pause. (Pauses in gallery replays are never shortened.)

init -900 python:

    def scmk_splash_text():
        # the warning in the game's own fonts. The game's label shows it with `show text`, in Ren'Py's default font,
        # which has no Chinese: in Chinese the game's own warning is all boxes (game 0.15). FONT_TEXT_ANY is the
        # game's font group for every language, the one its other texts use.
        text = renpy.store.translation.get_value("main.nsfw_warning")
        font = getattr(renpy.store, "FONT_TEXT_ANY", None)
        return Text(text, style="centered_text", font=font) if font is not None else Text(text, style="centered_text")

    def _scmk_splash_apply():
        # the kit's copy of the start warning replaces the game's while the switch is on
        on = scmk_get("scmk_g_splash", False) and renpy.has_label(SCMK_SPLASH_LABEL)
        if on:
            config.label_overrides[SCMK_SPLASH_LABEL] = "scmk_splashscreen"
        elif config.label_overrides.get(SCMK_SPLASH_LABEL) == "scmk_splashscreen":
            del config.label_overrides[SCMK_SPLASH_LABEL]

    def _scmk_pause(original, *args, **kwargs):
        pct = scmk_get("scmk_g_pauses", 100)
        # never in a gallery replay (mods time their pictures to those pauses), nor for scmk.pause
        if pct < 100 and kwargs.get("hard") and not SCMK_PAUSE["exact"] and not getattr(renpy.store, "_in_replay", None):
            f = max(25, pct) / 100.0
            if args and isinstance(args[0], (int, float)) and args[0]:
                args = (args[0] * f,) + tuple(args[1:])
            elif isinstance(kwargs.get("delay"), (int, float)) and kwargs["delay"]:
                kwargs["delay"] = kwargs["delay"] * f
        return original(*args, **kwargs)

    SCMK_PAUSE = {"hooked": False, "exact": 0}

    def _scmk_exact_pause(*args, **kwargs):
        # renpy.pause, never made shorter by the player's "long pauses" setting
        SCMK_PAUSE["exact"] += 1
        try:
            return renpy.pause(*args, **kwargs)
        finally:
            SCMK_PAUSE["exact"] -= 1

    SCMKKit.pause = lambda self, *args, **kwargs: _scmk_exact_pause(*args, **kwargs)

    def _scmk_pause_install(*args):
        # the hook goes in only once a player shortens pauses, so at 100% Ren'Py's pause is untouched
        # (and error reports show no kit lines for it)
        if not SCMK_PAUSE["hooked"] and scmk_get("scmk_g_pauses", 100) < 100:
            SCMK_PAUSE["hooked"] = scmk.me.wrap(renpy, "pause", _scmk_pause)

init 999 python:
    _scmk_splash_apply()
    _scmk_pause_install()

# The game's start warning (label splashscreen in script.rpy), the same steps,
# with a pause a click can end instead of `with Pause(10.2)`, and the game's own
# fonts (its label's default font shows Chinese as boxes).
label scmk_splashscreen:
    if renpy.is_in_test():
        return

    call load_translation

    play music "sound/background/main_menu_splashscreen.ogg" fadein 0.5 noloop
    queue music config.main_menu_music loop

    scene black
    show expression scmk_splash_text() as text with dissolve
    $ renpy.pause(10.2)
    scene black with dissolve

    return
