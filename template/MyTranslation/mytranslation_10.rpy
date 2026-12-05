#=============================================================================
# mytranslation_10.rpy  (My Translation, made from the SC Mod Kit template)
#=============================================================================
# Two kinds of translation:
#
# 1. Other mods' texts: no code. A mod built on the kit reads translation/<lang>/mod_<ModId>.json. Put your
#    file at that path in this mod (example: translation/ru/mod_MyMod.json translates the MyMod template).
#
# 2. The game's own texts: this code. The game loads a whole file per language, so shipping a game file with only
#    a few keys would lose the others. Instead your fixes are applied over the loaded texts, from
#    assets/MyTranslation/<lang>.json (see ru.json), each time the game loads its texts (start, language change).
#
# Rename MyTranslation / mytranslation_ / MYTRANS to yours.

init 10 python:

    import json as _mytranslation_json

    if "scmk" not in globals():
        # without SC Mod Kit the mod does nothing, and the player gets one notice
        def _mytranslation_no_kit(*args, **kwargs):
            # after the main menu (or a running game) is up: they clear notices shown before them
            if not renpy.get_screen("main_menu") and "hero" not in renpy.store.__dict__:
                return
            if _mytranslation_no_kit in config.start_interact_callbacks:
                config.start_interact_callbacks.remove(_mytranslation_no_kit)
                renpy.notify("My Translation needs SC Mod Kit: install it and tick it in Modifications.")
        config.start_interact_callbacks.append(_mytranslation_no_kit)

    if "scmk" in globals():
        # kit=: only for kits before 0.9.20 (they can't read mod.json); keep it equal to mod.json's "SCModKit"
        MYTRANS = scmk.register("MyTranslation", version="0.1.0", kit=">=0.3")
        MYTRANS_CACHE = {}

        def mytranslation_fixes(lang):
            if lang not in MYTRANS_CACHE:
                text = MYTRANS.read_text(MYTRANS.asset(lang + ".json"))
                data = _mytranslation_json.loads(text) if text else {}
                MYTRANS_CACHE[lang] = {k: v for k, v in data.items() if not k.startswith("_")}
            return MYTRANS_CACHE[lang]

        def mytranslation_apply(tr):
            fixes = mytranslation_fixes(tr.lang)
            for key, value in fixes.items():
                setattr(tr, key, value)
            if fixes:
                MYTRANS.log("{} text(s) fixed for {}".format(len(fixes), tr.lang))

        def mytranslation_load(original, self, *args, **kwargs):
            result = original(self, *args, **kwargs)
            mytranslation_apply(self)
            return result

        @MYTRANS.init
        def mytranslation_setup():
            MYTRANS.wrap(Translate, "load", mytranslation_load)
            if "translation" in globals():
                mytranslation_apply(translation)      # the game loaded its texts before this ran
