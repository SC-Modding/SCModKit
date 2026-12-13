#=============================================================================
# scmk_71_live.rpy  (SC Mod Kit)
#=============================================================================
#
# SC Mod Studio's live link (1.1): while a game started by the Studio's Try it runs, a file the modder saves in the
# linked mod's folder shows in that game. All through files in <game>\scmk_live\, never a port:
#   link.json    the Studio writes it just before Try it starts the game: {"token", "mod", "written", "studio_pid"}
#   state.json   the kit writes it every second while linked: {"token", "time", "mod", "where", "seq"}
#   push-<n>.json  the Studio's note of the files it copied into the game's copy of the mod
#   done-<n>.json  the kit's answer: what it did with each file
#
# Players never listen: without a fresh link.json (written within SCMK_LIVE_FRESH seconds of the game's start, or
# the token this game already listened to before a reload of its scripts), nothing here runs: no check, no file.
#
# A changed file is applied by kind: a file a loaded rig scene of the linked mod reads (or in its folder) reloads that
# scene in place; another picture is dropped from Ren'Py's image cache; anything else needs Ren'Py's reload of the
# scripts (renpy.reload_script: save, restart, load), which waits while a gallery replay is open (Ren'Py refuses it
# there). The answers held through a reload are kept in renpy.session and written after it.

init -950 python:
    # A reload of the scripts made safe (1.1's spike, work\SCModKit\1.1\spike_reload\RESULT.md), at every boot before
    # the kit's hooks and the game's init: harmless on a first boot, needed after a reload (the live link's, or Shift+R).
    import inspect as _scmk_rl_inspect

    def _scmk_reload_safe():
        session = renpy.session
        # 1. Ren'Py keeps its own modules through a reload: the kit's hooks of the boot before are still there, on an
        #    emptied store. They come off (newest first, where the kit's own is still there) before any hook is added.
        for owner, attr, raw, new, own in reversed(session.pop("_scmk_installed", [])):
            try:
                if _scmk_rl_inspect.getattr_static(owner, attr) is new:
                    if own:
                        setattr(owner, attr, raw)
                    else:
                        delattr(owner, attr)
            except Exception:
                pass
        # 2. The game's save patch (0.15, game/source/core/save.rpy, on Ren'Py 8.5.3) keeps Rollback.rollback_control as
        #    "native" and puts its own in its place; after a reload it would keep its own patch as "native" and call
        #    itself on the reload's load. Ren'Py's own goes back first, so the game patches it once again.
        try:
            rollback = renpy.renpy.rollback.Rollback        # the store's renpy is renpy.exports: its package
            native = session.get("_scmk_rollback_control")
            if native is None:
                session["_scmk_rollback_control"] = rollback.rollback_control
            elif rollback.rollback_control is not native:
                rollback.rollback_control = native
        except Exception:
            pass

    _scmk_reload_safe()

