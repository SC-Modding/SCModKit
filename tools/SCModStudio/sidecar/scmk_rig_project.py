"""SC Mod Studio's rig project: a rig folder (skeleton.json, skin.json, scene.json; studio.json with the picture's path)
as a model the window edits, and back.

The model holds the bones' pivots in the picture's pixels (y down, as scrig_core.rigfile.skeleton takes them), the
reach circles, the floor and the pinned edges. Saving re-reads the files and changes only what the model changed: a
bone, circle or value left as it was keeps its JSON exactly (a script's -0.0 or 600.0 too), and a file nothing changed
in isn't written. The kit's own checks (kitmath, the game's code) say what the game would refuse.

    open_rig(folder) -> {"model", "picture", "errors", "scene_files"}
    save_rig(folder, model, picture=None) -> {"errors"}
    check_rig(folder, model) -> [mistakes]
    new_rig(folder, picture, size)
    preview_rig(folder, model) -> what the kit would play after a save (written nowhere)

A model the files can't take raises ValueError with a plain message. Nothing here reads or writes a picture.
"""
import io
import json
import os
import re
import sys

import scmk_maker_core as core

_SCRIG = os.path.join(core.BASE, "tools", "SCRig")
if os.path.isdir(_SCRIG) and _SCRIG not in sys.path:
    sys.path.insert(0, _SCRIG)
from scrig_core import rigfile  # noqa: E402

NAME = re.compile(r"[a-z][a-z0-9_]*\Z")
SIDES = ("left", "right", "top", "bottom")
STILL = {"still": {"bones": {"root": {"translate": [{"time": 0.0, "x": 0.0, "y": 0.0}]}}}}


def _num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and v == v and v not in (float("inf"), float("-inf"))


def _clean(v):
    # a whole number as an int (and -0.0 as 0), as the rig scripts write them
    v = float(v)
    return int(v) if v.is_integer() else v


def _close(a, b):
    return abs(float(a) - float(b)) <= 1e-6


def _load(path):
    with io.open(path, encoding="utf-8-sig") as f:
        text = f.read()
    try:
        data = json.loads(text)
    except ValueError as e:
        raise ValueError("{} is not valid JSON: {}".format(os.path.basename(path), e))
    if not isinstance(data, dict):
        raise ValueError("{} is not a JSON object".format(os.path.basename(path)))
    return data, ("\n" if text.endswith("\n") else "")


def _safe(picture):
    # {"game": "images/..."} or {"file": "<under the rig folder>"}: a path, never a picture's data
    if not (isinstance(picture, dict) and len(picture) == 1 and next(iter(picture)) in ("game", "file")):
        raise ValueError('the picture is {"game": "<a game path>"} or {"file": "<a file in the rig folder>"}')
    p = next(iter(picture.values()))
    parts = p.replace("\\", "/").split("/") if isinstance(p, str) else [""]
    if not p or p.startswith(("/", "\\")) or ":" in p or any(x in ("", ".", "..") for x in parts):
        raise ValueError("the picture's path {!r} isn't one inside the game or the rig folder".format(p))
    return picture


