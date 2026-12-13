#=============================================================================
# scmk_68_rigscene.rpy  (SC Mod Kit)
#=============================================================================
#
# A scene on a rig, as data: a scene.json next to the rig's skeleton.json and skin.json says which of the game's
# pictures the rig draws and how, and the kit plays it. The mod that ships it decides where it runs (its `active`
# function); the descriptor says in which phase of the scene (`when`) and what holds it still (`hold`).
#
#   SCENE = scmk.motion.rig_scene("rigs/myscene/scene.json", mod=MYMOD, active=lambda: my_switch_on(),
#                                 clock=MY_CLOCK, amount=lambda: my_force())
#   if SCENE is None: the game's pictures stay as they are (the log says why)
#
# Four kinds of drawing, which can be stacked in a group: a picture bent by the skin ("skin"), a picture riding one
# bone ("ride"), a picture seen through a shape ("mask"), a rectangle of a picture ("cut", a picture with "cut").
# Every layer is kept from frame to frame and only its numbers change; one pose a frame for the whole scene.
#
# General: it names no scene and no picture of the game.

## api-section: Motion
## api: scmk.motion.rig_scene(path, mod=None, active=None, clock=None, amount=None, apply=True) -> RigScene or None
## A scene on a rig from its descriptor, `path` (a `scene.json`; its rig files are named in it, next to it). The descriptor: `"format": 1`; `"skeleton"`, `"skin"` (file names); `"anim"` (the skeleton's animation, its first if left out; without a clock, its first with a length); `"images"` (the prefix of the game's image names it replaces) and `"files"` (the folder of the files the game's screen adds by path, or a `Transform` of a path); `"when"` {"store": "dotted.name", "is": value} or {"store": ..., "in": [values]} or {"shows": name or [names]} (the scene's phase where the rig draws; or `"when_fn"`, the name of a function in the store; `shows`: one of those pictures of the game is on screen, a layer of the scene drew it within the last 0.25 s, a name as a layer's `"for"` names it, one no layer catches refused); `"anims"` [{"when": ..., "anim": name, "pace": n, "deep": share}, ..., {"anim": name}] (the animation each frame: the first whose condition holds; `deep`, the share of the stroke where it is deepest, where a frozen hold stays, its furthest move if left out, one per animation; `pace`, a whole number of strokes per clock stroke, 1 if left out; or `strokes`, a whole number of clock strokes for one of its own; an entry with `"mix": true` is added on top of that one while its condition holds, each at its own pace, held at its own deepest moment); `"clock"` {"offset": strokes}; `"hold"` {"run": name, "freeze": name} (store names: while `run` is False the pose stays, at the deepest moment if `freeze` isn't None, at rest otherwise); `"needs"` {"bones": [...], "points": [...], "files": [...], "rigs": [...]} (checked when it loads); `"rigs"` {name: {"skeleton": file, "skin": file, "anim": name}} (small rigs of the scene's own, `"strokes": n` for one slower than the clock, files in its folder, each made on a picture the size of the scene's: a tongue on a skin of its own); `"pictures"` {name: {"file": path, "crop": "rig", "cut": [x, y, w, h], "at": [x, y], "matrix": [a, b, c, d, tx, ty]} or {"frames": "path{:02d}.webp", "count": n, "at": [x, y]}} (a path without a folder is the rig's folder; `at`: a smaller picture placed there; `matrix`: laid out by that fixed affine, (x, y) to (a x + b y + tx, c x + d y + ty), after `at`, in the rig picture's pixels; a set of frames: the first at rest, the last all the way in, no `matrix`); `"layers"` [{"for": {"image" | "image_prefix" | "file" | "file_prefix": name}, "when": ..., "draw": draw}] (a layer's own `"when"`: drawn by the rig only while it holds too). A draw is one of `{"skin": picture}`, `{"ride": bone, "picture": picture, "bend": true, "move": "translate", "follow": point, "edge": [x0, x1], "grid": knob}`, `{"mask": draw, "shape": draw or {"ref": n}}`, `{"cut": picture}`, `{"frames": set, "ride": bone, "offset": strokes, "loop": true, "strokes": n}` (the frame for how deep the stroke is now, or `offset` strokes on (0 to below 1) while the stroke runs, riding the bone if given; `loop`: first to last and round again; `strokes`: a stroke of its own that many clock strokes long; a held pose holds every draw at the held moment), `{"rig": name, "picture": picture, "ride": bone, "offset": strokes}` (the picture bent by one of the scene's own rigs, posed by its animation at the scene's clock, `offset` strokes on, held as the scene is; riding the main rig's bone if given), `{"group": [draw, ...]}`, each with an optional `"tier": knob` (drawn only where that quality knob is true) and `"when"` (only while that holds), `"else": draw` otherwise. The picture `"self"` is the game's own. `active`: a function, the mod's own gate (its switches, where it may run). `clock`: a `scmk.motion.Clock` (one stroke = the animation). `amount`: a function, the moves' force (1 = as made); the descriptor's `"amount_max": n` draws a force above n as n. None, with one line in `mod`'s log naming the problem, when anything in it is wrong: the game's pictures then show as they are.
## api: RigScene.on() -> bool
## True while the rig draws the scene: `active()`, the descriptor's `when`, and a renderer with shaders.
## api: RigScene.anims_now() -> [(anim, pace), ...]
## The animations playing now, each with its pace (strokes per clock stroke: `"pace"`'s whole number, or 1/n for an entry with `"strokes": n`, so 0.5 for two clock strokes): the one `"anims"` picks first, then each `"mix": true` entry whose condition holds, added on top. A mix whose check fails is left out (once in the log); the others still play.
## api: RigScene.shows(name) -> bool
## True while the game's picture by that name (as a layer's `"for"` names it: an image name after `"images"`, or a file name) is on screen: a layer of the scene drew it within the last `SCMK_RIG_SHOWS_FOR` (0.25) seconds, or in the frame before this one however long that was (after a pause or a slow frame the picture of the frame before still counts). The condition `{"shows": ...}` asks it.
## api: RigScene.subrigs -> {name: Rig}
## The scene's own small rigs (its descriptor's `"rigs"`), by name.
## api: RigScene.subpose_now(name, offset=0.0) -> pose
## One of the scene's own rigs posed now: its animation at the scene's clock, `offset` strokes on, held as the scene is held (at its own deepest moment, or at rest); worked out once a frame. The `{"rig": name}` draw uses it; a draw of your own can too.
## api: RigScene.ready() -> bool
## True while the rig may draw here, whatever the scene's phase: `active()` and a renderer with shaders (`on()` adds the descriptor's `when`). For a mod that picks the game's picture itself and must know beforehand whether the rig will draw it.
## api: RigScene.reload() -> None or str
## The scene read again from its files into this same object (what holds it keeps working; its pictures drawn by the new layers from the next frame): None, or why not (the reason also in its mod's log), the scene then as it was. Layers added, taken out or moved (or another `"images"` or `"files"`) aren't swapped in: it gives `SCMK_RS_LAYERS_CHANGED`, and a reload of the scripts reads the scene. SC Mod Studio's live link calls it when one of its files is saved (1.1).
## api: RigScene.read_files() -> set of str
## Every file the scene reads: its descriptor, its rig's skeleton and skin, its own small rigs', its pictures and frames; lower case, with "/".