init 1100 python:
    import builtins as _scmk_live_builtins     # the store's dict is Ren'Py's revertable one; JSON gives the plain one
    import json as _scmk_live_json
    import shutil as _scmk_live_shutil

    SCMK_LIVE_FRESH = 120           # seconds: a link.json older than this at the start is a leftover
    SCMK_LIVE = {"on": False, "token": None, "folder": None, "dir": None, "seq": 0, "boot": 0, "leaving": False}
    _SCMK_LIVE_SKIPPED = set()      # notes of another link, logged once

    def _scmk_live_dir():
        return _scmk_os.path.join(config.basedir, "scmk_live")

    def _scmk_live_load(path):
        with open(path, encoding="utf-8") as f:
            return _scmk_live_json.load(f)

    def _scmk_live_write(name, data):
        # written next to it, then put in place: the Studio never reads half a file
        path = _scmk_os.path.join(SCMK_LIVE["dir"] or _scmk_live_dir(), name)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            _scmk_live_json.dump(data, f, ensure_ascii=False)
        _scmk_os.replace(tmp, path)

    def _scmk_live_reloading():
        # from the kit's call of Ren'Py's reload until its save is loaded in the new boot (Ren'Py's _reload_slot)
        return SCMK_LIVE["leaving"] or bool(renpy.session.get("_reload_slot"))

    def _scmk_live_where():
        if _scmk_live_reloading():
            return "reloading"
        if renpy.store._in_replay:
            return "replay"
        if renpy.store.main_menu:
            return "menu"
        return "play"

    def _scmk_live_start():
        if SCMK_LIVE["on"]:
            return True
        d = _scmk_live_dir()
        try:
            link = _scmk_live_load(_scmk_os.path.join(d, "link.json"))
            token, written = str(link["token"]), float(link.get("written", 0))
        except (OSError, ValueError, KeyError, TypeError):
            return False
        session = renpy.session
        again = session.get("_scmk_live_token") == token
        if not token or not (again or abs(_scmk_time.time() - written) <= SCMK_LIVE_FRESH):
            scmk.log("live link: scmk_live\\link.json is from an earlier run: not listening")
            return False
        if not again:
            session.pop("_scmk_live_pending", None)
        session["_scmk_live_boots"] = session.get("_scmk_live_boots", 0) + 1
        SCMK_LIVE.update(on=True, token=token, folder=link.get("mod"), dir=d, boot=session["_scmk_live_boots"],
                         seq=int(session.get("_scmk_live_seq", 0)) if again else 0, leaving=False)
        session["_scmk_live_token"] = token
        session["_scmk_live_seq"] = SCMK_LIVE["seq"]
        _scmk_tick_add(_scmk_live_heartbeat, every=1.0)
        _scmk_tick_add(_scmk_live_tick, every=0.5)
        config.python_exit_callbacks.append(_scmk_live_quit)
        scmk.log("live link: {} the Studio for {}".format("still listening to" if again else "listening to",
                                                           SCMK_LIVE["folder"]))
        if again:
            # a reload's boot: the Studio is told at once (it allows a reload longer); on a first start the first
            # heartbeat comes with the kit's ticks, the game's start done (the Studio waits up to 2 minutes for it)
            _scmk_live_heartbeat("reloading")
        return True

    def _scmk_live_link_ours():
        # link.json is there and still this game's (a newer Try it writes another token: that game's link)
        try:
            return str(_scmk_live_load(_scmk_os.path.join(SCMK_LIVE["dir"], "link.json"))["token"]) == SCMK_LIVE["token"]
        except (OSError, ValueError, KeyError, TypeError):
            return False

    def _scmk_live_heartbeat(where=None):
        if not SCMK_LIVE["on"]:
            return "done"
        if not _scmk_live_link_ours():
            SCMK_LIVE["on"] = False
            scmk.log("live link: the Studio ended the link")
            return "done"
        try:
            _scmk_live_write("state.json", {"token": SCMK_LIVE["token"], "time": _scmk_time.time(),
                                            "mod": SCMK_LIVE["folder"], "where": where or _scmk_live_where(),
                                            "seq": SCMK_LIVE["seq"]})
        except OSError:
            pass

    def _scmk_live_read_notes():
        # the Studio's notes after the last one applied, in order; another link's notes are skipped
        d = SCMK_LIVE["dir"]
        try:
            names = _scmk_os.listdir(d)
        except (OSError, TypeError):
            return []
        out = []
        for name in names:
            m = _scmk_re.match(r"^push-(\d+)\.json$", name)
            if not m or int(m.group(1)) <= SCMK_LIVE["seq"]:
                continue
            try:
                note = _scmk_live_load(_scmk_os.path.join(d, name))
            except (OSError, ValueError):
                continue
            if not isinstance(note, _scmk_live_builtins.dict) or note.get("token") != SCMK_LIVE["token"]:
                if name not in _SCMK_LIVE_SKIPPED:
                    _SCMK_LIVE_SKIPPED.add(name)
                    scmk.log("live link: {} is from another link: skipped".format(name))
                continue
            out.append((int(m.group(1)), note))
        out.sort(key=lambda x: x[0])
        return out

    _SCMK_LIVE_PICTURES = (".png", ".webp", ".jpg", ".jpeg")

    def _scmk_live_apply(n, note):
        # one note applied: its rig scenes reloaded, its pictures dropped from the image cache; the answer, with
        # "reload": True when the rest needs Ren'Py's reload of the scripts (the tick does that)
        mod_folder = (note.get("mod") or SCMK_LIVE["folder"] or "").lower()
        # the linked mod's scenes, and those another mod loads from its files (SC Motion's scm_rig_add: under
        # assets/<its id>/); another mod's own folder of the same name isn't touched
        scenes = [s for s in list(_SCMK_RS_SCENES.values())
                  if s is not None and ((getattr(s.mod, "folder", None) or "").lower() == mod_folder
                                        or s.folder.lower().startswith("assets/" + mod_folder + "/"))]
        paths = [p.replace("\\", "/") for p in list(note.get("files") or []) + list(note.get("removed") or [])
                 if isinstance(p, str) and p]
        kinds, hit, said, flush = {}, [], [], []
        for p in paths:
            low = p.lower()
            # a scene at the mod's root (folder ""): only the files it reads are its own
            mine = [s for s in scenes if (s.folder and low.startswith(s.folder.lower())) or low in s.read_files()]
            if mine:
                kinds[p] = "rig"
                hit += [s for s in mine if s not in hit]
            elif low.endswith(_SCMK_LIVE_PICTURES):
                kinds[p] = "picture"
            else:
                kinds[p] = "reload"
            if low.endswith(_SCMK_LIVE_PICTURES):
                flush.append(p)
        for p in flush:
            _scmk_live_flush(p)
        for s in hit:
            why = s.reload()
            if why == SCMK_RS_LAYERS_CHANGED:
                # its layers changed: the game's pictures are bound to them, Ren'Py's reload reads the scene
                new_kind = "reload"
            elif why:
                new_kind = "failed"
                said.append(scmk_t("live_failed", file=s.folder + "scene.json", why=why))
            else:
                continue
            for p in paths:
                low = p.lower()
                if kinds[p] == "rig" and ((s.folder and low.startswith(s.folder.lower())) or low in s.read_files()):
                    kinds[p] = new_kind
        for p in paths:
            if kinds[p] == "rig":
                said.append(scmk_t("live_applied_rig", file=p))
            elif kinds[p] == "picture":
                said.append(scmk_t("live_applied_picture", file=p))
        if hit or flush:
            renpy.restart_interaction()
        failed = "failed" in kinds.values()
        return {"token": SCMK_LIVE["token"], "n": n, "state": "failed" if failed else "applied", "files": kinds,
                "said": said, "reload": "reload" in kinds.values()}

    def _scmk_live_flush(p):
        # Ren'Py keeps a picture by the name it was loaded by (renpy.flush_cache_file matches it exactly): the
        # Studio's name and any the cache has in another case (Windows), so the new one is read on its next use
        names = [p]
        try:
            for ce in list(renpy.display.im.cache.cache.values()):
                for f in ce.what.predict_files():
                    if isinstance(f, str) and f.lower() == p.lower() and f not in names:
                        names.append(f)
        except Exception:
            pass
        for f in names:
            try:
                renpy.flush_cache_file(f)
            except Exception:
                pass

    def _scmk_live_answer(answer):
        _scmk_live_write("done-{}.json".format(answer["n"]), answer)

    def _scmk_live_reload():
        # the heartbeat says "reloading" from now until the new boot has loaded the save (the Studio, told so, waits
        # longer before it calls the game gone); Ren'Py's reload doesn't come back unless it didn't happen
        scmk.log("live link: Ren'Py's reload of the scripts")
        SCMK_LIVE["leaving"] = True
        _scmk_live_heartbeat()
        try:
            renpy.reload_script()
        except renpy.game.CONTROL_EXCEPTIONS:
            raise
        except Exception:
            SCMK_LIVE["leaving"] = False
            raise
        SCMK_LIVE["leaving"] = False

    def _scmk_live_tick():
        # the Studio's new notes, in order; a reload of the scripts at most once, after the rigs and pictures
        if not SCMK_LIVE["on"]:
            return "done"
        if _scmk_live_reloading():
            return                          # Ren'Py is saving, restarting or loading: after it
        session = renpy.session
        pending = session.get("_scmk_live_pending")
        if pending is not None and pending["boot"] < SCMK_LIVE["boot"]:
            # the reload happened: the answers that waited for it
            for a in pending["answers"]:
                a["said"] = list(a["said"]) + [scmk_t("live_reloaded")]
                _scmk_live_answer(a)
            del session["_scmk_live_pending"]
            pending = None
        if pending is not None and not renpy.store._in_replay:
            _scmk_live_reload()             # owed (the gallery was left): in the game, it doesn't come back
            return
        for n, note in _scmk_live_read_notes():
            answer = _scmk_live_apply(n, note)
            SCMK_LIVE["seq"] = session["_scmk_live_seq"] = n
            if not answer.pop("reload"):
                _scmk_live_answer(answer)
                continue
            if pending is None:
                pending = session["_scmk_live_pending"] = {"boot": SCMK_LIVE["boot"], "answers": []}
            pending["answers"].append(answer)
            if renpy.store._in_replay:
                # Ren'Py doesn't reload in a replay: the rest when the player leaves the gallery
                waiting = dict(answer, said=list(answer["said"]) + [scmk_t("live_waiting_gallery")])
                if waiting["state"] == "applied":
                    waiting["state"] = "waiting"
                _scmk_live_answer(waiting)
                continue
            _scmk_live_reload()
            return

    def _scmk_live_quit():
        # the game closes for good (not a reload of the scripts): the link's folder goes, unless a newer Try it
        # linked another game to it meanwhile
        d = SCMK_LIVE["dir"]
        if d and (_scmk_live_link_ours() or not _scmk_os.path.isfile(_scmk_os.path.join(d, "link.json"))):
            _scmk_live_shutil.rmtree(d, ignore_errors=True)

    _scmk_live_start()