class _Rig(object):
    """The rig's files as they are on disk, and the model made from them."""

    def __init__(self, folder):
        self.folder = os.path.abspath(folder)
        for f in ("skeleton.json", "skin.json"):
            if not os.path.isfile(os.path.join(self.folder, f)):
                raise ValueError("{} has no {}: it isn't a rig".format(self.folder, f))
        self.sk, self.sk_end = _load(os.path.join(self.folder, "skeleton.json"))
        self.skin, self.skin_end = _load(os.path.join(self.folder, "skin.json"))
        bones = self.sk.get("bones")
        if not isinstance(bones, list) or not bones or \
                not all(isinstance(b, dict) and isinstance(b.get("name"), str) and b["name"] for b in bones):
            raise ValueError("skeleton.json: its bones are [{\"name\": ...}, ...]")
        size = self.skin.get("size")
        if not (isinstance(size, list) and len(size) == 2 and all(_num(v) and v > 0 for v in size)):
            raise ValueError("skin.json: no size [width, height]")
        self.size = [_clean(size[0]), _clean(size[1])]
        sp = os.path.join(self.folder, "scene.json")
        self.scene = _load(sp)[0] if os.path.isfile(sp) else {}
        self.by = {b["name"]: b for b in bones}
        self.pivots = self._pivots()
        self.used = self._used()

    def _pivots(self):
        # each bone's pivot on the picture: its parents' offsets added up (y flipped), the first against the centre;
        # a bone listed before its parent (which the kit refuses) still gets its place
        w, h = self.size
        out = {}

        def at(name, seen):
            if name in out:
                return out[name]
            b = self.by[name]
            p = b.get("parent")
            base = at(p, seen | {name}) if p in self.by and p not in seen else (w / 2.0, h / 2.0)
            x = b.get("x", 0) if _num(b.get("x", 0)) else 0
            y = b.get("y", 0) if _num(b.get("y", 0)) else 0
            out[name] = (base[0] + x, base[1] - y)
            return out[name]

        for n in self.by:
            at(n, frozenset())
        return out

    def _used(self):
        used = {n: [] for n in self.by}
        for an, a in (self.sk.get("animations") or {}).items():
            for bn in ((a or {}).get("bones") or {}) if isinstance(a, dict) else {}:
                if bn in used:
                    used[bn].append("animation " + an)
        named = set()

        def walk(v):
            if isinstance(v, str):
                named.add(v)
            elif isinstance(v, dict):
                for x in v.values():
                    walk(x)
            elif isinstance(v, list):
                for x in v:
                    walk(x)
        walk(self.scene)
        springs = self.skin.get("springs") if isinstance(self.skin.get("springs"), dict) else {}
        follows = {s.get("follow") for s in springs.values() if isinstance(s, dict)}
        detail = self.skin.get("detail") if isinstance(self.skin.get("detail"), list) else []
        for n in used:
            if n in named:
                used[n].append("scene.json")
            if n in springs or n in follows:
                used[n].append("springs")
            if n in detail:
                used[n].append("detail")
        return used

    def locked(self):
        turned = [n for n, b in self.by.items() if _num(b.get("rotation", 0)) and b.get("rotation", 0) != 0]
        if turned:
            return ("bones with a rotation ({}): the Studio shows this rig but can't change it yet (its import comes "
                    "in 0.9.13)".format(", ".join(turned)))
        return None

    def model(self):
        sk = self.skin.get("skin") if isinstance(self.skin.get("skin"), dict) else {}
        circles = []
        for bone, v in sk.items():
            if isinstance(v, list) and len(v) in (3, 4) and all(_num(x) for x in v):
                circles.append({"bone": bone, "x": _clean(v[0]), "y": _clean(v[1]), "r": _clean(v[2]),
                                "s": _clean(v[3]) if len(v) == 4 else None})
        pin = self.skin.get("pin") if isinstance(self.skin.get("pin"), dict) else {}
        floor = self.skin.get("root_floor")
        return {"size": list(self.size),
                "bones": [{"name": n, "parent": b.get("parent"), "px": _clean(self.pivots[n][0]),
                           "py": _clean(self.pivots[n][1]), "used": list(self.used[n])} for n, b in self.by.items()],
                "skin": circles, "root_floor": floor if _num(floor) else None,
                "pin": {k: v for k, v in pin.items() if k in SIDES and _num(v)}, "locked": self.locked()}

    def picture(self):
        sp = os.path.join(self.folder, "studio.json")
        if os.path.isfile(sp):
            try:
                return _safe(_load(sp)[0].get("picture"))
            except ValueError:
                pass
        pics = self.scene.get("pictures") if isinstance(self.scene.get("pictures"), dict) else {}
        for layer in self.scene.get("layers") or []:
            name = ((layer or {}).get("draw") or {}).get("skin") if isinstance(layer, dict) else None
            f = (pics.get(name) or {}).get("file") if isinstance(name, str) and name != "self" else None
            if isinstance(f, str) and f.startswith("images/"):
                return {"game": f}
        return None

    # ---- the files from a model --------------------------------------------------------------------------------
    def build(self, model):
        bones = model.get("bones") if isinstance(model, dict) else None
        if not isinstance(bones, list) or not bones:
            raise ValueError("a rig needs at least one bone")
        names = []
        for b in bones:
            n = b.get("name") if isinstance(b, dict) else None
            if not isinstance(n, str) or not n:
                raise ValueError("a bone needs a name")
            if n in names:
                raise ValueError('two bones are called "{}"'.format(n))
            if n not in self.by and not NAME.match(n):
                raise ValueError('"{}" can\'t be a bone\'s name: a to z, 0 to 9 and _, starting with a letter'.format(n))
            if not (_num(b.get("px")) and _num(b.get("py"))):
                raise ValueError('bone "{}" needs its place (px, py) as numbers'.format(n))
            names.append(n)
        model_by = {b["name"]: b for b in bones}
        for n in self.by:
            if n not in model_by and self.used[n]:
                raise ValueError('bone "{}" can\'t go: {} name it'.format(n, ", ".join(self.used[n])))
        for b in bones:
            p = b.get("parent")
            if p is not None and p not in model_by:
                raise ValueError('bone "{}": its parent "{}" isn\'t a bone of this rig'.format(b["name"], p))
            seen, q = {b["name"]}, p
            while q is not None:
                if q in seen:
                    raise ValueError('bone "{}" can\'t be under "{}": that one is under it'.format(b["name"], p))
                seen.add(q)
                q = model_by[q].get("parent")

        def same_bone(b):
            o = self.by.get(b["name"])
            if o is None or o.get("parent") != b.get("parent"):
                return False
            if not (_close(b["px"], self.pivots[b["name"]][0]) and _close(b["py"], self.pivots[b["name"]][1])):
                return False
            p = b.get("parent")
            return p is None or p not in self.by or (_close(model_by[p]["px"], self.pivots[p][0]) and
                                                     _close(model_by[p]["py"], self.pivots[p][1]))

        sk = dict(self.sk)
        if names == list(self.by) and all(same_bone(b) for b in bones):
            sk["bones"] = self.sk["bones"]
        else:
            order, placed, pending = [], set(), list(bones)
            while pending:
                for b in list(pending):
                    if b.get("parent") is None or b["parent"] in placed:
                        order.append(b)
                        placed.add(b["name"])
                        pending.remove(b)
            w, h = self.size
            out = []
            for b in order:
                if same_bone(b) and (b.get("parent") is None or b["parent"] in self.by):
                    out.append(self.by[b["name"]])
                    continue
                old = self.by.get(b["name"], {"name": b["name"]})
                p = b.get("parent")
                base = (model_by[p]["px"], model_by[p]["py"]) if p is not None else (w / 2.0, h / 2.0)
                e = {"name": b["name"]}
                if p is not None:
                    e["parent"] = p
                e["x"] = _clean(b["px"] - base[0])
                e["y"] = _clean(-(b["py"] - base[1]))
                for k, v in old.items():                      # what else the bone had (its rotation, a colour)
                    if k not in ("name", "parent", "x", "y"):
                        e[k] = v
                out.append(e)
            sk["bones"] = out
        return sk, self._build_skin(model, set(names))

    def _build_skin(self, model, names):
        old = self.skin.get("skin") if isinstance(self.skin.get("skin"), dict) else {}
        circles = model.get("skin") or []
        sk = {}
        for c in circles:
            bone = c.get("bone") if isinstance(c, dict) else None
            if bone not in names:
                raise ValueError('a reach circle is for bone "{}", which this rig doesn\'t have'.format(bone))
            if bone in sk:
                raise ValueError('bone "{}" has two reach circles'.format(bone))
            vals = [c.get("x"), c.get("y"), c.get("r")] + ([c["s"]] if c.get("s") is not None else [])
            if not all(_num(v) for v in vals):
                raise ValueError('the reach circle of "{}" needs x, y and a radius as numbers'.format(bone))
            ov = old.get(bone)
            same = isinstance(ov, list) and len(ov) == len(vals) and all(_num(a) and _close(a, b) for a, b in zip(ov, vals))
            sk[bone] = ov if same else [_clean(v) for v in vals]
        # what the model shows of the file (view) unchanged: that part stays exactly as the file has it, even what the
        # model leaves out (a circle the kit would refuse, a floor written as text, a pin side of 0)
        view = self.model()
        skin = dict(self.skin)
        if not _same_circles(circles, view["skin"]):
            skin["skin"] = sk if list(sk) != list(old) or any(sk[k] is not old[k] for k in sk) else old
        floor = model.get("root_floor")
        if _same_number(floor, view["root_floor"]):
            pass
        elif floor is None:
            skin.pop("root_floor", None)
        elif not _num(floor):
            raise ValueError("the floor is a number above 0")
        elif not (_num(self.skin.get("root_floor")) and _close(self.skin["root_floor"], floor)):
            skin = _put_after(skin, "root_floor", _clean(floor) if float(floor).is_integer() else floor, "skin")
        pin = model.get("pin") or {}
        if not isinstance(pin, dict) or any(k not in SIDES or not _num(v) or v < 0 for k, v in pin.items()):
            raise ValueError("pinned edges are left, right, top and bottom, each pixels (0 or more)")
        if set(pin) == set(view["pin"]) and all(_close(pin[k], view["pin"][k]) for k in pin):
            return skin
        pin = {k: v for k, v in pin.items() if v > 0}
        oldpin = self.skin.get("pin") if isinstance(self.skin.get("pin"), dict) else None
        if not pin:
            skin.pop("pin", None)
        elif not (oldpin is not None and set(oldpin) == set(pin) and all(_close(oldpin[k], pin[k]) for k in pin)):
            ordered = {k: _clean(pin[k]) for k in (list(oldpin or {}) + list(SIDES)) if k in pin}
            skin = _put_after(skin, "pin", ordered, "root_floor" if "root_floor" in skin else "skin")
        return skin


