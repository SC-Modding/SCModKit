#=============================================================================
# scmk_67_rig.rpy  (SC Mod Kit)
#=============================================================================
#
# A rig player: a picture bent by a skeleton, on the graphics card. The skeleton is a Spine-style JSON file (bones,
# their parents, translate and rotate keys); the skin says how far each bone's pull reaches (a centre and a radius
# per bone). Each point of the picture follows the bones near it, weighted as a Gaussian of the distance, the first
# bone of the skin holding everything else (its floor). Other pictures ride one bone rigidly (a face, a hand: they
# can change while it plays), or bend with the same skin (a layer drawn on the body).
#
#   RIG = scmk.motion.rig(MYMOD.asset("rig/skeleton.json"), MYMOD.asset("rig/skin.json"), mod=MYMOD)
#   if RIG:                                                     None: files wrong or no shaders; show the old pictures
#       d = RIG.displayable("body.png", parts={"neck": lambda: current_face()}, clock=CLOCK, fallback=old_scene)
#
# General: it names no scene and no picture of the game. Spine-style, not Spine: no meshes, slots, scale, shear,
# constraints or bezier curves (those keys play straight); one picture size for the whole rig.

## api-section: Motion
## api: scmk.motion.rig(skeleton_path, skin_path, mod=None) -> Rig or None
## A rig (a picture bent by a skeleton, on the graphics card) from two files: `skeleton_path` (Spine-style JSON: `bones` with `name`, `parent`, `x`, `y`, `rotation`; `animations` with `translate` and `rotate` keys, straight or `"curve": "stepped"`) and `skin_path` (`size` [w, h] of the picture, `skin` {bone: [x, y, radius]} in the picture's pixels, the first bone holding what no other reaches, `root_floor` its least pull, 0.02 if left out, `pin` {"left"/"right"/"top"/"bottom": pixels} for a picture cut off by the screen's edge (the bending fades out over that many pixels, so the edge never moves), and `deep` if the deepest moment isn't where the skin moves furthest). The skeleton's origin is the picture's centre, y up as in Spine. None, with one line in `mod`'s log (the kit's if no mod), when a file is missing or wrong or the game can't draw shaders: show your old pictures then. Make it at init.
## api: Rig.pose(t, anim=None, amount=1.0) -> dict
## Each bone's skin matrix at `t` seconds into `anim` (the first animation if not given), looping, the animation's moves times `amount` (0 none, 1 as made: a force setting): {bone: (a, b, c, d, tx, ty)}, a point (x, y) of the picture goes to (a x + b y + tx, c x + d y + ty), y down.
## api: Rig.at(pose, x, y) -> (x, y)
## Where the picture's point (x, y) is in `pose`, weighted as the graphics card does: to put something on a spot of the bent picture.
## api: Rig.displayable(picture, parts=None, overlays=None, clock=None, hold=None, anim=None, extra=None, fallback=None, amount=1.0) -> displayable
## The picture bent by the rig, playing. `parts`: {bone: picture or function} riding one bone rigidly; a function is asked again each frame, so a face the game changes keeps riding. `overlays`: [picture or function] bent by the same skin (a function may give None: not drawn). `clock`: a `scmk.motion.Clock`, the animation then takes one stroke and stays in step with the clock's other parts (without one it plays from when it's shown). `hold`: a function; while it gives True the pose stays at the deepest moment. `extra`: a function(pose) giving more pictures on top, each frame. `fallback`: what to show if the renderer turns out to have no shaders. `amount`: as in `pose`, a number or a function asked each frame. Every picture is the rig's size.
## api: Rig.skinned(picture, pose) -> displayable
## One picture bent by the skin in `pose` (for layers you put together yourself in `extra`).
## api: Rig.rigid(picture, matrix) -> displayable
## One picture moved by one bone's matrix from a pose.

