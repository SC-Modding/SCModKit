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
## A rig (a picture bent by a skeleton, on the graphics card) from two files: `skeleton_path` (Spine-style JSON: `bones` with `name`, `parent`, `x`, `y`, `rotation`; `animations` with `translate` and `rotate` keys, straight or `"curve": "stepped"`) and `skin_path` (`size` [w, h] of the picture, `skin` {bone: [x, y, radius]} in the picture's pixels (a fourth number, the bone's strength, 1 if left out: 40 makes the points near it follow it almost alone, as a head must), the first bone holding what no other reaches, `root_floor` its least pull, 0.02 if left out, `dabs` {bone: [[x, y, radius, strength], ...]} for a bone's painting as soft circles added to its pull (SC Mod Studio's Paint makes them; 8 a bone and 32 a skin at most, each bone one with a circle in `skin`), `maps` (a file name beside the skin: each painted bone's painting at the points of the High, Ultra and Extreme grids, which those tiers draw it by instead of its dabs; SC Mod Studio writes it; a wrong one leaves the dabs, with one line in the log),`pin` {"left"/"right"/"top"/"bottom": pixels} for a picture cut off by the screen's edge (the bending fades out over that many pixels, so the edge never moves), `springs` {bone: {"follow": bone, "k": stiffness, "c": damping, "scale": [x, y], "lag": seconds}} for secondary motion: at Extreme the bone swings live on a damped spring behind the sideways move of the bone it follows (its keys below Extreme; make the keys with the same spring), `detail` [bone, ...] for skin bones a low quality tier may leave out (small moves: their points then follow the bones left), and `deep` if the deepest moment isn't where the skin moves furthest). The skeleton's origin is the picture's centre, y up as in Spine. None, with one line in `mod`'s log (the kit's if no mod), when a file is missing or wrong or the game can't draw shaders: show your old pictures then. Make it at init.
## api: Rig.pose(t, anim=None, amount=1.0, samples=240, smooth=None, springs=None) -> dict
## Each bone's skin matrix at `t` seconds into `anim` (the first animation if not given), looping, the animation's moves times `amount` (0 none, 1 as made: a force setting): {bone: (a, b, c, d, tx, ty)}, a point (x, y) of the picture goes to (a x + b y + tx, c x + d y + ty), y down. Read from tables of `samples` even steps a stroke, made once (None: from the keys themselves, exact; slower). The last pose is kept, so asking again for the same moment (every layer of one frame) costs nothing: don't change the dict it gives. `smooth`: curves through the keys instead of straight lines; `springs`: the skin's live springs; both as the quality tier says (Extreme) when not given.
## api: Rig.pose_mix(parts, amount=1.0, samples=240, smooth=None) -> dict
## Several animations at once, `parts` = `[(anim, t), ...]` (each its own time, looping): each one's moves from the setup pose (translate, rotate) added up, then one pose, as `pose` gives it. Two animations keying different bones move both; two keying one bone add up. No springs in a mix. Since 0.9.15.
## api: Rig.at(pose, x, y) -> (x, y)
## Where the picture's point (x, y) is in `pose`, weighted as the graphics card does: to put something on a spot of the bent picture.
## api: Rig.displayable(picture, parts=None, overlays=None, clock=None, hold=None, anim=None, extra=None, fallback=None, amount=1.0, redraw=None) -> displayable
## The picture bent by the rig, playing. `parts`: {bone: picture or function} riding one bone rigidly; a function is asked again each frame, so a face the game changes keeps riding. `overlays`: [picture or function] bent by the same skin (a function may give None: not drawn). `clock`: a `scmk.motion.Clock`, the animation then takes one stroke and stays in step with the clock's other parts (without one it plays from when it's shown). `hold`: a function; while it gives True the pose stays at the deepest moment, and nothing is redrawn until the game's next interaction. `extra`: a function(pose) giving more pictures on top, each frame. `fallback`: what to show if the renderer turns out to have no shaders. `amount`: as in `pose`, a number or a function asked each frame. `redraw`: seconds between frames (0: every frame the screen draws; the quality tier's rate if not given). Every picture is the rig's size.
## api: Rig.skinned(picture, pose, grid=None) -> layer
## One picture bent by the skin in `pose` (for layers you put together yourself in `extra`): a displayable that keeps its mesh. Keep it and call `layer.set_pose(pose)` each frame (and `layer.set_picture(picture)` when the picture changes): that's much cheaper than a new one each frame. `grid`: the mesh's points across and down (the quality tier's if not given). The layer follows the tier: its mesh and the skin's bones drawn change when the tier does.
## api: Rig.rigid(picture, matrix) -> displayable
## One picture moved by one bone's matrix from a pose (a Transform with that matrix).
## api: Rig.matrix(m) -> Matrix
## A bone's matrix from a pose as Ren'Py's `Matrix`, for a `matrixtransform` (with `matrixanchor=(0, 0)`): to move a Transform you keep, from its `function`, instead of making a new one each frame.

