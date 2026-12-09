#=============================================================================
# scmk_69_sound.rpy  (SC Mod Kit)
#=============================================================================
#
# One sound loop on a clock: a scene's sounds in step with its strokes (Gallery Motion's viewer sound, made general).
# General: it names no sound of the game; the mod gives a function that finds a sound's file by its key.
#
#   LOOP = scmk.sound.Loop(CLOCK, resolve)          resolve(key) -> a file, or None
#   LOOP.play({"stroke": "sex.jerk", "breath": "sex.breath", "moan": lambda: "sex.moan_low", "moan_every": 3})
#   LOOP.stop()
#
# Only one loop plays at a time: playing one stops any other. Five channels of the kit's own, on the sfx mixer (the
# player's sound volume applies). The loops live outside saves (NoRollback), and the screen that ticks them holds
# nothing.
## api-section: Sound
## api: scmk.sound
## Sound in step with a clock: `Loop` below.
## api: scmk.sound.Loop(clock, resolve, at=0.5) -> loop
## A scene's sounds in step with a clock's strokes. `resolve(key)` gives a sound's file for a key, or None (SC mods give the game's `sfx_manager.resolve`). `at`: where in the first half of a stroke its sound starts (0 the start, 1 the deepest point). Only one loop plays at a time: `play` on one stops any other.
## api: loop.play(plan)
## Starts the loop, or changes what it plays. `"quiet"`: the game's own channels each part waits for while they play (`{"stroke": ("sfx_action",), "breath": ("sfx_breath",), "moan": ("sfx_reaction",)}`), so the game's one-off sounds aren't doubled. `plan`: `"stroke"` (a key, once a stroke, two channels taking turns so one doesn't cut the last off), `"around"` (a key, quieter, once a stroke: other members), `"breath"` (a key, one after another, `"breath_gap"` seconds apart, at `"breath_volume"`), `"moan"` (a function giving a key) every `"moan_every"` strokes when the last moan is over. Leave out what it shouldn't play.
## api: loop.stop(fade=0.15)
## Stops every sound of the loop, fading out over `fade` seconds.
## api: loop.playing
## True while the loop plays.

init -880 python:

    import time as _scmk_sound_time

    SCMK_SOUND_CHANNELS = ("scmk_sfx_a", "scmk_sfx_b", "scmk_sfx_c", "scmk_sfx_d", "scmk_sfx_e")
    SCMK_SOUND_VOLUME = {"stroke": 0.85, "around": 0.45}

    for _scmk_ch in SCMK_SOUND_CHANNELS:
        renpy.music.register_channel(_scmk_ch, mixer="sfx", loop=False)

    class _SCMKSoundState(NoRollback):
        # the loop playing now (out of saves: a loop holds its mod's functions)
        def __init__(self):
            self.current = None

    SCMK_SOUND = _SCMKSoundState()

    def _scmk_sound_ticks():
        cur = SCMK_SOUND.current
        if cur is None:
            renpy.hide_screen("scmk_sound_tick")
            return
        cur.tick()

    class SCMKSoundLoop(NoRollback):
        def __init__(self, clock, resolve, at=0.5):
            self.clock, self.resolve, self.at = clock, resolve, float(at)
            self.plan, self.playing = None, False
            self._cycle, self._count, self._idle_since, self._missing = -1, 0, None, set()
            self._breathed = False

        def _now(self):
            return getattr(self.clock, "_time", _scmk_sound_time.time)()

        def _play(self, key, channel, volume):
            try:
                path = self.resolve(key)
            except Exception:
                path = None
            if path is None:
                if key not in self._missing:
                    self._missing.add(key)
                    scmk.log("sound loop: no file for {}".format(key))
                return
            renpy.music.play(path, channel=channel, loop=False, relative_volume=volume)

        def play(self, plan):
            other = SCMK_SOUND.current
            if other is not None and other is not self:
                other.stop()
            self.plan = dict(plan or {})
            if self.playing and SCMK_SOUND.current is self:
                # the same loop goes on with the new plan; its tick screen again if it went (a replay that ended)
                if not renpy.get_screen("scmk_sound_tick"):
                    renpy.show_screen("scmk_sound_tick")
                return
            self._cycle, self._count, self._idle_since, self._breathed = -1, 0, None, False
            self.playing = True
            SCMK_SOUND.current = self
            renpy.show_screen("scmk_sound_tick")

        def stop(self, fade=0.15):
            for ch in SCMK_SOUND_CHANNELS:
                try:
                    renpy.music.stop(channel=ch, fadeout=fade)
                except Exception:
                    pass
            self.playing = False
            if SCMK_SOUND.current is self:
                SCMK_SOUND.current = None
                renpy.hide_screen("scmk_sound_tick")

        def _quiet(self, part):
            # a channel of the game's that this part waits for (plan["quiet"]: {part: (channel, ...)})
            for ch in (self.plan.get("quiet") or {}).get(part, ()):
                try:
                    if renpy.music.get_playing(channel=ch):
                        return True
                except Exception:
                    pass
            return False

        def tick(self):
            plan = self.plan
            if not self.playing or not plan:
                return
            try:
                t = self.clock.t()
                cyc = self.clock.period
                n = int(t // cyc)
                if n != self._cycle and (t - n * cyc) >= self.at * cyc / 2.0:
                    self._cycle = n
                    self._count += 1
                    quiet = self._quiet("stroke")             # the game's own one-off plays: this stroke is silent
                    if plan.get("stroke") and not quiet:
                        ch = SCMK_SOUND_CHANNELS[(self._count - 1) % 2]
                        self._play(plan["stroke"], ch, SCMK_SOUND_VOLUME["stroke"])
                    if plan.get("around") and not quiet:
                        self._play(plan["around"], SCMK_SOUND_CHANNELS[2], SCMK_SOUND_VOLUME["around"])
                    every = int(plan.get("moan_every") or 0)
                    if (plan.get("moan") and every > 0 and self._count % every == 0
                            and not renpy.music.get_playing(channel=SCMK_SOUND_CHANNELS[4]) and not self._quiet("moan")):
                        key = plan["moan"]()
                        if key:
                            self._play(key, SCMK_SOUND_CHANNELS[4], 1.0)
                if plan.get("breath"):
                    now = self._now()
                    vol = float(plan.get("breath_volume", 1.0))
                    if renpy.music.get_playing(channel=SCMK_SOUND_CHANNELS[3]) or self._quiet("breath"):
                        self._idle_since = None                  # its own breath, or the game's, still going
                    elif not self._breathed:                     # the first breath at once
                        self._play(plan["breath"], SCMK_SOUND_CHANNELS[3], vol)
                        self._breathed = True
                    else:                                        # the next one the gap after the last ended
                        if self._idle_since is None:
                            self._idle_since = now
                        if now - self._idle_since >= float(plan.get("breath_gap") or 0.0):
                            self._play(plan["breath"], SCMK_SOUND_CHANNELS[3], vol)
                            self._idle_since = None
            except Exception as e:
                scmk.log("sound loop failed: {}".format(e))

    class SCMKSound(object):
        Loop = SCMKSoundLoop

    SCMKKit.sound = SCMKSound()

# ticks the loop playing now (shown while one plays); it holds no variables, so nothing of a mod goes in a save
screen scmk_sound_tick():
    timer 0.05 repeat True action Function(_scmk_sound_ticks, _update_screens=False)
