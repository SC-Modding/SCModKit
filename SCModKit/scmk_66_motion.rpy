#=============================================================================
# scmk_66_motion.rpy  (SC Mod Kit)
#=============================================================================
#
# Motion for pictures: one clock per scene, frame players, a sliding layer. General: it names no scene and no
# picture of the game; a mod says which pictures move and how. Gallery Motion's own players, made general.
#
#   CLOCK = scmk.motion.Clock(0.8)                          one stroke every 0.8 s, from when it's made
#   loop  = scmk.motion.frames(["a.png", "b.png"], mode="pingpong", clock=CLOCK)
#   cum   = scmk.motion.frames(frames, fps=12, mode="once")   one-shot; scmk.motion.once_done(cum) when it's over
#   shaft = scmk.motion.slide(moving, static, dx=120, clock=CLOCK, mask=mask)
#
# The clock runs on real time, not on a screen's own time: the game rebuilds its screens between turns, and a loop
# counting from the screen would start again each time. Every layer on one clock stays in step.

## api-section: Motion
## api: scmk.motion
## Motion for pictures: `Clock`, `frames`, `once_done` and `slide` below. General: a mod says which pictures move.
## api: scmk.motion.Clock(period=0.8, mode="smooth", time=None) -> clock
## One clock for a scene's moving parts. `period`: seconds for a whole stroke (in and out). `mode`: "smooth" (eased) or "step" (snaps). It counts real time from when it's made, so a screen the game rebuilds doesn't restart it. `time`: where it reads the time (for tests).
## api: clock.set_speed(speed)
## From now on the clock runs `speed` times as fast (1 = as made, 2 = twice), with no jump: every part on it stays in step. `clock.speed` is the speed now; `clock.t()` the clock's own seconds.
## api: clock.phase(t=None) -> float
## Where in the stroke it is, 0 to 1 (`t`: seconds since the clock started; now if not given).
## api: clock.stroke(t=None) -> int
## How many whole strokes have gone by.
## api: clock.depth(t=None) -> float
## How far in, 0 (out) to 1 (deepest), eased in "smooth" mode: 0 at a quarter of the stroke, 1 at three quarters.
## api: scmk.motion.frames(paths, fps=None, mode="loop", clock=None, time=None) -> displayable
## Plays pictures (paths or displayables): `mode` "loop" (0,1,2,0,1,2), "pingpong" (0,1,2,1,0) or "once" (to the last, which stays). Timing: `clock` (the whole sequence takes one stroke and stays in step with the clock's other parts), or `fps` (counted from when it's shown). A "once" counts each frame from when it's first drawn, so a pause in the game delays a frame, never skips it.
## api: scmk.motion.once_done(d) -> bool
## True when a "once" player has reached its last frame.
## api: scmk.motion.slide(moving, static, dx, clock, mask=None, dy=(0, 0), hold=None, size=None) -> displayable
## A layer that slides with the clock's depth: `moving` goes `dx` pixels left at the deepest point (and from `dy[0]` to `dy[1]` down), `static` stays on top. `mask`: a picture whose clear parts hide `moving`. `hold`: a function giving a depth to stay at (0 to 1), or None to follow the clock. `size`: the layers' size, the game's screen if not given.
## api: scmk.motion.quality() -> str
## How finely rigs are drawn now: "light", "medium", "high", "ultra" or "extreme" (`SCMK_TIERS`). The player's choice on the Game page (Performance), or Auto's pick for this PC, or "high" until Auto has measured. Auto measures while a rig is drawn (a small probe times the screen's frames while a rig is on it): 1 s to warm up, 3 s on Light (the game's own pace on this PC), then 3 s a tier from Medium up, while the frames keep at 95% of that pace and 95% of them come within 1.25 times Light's. The pace is 95% of Light's frame rate, no more than the screen's rate (or the frame cap) and no less than 60 fps, so a fast screen the game itself can't fill doesn't push every tier down. A tier that doesn't pass is measured once more, and failing twice settles one below. The pick is kept with its pace, per graphics card, screen size and rate (a pick from before 1.0.1 is measured once more); if the game then runs under 80% of that pace for 5 s, one tier lower for the rest of the session.
## api: scmk.motion.knobs(tier=None) -> dict
## The settings of a tier (the one now if not given), a copy: `grid` and `shaft_grid` (mesh points across and down), `max_bones` (skin bones drawn), `detail_bones` (a skin's "detail" bones drawn), `rate` (frames a second, 0 = every frame), `samples` (pose table samples a stroke, None = exact), `smooth_keys`, `cum_skinned` (layers on the body bent, or riding a bone), `outline` (fine outlines drawn), `springs` (live secondary motion). The kit's rig follows them by itself; read them for your own layers.
## api: scmk.motion.plain(d, st=0, at=0) -> displayable
## The picture under `d`'s wrappers, as a plain image where it can be (Ren'Py's fast way to draw a picture, with no off-screen copy each frame): a path, an image name, a ConditionSwitch or other DynamicDisplayable (its function is called with `st` and `at`, 0 if not given), a Position that places nothing, and a Transform or ATL transform that only moves it (`xoffset`, `yoffset`, a `function`) are looked through. Anything else, or anything that fails, comes back as it was (still drawn, the slower way). For a rig, whose bones do the moving.