init -880 python:

    import base64 as _scmk_rig_base64
    import struct as _scmk_rig_struct
    import json as _scmk_rig_json
    import math as _scmk_rig_math
    import types as _scmk_rig_types
    import functools as _scmk_rig_functools
    import time as _scmk_rig_time
    import builtins as _scmk_rig_builtins

    # JSON gives plain lists and dicts; in the store, list and dict are Ren'Py's revertable kinds
    _SCMK_RIG_LIST, _SCMK_RIG_DICT = _scmk_rig_builtins.list, _scmk_rig_builtins.dict

    SCMK_RIG_MAX_BONES = 24              # bones in a skin: three uniforms each, kept under what small cards allow
    SCMK_RIG_BONE_DABS = 8               # dabs (1.3: a bone's painting as soft circles) a bone may have
    SCMK_RIG_MAX_DABS = 32               # and a skin: one uniform each, 24 x 3 + 32 + 3 under the 128 small cards have
    SCMK_RIG_MAP_BONES = 16              # bones a maps.json may hold (1.3): four vec4 attributes, under the 8 cards have
    _SCMK_RIG_SHADERS = set()            # shaders registered (one skin shader per bone count and dab layout)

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
    def _scmk_rig_sample(keys, t, fields, smooth=False):
        # the keys' value at t: straight between two keys, or (smooth) on a Catmull-Rom curve through them; a
        # stepped key holds until the next
        def val(k, f):
            v = k.get(f)
            if v is None and f == "value":
                v = k.get("angle")                      # Spine 3's name for it
            return float(v or 0.0)
        if t <= keys[0].get("time", 0.0):
            return [val(keys[0], f) for f in fields]
        for j in range(len(keys) - 1):
            a, b = keys[j], keys[j + 1]
            ta, tb = a.get("time", 0.0), b.get("time", 0.0)
            if ta <= t < tb:
                if a.get("curve") == "stepped":
                    return [val(a, f) for f in fields]
                u = (t - ta) / (tb - ta)
                if not smooth:
                    return [val(a, f) + (val(b, f) - val(a, f)) * u for f in fields]
                # a loop (the last key the same as the first) wraps round its seam: no kink where it starts again
                loop = len(keys) > 2 and all(val(keys[0], f) == val(keys[-1], f) for f in fields)
                if loop:
                    k0 = keys[j - 1] if j > 0 else keys[-2]
                    k3 = keys[j + 2] if j + 2 < len(keys) else keys[1]
                else:
                    k0, k3 = keys[max(j - 1, 0)], keys[min(j + 2, len(keys) - 1)]
                out = []
                for f in fields:
                    p0, p1, p2, p3 = val(k0, f), val(a, f), val(b, f), val(k3, f)
                    out.append(0.5 * (2 * p1 + (p2 - p0) * u + (2 * p0 - 5 * p1 + 4 * p2 - p3) * u * u +
                                      (3 * p1 - p0 - 3 * p2 + p3) * u * u * u))
                return out
        return [val(keys[-1], f) for f in fields]

    # ---- the shaders -----------------------------------------------------------------------------------------
    def _scmk_rig_skin_shader(n, layout=None, mapped=None):
        # the skin's weights for n bones; the same sums as Rig.at. layout: the dabs each bone has (None: none), their
        # uniforms u_d0, u_d1, ... counted over the bones in order, each added to its bone's pull. mapped (1.3): the
        # bones (their indices) drawn by their painting, its value at each point in the attributes a_m0 to a_m3
        # (bone q of them at a_m{q // 4}, x y z w), times 20: their circle and dabs aren't used
        layout = tuple(layout or (0,) * n)
        mapped = tuple(mapped or ())
        var = "attribute vec4 a_position;\nuniform float u_floor;\nuniform vec4 u_pin;\nuniform vec2 u_size;\n"
        for k in range((len(mapped) + 3) // 4):
            var += "attribute vec4 a_m{};\n".format(k)
        code = "vec2 p = a_position.xy;\nvec2 acc = vec2(0.0);\nfloat tot = 0.0;\nfloat w;\nvec2 d;\n"
        j = 0
        for i in range(n):
            var += "uniform vec4 u_m{0};\nuniform vec2 u_t{0};\n".format(i)
            if i in mapped:
                q = mapped.index(i)
                code += "w = a_m{}.{} * 20.0;\n".format(q // 4, "xyzw"[q % 4])
            else:
                var += "uniform vec4 u_c{0};\n".format(i)
                code += "d = p - u_c{0}.xy;\nw = exp(-dot(d, d) / (u_c{0}.z * u_c{0}.z)) * u_c{0}.w;\n".format(i)
            for _ in range(0 if i in mapped else layout[i]):
                var += "uniform vec4 u_d{0};\n".format(j)
                code += "d = p - u_d{0}.xy;\nw += exp(-dot(d, d) / (u_d{0}.z * u_d{0}.z)) * u_d{0}.w;\n".format(j)
                j += 1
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

    def _scmk_rig_shader_name(layout, mapped=()):
        # the skin shader's name for n bones (an int) or a dab layout (each bone's dabs), and the bones drawn by their
        # painting (1.3): as before when no dabs and none mapped
        layout = (0,) * layout if isinstance(layout, int) else tuple(layout)
        name = "scmk.rig.skin{}".format(len(layout))
        if any(layout):
            name += "_d" + "_".join(str(c) for c in layout)
        if mapped:
            name += "_m" + "_".join(str(i) for i in mapped)
        return name

    def _scmk_rig_shaders(layout, mapped=()):
        # register what a rig of n skin bones (or that dab layout, and those mapped bones) needs; False if this Ren'Py
        # can't
        if getattr(renpy.config, "gl2", True) is False:
            raise ValueError("the renderer has no shaders (gl2 is off)")
        reg = getattr(renpy, "register_shader", None)
        if reg is None:
            raise ValueError("this Ren'Py has no shaders")
        if "scmk.rig.rigid" not in _SCMK_RIG_SHADERS:
            reg("scmk.rig.rigid", variables="attribute vec4 a_position;\nuniform vec4 u_m;\nuniform vec2 u_t;\n",
                vertex_50="gl_Position = vec4(mat2(u_m.xy, u_m.zw) * a_position.xy + u_t, gl_Position.z, gl_Position.w);\n")
            _SCMK_RIG_SHADERS.add("scmk.rig.rigid")
        if "scmk.rig.slide" not in _SCMK_RIG_SHADERS:
            # a rig scene's sliding picture: moved by u_t, less and less toward the right edge (u_edge: from x0 it
            # moves less, from x1 not at all), so a picture running off the screen's edge keeps its edge there
            reg("scmk.rig.slide", variables="attribute vec4 a_position;\nuniform vec2 u_t;\nuniform vec2 u_edge;\n",
                vertex_50="float k = 1.0 - smoothstep(u_edge.x, u_edge.y, a_position.x);\n"
                          "gl_Position = vec4(a_position.xy + u_t * k, gl_Position.z, gl_Position.w);\n")
            _SCMK_RIG_SHADERS.add("scmk.rig.slide")
        layout = (0,) * layout if isinstance(layout, int) else tuple(layout)
        name = _scmk_rig_shader_name(layout, mapped)
        if name not in _SCMK_RIG_SHADERS:
            var, code = _scmk_rig_skin_shader(len(layout), layout, mapped)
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
        maps, maps_file, maps_path = {}, None, None    # (1.3) for a rig restored from a save made before maps
        meshes, mesh_file, mesh_path = {}, None, None  # (the mesh step) for one from a save made before meshes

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
            self.skin, self.strength = [], {}
            for bone, v in sk.items():
                if bone not in self.parent:
                    raise ValueError("the skin names bone {}, which the skeleton doesn't have".format(bone))
                if not isinstance(v, _SCMK_RIG_LIST) or len(v) not in (3, 4):
                    raise ValueError("the skin of {} is not [x, y, radius] or [x, y, radius, strength]".format(bone))
                nums = [_scmk_rig_num(x, "the skin of " + bone) for x in v]
                cx, cy, r = nums[:3]
                if r <= 0:
                    raise ValueError("the radius of {} is not above 0".format(bone))
                if len(nums) == 4 and nums[3] <= 0:
                    raise ValueError("the strength of {} is not above 0".format(bone))
                self.skin.append((bone, cx, cy, r))
                self.strength[bone] = nums[3] if len(nums) == 4 else 1.0
            # dabs (1.3): {bone: [[x, y, radius, strength], ...]}, a bone's painting as soft circles added to its pull
            dabs = skin.get("dabs", {})
            if not isinstance(dabs, _SCMK_RIG_DICT):
                raise ValueError('"dabs" is not {bone: [[x, y, radius, strength], ...]}')
            self.dabs, count = {}, 0
            for bone, ds in dabs.items():
                if bone not in sk:
                    raise ValueError('"dabs" names {}, which has no circle in "skin"'.format(bone))
                if not isinstance(ds, _SCMK_RIG_LIST) or len(ds) > SCMK_RIG_BONE_DABS:
                    raise ValueError('the dabs of {} are not a list of {} at most'.format(bone, SCMK_RIG_BONE_DABS))
                out = []
                for d in ds:
                    if not isinstance(d, _SCMK_RIG_LIST) or len(d) != 4:
                        raise ValueError("a dab of {} is not [x, y, radius, strength]".format(bone))
                    nums = tuple(_scmk_rig_num(x, "a dab of " + bone) for x in d)
                    if nums[2] <= 0 or nums[3] <= 0:
                        raise ValueError("a dab of {} has a radius or strength not above 0".format(bone))
                    out.append(nums)
                count += len(out)
                if out:
                    self.dabs[bone] = tuple(out)
            if count > SCMK_RIG_MAX_DABS:
                raise ValueError("the skin has {} dabs, {} at most".format(count, SCMK_RIG_MAX_DABS))
            # maps (1.3): the file named here holds each painted bone's value at the grids' points (read by the loader:
            # a wrong one leaves the rig on its dabs)
            maps_file = skin.get("maps")
            self.maps_file = maps_file if isinstance(maps_file, str) and maps_file else None
            self.maps = {}
            # the mesh step: the file named here holds a mesh a tier that follows the paintings (read by the loader: a
            # wrong one leaves the rig as before; an older kit ignores the key and draws its grid)
            mesh_file = skin.get("mesh")
            self.mesh_file = mesh_file if isinstance(mesh_file, str) and mesh_file else None
            self.meshes = {}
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
            detail = skin.get("detail", [])
            if not isinstance(detail, _SCMK_RIG_LIST) or not all(d in sk for d in detail):
                raise ValueError('"detail" is not a list of the skin\'s bones')
            if self.skin[0][0] in detail:
                raise ValueError('"detail" names the first bone, which holds the rest')
            self.detail = tuple(detail)
            springs = skin.get("springs", {})
            if not isinstance(springs, _SCMK_RIG_DICT):
                raise ValueError('"springs" is not {bone: {"follow": bone, "k": ..., "c": ..., "scale": [x, y]}}')
            self.springs = {}
            for bone, sp in springs.items():
                if bone not in self.parent or not isinstance(sp, _SCMK_RIG_DICT) or sp.get("follow") not in self.parent:
                    raise ValueError('"springs": {} or what it follows is not a bone of the skeleton'.format(bone))
                k, c = _scmk_rig_num(sp.get("k"), "springs k"), _scmk_rig_num(sp.get("c"), "springs c")
                scale, lag = sp.get("scale"), _scmk_rig_num(sp.get("lag", 0), "springs lag")
                if k <= 0 or c < 0 or lag < 0 or not isinstance(scale, _SCMK_RIG_LIST) or len(scale) != 2:
                    raise ValueError('"springs" of {}: k above 0, c and lag 0 or more, "scale": [x, y]'.format(bone))
                self.springs[bone] = (sp["follow"], k, c, tuple(_scmk_rig_num(v, "springs scale") for v in scale), lag)
            self._setup_world = world
            self._spring_state = {}          # anim -> {"now": real time, "S", "V", "X": {bone: ...}}
            self.spring_time = _scmk_rig_time.perf_counter      # steady: a change of the PC's clock moves nothing
            self._skins = {}                 # (max_bones, detail_bones) -> the skin drawn at that tier
            self.data = skin
            self.shader = None
            self.pose_calls = 0              # poses worked out (not from the cache), for tests
            self._tables = {}                # (anim, samples, smooth) -> {bone: (translate, rotate samples)}
            self._last = (None, None)        # the last pose asked for: (its key, the pose)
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
                pose = self.pose(t, anim, samples=None, smooth=False, springs=False)
                far = 0.0
                for bone, cx, cy, r in self.skin:
                    x, y = _scmk_rig_apply(pose[bone], cx, cy)
                    far += _scmk_rig_math.hypot(x - cx, y - cy)
                if far > best + 1e-9:
                    best, best_t = far, t
            return best_t

        def _table(self, anim, samples, smooth=False):
            # each moving bone's keys sampled at samples + 1 even steps over the stroke (made once, when first
            # asked for): a pose is then a lookup and a straight step between two samples
            key = (anim, samples, smooth)
            table = self._tables.get(key)
            if table is None:
                tl, end = self.anims[anim], self.durations[anim]
                times = [i * end / samples for i in range(samples + 1)]
                table = {}
                for n in self.bones:
                    kinds = tl.get(n, {})
                    tr = [_scmk_rig_sample(kinds["translate"], t, ("x", "y"), smooth) for t in times] \
                        if kinds.get("translate") else None
                    ro = [_scmk_rig_sample(kinds["rotate"], t, ("value",), smooth)[0] for t in times] \
                        if kinds.get("rotate") else None
                    if tr or ro:
                        table[n] = (tr, ro)
                self._tables[key] = table
            return table

        def _locals(self, t, anim, amount, samples, smooth):
            # each bone's (x, y, degrees) at t (already within the stroke), from the keys or the tables
            tl, end = self.anims[anim], self.durations[anim]
            table = None
            if samples and end > 0:
                table = self._table(anim, samples, smooth)
                f = t / end * samples
                i = min(int(f), samples - 1)
                w = f - i
            out = {}
            for n in self.bones:
                x, y, rot = self._setup[n]
                if table is not None:
                    tr, ro = table.get(n, (None, None))
                    if tr:
                        (ax, ay), (bx, by) = tr[i], tr[i + 1]
                        x, y = x + (ax + (bx - ax) * w) * amount, y + (ay + (by - ay) * w) * amount
                    if ro:
                        rot += (ro[i] + (ro[i + 1] - ro[i]) * w) * amount
                else:
                    kinds = tl.get(n, {})
                    if kinds.get("translate"):
                        dx, dy = _scmk_rig_sample(kinds["translate"], t, ("x", "y"), smooth)
                        x, y = x + dx * amount, y + dy * amount
                    if kinds.get("rotate"):
                        rot += _scmk_rig_sample(kinds["rotate"], t, ("value",), smooth)[0] * amount
                out[n] = (x, y, rot)
            return out

        def _worlds(self, locs):
            world = {}
            for n in self.bones:
                local = _scmk_rig_local(*locs[n])
                p = self.parent[n]
                world[n] = _scmk_rig_mul(world[p], local) if p else local
            return world

        def _follow_x(self, bone, world):
            # how far a bone has moved sideways from where it's set up, against the skeleton's first bone (the
            # body's own move, as the spike's spring followed it)
            root = self.bones[0]
            return (world[bone][4] - world[root][4]) - (self._setup_world[bone][4] - self._setup_world[root][4])

        def _spring_offsets(self, t, anim, amount, samples, smooth, locs):
            # Extreme's live secondary motion: each spring bone chases what it follows on a damped spring, stepped
            # in real seconds (so the speed and force of the stroke change how it swings), in steps of 1/240 of a
            # stroke as the baked keys were made. A real-time gap of over half a stroke (a load, a pause), or the
            # animation's clock jumping (a new scene, a restart: more than a quarter stroke, or six times what the
            # real time since could move it at the fastest speed), starts it again from the baked keys.
            end = self.durations[anim]
            targets, here = {}, {}
            worlds = {0.0: self._worlds(locs)}
            for bone, (follow, k, c, scale, lag) in self.springs.items():
                if lag not in worlds:
                    worlds[lag] = self._worlds(self._locals((t - lag) % end, anim, amount, samples, smooth))
                targets[bone] = self._follow_x(follow, worlds[lag])       # what the spring chases
                here[bone] = self._follow_x(follow, worlds[0.0])          # where it is now: the offset is from here
            now = self.spring_time()
            st = self._spring_state.get(anim)
            jumped = False
            if st is not None:
                moved = (t - st["t"]) % end
                moved = min(moved, end - moved)
                jumped = moved > max(end / 4.0, 6.0 * 2.0 * max(0.0, now - st["now"]))
            if st is None or jumped or not 0 <= now - st["now"] <= end / 2.0:
                st = self._spring_state[anim] = {"now": now, "t": t, "S": {}, "V": {}, "X": dict(targets)}
                tl = self.anims[anim]
                for bone, (follow, k, c, scale, lag) in self.springs.items():
                    keys = tl.get(bone, {}).get("translate")
                    baked = _scmk_rig_sample(keys, t, ("x",), smooth)[0] * amount if keys else 0.0
                    st["S"][bone] = here[bone] + (baked / scale[0] if scale[0] else 0.0)
                    st["V"][bone] = 0.0
            else:
                dt = now - st["now"]
                if dt > 0:
                    steps = max(1, int(_scmk_rig_math.ceil(dt / (end / 240.0))))
                    h = dt / steps
                    for bone, (follow, k, c, scale, lag) in self.springs.items():
                        x0, x1 = st["X"][bone], targets[bone]
                        s, v = st["S"][bone], st["V"][bone]
                        for j in range(1, steps + 1):
                            v += (k * (x0 + (x1 - x0) * j / float(steps) - s) - c * v) * h
                            s += v * h
                        st["S"][bone], st["V"][bone] = s, v
                st["now"], st["t"], st["X"] = now, t, dict(targets)
            out = {}
            for bone, (follow, k, c, scale, lag) in self.springs.items():
                d = st["S"][bone] - here[bone]
                out[bone] = (scale[0] * d, scale[1] * d)
            return out

        def pose(self, t, anim=None, amount=1.0, samples=240, smooth=None, springs=None):
            # amount: the animation's moves scaled (0 none, 1 as made), the setup pose untouched.
            # samples: from baked tables of that many samples a stroke (None: the keys themselves, exact).
            # smooth, springs: curves through the keys, the skin's live springs (None: as the quality tier says).
            # The last pose is kept: the layers of one frame all ask for the same one.
            anim = anim or self.anim
            if anim not in self.anims:
                raise ValueError("the rig has no animation {}".format(anim))
            end = self.durations[anim]
            t = (t % end) if end > 0 else 0.0
            if smooth is None or springs is None:
                row = _scmk_motion_knobs_now()
                smooth = row["smooth_keys"] if smooth is None else smooth
                springs = row["springs"] if springs is None else springs
            springs = bool(springs and self.springs and end > 0)
            key = (anim, round(t, 4), amount, samples, bool(smooth), springs)
            if self._last[0] == key:
                return self._last[1]
            self.pose_calls += 1
            locs = self._locals(t, anim, amount, samples, smooth)
            if springs:
                for bone, (dx, dy) in self._spring_offsets(t, anim, amount, samples, smooth, locs).items():
                    x, y, rot = self._setup[bone]
                    locs[bone] = (x + dx, y + dy, locs[bone][2])
            world = self._worlds(locs)
            out = {}
            for n in self.bones:
                out[n] = _scmk_rig_mul(self._C, _scmk_rig_mul(world[n], self._post[n]))
            self._last = (key, out)
            return out

        def pose_mix(self, parts, amount=1.0, samples=240, smooth=None):
            # several animations at once (parts: [(anim, t)], each its own time): each one's moves from the setup
            # pose (translate, rotate) added up, then one pose. No springs in a mix. The last pose is kept, as pose's.
            if smooth is None:
                smooth = _scmk_motion_knobs_now()["smooth_keys"]
            norm = []
            for anim, t in parts:
                if anim not in self.anims:
                    raise ValueError("the rig has no animation {}".format(anim))
                end = self.durations[anim]
                norm.append((anim, (t % end) if end > 0 else 0.0))
            key = ("mix", tuple((a, round(t, 4)) for a, t in norm), amount, samples, bool(smooth))
            if self._last[0] == key:
                return self._last[1]
            self.pose_calls += 1
            locs = dict(self._setup)
            for anim, t in norm:
                part = self._locals(t, anim, amount, samples, smooth)
                for n in self.bones:
                    x, y, rot = locs[n]
                    px, py, pr = part[n]
                    sx, sy, sr = self._setup[n]
                    locs[n] = (x + px - sx, y + py - sy, rot + pr - sr)
            world = self._worlds(locs)
            out = {}
            for n in self.bones:
                out[n] = _scmk_rig_mul(self._C, _scmk_rig_mul(world[n], self._post[n]))
            self._last = (key, out)
            return out

        def drawn_skin(self, tier=None):
            # the skin's bones drawn at a quality tier (now if not given): the "detail" bones left out where the
            # tier says so, then, over its bone count, the detail bones first and the last ones next; the first
            # bone (it holds what no other reaches) always stays
            row = _scmk_motion_knobs_now(tier)
            key = (row["max_bones"], row["detail_bones"])
            skin = self._skins.get(key)
            if skin is None:
                skin = [b for i, b in enumerate(self.skin)
                        if i == 0 or row["detail_bones"] or b[0] not in self.detail]
                extra = len(skin) - row["max_bones"]
                if extra > 0:
                    drop = [b for name in self.detail for b in skin[1:] if b[0] == name][:extra]   # as listed
                    drop += [b for b in skin[1:] if b not in drop][::-1][:extra - len(drop)]
                    skin = [b for b in skin if b not in drop]
                skin = self._skins[key] = tuple(skin)
            return skin

        def dab_layout(self, skin, mapped=()):
            # the dabs each of these skin bones has, in their order (none for a bone drawn by its painting, 1.3): picks
            # the skin shader
            return tuple(0 if i in mapped else len(self.dabs.get(b[0], ())) for i, b in enumerate(skin))

        # ---- maps (1.3): the painting's value at each point of a grid, from the rig's maps.json ------------------
        def set_maps(self, data):
            # the file's maps, checked; "" when fine, else why not (then no maps: the rig draws by its dabs)
            self.maps = {}
            try:
                if not isinstance(data, _SCMK_RIG_DICT) or data.get("format") != 1:
                    return 'it is not {"format": 1, ...}'
                size = data.get("size")
                if not isinstance(size, _SCMK_RIG_LIST) or len(size) != 2 or \
                        (int(round(_scmk_rig_num(size[0], "size"))), int(round(_scmk_rig_num(size[1], "size")))) != self.size:
                    return "its size is not the skin's ({} x {})".format(*self.size)
                grids = data.get("grids")
                if not isinstance(grids, _SCMK_RIG_DICT):
                    return 'it has no "grids"'
                maps, bones = {}, set()
                drawn = set("{}x{}".format(*row["grid"]) for row in SCMK_TIER_KNOBS.values() if row.get("paint_maps"))
                for key, by in grids.items():
                    if key not in drawn:
                        continue                         # a grid no tier here draws maps on (a later kit's): not read
                    cols, rows = (int(p) for p in key.split("x"))
                    if not isinstance(by, _SCMK_RIG_DICT):
                        return "grid {} is not {{bone: values}}".format(key)
                    maps[key] = {}
                    for bone, text in by.items():
                        if bone not in self.strength:
                            return "it names {}, which has no circle in the skin".format(bone)
                        values = _scmk_rig_base64.b64decode(text) if isinstance(text, str) else None
                        if values is None or len(values) != cols * rows:
                            return "{}'s values at {} are not {} bytes".format(bone, key, cols * rows)
                        maps[key][bone] = values
                        bones.add(bone)
                if len(bones) > SCMK_RIG_MAP_BONES:
                    return "it has {} bones, {} at most".format(len(bones), SCMK_RIG_MAP_BONES)
            except (ValueError, TypeError) as e:
                return str(e)
            self.maps = maps
            return ""

        # ---- the mesh step: a mesh a tier that follows the paintings, from the rig's mesh.json -------------------
        def set_mesh(self, data):
            # the file's meshes, checked; "" when fine, else why not (then no mesh: the rig draws as before)
            self.meshes = {}
            try:
                if not isinstance(data, _SCMK_RIG_DICT) or data.get("format") != 1:
                    return 'it is not {"format": 1, ...}'
                size = data.get("size")
                if not isinstance(size, _SCMK_RIG_LIST) or len(size) != 2 or \
                        (int(round(_scmk_rig_num(size[0], "size"))), int(round(_scmk_rig_num(size[1], "size")))) != self.size:
                    return "its size is not the skin's ({} x {})".format(*self.size)
                tiers = data.get("tiers")
                if not isinstance(tiers, _SCMK_RIG_DICT):
                    return 'it has no "tiers"'
                meshes = {}
                for tier, one in tiers.items():
                    if tier not in SCMK_TIER_KNOBS:
                        continue                         # a tier this kit doesn't have (a later kit's): not read
                    if not isinstance(one, _SCMK_RIG_DICT):
                        return "its {} mesh is not an object".format(tier)
                    # points: little-endian uint16 pairs in eighths of a pixel; triangles: uint16 (or uint32 with
                    # "index": 32) point indices, three a triangle
                    pb = _scmk_rig_base64.b64decode(one.get("points") or "")
                    tb = _scmk_rig_base64.b64decode(one.get("triangles") or "")
                    wide = one.get("index") == 32
                    if not pb or len(pb) % 4 or not tb or len(tb) % (12 if wide else 6):
                        return "its {} mesh is cut short".format(tier)
                    flat = _scmk_rig_struct.unpack("<{}H".format(len(pb) // 2), pb)
                    points = tuple(zip([v / 8.0 for v in flat[0::2]], [v / 8.0 for v in flat[1::2]]))
                    n = len(points)
                    if n > 65535:
                        return "its {} mesh has {} points, 65535 at most".format(tier, n)
                    idx = _scmk_rig_struct.unpack("<{}{}".format(len(tb) // (4 if wide else 2), "I" if wide else "H"), tb)
                    if max(idx) >= n:
                        return "its {} mesh names a point it doesn't have".format(tier)
                    tris = tuple(zip(idx[0::3], idx[1::3], idx[2::3]))
                    area = 0.0
                    for a, b, c in tris:
                        (ax, ay), (bx, by), (cx, cy) = points[a], points[b], points[c]
                        area += abs((bx - ax) * (cy - ay) - (by - ay) * (cx - ax)) / 2.0
                    if abs(area - self.size[0] * self.size[1]) > 0.01 * self.size[0] * self.size[1]:
                        return "its {} mesh doesn't cover the picture".format(tier)
                    bones = one.get("bones")
                    if not isinstance(bones, _SCMK_RIG_LIST) or len(bones) > SCMK_RIG_MAP_BONES or len(set(bones)) != len(bones):
                        return "its {} mesh has a wrong list of bones ({} at most)".format(tier, SCMK_RIG_MAP_BONES)
                    values = {}
                    for bone in bones:
                        if bone not in self.strength:
                            return "it names {}, which has no circle in the skin".format(bone)
                        text = (one.get("values") or {}).get(bone)
                        v = _scmk_rig_base64.b64decode(text) if isinstance(text, str) else None
                        if v is None or len(v) != n:
                            return "{}'s values in its {} mesh are not one a point".format(bone, tier)
                        values[bone] = v
                    meshes[tier] = (points, tris, tuple(bones), values, self._mesh_cells(points, tris))
            except (ValueError, TypeError, _scmk_rig_struct.error) as e:
                return str(e)
            self.meshes = meshes
            return ""

        def _mesh_cells(self, points, tris):
            # which triangles touch each of 32 x 32 cells over the picture: a point's triangle found among few
            w, h = self.size
            cells = {}
            for t, (a, b, c) in enumerate(tris):
                xs = (points[a][0], points[b][0], points[c][0])
                ys = (points[a][1], points[b][1], points[c][1])
                for i in range(max(0, int(min(xs) / w * 32)), min(31, int(max(xs) / w * 32)) + 1):
                    for j in range(max(0, int(min(ys) / h * 32)), min(31, int(max(ys) / h * 32)) + 1):
                        cells.setdefault((i, j), []).append(t)
            return cells

        def mesh_layout(self, skin, tier):
            # the skin bones (their indices) drawn by the tier's mesh values, the first 16 in skin order
            mesh = getattr(self, "meshes", {}).get(tier)
            if not mesh:
                return ()
            return tuple(i for i, b in enumerate(skin) if b[0] in mesh[3])[:SCMK_RIG_MAP_BONES]

        def mesh_value(self, tier, bone, x, y):
            # a painted bone's pull at (x, y) on the tier's mesh: straight between its triangle's three points
            points, tris, bones, values, cells = self.meshes[tier]
            w, h = self.size
            i, j = min(31, max(0, int(x / w * 32))), min(31, max(0, int(y / h * 32)))
            v = values[bone]
            best = None
            for t in cells.get((i, j), ()):
                a, b, c = tris[t]
                (ax, ay), (bx, by), (cx, cy) = points[a], points[b], points[c]
                den = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
                if den == 0:
                    continue
                la = ((by - cy) * (x - cx) + (cx - bx) * (y - cy)) / den
                lb = ((cy - ay) * (x - cx) + (ax - cx) * (y - cy)) / den
                lc = 1.0 - la - lb
                worst = min(la, lb, lc)
                if best is None or worst > best[0]:
                    best = (worst, la * v[a] + lb * v[b] + lc * v[c])
                if worst >= -1e-9:
                    break
            return (best[1] if best else 0.0) / 255.0 * 20.0

        def map_layout(self, skin, grid):
            # the skin bones (their indices) drawn by their painting on this grid, the first 16 in skin order
            by = self.maps.get("{}x{}".format(grid[0], grid[1]), {})
            return tuple(i for i, b in enumerate(skin) if b[0] in by)[:SCMK_RIG_MAP_BONES]

        def _map_value(self, values, grid, x, y):
            # a map's pull at (x, y): straight between the grid's points around it
            cols, rows = grid
            fx = min(max(x / float(self.size[0]) * (cols - 1), 0.0), cols - 1.0)
            fy = min(max(y / float(self.size[1]) * (rows - 1), 0.0), rows - 1.0)
            i, j = min(int(fx), cols - 2), min(int(fy), rows - 2)
            u, v = fx - i, fy - j
            a, b = values[j * cols + i], values[j * cols + i + 1]
            c, d = values[(j + 1) * cols + i], values[(j + 1) * cols + i + 1]
            return ((a * (1 - u) + b * u) * (1 - v) + (c * (1 - u) + d * u) * v) / 255.0 * 20.0

        def at(self, pose, x, y):
            ax = ay = tot = 0.0
            skin = self.drawn_skin()
            row = _scmk_motion_knobs_now()
            grid = row["grid"]
            tier = _scmk_rig_tier_of(row)
            meshed = tier in getattr(self, "meshes", {})
            mapped = self.mesh_layout(skin, tier) if meshed else self.map_layout(skin, grid) if row.get("paint_maps") else ()
            by = self.maps.get("{}x{}".format(grid[0], grid[1]), {})
            for i, (bone, cx, cy, r) in enumerate(skin):
                if i in mapped and meshed:
                    w = self.mesh_value(tier, bone, x, y)
                elif i in mapped:
                    w = self._map_value(by[bone], grid, x, y)
                else:
                    w = _scmk_rig_math.exp(-((x - cx) ** 2 + (y - cy) ** 2) / (r * r)) * self.strength[bone]
                    for dx, dy, dr, ds in self.dabs.get(bone, ()):
                        w += _scmk_rig_math.exp(-((x - dx) ** 2 + (y - dy) ** 2) / (dr * dr)) * ds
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
        def skinned(self, picture, pose, grid=None):
            layer = SCMKRigLayer(self, picture, grid)
            layer.set_pose(pose)
            return layer

        def matrix(self, m):
            # a bone's matrix from a pose as Ren'Py's Matrix: row-major 4x4, for matrixtransform
            a, b, c, d, tx, ty = m
            return Matrix([a, b, 0, tx, c, d, 0, ty, 0, 0, 1, 0, 0, 0, 0, 1])

        def rigid(self, picture, matrix):
            # Ren'Py's own matrix transform (no mesh of its own, no shader), origin top left
            return Transform(picture, matrixtransform=self.matrix(matrix), matrixanchor=(0, 0), xysize=self.size)

        def displayable(self, picture, parts=None, overlays=None, clock=None, hold=None, anim=None, extra=None,
                        fallback=None, amount=1.0, redraw=None):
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
            layers = {}                       # the bent layers, kept from frame to frame (and their meshes)

            def bent(slot, d, pose):
                layer = layers.get(slot)
                if layer is None:
                    layer = layers[slot] = rig.skinned(d, pose)
                else:
                    layer.set_picture(d)
                    layer.set_pose(pose)
                return layer

            def frame(st, at):
                if not _scmk_rig_models():
                    return (fallback if fallback is not None else Null()), None
                held = hold is not None and hold()
                if held:
                    t = rig.deep
                elif clock is not None:
                    t = clock.phase() * end
                else:
                    t = st
                row = _scmk_motion_knobs_now()
                force = clock.amount() if clock is not None and hasattr(clock, "amount") else 1.0
                pose = rig.pose(t, anim, _scmk_rig_call(amount) * force, samples=row["samples"])
                shown = [bent("picture", _scmk_rig_call(picture), pose)]
                for bone, p in parts.items():
                    d = _scmk_rig_call(p)
                    if d is not None:
                        shown.append(rig.rigid(d, pose[bone]))
                for i, o in enumerate(overlays):
                    d = _scmk_rig_call(o)
                    if d is not None:
                        shown.append(bent(i, d, pose))
                if extra is not None:
                    shown.extend(d for d in (extra(pose) or []) if d is not None)
                # held: no redraws until something changes (the game's next interaction asks again)
                if held:
                    delay = None
                elif redraw is not None:
                    delay = redraw
                else:
                    delay = 1.0 / row["rate"] if row["rate"] else 0
                return Fixed(*shown, xysize=rig.size), delay
            return DynamicDisplayable(frame)

    def _scmk_rig_redraw(d):
        # Ren'Py keeps a displayable's render from frame to frame; a kept one that changed must say so
        try:
            renpy.display.render.invalidate(d)
        except Exception:
            pass

    def _scmk_rig_mesh_api():
        # Ren'Py's grid mesh maker, as Model uses it; None if this Ren'Py's internals differ
        try:
            mesh = renpy.gl2.gl2mesh2.Mesh2
        except Exception:
            return None
        return mesh if hasattr(mesh, "texture_grid_mesh") else None

    def _scmk_rig_map_api():
        # (1.3) Ren'Py's attribute layout and mesh for a grid whose points carry the maps' values; None if this
        # Ren'Py's internals differ (the rig then draws by its dabs)
        try:
            layout, mesh = renpy.gl2.gl2mesh.AttributeLayout, renpy.gl2.gl2mesh2.Mesh2
        except Exception:
            return None
        if not all(hasattr(mesh, f) for f in ("set_geometry_data", "set_attribute_data", "set_triangle_data")):
            return None
        return layout, mesh

    def _scmk_rig_tier_of(row):
        # the tier a knobs row is (the kit's rows are themselves, not copies)
        for name, r in SCMK_TIER_KNOBS.items():
            if r is row:
                return name
        return None

    def _scmk_rig_mesh_from(mesh, w, h, values):
        # (the mesh step) a tier's mesh as Ren'Py's mesh: its points, each with its texture place and the drawn mapped
        # bones' values (bytes) / 255, and its triangles
        layout_cls, mesh_cls = _scmk_rig_map_api()
        points, tris = mesh[0], mesh[1]
        layout = layout_cls()
        layout.add_attribute("a_tex_coord", 2)
        vecs = (len(values) + 3) // 4
        for k in range(vecs):
            layout.add_attribute("a_m{}".format(k), 4)
        n = len(points)
        out = mesh_cls(layout, n, len(tris))
        stride = 2 + 4 * vecs
        data = [0.0] * (stride * n)
        data[0::stride] = [x / float(w) for x, y in points]
        data[1::stride] = [y / float(h) for x, y in points]
        for q, vals in enumerate(values):
            data[2 + q::stride] = [b / 255.0 for b in vals]
        out.set_geometry_data([c for p in points for c in p])
        out.set_attribute_data(data)
        out.set_triangle_data([i for t in tris for i in t])
        return out

    def _scmk_rig_map_mesh(w, h, cols, rows, values):
        # a cols x rows grid over a w x h picture (point j * cols + i at (i w / (cols - 1), j h / (rows - 1)), as the
        # Studio's), each point carrying its texture place and the mapped bones' values (bytes, one a point) / 255
        layout_cls, mesh_cls = _scmk_rig_map_api()
        layout = layout_cls()
        layout.add_attribute("a_tex_coord", 2)
        vecs = (len(values) + 3) // 4
        for k in range(vecs):
            layout.add_attribute("a_m{}".format(k), 4)
        n = cols * rows
        mesh = mesh_cls(layout, n, (cols - 1) * (rows - 1) * 2)
        us = [i / float(cols - 1) for i in range(cols)]
        vs = [j / float(rows - 1) for j in range(rows)]
        xy = [0.0] * (2 * n)
        xy[0::2] = [u * w for v in vs for u in us]
        xy[1::2] = [v * h for v in vs for u in us]
        stride = 2 + 4 * vecs
        data = [0.0] * (stride * n)
        data[0::stride] = [u for v in vs for u in us]
        data[1::stride] = [v for v in vs for u in us]
        for q, vals in enumerate(values):
            data[2 + q::stride] = [b / 255.0 for b in vals]
        tri = []
        for j in range(rows - 1):
            for i in range(cols - 1):
                a = j * cols + i
                tri += [a, a + 1, a + cols, a + 1, a + cols + 1, a + cols]
        mesh.set_geometry_data(xy)
        mesh.set_attribute_data(data)
        mesh.set_triangle_data(tri)
        return mesh

    class SCMKRigLayer(renpy.Displayable, NoRollback):
        # one picture bent by a rig's skin: Ren'Py's Model, drawn the same way, but its grid mesh is made once and
        # kept, and a new pose only changes the bones' numbers (Model makes a new mesh each frame). Where Ren'Py's
        # internals aren't as expected, a Model draws it (fallback_model), with the same numbers. It follows the
        # quality tier: its grid (unless one was given) and the skin's bones drawn change when the tier does.
        # Drawing state, not the game's: no part in rollback (Ren'Py's log copied it into a save, which failed on its
        # mesh). If a save still holds it, its mesh and texture (the graphics card's) stay out and are made again.
        nosave = list(getattr(renpy.Displayable, "nosave", [])) + ["_mesh", "_mesh_key", "_tex"]

        _mapped, _maps_off = (), False          # (1.3) for a layer restored from a save made before maps
        _meshed = False                          # (the mesh step) for a layer restored from a save made before it

        def after_setstate(self):
            self._mesh = self._mesh_key = self._tex = None
            self._tier = None                    # its tier's numbers worked out again (a save from an older kit)

        def __init__(self, rig, picture, grid=None, **properties):
            super(SCMKRigLayer, self).__init__(**properties)
            self.rig, self.picture = rig, picture
            self._grid_given = (int(grid[0]), int(grid[1])) if grid is not None else None
            self.meshes_made = 0
            self._tex = None
            self._mesh, self._mesh_key = None, None
            self._tier, self._pose = None, None
            self._use_model = _scmk_rig_mesh_api() is None
            self.fallback_model = None
            self._sync()

        def _sync(self):
            # the tier now: on a change, the grid, the bones drawn and their numbers anew (True)
            tier = _scmk_motion_quality()
            if tier == self._tier:
                return False
            self._tier = tier
            rig = self.rig
            row = _scmk_motion_knobs_now(tier)
            self.grid = self._grid_given or row["grid"]
            self._skin = rig.drawn_skin(tier)
            # the bones drawn by their painting (1.3): at a tier that draws maps, on a grid the rig has them for, with
            # Ren'Py's mesh internals there (the fallback Model can't carry them)
            maps_here = row.get("paint_maps") and not self._use_model and not self._maps_off and _scmk_rig_map_api()
            # the mesh step: a tier the rig has a mesh for draws on it, its painted bones by its values (at every tier;
            # not a layer given a grid of its own)
            self._meshed = bool(tier in getattr(rig, "meshes", {}) and self._grid_given is None and not self._use_model
                                and not self._maps_off and _scmk_rig_map_api())
            if self._meshed:
                self._mapped = rig.mesh_layout(self._skin, tier)
            else:
                self._mapped = rig.map_layout(self._skin, self.grid) if maps_here else ()
            self.u = {"u_floor": rig.floor, "u_pin": rig.pin, "u_size": (float(rig.size[0]), float(rig.size[1]))}
            j = 0
            for i, (bone, cx, cy, r) in enumerate(self._skin):
                if i in self._mapped:
                    continue
                self.u["u_c{}".format(i)] = (cx, cy, r, rig.strength[bone])
                for dab in rig.dabs.get(bone, ()):
                    self.u["u_d{}".format(j)] = dab
                    j += 1
            if self._pose is not None:
                self._write_pose(self._pose)
            if self._use_model:
                self.fallback_model = self._model()
            return True

        @property
        def shaders(self):
            return ["renpy.texture", _scmk_rig_shader_name(self.rig.dab_layout(self._skin, self._mapped), self._mapped)]

        def _model(self):
            m = Model(self.rig.size).texture(self.picture).grid_mesh(*self.grid)
            for s in self.shaders:
                m.shader(s)
            for k, v in self.u.items():
                m.uniform(k, v)
            return m

        def _write_pose(self, pose):
            changed = False
            for i, (bone, cx, cy, r) in enumerate(self._skin):
                a, b, c, d, tx, ty = pose[bone]
                m, t = (a, c, b, d), (tx, ty)
                km, kt = "u_m{}".format(i), "u_t{}".format(i)
                if self.u.get(km) != m or self.u.get(kt) != t:
                    self.u[km], self.u[kt] = m, t
                    changed = True
            return changed

        def set_pose(self, pose):
            self._pose = pose
            changed = self._sync()
            changed = self._write_pose(pose) or changed
            if changed:
                if self.fallback_model is not None:
                    for k, v in self.u.items():
                        self.fallback_model.uniform(k, v)
                    _scmk_rig_redraw(self.fallback_model)    # kept too: Ren'Py would show its old render
                _scmk_rig_redraw(self)

        def set_picture(self, picture):
            # another picture on the same layer: the mesh stays
            if picture is self.picture or picture == self.picture:
                return
            self.picture, self._tex = picture, None
            if self.fallback_model is not None:
                self.fallback_model = self._model()
            _scmk_rig_redraw(self)

        def _texture(self):
            # as Model's texture: the picture loaded whole (not cropped to what it shows)
            if self._tex is None:
                d = renpy.easy.displayable(self.picture)
                if getattr(d, "_duplicatable", False):
                    d = d._duplicate(None)
                    d._unique()
                self._tex = renpy.display.im.unoptimized_texture(d)
            return self._tex

        def visit(self):
            if self.fallback_model is not None:
                return [self.fallback_model]
            return [self._texture()]

        def render(self, width, height, st, at):
            _scmk_auto_tick()                   # Auto measures while rigs are drawn
            self._sync()
            if self.fallback_model is not None:
                return renpy.display.render.render(self.fallback_model, width, height, st, at)
            w, h = self.rig.size
            cr = renpy.display.im.render_for_texture(self._texture(), w, h, st, at)
            rv = renpy.display.render.Render(w, h)
            rv.blit(cr, (0, 0))
            key = (w, h) + self.grid + (self._mapped, self._meshed and self._tier)
            if self._mesh_key != key and self._meshed:
                try:
                    mesh = self.rig.meshes[self._tier]
                    self._mesh = _scmk_rig_mesh_from(mesh, w, h, [mesh[3][self._skin[i][0]] for i in self._mapped])
                    self._mesh_key = key
                    self.meshes_made += 1
                except Exception:
                    # this Ren'Py's mesh calls differ: maps off for this layer (the mesh too), its dabs drawn instead
                    self._maps_off, self._tier = True, None
                    self._sync()
                    key = (w, h) + self.grid + (self._mapped, False)
            if self._mesh_key != key:
                if self._mapped:
                    try:
                        by = self.rig.maps["{}x{}".format(*self.grid)]
                        self._mesh = _scmk_rig_map_mesh(w, h, self.grid[0], self.grid[1],
                                                        [by[self._skin[i][0]] for i in self._mapped])
                    except Exception:
                        # this Ren'Py's mesh calls differ: maps off for this layer, its dabs drawn instead
                        self._maps_off, self._tier = True, None
                        self._sync()
                if not self._mapped:
                    self._mesh = _scmk_rig_mesh_api().texture_grid_mesh(self.grid[0], self.grid[1], 0.0, 0.0, w, h,
                                                                        0.0, 0.0, 1.0, 1.0)
                self._mesh_key = (w, h) + self.grid + (self._mapped, False)
                self.meshes_made += 1
            rv.mesh = self._mesh
            for s in self.shaders:
                rv.add_shader(s)
            for k, v in self.u.items():
                rv.add_uniform(k, v)
            return rv

    def _scmk_rig_load(skeleton_path, skin_path, mod):
        # the rig, or an exception saying why not (a rig scene says it in its own line)
        texts = []
        for path in (skeleton_path, skin_path):
            if not mod.loadable(path):
                raise ValueError("{} is not there".format(path))
            try:
                texts.append(_scmk_rig_json.loads(mod.read(path).decode("utf-8-sig")))
            except ValueError as e:
                raise ValueError("{} is not valid JSON: {}".format(path, e))
        rig = SCMKRig(texts[0], texts[1])
        if rig.maps_file:
            # the painted bones' maps (1.3): anything wrong leaves the rig on its dabs, said in one line
            folder = skin_path.replace("\\", "/").rpartition("/")[0]
            path = folder + "/" + rig.maps_file if folder else rig.maps_file
            rig.maps_path = path                         # where it was looked for, beside the skin (a scene lists it)
            if not mod.loadable(path):
                problem = "it is not there"
            else:
                try:
                    text = mod.read(path).decode("utf-8-sig")
                except Exception as e:                  # anything at all: the maps go, never the rig
                    text, problem = None, "it couldn't be read ({})".format(e)
                if text is not None:
                    try:
                        problem = rig.set_maps(_scmk_rig_json.loads(text))
                    except ValueError as e:
                        problem = "it is not valid JSON ({})".format(e)
                    except Exception as e:
                        problem = "it couldn't be used ({})".format(e)
            if problem:
                rig.maps = {}
                mod.log("{}: {}; the rig draws its painted bones by their dabs".format(path, problem))
        if rig.mesh_file:
            # the mesh step: anything wrong leaves the rig as before (maps at High and up, dabs below), in one line
            folder = skin_path.replace("\\", "/").rpartition("/")[0]
            path = folder + "/" + rig.mesh_file if folder else rig.mesh_file
            rig.mesh_path = path
            if not mod.loadable(path):
                problem = "it is not there"
            else:
                try:
                    problem = rig.set_mesh(_scmk_rig_json.loads(mod.read(path).decode("utf-8-sig")))
                except ValueError as e:
                    problem = "it is not valid JSON ({})".format(e)
                except Exception as e:                  # anything at all: the mesh goes, never the rig
                    problem = "it couldn't be used ({})".format(e)
            if problem:
                rig.meshes = {}
                mod.log("{}: {}; the rig draws as it did without it".format(path, problem))
        try:
            rig.shader = _scmk_rig_shaders(rig.dab_layout(rig.skin))
            for tier in SCMK_TIERS:              # a smaller skin at a lower tier: its shader made now too
                row = _scmk_motion_knobs_now(tier)
                drawn = rig.drawn_skin(tier)
                mapped = rig.map_layout(drawn, row["grid"]) if row.get("paint_maps") and _scmk_rig_map_api() else ()
                _scmk_rig_shaders(rig.dab_layout(drawn), ())
                if mapped:
                    _scmk_rig_shaders(rig.dab_layout(drawn, mapped), mapped)
                meshed = rig.mesh_layout(drawn, tier) if _scmk_rig_map_api() else ()
                if meshed:
                    _scmk_rig_shaders(rig.dab_layout(drawn, meshed), meshed)
        except ValueError:
            raise
        except Exception as e:
            raise ValueError("the shaders couldn't be made: {}".format(e))
        return rig

    def _scmk_motion_rig(skeleton_path, skin_path, mod=None):
        mod = mod or scmk.me
        try:
            return _scmk_rig_load(skeleton_path, skin_path, mod)
        except Exception as e:
            mod.log("rig not used ({}): {}; the pictures show without it".format(skeleton_path, e))
            return None

    SCMKMotion.rig = lambda self, skeleton_path, skin_path, mod=None: _scmk_motion_rig(skeleton_path, skin_path, mod)