def _same_number(a, b):
    return (a is None and b is None) or (_num(a) and _num(b) and _close(a, b))


def _same_circles(circles, view):
    # the model's reach circles as open_rig showed them: same bones, order and numbers
    if not isinstance(circles, list) or len(circles) != len(view):
        return False
    for c, v in zip(circles, view):
        if not isinstance(c, dict) or c.get("bone") != v["bone"]:
            return False
        if not all(_same_number(c.get(k), v[k]) for k in ("x", "y", "r", "s")):
            return False
    return True


def _put_after(d, key, value, after):
    # a key set in place, or put after another (where rigfile.skin puts it) when it's new
    if key in d:
        d = dict(d)
        d[key] = value
        return d
    out = {}
    for k, v in d.items():
        out[k] = v
        if k == after:
            out[key] = value
    if key not in out:
        out[key] = value
    return out


def _check(sk, skin):
    try:
        rigfile.check(sk, skin)
        return []
    except ValueError as e:
        return [str(e)]


def open_rig(folder):
    r = _Rig(folder)
    return {"model": r.model(), "picture": r.picture(), "errors": _check(r.sk, r.skin),
            "scene_files": r.scene.get("files") if isinstance(r.scene.get("files"), str) else None}


def check_rig(folder, model):
    r = _Rig(folder)
    sk, skin = r.build(model)
    return _check(sk, skin)


