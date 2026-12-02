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
## api: scmk.motion.plain(d, st=0, at=0) -> displayable
## The picture under `d`'s wrappers, as a plain image where it can be (Ren'Py's fast way to draw a picture, with no off-screen copy each frame): a path, an image name, a ConditionSwitch or other DynamicDisplayable (its function is called with `st` and `at`, 0 if not given), and a Transform or ATL transform that only moves it (`xoffset`, `yoffset`, a `function`) are looked through. Anything else, or anything that fails, comes back as it was (still drawn, the slower way). For a rig, whose bones do the moving.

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

    _SCMK_PLAIN_MOVES = frozenset(("xoffset", "yoffset"))

    def _scmk_motion_plain(d, st=0, at=0):
        # looks through what only picks or moves a picture, down to the picture itself
        disp = renpy.display
        image = getattr(disp, "image", None)
        images = getattr(image, "images", {})
        ref_cls = getattr(image, "ImageReference", ())
        dd_cls = getattr(getattr(disp, "layout", None), "DynamicDisplayable", ())
        tf = getattr(disp, "transform", None)
        tr_cls, atl_cls = getattr(tf, "Transform", ()), getattr(tf, "ATLTransform", ())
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
            elif tr_cls and isinstance(d, tr_cls):
                if set(getattr(d, "kwargs", None) or ()) - _SCMK_PLAIN_MOVES:
                    return d
                if atl_cls and isinstance(d, atl_cls):
                    statements = getattr(getattr(d, "atl", None), "statements", None)
                    if not statements or any(type(x).__name__ != "RawFunction" for x in statements):
                        return d
                nxt = d.child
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

        def frames(self, paths, fps=None, mode="loop", clock=None, time=None):
            return _scmk_motion_frames(paths, fps, mode, clock, time)

        def once_done(self, d):
            p = _scmk_motion_player(d)
            return bool(p is not None and p.done)

        def slide(self, moving, static, dx, clock, mask=None, dy=(0, 0), hold=None, size=None):
            return _scmk_motion_slide(moving, static, dx, clock, mask, dy, hold, size)

    SCMKKit.motion = SCMKMotion()
