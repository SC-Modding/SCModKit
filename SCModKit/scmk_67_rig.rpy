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
    import weakref as _scmk_rig_weakref
    import hashlib as _scmk_rig_hashlib
    import re as _scmk_rig_re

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
    def _scmk_rig_skin_shader(n, layout=None, mapped=None, spread=False):
        # the skin's weights for n bones; the same sums as Rig.at. layout: the dabs each bone has (None: none), their
        # uniforms u_d0, u_d1, ... counted over the bones in order, each added to its bone's pull. mapped (1.3): the
        # bones (their indices) drawn by their painting, its value at each point in the attributes a_m0 to a_m3
        # (bone q of them at a_m{q // 4}, x y z w), times 20: their circle and dabs aren't used. spread (1.4.5 part
        # 2): the weights read at a_wpos (each point's spread point; the mapped values are given there), the point
        # moved and pinned where it is (a_position)
        layout = tuple(layout or (0,) * n)
        mapped = tuple(mapped or ())
        var = "attribute vec4 a_position;\nuniform float u_floor;\nuniform vec4 u_pin;\nuniform vec2 u_size;\n"
        for k in range((len(mapped) + 3) // 4):
            var += "attribute vec4 a_m{};\n".format(k)
        code = "vec2 p = a_position.xy;\nvec2 acc = vec2(0.0);\nfloat tot = 0.0;\nfloat w;\nvec2 d;\n"
        at = "p"
        if spread:
            var += "attribute vec2 a_wpos;\n"
            code += "vec2 q = a_wpos;\n"
            at = "q"
        j = 0
        for i in range(n):
            var += "uniform vec4 u_m{0};\nuniform vec2 u_t{0};\n".format(i)
            if i in mapped:
                q = mapped.index(i)
                code += "w = a_m{}.{} * 20.0;\n".format(q // 4, "xyzw"[q % 4])
            else:
                var += "uniform vec4 u_c{0};\n".format(i)
                code += "d = {1} - u_c{0}.xy;\nw = exp(-dot(d, d) / (u_c{0}.z * u_c{0}.z)) * u_c{0}.w;\n".format(i, at)
            for _ in range(0 if i in mapped else layout[i]):
                var += "uniform vec4 u_d{0};\n".format(j)
                code += "d = {1} - u_d{0}.xy;\nw += exp(-dot(d, d) / (u_d{0}.z * u_d{0}.z)) * u_d{0}.w;\n".format(j, at)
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

    # ---- cuts (rigs stage 2): a painted part cut out of the picture, its hole filled -----------------------------
    # Pure functions on bytes (RGBA, row-major), the one truth SC Mod Studio's cuts.ts copies byte for byte. A box is
    # (x0, y0, x1, y1) in the picture's pixels, x1 and y1 left out. A painting is one byte a pixel at a quarter of the
    # picture.
    def _scmk_rig_cut_rows(paint, pw, ph, box):
        # the painting's rows sampled across the box's columns: for each picture x, the two painting columns it reads
        # and how much of the second (bilinear at the pixel's centre, u = (x + 0.5) / 4 - 0.5, clamped at the edge)
        cols = []
        for x in range(box[0], box[2]):
            u = (x + 0.5) / 4.0 - 0.5
            i = int(_scmk_rig_math.floor(u))
            f = u - i
            cols.append((min(max(i, 0), pw - 1), min(max(i + 1, 0), pw - 1), 1.0 - f, f))
        return cols

    def _scmk_rig_cut_alpha(paint, pw, ph, box):
        # the cut's alpha over box, one byte a pixel: the painting sampled bilinearly at each pixel's centre, rounded
        # (every weight is a multiple of 1/8, so the sums are exact and the rounding the same everywhere), then only
        # where it's over half: 128 to 255 painted -> 1 to 255 cut. A bone's soft reach (its circle turned into paint,
        # a soft brush's fringe) pulls the picture as before but isn't cut out with the part
        cols = _scmk_rig_cut_rows(paint, pw, ph, box)
        across = {}

        def row(j):
            r = across.get(j)
            if r is None:
                p = paint[j * pw:(j + 1) * pw]
                r = across[j] = [wa * p[a] + wb * p[b] for a, b, wa, wb in cols]
            return r
        out = bytearray()
        for y in range(box[1], box[3]):
            v = (y + 0.5) / 4.0 - 0.5
            j = int(_scmk_rig_math.floor(v))
            f = v - j
            r0, r1 = row(min(max(j, 0), ph - 1)), row(min(max(j + 1, 0), ph - 1))
            g = 1.0 - f
            out += bytes(max(0, 2 * int(g * a + f * b + 0.5) - 255) for a, b in zip(r0, r1))
        return out

    def _scmk_rig_cut_box(paint, pw, ph, w, h, margin=0):
        # the smallest box holding every pixel whose cut alpha is above 0, grown by margin, clipped; None if none
        rows = [j for j in range(ph) if paint[j * pw:(j + 1) * pw].strip(b"\x00")]
        if not rows:
            return None
        lo, hi = pw, -1
        for j in rows:
            r = paint[j * pw:(j + 1) * pw]
            lo = min(lo, pw - len(r.lstrip(b"\x00")))
            hi = max(hi, len(r.rstrip(b"\x00")) - 1)
        # a pixel reads the painting columns floor(u) and floor(u) + 1: these reach every one that can show
        near = (max(4 * lo - 4, 0), max(4 * rows[0] - 4, 0), min(4 * hi + 8, w), min(4 * rows[-1] + 8, h))
        a = _scmk_rig_cut_alpha(paint, pw, ph, near)
        bw = near[2] - near[0]
        ys = [y for y in range(near[3] - near[1]) if a[y * bw:(y + 1) * bw].strip(b"\x00")]
        if not ys:
            return None
        x0, x1 = bw, 0
        for y in ys:
            r = a[y * bw:(y + 1) * bw]
            x0 = min(x0, bw - len(r.lstrip(b"\x00")))
            x1 = max(x1, len(r.rstrip(b"\x00")))
        return (max(near[0] + x0 - margin, 0), max(near[1] + ys[0] - margin, 0),
                min(near[0] + x1 + margin, w), min(near[1] + ys[-1] + 1 + margin, h))

    def _scmk_rig_pull(c, w, h):
        # one level coarser: each cell the sum of its up to four children (whole numbers: exact in any order)
        w2, h2 = (w + 1) // 2, (h + 1) // 2
        out = []
        for y in range(h2):
            r0 = c[2 * y * w:(2 * y + 1) * w]
            r1 = c[(2 * y + 1) * w:(2 * y + 2) * w] if 2 * y + 1 < h else [0] * w
            if w % 2:
                r0, r1 = r0 + [0], r1 + [0]
            out += [a + b + d + e for a, b, d, e in zip(r0[0::2], r0[1::2], r1[0::2], r1[1::2])]
        return out

    def _scmk_rig_up(F, w2, h2, w, h):
        # a coarser level spread to w x h, bilinear: each pixel 3/4 of its parent and 1/4 of the next one over, across
        # then down (wa * Fa + wb * Fb, Fa the lower index)
        def pairs(n, n2):
            out = []
            for x in range(n):
                i = x >> 1
                if x % 2:
                    out.append((i, min(i + 1, n2 - 1), 0.75, 0.25))
                else:
                    out.append((max(i - 1, 0), i, 0.25, 0.75))
            return out
        across, down = pairs(w, w2), pairs(h, h2)
        rows = {}

        def row(j):
            r = rows.get(j)
            if r is None:
                p = F[j * w2:(j + 1) * w2]
                r = rows[j] = [wa * p[a] + wb * p[b] for a, b, wa, wb in across]
            return r
        out = []
        for a, b, wa, wb in down:
            out += [wa * p + wb * q for p, q in zip(row(a), row(b))]
        return out

    def _scmk_rig_settle(fa, amax=255.0):
        # a filled pixel's alpha (0 to 255) settled toward see-through or the surround's most (amax): smoothstep from
        # 35% to 65% of it (a hole in a uniform half-clear shadow stays half-clear)
        if amax <= 0:
            return 0
        t = min(max((fa / amax - 0.35) / 0.3, 0.0), 1.0)
        return int(t * t * (3.0 - 2.0 * t) * amax + 0.5)

    def _scmk_rig_fill(rgba, bw, bh, hole):
        # the hole filled from its edge, push-pull: the known pixels (hole 0) averaged down to coarser levels, colour
        # premultiplied by alpha (see-through stays see-through, no dark fringe), then each finer level's empty cells
        # taken from the coarser level spread back up; the known pixels come back as they were
        known = [0 if h else 1 for h in hole]
        A = [a * k for a, k in zip(rgba[3::4], known)]
        chans = [[c * a for c, a in zip(rgba[i::4], A)] for i in range(3)] + [A, known]
        levels = [(bw, bh, chans)]
        w, h = bw, bh
        while w > 1 or h > 1:
            chans = [_scmk_rig_pull(c, w, h) for c in chans]
            w, h = (w + 1) // 2, (h + 1) // 2
            levels.append((w, h, chans))
        F = None
        for n, (w, h, chans) in enumerate(reversed(levels)):
            K = chans[4]
            if F is None:
                F = [[(p / float(k)) if k else 0.0 for p, k in zip(c, K)] for c in chans[:4]]
            elif n == len(levels) - 1:
                # the finest level: only the hole's pixels are read below, and there k is 0 (the coarser level's)
                F = [_scmk_rig_up(f, pw2, ph2, w, h) for f in F]
            else:
                F = [[(p / float(k)) if k else u for p, k, u in zip(c, K, _scmk_rig_up(f, pw2, ph2, w, h))]
                     for c, f in zip(chans[:4], F)]
            pw2, ph2 = w, h
        Fr, Fg, Fb, Fa = F
        out = bytearray(rgba)
        # the alpha settles to see-through or solid (a soft step from 35% to 65% of the spread alpha): where the hole
        # meets both art and background, a clear edge between them, never a half-clear haze across the hole
        amax = float(max((a for a, h in zip(rgba[3::4], hole) if not h), default=0))
        a_out = [_scmk_rig_settle(fa, amax) if h else a for fa, h, a in zip(Fa, hole, rgba[3::4])]
        out[3::4] = bytes(a_out)
        for i, Fc in enumerate((Fr, Fg, Fb)):
            out[i::4] = bytes((min(255, int(fc / fa + 0.5)) if ao else 0) if h else c
                              for fc, fa, ao, h, c in zip(Fc, Fa, a_out, hole, rgba[i::4]))
        return out

    def _scmk_rig_shape_box(shape, sw, sh, w, h):
        # (1.4.5 part 2) a piece's shape's box on a w x h picture: a painting (sw x sh, a quarter of the picture) as
        # the cut's box above; a mask (the picture's size, one byte a pixel: a shape file's alpha, or a piece's art
        # placed on its picture) the smallest box holding every byte above 0; None if none
        if (sw, sh) != (w, h):
            return _scmk_rig_cut_box(shape, sw, sh, w, h)
        rows = [y for y in range(h) if shape[y * w:(y + 1) * w].strip(b"\x00")]
        if not rows:
            return None
        x0, x1 = w, 0
        for y in rows:
            r = shape[y * w:(y + 1) * w]
            x0 = min(x0, w - len(r.lstrip(b"\x00")))
            x1 = max(x1, len(r.rstrip(b"\x00")))
        return (x0, rows[0], x1, rows[-1] + 1)

    def _scmk_rig_shape_alpha(shape, sw, sh, w, h, box):
        # (1.4.5 part 2) a piece's cut alpha over box: a painting's as the cut's alpha above; a mask's own bytes
        if (sw, sh) != (w, h):
            return _scmk_rig_cut_alpha(shape, sw, sh, box)
        out = bytearray()
        for y in range(box[1], box[3]):
            out += shape[y * w + box[0]:y * w + box[2]]
        return out

    def _scmk_rig_cut_plan(w, h, cuts):
        # (1.4.5) what a cut takes from its shapes alone, the same for every picture of the rig with the same shapes:
        # for each cut with a box, (name, box, its alpha over the box, the box grown by 16 px, the union of every
        # cut's hole there). cuts: [(name, shape, sw, sh, ...)], in drawing order (part 2: a shape a painting or a
        # mask, see _scmk_rig_shape_box).
        made = []
        for c in cuts:
            box = _scmk_rig_shape_box(c[1], c[2], c[3], w, h)
            if box is not None:
                made.append((c[0], c[1], c[2], c[3], box))
        plan = []
        for bone, paint, pw, ph, box in made:
            g = (max(box[0] - 16, 0), max(box[1] - 16, 0), min(box[2] + 16, w), min(box[3] + 16, h))
            hole = bytearray((g[2] - g[0]) * (g[3] - g[1]))
            for other in made:
                ob = other[4]
                if ob[0] < g[2] and ob[2] > g[0] and ob[1] < g[3] and ob[3] > g[1]:
                    oa = _scmk_rig_shape_alpha(other[1], other[2], other[3], w, h, g)
                    hole = bytearray(1 if p or q else 0 for p, q in zip(hole, oa))
            plan.append((bone, box, _scmk_rig_shape_alpha(paint, pw, ph, w, h, box), g, hole))
        return plan

    def _scmk_rig_art_mask(art, w, h):
        # (1.4.5 part 2) a piece's art (rgba, aw, ah, ax, ay) placed on a w x h picture: its alpha as a mask
        rgba, aw, ah, ax, ay = art
        mask = bytearray(w * h)
        for y in range(ah):
            mask[(ay + y) * w + ax:(ay + y) * w + ax + aw] = rgba[y * aw * 4 + 3:(y + 1) * aw * 4:4]
        return mask

    def _scmk_rig_cut_pictures(rgba, w, h, cuts, plan=None, memo=None):
        # the picture cut: (base, [(name, part, box)]). base: the picture with every cut's hole (its alpha above 0)
        # replaced by its fill (a prepared one where given, (rgba, fw, fh, fx, fy), else the built-in fill over the box
        # grown by 16 px, every cut's hole there unknown); each part: the picture seen through its cut's alpha,
        # see-through outside its box, or (part 2) a piece's art, placed. cuts: [(name, shape, sw, sh, fill or None,
        # art or None)] in drawing order, a shape a painting or a mask (a piece with art on this picture: its art's
        # alpha placed, _scmk_rig_art_mask), art (rgba, aw, ah, ax, ay) inside the picture. plan: what
        # _scmk_rig_cut_plan gives for these cuts (1.4.5: made once for every picture of a rig with the same shapes),
        # made here if None. memo: a dict kept across a rig's pictures, so pictures with the same pixels around a
        # cut share its fill.
        if plan is None:
            plan = _scmk_rig_cut_plan(w, h, cuts)
        fills = dict((c[0], c[4]) for c in cuts)
        arts = dict((c[0], c[5]) for c in cuts if len(c) > 5 and c[5] is not None)
        base, parts = bytearray(rgba), []
        for bone, box, alpha, g, hole in plan:
            fill = fills.get(bone)
            bw = box[2] - box[0]
            part = bytearray(w * h * 4)
            art = arts.get(bone)
            for y in range(box[1], box[3]):
                i0, i1 = (y * w + box[0]) * 4, (y * w + box[2]) * 4
                if art is not None:
                    # (part 2) the piece's own drawing, placed: its pixels, not the picture's
                    argba, aw, ah, ax, ay = art
                    j0 = ((y - ay) * aw + box[0] - ax) * 4
                    part[i0:i1] = argba[j0:j0 + i1 - i0]
                    continue
                cut = alpha[(y - box[1]) * bw:(y - box[1] + 1) * bw]
                part[i0:i1] = rgba[i0:i1]
                part[i0 + 3:i1:4] = bytes(int(a * c / 255.0 + 0.5) for a, c in zip(rgba[i0 + 3:i1:4], cut))
            parts.append((bone, part, box))
            # the built-in fill over the box grown by 16 px, the union of the cuts' holes there unknown (none needed
            # when a prepared fill covers the whole box)
            covered = fill is not None and fill[3] <= box[0] and fill[4] <= box[1] and \
                fill[3] + fill[1] >= box[2] and fill[4] + fill[2] >= box[3]
            gw, gh = g[2] - g[0], g[3] - g[1]
            region = bytearray()
            for y in range(g[1], g[3]):
                region += rgba[(y * w + g[0]) * 4:(y * w + g[2]) * 4]
            if covered:
                filled = None
            else:
                # (1.4.5) a see-through pixel under a cut had nothing in front of it: known (see-through), not filled
                # (part 2) keyed by the hole too: pictures with art have holes of their own
                mkey = (bone, g, _scmk_rig_hashlib.blake2b(bytes(region), digest_size=16).digest(),
                        _scmk_rig_hashlib.blake2b(bytes(hole), digest_size=16).digest())
                filled = memo.get(mkey) if memo is not None else None
                if filled is None:
                    filled = _scmk_rig_fill(region, gw, gh, bytearray(1 if p and a else 0
                                                                      for p, a in zip(hole, region[3::4])))
                    if memo is not None:
                        memo[mkey] = filled
            if fill is not None:
                frgba, fw, fh, fx, fy = fill
            for y in range(box[1], box[3]):
                cut = alpha[(y - box[1]) * bw:(y - box[1] + 1) * bw]
                if not cut.strip(b"\x00"):
                    continue
                for x in range(box[0], box[2]):
                    if not cut[x - box[0]]:
                        continue
                    i = (y * w + x) * 4
                    if not rgba[i + 3]:
                        continue                         # see-through: it stays so (nothing was in front)
                    if fill is not None and fx <= x < fx + fw and fy <= y < fy + fh:
                        j = ((y - fy) * fw + (x - fx)) * 4
                        base[i:i + 4] = frgba[j:j + 4]
                    else:
                        j = ((y - g[1]) * gw + (x - g[0])) * 4
                        base[i:i + 4] = filled[j:j + 4]
        return base, parts

    def _scmk_rig_shader_name(layout, mapped=(), spread=False):
        # the skin shader's name for n bones (an int) or a dab layout (each bone's dabs), and the bones drawn by their
        # painting (1.3): as before when no dabs and none mapped; "_w" when it reads the weights at a_wpos (part 2)
        layout = (0,) * layout if isinstance(layout, int) else tuple(layout)
        name = "scmk.rig.skin{}".format(len(layout))
        if any(layout):
            name += "_d" + "_".join(str(c) for c in layout)
        if mapped:
            name += "_m" + "_".join(str(i) for i in mapped)
        if spread:
            name += "_w"
        return name

    def _scmk_rig_spread_point(paint, pw, ph, x, y):
        # (1.4.5 part 2) where a piece's point (x, y) reads its weights: a bound piece's own drawing past its bone's
        # painting (pw x ph, a quarter of the picture, one byte a cell) takes the weights at the nearest painted
        # point, so it moves as the arm's edge does. The cell (x / 4, y / 4) (clamped) painted 128 or more: (x, y)
        # itself; else the centre of the nearest cell painted 128 or more (squared distance in cells; a tie: the
        # lowest row, then the lowest column); none painted: (x, y). Rings outward from the cell, stopping once no
        # cell further out can be nearer
        i = min(max(int(_scmk_rig_math.floor(x / 4.0)), 0), pw - 1)
        j = min(max(int(_scmk_rig_math.floor(y / 4.0)), 0), ph - 1)
        if paint[j * pw + i] >= 128:
            return (x, y)
        best = None
        for r in range(1, max(pw, ph) + 1):
            if best is not None and r * r > best[0]:
                break
            for jj in range(max(j - r, 0), min(j + r, ph - 1) + 1):
                row = jj * pw
                edge = jj == j - r or jj == j + r
                for ii in (range(max(i - r, 0), min(i + r, pw - 1) + 1) if edge else
                           [c for c in (i - r, i + r) if 0 <= c < pw]):
                    if paint[row + ii] >= 128:
                        cand = ((ii - i) * (ii - i) + (jj - j) * (jj - j), jj, ii)
                        if best is None or cand < best:
                            best = cand
        if best is None:
            return (x, y)
        return (4 * best[2] + 1.5, 4 * best[1] + 1.5)

    _SCMK_RIG_PAINTED = bytes(1 if v >= 128 else 0 for v in range(256))

    def _scmk_rig_spread_runs(paint, pw, ph):
        # (1.4.5 part 2) a painting made ready for many spread points: each row's painted runs (128 or more) as
        # ([starts], [ends]), ends left out
        rows = []
        for j in range(ph):
            row = bytes(paint[j * pw:(j + 1) * pw]).translate(_SCMK_RIG_PAINTED)
            runs = [m.span() for m in _scmk_rig_re.finditer(b"\x01+", row)]
            rows.append(([a for a, b in runs], [b for a, b in runs]))
        return rows

    def _scmk_rig_spread_near(runs, pw, ph, x, y):
        # (1.4.5 part 2) _scmk_rig_spread_point from the painting's runs: the same answer, row by row outward (in
        # each row the nearest painted cell is beside the cell's column), stopping once no row further can be nearer
        import bisect
        i = min(max(int(_scmk_rig_math.floor(x / 4.0)), 0), pw - 1)
        j = min(max(int(_scmk_rig_math.floor(y / 4.0)), 0), ph - 1)
        best = None
        for dj in range(ph):
            if best is not None and dj * dj > best[0]:
                break
            for jj in ((j - dj, j + dj) if dj else (j,)):
                if jj < 0 or jj >= ph:
                    continue
                starts, ends = runs[jj]
                k = bisect.bisect_right(starts, i) - 1
                near = []
                if k >= 0:
                    if i < ends[k]:
                        if dj == 0:
                            return (x, y)
                        near.append(i)
                    else:
                        near.append(ends[k] - 1)
                if k + 1 < len(starts):
                    near.append(starts[k + 1])
                for ii in near:
                    cand = ((ii - i) * (ii - i) + dj * dj, jj, ii)
                    if best is None or cand < best:
                        best = cand
        if best is None:
            return (x, y)
        return (4 * best[2] + 1.5, 4 * best[1] + 1.5)

    def _scmk_rig_spread_points(runs, pw, ph, points, need):
        # (1.4.5 part 2) each point's spread point (a flat list, x y a point) for the points in need, the rest the
        # point itself. points: [(x, y)]
        out = []
        for n, (x, y) in enumerate(points):
            out.extend(_scmk_rig_spread_near(runs, pw, ph, x, y) if n in need else (x, y))
        return out

    def _scmk_rig_spread_need(points, tris, box):
        # (1.4.5 part 2) the points of the triangles over box (a part's box: elsewhere the part is see-through,
        # nothing of it to bend)
        need = set()
        x0, y0, x1, y1 = box
        for a, b, c in tris:
            pa, pb, pc = points[a], points[b], points[c]
            if min(pa[0], pb[0], pc[0]) <= x1 and max(pa[0], pb[0], pc[0]) >= x0 and \
                    min(pa[1], pb[1], pc[1]) <= y1 and max(pa[1], pb[1], pc[1]) >= y0:
                need.update((a, b, c))
        return need

    def _scmk_rig_spread_need_grid(xs, ys, box):
        # (1.4.5 part 2) _scmk_rig_spread_need for a grid (point j * cols + i at (xs[i], ys[j])): a cell's two
        # triangles span the cell, so the points of the cells over box
        x0, y0, x1, y1 = box
        cols, rows = len(xs), len(ys)
        ci = [i for i in range(cols - 1) if xs[i] <= x1 and xs[i + 1] >= x0]
        cj = [j for j in range(rows - 1) if ys[j] <= y1 and ys[j + 1] >= y0]
        if not ci or not cj:
            return set()
        return set(j * cols + i for j in range(cj[0], cj[-1] + 2) for i in range(ci[0], ci[-1] + 2))

    def _scmk_rig_shaders(layout, mapped=(), spread=False):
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
        name = _scmk_rig_shader_name(layout, mapped, spread)
        if name not in _SCMK_RIG_SHADERS:
            var, code = _scmk_rig_skin_shader(len(layout), layout, mapped, spread)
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
        # (stage 2) cuts: for one from a save made before them (and the defaults until the loader checks a rig's)
        cuts_spec, cut_bones, cut_name, cut_paths, cut_where, cut_mod = None, (), None, {}, None, None
        # (1.4.5) every picture the rig bends cut ("cuts" without "picture"), prepared fills by picture, pictures left
        cut_every, cut_fills, cut_skip = False, {}, frozenset()
        # (1.4.5 part 2) the cut's pieces in drawing order ({"name", "bone", "shape", "art"}; None: a rig from a save
        # made before them, its cut bones' pieces), and whether "cuts" was written as pieces
        cut_pieces, cut_pieces_form = None, False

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
            # stage 2: "cuts", the painted parts cut out of one picture (checked by the loader: a wrong one leaves the
            # rig uncut; an older kit ignores the key)
            self.cuts_spec = skin.get("cuts")
            self.cut_bones, self.cut_name, self.cut_paths, self.cut_where = (), None, {}, None
            self.cut_every, self.cut_fills, self.cut_skip = False, {}, frozenset()
            self.cut_pieces, self.cut_pieces_form = (), False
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

        # ---- cuts (stage 2): the picture with its cut parts' holes filled, and the parts, made in memory once ----
        def picture_name(self, picture):
            # (1.4.5) the name a picture is known by in "cuts": its path (an Image's file, a displayable showing one);
            # None when it has none
            d = _scmk_motion_plain(picture)
            name = d if isinstance(d, str) else getattr(d, "filename", None)
            return name.replace("\\", "/") if isinstance(name, str) else None

        def pieces(self):
            # (1.4.5 part 2) the cut's pieces in drawing order; a rig from a save made before them: its cut bones,
            # each the piece of its name
            p = self.__dict__.get("cut_pieces")
            if p is None:
                p = tuple(_scmk_rig_piece(b, b) for b in self.cut_bones)
            return p

        def make_cuts(self, names, log=None):
            # (1.4.5) every named picture's cut made now (a scene's, when it first comes on); the seconds it took
            start = _scmk_rig_time.perf_counter()
            for name in names:
                if name:
                    self.cut_pictures(name, log=log)
            return _scmk_rig_time.perf_counter() - start

        def cut_pictures(self, picture=None, log=None):
            # {"base": the picture with the holes filled, "parts": [(piece, the picture seen through its cut or the
            # piece's art, how it bends: "whole", "spread" or "base")] in drawing order, "leave_out": the bones the
            # base leaves out} as in-memory pictures, made once and kept outside the rig (a save holds the rig, never
            # these: a rig loaded from one makes them again); None when it has no usable cut. Anything wrong: one
            # line in the log, that piece (or the rig) uncut. picture: the picture's name (1.4.5, every picture cut);
            # None: the one picture "cuts" names (1.4.0's form).
            pieces = self.pieces()
            if not pieces:
                return None
            name = picture if picture is not None else self.cut_name
            if not name or (self.cut_every and picture is None) or (not self.cut_every and name != self.cut_name):
                return None
            if name in self.cut_skip:
                return None
            store = _SCMK_RIG_CUTS.get(self)
            if store is None:
                store = _SCMK_RIG_CUTS[self] = {}
            made = store.get(name)
            if made is not None:
                return made or None
            # a rig restored from a save: the rig the game loaded from the same files has made them already
            key = self.cut_key() + (name,)
            twin = _SCMK_RIG_CUT_TWINS.get(key)
            if twin is not None and twin is not self and (_SCMK_RIG_CUTS.get(twin) or {}).get(name) is not None:
                made = store[name] = _SCMK_RIG_CUTS[twin][name]
                return made or None
            mod = scmk.mod(self.cut_mod) if self.cut_mod else None
            log = log or (mod.log if mod is not None else scmk.me.log)
            where = self.cut_where or "a rig"
            bones = ", ".join(self.cut_bones) if not self.cut_pieces_form else ", ".join(p["name"] for p in pieces)

            def say(msg):
                log("{}: cut {}".format(where, msg))

            def say_piece(piece, msg):
                # part 1's words for a cut bone; a piece's own in the pieces form
                if self.cut_pieces_form:
                    log("{}: piece {}: {}".format(where, piece, msg))
                else:
                    say("{}: {}".format(piece, msg))
            start = _scmk_rig_time.perf_counter()
            made = False
            try:
                try:
                    rgba, w, h = _scmk_rig_read_rgba(name)
                except Exception as e:
                    rgba = None
                    say("{}: the picture {} couldn't be read ({}); the rig draws uncut".format(bones, name, e))
                if rgba is not None and (w, h) != tuple(self.size):
                    say("{}: the picture {} is {} x {}, not the rig's {} x {}; the rig draws uncut".format(
                        bones, name, w, h, self.size[0], self.size[1]))
                elif rgba is not None:
                    made = self._cut_one(name, rgba, w, h, pieces, say_piece, log, where, start)
            except Exception as e:                      # anything at all: the cut goes, never the rig
                made = False
                say("{}: it couldn't be made ({}); the rig draws uncut".format(bones, e))
            store[name] = made
            _SCMK_RIG_CUT_TWINS[key] = self
            return made or None

        def _cut_one(self, name, rgba, w, h, pieces, say_piece, log, where, start):
            # one picture's cut (cut_pictures' work once the picture is read); False when nothing is cut
            pw, ph = (w + 3) // 4, (h + 3) // 4
            # the shapes and what they give (each cut's box, alpha and hole): read and worked out once for every
            # picture of the rig (1.4.5), kept outside it like its pictures; (part 2) a picture with art has its own
            # plan, kept by the art it has
            planned = _SCMK_RIG_CUT_PLANS.get(self)
            if planned is None:
                shapes, paints = [], {}
                for p in pieces:
                    if p["shape"]:
                        try:
                            shape, a, b = _scmk_rig_read_rgba(p["shape"])
                        except Exception as e:
                            say_piece(p["name"], "its shape {} couldn't be read ({}); that piece is left out".format(
                                p["shape"], e))
                            continue
                        if (a, b) != (w, h):
                            say_piece(p["name"], "its shape is {} x {}, not {} x {}; that piece is left out".format(
                                a, b, w, h))
                            continue
                        alpha = bytearray(shape[3::4])
                        if not alpha.strip(b"\0"):
                            say_piece(p["name"], "its shape {} has nothing in it; that piece is left out".format(
                                p["shape"]))
                            continue
                        shapes.append((p["name"], alpha, w, h))
                        continue
                    bone = p["bone"]
                    if bone not in paints:
                        paint_path = self.cut_paths[bone][0]
                        try:
                            paint, a, b = _scmk_rig_read_rgba(paint_path)
                            paints[bone] = bytearray(paint[3::4]) if (a, b) == (pw, ph) else (a, b)
                        except Exception as e:
                            paints[bone] = e
                    got = paints[bone]
                    if isinstance(got, Exception):
                        say_piece(p["name"], "its painting {} couldn't be read ({}); {} drawn uncut".format(
                            self.cut_paths[bone][0], got, self._uncut_words()))
                    elif isinstance(got, tuple):
                        say_piece(p["name"], "the painting is {} x {}, not {} x {}; {} drawn uncut".format(
                            got[0], got[1], pw, ph, self._uncut_words()))
                    else:
                        shapes.append((p["name"], got, pw, ph))
                planned = _SCMK_RIG_CUT_PLANS[self] = (shapes, _scmk_rig_cut_plan(w, h, shapes), {}, {})
            if len(planned) < 4:
                planned = _SCMK_RIG_CUT_PLANS[self] = tuple(planned) + ({},)
            shapes, plan, memo, art_plans = planned
            by = dict((p["name"], p) for p in pieces)
            # (part 2) the art of each piece on this picture: its alpha placed is its shape here
            arts, here = {}, []
            for p in pieces:
                got = p["art"].get(name)
                if not got:
                    continue
                path, at = got
                try:
                    argba, aw, ah = _scmk_rig_read_rgba(path)
                except Exception as e:
                    say_piece(p["name"], "its art {} couldn't be read ({}); that piece is left out on {}".format(
                        path, e, name))
                    arts[p["name"]] = None
                    continue
                # half up, as the Studio places it (not Python's round to even)
                ax, ay = int(_scmk_rig_math.floor(at[0] + 0.5)), int(_scmk_rig_math.floor(at[1] + 0.5))
                if ax < 0 or ay < 0 or ax + aw > w or ay + ah > h:
                    say_piece(p["name"], "its art {} ({} x {} at {}, {}) goes past the picture's {} x {}; that piece "
                              "is left out on {}".format(path, aw, ah, ax, ay, w, h, name))
                    arts[p["name"]] = None
                    continue
                arts[p["name"]] = (argba, aw, ah, ax, ay)
                here.append((p["name"], path, ax, ay))
            if arts:
                # kept by the art here (its file and place; a file's bytes are the rig's for its life, see cut_key)
                akey = tuple(sorted((n, None) for n, a in arts.items() if a is None)) + tuple(here)
                got = art_plans.get(akey)
                if got is None:
                    cut_shapes = []
                    for n, shape, sw, sh in shapes:
                        if n in arts:
                            if arts[n] is not None:
                                cut_shapes.append((n, _scmk_rig_art_mask(arts[n], w, h), w, h))
                        else:
                            cut_shapes.append((n, shape, sw, sh))
                    # a piece whose own shape didn't load but has art here: its art is enough
                    known = set(n for n, _, _, _ in shapes)
                    for p in pieces:
                        if p["name"] not in known and arts.get(p["name"]) is not None:
                            cut_shapes.append((p["name"], _scmk_rig_art_mask(arts[p["name"]], w, h), w, h))
                    order = [p["name"] for p in pieces]
                    cut_shapes.sort(key=lambda c: order.index(c[0]))
                    got = art_plans[akey] = (cut_shapes, _scmk_rig_cut_plan(w, h, cut_shapes))
                shapes, plan = got
            if self.cut_every and not here and not any(
                    rgba[(y * w + box[0]) * 4 + 3:(y * w + box[2]) * 4:4].strip(b"\0")
                    for n, box, alpha, g, hole in plan for y in range(box[1], box[3])):
                # nothing of this picture under any cut (an outfit layer see-through there), no art: drawn uncut
                shapes, plan = [], []
            cuts = []
            for n, shape, sw, sh in shapes:
                p = by[n]
                if self.cut_every:
                    fill_path, at = (self.cut_fills.get(name) or {}).get(n, (None, None))
                else:
                    paint_path, fill_path, at = self.cut_paths[p["bone"]]
                fill = None
                if fill_path:
                    try:
                        frgba, fw, fh = _scmk_rig_read_rgba(fill_path)
                        # half up, as the Studio places it (not Python's round to even)
                        fill = (frgba, fw, fh, int(_scmk_rig_math.floor(at[0] + 0.5)),
                                int(_scmk_rig_math.floor(at[1] + 0.5)))
                    except Exception as e:
                        say_piece(n, "its fill {} couldn't be read ({}); its built-in fill is used".format(
                            fill_path, e))
                cuts.append((n, shape, sw, sh, fill, arts.get(n)))
            if not cuts:
                return False
            base, parts = _scmk_rig_cut_pictures(rgba, w, h, cuts, plan, memo)
            if self.cut_every:
                # (1.4.5) a part with nothing in it (the picture see-through under the cut) isn't drawn; the base
                # leaves out every bound piece's bone, the ones whose shaders were made at load (the loader kept
                # only pieces whose painting gives a cut). Nothing under any cut: uncut.
                leave = tuple(self.cut_bones)
                parts = [(n, part, box) for n, part, box in parts if part[3::4].strip(b"\0")]
            else:
                leave = tuple(n for n, part, box in parts)
            if not parts:
                return False

            def how(n):
                # how a part bends: a bound piece by the whole skin, its weights read at the spread point where it
                # has art here or a shape of its own (part 2); a bone-less piece as the base
                p = by[n]
                if not p["bone"]:
                    return "base"
                return "spread" if (arts.get(n) is not None or p["shape"]) else "whole"
            made = {"base": _scmk_rig_surface(base, w, h, name + "#cut"),
                    "parts": [(n, _scmk_rig_part(part, w, box, name + "#" + n), how(n)) for n, part, box in parts],
                    "leave_out": leave}
            log("{}: cut {} made in {:.2f} s".format(where, name, _scmk_rig_time.perf_counter() - start))
            return made

        def _uncut_words(self):
            return "that piece is" if self.cut_pieces_form else "that bone is"

        def cut_key(self):
            # what a rig's cut is made from: rigs with the same key share their pictures
            # (1.4.5) the prepared fills and pictures left uncut too: a rig loaded again with a new fill (the live
            # link) makes its own cut, never the old rig's
            key = (self.cut_where, self.cut_name, _scmk_rig_json.dumps(self.cut_paths, sort_keys=True),
                   tuple(self.size), _scmk_rig_json.dumps(getattr(self, "cut_fills", {}), sort_keys=True),
                   tuple(sorted(getattr(self, "cut_skip", ()))))
            if self.cut_pieces_form:
                # (1.4.5 part 2) the pieces too (their order, shapes and art), and each of their files' size and a
                # digest of its bytes: new art under the same name (the live link) makes its own cut
                key += (_scmk_rig_json.dumps(self.pieces(), sort_keys=True), self._files_digest())
            return key

        def _files_digest(self):
            # (1.4.5 part 2) the size and a digest of every file the pieces' cut reads (paintings, shapes, art and
            # fills), worked out once per rig (kept outside it: a save holds none of it)
            got = _SCMK_RIG_CUT_DIGESTS.get(self)
            if got is not None:
                return got
            paths = set(v[0] for v in self.cut_paths.values())
            for p in self.pieces():
                if p["shape"]:
                    paths.add(p["shape"])
                paths.update(a[0] for a in p["art"].values())
            for by in self.cut_fills.values():
                paths.update(f[0] for f in by.values())
            mod = scmk.mod(self.cut_mod) if self.cut_mod else None
            out = []
            for path in sorted(paths):
                try:
                    data = (mod or scmk.me).read(path)
                    out.append((path, len(data), _scmk_rig_hashlib.blake2b(data, digest_size=16).hexdigest()))
                except Exception:
                    out.append((path, None, None))
            got = _SCMK_RIG_CUT_DIGESTS[self] = tuple(out)
            return got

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

        def at(self, pose, x, y, leave_out=(), spread=None):
            # where (x, y) of the picture goes in this pose, as the skin shader moves it; leave_out (stage 2): bones
            # left out of the skin, as a cut picture's base is drawn; spread (1.4.5 part 2): a bone, whose painting's
            # nearest painted point gives the weights (a bound piece's art past it)
            ax = ay = tot = 0.0
            qx, qy = x, y
            paint = self.spread_paint(spread) if spread else None
            if paint is not None:
                qx, qy = _scmk_rig_spread_near(paint[3], paint[1], paint[2], x, y)
            skin = self.drawn_skin()
            if leave_out:
                skin = tuple(b for b in skin if b[0] not in leave_out)
            row = _scmk_motion_knobs_now()
            grid = row["grid"]
            tier = _scmk_rig_tier_of(row)
            meshed = tier in getattr(self, "meshes", {})
            mapped = self.mesh_layout(skin, tier) if meshed else self.map_layout(skin, grid) if row.get("paint_maps") else ()
            by = self.maps.get("{}x{}".format(grid[0], grid[1]), {})
            for i, (bone, cx, cy, r) in enumerate(skin):
                if i in mapped and meshed:
                    w = self.mesh_value(tier, bone, qx, qy)
                elif i in mapped:
                    w = self._map_value(by[bone], grid, qx, qy)
                else:
                    w = _scmk_rig_math.exp(-((qx - cx) ** 2 + (qy - cy) ** 2) / (r * r)) * self.strength[bone]
                    for dx, dy, dr, ds in self.dabs.get(bone, ()):
                        w += _scmk_rig_math.exp(-((qx - dx) ** 2 + (qy - dy) ** 2) / (dr * dr)) * ds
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
        def skinned(self, picture, pose, grid=None, leave_out=(), spread=None):
            layer = SCMKRigLayer(self, picture, grid, leave_out=leave_out, spread=spread)
            layer.set_pose(pose)
            return layer

        def spread_paint(self, bone):
            # (1.4.5 part 2) a bound piece's bone's painting as the spread reads it: (bytes, pw, ph, its runs), read
            # once and kept outside the rig (a save holds none of it); None when it can't be read or has nothing
            # painted over half (then nothing spreads: each point reads its own weights)
            kept = _SCMK_RIG_PAINTINGS.get(self)
            if kept is None:
                kept = _SCMK_RIG_PAINTINGS[self] = {}
            if bone not in kept:
                got = None
                try:
                    w, h = self.size
                    pw, ph = (w + 3) // 4, (h + 3) // 4
                    paint, a, b = _scmk_rig_read_rgba(self.cut_paths[bone][0])
                    paint = bytearray(paint[3::4])
                    if (a, b) == (pw, ph) and max(paint) >= 128:
                        got = (paint, pw, ph, _scmk_rig_spread_runs(paint, pw, ph))
                except Exception:
                    got = None
                kept[bone] = got
            return kept[bone]

        def is_cut(self, picture):
            # (stage 2) is this picture cut ("cuts" names it, or every picture is cut, 1.4.5), and is its cut made?
            if not self.pieces():
                return False
            name = self.picture_name(picture)
            return name is not None and self.cut_pictures(name) is not None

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
                cut = _scmk_rig_bent_cut(rig, layers, slot, d, pose)
                if cut is not None:
                    return cut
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

    def _scmk_rig_cut_layers(rig, keep, key, picture, pose):
        # (stage 2) a cut picture as its layers, kept in keep under key: (the base, the picture with the holes filled,
        # bent with the cut bones left out; [each part in drawing order]); None for a picture that isn't cut. A part
        # bends as its cut says (part 2): "whole" by the whole skin, "base" as the base, "spread" by the whole skin
        # with its weights read at the spread point of its piece's bone
        if not rig.pieces():
            return None
        name = rig.picture_name(picture)
        cut = rig.cut_pictures(name) if name is not None else None
        if cut is None:
            return None
        layers = []
        bones = dict((p["name"], p["bone"]) for p in rig.pieces())
        for role, slot, d, leave, spread in [("base", ("base",), cut["base"], cut["leave_out"], None)] + \
                [(n, ("part", n), p, cut["leave_out"] if how == "base" else (),
                  bones.get(n) if how == "spread" else None) for n, p, how in cut["parts"]]:
            layer = keep.get((key, "cut") + slot)
            if layer is not None and layer.spread != spread:
                layer = None                      # the same piece bending another way on this picture
            if layer is None:
                layer = keep[(key, "cut") + slot] = rig.skinned(d, pose, leave_out=leave, spread=spread)
                layer.cut_role = role
            else:
                layer.set_picture(d)
                layer.set_pose(pose)
            layer.cut_picture = name if rig.cut_every else None
            layers.append(layer)
        return layers[0], layers[1:]

    def _scmk_rig_bent_cut(rig, keep, key, picture, pose):
        # (stage 2) the cut picture as one group of its layers (the base, then each part); None for any other picture
        got = _scmk_rig_cut_layers(rig, keep, key, picture, pose)
        if got is None:
            return None
        layers = [got[0]] + got[1]
        memo = keep.get((key, "cut"))
        if memo is None or len(memo[0]) != len(layers) or not all(a is b for a, b in zip(memo[0], layers)):
            memo = keep[(key, "cut")] = (tuple(layers), Fixed(*layers, xysize=rig.size))
        return memo[1]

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

    def _scmk_rig_mesh_from(mesh, w, h, values, wpos=None):
        # (the mesh step) a tier's mesh as Ren'Py's mesh: its points, each with its texture place and the drawn mapped
        # bones' values (bytes) / 255, and its triangles; wpos (part 2): each point's spread point (x y a point)
        layout_cls, mesh_cls = _scmk_rig_map_api()
        points, tris = mesh[0], mesh[1]
        layout = layout_cls()
        layout.add_attribute("a_tex_coord", 2)
        vecs = (len(values) + 3) // 4
        for k in range(vecs):
            layout.add_attribute("a_m{}".format(k), 4)
        if wpos is not None:
            layout.add_attribute("a_wpos", 2)
        n = len(points)
        out = mesh_cls(layout, n, len(tris))
        stride = 2 + 4 * vecs + (2 if wpos is not None else 0)
        data = [0.0] * (stride * n)
        data[0::stride] = [x / float(w) for x, y in points]
        data[1::stride] = [y / float(h) for x, y in points]
        for q, vals in enumerate(values):
            data[2 + q::stride] = [b / 255.0 for b in vals]
        if wpos is not None:
            data[2 + 4 * vecs::stride] = wpos[0::2]
            data[3 + 4 * vecs::stride] = wpos[1::2]
        out.set_geometry_data([c for p in points for c in p])
        out.set_attribute_data(data)
        out.set_triangle_data([i for t in tris for i in t])
        return out

    def _scmk_rig_map_mesh(w, h, cols, rows, values, wpos=None):
        # a cols x rows grid over a w x h picture (point j * cols + i at (i w / (cols - 1), j h / (rows - 1)), as the
        # Studio's), each point carrying its texture place and the mapped bones' values (bytes, one a point) / 255;
        # wpos (part 2): each point's spread point (x y a point)
        layout_cls, mesh_cls = _scmk_rig_map_api()
        layout = layout_cls()
        layout.add_attribute("a_tex_coord", 2)
        vecs = (len(values) + 3) // 4
        for k in range(vecs):
            layout.add_attribute("a_m{}".format(k), 4)
        if wpos is not None:
            layout.add_attribute("a_wpos", 2)
        n = cols * rows
        mesh = mesh_cls(layout, n, (cols - 1) * (rows - 1) * 2)
        us = [i / float(cols - 1) for i in range(cols)]
        vs = [j / float(rows - 1) for j in range(rows)]
        xy = [0.0] * (2 * n)
        xy[0::2] = [u * w for v in vs for u in us]
        xy[1::2] = [v * h for v in vs for u in us]
        stride = 2 + 4 * vecs + (2 if wpos is not None else 0)
        data = [0.0] * (stride * n)
        data[0::stride] = [u for v in vs for u in us]
        data[1::stride] = [v for v in vs for u in us]
        for q, vals in enumerate(values):
            data[2 + q::stride] = [b / 255.0 for b in vals]
        if wpos is not None:
            data[2 + 4 * vecs::stride] = wpos[0::2]
            data[3 + 4 * vecs::stride] = wpos[1::2]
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
        leave_out = ()                           # (stage 2) for one from a save made before cuts
        cut_role = None                          # (stage 2) "base", or the part's piece: its picture is its rig's cut
        cut_picture = None                       # (1.4.5) the picture whose cut it is (None: the rig's one cut picture)
        spread = None                            # (1.4.5 part 2) a bone: weights read at its painting's nearest point
        _spread_on = False
        _moved = True                            # a new pose since its last render (only that tells Auto a rig moves)

        def __getstate__(self):
            # a cut layer's picture is made in memory (a surface no save can hold): left out, found again from the rig
            base = getattr(super(SCMKRigLayer, self), "__getstate__", None)
            state = dict(base() if base is not None else self.__dict__)
            if self.cut_role is not None:
                state.pop("picture", None)
            return state
        _meshed = False                          # (the mesh step) for a layer restored from a save made before it

        def after_setstate(self):
            self._mesh = self._mesh_key = self._tex = None
            if self.cut_role is not None and "picture" not in self.__dict__:
                cut = self.rig.cut_pictures(self.cut_picture)
                found = None
                if cut is not None:
                    found = cut["base"] if self.cut_role == "base" else \
                        dict((p[0], p[1]) for p in cut["parts"]).get(self.cut_role)
                # its rig no longer cuts (a changed mod): the picture itself, as the rig names it
                self.picture = found if found is not None else (self.cut_picture or self.rig.cut_name)
            self._tier = None                    # its tier's numbers worked out again (a save from an older kit)

        def __init__(self, rig, picture, grid=None, leave_out=(), spread=None, **properties):
            super(SCMKRigLayer, self).__init__(**properties)
            self.rig, self.picture = rig, picture
            self.leave_out = tuple(leave_out)    # (stage 2) bones left out of its skin: a cut picture's base
            self.spread = spread                 # (1.4.5 part 2) a bound piece's art: its weights read at the spread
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
            if self.leave_out:
                self._skin = tuple(b for b in self._skin if b[0] not in self.leave_out)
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
            # (1.4.5 part 2) the spread needs Ren'Py's mesh internals (the fallback Model can't carry a_wpos): without
            # them the piece bends by its own weights
            self._spread_on = bool(self.spread and not self._use_model and not self._maps_off and _scmk_rig_map_api()
                                   and rig.spread_paint(self.spread) is not None)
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
            return ["renpy.texture", _scmk_rig_shader_name(self.rig.dab_layout(self._skin, self._mapped), self._mapped,
                                                           self._spread_on)]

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
                self._moved = True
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
            if self._moved:
                _scmk_auto_tick()               # Auto measures while rigs move (a held pose drawn again isn't one)
                self._moved = False
            self._sync()
            if self.fallback_model is not None:
                return renpy.display.render.render(self.fallback_model, width, height, st, at)
            w, h = self.rig.size
            cr = renpy.display.im.render_for_texture(self._texture(), w, h, st, at)
            rv = renpy.display.render.Render(w, h)
            rv.blit(cr, (0, 0))
            key = (w, h) + self.grid + (self._mapped, self._meshed and self._tier, self._spread_key(w, h))
            if self._mesh_key != key and self._meshed:
                try:
                    mesh = self.rig.meshes[self._tier]
                    values = [mesh[3][self._skin[i][0]] for i in self._mapped]
                    wpos = None
                    if self._spread_on:
                        need = _scmk_rig_spread_need(mesh[0], mesh[1], self._spread_key(w, h)[1])
                        wpos, values = self._spread(mesh[0], need, values,
                                                    lambda bone, x, y: self.rig.mesh_value(self._tier, bone, x, y))
                    self._mesh = _scmk_rig_mesh_from(mesh, w, h, values, wpos)
                    self._mesh_key = key
                    self.meshes_made += 1
                except Exception:
                    # this Ren'Py's mesh calls differ: maps off for this layer (the mesh too), its dabs drawn instead
                    self._maps_off, self._tier = True, None
                    self._sync()
                    key = (w, h) + self.grid + (self._mapped, False, self._spread_key(w, h))
            if self._mesh_key != key:
                cols, rows = self.grid
                if self._mapped or self._spread_on:
                    try:
                        by = self.rig.maps["{}x{}".format(*self.grid)] if self._mapped else {}
                        values = [by[self._skin[i][0]] for i in self._mapped]
                        wpos = None
                        if self._spread_on:
                            # (1.4.5 part 2) each point's spread point, the maps' values read there
                            xs = [i / float(cols - 1) * w for i in range(cols)]
                            ys = [j / float(rows - 1) * h for j in range(rows)]
                            points = [(x, y) for y in ys for x in xs]
                            need = _scmk_rig_spread_need_grid(xs, ys, self._spread_key(w, h)[1])
                            wpos, values = self._spread(points, need, values, lambda bone, x, y: self.rig._map_value(
                                by[bone], self.grid, x, y))
                        self._mesh = _scmk_rig_map_mesh(w, h, cols, rows, values, wpos)
                    except Exception:
                        # this Ren'Py's mesh calls differ: maps off for this layer, its dabs drawn instead
                        self._maps_off, self._tier = True, None
                        self._sync()
                if not self._mapped and not self._spread_on:
                    self._mesh = _scmk_rig_mesh_api().texture_grid_mesh(self.grid[0], self.grid[1], 0.0, 0.0, w, h,
                                                                        0.0, 0.0, 1.0, 1.0)
                self._mesh_key = (w, h) + self.grid + (self._mapped, False, self._spread_key(w, h))
                self.meshes_made += 1
            rv.mesh = self._mesh
            for s in self.shaders:
                rv.add_shader(s)
            for k, v in self.u.items():
                rv.add_uniform(k, v)
            return rv

    def _scmk_rig_layer_spread_key(layer, w, h):
        # (1.4.5 part 2) what the layer's spread is made from: (its bone, the part's box) or None
        if not layer._spread_on:
            return None
        return (layer.spread, getattr(layer.picture, "_scmk_box", None) or (0, 0, w, h))

    def _scmk_rig_layer_spread(layer, points, need, values, value_at):
        # (1.4.5 part 2) the spread points of a layer's mesh points, and the mapped bones' values read there (a
        # point that is its own spread point keeps its value): (wpos, values). (The final review) kept per rig, by
        # the bone, the part's box and the mesh, so a part whose picture swaps back and forth (outfit stages) works
        # them out once, not on each swap during play
        kept = _SCMK_RIG_SPREADS.get(layer.rig)
        if kept is None:
            kept = _SCMK_RIG_SPREADS[layer.rig] = {}
        key = (layer.spread, layer._spread_key(*layer.rig.size)[1], layer._mapped, layer._meshed and layer._tier,
               tuple(layer.grid), len(points))
        got = kept.get(key)
        if got is None:
            got = kept[key] = _scmk_rig_layer_spread_made(layer, points, need, values, value_at)
        return got

    def _scmk_rig_layer_spread_made(layer, points, need, values, value_at):
        paint, pw, ph, runs = layer.rig.spread_paint(layer.spread)
        wpos = _scmk_rig_spread_points(runs, pw, ph, points, need)
        out = []
        for i, vals in zip(layer._mapped, values):
            bone = layer._skin[i][0]
            vals = list(vals)
            for n in need:
                qx, qy = wpos[2 * n], wpos[2 * n + 1]
                if (qx, qy) != tuple(points[n]):
                    vals[n] = value_at(bone, qx, qy) * 255.0 / 20.0
            out.append(vals)
        return wpos, out

    SCMKRigLayer._spread_key = _scmk_rig_layer_spread_key
    SCMKRigLayer._spread = _scmk_rig_layer_spread

    _SCMK_RIG_CUTS = _scmk_rig_weakref.WeakKeyDictionary()    # (stage 2) rig -> its cut pictures (False: none)
    _SCMK_RIG_CUT_PLANS = _scmk_rig_weakref.WeakKeyDictionary()     # (1.4.5) rig -> (its paintings, their cut plan)
    _SCMK_RIG_CUT_TWINS = _scmk_rig_weakref.WeakValueDictionary()   # a rig's cut_key() -> the rig that made them
    _SCMK_RIG_CUT_DIGESTS = _scmk_rig_weakref.WeakKeyDictionary()   # (part 2) rig -> its cut files' sizes and digests
    _SCMK_RIG_PAINTINGS = _scmk_rig_weakref.WeakKeyDictionary()     # (part 2) rig -> {bone: its painting, spread}
    _SCMK_RIG_SPREADS = _scmk_rig_weakref.WeakKeyDictionary()       # (part 2) rig -> {(bone, box, mesh): spread}

    def _scmk_rig_read_rgba(path):
        # a picture's pixels as (bytearray, w, h), R G B A a pixel, straight alpha: Ren'Py loads it (by reference: a
        # game picture stays the game's, read into memory only), its rows read from the surface
        import ctypes
        surf = renpy.display.im.Image(path).load()
        w, h = surf.get_size()
        if surf.get_bytesize() != 4 or tuple(surf.get_masks()) != (0xff, 0xff00, 0xff0000, 0xff000000):
            raise ValueError("its pixels aren't laid out as this kit reads them")
        surf.lock()
        try:
            p, pitch = surf._pixels_address, surf.get_pitch()
            data = bytearray(b"".join(ctypes.string_at(p + y * pitch, w * 4) for y in range(h)))
        finally:
            surf.unlock()
        return data, w, h

    def _scmk_rig_part(rgba, w, box, name):
        # (1.4.5) a cut part kept as its box only (the rest is see-through), placed there on a picture of the
        # rig's size when its texture is made (Ren'Py's im.Composite: the whole picture isn't kept)
        x0, y0, x1, y1 = box
        rows = bytearray()
        for y in range(y0, y1):
            rows += rgba[(y * w + x0) * 4:(y * w + x1) * 4]
        size = (w, len(rgba) // (4 * w))
        part = _SCMK_IM.Composite(size, (x0, y0), _scmk_rig_surface(rows, x1 - x0, y1 - y0, name), cache=False)
        part._scmk_box = tuple(box)           # (part 2) where it isn't see-through: the spread is worked out there
        return part

    def _scmk_rig_surface(rgba, w, h, name):
        # bytes (R G B A, straight alpha) as an in-memory picture Ren'Py draws like any other (never written)
        surf = renpy.display.pgrender.surface((w, h), True)
        surf.from_data(bytes(rgba))
        return _SCMKSurface(surf, name)

    def _scmk_rig_load_cuts(rig, skin_path, mod):
        # stage 2: a rig's "cuts" checked (each problem one line in the log, that bone or the rig uncut), the files
        # each cut bone needs found beside the skin
        spec = rig.cuts_spec
        if spec is None:
            return
        folder = skin_path.replace("\\", "/").rpartition("/")[0]

        def beside(name):
            return folder + "/" + name if folder else name

        def say(msg):
            mod.log("{}: {}".format(skin_path, msg))

        def named(p):
            # a picture as "fills", "skip" and a piece's "art" name it: a game path, or a file beside the skin
            p = p.replace("\\", "/")
            return p if "/" in p else beside(p)
        if isinstance(spec, _SCMK_RIG_DICT) and "pieces" in spec:
            # (1.4.5 part 2) the pieces form
            if "bones" in spec:
                say('"cuts" has both "pieces" and "bones": "bones" is left out')
            if not _scmk_rig_load_pieces(rig, spec, skin_path, mod, beside, named, say):
                return
            _scmk_rig_load_fills(rig, spec, mod, beside, named, say, [p["name"] for p in rig.cut_pieces])
            return
        if not isinstance(spec, _SCMK_RIG_DICT) or not isinstance(spec.get("bones"), _SCMK_RIG_DICT):
            say('"cuts" is not {"bones": {bone: {...}}, "fills": {...}, "skip": [...]}; the rig draws uncut')
            return
        # (1.4.5) without "picture": every picture the rig bends is cut; with it, that one picture (1.4.0)
        every = "picture" not in spec
        pic = spec.get("picture")
        if not every and (not isinstance(pic, str) or not pic):
            say("\"cuts\" needs \"picture\", the picture cut (as the rig's draws name it); the rig draws uncut")
            return
        order = [b[0] for b in rig.skin]
        paths = {}
        for bone, entry in spec["bones"].items():
            if bone not in order:
                say("cut {0}: the skin has no bone {0}; that bone is drawn uncut".format(bone))
                continue
            if bone == order[0]:
                say("cut {}: it is the first bone, which holds the rest; that bone is drawn uncut".format(bone))
                continue
            paint = beside("paint/{}.png".format(bone))
            if not mod.loadable(paint):
                say("cut {}: no painting ({}); that bone is drawn uncut".format(bone, paint))
                continue
            fill = None
            if every:
                pass                                    # its fills are in "fills", by picture
            elif not isinstance(entry, _SCMK_RIG_DICT):
                say('cut {}: is not {{}} or {{"fill": "fill/{}.png", "at": [x, y]}}; its built-in fill is used'.format(
                    bone, bone))
            elif entry.get("fill") is not None or entry.get("at") is not None:
                f, at = entry.get("fill"), entry.get("at")
                if not (isinstance(f, str) and f and isinstance(at, _SCMK_RIG_LIST) and len(at) == 2
                        and all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in at)):
                    say('cut {}: "fill" and "at" go together ("fill": "fill/{}.png", "at": [x, y]); its built-in '
                        'fill is used'.format(bone, bone))
                elif not mod.loadable(beside(f)):
                    say("cut {}: its fill {} is not there; its built-in fill is used".format(bone, beside(f)))
                else:
                    fill = (beside(f), (float(at[0]), float(at[1])))
            paths[bone] = (paint, fill[0] if fill else None, fill[1] if fill else None)
        rig.cut_bones = tuple(b for b in order if b in paths)
        rig.cut_paths, rig.cut_where, rig.cut_mod = paths, skin_path, getattr(mod, "id", None)
        rig.cut_every = every
        # (1.4.5 part 2) each cut bone is the piece of its name, in skin order
        rig.cut_pieces = tuple(_scmk_rig_piece(b, b) for b in rig.cut_bones)
        if not every:
            rig.cut_name = pic if "/" in pic else beside(pic)
            return
        rig.cut_name = None
        _scmk_rig_load_fills(rig, spec, mod, beside, named, say, paths)

    def _scmk_rig_load_fills(rig, spec, mod, beside, named, say, names):
        # (1.4.5) "fills" {picture: {piece: {"fill": file, "at": [x, y]}}} and "skip" [picture, ...]; names: the
        # pieces (part 1: the cut bones) a fill may be for
        fills = {}
        given = spec.get("fills", {})
        if not isinstance(given, _SCMK_RIG_DICT) or not all(isinstance(v, _SCMK_RIG_DICT) for v in given.values()):
            say('"fills" is not {picture: {bone: {"fill": file, "at": [x, y]}}}; every cut picture gets its built-in '
                'fill')
            given = {}
        for picture, bones in given.items():
            for bone, entry in bones.items():
                if bone not in names:
                    continue
                f = entry.get("fill") if isinstance(entry, _SCMK_RIG_DICT) else None
                at = entry.get("at") if isinstance(entry, _SCMK_RIG_DICT) else None
                if not (isinstance(f, str) and f and isinstance(at, _SCMK_RIG_LIST) and len(at) == 2
                        and all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in at)):
                    say('cut {} on {}: "fill" and "at" go together ("fill": file, "at": [x, y]); its built-in fill is '
                        'used'.format(bone, picture))
                elif not mod.loadable(beside(f)):
                    say("cut {} on {}: its fill {} is not there; its built-in fill is used".format(
                        bone, picture, beside(f)))
                else:
                    fills.setdefault(named(picture), {})[bone] = (beside(f), (float(at[0]), float(at[1])))
        skip = spec.get("skip", [])
        if not isinstance(skip, _SCMK_RIG_LIST) or not all(isinstance(p, str) and p for p in skip):
            say('"skip" is not a list of pictures; no picture is left uncut')
            skip = []
        rig.cut_fills, rig.cut_skip = fills, frozenset(named(p) for p in skip)

    def _scmk_rig_cut_paints_ok(rig, skin_path, mod):
        # (1.4.5) the every-picture form at load: a cut bone whose painting can't be read or is another size is
        # dropped now (said once), and one painted nowhere over half when a piece is shaped by it alone, so the bones
        # every cut picture's base leaves out are the ones whose shaders are made at load. (Part 2) a piece's shape
        # is read too: the picture's size, something in it, or that piece is dropped. Only the paintings and shapes
        # are read; no picture is cut now.
        w, h = rig.size
        pw, ph = (w + 3) // 4, (h + 3) // 4
        bad, empty = {}, set()
        for bone in rig.cut_bones:
            path = rig.cut_paths[bone][0]
            try:
                paint, a, b = _scmk_rig_read_rgba(path)
                if (a, b) != (pw, ph):
                    bad[bone] = "the painting is {} x {}, not {} x {}".format(a, b, pw, ph)
                elif _scmk_rig_cut_box(bytearray(paint[3::4]), pw, ph, w, h) is None:
                    empty.add(bone)
            except Exception as e:
                bad[bone] = "its painting {} couldn't be read ({})".format(path, e)
        kept = []
        for p in rig.pieces():
            bone, why = p["bone"], None
            if bone in bad:
                why = bad[bone]
            elif bone in empty and not p["shape"] and not p["art"]:
                why = "nothing painted over half"
            elif p["shape"]:
                # (the final review) its size from the file's header: no shape is decoded at load (game start); one
                # with nothing in it is said when a picture is first cut
                size = None
                try:
                    size = _scmk_rig_png_size(mod.read(p["shape"]))
                except Exception as e:
                    why = "its shape {} couldn't be read ({})".format(p["shape"], e)
                if size is not None and size != (w, h):
                    why = "its shape {} is {} x {}, not {} x {}".format(p["shape"], size[0], size[1], w, h)
            if not why:
                kept.append(p)
            elif rig.cut_pieces_form:
                mod.log("{}: piece {}: {}; that piece is left out".format(skin_path, p["name"], why))
            else:
                mod.log("{}: cut {}: {}; that bone is drawn uncut".format(skin_path, bone, why))
        rig.cut_pieces = tuple(kept)
        bound = set(p["bone"] for p in kept if p["bone"])
        rig.cut_bones = tuple(b for b in rig.cut_bones if b in bound)

    def _scmk_rig_png_size(data):
        # (1.4.5 part 2) a PNG file's width and height from its header (None: not a PNG this reads)
        if len(data) >= 24 and data[:8] == b"\x89PNG\r\n\x1a\n" and data[12:16] == b"IHDR":
            return _scmk_rig_struct.unpack(">II", bytes(data[16:24]))
        return None

    def _scmk_rig_piece(name, bone, shape=None, art=None):
        # (1.4.5 part 2) one piece of a rig's cut
        return {"name": name, "bone": bone, "shape": shape, "art": art if art is not None else {}}

    def _scmk_rig_num_pair(v):
        return isinstance(v, _SCMK_RIG_LIST) and len(v) == 2 and \
            all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in v)

    def _scmk_rig_load_pieces(rig, spec, skin_path, mod, beside, named, say):
        # (1.4.5 part 2) "cuts": {"pieces": [{"name", "bone"?, "shape"?, "art"?: {picture: {"file", "at"}}}, ...]}:
        # each piece checked (a problem: one line, that piece left out), its files found beside the skin. False when
        # "pieces" isn't a list (the rig draws uncut)
        given = spec.get("pieces")
        if not isinstance(given, _SCMK_RIG_LIST):
            say('"cuts": "pieces" is not a list of pieces ({"name": name, "bone": bone, "shape": file, "art": '
                '{...}}); the rig draws uncut')
            return False
        order = [b[0] for b in rig.skin]
        pieces, seen = [], set()
        for i, p in enumerate(given):
            name = p.get("name") if isinstance(p, _SCMK_RIG_DICT) else None
            if not isinstance(name, str) or not _scmk_rig_re.match(r"^[a-z][a-z0-9_]*\Z", name):
                say("piece {}: its name {} is not small letters, digits and _ (a letter first); that piece is left "
                    "out".format(i + 1, _scmk_rig_json.dumps(name)))
                continue
            if name in seen:
                say("piece {}: the name is there twice; the second is left out".format(name))
                continue
            seen.add(name)
            bone, shape, art = p.get("bone"), p.get("shape"), p.get("art", {})
            why = None
            if bone is not None and (not isinstance(bone, str) or bone not in order):
                why = "the skin has no bone {}".format(bone)
            elif bone is not None and bone == order[0]:
                why = "its bone {} is the first bone, which holds the rest".format(bone)
            elif bone is not None and not mod.loadable(beside("paint/{}.png".format(bone))):
                why = "no painting ({}) for its bone".format(beside("paint/{}.png".format(bone)))
            elif shape is not None and (not isinstance(shape, str) or not shape):
                why = '"shape" is not a file name'
            elif shape is not None and not mod.loadable(beside(shape)):
                why = "its shape {} is not there".format(beside(shape))
            elif bone is None and shape is None:
                why = 'it needs a "bone" or a "shape"'
            elif not isinstance(art, _SCMK_RIG_DICT):
                why = '"art" is not {picture: {"file": file, "at": [x, y]}}'
            arts = {}
            for picture, entry in (art.items() if why is None else ()):
                f = entry.get("file") if isinstance(entry, _SCMK_RIG_DICT) else None
                at = entry.get("at") if isinstance(entry, _SCMK_RIG_DICT) else None
                if not (isinstance(f, str) and f and _scmk_rig_num_pair(at)):
                    why = 'its art on {}: "file" and "at" go together ("file": file, "at": [x, y])'.format(picture)
                elif not mod.loadable(beside(f)):
                    why = "its art {} is not there".format(beside(f))
                else:
                    arts[named(picture)] = (beside(f), (float(at[0]), float(at[1])))
                    continue
                break
            if why:
                say("piece {}: {}; that piece is left out".format(name, why))
                continue
            pieces.append(_scmk_rig_piece(name, bone, beside(shape) if shape is not None else None, arts))
        rig.cut_pieces, rig.cut_pieces_form = tuple(pieces), True
        bound = set(p["bone"] for p in pieces if p["bone"])
        rig.cut_bones = tuple(b for b in order if b in bound)
        rig.cut_paths = dict((b, (beside("paint/{}.png".format(b)), None, None)) for b in rig.cut_bones)
        rig.cut_where, rig.cut_mod, rig.cut_every, rig.cut_name = skin_path, getattr(mod, "id", None), True, None
        return True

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
        _scmk_rig_load_cuts(rig, skin_path, mod)
        if rig.cut_pieces and rig.cut_every:
            _scmk_rig_cut_paints_ok(rig, skin_path, mod)
        # (stage 2) the cut made now, at load (never while it plays); it logs what goes wrong
        cut = rig.cut_pictures(log=mod.log) if rig.cut_bones and not rig.cut_every else None
        spreads = rig.cut_every and _scmk_rig_map_api() and any(
            p["bone"] and (p["shape"] or p["art"]) for p in rig.pieces())
        try:
            rig.shader = _scmk_rig_shaders(rig.dab_layout(rig.skin))
            for tier in SCMK_TIERS:              # a smaller skin at a lower tier: its shader made now too
                row = _scmk_motion_knobs_now(tier)
                whole = rig.drawn_skin(tier)
                # a cut picture's base draws the skin without the cut bones: its shaders too
                leave = cut["leave_out"] if cut else (rig.cut_bones if rig.cut_every else ())
                skins = [whole] + ([tuple(b for b in whole if b[0] not in leave)] if leave else [])
                for drawn in skins:
                    # (1.4.5 part 2) a bound piece with art or a shape bends by the whole skin read at its spread
                    # points: those variants too
                    for spread in ((False, True) if drawn is whole and spreads else (False,)):
                        mapped = rig.map_layout(drawn, row["grid"]) if row.get("paint_maps") and _scmk_rig_map_api() \
                            else ()
                        _scmk_rig_shaders(rig.dab_layout(drawn), (), spread)
                        if mapped:
                            _scmk_rig_shaders(rig.dab_layout(drawn, mapped), mapped, spread)
                        meshed = rig.mesh_layout(drawn, tier) if _scmk_rig_map_api() else ()
                        if meshed:
                            _scmk_rig_shaders(rig.dab_layout(drawn, meshed), meshed, spread)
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