init -870 python:

    import json as _scmk_rs_json
    import math as _scmk_rs_math
    import builtins as _scmk_rs_builtins

    _SCMK_RS_LIST, _SCMK_RS_DICT = _scmk_rs_builtins.list, _scmk_rs_builtins.dict
    _SCMK_RS_FOR = ("image", "image_prefix", "file", "file_prefix")
    _SCMK_RS_DRAWS = ("skin", "ride", "mask", "cut", "group", "frames", "rig")
    # the keys each kind of draw may have (any other is a misspelling, found when the scene loads)
    _SCMK_RS_KEYS = {"skin": ("skin",), "cut": ("cut",), "group": ("group",), "mask": ("mask", "shape"),
                     "frames": ("frames", "ride", "offset", "loop", "strokes"), "rig": ("rig", "picture", "ride", "offset"),
                     "ride": ("ride", "picture", "bend", "move", "follow", "edge", "grid")}
    _SCMK_RS_NO_EDGE = (1.0e9, 2.0e9)        # a slide with no "edge": apart in float32 too, so it never fades
    SCMK_RIG_HOLD_POLL = 0.1                 # seconds between redraws while a pose is held
    SCMK_RIG_SHOWS_FOR = 0.25                # {"shows": name}: drawn by the scene this recently, it is on screen

    def _scmk_rs_num(v):
        return isinstance(v, (int, float)) and not isinstance(v, bool)

    def _scmk_rs_str(v):
        return isinstance(v, str) and v != ""

    def _scmk_rs_strokes(spec, where):
        # "strokes": n, a whole number of clock strokes for one of its own (slower than the clock); 1 if left out
        n = spec.get("strokes", 1)
        if not (isinstance(n, int) and not isinstance(n, bool) and n >= 1):
            raise ValueError('{}: "strokes" is a whole number of clock strokes, 1 or more'.format(where))
        return n

    def _scmk_rs_rate(entry):
        # an "anims" entry's strokes of its own per clock stroke: its "pace", or 1 / its "strokes"
        if "strokes" in entry:
            return 1.0 / entry["strokes"]
        return entry.get("pace", 1)

    _SCMK_RS_WHEN_RULE = ('{"store": "dotted.name", "is": value}, {"store": "dotted.name", "in": [values]} or '
                          '{"shows": name or [names]}')

    def _scmk_rs_when_ok(when):
        # a condition on one store value: equal to one value ("is"), or one of several ("in"); or on the game's
        # pictures on screen ("shows": a picture's name as a layer's "for" names it, or a list of them)
        if isinstance(when, _SCMK_RS_DICT) and set(when) == {"shows"}:
            names = when["shows"] if isinstance(when["shows"], _SCMK_RS_LIST) else [when["shows"]]
            return bool(names) and all(_scmk_rs_str(n) for n in names)
        if not isinstance(when, _SCMK_RS_DICT) or not _scmk_rs_str(when.get("store")):
            return False
        keys = set(when) - {"store"}
        if keys == {"is"}:
            return True
        return keys == {"in"} and isinstance(when["in"], _SCMK_RS_LIST)

    class _SCMKRigSceneReader(object):
        # reads a descriptor and checks all of it, so a frame never meets a wrong one
        def __init__(self, data, rig, folder, mod, subrigs=None):
            self.data, self.rig, self.folder, self.mod = data, rig, folder, mod
            self.subrigs = subrigs or {}
            self.ids = 0
            self.pictures = {}
            for name, spec in (data.get("pictures") or {}).items():
                self.pictures[name] = self.read_picture(name, spec)

        def path(self, p):
            return p if "/" in p else self.folder + p

        def read_picture(self, name, spec):
            if isinstance(spec, _SCMK_RS_DICT) and "frames" in spec:
                # a set of pictures (baked frames, the first at rest, the last all the way in), placed at "at"
                pattern, count, at = spec.get("frames"), spec.get("count"), spec.get("at")
                if not (_scmk_rs_str(pattern) and isinstance(count, int) and not isinstance(count, bool)
                        and count > 0 and isinstance(at, _SCMK_RS_LIST) and len(at) == 2
                        and all(_scmk_rs_num(v) for v in at)):
                    raise ValueError('picture "{}": {{"frames": "path{{:02d}}.webp", "count": n, "at": [x, y]}}'.format(
                        name))
                if "matrix" in spec:
                    raise ValueError('picture "{}": a set of frames takes no "matrix"'.format(name))
                files = []
                for i in range(count):
                    try:
                        path = self.path(pattern.format(i))
                    except (IndexError, KeyError, ValueError):
                        raise ValueError('picture "{}": "frames" is a path with one {{}} for the number'.format(name))
                    if not self.mod.loadable(path):
                        raise ValueError('picture "{}": {} not found'.format(name, path))
                    files.append(path)
                return {"frames": files, "at": (at[0], at[1])}
            if not isinstance(spec, _SCMK_RS_DICT) or not _scmk_rs_str(spec.get("file")):
                raise ValueError('picture "{}" has no "file"'.format(name))
            out = {"file": self.path(spec["file"])}
            if not self.mod.loadable(out["file"]):
                raise ValueError('picture "{}": {} not found'.format(name, out["file"]))
            if "crop" in spec:
                if spec["crop"] != "rig":
                    raise ValueError('picture "{}": "crop" can only be "rig"'.format(name))
                out["crop"] = True
            if "cut" in spec:
                cut = spec["cut"]
                if not (isinstance(cut, _SCMK_RS_LIST) and len(cut) == 4 and all(_scmk_rs_num(v) for v in cut)):
                    raise ValueError('picture "{}": "cut" is [x, y, w, h]'.format(name))
                out["cut"] = tuple(cut)
            if "at" in spec:
                at = spec["at"]
                if not (isinstance(at, _SCMK_RS_LIST) and len(at) == 2 and all(_scmk_rs_num(v) for v in at)):
                    raise ValueError('picture "{}": "at" is [x, y]'.format(name))
                out["at"] = (at[0], at[1])
            if "matrix" in spec:
                # laid out by one fixed affine: its point (x, y) goes to (a x + b y + tx, c x + d y + ty)
                m = spec["matrix"]
                if not (isinstance(m, _SCMK_RS_LIST) and len(m) == 6 and all(_scmk_rs_num(v) for v in m)
                        and abs(m[0] * m[3] - m[1] * m[2]) > 1e-6):
                    raise ValueError('picture "{}": "matrix" is [a, b, c, d, tx, ty], (x, y) to (a x + b y + tx, '
                                     'c x + d y + ty), not flat'.format(name))
                out["matrix"] = tuple(float(v) for v in m)
            return out

        def picture(self, name, where, frames=False):
            # a picture by name ("self": the game's): a set of frames only for a "frames" draw, and only there
            if name == "self" and not frames:
                return name
            if name in self.pictures and ("frames" in self.pictures[name]) == frames:
                return name
            raise ValueError('{}: no {} "{}"'.format(where, "set of frames" if frames else "picture", name))

        def bone(self, name, where):
            if name not in self.rig.parent:
                raise ValueError('{}: the skeleton has no bone "{}"'.format(where, name))
            return name

        def point(self, name, where):
            v = self.rig.data.get(name) if isinstance(name, str) else None
            if not (isinstance(v, _SCMK_RS_LIST) and len(v) == 2 and all(_scmk_rs_num(x) for x in v)):
                raise ValueError('{}: skin.json has no point "{}": [x, y]'.format(where, name))
            return name

        def knob(self, name, where, grid=False):
            rows = SCMK_TIER_KNOBS.values()
            if not isinstance(name, str) or any(name not in row for row in rows):
                raise ValueError('{}: no quality knob "{}"'.format(where, name))
            if grid and not all(isinstance(row[name], tuple) and len(row[name]) == 2 for row in rows):
                raise ValueError('{}: the quality knob "{}" is not a grid'.format(where, name))
            return name

        def draw(self, d, where, group=None):
            if not isinstance(d, _SCMK_RS_DICT):
                raise ValueError("{}: a draw is an object".format(where))
            kinds = [t for t in _SCMK_RS_DRAWS if t in d]
            if "frames" in kinds:
                kinds = ["frames"]                  # its "ride" is the bone it rides, not a second kind
            elif "rig" in kinds:
                kinds = ["rig"]                     # the same
            if len(kinds) != 1:
                raise ValueError("{}: a draw is one of {}, not {}".format(where, ", ".join(_SCMK_RS_DRAWS),
                                                                       ", ".join(sorted(d)) or "nothing"))
            t = kinds[0]
            unknown = sorted(k for k in d if k not in _SCMK_RS_KEYS[t] + ("tier", "when", "else"))
            if unknown:
                raise ValueError('{}: a "{}" draw has no key {}'.format(where, t, ", ".join(
                    '"{}"'.format(k) for k in unknown)))
            self.ids += 1
            node = {"type": t, "id": self.ids}
            if "tier" in d:
                node["tier"] = self.knob(d["tier"], where)
            if "when" in d:
                if not _scmk_rs_when_ok(d["when"]):
                    raise ValueError('{}: "when" is {}'.format(where, _SCMK_RS_WHEN_RULE))
                node["when"] = d["when"]
            if "else" in d:
                node["else"] = self.draw(d["else"], where + ' "else"')
            if t == "rig":
                if d["rig"] not in self.subrigs:
                    raise ValueError('{}: the scene has no rig "{}" in "rigs"'.format(where, d["rig"]))
                node["rig"] = d["rig"]
                node["picture"] = self.picture(d.get("picture", "self"), where)
                if "ride" in d:
                    node["bone"] = self.bone(d["ride"], where)
                if "offset" in d:
                    if not (_scmk_rs_num(d["offset"]) and 0 <= d["offset"] < 1):
                        raise ValueError('{}: "offset" is a number of strokes from 0 to below 1'.format(where))
                    node["offset"] = float(d["offset"])
            elif t == "frames":
                node["picture"] = self.picture(d["frames"], where, frames=True)
                if "ride" in d:
                    node["bone"] = self.bone(d["ride"], where)
                if not isinstance(d.get("loop", False), bool):
                    raise ValueError('{}: "loop" is true or false'.format(where))
                node["loop"] = d.get("loop", False)
                if "strokes" in d:
                    node["strokes"] = _scmk_rs_strokes(d, where)
                if "offset" in d:
                    if not (_scmk_rs_num(d["offset"]) and 0 <= d["offset"] < 1):
                        raise ValueError('{}: "offset" is a number of strokes from 0 to below 1'.format(where))
                    node["offset"] = float(d["offset"])
            elif t in ("skin", "cut"):
                node["picture"] = self.picture(d[t], where)
            elif t == "ride":
                node["bone"] = self.bone(d["ride"], where)
                node["picture"] = self.picture(d.get("picture", "self"), where)
                node["bend"] = bool(d.get("bend", False))
                node["move"] = d.get("move", "full")
                if node["move"] not in ("full", "translate"):
                    raise ValueError('{}: "move" is "full" or "translate"'.format(where))
                for key in ("follow", "edge", "grid"):
                    if key in d and node["move"] != "translate":
                        raise ValueError('{}: "{}" needs "move": "translate"'.format(where, key))
                if "follow" in d:
                    node["follow"] = self.point(d["follow"], where)
                if "edge" in d:
                    e = d["edge"]
                    if not (isinstance(e, _SCMK_RS_LIST) and len(e) == 2 and all(_scmk_rs_num(v) for v in e)
                            and e[0] < e[1]):
                        raise ValueError('{}: "edge" is [x0, x1], x0 left of x1'.format(where))
                    node["edge"] = (float(e[0]), float(e[1]))
                if "grid" in d:
                    node["grid"] = self.knob(d["grid"], where, grid=True)
            elif t == "mask":
                node["picture"] = self.draw(d["mask"], where + " mask")
                shape = d.get("shape")
                if isinstance(shape, _SCMK_RS_DICT) and "ref" in shape:
                    n = shape["ref"]
                    if group is None or not isinstance(n, int) or isinstance(n, bool) or not 0 <= n < len(group):
                        raise ValueError('{}: "ref" {} is not an earlier item of its group'.format(where, n))
                    node["shape"] = {"type": "ref", "ref": n}
                elif shape is None:
                    raise ValueError('{}: a mask needs a "shape"'.format(where))
                else:
                    node["shape"] = self.draw(shape, where + " shape")
            else:
                items = d["group"]
                if not isinstance(items, _SCMK_RS_LIST) or not items:
                    raise ValueError("{}: a group is a list of draws".format(where))
                out = []
                for i, item in enumerate(items):
                    out.append(self.draw(item, "{} item {}".format(where, i), group=out))
                node["items"] = out
            return node

        def layer(self, i, entry):
            where = "layer {}".format(i)
            if not isinstance(entry, _SCMK_RS_DICT):
                raise ValueError("{}: a layer is an object".format(where))
            f = entry.get("for")
            keys = [k for k in _SCMK_RS_FOR if isinstance(f, _SCMK_RS_DICT) and k in f]
            if len(keys) != 1 or len(f) != 1 or not _scmk_rs_str(f[keys[0]]):
                raise ValueError('{}: "for" is one of {}'.format(where, ", ".join(_SCMK_RS_FOR)))
            key = keys[0]
            need = "images" if key.startswith("image") else "files"
            if not _scmk_rs_str(self.data.get(need)):
                raise ValueError('{}: "for" {} needs "{}" in the scene'.format(where, key, need))
            out = {"for": {key: f[key]}, "draw": self.draw(entry.get("draw"), where)}
            if "when" in entry:
                if not _scmk_rs_when_ok(entry["when"]):
                    raise ValueError('{}: "when" is {}'.format(where, _SCMK_RS_WHEN_RULE))
                out["when"] = entry["when"]
            if "place" in entry:
                # (1.4.5) how the game places this layer's pictures for good (zoom and align, or a matrix): the stack
                # draws them so, inside the lowest picture's place. A wrong one: said once, left out
                place = entry["place"]
                ok = isinstance(place, _SCMK_RS_DICT) and (
                    (set(place) == {"zoom", "align"} and _scmk_rs_num(place["zoom"]) and place["zoom"] > 0
                     and isinstance(place["align"], _SCMK_RS_LIST) and len(place["align"]) == 2
                     and all(_scmk_rs_num(v) for v in place["align"]))
                    or (set(place) == {"matrix"} and isinstance(place["matrix"], _SCMK_RS_LIST)
                        and len(place["matrix"]) == 6 and all(_scmk_rs_num(v) for v in place["matrix"])))
                if ok:
                    out["place"] = place
                else:
                    self.mod.log('{}: "place" is {{"zoom": z, "align": [x, y]}} or {{"matrix": [a, b, c, d, tx, ty]}}; '
                                 'left out'.format(where))
            if "after" in entry:
                # (1.4.5 part 2) drawn right after that piece of the rig's cut in the stack. Not a name, or a piece the
                # rig doesn't have: said once, drawn among the pictures; a rig that cuts no picture: no stack, unsaid
                after = entry["after"]
                pieces = [p["name"] for p in self.rig.pieces()] if getattr(self.rig, "cut_every", False) else None
                if pieces is None:
                    pass
                elif not _scmk_rs_str(after):
                    self.mod.log('{}: "after" is the name of a piece of the rig\'s cut; left out'.format(where))
                elif after not in pieces:
                    self.mod.log('{}: "after": the rig\'s cut has no piece {}; drawn among the pictures'.format(
                        where, after))
                else:
                    out["after"] = after
            return out

    def _scmk_rs_shows(data):
        # every name a "shows" condition anywhere in the descriptor asks for
        if isinstance(data, _SCMK_RS_DICT):
            if set(data) == {"shows"}:
                names = data["shows"] if isinstance(data["shows"], _SCMK_RS_LIST) else [data["shows"]]
                for n in names:
                    yield n
            for v in data.values():
                for n in _scmk_rs_shows(v):
                    yield n
        elif isinstance(data, _SCMK_RS_LIST):
            for v in data:
                for n in _scmk_rs_shows(v):
                    yield n

    def _scmk_rs_check(data, rig, mod):
        # what the scene says it needs, its phase and its hold
        needs = data.get("needs") or {}
        for bone in needs.get("bones") or []:
            if bone not in rig.parent:
                raise ValueError('"needs": the skeleton has no bone "{}"'.format(bone))
        for name in needs.get("points") or []:
            v = rig.data.get(name) if isinstance(name, str) else None
            if not (isinstance(v, _SCMK_RS_LIST) and len(v) == 2 and all(_scmk_rs_num(x) for x in v)):
                raise ValueError('"needs": skin.json has no point "{}": [x, y]'.format(name))
        for path in needs.get("files") or []:
            if not mod.loadable(path):
                raise ValueError('"needs": {} not found'.format(path))
        rigs = data.get("rigs") or {}
        for name in needs.get("rigs") or []:
            if not isinstance(rigs, _SCMK_RS_DICT) or name not in rigs:
                raise ValueError('"needs": the scene has no rig "{}" in "rigs"'.format(name))
        when = data.get("when")
        if when is not None and not _scmk_rs_when_ok(when):
            raise ValueError('"when" is ' + _SCMK_RS_WHEN_RULE)
        if "when_fn" in data and not _scmk_rs_str(data["when_fn"]):
            raise ValueError('"when_fn" is the name of a function')
        hold = data.get("hold")
        if hold is not None and not (isinstance(hold, _SCMK_RS_DICT) and _scmk_rs_str(hold.get("run"))
                                     and (hold.get("freeze") is None or _scmk_rs_str(hold.get("freeze")))):
            raise ValueError('"hold" is {"run": name, "freeze": name}')
        clock = data.get("clock") or {}
        if not isinstance(clock, _SCMK_RS_DICT) or not _scmk_rs_num(clock.get("offset", 0.0)):
            raise ValueError('"clock" is {"offset": strokes}')

    # RigScene.reload()'s answer when the descriptor's layers (or "images", "files") changed: not swapped in, a reload
    # of the scripts reads it
    SCMK_RS_LAYERS_CHANGED = "its layers changed: a reload of the scripts reads it"

    class SCMKRigScene(NoRollback):
        # one scene on its rig: the descriptor read, its layers, and the frames that draw them. Drawing state, not
        # the game's: no part in rollback (nor its kept layers, which only it reaches)
        def __init__(self, path, data, rig, mod, active=None, clock=None, amount=None):
            self.path, self.data, self.rig, self.mod = path, data, rig, mod
            self.folder = path.rsplit("/", 1)[0] + "/" if "/" in path else ""
            self.why = None
            # left out: the skeleton's first animation; loaded without a clock (the clock is then one stroke of it), the
            # first with a length (SC Mod Studio puts a zero-length "still" first, which would give a clock of 0 s)
            self.anim = data.get("anim") or (rig.anim if clock is not None else
                                             next((a for a, d in rig.durations.items() if d > 0), rig.anim))
            if self.anim not in rig.durations:
                raise ValueError('the skeleton has no animation "{}"'.format(self.anim))
            _scmk_rs_check(data, rig, mod)
            self.subrigs, self._subanims, self._subdeep, self._substrokes = {}, {}, {}, {}
            rigs = data.get("rigs") or {}
            if not isinstance(rigs, _SCMK_RS_DICT):
                raise ValueError('"rigs" is {name: {"skeleton": file, "skin": file, "anim": name}}')
            for name, spec in rigs.items():
                if not (_scmk_rs_str(name) and isinstance(spec, _SCMK_RS_DICT) and _scmk_rs_str(spec.get("skeleton"))
                        and _scmk_rs_str(spec.get("skin"))):
                    raise ValueError('"rigs" {}: {{"skeleton": file, "skin": file, "anim": name}}'.format(name))
                try:
                    sub = _scmk_rig_load(self.folder + spec["skeleton"], self.folder + spec["skin"], mod)
                except ValueError as e:
                    raise ValueError('"rigs" {}: {}'.format(name, e))
                if tuple(sub.size) != tuple(rig.size):
                    # its picture is drawn on the scene's: made on another size it would sit at the screen's top left
                    raise ValueError('"rigs" {}: its picture is {}x{}, the scene\'s is {}x{} (make it on a picture the '
                                     'size of the scene\'s)'.format(name, sub.size[0], sub.size[1], rig.size[0],
                                                                   rig.size[1]))
                anim = spec.get("anim") or sub.anim
                if anim not in sub.durations:
                    raise ValueError('"rigs" {}: its skeleton has no animation "{}"'.format(name, anim))
                self.subrigs[name], self._subanims[name] = sub, anim
                self._substrokes[name] = _scmk_rs_strokes(spec, '"rigs" {}'.format(name))
                # where a frozen hold poses it (worked out once)
                self._subdeep[name] = sub.deep if anim == sub.anim else sub._furthest(anim)
            reader = _SCMKRigSceneReader(data, rig, self.folder, mod, self.subrigs)
            layers = data.get("layers")
            if not isinstance(layers, _SCMK_RS_LIST) or not layers:
                raise ValueError('"layers" is a list')
            self.layers = [reader.layer(i, entry) for i, entry in enumerate(layers)]
            self.pictures = reader.pictures
            self.images, self.files = data.get("images"), data.get("files")
            self.when, self.when_fn = data.get("when"), data.get("when_fn")
            self.hold = data.get("hold")
            self.offset = float((data.get("clock") or {}).get("offset", 0.0))
            self.anims = []
            for i, entry in enumerate(data.get("anims") or []):
                if not isinstance(entry, _SCMK_RS_DICT) or not _scmk_rs_str(entry.get("anim")):
                    raise ValueError('"anims" {}: {{"when": ..., "anim": name}}'.format(i))
                if entry["anim"] not in rig.durations:
                    raise ValueError('"anims" {}: the skeleton has no animation "{}"'.format(i, entry["anim"]))
                if "when" in entry and not _scmk_rs_when_ok(entry["when"]):
                    raise ValueError('"anims" {}: "when" is {}'.format(i, _SCMK_RS_WHEN_RULE))
                pace = entry.get("pace", 1)
                if not (isinstance(pace, int) and not isinstance(pace, bool) and pace >= 1):
                    raise ValueError('"anims" {}: "pace" is a whole number of strokes, 1 or more'.format(i))
                if not isinstance(entry.get("mix", False), bool):
                    raise ValueError('"anims" {}: "mix" is true or false'.format(i))
                if "strokes" in entry:
                    _scmk_rs_strokes(entry, '"anims" {}'.format(i))
                    if pace != 1:
                        raise ValueError('"anims" {}: "strokes" or "pace", not both'.format(i))
                if "deep" in entry and not (_scmk_rs_num(entry["deep"]) and 0 <= entry["deep"] < 1):
                    raise ValueError('"anims" {}: "deep" is the share of the stroke where it is deepest, 0 to below '
                                     '1'.format(i))
                self.anims.append(entry)
            self._deeps = {}
            said = {}
            for i, entry in enumerate(self.anims):
                # where an animation is deepest, when that isn't its furthest move (a body lifted most at rest); one
                # place per animation, however many entries name it
                if "deep" not in entry:
                    continue
                anim = entry["anim"]
                if anim in said and said[anim][1] != entry["deep"]:
                    raise ValueError('"anims" {}: "{}" is deepest at {} in "anims" {}: one "deep" per '
                                     'animation'.format(i, anim, said[anim][1], said[anim][0]))
                said.setdefault(anim, (i, entry["deep"]))
                self._deeps[anim] = entry["deep"] * rig.durations[anim]
            self.duration = rig.durations[self.anim]
            self.deep = self.deep_of(self.anim)
            self.active, self.amount = active, amount
            self.amount_max = data.get("amount_max")
            if self.amount_max is not None and not (_scmk_rs_num(self.amount_max) and self.amount_max >= 0):
                raise ValueError('"amount_max" is a number, 0 or more (the force the scene goes up to)')
            self.clock = clock if clock is not None else SCMKClock(self.duration)
            self._frame = {"frame": None, "pose": None, "knobs": None, "held": False}
            self._pics = {}                  # picture name -> its displayable, made once
            self._shared = {}                # picture name -> its bent layer, one for the whole scene
            self.failed = {}
            self._done = {}                  # the game's image names handed to the kit
            self._shown = {}                 # a picture's name -> the frame time a layer of the scene last drew it
            self._first = {}                 # ... -> when it last came on screen (the newest wins a dissolve)
            self._frame_pair = [None, None, None]  # the frame before, this frame and Ren'Py's count of frames then
            for name in _scmk_rs_shows(data):
                if self.layer_for("image", name) is None and self.layer_for("file", name) is None:
                    raise ValueError('"shows" {}: no layer of the scene draws a picture by that name'.format(name))
            self._hooked = False
            # (1.4.5) the stack: the order the caught pictures drew in (this frame's, the last clean frame's), each
            # picture's latest (layer, game picture, kept layers) by name, its fills made, a failure that ends it
            self._stack = {"ft": None, "names": [], "moving": False, "prev": None, "kids": {}}
            self._stack_made, self._stack_off, self._nul, self._fade_kept = False, False, None, {}
            self._gen = 0                    # +1 each reload (the live link): a frame then makes its kept layers again
            self._made = None                # (path, active, clock, amount): what reload() builds it again from

        # ---- reloaded in place (SC Mod Studio's live link) -------------------------------------------------------
        def reload(self):
            # the scene read again from its files into this same object (whatever holds it keeps working): None,
            # or why not, the scene then as it was
            path, active, clock, amount = self._made or (self.path, self.active, self.clock, self.amount)
            try:
                new = _scmk_rs_build(path, self.mod, active, clock, amount)
            except Exception as e:
                self.mod.log("rig scene {} not reloaded, it stays as it was: {}".format(path, e))
                return str(e)                   # the scene's path is the caller's to say (the live link's answer)
            if ([l["for"] for l in new.layers] != [l["for"] for l in self.layers]
                    or (new.images, new.files) != (self.images, self.files)):
                # the game's pictures are bound to the layers by place, and hooked by "images" and "files" once
                self.mod.log("rig scene {}: its layers changed, it is read again by a reload of the scripts".format(path))
                return SCMK_RS_LAYERS_CHANGED
            keep = dict((k, self.__dict__[k]) for k in ("_hooked", "_done", "mod", "_gen", "_made"))
            self.__dict__.update(new.__dict__)
            self.__dict__.update(keep)
            self._gen += 1
            self.mod.log("rig scene {} reloaded".format(path))
            return None

        def read_files(self):
            # every file the scene reads (its descriptor, its rigs', its pictures), lower case with "/"
            data = self.data
            out = [self.path, self.folder + data["skeleton"], self.folder + data["skin"]]
            for spec in (data.get("rigs") or {}).values():
                out += [self.folder + spec["skeleton"], self.folder + spec["skin"]]
            # the maps a skin names (1.3): read too, so a mod's packing and checks carry them
            for r in [self.rig] + list(getattr(self, "subrigs", {}).values()):
                if getattr(r, "maps_path", None):
                    out.append(r.maps_path)                  # beside its own skin (a small rig's may be in a subfolder)
            for spec in self.pictures.values():
                out += spec["frames"] if "frames" in spec else [spec["file"]]
            return set(p.replace("\\", "/").lower() for p in out)

        def deep_of(self, anim):
            # an animation's deepest moment (the skin's "deep" for the skeleton's first, worked out for the others)
            d = self._deeps.get(anim)
            if d is None:
                d = self._deeps[anim] = self.rig.deep if anim == self.rig.anim else self.rig._furthest(anim)
            return d

        # ---- hooking into the game -------------------------------------------------------------------------------
        def layer_for(self, kind, name):
            # the first layer for this image name (after "images") or file name (kind "image" or "file")
            for i, layer in enumerate(self.layers):
                f = layer["for"]
                if f.get(kind) == name or (kind + "_prefix" in f and name.startswith(f[kind + "_prefix"])):
                    return i
            return None

        def _maker(self, i, name=None):
            return lambda cur: self.wrap(i, cur, name) if cur is not None else None

        def apply(self, *args, **kwargs):
            # the game's images by name (they come with the scenes, so looked for again each interaction), and
            # once, the files the screens add by path
            if self.images:
                for key in list(renpy.display.image.images.keys()):
                    name = key[0] if len(key) == 1 else None
                    if not name or name in self._done or not name.startswith(self.images):
                        continue
                    i = self.layer_for("image", name[len(self.images):])
                    if i is None:
                        continue
                    self._done[name] = True
                    self.mod.replace_image(name, make=self._maker(i, name[len(self.images):]))
            if not self._hooked:
                self._hooked = True
                if self.files:
                    _scmk_rs_hook_files(self)
                self.mod.every_interaction(self.apply)

        # ---- when it draws ---------------------------------------------------------------------------------------
        @staticmethod
        def _store(dotted):
            obj = renpy.store
            for part in dotted.split("."):
                obj = obj.get(part) if isinstance(obj, _SCMK_RS_DICT) else getattr(obj, part, None)
                if obj is None:
                    return None
            return obj

        def _once(self, why):
            # a reason in the mod's log, once
            if why not in self.failed:
                self.failed[why] = True
                self.mod.log(why)

        def phase_on(self):
            # the scene's phase where the rig draws (the descriptor's "when", or its "when_fn")
            if self.when_fn:
                fn = getattr(renpy.store, self.when_fn, None)
                if not callable(fn):
                    self._once('rig scene {}: "when_fn" {} is not a function in the store; it doesn\'t draw'.format(
                        self.path, self.when_fn))
                    return False
                return bool(fn())
            return self.cond(self.when)

        def cond(self, when):
            # one condition of the descriptor (None: always)
            if not when:
                return True
            if "shows" in when:
                names = when["shows"] if isinstance(when["shows"], _SCMK_RS_LIST) else [when["shows"]]
                return any(self.shows(n) for n in names)
            value = self._store(when["store"])
            return value == when["is"] if "is" in when else value in when["in"]

        def layer_on(self, i):
            # a layer's own condition, if it has one; one that fails is a "no", logged once
            when = self.layers[i].get("when")
            if not when:
                return True
            try:
                return self.cond(when)
            except Exception as e:
                self._once("rig scene {}: layer {}'s check failed, the picture from before instead ({}: {})".format(
                    self.path, i, type(e).__name__, e))
                return False

        @staticmethod
        def _frame_time():
            return getattr(getattr(renpy.display, "interface", None), "frame_time", None)

        def _polls(self):
            # a condition of the scene can come true with no interaction: a "when_fn", or "shows" anywhere
            if self.when_fn:
                return True
            whens = [self.when] + [layer.get("when") for layer in self.layers] + [e.get("when") for e in self.anims]
            return any(isinstance(w, _SCMK_RS_DICT) and "shows" in w for w in whens)

        def shows(self, name):
            # the game's picture by that name (as a layer's "for" names it) is on screen: a layer of the scene drew it
            # within the last SCMK_RIG_SHOWS_FOR seconds, or in the frame before this one (however long that was)
            t, now = self._shown.get(name), self._frame_time()
            if now is None:
                return False
            frames = self._frame_pair
            if now != frames[1]:
                # the frame before counts when it was Ren'Py's own frame before this one, not a visit long ago
                count = getattr(renpy.config, "frames", None)
                back = count is None or frames[2] is None or count - frames[2] <= 1
                frames[0], frames[1], frames[2] = (frames[1] if back else None), now, count
            if t is None:
                return False
            return 0 <= now - t <= SCMK_RIG_SHOWS_FOR or (frames[0] is not None and t >= frames[0])

        def _see(self, name):
            # a layer drew the game's picture by that name now (its render: not Ren'Py's prediction or visit)
            now = self._frame_time()
            if now is None:
                return
            if not self.shows(name):
                self._first[name] = now
            self._shown[name] = now
            if self.stacked():
                self._stack_see(name, now)

        def _newest(self, entry):
            # when the newest of an entry's "shows" pictures on screen came on (a dissolve: the picture coming in wins)
            names = entry["when"]["shows"]
            names = names if isinstance(names, _SCMK_RS_LIST) else [names]
            return max([self._first.get(n, float("-inf")) for n in names if self.shows(n)] or [float("-inf")])

        def anim_now(self):
            return self._anim_pace_now()[0]

        def _anim_pace_now(self):
            # the animation for now and its pace (strokes per clock stroke): the first plain entry of "anims" whose
            # condition holds (one without a condition always does), the scene's "anim" otherwise or if a check fails
            try:
                # checked in turn: the first that holds plays (the entries after it aren't asked), but for "shows":
                # several pictures on screen at once (a dissolve), the one that came on last
                entry, shows = None, []
                for e in self.anims:
                    if e.get("mix"):
                        continue
                    if entry is not None and ("shows" not in (entry.get("when") or {})
                                              or "shows" not in (e.get("when") or {})):
                        continue
                    try:
                        holds = self.cond(e.get("when"))
                    except Exception as ex:
                        if entry is None:
                            raise
                        # a match is there: this one left out, once in the log
                        self._once("rig scene {}: an animation's check failed, left out ({}: {})".format(
                            self.path, type(ex).__name__, ex))
                        continue
                    if holds:
                        entry = entry or e
                        if "shows" in (e.get("when") or {}):
                            shows.append(e)
                if entry is not None:
                    if "shows" in (entry.get("when") or {}):
                        entry = max(shows, key=self._newest)
                    return entry["anim"], _scmk_rs_rate(entry)
            except Exception as e:
                self._once("rig scene {}: an animation's check failed, the first animation instead ({}: {})".format(
                    self.path, type(e).__name__, e))
            return self.anim, 1

        def anims_now(self):
            # every animation playing now, each with its pace: the base first, then each "mix" entry whose condition
            # holds (their moves are added on top); a mix whose check fails is left out, once in the log
            out = [self._anim_pace_now()]
            for entry in self.anims:
                if not entry.get("mix"):
                    continue
                try:
                    if self.cond(entry.get("when")):
                        out.append((entry["anim"], _scmk_rs_rate(entry)))
                except Exception as e:
                    # this one left out alone; the mixes after it still play
                    self._once("rig scene {}: a mixed animation's check failed, left out ({}: {})".format(
                        self.path, type(e).__name__, e))
            return out

        def ready(self):
            # the rig may draw here, whatever the scene's phase: the mod's gate and the renderer (a viewer asks before
            # it picks the picture the phase reads); a gate that fails is a "no", never the game's crash window
            try:
                if self.active is not None and not self.active():
                    return False
                return bool(_scmk_rig_models())
            except Exception as e:
                self._once("rig scene {}: its check failed, the picture from before instead ({}: {})".format(
                    self.path, type(e).__name__, e))
                return False

        def on(self):
            # ready, and in the scene's phase: the rig draws now
            if not self.ready():
                return False
            try:
                return bool(self.phase_on())
            except Exception as e:
                self._once("rig scene {}: its check failed, the picture from before instead ({}: {})".format(
                    self.path, type(e).__name__, e))
                return False

        def held_at(self, anim=None):
            # the moment a held pose stays at, or None while it plays: at rest, or the deepest moment if frozen
            hold = self.hold
            if not hold or getattr(renpy.store, hold["run"], True):
                return None
            freeze = hold.get("freeze")
            if freeze and getattr(renpy.store, freeze, None) is not None:
                return self.deep_of(anim or self.anim)
            return 0.0

        # ---- once a frame: the pose and the quality tier ---------------------------------------------------------
        def _now(self):
            now = self._frame
            frame = getattr(getattr(renpy.display, "interface", None), "frame_time", None)
            if frame is None or now["frame"] != frame or now["pose"] is None:
                knobs = _scmk_motion_knobs_now()
                parts = self.anims_now()
                anim, pace = parts[0]
                held = self.held_at(anim)
                duration = self.rig.durations[anim]
                phase = self._clock_pos() - self.offset

                def at(a, p):
                    h = self.held_at(a)
                    return h if h is not None else ((phase * p) % 1.0) * self.rig.durations[a]
                t = at(anim, pace)
                amount = _scmk_rig_call(self.amount) if self.amount is not None else 1.0
                if self.amount_max is not None and amount > self.amount_max:
                    amount = self.amount_max        # its frames hold only the motion up to there
                if len(parts) > 1:
                    pose = self.rig.pose_mix([(a, at(a, p)) for a, p in parts], amount, samples=knobs["samples"])
                else:
                    pose = self.rig.pose(t, anim, amount, samples=knobs["samples"])
                now.update(frame=frame, knobs=knobs, held=held is not None, pose=pose, anim=anim, t=t,
                           duration=duration, sub={}, amount=amount)
            return now

        def subpose_now(self, name, offset=0.0):
            # one of the scene's own rigs ("rigs"), posed by its animation at the scene's clock, offset strokes on;
            # held as the scene is held (its own deepest moment, or at rest); once a frame
            now = self._now()
            memo = now["sub"]
            key = (name, offset)
            if key not in memo:
                sub, anim = self.subrigs[name], self._subanims[name]
                hold = self.hold
                if hold and not getattr(renpy.store, hold["run"], True):
                    freeze = hold.get("freeze")
                    frozen = freeze and getattr(renpy.store, freeze, None) is not None
                    t = self._subdeep[name] if frozen else 0.0
                else:
                    t = (((self._clock_pos() - self.offset) / self._substrokes[name] + offset) % 1.0) * sub.durations[anim]
                memo[key] = sub.pose(t, anim, now["amount"], samples=now["knobs"]["samples"])
            return memo[key]

        def pose_now(self):
            return self._now()["pose"]

        def depth_now(self, offset=0.0):
            # how deep the stroke is now (or offset strokes on, while it runs: a held pose holds every draw at the held
            # moment): 0 at rest, 1 at the deepest moment (half way), eased as the clock's stroke
            now = self._now()
            if not now["duration"]:
                # a base of no length ("still", the moving parts mixed in over it): the clock's own stroke; held, the
                # deepest moment if frozen, at rest otherwise
                hold = self.hold
                if hold and not getattr(renpy.store, hold["run"], True):
                    freeze = hold.get("freeze")
                    return 1.0 if freeze and getattr(renpy.store, freeze, None) is not None else 0.0
                phase = self.clock.phase() - self.offset + offset
                return 0.5 - 0.5 * _scmk_rs_math.cos(2 * _scmk_rs_math.pi * phase)
            if now["held"]:
                offset = 0.0
            return 0.5 - 0.5 * _scmk_rs_math.cos(2 * _scmk_rs_math.pi * (now["t"] / now["duration"] + offset))

        def _clock_pos(self):
            # the clock's strokes gone, whole and part (its phase() wraps at each stroke; "strokes" needs the count):
            # the kit's Clock by its time and period, a clock with stroke() by that, else its phase alone
            clock = self.clock
            if hasattr(clock, "t") and hasattr(clock, "period"):
                return clock.t() / clock.period
            if hasattr(clock, "stroke"):
                return clock.stroke() + clock.phase()
            return clock.phase()

        def share_now(self, offset=0.0, strokes=None):
            # how much of a stroke is gone now, 0 to below 1 (offset strokes on): the scene's animation's, or with
            # strokes, a stroke of its own that many clock strokes long; held, at rest (0) or the deepest moment (0.5)
            now = self._now()
            hold = self.hold
            if hold and not getattr(renpy.store, hold["run"], True):
                freeze = hold.get("freeze")
                return 0.5 if freeze and getattr(renpy.store, freeze, None) is not None else 0.0
            if strokes is None and now["duration"]:
                return (now["t"] / now["duration"] + offset) % 1.0
            return ((self._clock_pos() - self.offset) / (strokes or 1) + offset) % 1.0

        def knobs_now(self):
            return self._now()["knobs"]

        def delay(self):
            # seconds to the next frame: slow polls while held (it moves again within that), else the tier's rate
            now = self._now()
            if now["held"]:
                return SCMK_RIG_HOLD_POLL
            rate = now["knobs"]["rate"]
            return 1.0 / rate if rate else 0

        # ---- drawing ---------------------------------------------------------------------------------------------
        def wrap(self, i, cur, name=None):
            # the game's picture cur (by that name), drawn by layer i while the rig draws, cur itself otherwise (and if
            # a frame ever fails: the reason once in the mod's log, never the game's crash window)
            kept, scene, gen = {}, self, [self._gen]

            def frame(st, at):
                if gen[0] != scene._gen:
                    # the scene was reloaded (the live link): its layers are new, what this frame kept goes
                    kept.clear()
                    gen[0] = scene._gen
                if i < len(scene.layers) and name is not None and scene.stacked() and scene.on():
                    try:
                        d = scene._stack_frame(i, name, cur, kept, st, at)
                        if d is not None:
                            return d, scene.delay()
                    except Exception as e:
                        # anything at all: each picture draws itself from now on (1.4.0's way), said once
                        scene._stack_off = True
                        scene.mod.log("rig scene {}: the stack failed, each picture draws itself ({}: {})".format(
                            scene.path, type(e).__name__, e))
                if i < len(scene.layers) and scene.on() and scene.layer_on(i):
                    try:
                        mine = []

                        def me():
                            if not mine:
                                mine.append(_scmk_motion_plain(cur, st, at))
                            return mine[0]
                        d = scene._draw(scene.layers[i]["draw"], kept, me)
                        return (d if d is not None else Null()), scene.delay()
                    except Exception as e:
                        why = "{}: {}".format(type(e).__name__, e)
                        if why not in scene.failed:
                            scene.failed[why] = True
                            scene.mod.log("rig frame failed, the picture from before instead ({})".format(why))
                        return cur, SCMK_RIG_HOLD_POLL
                # the game's picture; while the rig may draw here, looked at again soon if a picture drawn or a function
                # can turn it on (a store value changes with the game's next interaction, which draws it again anyway)
                return cur, (SCMK_RIG_HOLD_POLL if scene.ready() and scene._polls() else None)
            if name is None:
                return DynamicDisplayable(frame)
            # on screen ({"shows": name}) only when drawn: Ren'Py calls the function to predict and to visit too
            cls = _scmk_rs_frame_class()
            if cls is None:
                # a DynamicDisplayable that isn't a class (a stand-in): seen when its function runs, as before
                def seen_frame(st, at):
                    scene._see(name)
                    return frame(st, at)
                return DynamicDisplayable(seen_frame)
            d = cls(frame, lambda: scene._see(name), (self.mod.id, self.path, i, name, cur))
            d._scmk_stack = (self, i, name, cur, kept)   # (1.4.5) found again in a dissolve's old and new scene
            return d

        # ---- the stack (1.4.5): parts over everything the scene's rig draws ---------------------------------------
        def stacked(self):
            # the rig cuts every picture it bends, and the stack hasn't failed: the lowest caught picture draws them all
            rig = self.rig
            return bool(getattr(rig, "cut_every", False) and rig.pieces()) and not self._stack_off

        def _stack_see(self, name, now):
            # a caught picture drew: a new frame at a new frame time, or when a picture draws again (Ren'Py's frame
            # clock is coarse, and it uses one render of a picture for the whole frame, so a name never repeats in
            # one). A frame drawn while a transition ran isn't one to learn the order from.
            st = self._stack
            if now != st["ft"] or name in st["names"]:
                if st["names"]:
                    if st["moving"]:
                        # a frame of a transition isn't one to learn from; after the kit's own fade, its new stack
                        st["prev"] = st.pop("after", None)
                    else:
                        st["prev"] = self._stack_merge(st["names"], st["prev"], now)
                st["names"], st["ft"] = [], now
                st["moving"] = _scmk_rs_transition(self) is not None
            st["names"].append(name)

        def _stack_merge(self, names, prev, now):
            # the stack's order from a frame's: Ren'Py may draw only some of the caught pictures in a frame (the lowest
            # more often than the others, at the slower tiers), which says nothing about the rest: a picture of the
            # last order not drawn this frame stays, in its place, while it was drawn within its own redraw time; one
            # drawn longer ago is gone (taken off the screen)
            slack = 1.5 * self.delay() + 0.02
            out = list(names)
            for j, p in enumerate(prev or []):
                if p in out:
                    continue
                t = self._shown.get(p)
                if t is None or now - t > slack:
                    continue
                pos = 0
                for q in reversed(prev[:j]):
                    if q in out:
                        pos = out.index(q) + 1
                        break
                out.insert(pos, p)
            return out

        def _null(self):
            if self._nul is None:
                self._nul = Null()
            return self._nul

        def _stack_frame(self, i, name, cur, kept, st, at):
            # what caught picture i (by name) draws now in the stack: the stack, nothing (None: itself, as before)
            if not self._stack_made:
                self._stack_made = True
                self._stack_prepare()
            self._stack["kids"][name] = (i, cur, kept)
            tr = _scmk_rs_transition(self)
            if tr is not None:
                key, t, plain = tr
                return self._stack_fade(name, key, t, st, at) if plain else None
            prev = self._stack["prev"]
            if not prev or name not in prev:
                return None                      # new this frame: itself; it joins the stack next frame
            # Ren'Py draws a stack bottom to top: the first picture of the stack drawn this frame is its lowest still
            # there (one below it would have drawn first); it draws the stack from itself up, the others nothing
            now = self._stack["names"]
            before = now[:now.index(name)] if name in now else now
            if any(n in prev for n in before):
                return self._null()
            kids = self._stack["kids"]
            return self._stack_compose(kept, ("stack",), [kids[n] for n in prev[prev.index(name):] if n in kids], st,
                                       at)

        @property
        def _afters(self):
            # (1.4.5 part 2) a layer placed after a piece of the rig's cut
            return any("after" in layer for layer in self.layers)

        def _stack_compose(self, kept, key, entries, st, at):
            # the stack: each picture's base (a cut picture's base, any other draw whole) in order, then every part,
            # each placed as its layer's "place" says. (1.4.5 part 2) In the rig's drawing order: for each piece, its
            # part from every picture in the game's order, then the draws of the layers placed after it ("after").
            # Part 1's forms with no layer placed keep part 1's order (every part of each picture in turn)
            bases, parts, by_piece, after, seen = [], [], {}, {}, set()
            for i, cur, kept_i in entries:
                mine = []

                def me(cur=cur, mine=mine):
                    if not mine:
                        mine.append(_scmk_motion_plain(cur, st, at))
                    return mine[0]
                found = []
                d = self._draw(self.layers[i]["draw"], kept_i, me, parts=found) if self.layer_on(i) else cur
                if d is not None:
                    placed = self._placed(i, d, kept_i, 0)
                    if self.layers[i].get("after"):
                        after.setdefault(self.layers[i]["after"], []).append(placed)
                    else:
                        bases.append(placed)
                for n, p in enumerate(found):
                    if id(p) not in seen:
                        seen.add(id(p))
                        placed = self._placed(i, p, kept_i, n + 1)
                        parts.append(placed)
                        by_piece.setdefault(getattr(p, "cut_role", None), []).append(placed)
            if getattr(self.rig, "cut_pieces_form", False) or self._afters:
                parts = []
                for name in [p["name"] for p in self.rig.pieces()]:
                    parts += by_piece.pop(name, []) + after.pop(name, [])
                for rest in list(by_piece.values()) + list(after.values()):
                    parts += rest
            drawn = bases + parts
            return self._compose(kept, key, drawn, lambda: Fixed(*drawn, xysize=self.rig.size))

        def _placed(self, i, d, kept, slot):
            # d inside the game's own placing of layer i ("place"), one Transform kept per slot; d itself without
            place = self.layers[i].get("place")
            if not place:
                return d
            memo = kept.get(("place", slot))
            if memo is not None and memo[0] is d:
                return memo[1]
            if "matrix" in place:
                t = Transform(d, matrixtransform=self.rig.matrix(place["matrix"]), matrixanchor=(0, 0), subpixel=True)
            else:
                t = Transform(d, zoom=place["zoom"], xalign=place["align"][0], yalign=place["align"][1], subpixel=True)
            kept[("place", slot)] = (d, t)
            return t

        def _stack_fade(self, name, key, t, st, at):
            # a plain Dissolve running: the lowest caught picture of its old scene and of its new draws Ren'Py's own
            # Dissolve of the old stack and the new, as far as the transition is; the others nothing
            old, new = self._stack_in(t)
            self._stack["after"] = [e[1] for e in new] or None    # the stack once it ends
            if not old and not new:
                return None
            names = set(e[1] for e in old) | set(e[1] for e in new)
            if name not in names:
                return None
            if name not in set(x[0][1] for x in (old, new) if x):
                return self._null()
            a = self._stack_compose(self._fade_kept, ("fade", "old", id(t)), [e[:1] + e[2:] for e in old], st, at)
            b = self._stack_compose(self._fade_kept, ("fade", "new", id(t)), [e[:1] + e[2:] for e in new], st, at)
            face = renpy.display.interface
            start = (getattr(face, "transition_time", None) or {}).get(key)
            now = self._frame_time()
            done = (now - start) / t.time if start is not None and now is not None and t.time else 0.0
            if done <= 0 or st <= 0:
                return a
            if done >= 1:
                return b
            # Ren'Py's own Dissolve (its blend, its time warp), its time set so that at this st it is as far along
            return renpy.display.transition.Dissolve(st / done, old_widget=a, new_widget=b, time_warp=t.time_warp)

        def _stack_in(self, t):
            # the scene's caught pictures in a transition's old scene and its new, found once per transition object
            stacks = getattr(t, "_scmk_stacks", None)
            if stacks is None:
                stacks = {}
                t._scmk_stacks = stacks           # on the transition itself: Ren'Py makes a new one each interaction
            mine = stacks.get(id(self))
            if mine is None:
                mine = stacks[id(self)] = (self._stack_find(getattr(t, "old_widget", None)),
                                           self._stack_find(getattr(t, "new_widget", None)))
            return mine

        def _stack_find(self, widget):
            # the scene's caught pictures in a scene of Ren'Py's, in drawing order: [(layer, name, game picture, kept)]
            found = []

            def see(x):
                info = getattr(x, "_scmk_stack", None)
                if info is not None and info[0] is self and all(e[1] != info[2] for e in found):
                    found.append(info[1:])
            if widget is not None:
                widget.visit_all(see)
            return found

        def _stack_prepare(self):
            # the scene came on: every picture it bends that it can name up front cut now, before its first frame
            names = set()
            skinned = set(i for i, layer in enumerate(self.layers) if _scmk_rs_skins(layer["draw"], "self"))
            files = self.files
            listing = getattr(renpy, "list_files", None)
            if files and listing is not None and skinned:
                for f in listing():
                    f = f.replace("\\", "/")
                    if f.startswith(files) and "/" not in f[len(files):]:
                        if self.layer_for("file", f[len(files):]) in skinned:
                            names.add(f)
            images = self.images
            if images and skinned:
                table = getattr(getattr(renpy.display, "image", None), "images", None) or {}
                for k in list(table.keys()):
                    n = k[0] if len(k) == 1 else None
                    if n and n.startswith(images) and self.layer_for("image", n[len(images):]) in skinned:
                        # the game's own picture the scene's wrap holds: never drawn here (that would cut it now)
                        d = table[k]
                        info = getattr(d, "_scmk_stack", None)
                        names.add(self.rig.picture_name(info[3] if info is not None else d))
            for layer in self.layers:
                for n in _scmk_rs_skins(layer["draw"], None):
                    if n in self.pictures:
                        names.add(self.pictures[n]["file"])
            names.discard(None)
            took = self.rig.make_cuts(sorted(names), log=self.mod.log)
            self.mod.log("rig scene {}: {} pictures cut in {:.2f} s".format(self.path, len(names), took))
            # (1.4.5) a prepared fill or a skipped picture for no picture the scene bends (one renamed or gone): said
            # once, here, as it is never used
            for key, given in (("fills", getattr(self.rig, "cut_fills", None) or {}),
                               ("skip", getattr(self.rig, "cut_skip", None) or ())):
                for p in sorted(given):
                    if p not in names:
                        self.mod.log('rig scene {}: "{}" names {}, which the scene doesn\'t bend (or can\'t name '
                                     'before it draws it); it is never used'.format(self.path, key, p))

        def _picture(self, name, me):
            if name == "self":
                return me()
            d = self._pics.get(name)
            if d is None:
                spec, size = self.pictures[name], self.rig.size
                d = Image(spec["file"])
                if spec.get("crop"):
                    d = Transform(d, crop=(0, 0) + tuple(size))
                if "cut" in spec:
                    x, y, w, h = spec["cut"]
                    d = Fixed(Transform(d, crop=spec["cut"], xpos=x, ypos=y), xysize=size)
                if "at" in spec:
                    d = Fixed(Transform(d, pos=spec["at"]), xysize=size)
                if "matrix" in spec:
                    d = Transform(child=d, matrixtransform=self.rig.matrix(spec["matrix"]), matrixanchor=(0, 0),
                                  xysize=size)
                self._pics[name] = d
            return d

        def _frames(self, name):
            # a set of frames as displayables, each placed where it goes on the rig's picture (made once)
            shots = self._pics.get(name)
            if shots is None:
                spec, size = self.pictures[name], self.rig.size
                shots = self._pics[name] = [Fixed(Transform(Image(f), pos=spec["at"]), xysize=size)
                                            for f in spec["frames"]]
                try:
                    # all of them loaded now: Ren'Py predicts only the frame shown, the next strokes would wait
                    renpy.start_predict(*[Image(f) for f in spec["frames"]])
                except Exception:
                    pass
            return shots

        def _rider(self, kept, key, bone, picture):
            # one Transform, kept, moved by the bone's matrix each time Ren'Py draws it; a new picture goes in as its
            # child. Unique: Ren'Py's DynamicDisplayable would show a copy of it, made once, so a new picture never
            # showed.
            rider = kept.get(key)
            if rider is None:
                t = Transform(child=picture, function=self._place(bone), matrixanchor=(0, 0), xysize=self.rig.size)
                t._unique()
                rider = kept[key] = [t, picture]
            elif not (picture is rider[1] or picture == rider[1]):
                rider[0].set_child(picture)
                rider[1] = picture
                _scmk_rig_redraw(rider[0])          # Ren'Py keeps a kept Transform's render: a new picture must say so
            return rider[0]

        def _bent(self, keep, key, picture, parts=None):
            # a picture bent by the skin on this frame's pose: one layer, kept, its picture changed in place (the
            # rig's cut picture, stage 2: its base and parts; with parts, 1.4.5's stack: its base, its parts added
            # to parts)
            if parts is not None:
                got = _scmk_rig_cut_layers(self.rig, keep, key, picture, self.pose_now())
                if got is not None:
                    parts.extend(got[1])
                    return got[0]
            cut = _scmk_rig_bent_cut(self.rig, keep, key, picture, self.pose_now())
            if cut is not None:
                return cut
            layer = keep.get(key)
            if layer is None:
                layer = keep[key] = self.rig.skinned(picture, self.pose_now())
            else:
                layer.set_picture(picture)
                layer.set_pose(self.pose_now())
            return layer

        def _skin(self, name, kept, me, key, parts=None):
            if name == "self":
                return self._bent(kept, key, me(), parts)
            return self._bent(self._shared, name, self._picture(name, me), parts)

        def _place(self, bone):
            # a kept Transform's function: its matrix from this frame's pose each time Ren'Py draws it
            scene = self

            def place(trans, st, at):
                trans.matrixtransform = scene.rig.matrix(scene.pose_now()[bone])
                return scene.delay()
            return place

        def _ride(self, node, kept, me, parts=None):
            bone = node["bone"]
            if node["bend"] and any(b[0] == bone for b in self.rig.drawn_skin()):
                return self._skin(node["picture"], kept, me, ("bent", node["id"]), parts)
            picture = self._picture(node["picture"], me)
            if node["move"] == "translate":
                return self._slide(node, kept, picture)
            return self._rider(kept, ("ride", node["id"]), bone, picture)

        def _slide(self, node, kept, picture):
            # a picture moved (not turned) with its bone against the skeleton's first, up and down with a point of
            # the skin ("follow"); less and less toward "edge". One Model, remade only for a new grid or picture.
            rig, pose = self.rig, self.pose_now()
            grid = tuple(self.knobs_now()[node.get("grid", "grid")])
            key = ("slide", node["id"])
            s = kept.get(key)
            if s is None or s["grid"] != grid or not (s["picture"] is picture or s["picture"] == picture):
                t = s["t"] if s is not None else (0.0, 0.0)
                edge = node.get("edge", _SCMK_RS_NO_EDGE)
                model = Model(rig.size).texture(picture)
                model.grid_mesh(*grid).shader("renpy.texture").shader("scmk.rig.slide")
                model.uniform("u_edge", edge).uniform("u_t", t)
                s = kept[key] = {"model": model, "grid": grid, "picture": picture, "t": t}
            first = rig.bones[0]
            dx = pose[node["bone"]][4] - pose[first][4]
            if "follow" in node:
                lx, ly = rig.data[node["follow"]]
                dy = rig.at(pose, lx, ly)[1] - ly
            else:
                dy = pose[node["bone"]][5] - pose[first][5]
            if s["t"] != (dx, dy):
                s["t"] = (dx, dy)
                s["model"].uniform("u_t", s["t"])
                _scmk_rig_redraw(s["model"])
            return s["model"]

        @staticmethod
        def _compose(kept, key, parts, make):
            # a mask or a group made again only when one of its parts is another object (a tier change)
            memo = kept.get(key)
            if memo is not None and len(memo[0]) == len(parts) and all(a is b for a, b in zip(memo[0], parts)):
                return memo[1]
            d = make()
            kept[key] = (tuple(parts), d)
            return d

        def _draw(self, node, kept, me, group=None, parts=None):
            # parts (1.4.5's stack): a cut picture's skin draws give its base, its parts added to the list
            if ("tier" in node and not self.knobs_now()[node["tier"]]) or ("when" in node and not self.cond(node["when"])):
                return self._draw(node["else"], kept, me, parts=parts) if "else" in node else None
            t = node["type"]
            if t == "rig":
                sub = self.subrigs[node["rig"]]
                pose = self.subpose_now(node["rig"], node.get("offset", 0.0))
                picture = self._picture(node["picture"], me)
                key = ("rig", node["id"])
                layer = kept.get(key)
                if layer is None:
                    layer = kept[key] = sub.skinned(picture, pose)
                else:
                    layer.set_picture(picture)
                    layer.set_pose(pose)
                return self._rider(kept, ("rigride", node["id"]), node["bone"], layer) if "bone" in node else layer
            if t == "frames":
                shots = self._frames(node["picture"])
                if node.get("loop") or "strokes" in node:
                    share = self.share_now(node.get("offset", 0.0), node.get("strokes"))
                    if node.get("loop"):
                        shot = shots[int(share * len(shots)) % len(shots)]
                    else:
                        depth = 0.5 - 0.5 * _scmk_rs_math.cos(2 * _scmk_rs_math.pi * share)
                        shot = shots[int(round(depth * (len(shots) - 1)))]
                else:
                    shot = shots[int(round(self.depth_now(node.get("offset", 0.0)) * (len(shots) - 1)))]
                return self._rider(kept, ("frames", node["id"]), node["bone"], shot) if "bone" in node else shot
            if t == "skin":
                return self._skin(node["picture"], kept, me, ("skin", node["id"]), parts)
            if t == "cut":
                return self._picture(node["picture"], me)
            if t == "ride":
                return self._ride(node, kept, me, parts)
            if t == "mask":
                picture = self._draw(node["picture"], kept, me)
                shape = node["shape"]
                shape = group[shape["ref"]] if shape["type"] == "ref" else self._draw(shape, kept, me)
                if picture is None or shape is None:
                    return None
                return self._compose(kept, ("mask", node["id"]), (picture, shape),
                                     lambda: AlphaMask(picture, shape))
            shown = []
            for item in node["items"]:
                shown.append(self._draw(item, kept, me, shown, parts))
            parts = [d for d in shown if d is not None]
            return self._compose(kept, ("group", node["id"]), parts,
                                 lambda: Fixed(*parts, xysize=self.rig.size))

    def _scmk_rs_transition(scene=None):
        # (1.4.5) the transition Ren'Py runs now: (its layer key, it, whether it is a plain Dissolve), or None; with a
        # scene, one on a layer (not the whole screen's) only if the scene's pictures are in it
        face = getattr(renpy.display, "interface", None)
        get = getattr(face, "get_ongoing_transition", None)
        made = getattr(face, "instantiated_transition", None) or {}
        if get is None:
            return None
        for key, t in list(made.items()):
            if get(key) is None:
                continue
            if key is not None and scene is not None and not any(scene._stack_in(t)):
                continue
            dissolve = getattr(getattr(renpy.display, "transition", None), "Dissolve", None)
            return key, t, dissolve is not None and type(t) is dissolve
        return None

    def _scmk_rs_skins(node, which):
        # (1.4.5) the pictures a draw bends by the skin: which "self": does it bend the game's own (True/False);
        # which None: the names of the scene's pictures it bends
        out = set()

        def walk(n):
            if not isinstance(n, _SCMK_RS_DICT):
                return
            t = n.get("type")
            if t == "skin" or (t == "ride" and n.get("bend")):
                out.add(n.get("picture"))
            for k in ("else", "picture", "shape"):
                if isinstance(n.get(k), _SCMK_RS_DICT):
                    walk(n[k])
            for item in n.get("items") or []:
                walk(item)
        walk(node)
        if which == "self":
            return "self" in out
        out.discard("self")
        return out

    _SCMK_RS_FILES = {}                      # mod id -> its scenes that draw files the screens add by path

    _SCMK_RS_FRAME = {}
    _SCMK_RS_SCENES = {}                     # (mod id, scene.json path) -> the scene loaded last from it

    def _scmk_rs_restore(mod_id, path, i, name, cur):
        # a picture a rig scene wrapped, back from a save: drawn by that scene's layer again while it is loaded, else
        # the game's own picture (its mod off, gone, or the scene changed)
        scene = _SCMK_RS_SCENES.get((mod_id, path))
        if scene is None or cur is None or not 0 <= i < len(scene.layers):
            return cur
        try:
            return scene.wrap(i, cur, name)
        except Exception:
            return cur

    def _scmk_rs_frame_class():
        # a DynamicDisplayable that says when it is really drawn (its render), made once on the store's own class.
        # The game may keep it (a picture made from its file path, in its own objects), so a save writes it as the
        # game's picture and what finds the scene again: its class is made here and its drawing function is a closure,
        # neither of which a save can write
        base = DynamicDisplayable
        if not isinstance(base, type):
            return None
        cls = _SCMK_RS_FRAME.get(base)
        if cls is None:
            class SCMKRigFrame(base):
                def __init__(self, function, seen, saved):
                    base.__init__(self, function)
                    self._scmk_seen = seen
                    self._scmk_saved = saved

                def render(self, w, h, st, at):
                    self._scmk_seen()
                    draw = getattr(base, "render", None)
                    return draw(self, w, h, st, at) if draw is not None else None

                def __reduce__(self):
                    return (_scmk_rs_restore, self._scmk_saved)
            cls = _SCMK_RS_FRAME[base] = SCMKRigFrame
        return cls

    def _scmk_rs_hook_files(scene):
        # one hook on renpy.easy.displayable per mod, for all of its scenes
        mod = scene.mod
        scenes = _SCMK_RS_FILES.get(mod.id)
        if scenes is not None:
            scenes.append(scene)
            return
        scenes = _SCMK_RS_FILES[mod.id] = [scene]

        def rig_scene_files(original, d, *args, **kwargs):
            rv = original(d, *args, **kwargs)
            if isinstance(d, str):
                p = d.replace("\\", "/")
                name = p.split("/")[-1]
                mine = [(s, i) for s, i in ((s, s.layer_for("file", name)) for s in scenes if s.files in p)
                        if i is not None]
                if mine:
                    # the scene that is on now (scenes sharing a folder told apart by "when"), else the first
                    s, i = next((x for x in mine if x[0].on()), mine[0]) if len(mine) > 1 else mine[0]
                    return s.wrap(i, rv, name)
            return rv
        mod.wrap(renpy.easy, "displayable", rig_scene_files)
        if hasattr(renpy.easy, "displayable_or_none"):
            # Transform(path) turns a path into a picture this way, past renpy.easy.displayable (an explore panel's
            # Transform(path, fit="contain")): the same rule
            mod.wrap(renpy.easy, "displayable_or_none", rig_scene_files)

    def _scmk_rs_build(path, mod, active, clock, amount):
        # a scene from its files, or an exception saying why not
        if not mod.loadable(path):
            raise ValueError("it is not there")
        try:
            data = _scmk_rs_json.loads(mod.read(path).decode("utf-8-sig"))
        except ValueError as e:
            raise ValueError("not valid JSON: {}".format(e))
        if not isinstance(data, _SCMK_RS_DICT):
            raise ValueError("not a JSON object")
        if data.get("format") != 1:
            raise ValueError('"format" is {!r}, this kit reads 1'.format(data.get("format")))
        folder = path.rsplit("/", 1)[0] + "/" if "/" in path else ""
        for key in ("skeleton", "skin"):
            if not _scmk_rs_str(data.get(key)):
                raise ValueError('"{}" names no file'.format(key))
        rig = _scmk_rig_load(folder + data["skeleton"], folder + data["skin"], mod)
        return SCMKRigScene(path, data, rig, mod, active, clock, amount)

    def _scmk_motion_rig_scene(path, mod=None, active=None, clock=None, amount=None, apply=True):
        mod = mod or scmk.me
        try:
            scene = _scmk_rs_build(path, mod, active, clock, amount)
        except Exception as e:
            mod.log("rig scene not used ({}): {}; the pictures show without it".format(path, e))
            return None
        scene._made = (path, active, clock, amount)
        _SCMK_RS_SCENES[(mod.id, path)] = scene
        if apply:
            scene.apply()
        return scene

    SCMKMotion.rig_scene = lambda self, path, mod=None, active=None, clock=None, amount=None, apply=True: \
        _scmk_motion_rig_scene(path, mod, active, clock, amount, apply)