def save_rig(folder, model, picture=None):
    r = _Rig(folder)
    if picture is not None:
        _safe(picture)
    sk, skin = r.build(model)
    changed_sk = json.dumps(sk) != json.dumps(r.sk)
    changed_skin = json.dumps(skin) != json.dumps(r.skin)
    lock = r.locked()
    if lock and (changed_sk or changed_skin):
        raise ValueError(lock)
    if changed_sk:
        rigfile.write_json(os.path.join(r.folder, "skeleton.json"), sk, r.sk_end)
    if changed_skin:
        rigfile.write_json(os.path.join(r.folder, "skin.json"), skin, r.skin_end)
    if picture is not None and picture != r.picture():
        rigfile.write_json(os.path.join(r.folder, "studio.json"), {"format": 1, "picture": picture})
    return {"errors": _check(sk, skin)}


PREVIEW_KNOBS = ("grid", "max_bones", "rate", "samples", "smooth_keys", "springs")


def preview_rig(folder, model):
    """What the kit would play after a save, written nowhere: the files saving would write (build, the same code),
    read by the kit's own rig (kitmath). The kit's words when it refuses them; otherwise the dicts, the animation to
    play (scene.json's, else the first), the deepest moment, each quality tier's knobs and drawn skin bones, and the
    kit's skin shader for each bone count drawn."""
    from scrig_core import kitmath
    r = _Rig(folder)
    sk, skin = r.build(model)
    try:
        rig = kitmath.Rig(sk, skin)
    except ValueError as e:
        return {"errors": [str(e)]}
    anim = r.scene.get("anim")
    drawn = {t: [b[0] for b in rig.drawn_skin(t)] for t in kitmath.SCMK_TIERS}
    shaders = {}
    for names in drawn.values():
        if str(len(names)) not in shaders:
            variables, code = kitmath._scmk_rig_skin_shader(len(names))
            shaders[str(len(names))] = {"variables": variables, "code": code}
    knobs = {t: {k: (list(v) if isinstance(v, tuple) else v) for k, v in kitmath.knobs(t).items() if k in PREVIEW_KNOBS}
             for t in kitmath.SCMK_TIERS}
    return {"errors": [], "skeleton": sk, "skin": skin,
            "anim": anim if isinstance(anim, str) and anim in rig.anims else rig.anim, "deep": rig.deep,
            "tiers": list(kitmath.SCMK_TIERS), "knobs": knobs, "drawn": drawn, "shaders": shaders}


def new_rig(folder, picture, size):
    _safe(picture)
    if not (isinstance(size, list) and len(size) == 2 and all(_num(v) and v > 0 for v in size)):
        raise ValueError("the picture's size is [width, height] in pixels")
    w, h = int(round(size[0])), int(round(size[1]))
    folder = os.path.abspath(folder)
    if os.path.exists(os.path.join(folder, "skeleton.json")):
        raise ValueError("{} has a rig already: open it".format(folder))
    os.makedirs(folder, exist_ok=True)
    sk = rigfile.skeleton([("root", None, (w / 2.0, h / 2.0))], (w, h), json.loads(json.dumps(STILL)),
                          made_by="SC Mod Studio")
    sk["bones"][0]["x"], sk["bones"][0]["y"] = _clean(sk["bones"][0]["x"]), _clean(sk["bones"][0]["y"])
    rigfile.write_json(os.path.join(folder, "skeleton.json"), sk)
    rigfile.write_json(os.path.join(folder, "skin.json"), rigfile.skin((w, h), {"root": [w // 2, h // 2, max(w, h)]}))
    rigfile.write_json(os.path.join(folder, "studio.json"), {"format": 1, "picture": picture})