init -880 python:

    import time as _scmk_motion_time
    import math as _scmk_motion_math

    class SCMKClock(object):
        def __init__(self, period=0.8, mode="smooth", time=None):
            if not period or period <= 0:
                raise ValueError("a clock's period is a number of seconds above 0")
            if mode not in ("smooth", "step"):
                raise ValueError('a clock\'s mode is "smooth" or "step"')
            self.period, self.mode = float(period), mode
            self._time = time or _scmk_motion_time.time
            self.t0 = self._time()
            # time runs at `speed` since `_base_now`, when the clock read `_base_t`
            self.speed, self._base_now, self._base_t = 1.0, self.t0, 0.0

        def t(self):
            return self._base_t + (self._time() - self._base_now) * self.speed

        def set_speed(self, speed):
            if isinstance(speed, bool) or not isinstance(speed, (int, float)) or speed <= 0:
                raise ValueError("a clock's speed is a number above 0 (1 = as made)")
            self._base_t, self._base_now = self.t(), self._time()
            self.speed = float(speed)

        def phase(self, t=None):
            t = self.t() if t is None else t
            return (t % self.period) / self.period

        def stroke(self, t=None):
            t = self.t() if t is None else t
            return int(t // self.period)

        def depth(self, t=None):
            # Gallery Motion's stroke: shifted a quarter so a two-frame loop swaps mid slide
            leg = self.period / 2.0
            tl = (self.t() if t is None else t) % self.period
            if self.mode == "step":
                return 0.0 if tl < leg else 1.0
            d = 0.5 - 0.5 * _scmk_motion_math.cos(_scmk_motion_math.pi * (tl / leg - 0.5))
            return max(0.0, min(1.0, d))

    class SCMKFrames(object):
        # which picture is up, and for how long: the part of a frame player that isn't drawing
        def __init__(self, paths, fps=None, mode="loop", clock=None, time=None):
            paths = list(paths or [])
            if not paths:
                raise ValueError("frames needs at least one picture")
            if mode not in ("loop", "pingpong", "once"):
                raise ValueError('frames mode is "loop", "pingpong" or "once"')
            if (clock is None or mode == "once") and not fps:
                raise ValueError("frames needs fps (a \"once\" always does), or a clock")
            self.paths, self.mode, self.clock = paths, mode, clock
            self.seq = paths + paths[-2:0:-1] if mode == "pingpong" else paths
            self.step = clock.period / len(self.seq) if (clock is not None and mode != "once") else 1.0 / fps
            self._time = time or _scmk_motion_time.time
            self.i, self.next, self.done = 0, None, False

        def pick(self, st, at):
            if self.mode == "once":
                now = self._time()
                if self.next is None:
                    self.next = now + self.step
                elif now >= self.next and self.i < len(self.seq) - 1:
                    self.i += 1
                    self.next = now + self.step                # counted from when this frame shows
                if self.i == len(self.seq) - 1:
                    self.done = True
                    return self.seq[self.i], None
                return self.seq[self.i], max(self.next - now, 0.01)
            t = self.clock.t() if self.clock is not None else st
            idx = int(t / self.step + 1e-9) % len(self.seq)
            left = self.step - (t % self.step)
            return self.seq[idx], max(left, 0.01)

    def _scmk_motion_frames(paths, fps=None, mode="loop", clock=None, time=None):
        player = SCMKFrames(paths, fps, mode, clock, time)
        d = DynamicDisplayable(player.pick)
        d.scmk_frames = player                          # what once_done reads
        return d

    def _scmk_motion_player(d):
        return getattr(d, "scmk_frames", None)

    def _scmk_motion_slide(moving, static, dx, clock, mask=None, dy=(0, 0), hold=None, size=None):
        dy0, dy1 = dy
        if size is None:
            size = (int(renpy.config.screen_width), int(renpy.config.screen_height))
        size = (int(size[0]), int(size[1]))                      # whole pixels: a float size is a fraction

        def follow(trans, st, at):
            depth = hold() if hold is not None else None
            if depth is None:
                depth = clock.depth()
            trans.xoffset = -dx * depth
            trans.yoffset = dy0 + (dy1 - dy0) * depth
            return 0
        mover = Transform(moving, function=follow)
        if mask is not None:
            # AlphaMask draws its child at 0, 0 and ignores the child's own offset: the slide goes in a Fixed first
            mover = AlphaMask(Fixed(mover, xysize=size), mask)
        return Fixed(mover, static, xysize=size)

    # ---- quality tiers: how finely a rig is drawn ---------------------------------------------------------------
    SCMK_TIERS = ("light", "medium", "high", "ultra", "extreme")
    # grid, shaft_grid: mesh points across and down; max_bones: skin bones drawn; detail_bones: a skin's "detail"
    # bones drawn; rate: frames a second (0 = every frame the screen draws); samples: a pose table's samples a stroke
    # (None = the keys themselves); smooth_keys: curves through the keys; cum_skinned: layers on the body bent (or
    # riding a bone); outline: fine outlines drawn; springs: live secondary motion
    SCMK_TIER_KNOBS = {
        "light": {"grid": (17, 10), "shaft_grid": (9, 3), "max_bones": 6, "detail_bones": False, "rate": 20,
                  "samples": 60, "smooth_keys": False, "cum_skinned": False, "outline": False, "springs": False},
        "medium": {"grid": (33, 19), "shaft_grid": (17, 5), "max_bones": 9, "detail_bones": True, "rate": 30,
                   "samples": 120, "smooth_keys": False, "cum_skinned": False, "outline": True, "springs": False},
        "high": {"grid": (65, 37), "shaft_grid": (33, 9), "max_bones": 24, "detail_bones": True, "rate": 0,
                 "samples": 240, "smooth_keys": False, "cum_skinned": True, "outline": True, "springs": False},
        "ultra": {"grid": (97, 55), "shaft_grid": (49, 13), "max_bones": 24, "detail_bones": True, "rate": 0,
                  "samples": None, "smooth_keys": False, "cum_skinned": True, "outline": True, "springs": False},
        "extreme": {"grid": (129, 73), "shaft_grid": (65, 17), "max_bones": 24, "detail_bones": True, "rate": 0,
                    "samples": None, "smooth_keys": True, "cum_skinned": True, "outline": True, "springs": True},
    }
    SCMK_MOTION_AUTO = {"tier": None}       # Auto's pick for this PC (scmk_g_quality "auto"), once it has measured

    def _scmk_motion_quality():
        q = scmk_get("scmk_g_quality", "auto")
        if q in SCMK_TIER_KNOBS:
            return q
        auto = SCMK_MOTION_AUTO["tier"]
        if auto in SCMK_TIER_KNOBS:
            return auto
        saved = _scmk_auto_pick(_scmk_auto_key())
        if saved in SCMK_TIER_KNOBS:
            SCMK_MOTION_AUTO["tier"] = saved             # for the rest of the session (the watchdog may lower it)
            return saved
        return "high"

    # ---- Auto: measures this PC while a rig is drawn, and keeps the best tier that stays smooth ----------------
    class SCMKAutoQuality(object):
        # fed the frame times of a rig being drawn: 1 s to warm up, then 3 s on Light, the game's own pace on this PC
        # with the rig at its cheapest; then 3 s a tier from Medium up (half a second skipped after each change, while
        # the new meshes are made). The pace to keep ("rate") is 95% of Light's frame rate, but never more than the
        # screen's rate (or the frame cap) nor less than 60 fps: a fast screen the game itself can't fill no longer
        # pushes every tier down (1.0.1). A tier passes when its frames come at 95% of that rate or more and 95% of
        # them within 1.25 times Light's (or 1.25 frames at that rate); then the next tier is tried. A tier that
        # doesn't pass is measured once more (pictures still loading spoil a window); failing twice settles one below.
        WARM, SETTLE, WINDOW = 1.0, 0.5, 3.0
        WATCH_CHUNK, WATCH_SLOW = 0.5, 5.0
        FLOOR = 60.0

        def __init__(self, target_hz, rate=None):
            self.target = float(target_hz)
            # the pace to keep: given (a pick kept with the pace it was measured at), else the screen's until Light
            # has been measured
            self.rate = float(rate) if rate else self.target
            self.p95 = 1.25 / self.rate
            self.base = None                             # Light's (fps, p95 frame), once measured
            self.tier, self.done, self.last, self._failed = "light", False, None, None
            self._skip, self._times = self.WARM, []
            self._chunk, self._slow = [], 0.0

        def feed(self, dt):
            if self.done:
                return
            if self._skip > 0:
                self._skip -= dt
                return
            self._times.append(dt)
            if sum(self._times) < self.WINDOW:
                return
            times, self._times = sorted(self._times), []
            fps = len(times) / sum(times)
            p95 = times[max(0, int(_scmk_motion_math.ceil(0.95 * len(times))) - 1)]
            i = SCMK_TIERS.index(self.tier)
            self.last = (self.tier, fps, p95)            # the window just judged: for the log
            if self.base is None:
                # Light, measured first: the pace the game keeps here, the measure for every tier above it
                self.base = (fps, p95)
                self.rate = min(self.target, max(0.95 * fps, self.FLOOR))
                self.p95 = max(1.25 / self.rate, 1.25 * p95)
                self.tier, self._skip = SCMK_TIERS[i + 1], self.SETTLE
                return
            if fps >= 0.95 * self.rate and p95 <= self.p95:
                self._failed = None
                if i + 1 < len(SCMK_TIERS):
                    self.tier, self._skip = SCMK_TIERS[i + 1], self.SETTLE
                else:
                    self.done = True
            elif self._failed != self.tier:
                self._failed = self.tier                 # once: the same tier again
            else:
                self.tier, self.done = SCMK_TIERS[max(0, i - 1)], True

        def watch(self, dt):
            # after settling: True when the frames have stayed under 80% of the pace the pick was measured at for 5 s
            # (time to drop a tier)
            self._chunk.append(dt)
            span = sum(self._chunk)
            if span < self.WATCH_CHUNK:
                return False
            slow = len(self._chunk) / span < 0.8 * self.rate
            self._chunk = []
            self._slow = self._slow + span if slow else 0.0
            if self._slow >= self.WATCH_SLOW:
                self._slow = 0.0
                return True
            return False

    SCMK_AUTO = {"m": None, "w": None, "last": None, "key": None, "told": False, "seen": None}

    def scmk_auto_target():
        # the frame rate to reach: the screen's (60 if the driver doesn't say), or the frame cap if lower
        try:
            hz = float(renpy.get_refresh_rate() or 0)
        except Exception:
            hz = 0.0
        if not hz > 0:
            hz = 60.0
        try:
            cap = renpy.game.preferences.gl_framerate
        except Exception:
            cap = None
        if cap and cap > 0:
            hz = min(hz, float(cap))
        return int(round(hz))

    def _scmk_auto_key():
        # Auto's pick is kept per graphics card, screen size and target rate
        if SCMK_AUTO["key"] is None:
            SCMK_AUTO["key"] = "{}|{}x{}|{}".format(scmk_gpu(), renpy.config.screen_width, renpy.config.screen_height,
                                                    scmk_auto_target())
        return SCMK_AUTO["key"]

    def _scmk_auto_saved():
        saved = getattr(persistent, "scmk_g_quality_auto", None)
        return saved if isinstance(saved, dict) else {}

    def _scmk_auto_rates():
        # the pace each pick was measured at (1.0.1 on)
        rates = getattr(persistent, "scmk_g_quality_auto_rate", None)
        return rates if isinstance(rates, dict) else {}

    def _scmk_auto_pick(key):
        # Auto's pick for this key, if it was measured at the game's own pace: a pick from before 1.0.1 (no pace kept
        # with it) is measured once more
        rate = _scmk_auto_rates().get(key)
        if not isinstance(rate, (int, float)) or rate <= 0:
            return None
        return _scmk_auto_saved().get(key)

    def scmk_auto_measure_again():
        # the Game page's button: this PC's pick forgotten, measured again the next time a rig is drawn
        saved = dict(_scmk_auto_saved())
        saved.pop(_scmk_auto_key(), None)
        persistent.scmk_g_quality_auto = saved
        rates = dict(_scmk_auto_rates())
        rates.pop(_scmk_auto_key(), None)
        persistent.scmk_g_quality_auto_rate = rates
        SCMK_MOTION_AUTO["tier"] = None
        SCMK_AUTO.update(m=None, w=None, last=None, dropped=False)
        scmk.log("animation quality: measured again from the next scene on a rig")

    def scmk_auto_frame(frame_time):
        # a rig drawn in the frame Ren'Py started at frame_time (each layer calls this; one frame counts once)
        if scmk_get("scmk_g_quality", "auto") in SCMK_TIER_KNOBS:
            return
        target = scmk_auto_target()
        if SCMK_AUTO.get("target") != target:
            # the rate to reach changed (the player's frame cap, another screen): its own pick, measured afresh
            if SCMK_AUTO.get("target") is not None:
                scmk.log("animation quality: the frame rate to reach is {} now".format(target))
            SCMK_AUTO.update(target=target, key=None, m=None, w=None, dropped=False)
            SCMK_MOTION_AUTO["tier"] = None
        last, SCMK_AUTO["last"] = SCMK_AUTO["last"], frame_time
        if last is None or frame_time <= last:
            return
        dt = frame_time - last
        if dt > 0.5:                       # a pause (a menu, a load): not a frame of the scene
            return
        key = _scmk_auto_key()
        saved = _scmk_auto_saved()
        if SCMK_AUTO["m"] is None and _scmk_auto_pick(key) in SCMK_TIER_KNOBS:
            if SCMK_AUTO.get("dropped"):              # one tier lower for the session, once
                return
            w = SCMK_AUTO["w"]
            if w is None:
                w = SCMK_AUTO["w"] = SCMKAutoQuality(scmk_auto_target(), rate=_scmk_auto_rates().get(key))
            if w.watch(dt):
                now = _scmk_motion_quality()
                i = SCMK_TIERS.index(now)
                SCMK_AUTO["dropped"] = True
                if i > 0:
                    SCMK_MOTION_AUTO["tier"] = SCMK_TIERS[i - 1]
                    scmk.log("animation quality: too slow on {} for 5 s, {} for this session".format(
                        now, SCMK_TIERS[i - 1]))
            return
        m = SCMK_AUTO["m"]
        if m is None:
            m = SCMK_AUTO["m"] = SCMKAutoQuality(scmk_auto_target())
            scmk.log("animation quality: measuring this PC ({}, target {} fps)".format(key, m.target))
            if not SCMK_AUTO["told"]:
                SCMK_AUTO["told"] = True
                try:
                    renpy.notify(scmk_t("g_q_finding"))
                except Exception:
                    pass
        last = m.last
        m.feed(dt)
        SCMK_MOTION_AUTO["tier"] = m.tier
        if m.last is not last:
            tier, fps, p95 = m.last
            if m.base is not None and m.last[0] == "light" and m.tier != "light":
                scmk.log("animation quality: light gave {:.0f} fps, 95% of frames within {:.1f} ms: the pace to keep "
                         "is {:.0f} fps, {:.1f} ms (screen {:.0f} fps)".format(fps, p95 * 1000.0, m.rate,
                                                                              m.p95 * 1000.0, m.target))
            else:
                scmk.log("animation quality: {} gave {:.0f} fps, 95% of frames within {:.1f} ms (to keep {:.0f} fps, "
                         "{:.1f} ms)".format(tier, fps, p95 * 1000.0, 0.95 * m.rate, m.p95 * 1000.0))
        if m.done:
            saved = dict(saved)
            saved[key] = m.tier
            persistent.scmk_g_quality_auto = saved
            rates = dict(_scmk_auto_rates())
            rates[key] = m.rate
            persistent.scmk_g_quality_auto_rate = rates
            SCMK_AUTO["m"] = None
            scmk.log("animation quality: {} for this PC".format(m.tier))

    def _scmk_frame_time():
        try:
            return renpy.display.interface.frame_time or None
        except Exception:
            return None

    def _scmk_auto_tick():
        # from a rig layer drawn: a rig is on screen in this frame (the probe then times the screen for Auto)
        SCMK_AUTO["seen"] = _scmk_frame_time()

    class _SCMKAutoProbe(renpy.Displayable):
        # an empty overlay that times the screen's frames for Auto: drawn every frame while a rig has been drawn in
        # the last half second and Auto has something to measure or watch; otherwise it looks twice a second
        def render(self, width, height, st, at):
            now, seen = _scmk_frame_time(), SCMK_AUTO.get("seen")
            if now and seen and now - seen < 0.5 and scmk_get("scmk_g_quality", "auto") not in SCMK_TIER_KNOBS:
                scmk_auto_frame(now)
                renpy.redraw(self, 0)
            else:
                SCMK_AUTO["last"] = None
                renpy.redraw(self, 0.5)
            return renpy.display.render.Render(0, 0)

    SCMK_AUTO_PROBE = _SCMKAutoProbe()
    try:
        config.overlay_screens.append("scmk_auto_probe")
    except Exception:
        pass

    def _scmk_motion_knobs_now(tier=None):
        # the tier's row itself (not a copy): for the kit's own reading each frame
        tier = tier or _scmk_motion_quality()
        row = SCMK_TIER_KNOBS.get(tier)
        if row is None:
            raise ValueError("no quality tier {} (one of {})".format(tier, ", ".join(SCMK_TIERS)))
        return row

    _SCMK_PLAIN_MOVES = frozenset(("xoffset", "yoffset"))

    def _scmk_motion_plain(d, st=0, at=0):
        # looks through what only picks or moves a picture, down to the picture itself
        disp = renpy.display
        image = getattr(disp, "image", None)
        images = getattr(image, "images", {})
        ref_cls = getattr(image, "ImageReference", ())
        dd_cls = getattr(getattr(disp, "layout", None), "DynamicDisplayable", ())
        pos_cls = getattr(getattr(disp, "layout", None), "Position", ())
        tf = getattr(disp, "transform", None)
        tr_cls, atl_cls = getattr(tf, "Transform", ()), getattr(tf, "ATLTransform", ())
        anim_cls = getattr(getattr(disp, "anim", None), "TransitionAnimation", ())
        img_cls = disp.im.Image
        for _ in range(32):                                  # a switch that shows itself: given up on
            if isinstance(d, str):
                if not d or d[0] == "#" or "[" in d:
                    return d
                if "." in d:
                    return img_cls(d)
                nxt = images.get(tuple(d.split()))
            elif isinstance(d, img_cls):
                return d
            elif ref_cls and isinstance(d, ref_cls):
                nxt = images.get(tuple(d.name))
            elif dd_cls and isinstance(d, dd_cls):
                try:
                    nxt = d.function(st, at, *d.args, **d.kwargs)[0]
                except Exception:
                    return d
            elif pos_cls and isinstance(d, pos_cls):
                # a Position that places nothing (a loop's wrapper): its child
                try:
                    placement = d.get_placement()
                except Exception:
                    return d
                if any(v not in (None, 0, False) for v in placement):
                    return d
                nxt = d.child
            elif tr_cls and isinstance(d, tr_cls):
                if set(getattr(d, "kwargs", None) or ()) - _SCMK_PLAIN_MOVES:
                    return d
                if atl_cls and isinstance(d, atl_cls):
                    statements = getattr(getattr(d, "atl", None), "statements", None)
                    if not statements or any(type(x).__name__ != "RawFunction" for x in statements):
                        return d
                nxt = d.child
            elif anim_cls and isinstance(d, anim_cls):
                # an Animation with no transitions (a blink): the picture it shows now, as Ren'Py works it out
                try:
                    if any(x is not None for x in d.transitions):
                        return d
                    t = (at if d.anim_timebase else st) % sum(d.delays)
                    nxt = None
                    for pic, delay in zip(d.images, d.delays):
                        if t < delay:
                            nxt = pic
                            break
                        t -= delay
                except Exception:
                    return d
            else:
                return d
            if nxt is None:
                return d
            d = nxt
        return d

    class SCMKMotion(object):
        Clock = SCMKClock

        def plain(self, d, st=0, at=0):
            return _scmk_motion_plain(d, st, at)

        def quality(self):
            return _scmk_motion_quality()

        def knobs(self, tier=None):
            return dict(_scmk_motion_knobs_now(tier))

        def frames(self, paths, fps=None, mode="loop", clock=None, time=None):
            return _scmk_motion_frames(paths, fps, mode, clock, time)

        def once_done(self, d):
            p = _scmk_motion_player(d)
            return bool(p is not None and p.done)

        def slide(self, moving, static, dx, clock, mask=None, dy=(0, 0), hold=None, size=None):
            return _scmk_motion_slide(moving, static, dx, clock, mask, dy, hold, size)

    SCMKKit.motion = SCMKMotion()

# the probe that times the screen for Auto (scmk.motion.quality): empty, see _SCMKAutoProbe
screen scmk_auto_probe():
    add SCMK_AUTO_PROBE
