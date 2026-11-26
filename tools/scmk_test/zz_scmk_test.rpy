# SC Mod Kit test driver. scmk_test.py installs it as its own mod (SCMKTestDriver) in a throwaway game copy.
# Never ship it. It waits for the main menu, writes report.txt (the kit's view of every mod), then runs the steps
# in SCMKT_STEPS, separated by "||" (never valid Python, so set: and log: code may use ";"):
#   wait:2            wait 2 seconds
#   shot:name         screenshot out/name.png
#   open:MyMod        the kit window on that mod's page (or _keys, _mods)
#   close             close the kit window
#   modmenu           show the game's Modifications screen
#   set:python code   run code in the store, for example set:persistent.mymod_fast = True
#   log:python expr   write the value of an expression to report.txt
#   start:label       start a playthrough at that label (from the main menu)
#   index             write out/game_index.json: what this game has (labels, screens, classes, numbers)
#   click:x,y         a left click at x,y (game coordinates, 1920x1080), for windows that wait for the player
#   quit              (added at the end by itself)
# set: and log: run Python on purpose: the steps come only from the developer's own command line (--steps), in a
# throwaway game copy. That is why this driver must never be shipped or left in a real game's mods folder.

init 99999 python:
    import os as _scmkt_os
    import time as _scmkt_time

    SCMKT = {"t": _scmkt_time.time() + 6, "i": -1, "quit": False,
             "out": _scmkt_os.environ.get("SCMKT_OUT", "."),
             "steps": [s.strip() for s in _scmkt_os.environ.get("SCMKT_STEPS", "").split("||") if s.strip()] + ["quit"]}

    def _scmkt_w(line):
        with open(_scmkt_os.path.join(SCMKT["out"], "report.txt"), "a", encoding="utf-8") as f:
            f.write(str(line) + "\n")

    def _scmkt_report():
        _scmkt_w("game {}".format(config.version))
        if "scmk" not in globals():
            _scmkt_w("kit: NOT LOADED")
            return
        _scmkt_w("kit {}".format(scmk.version))
        for m in scmk.mods.values():
            _scmkt_w("mod {} {} folder={} {}".format(m.id, m.version, m.folder, "on" if m.enabled else "SWITCHED OFF"))
            for w in m.warnings:
                _scmkt_w("  warning: " + w)
            if m.page is not None:
                _scmkt_w("  settings: {} items".format(len(m.page.items)))
        kit_folders = set(m.folder for m in scmk.mods.values())
        for f, meta in scmk.active_mods().items():
            if f not in kit_folders and f != "SCMKTestDriver":
                _scmkt_w("other mod {} {}".format(f, meta.get("version", "")))
        for k in SCMK_KEYS:
            _scmkt_w("key {} = {}{}".format(k.full, k.bound or "-", "  ({})".format(k.note) if k.note else ""))
        for name, ids in _scmk_hooks_report():
            _scmkt_w("shared hook {}: {}".format(name, " > ".join(ids)))
        for h in SCMK_HOOKS:
            if not h.active:
                _scmkt_w("hook OFF {}.{} ({}): {}".format(h.owner, h.attr, h.mod, h.error))

    def _scmkt_game_index():
        # what this game has, read from the running game: labels, screens, the game's classes and their
        # methods, the objects made from them, and the numbers a data mod can change. For the modder's own
        # use: it describes their copy of the game, so it isn't shared.
        import json, inspect
        store = renpy.store.__dict__
        idx = {"game": config.version, "labels": [], "screens": [], "classes": {}, "objects": {}, "numbers": {}}
        try:
            idx["labels"] = sorted(l for l in renpy.get_all_labels() if not l.startswith("_"))
        except Exception:
            pass
        try:
            idx["screens"] = sorted(set(n for (n, v) in renpy.renpy.display.screen.screens if not n.startswith("_")))
        except Exception:
            pass
        game_classes = {}
        for name, v in list(store.items()):
            if name.startswith("_"):
                continue
            if inspect.isclass(v) and getattr(v, "__module__", "") == "store" and not name.startswith(("SCMK", "Scmk")):
                game_classes[name] = v
                meths = sorted(m for m, f in vars(v).items() if not m.startswith("_") and (callable(f) or isinstance(f, (property, staticmethod, classmethod))))
                idx["classes"][name] = {"bases": [b.__name__ for b in v.__bases__ if b is not object], "methods": meths}
        for name, v in list(store.items()):
            if name.startswith("_") or name.startswith(("scmk", "SCMK", "_scmk")):
                continue
            cls = type(v).__name__
            if cls in game_classes:
                key = getattr(v, "key", None)
                idx["objects"].setdefault(cls, []).append([name, key if isinstance(key, str) else None])
            elif name.isupper() and isinstance(v, (int, float, str, bool)) and not isinstance(v, type):
                idx["numbers"][name] = v
        for cls in idx["objects"]:
            idx["objects"][cls].sort()
        with open(_scmkt_os.path.join(SCMKT["out"], "game_index.json"), "w", encoding="utf-8") as f:
            json.dump(idx, f, ensure_ascii=False, indent=1, sort_keys=True)
        _scmkt_w("game index: {} labels, {} screens, {} classes, {} numbers".format(
            len(idx["labels"]), len(idx["screens"]), len(idx["classes"]), len(idx["numbers"])))

    def _scmkt_tick(*args, **kwargs):
        if SCMKT["quit"]:
            renpy.quit()
        if _scmkt_time.time() < SCMKT["t"]:
            return
        if SCMKT["i"] == -1:
            if not renpy.get_screen("main_menu"):
                return
            SCMKT["i"] = 0
            try:
                _scmkt_report()
            except Exception as e:
                _scmkt_w("REPORT FAILED {}".format(e))
            return
        step = SCMKT["steps"][SCMKT["i"]]
        SCMKT["i"] += 1
        SCMKT["t"] = _scmkt_time.time() + 1.2
        k, _, v = step.partition(":")
        try:
            if k == "wait":
                SCMKT["t"] = _scmkt_time.time() + float(v)
            elif k == "shot":
                renpy.screenshot(_scmkt_os.path.join(SCMKT["out"], v + ".png"))
            elif k == "open":
                scmk_open(v or None)
            elif k == "close":
                scmk_close()
            elif k == "modmenu":
                renpy.show_screen("modifications")
                renpy.restart_interaction()
            elif k == "set":
                exec(v, renpy.store.__dict__)
                renpy.restart_interaction()
            elif k == "log":
                _scmkt_w("{} = {!r}".format(v, eval(v, renpy.store.__dict__)))
            elif k == "start":
                renpy.run(Start(v or "start"))
            elif k == "index":
                _scmkt_game_index()
            elif k == "click":
                # a left click at x,y in the game's 1920x1080 coordinates (posted like a real mouse click)
                import pygame_sdl2 as _pg
                vx, vy = [float(n) for n in v.split(",")]
                pw, ph = renpy.get_physical_size()
                pos = (int(vx * pw / config.screen_width), int(vy * ph / config.screen_height))
                _pg.event.post(_pg.event.Event(_pg.MOUSEMOTION, pos=pos, rel=(0, 0), buttons=(0, 0, 0)))
                _pg.event.post(_pg.event.Event(_pg.MOUSEBUTTONDOWN, pos=pos, button=1))
                _pg.event.post(_pg.event.Event(_pg.MOUSEBUTTONUP, pos=pos, button=1))
            elif k == "quit":
                _scmkt_w("DONE")
                SCMKT["quit"] = True
            else:
                _scmkt_w("unknown step " + step)
        except renpy.game.CONTROL_EXCEPTIONS:
            raise
        except Exception as e:
            import traceback
            _scmkt_w("STEP {} FAILED: {}\n{}".format(step, e, traceback.format_exc()))

    config.periodic_callbacks.append(_scmkt_tick)
