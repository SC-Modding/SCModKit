#=============================================================================
# scmk_45_modmenu.rpy  (SC Mod Kit)
#=============================================================================
#
# An "Options" button in the game's Modifications menu. It shows while a mod
# built on the kit is picked in the list (and that mod has a settings page,
# or it is the kit itself) and opens the kit window on that mod's tab.
# The menu (screen "modifications") has no place for mod buttons, so a small
# screen is drawn over it: at the bottom right of the mod list, next to the
# "Enabled: N of M" line, under the picked mod. Nothing else is there: the
# details on the right scroll (a button over them would cover the mod's name
# and text), and SCModStore puts its load order arrows at their top right
# and its restart button at the bottom left.
#
# Descriptions in the player's language: the menu shows a mod's README. With the kit on, a player who plays in
# Russian sees README.ru.txt (or .md) when the mod has one, in Chinese README.zh-Hans.txt, and so on; otherwise the
# usual README. This works for every mod in the list, built on the kit or not. The kit window's tab uses the same file.

## api-section: Mod descriptions
## api: scmk_readme_pick(names, lang)
## The description file of a mod for a language, from the file names in its folder: `README.<lang>.txt` or `.md`
## first (`README.zh.txt` also serves `zh-Hans`), then the game's usual pick (README first) among the files without a
## language, then `README.en.txt`. None if the folder has no .txt or .md file.

init -900 python:

    import re as _scmk_re

    def _scmk_readme_lang(name):
        # "ru" for README.ru.txt, "zh-hans" for readme_zh-Hans.md; None for a file without a language
        m = _scmk_re.match(r"(?i)^readme[._-]([a-z]{2}(?:[-_][a-z]+)?)\.(?:txt|md)$", name)
        return m.group(1).lower().replace("_", "-") if m else None

    def scmk_readme_pick(names, lang):
        docs = sorted(n for n in names if n.lower().endswith((".txt", ".md")))
        lang = (lang or "en").lower()
        want = [lang] + (["zh"] if lang.startswith("zh-") else [])
        for w in want:
            for n in docs:
                if _scmk_readme_lang(n) == w:
                    return n
        plain = [n for n in docs if _scmk_readme_lang(n) is None]
        plain.sort(key=lambda n: (_scmk_os.path.splitext(n)[0].lower() != "readme", n.casefold(), n))
        if plain:
            return plain[0]
        for n in docs:
            if _scmk_readme_lang(n) == "en":
                return n
        return docs[0] if docs else None

    def scmk_readme_text(folder, lang=None):
        # the text of a mod's description file for the player's language ("" if none)
        try:
            names = [n for n in _scmk_os.listdir(str(folder)) if _scmk_os.path.isfile(_scmk_os.path.join(str(folder), n))]
        except OSError:
            return ""
        first = scmk_readme_pick(names, lang or _scmk_lang())
        for n in [first] + [x for x in sorted(names) if x != first]:
            if not n or not n.lower().endswith((".txt", ".md")):
                continue
            if n != first and _scmk_readme_lang(n) is not None:
                continue                    # another language's file is never the fallback
            try:
                with open(_scmk_os.path.join(str(folder), n), encoding="utf-8-sig", errors="replace") as f:
                    text = f.read().strip()
            except OSError:
                continue
            if text:
                return text
        return ""

    def _scmk_mod_description(original, folder):
        # the game's Modifications menu: the description in the player's language when the mod has one
        try:
            names = _scmk_os.listdir(str(folder))
            pick = scmk_readme_pick(names, _scmk_lang())
            if pick and _scmk_readme_lang(pick) is not None:
                text = scmk_readme_text(folder)
                if text:
                    return text
        except Exception:
            pass
        return original(folder)

    # the game's mods screen and the button's place in it: SCMK_MODMENU, SCMK_BTN_POS (scmk_10_gamemap.rpy)
    SCMK_MODMENU_STATE = {"last": None, "tab": None}

    def scmk_btn_pos():
        return SCMK_BTN_POS

    def scmk_btn_size():
        return SCMK_BTN_SIZE

    def scmk_btn_background(hover=False):
        return scmk_art("button_secondary", scmk_btn_size(), hover)

    def _scmk_modmenu_pick():
        try:
            return renpy.get_screen_variable("str_preview", screen=SCMK_MODMENU)
        except Exception:
            pass
        try:
            return renpy.get_screen(SCMK_MODMENU).scope.get("str_preview")
        except Exception:
            return None

    def _scmk_tab_for_folder(folder):
        # the window tab for the mod in that folder, None if it has none
        for m in scmk.mods.values():
            if m.folder and folder and m.folder == folder:
                if m is scmk.me:
                    return m.id if m.page is not None else "_mods"
                return m.id if m.page is not None else None
        return None

    def _scmk_modmenu_watch(*args, **kwargs):
        # every interaction: show or hide the button
        try:
            open_ = bool(renpy.get_screen(SCMK_MODMENU))
            tab = None
            if open_ and not renpy.get_screen("scmk_window"):
                tab = _scmk_tab_for_folder(_scmk_modmenu_pick())
            SCMK_MODMENU_STATE["tab"] = tab
            have = bool(renpy.get_screen("scmk_modmenu_button"))
            if tab and not have:
                renpy.show_screen("scmk_modmenu_button")
                renpy.restart_interaction()
            elif have and not tab:
                renpy.hide_screen("scmk_modmenu_button")
                renpy.restart_interaction()
            state = (open_, tab)
            if state != SCMK_MODMENU_STATE["last"]:
                SCMK_MODMENU_STATE["last"] = state
                scmk.log("modmenu: open={} tab={}".format(open_, tab))
        except Exception as e:
            scmk.log("modmenu: watch failed: {}".format(e))

    # at each interaction and restart, and 4 times a second (the list's pick can change without a new interaction)
    _scmk_interact_add(_scmk_modmenu_watch, restarts=True)
    _scmk_tick_add(_scmk_modmenu_watch)

screen scmk_modmenu_button():
    style_prefix "scmk"
    zorder 3000
    button:
        pos scmk_btn_pos()
        xysize scmk_btn_size()
        padding (0, 0)
        background scmk_btn_background()
        hover_background scmk_btn_background(True)
        action Function(scmk_open, SCMK_MODMENU_STATE["tab"])
        text scmk_t("options"):
            style scmk_btn_style()
            size 28
            align (0.5, 0.5)

init 1000 python:
    # late, so the kit sits on top of anything another mod (SCModStore) set on the game's mod list
    try:
        if renpy.store.mod_support is not None:
            scmk.me.wrap(renpy.store.mod_support, "description", _scmk_mod_description)
    except Exception as _e:
        scmk.log("mod descriptions in the player's language: not set up ({})".format(_e))
