#=============================================================================
# scmk_25_text.rpy  (SC Mod Kit)
#=============================================================================
#
# Texts in the player's language.
#
# Way 1, files (no code): the game loads every translation/<lang>/*.json it can
# find, mods included. Put your texts in
#     translation/en/mod_<YourId>.json      {"title": "My Mod", "hello": "Hello!"}
#     translation/ru/mod_<YourId>.json      {"title": "...", ...}
# and read them with MYMOD.text("title"). Missing languages fall back to English.
#
# Way 2, in code:
#     MYMOD.add_text({"en": {"title": "My Mod"}, "ru": {"title": "..."}})
#
# MYMOD.text(key, default) tries the game's translation, then the code texts
# for the current language, then English, then default (or the key itself).

## api-section: Texts
## api: MOD.text(key, default=None) -> str
## A text in the player's language: from `translation/<lang>/mod_<id>.json`, then `MOD.add_text`, then English, then `default` (or the key).
## api: MOD.add_text(by_lang)
## Adds texts in code: `MOD.add_text({"en": {"hello": "Hello"}, "ru": {"hello": "Привет"}})`.

init -900 python:

    SCMK_TEXTS = {}        # mod id -> {lang: {key: text}}

    def _scmk_lang():
        try:
            return renpy.store.persistent.translation or "en"
        except Exception:
            return "en"

    def _scmk_text(mod, key, default=None):
        try:
            v = renpy.store.translation.get_value("mod_{}.{}".format(mod.id, key))
            if v != renpy.store.NOT_FOUND_TRANSLATE:
                return v
        except Exception:
            pass
        texts = SCMK_TEXTS.get(mod.id, {})
        for lang in (_scmk_lang(), "en"):
            if key in texts.get(lang, {}):
                return texts[lang][key]
        return default if default is not None else key

    def _scmk_add_text(mod, by_lang):
        d = SCMK_TEXTS.setdefault(mod.id, {})
        for lang, items in by_lang.items():
            d.setdefault(lang, {}).update(items)

    SCMKMod.text = lambda self, key, default=None: _scmk_text(self, key, default)
    SCMKMod.add_text = lambda self, by_lang: _scmk_add_text(self, by_lang)
