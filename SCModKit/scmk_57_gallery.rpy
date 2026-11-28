#=============================================================================
# scmk_57_gallery.rpy  (SC Mod Kit)
#=============================================================================
#
# The game's gallery (its replays), and the game's own texts from code.
#
#   scmk.game.in_replay()          a gallery replay is running
#   scmk.game.replay_id()          which entry is replaying, or None
#   scmk.game.replay_hero          the heroine of the replay, or None
#
#   MYMOD.gallery_redirect("some_entry", "mymod_my_label")    the entry plays my label
#   MYMOD.gallery_redirect("some_entry", None)                back to the game's
#   MYMOD.gallery_entry({"id": "mymod_scene", "label": "mymod_scene", ...},
#                       texts={"en": {"title": "My scene", "hint": "..."}})
#
#   MYMOD.game_texts({"en": {"ui.some.key": "New text"}})     the game's texts, per language
#
# The game's gallery screen reads its list when it opens: a change shows the
# next time the gallery is opened (an entry added or removed: after a restart).

## api-section: Gallery and the game's texts
## api: scmk.game.in_replay() -> bool
## A gallery replay is running.
## api: scmk.game.replay_id() -> str or None
## The id of the gallery entry that is replaying, or None.
## api: scmk.game.replay_hero
## The heroine during a replay, or None. (`scmk.game.hero` is None in replays.)
## api: MOD.gallery_redirect(entry_id, label) -> bool
## Makes the game's gallery entry `entry_id` play your `label` instead of the game's replay. `label=None` gives the entry its own label back. When two mods redirect the same entry, the first keeps it. Returns False if the entry or label doesn't exist.
## api: MOD.gallery_entry(entry, show=True, unlock=True, texts=None) -> bool
## Adds your own entry to the game's gallery (`show=False` takes it out again). `entry` is a dict like the game's: `id` (start it with your mod id), `label`, `preview` (a picture), and the game's other keys if you need them.
## - `unlock`: the entry can be played without being seen in the story first.
## - `texts`: `{"en": {"title": "...", "hint": "..."}, "ru": {...}}`. Missing languages show English.
## api: MOD.game_texts(by_lang) -> None
## Changes the game's own texts (the keys in its `translation` files), per language: `MOD.game_texts({"en": {"ui.some.key": "New text"}})`. The same as `"texts"` in `scmk.json`.