init -880 python:

    import json as _scmk_rig_json
    import math as _scmk_rig_math
    import types as _scmk_rig_types
    import functools as _scmk_rig_functools
    import builtins as _scmk_rig_builtins

    # JSON gives plain lists and dicts; in the store, list and dict are Ren'Py's revertable kinds
    _SCMK_RIG_LIST, _SCMK_RIG_DICT = _scmk_rig_builtins.list, _scmk_rig_builtins.dict

    SCMK_RIG_MAX_BONES = 24              # bones in a skin: three uniforms each, kept under what small cards allow
    _SCMK_RIG_SHADERS = set()            # shaders registered (one skin shader per bone count)

    # ---- 2x3 affines (a, b, c, d, tx, ty): x' = a x + b y + tx, y' = c x + d y + ty ----------------------------
    def _scmk_rig_mul(A, B):
        a, b, c, d, tx, ty = A
        e, f, g, h, ux, uy = B
        return (a * e + b * g, a * f + b * h, c * e + d * g, c * f + d * h, a * ux + b * uy + tx, c * ux + d * uy + ty)

    def _scmk_rig_inv(A):
        a, b, c, d, tx, ty = A
        det = a * d - b * c
        return (d / det, -b / det, -c / det, a / det, (b * ty - d * tx) / det, (c * tx - a * ty) / det)

    def _scmk_rig_local(x, y, deg):
        # Spine's bone: move to (x, y), turn counter-clockwise (y up)
        r = _scmk_rig_math.radians(deg)
        c, s = _scmk_rig_math.cos(r), _scmk_rig_math.sin(r)
        return (c, -s, s, c, float(x), float(y))

    def _scmk_rig_apply(m, x, y):
        a, b, c, d, tx, ty = m
        return a * x + b * y + tx, c * x + d * y + ty

    # ---- keys ------------------------------------------------------------------------------------------------
    def _scmk_rig_sample(keys, t, fields):
        def val(k, f):
            v = k.get(f)
            if v is None and f == "value":
                v = k.get("angle")                      # Spine 3's name for it
            return float(v or 0.0)
        if t <= keys[0].get("time", 0.0):
            return [val(keys[0], f) for f in fields]
        for a, b in zip(keys, keys[1:]):
            ta, tb = a.get("time", 0.0), b.get("time", 0.0)
            if ta <= t < tb:
                if a.get("curve") == "stepped":
                    return [val(a, f) for f in fields]
                k = (t - ta) / (tb - ta)
                return [val(a, f) + (val(b, f) - val(a, f)) * k for f in fields]
        return [val(keys[-1], f) for f in fields]

    # ---- the shaders -----------------------------------------------------------------------------------------
    def _scmk_rig_skin_shader(n):
        # the skin's weights for n bones; the same sums as Rig.at
        var = "attribute vec4 a_position;\nuniform float u_floor;\nuniform vec4 u_pin;\nuniform vec2 u_size;\n"
        code = "vec2 p = a_position.xy;\nvec2 acc = vec2(0.0);\nfloat tot = 0.0;\nfloat w;\nvec2 d;\n"
        for i in range(n):
            var += "uniform vec4 u_m{0};\nuniform vec2 u_t{0};\nuniform vec3 u_c{0};\n".format(i)
            code += "d = p - u_c{0}.xy;\nw = exp(-dot(d, d) / (u_c{0}.z * u_c{0}.z));\n".format(i)
            if i == 0:
                code += "w = max(w, u_floor);\n"
            code += "acc += w * (mat2(u_m{0}.xy, u_m{0}.zw) * p + u_t{0});\ntot += w;\n".format(i)
        # pinned edges (left, right, top, bottom; 0 = not pinned): the bending fades out toward them, as Rig.at
        code += ("float k = 1.0;\n"
                 "if (u_pin.x > 0.0) k *= smoothstep(0.0, u_pin.x, p.x);\n"
                 "if (u_pin.y > 0.0) k *= smoothstep(0.0, u_pin.y, u_size.x - p.x);\n"
                 "if (u_pin.z > 0.0) k *= smoothstep(0.0, u_pin.z, p.y);\n"
                 "if (u_pin.w > 0.0) k *= smoothstep(0.0, u_pin.w, u_size.y - p.y);\n"
                 "gl_Position = vec4(mix(p, acc / tot, k), gl_Position.z, gl_Position.w);\n")
        return var, code

    def _scmk_rig_smooth(width, d):
        # GLSL's smoothstep(0, width, d)
        if width <= 0:
            return 1.0
        t = min(max(d / width, 0.0), 1.0)
        return t * t * (3.0 - 2.0 * t)

    def _scmk_rig_shaders(n):
        # register what a rig of n skin bones needs; False if this Ren'Py can't
        if getattr(renpy.config, "gl2", True) is False:
            raise ValueError("the renderer has no shaders (gl2 is off)")
        reg = getattr(renpy, "register_shader", None)
        if reg is None:
            raise ValueError("this Ren'Py has no shaders")
        if "scmk.rig.rigid" not in _SCMK_RIG_SHADERS:
            reg("scmk.rig.rigid", variables="attribute vec4 a_position;\nuniform vec4 u_m;\nuniform vec2 u_t;\n",
                vertex_50="gl_Position = vec4(mat2(u_m.xy, u_m.zw) * a_position.xy + u_t, gl_Position.z, gl_Position.w);\n")
            _SCMK_RIG_SHADERS.add("scmk.rig.rigid")
        name = "scmk.rig.skin{}".format(n)
        if name not in _SCMK_RIG_SHADERS:
            var, code = _scmk_rig_skin_shader(n)
            reg(name, variables=var, vertex_50=code)
            _SCMK_RIG_SHADERS.add(name)
        return name

    def _scmk_rig_models():
        # can the renderer draw models? (known only once the game shows; yes if it can't tell)
        try:
            return renpy.get_renderer_info().get("models", True) is not False
        except Exception:
            return True

    def _scmk_rig_call(p):
        # a function (asked each frame) or a picture; Transforms are callable too, so check for functions only
        if isinstance(p, (_scmk_rig_types.FunctionType, _scmk_rig_types.MethodType, _scmk_rig_types.BuiltinFunctionType,
                          _scmk_rig_functools.partial)):
            return p()
        return p

    def _scmk_rig_num(v, what):
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            raise ValueError("{} is not a number".format(what))
        return float(v)

    # ---- the rig ---------------------------------------------------------------------------------------------
    class SCMKRig(object):
        def __init__(self, skeleton, skin):
            if not isinstance(skeleton, _SCMK_RIG_DICT) or not isinstance(skeleton.get("bones"), _SCMK_RIG_LIST) \
                    or not skeleton["bones"]:
                raise ValueError("the skeleton has no bones")
            if not isinstance(skin, _SCMK_RIG_DICT):
                raise ValueError("the skin is not a JSON object")
            size = skin.get("size")
            if not isinstance(size, _SCMK_RIG_LIST) or len(size) != 2:
                raise ValueError('the skin needs "size": [width, height]')
            # whole pixels: Ren'Py reads a float size as a fraction of the space given
            self.size = (int(round(_scmk_rig_num(size[0], "size"))), int(round(_scmk_rig_num(size[1], "size"))))
            if self.size[0] <= 0 or self.size[1] <= 0:
                raise ValueError("the skin's size is not above 0")
            w, h = self.size
            # Spine (origin at the picture's centre, y up) to the picture (y down) and back
            self._C = (1.0, 0.0, 0.0, -1.0, w / 2.0, h / 2.0)
            self._Ci = _scmk_rig_inv(self._C)

            self.bones, self.parent, self._setup, post = [], {}, {}, {}
            world = {}
            for b in skeleton["bones"]:
                n = b.get("name") if isinstance(b, _SCMK_RIG_DICT) else None
                if not n or n in self.parent:
                    raise ValueError("a bone has no name, or its name twice: {}".format(n))
                p = b.get("parent")
                if p is not None and p not in self.parent:
                    raise ValueError("bone {} comes before its parent {}".format(n, p))
                x, y = _scmk_rig_num(b.get("x", 0), n + " x"), _scmk_rig_num(b.get("y", 0), n + " y")
                rot = _scmk_rig_num(b.get("rotation", 0), n + " rotation")
                self.bones.append(n)
                self.parent[n] = p
                self._setup[n] = (x, y, rot)
                local = _scmk_rig_local(x, y, rot)
                world[n] = _scmk_rig_mul(world[p], local) if p else local
                post[n] = _scmk_rig_mul(_scmk_rig_inv(world[n]), self._Ci)
            self._post = post

            anims = skeleton.get("animations")
            if not isinstance(anims, _SCMK_RIG_DICT) or not anims:
                raise ValueError("the skeleton has no animations")
            self.anims, self.durations = {}, {}
            for name, a in anims.items():
                tl = (a or {}).get("bones", {}) if isinstance(a, _SCMK_RIG_DICT) else None
                if not isinstance(tl, _SCMK_RIG_DICT):
                    raise ValueError("animation {} has no bones".format(name))
                end = 0.0
                for bone, kinds in tl.items():
                    if bone not in self.parent:
                        raise ValueError("animation {} moves bone {}, which the skeleton doesn't have".format(name, bone))
                    for kind in ("translate", "rotate"):
                        keys = kinds.get(kind)
                        if keys is None:
                            continue
                        if not isinstance(keys, _SCMK_RIG_LIST) or not keys or not all(isinstance(k, _SCMK_RIG_DICT) for k in keys):
                            raise ValueError("{} {} of {} is not a list of keys".format(name, kind, bone))
                        end = max(end, max(_scmk_rig_num(k.get("time", 0), "a key's time") for k in keys))
                        # every number a key holds, checked now: a wrong one would fail on each frame drawn
                        fields = ("x", "y") if kind == "translate" else ("value", "angle")
                        for k in keys:
                            for f in fields:
                                if k.get(f) is not None:
                                    _scmk_rig_num(k[f], "{} {} of {}: {}".format(name, kind, bone, f))
                self.anims[name], self.durations[name] = tl, end
            self.anim = next(iter(anims))

            sk = skin.get("skin")
            if not isinstance(sk, _SCMK_RIG_DICT) or not sk:
                raise ValueError('the skin needs "skin": {bone: [x, y, radius]}')
            if len(sk) > SCMK_RIG_MAX_BONES:
                raise ValueError("the skin has {} bones, {} at most".format(len(sk), SCMK_RIG_MAX_BONES))
            self.skin = []
            for bone, v in sk.items():
                if bone not in self.parent:
                    raise ValueError("the skin names bone {}, which the skeleton doesn't have".format(bone))
                if not isinstance(v, _SCMK_RIG_LIST) or len(v) != 3:
                    raise ValueError("the skin of {} is not [x, y, radius]".format(bone))
                cx, cy, r = (_scmk_rig_num(x, "the skin of " + bone) for x in v)
                if r <= 0:
                    raise ValueError("the radius of {} is not above 0".format(bone))
                self.skin.append((bone, cx, cy, r))
            self.floor = _scmk_rig_num(skin.get("root_floor", 0.02), "root_floor")
            if self.floor <= 0:
                raise ValueError("root_floor is not above 0")
            pin = skin.get("pin", {})
            if not isinstance(pin, _SCMK_RIG_DICT):
                raise ValueError('"pin" is not {"left"/"right"/"top"/"bottom": pixels}')
            for side in pin:
                if side not in ("left", "right", "top", "bottom"):
                    raise ValueError('"pin" has {}, not left, right, top or bottom'.format(side))
            self.pin = tuple(_scmk_rig_num(pin.get(s, 0), "pin " + s) for s in ("left", "right", "top", "bottom"))
            if min(self.pin) < 0:
                raise ValueError('a "pin" width is below 0')
            self.data = skin
            self.shader = None
            deep = skin.get("deep")
            self.deep = _scmk_rig_num(deep, "deep") if deep is not None else self._furthest(self.anim)

        @property
        def duration(self):
            return self.durations[self.anim]

        def _furthest(self, anim):
            # the key time where the skin's bones move furthest from where they're drawn
            times = sorted(set(float(k.get("time", 0.0)) for kinds in self.anims[anim].values()
                               for keys in kinds.values() if isinstance(keys, _SCMK_RIG_LIST) for k in keys))
            best, best_t = -1.0, 0.0
            for t in times:
                pose = self.pose(t, anim)
                far = 0.0
                for bone, cx, cy, r in self.skin:
                    x, y = _scmk_rig_apply(pose[bone], cx, cy)
                    far += _scmk_rig_math.hypot(x - cx, y - cy)
                if far > best + 1e-9:
                    best, best_t = far, t
            return best_t

        def pose(self, t, anim=None, amount=1.0):
            # amount: the animation's moves scaled (0 none, 1 as made), the setup pose untouched
            anim = anim or self.anim
            if anim not in self.anims:
                raise ValueError("the rig has no animation {}".format(anim))
            tl, end = self.anims[anim], self.durations[anim]
            t = (t % end) if end > 0 else 0.0
            world, out = {}, {}
            for n in self.bones:
                x, y, rot = self._setup[n]
                kinds = tl.get(n, {})
                if kinds.get("translate"):
                    dx, dy = _scmk_rig_sample(kinds["translate"], t, ("x", "y"))
                    x, y = x + dx * amount, y + dy * amount
                if kinds.get("rotate"):
                    rot += _scmk_rig_sample(kinds["rotate"], t, ("value",))[0] * amount
                local = _scmk_rig_local(x, y, rot)
                p = self.parent[n]
                world[n] = _scmk_rig_mul(world[p], local) if p else local
                out[n] = _scmk_rig_mul(self._C, _scmk_rig_mul(world[n], self._post[n]))
            return out

        def at(self, pose, x, y):
            ax = ay = tot = 0.0
            for i, (bone, cx, cy, r) in enumerate(self.skin):
                w = _scmk_rig_math.exp(-((x - cx) ** 2 + (y - cy) ** 2) / (r * r))
                if i == 0:
                    w = max(w, self.floor)
                px, py = _scmk_rig_apply(pose[bone], x, y)
                ax += w * px
                ay += w * py
                tot += w
            (left, right, top, bottom), (sw, sh) = self.pin, self.size
            k = _scmk_rig_smooth(left, x) * _scmk_rig_smooth(right, sw - x) * \
                _scmk_rig_smooth(top, y) * _scmk_rig_smooth(bottom, sh - y)
            return x + (ax / tot - x) * k, y + (ay / tot - y) * k

        # ---- drawing -----------------------------------------------------------------------------------------
        def skinned(self, picture, pose, grid=(65, 37)):
            m = Model(self.size).texture(picture).grid_mesh(*grid)
            m.shader("renpy.texture").shader(self.shader)
            m.uniform("u_floor", self.floor).uniform("u_pin", self.pin)
            m.uniform("u_size", (float(self.size[0]), float(self.size[1])))
            for i, (bone, cx, cy, r) in enumerate(self.skin):
                a, b, c, d, tx, ty = pose[bone]
                m.uniform("u_m{}".format(i), (a, c, b, d)).uniform("u_t{}".format(i), (tx, ty))
                m.uniform("u_c{}".format(i), (cx, cy, r))
            return m

        def rigid(self, picture, matrix):
            a, b, c, d, tx, ty = matrix
            return Model(self.size).texture(picture).shader("renpy.texture").shader("scmk.rig.rigid") \
                .uniform("u_m", (a, c, b, d)).uniform("u_t", (tx, ty))

        def displayable(self, picture, parts=None, overlays=None, clock=None, hold=None, anim=None, extra=None,
                        fallback=None, amount=1.0):
            anim = anim or self.anim
            end = self.durations.get(anim)
            if end is None:
                raise ValueError("the rig has no animation {}".format(anim))
            parts = dict(parts or {})
            for bone in parts:
                if bone not in self.parent:
                    raise ValueError("a part rides bone {}, which the rig doesn't have".format(bone))
            overlays = list(overlays or [])
            rig = self

            def frame(st, at):
                if not _scmk_rig_models():
                    return (fallback if fallback is not None else Null()), None
                if hold is not None and hold():
                    t = rig.deep
                elif clock is not None:
                    t = clock.phase() * end
                else:
                    t = st
                pose = rig.pose(t, anim, _scmk_rig_call(amount))
                shown = [rig.skinned(_scmk_rig_call(picture), pose)]
                for bone, p in parts.items():
                    d = _scmk_rig_call(p)
                    if d is not None:
                        shown.append(rig.rigid(d, pose[bone]))
                for o in overlays:
                    d = _scmk_rig_call(o)
                    if d is not None:
                        shown.append(rig.skinned(d, pose))
                if extra is not None:
                    shown.extend(d for d in (extra(pose) or []) if d is not None)
                return Fixed(*shown, xysize=rig.size), 0
            return DynamicDisplayable(frame)

    def _scmk_motion_rig(skeleton_path, skin_path, mod=None):
        mod = mod or scmk.me
        try:
            texts = []
            for path in (skeleton_path, skin_path):
                if not mod.loadable(path):
                    raise ValueError("{} is not there".format(path))
                try:
                    texts.append(_scmk_rig_json.loads(mod.read(path).decode("utf-8-sig")))
                except ValueError as e:
                    raise ValueError("{} is not valid JSON: {}".format(path, e))
            rig = SCMKRig(texts[0], texts[1])
            try:
                rig.shader = _scmk_rig_shaders(len(rig.skin))
            except ValueError:
                raise
            except Exception as e:
                raise ValueError("the shaders couldn't be made: {}".format(e))
            return rig
        except Exception as e:
            mod.log("rig not used ({}): {}; the pictures show without it".format(skeleton_path, e))
            return None

    SCMKMotion.rig = lambda self, skeleton_path, skin_path, mod=None: _scmk_motion_rig(skeleton_path, skin_path, mod)
