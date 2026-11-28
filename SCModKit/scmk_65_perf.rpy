#=============================================================================
# scmk_65_perf.rpy  (SC Mod Kit)
#=============================================================================
#
# Performance, measured and helped (the Game page's Performance section):
# - Picture memory "Auto": picked from this PC's memory (RAM). Under 8 GB: Normal (Ren'Py's own 400 MB),
#   8 to 16 GB: More (800 MB), 16 GB or more: Most (1200 MB).
# - How the game runs: the graphics card (from Ren'Py's own log.txt), how full picture memory is, the
#   game's CPU use (its CPU time over 5 s; one core = 100%), and the stops: times the game didn't answer for more than 0.15 s (counted only
#   while its window is in front). Shown on the Game page and written in bug reports; kept nowhere else.
# - Places ready on the map (off at first): while the map is open, Ren'Py gets the places' pictures ready,
#   as many as half of picture memory holds, through Ren'Py's own loading thread (the one its "predict"
#   uses). Once the map closes, nothing more is added; Ren'Py lets them go when it needs the room.

init -900 python:
    import time as _scmk_ptime

    # ---- plain Python, so the self-tests can check it -----------------------------------------
    def scmk_perf_cache_for(gb):
        # picture memory in MB for a PC with `gb` GB of RAM; None: Ren'Py's own size
        if gb is None:
            return None
        # a PC sold as 16 GB shows about 15.7 to the game (some is kept for graphics): hence 15 and 7.5
        if gb >= 15:
            return 1200
        if gb >= 7.5:
            return 800
        return None

    SCMK_PERF_STOP = 0.15           # seconds: longer than this, the game stopped answering
    SCMK_PERF_IGNORE = 10.0         # longer than this: the PC slept or the game was paused, not a stop

    def scmk_perf_count(state, gap):
        # one gap between the kit's ticks (about 20 a second): a stop if it's too long
        if SCMK_PERF_STOP < gap < SCMK_PERF_IGNORE:
            state["stops"] += 1
            state["longest"] = max(state["longest"], gap)
            return True
        return False

    def scmk_places_order(by_place, limit):
        # one picture of each place first, then the second of each, and so on, up to `limit`
        out = []
        lists = [list(v) for _, v in sorted(by_place.items())]
        i = 0
        while len(out) < limit and any(i < len(l) for l in lists):
            for l in lists:
                if i < len(l) and len(out) < limit:
                    out.append(l[i])
            i += 1
        return out

    # ---- this PC --------------------------------------------------------------------------------
    SCMK_PERF = {"last": None, "since": None, "stops": 0, "longest": 0.0, "ram": False, "gpu": None,
                 "cpu": None, "cpu_at": None}

    def scmk_ram_gb():
        # this PC's memory in GB, or None if it can't be read
        if SCMK_PERF["ram"] is not False:
            return SCMK_PERF["ram"]
        gb = None
        try:
            if renpy.windows:
                import ctypes

                class _Mem(ctypes.Structure):
                    _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                                ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                                ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                                ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                                ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
                m = _Mem()
                m.dwLength = ctypes.sizeof(_Mem)
                if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)):
                    gb = m.ullTotalPhys / 1024.0 ** 3
            elif renpy.macintosh:
                import subprocess
                gb = int(subprocess.check_output(["sysctl", "-n", "hw.memsize"]).strip()) / 1024.0 ** 3
            else:
                import os
                gb = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 1024.0 ** 3
        except Exception as e:
            scmk.log("performance: this PC's memory can't be read: {}".format(e))
        SCMK_PERF["ram"] = gb
        return gb

    def scmk_gpu():
        # the graphics card, as Ren'Py wrote it in its log.txt at start ("Renderer: '...'")
        if SCMK_PERF["gpu"] is not None:
            return SCMK_PERF["gpu"]
        gpu = ""
        try:
            import os
            path = os.path.join(renpy.config.logdir or renpy.config.basedir, "log.txt")
            with open(path, encoding="utf-8", errors="replace") as f:
                for line in f:
                    if line.startswith("Renderer:"):
                        gpu = line.split(":", 1)[1].strip().strip("'\"")
                        gpu = gpu.split("/")[0].strip()        # "NVIDIA GeForce RTX 5060/PCIe/SSE2"
        except Exception:
            pass
        try:
            r = renpy.get_renderer_info().get("renderer")
            if r:
                gpu = "{} ({})".format(gpu, r) if gpu else r
        except Exception:
            pass
        SCMK_PERF["gpu"] = gpu
        return gpu

    def scmk_perf_now():
        # what the kit knows of how the game runs now: a dict, for the Game page and bug reports
        out = {"gpu": scmk_gpu(), "ram": scmk_ram_gb(), "stops": SCMK_PERF["stops"], "longest": SCMK_PERF["longest"],
               "cache": scmk_get("scmk_g_cache", "normal"), "size": renpy.config.image_cache_size_mb}
        try:
            c = renpy.display.im.cache
            out["used"] = int(c.get_total_size() * 4 / 1048576)
        except Exception:
            out["used"] = None
        if SCMK_PERF.get("cpu") is not None:
            out["cpu"] = SCMK_PERF["cpu"]
        return out

    def scmk_perf_text():
        # the Game page's lines, in the player's language
        p = scmk_perf_now()
        T = lambda k, **kw: scmk_t(k, **kw)
        lines = []
        if p["gpu"]:
            lines.append(T("g_perf_gpu", gpu=p["gpu"]))
        if p["used"] is not None:
            lines.append(T("g_perf_mem", used=p["used"], size=p["size"]))
        if p.get("cpu") is not None:
            lines.append(T("g_perf_cpu", cpu=p["cpu"]))
        lines.append(T("g_perf_stops", n=p["stops"], s="{:.2f}".format(p["longest"])))
        if p["ram"]:
            pick = scmk_perf_cache_for(p["ram"])
            lines.append(T("g_perf_ram", gb=int(round(p["ram"])),
                           pick=T({None: "g_normal", 800: "g_more", 1200: "g_most"}[pick])))
        return "\n".join(lines).replace("[", "[[").replace("{", "{{")

    def scmk_perf_report_line():
        # one line for bug reports, in English
        p = scmk_perf_now()
        parts = []
        if p["gpu"]:
            parts.append("graphics {}".format(p["gpu"]))
        if p["ram"]:
            parts.append("{} GB of memory".format(int(round(p["ram"]))))
        parts.append("picture memory {}{} MB ({})".format("{} of ".format(p["used"]) if p["used"] is not None else "",
                                                        p["size"], p["cache"]))
        if p.get("cpu") is not None:
            parts.append("the game used {}% of one CPU core over the last 5 s".format(p["cpu"]))
        parts.append("stops over {} s this session: {}{}".format(
            SCMK_PERF_STOP, p["stops"], ", longest {:.2f} s".format(p["longest"]) if p["stops"] else ""))
        return "; ".join(parts)

    # ---- the stops, and the places on the map ------------------------------------------------------------
    SCMK_PLACES = {"on": False, "files": None, "ims": None}

    def _scmk_places_files():
        # the places' room pictures, from the game's own places (a "rooms_image_folder" and "rooms_image_count")
        if SCMK_PLACES["files"] is not None:
            return SCMK_PLACES["files"]
        by_place = {}
        try:
            for v in list(vars(renpy.store).values()):
                try:
                    if not hasattr(type(v), "__dict__") or isinstance(v, type):
                        continue
                    d = vars(v) if hasattr(v, "__dict__") else {}
                except Exception:
                    continue
                folder, key, n = d.get("rooms_image_folder"), d.get("key"), d.get("rooms_image_count", 0)
                if isinstance(folder, str) and isinstance(key, str) and isinstance(n, int) and n > 0:
                    files = ["{}{}/{}.png".format(folder, key, i) for i in range(1, n + 1)]
                    by_place[key] = [f for f in files if renpy.loadable(f)]
        except Exception as e:
            scmk.log("performance: the places' pictures not found: {}".format(e))
        limit = int((renpy.config.image_cache_size_mb or 400) * 0.5 // 11)    # a full-screen picture: about 11 MB loaded
        SCMK_PLACES["files"] = scmk_places_order(by_place, limit)
        scmk.log("performance: {} place picture(s) to get ready on the map".format(len(SCMK_PLACES["files"])))
        return SCMK_PLACES["files"]

    def _scmk_places_tick():
        # while the map is open, the pictures not in memory yet are handed to Ren'Py's own loading thread.
        # The game's map restarts its interaction often, and each restart empties Ren'Py's queue: so the
        # missing ones are handed over again on every tick (about 20 a second), until all are in.
        want = bool(scmk_get("scmk_g_places", False)) and renpy.get_screen(SCMK_MAP_SCREEN) is not None
        SCMK_PLACES["on"] = want
        if not want:
            return
        ims = SCMK_PLACES.get("ims")
        if ims is None:
            ims = SCMK_PLACES["ims"] = [renpy.display.im.Image(f) for f in _scmk_places_files()]
        c = renpy.display.im.cache
        for im in ims:
            ce = c.cache.get(im)
            if ce is None or ce.texture is None:
                c.preload_image(im)

    def _scmk_perf_tick():
        now = _scmk_ptime.time()
        try:
            i = renpy.display.interface
            away = i.minimized or not i.keyboard_focused
        except Exception:
            away = False
        last = SCMK_PERF["last"]
        SCMK_PERF["last"] = None if away else now
        # how busy the game keeps the CPU: its own CPU time over 5 s of real time (one core = 100%)
        at = SCMK_PERF["cpu_at"]
        if at is None or away:
            SCMK_PERF["cpu_at"] = None if away else (now, _scmk_ptime.process_time())
        elif now - at[0] >= 5:
            cpu = _scmk_ptime.process_time()
            SCMK_PERF["cpu"] = int(round((cpu - at[1]) / (now - at[0]) * 100))
            SCMK_PERF["cpu_at"] = (now, cpu)
        if SCMK_PERF["since"] is None:
            SCMK_PERF["since"] = now
        elif last is not None and now - SCMK_PERF["since"] > 5:     # the first seconds are the game starting
            scmk_perf_count(SCMK_PERF, now - last)
        try:
            _scmk_places_tick()
        except Exception as e:
            scmk.log("performance: places: {}".format(e))

    _scmk_tick_add(_scmk_perf_tick, every=0)          # each periodic call: it times the frames
    config.after_load_callbacks.append(lambda: SCMK_PERF.update(last=None))

    # ---- lighter map stars (on at first) ------------------------------------------------------------
    # The game's map moves 50 small stars, each with its own animation (star_move). Each of them asks Ren'Py
    # to draw again at once, every frame, so on some PCs the map keeps a whole CPU core busy. The kit's
    # star_move moves each star the same way (the same start, speed, and jump back to the left edge), but
    # asks for its next step in 1/60 s. Only the map's stars change; the game's star_move is kept and used
    # again when the switch is off, or if the game changes it in an update.
    SCMK_STARS = {"orig": None, "fps": 60}

    def scmk_star_x(st, xpos, duration):
        # where a star is, st seconds after the map showed: as the game's star_move does it, from xpos to the
        # right edge (1.05), then from the left edge (-0.05) across, every `duration` seconds
        if duration <= 0:
            return xpos
        if st < duration:
            return xpos + (1.05 - xpos) * st / duration
        return -0.05 + 1.1 * (((st - duration) % duration) / duration)

    def _scmk_star_function(ypos, xpos, duration):
        def f(trans, st, at):
            trans.xalign = scmk_star_x(st, xpos, duration)
            trans.yalign = ypos
            trans.alpha = 0.6
            return 1.0 / SCMK_STARS["fps"]
        return f

    def _scmk_star_move(original, ypos, xpos, duration):
        if scmk_get("scmk_g_light_stars", True):
            return Transform(function=_scmk_star_function(ypos, xpos, duration))
        return original(ypos, xpos, duration)

init 999 python:
    # after the game's own transforms are made: take over star_move only if it's the game's, as known
    try:
        _scmk_orig_star = getattr(store, "star_move", None)
        _scmk_params = getattr(getattr(_scmk_orig_star, "parameters", None), "parameters", None)
        _scmk_names = list(_scmk_params.keys()) if hasattr(_scmk_params, "keys") else [p[0] for p in (_scmk_params or [])]
        if _scmk_orig_star is not None and _scmk_names[:3] == ["ypos", "xpos", "duration"]:
            SCMK_STARS["orig"] = _scmk_orig_star
            if scmk.me.wrap(store, "star_move", _scmk_star_move):
                scmk.log("performance: lighter map stars ready")
        elif _scmk_orig_star is not None:
            scmk.log("performance: the map's star_move has changed ({}): left as it is".format(_scmk_names))
    except Exception as _e:
        scmk.log("performance: map stars left as they are: {}".format(_e))