init -900 python:

    SCMK_GALLERY = {"redirects": {}, "entries": {}}     # entry id -> (mod, game's label) / entry id -> (mod, dict)

    def _scmk_gallery_list():
        return getattr(renpy.store, "REPLAY_MENU_DATA", None)

    def _scmk_gallery_find(entry_id):
        for e in _scmk_gallery_list() or ():
            if e.get("id") == entry_id:
                return e
        return None

    def _scmk_gallery_redirect(mod, entry_id, label):
        if not mod.enabled:
            return False
        e = _scmk_gallery_find(entry_id)
        if e is None:
            mod.log("gallery: there is no entry {!r} in this game".format(entry_id))
            return False
        held = SCMK_GALLERY["redirects"].get(entry_id)
        if held is not None and held[0] is not mod:
            mod.log("gallery: {} already plays {}'s label, this one is skipped".format(entry_id, held[0].id))
            mod.warn(scmk_t("w_image_taken", other=held[0].name), notify=False)
            return False
        if label is None:
            if held is not None:
                e["label"] = held[1]
                del SCMK_GALLERY["redirects"][entry_id]
                mod.log("gallery: {} plays the game's replay again".format(entry_id))
            return True
        if not scmk.has_label(label):
            mod.log("gallery: there is no label {!r}".format(label))
            mod.warn(scmk_t("w_part_missing", log=mod._log_name()))
            return False
        if held is None:
            SCMK_GALLERY["redirects"][entry_id] = (mod, e.get("label"))
        e["label"] = label
        return True

    def _scmk_gallery_entry(mod, entry, show=True, unlock=True, texts=None):
        if not mod.enabled and show:
            return False
        lst = _scmk_gallery_list()
        if lst is None:
            mod.log("gallery: this game version has no gallery list")
            return False
        entry = dict(entry)
        eid = entry.get("id")
        if not eid:
            mod.log("gallery: an entry needs an id")
            return False
        held = SCMK_GALLERY["entries"].get(eid)
        if held is not None and held[0] is not mod:
            mod.log("gallery: {} is already {}'s entry, this one is skipped".format(eid, held[0].id))
            return False
        here = [e for e in lst if e.get("id") == eid]
        if not show:
            for e in here:
                lst.remove(e)
            SCMK_GALLERY["entries"].pop(eid, None)
            return True
        if texts:
            entry.setdefault("title_key", "ui.gallery.{}_title".format(eid))
            entry.setdefault("tooltip_key", "ui.gallery.{}_hint".format(eid))
            names = {"title": entry["title_key"], "hint": entry["tooltip_key"]}
            by_lang = {lang: {names[k]: v for k, v in t.items() if k in names} for lang, t in texts.items()}
            Translate = getattr(renpy.store, "Translate", None)
            if Translate is not None:
                for k, v in by_lang.get("en", {}).items():
                    setattr(Translate, k, v)        # every language, until a translation is given
            _scmk_game_texts(mod, {l: t for l, t in by_lang.items() if l != "en"})
        if here:
            here[0].clear()
            here[0].update(entry)
        else:
            lst.append(entry)
        SCMK_GALLERY["entries"][eid] = (mod, entry)
        if unlock:
            try:
                setattr(renpy.store.persistent, eid, True)
            except Exception:
                pass
        return True

    def _scmk_game_texts(mod, by_lang):
        # like "texts" in scmk.json: applied each time the game loads its texts, and now if it already did
        if not by_lang:
            return
        SCMK_DATA["texts"].append((mod, by_lang))
        Translate = getattr(renpy.store, "Translate", None)
        if SCMK_GAME_TEXTS["ready"] and Translate is not None and not SCMK_DATA["hooked_texts"]:
            SCMK_DATA["hooked_texts"] = scmk.me.wrap(Translate, "load", _scmk_data_text_hook)
        if SCMK_GAME_TEXTS["ready"] and "translation" in renpy.store.__dict__:
            try:
                _scmk_data_apply_texts(renpy.store.translation)
            except Exception as e:
                mod.log("game texts not applied: {}".format(e))

    SCMK_GAME_TEXTS = {"ready": False}

    def _scmk_gallery_undo(mod):
        for eid, (m, label) in list(SCMK_GALLERY["redirects"].items()):
            if m is mod:
                e = _scmk_gallery_find(eid)
                if e is not None:
                    e["label"] = label
                del SCMK_GALLERY["redirects"][eid]
        for eid, (m, entry) in list(SCMK_GALLERY["entries"].items()):
            if m is mod:
                lst = _scmk_gallery_list() or []
                for e in [e for e in lst if e.get("id") == eid]:
                    lst.remove(e)
                del SCMK_GALLERY["entries"][eid]
        SCMK_DATA["texts"][:] = [t for t in SCMK_DATA["texts"] if t[0] is not mod]

    SCMK_UNDO.append(_scmk_gallery_undo)

    def _scmk_in_replay():
        return bool(getattr(renpy.store, "_in_replay", None))

    SCMKGame.in_replay = lambda self: _scmk_in_replay()
    SCMKGame.replay_id = lambda self: getattr(renpy.store, "str_gallery_scene", None) if _scmk_in_replay() else None
    SCMKGame.replay_hero = property(lambda self: getattr(renpy.store, "hero", None) if _scmk_in_replay() else None)

    SCMKMod.gallery_redirect = lambda self, entry_id, label: _scmk_gallery_redirect(self, entry_id, label)
    SCMKMod.gallery_entry = lambda self, entry, show=True, unlock=True, texts=None: _scmk_gallery_entry(self, entry, show, unlock, texts)
    SCMKMod.game_texts = lambda self, by_lang: _scmk_game_texts(self, by_lang)

init 1000 python:
    # after the data mods hooked the game's texts (scmk_70, init 999): from now on texts from code apply at once
    SCMK_GAME_TEXTS["ready"] = True
    if SCMK_DATA["texts"] and not SCMK_DATA["hooked_texts"] and getattr(renpy.store, "Translate", None) is not None:
        SCMK_DATA["hooked_texts"] = scmk.me.wrap(renpy.store.Translate, "load", _scmk_data_text_hook)
