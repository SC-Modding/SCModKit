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

The model's "motion" holds the animations (their length, keys in the picture's terms, and, for those made with
generators, their recipe: scmk_rig_motion.py), kept in motion.json beside the rig; the kit ignores that file.

A model the files can't take raises ValueError with a plain message. Nothing here reads or writes a picture.
"""
import io
import json
import math
import os
import re
import shutil
import sys

import scmk_maker_core as core

_SCRIG = os.path.join(core.BASE, "tools", "SCRig")
if os.path.isdir(_SCRIG) and _SCRIG not in sys.path:
    sys.path.insert(0, _SCRIG)
from scrig_core import kitmath, rigfile  # noqa: E402

import scmk_rig_motion as motion  # noqa: E402

NAME = re.compile(r"[a-z][a-z0-9_]*\Z")
MASK_NAME = re.compile(r"[a-z0-9_]+\.png\Z")
SIDES = ("left", "right", "top", "bottom")
STILL = {"still": {"bones": {"root": {"translate": [{"time": 0.0, "x": 0.0, "y": 0.0}]}}}}


def _world_matrices(by):
    # {bone: its world matrix} as the kit makes it (kitmath), from {name: bone entry}; a bone listed before its parent
    # (which the kit refuses) still gets one
    out = {}

    def world(name, seen):
        if name in out:
            return out[name]
        b = by[name]
        p = b.get("parent")
        base = world(p, seen | {name}) if p in by and p not in seen else None
        local = kitmath._scmk_rig_local(_n(b, "x"), _n(b, "y"), _n(b, "rotation"))
        out[name] = kitmath._scmk_rig_mul(base, local) if base else local
        return out[name]

    for n in by:
        world(n, frozenset())
    return out


def _turn(m):
    # a world matrix's turn, in degrees (the kit's bones turn counter-clockwise, y up)
    return math.degrees(math.atan2(m[2], m[0]))


def _n(d, k, default=0):
    # a bone's number as the kit reads it (anything else counts as the default)
    v = d.get(k, default)
    return v if _num(v) else default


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
        mp = os.path.join(self.folder, "motion.json")
        self.motion_file, self.motion_end, notes = None, "\n", []
        self.motion_aside = False            # a motion.json the Studio can't read: it's never written over unasked
        if os.path.isfile(mp):
            try:
                self.motion_file, end = _load(mp)
                self.motion_end = end or "\n"
            except ValueError as e:
                notes.append("{}: it's left aside".format(e))
                self.motion_aside = True
        self.anim_used = self._anim_used()
        self.motion = self._motion(notes)
        self.built_recipes = None
        # masks.json: the Studio's recipes of the masks it wrote (the kit ignores it); one it can't read is left alone
        kp = os.path.join(self.folder, "masks.json")
        self.masks_file, self.masks_end, self.masks_aside, self.mask_recipes = None, "\n", False, {}
        if os.path.isfile(kp):
            try:
                self.masks_file, end = _load(kp)
                self.masks_end = end or "\n"
                if self.masks_file.get("format") != 1 or not isinstance(self.masks_file.get("masks"), dict):
                    raise ValueError('masks.json isn\'t {"format": 1, "masks": {...}}')
                self.mask_recipes = self.masks_file["masks"]
            except ValueError as e:
                self.motion["notes"].append("{}: it's left aside".format(e))
                self.masks_aside = True

    def _pivots(self):
        # each bone's pivot on the picture, placed as the kit places it: its parents' world matrices (their offsets
        # and rotations, kitmath's), the first against the centre, y flipped; a bone listed before its parent (which
        # the kit refuses) still gets its place. The world matrices are kept for build.
        w, h = self.size
        self.worlds = _world_matrices(self.by)
        return {n: (m[4] + w / 2.0, h / 2.0 - m[5]) for n, m in self.worlds.items()}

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

    def _anim_used(self):
        # the animations scene.json names ("anim", and each of "anims"): they can't go
        names = set()
        if isinstance(self.scene.get("anim"), str):
            names.add(self.scene["anim"])
        for e in self.scene.get("anims") or []:
            if isinstance(e, dict) and isinstance(e.get("anim"), str):
                names.add(e["anim"])
        return names

    def _motion(self, notes):
        # the model's motion: each animation as the keys table and the generator panel show it; motion.json's recipes
        # checked against the skeleton (what it names that isn't there is left out, with a note)
        anims = self.sk.get("animations") if isinstance(self.sk.get("animations"), dict) else {}
        recipes = {}
        raw = self.motion_file
        if raw is not None:
            ra = raw.get("animations") if isinstance(raw, dict) else None
            if not isinstance(ra, dict) or raw.get("format") != 1:
                notes.append('motion.json isn\'t {"format": 1, "animations": {...}}: it\'s left aside')
                self.motion_aside = True
                ra = {}
            for name, r in ra.items():
                if name not in anims:
                    notes.append('motion.json: there is no animation "{}"'.format(name))
                    continue
                bones = r.get("bones") if isinstance(r, dict) and isinstance(r.get("bones"), dict) else {}
                per = r.get("per_stroke", 16) if isinstance(r, dict) else 16
                if not (isinstance(per, int) and not isinstance(per, bool) and 2 <= per <= 120):
                    notes.append("motion.json, {}: keys a stroke is a whole number, 2 to 120: its keys are edited by "
                                 "hand".format(name))
                    continue
                keep = {}
                for b, chans in bones.items():
                    if b not in self.by:
                        notes.append('motion.json: bone "{}" isn\'t in the rig: its moves are left out'.format(b))
                        continue
                    keep[b] = chans
                try:
                    baked = motion.bake_recipe(keep, motion.duration(anims[name]), per,
                                               parents={n: x.get("parent") for n, x in self.by.items()})
                except Exception as e:                       # a recipe the bake can't take: keys by hand, said why
                    notes.append("motion.json, {}: {}: its keys are edited by hand".format(name, e))
                    continue
                if baked != anims[name]:
                    notes.append("{}: its keys aren't what its generators make (changed outside the Studio); "
                                 "changing its generators bakes them again".format(name))
                recipes[name] = (keep, per)
        out = []
        for name, a in anims.items():
            rec = recipes.get(name)
            length = _clean(motion.duration(a))
            if rec and not length > 0:
                length = 0.8                                 # generators with nothing moving yet: a stroke to start
            out.append({"name": name, "length": length, "made": "generators" if rec else "keys",
                        "per_stroke": rec[1] if rec else None, "used": ["scene.json"] if name in self.anim_used else [],
                        "keys": motion.to_picture(a), "generators": rec[0] if rec else None})
        return {"animations": out, "notes": notes}

    def locked(self):
        # what the Studio can't keep while it moves bones: a scale, a shear or another transform (Spine's; the kit
        # leaves them out too). Rotations are kept: bones are placed through their parents' world matrices.
        odd = [n for n, b in self.by.items()
               if any(_n(b, k, 1) != 1 for k in ("scaleX", "scaleY")) or any(_n(b, k) != 0 for k in ("shearX", "shearY"))
               or b.get("transform", "normal") != "normal"]
        if odd:
            return ("bones with a scale, a shear or another transform ({}): the Studio shows this rig but can't change "
                    "it (the kit leaves those out too)".format(", ".join(odd)))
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
                "bones": [dict({"name": n, "parent": b.get("parent"), "px": _clean(self.pivots[n][0]),
                                "py": _clean(self.pivots[n][1]), "used": list(self.used[n])},
                               **({"rotation": _n(b, "rotation")} if _n(b, "rotation") else {}))   # shown, not edited
                          for n, b in self.by.items()],
                "skin": circles, "root_floor": floor if _num(floor) else None,
                "pin": {k: v for k, v in pin.items() if k in SIDES and _num(v)}, "locked": self.locked(),
                "motion": json.loads(json.dumps(self.motion)),
                "dabs": self._dabs_view(), "painted": self._painted(),
                "mapped": self._maps_info()[0], "maps_problem": self._maps_info()[1],
                # (the mesh step) whether skin.json names mesh.json and it's there: a rig painted before it has none
                "meshed": self.skin.get("mesh") == "mesh.json" and os.path.isfile(os.path.join(self.folder, "mesh.json")),
                # (stage 2, 1.4.5) the painted parts cut out of every picture the rig bends: {"bones": {bone: {}},
                # "fills": {picture: {bone: {"fill", "at"}}}, "skip": [picture]}
                "cuts": self._cuts_view(),
                # (1.4.5 part 2) scene.json's layers placed after a piece: {layer index: piece}
                "sceneAfter": self._scene_after(),
                "masks": {"files": sorted(n for n in os.listdir(self.folder) if n.lower().endswith(".png") and
                                          os.path.isfile(os.path.join(self.folder, n)) and
                                          n != (self.picture() or {}).get("file")),     # the rig's picture isn't one
                          "recipes": json.loads(json.dumps(self.mask_recipes))}}

    def _cuts_view(self):
        # skin.json's "cuts" as the model shows them, always 1.4.5's form: a rig cut by 1.4.0 (one "picture", each
        # bone's fill in "bones") comes in with its fills under that picture. (Part 2) The pieces form as written.
        cuts = self.skin.get("cuts")
        if isinstance(cuts, dict) and isinstance(cuts.get("pieces"), list):
            out = {"pieces": json.loads(json.dumps(cuts["pieces"]))}
            if isinstance(cuts.get("fills"), dict) and cuts["fills"]:
                out["fills"] = json.loads(json.dumps(cuts["fills"]))
            if isinstance(cuts.get("skip"), list) and cuts["skip"]:
                out["skip"] = list(cuts["skip"])
            return out
        if not (isinstance(cuts, dict) and isinstance(cuts.get("bones"), dict)):
            return None
        out = {"bones": {b: {} for b in cuts["bones"]}}
        if "picture" in cuts:
            pic = cuts.get("picture")
            fills = {b: e for b, e in cuts["bones"].items() if isinstance(e, dict) and e.get("fill")}
            if isinstance(pic, str) and pic and fills:
                out["fills"] = {pic: json.loads(json.dumps(fills))}
            return out
        if isinstance(cuts.get("fills"), dict) and cuts["fills"]:
            out["fills"] = json.loads(json.dumps(cuts["fills"]))
        if isinstance(cuts.get("skip"), list) and cuts["skip"]:
            out["skip"] = list(cuts["skip"])
        return out

    def _build_cuts(self, model, sk, skin):
        # the model's cuts after "mesh" (or "maps", "dabs", "skin"), in 1.4.5's form (every picture the rig bends
        # cut; prepared fills by picture; pictures left uncut); a bone without a circle, or the first bone (it holds
        # the rest), isn't written, nor its fills; none left: no key. The fill pictures stay as they are either way
        # (a working file of the person's).
        cuts = model.get("cuts")
        if isinstance(cuts, dict) and "pieces" in cuts:
            return self._build_pieces(cuts, sk, skin)
        rule = 'cuts are {"bones": {bone: {}}, "fills": {picture: {bone: {"fill": file, "at": [x, y]}}}, "skip": [picture]}'
        if cuts is not None:
            if not (isinstance(cuts, dict) and isinstance(cuts.get("bones"), dict)):
                raise ValueError(rule)
            for bone, e in cuts["bones"].items():
                if e != {}:
                    raise ValueError('the cut of "{}" is {{}} (its fills are in "fills", by picture)'.format(bone))
            fills = cuts.get("fills", {})
            if not isinstance(fills, dict) or not all(isinstance(v, dict) for v in fills.values()):
                raise ValueError(rule)
            for pic, entries in fills.items():
                for bone, e in entries.items():
                    if not (isinstance(e, dict) and set(e) == {"fill", "at"} and isinstance(e["fill"], str) and e["fill"]
                            and isinstance(e["at"], list) and len(e["at"]) == 2 and all(_num(v) for v in e["at"])):
                        raise ValueError('the fill of "{}" on {}: "fill" (a file) and "at" ([x, y]) go together'.format(
                            bone, pic))
            skip = cuts.get("skip", [])
            if not (isinstance(skip, list) and all(isinstance(p, str) and p for p in skip)):
                raise ValueError(rule)
        old = self.skin.get("cuts")
        if isinstance(old, dict) and "picture" in old and cuts is not None \
                and json.dumps(cuts, sort_keys=True) == json.dumps(self._cuts_view(), sort_keys=True):
            # a rig cut by 1.4.0, its cuts as they were opened: kept in 1.4.0's form (one picture cut, kit 1.4.0)
            # until they change, never switched to every picture by a save made for something else
            return skin if json.dumps(skin.get("cuts")) == json.dumps(old) else _put_after(
                skin, "cuts", old, next(k for k in ("mesh", "maps", "dabs", "skin") if k in skin))
        first = next(iter(sk), None)
        bones = {b: {} for b in sk if b != first and b in (cuts or {}).get("bones", {})}
        if not bones:
            if "cuts" in skin:
                skin = dict(skin)
                skin.pop("cuts")
            return skin
        value = {"bones": bones}
        fills = {}
        for pic, entries in ((cuts or {}).get("fills") or {}).items():
            kept = {b: {"fill": e["fill"], "at": [_clean(v) for v in e["at"]]} for b, e in entries.items() if b in bones}
            if kept:
                fills[pic] = kept
        if fills:
            value["fills"] = fills
        if (cuts or {}).get("skip"):
            value["skip"] = list(cuts["skip"])
        if json.dumps(skin.get("cuts")) == json.dumps(value):
            return skin
        after = next(k for k in ("mesh", "maps", "dabs", "skin") if k in skin)
        return _put_after(skin, "cuts", value, after)

    def _build_pieces(self, cuts, sk, skin):
        # (1.4.5 part 2) the model's cuts as pieces: {"pieces": [{"name", "bone"?, "shape"?, "art"?: {picture: {"file",
        # "at"}}}], "fills": {picture: {piece: {"fill", "at"}}}, "skip": [picture]}, in drawing order. A piece whose
        # bone the skin has no circle for, or the first bone, isn't written, nor its fills. A rig cut in an older form
        # whose pieces equal what it opened keeps that form, byte for byte (it needs no newer kit)
        rule = ('cuts are {"pieces": [{"name": name, "bone": bone, "shape": file, "art": {picture: {"file": file, '
                '"at": [x, y]}}}], "fills": {picture: {piece: {"fill": file, "at": [x, y]}}}, "skip": [picture]}')
        pieces = cuts.get("pieces")
        if not isinstance(pieces, list):
            raise ValueError(rule)
        seen = set()
        for p in pieces:
            name = p.get("name") if isinstance(p, dict) else None
            if not (isinstance(name, str) and NAME.match(name)) or set(p) - {"name", "bone", "shape", "art"}:
                raise ValueError("a piece is {}; its name small letters, digits and _, a letter first: {}".format(
                    rule, json.dumps(p)[:80]))
            if name in seen:
                raise ValueError('two pieces are named "{}"'.format(name))
            seen.add(name)
            if ("bone" in p and not (isinstance(p["bone"], str) and p["bone"])) or \
                    ("shape" in p and not (isinstance(p["shape"], str) and p["shape"])) or \
                    ("bone" not in p and "shape" not in p):
                raise ValueError('the piece "{}" needs a "bone" or a "shape" (a file)'.format(name))
            art = p.get("art", {})
            if not isinstance(art, dict) or not all(
                    isinstance(e, dict) and set(e) == {"file", "at"} and isinstance(e["file"], str) and e["file"]
                    and isinstance(e["at"], list) and len(e["at"]) == 2 and all(_num(v) for v in e["at"])
                    for e in art.values()):
                raise ValueError('the art of "{}": {{picture: {{"file": file, "at": [x, y]}}}}'.format(name))
        fills = cuts.get("fills", {})
        if not isinstance(fills, dict) or not all(isinstance(v, dict) for v in fills.values()):
            raise ValueError(rule)
        for pic, entries in fills.items():
            for piece, e in entries.items():
                if not (isinstance(e, dict) and set(e) == {"fill", "at"} and isinstance(e["fill"], str) and e["fill"]
                        and isinstance(e["at"], list) and len(e["at"]) == 2 and all(_num(v) for v in e["at"])):
                    raise ValueError('the fill of "{}" on {}: "fill" (a file) and "at" ([x, y]) go together'.format(
                        piece, pic))
        skip = cuts.get("skip", [])
        if not (isinstance(skip, list) and all(isinstance(p, str) and p for p in skip)):
            raise ValueError(rule)
        old = self.skin.get("cuts")
        if isinstance(old, dict) and isinstance(old.get("bones"), dict) and "pieces" not in old:
            view = self._cuts_view() or {}
            order = [b for b in sk if b in view.get("bones", {})] + [b for b in view.get("bones", {}) if b not in sk]
            opened = dict((k, v) for k, v in view.items() if k != "bones")
            opened["pieces"] = [{"name": b, "bone": b} for b in order]
            if json.dumps(cuts, sort_keys=True) == json.dumps(opened, sort_keys=True):
                return skin if json.dumps(skin.get("cuts")) == json.dumps(old) else _put_after(
                    skin, "cuts", old, next(k for k in ("mesh", "maps", "dabs", "skin") if k in skin))
        first = next(iter(sk), None)
        kept = []
        for p in pieces:
            if "bone" in p and (p["bone"] not in sk or p["bone"] == first):
                continue
            out = {"name": p["name"]}
            for k in ("bone", "shape"):
                if k in p:
                    out[k] = p[k]
            if p.get("art"):
                out["art"] = dict((pic, {"file": e["file"], "at": [_clean(v) for v in e["at"]]})
                                  for pic, e in p["art"].items())
            kept.append(out)
        if not kept:
            if "cuts" in skin:
                skin = dict(skin)
                skin.pop("cuts")
            return skin
        names = [p["name"] for p in kept]
        value = {"pieces": kept}
        out_fills = {}
        for pic, entries in fills.items():
            k = dict((n, {"fill": e["fill"], "at": [_clean(v) for v in e["at"]]}) for n, e in entries.items() if n in names)
            if k:
                out_fills[pic] = k
        if out_fills:
            value["fills"] = out_fills
        if skip:
            value["skip"] = list(skip)
        if json.dumps(skin.get("cuts")) == json.dumps(value):
            return skin
        return _put_after(skin, "cuts", value, next(k for k in ("mesh", "maps", "dabs", "skin") if k in skin))

    def _scene_after(self):
        # (1.4.5 part 2) scene.json's layers placed in the stack: {layer index: piece} (its "after")
        layers = self.scene.get("layers") if isinstance(self.scene.get("layers"), list) else []
        return dict((str(i), l["after"]) for i, l in enumerate(layers)
                    if isinstance(l, dict) and isinstance(l.get("after"), str))

    def _scene_draws(self):
        # (1.4.5 part 2) the scene's layers as the Pieces list shows them: what each catches, what it draws, where it's
        # placed, and the game picture it draws when the scene names one file
        layers = self.scene.get("layers") if isinstance(self.scene.get("layers"), list) else []
        files = self.scene.get("files") if isinstance(self.scene.get("files"), str) else None
        out = []
        for i, l in enumerate(layers):
            f = l.get("for") if isinstance(l, dict) and isinstance(l.get("for"), dict) else {}
            d = l.get("draw") if isinstance(l, dict) and isinstance(l.get("draw"), dict) else {}
            key, value = next(iter(f.items()), (None, None))
            label = (value + "*") if isinstance(key, str) and key.endswith("_prefix") and isinstance(value, str) \
                else value if isinstance(value, str) else "layer {}".format(i)
            kind = next((k for k in ("skin", "ride", "rig", "frames") if k in d), "other")
            picture = files + value if key == "file" and files and isinstance(value, str) else None
            after = l.get("after") if isinstance(l, dict) and isinstance(l.get("after"), str) else None
            out.append({"index": i, "label": label, "kind": kind, "after": after, "picture": picture})
        return out

    def _dabs_view(self):
        # skin.json's dabs (1.3 C) as the model shows them: well-formed bones only, numbers as the scripts write them
        dabs = self.skin.get("dabs")
        if not isinstance(dabs, dict):
            return {}
        return {b: [[_clean(v) for v in d] for d in ds] for b, ds in dabs.items()
                if isinstance(ds, list) and all(isinstance(d, list) and len(d) == 4 and all(_num(v) for v in d)
                                                for d in ds)}

    def _maps_info(self):
        # (1.3 D) the bones maps.json maps (its 65x37 grid, skin order) and, when the kit would leave it (the rig then
        # draws by its dabs), why: a warning for the window, never the kit's error
        if getattr(self, "_maps_cache", None) is not None:
            return self._maps_cache
        out = ([], "")
        name = self.skin.get("maps")
        if isinstance(name, str) and name:
            path = os.path.join(self.folder, name)
            if not os.path.isfile(path):
                out = ([], "{} is not there: the painted bones are drawn by their dabs".format(name))
            else:
                from scrig_core import kitmath
                try:
                    data = _load(path)[0]
                except ValueError as e:
                    data, problem = None, "it is not valid JSON ({})".format(e)
                try:
                    rig = kitmath.Rig(self.sk, self.skin)
                except ValueError:
                    rig = None                      # the rig's own mistake: open's errors say it, not the maps
                if data is not None and rig is not None:
                    problem = rig.set_maps(data)
                elif data is not None:
                    problem = ""
                if problem:
                    out = ([], "{}: {}; the painted bones are drawn by their dabs".format(name, problem))
                elif rig is not None:
                    by = rig.maps.get("65x37", {})
                    out = ([b for b in self.skin.get("skin", {}) if b in by], "")
        self._maps_cache = out
        return out

    def _painted(self):
        # the bones with a painting (paint/<bone>.png; the window reads and writes them through the core)
        folder = os.path.join(self.folder, "paint")
        if not os.path.isdir(folder):
            return []
        return sorted(n[:-4] for n in os.listdir(folder)
                      if n.lower().endswith(".png") and n[:-4] in self.by and os.path.isfile(os.path.join(folder, n)))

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

        # parents first (the files' order where it already is); each bone's world matrix as the kit makes it. A bone
        # whose parent and pivot are the files' and whose parent's world matrix is the file's keeps its entry; any other
        # gets its offset in its parent's frame (the parent's inverse world matrix on its pivot), its rotation kept, so
        # every bone stays where the model puts it on the picture
        w, h = self.size
        order, placed, pending = [], set(), list(bones)
        while pending:
            for b in list(pending):
                if b.get("parent") is None or b["parent"] in placed:
                    order.append(b)
                    placed.add(b["name"])
                    pending.remove(b)
        worlds, same, out = {}, {}, []
        for b in order:
            n, p = b["name"], b.get("parent")
            o = self.by.get(n)
            base = worlds.get(p) if p is not None else None
            if (o is not None and o.get("parent") == p and (p is None or same.get(p)) and
                    _close(b["px"], self.pivots[n][0]) and _close(b["py"], self.pivots[n][1])):
                worlds[n], same[n] = self.worlds[n], True
                out.append(o)
                continue
            old = o or {"name": n}
            sx, sy = b["px"] - w / 2.0, h / 2.0 - b["py"]
            x, y = kitmath._scmk_rig_apply(kitmath._scmk_rig_inv(base), sx, sy) if base else (sx, sy)
            e = {"name": n}
            if p is not None:
                e["parent"] = p
            e["x"] = _clean(round(x, 9))
            e["y"] = _clean(round(y, 9))
            for k, v in old.items():                          # what else the bone had (its rotation, a colour)
                if k not in ("name", "parent", "x", "y"):
                    e[k] = v
            local = kitmath._scmk_rig_local(e["x"], e["y"], _n(e, "rotation"))
            worlds[n] = kitmath._scmk_rig_mul(base, local) if base else local
            same[n] = n in self.worlds and all(abs(a - c) <= 1e-9 for a, c in zip(worlds[n], self.worlds[n]))
            out.append(e)
        # a bone's moves are in its parent's frame: a frame turned another way (a bone with a rotation gone from above
        # it, or another parent) would turn them. Refused for a bone that moves, rather than changed without a word.
        moving = self._translated(model)
        for b in order:
            n, p = b["name"], b.get("parent")
            if n not in self.by or n not in moving:
                continue
            op = self.by[n].get("parent")
            was = _turn(self.worlds[op]) if op in self.worlds else 0.0
            now = _turn(worlds[p]) if p is not None else 0.0
            if abs((was - now + 180) % 360 - 180) > 1e-6:
                raise ValueError('"{}" moves in a turned frame: its parent\'s turn would change from {:g} to {:g} degrees, '
                                 'which would turn its moves; keep the bones above it as they are'.format(
                                     n, round(was, 6), round(now, 6)))
        sk = dict(self.sk)
        # every bone as the files have it: their list stays as it is (even one the kit refuses, a bone before its parent)
        unchanged = names == list(self.by) and all(e is self.by[e["name"]] for e in out)
        sk["bones"] = self.sk["bones"] if unchanged else out
        anims = self._build_animations(model, set(names))
        if anims is not self.sk.get("animations"):
            sk["animations"] = anims
        return sk, self._build_skin(model, set(names))

    def _translated(self, model):
        # the bones an animation moves (translate keys not all 0, or generators on x or y): the model's motion, else
        # the files'
        out = set()
        mot = model.get("motion") if isinstance(model, dict) else None
        if isinstance(mot, dict) and isinstance(mot.get("animations"), list):
            for a in mot["animations"]:
                if not isinstance(a, dict):
                    continue
                if a.get("made") == "generators":
                    for b, chans in (a.get("generators") or {}).items():
                        if isinstance(chans, dict) and (chans.get("x") or chans.get("y")):
                            out.add(b)
                else:
                    for b, tracks in (a.get("keys") or {}).items():
                        keys = tracks.get("translate") if isinstance(tracks, dict) else None
                        if any(isinstance(k, dict) and (k.get("x") or k.get("y")) for k in keys or []):
                            out.add(b)
            return out
        for a in (self.sk.get("animations") or {}).values():
            for b, kinds in ((a or {}).get("bones") or {}).items() if isinstance(a, dict) else []:
                keys = kinds.get("translate") if isinstance(kinds, dict) else None
                if any(isinstance(k, dict) and (k.get("x") or k.get("y")) for k in keys or []):
                    out.add(b)
        return out

    def _build_animations(self, model, names):
        # the model's motion as skeleton.json's animations: an animation the model didn't change keeps its dict; a
        # generator one whose recipe, length or keys a stroke changed is baked again; keys by hand are written as they
        # are, each number the file had kept as its text. The recipes made go to built_recipes (for motion.json).
        orig = self.sk.get("animations") if isinstance(self.sk.get("animations"), dict) else {}
        mot = model.get("motion")
        if mot is None:
            return self.sk.get("animations")
        anims = mot.get("animations") if isinstance(mot, dict) else None
        if not isinstance(anims, list):
            raise ValueError("the motion's animations are a list")
        if not anims:
            raise ValueError("a rig needs at least one animation")
        view = {a["name"]: a for a in self.motion["animations"]}
        out, recipes = {}, {}
        for a in anims:
            name = a.get("name") if isinstance(a, dict) else None
            if not isinstance(name, str) or not name:
                raise ValueError("an animation needs a name")
            if name in out:
                raise ValueError('two animations are called "{}"'.format(name))
            if name not in orig and not NAME.match(name):
                raise ValueError('"{}" can\'t be an animation\'s name: a to z, 0 to 9 and _, starting with a '
                                 'letter'.format(name))
            made = a.get("made")
            if made not in ("generators", "keys"):
                raise ValueError('animation "{}" is made with "generators" or "keys"'.format(name))
            moved = a.get("generators") if made == "generators" else a.get("keys")
            if not isinstance(moved, dict):
                raise ValueError('animation "{}": its {} are {{bone: ...}}'.format(name, made))
            for b in moved:
                if b not in names:
                    raise ValueError('animation "{}" moves bone "{}", which this rig doesn\'t have'.format(name, b))
            v = view.get(name)
            if made == "generators":
                length, per = a.get("length"), a.get("per_stroke")
                # unchanged: the file's keys kept, unless a trail follows a parent the model may have changed (1.3 C)
                if (v is not None and v["made"] == "generators" and name in orig and _same(length, v["length"]) and
                        per == v["per_stroke"] and _same(moved, v["generators"]) and not _has_trail(moved)):
                    recipes[name] = {"per_stroke": per, "bones": moved}
                    out[name] = orig[name]                   # as it was: kept, whatever its length reads
                    continue
                if not (_num(length) and 0.05 <= length <= 30):
                    raise ValueError('animation "{}": its length is 0.05 to 30 seconds'.format(name))
                if not (isinstance(per, int) and not isinstance(per, bool) and 2 <= per <= 120):
                    raise ValueError('animation "{}": keys a stroke is a whole number, 2 to 120'.format(name))
                for b, chans in moved.items():
                    if not isinstance(chans, dict):
                        raise ValueError("{}: its moves are {{\"x\": [...], \"y\": [...], \"turn\": [...]}}".format(b))
                recipes[name] = {"per_stroke": per, "bones": moved}
                baked = motion.bake_recipe(moved, length, per, parents=_parents(model))
                out[name] = orig[name] if name in orig and baked == orig[name] else baked
            elif v is not None and v["made"] == "keys" and name in orig and _same(moved, v["keys"]):
                out[name] = orig[name]                       # its keys as opened: the file's, untouched
            else:
                built = motion.from_picture(moved, orig.get(name))
                out[name] = orig[name] if name in orig and built == orig[name] else built
        for name in orig:
            if name not in out and name in self.anim_used:
                raise ValueError('animation "{}" can\'t go: scene.json names it'.format(name))
        self.built_recipes = recipes
        if list(out) == list(orig) and all(out[n] is orig[n] for n in out):
            return self.sk.get("animations")
        return out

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
        skin = self._build_dabs(model, names, sk, view, skin)
        skin = self._build_maps(model, view, skin)
        skin = self._build_cuts(model, sk, skin)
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

    def _build_maps(self, model, view, skin):
        # skin.json's "maps" (1.3 D): "maps.json" while the window maps some bone (it writes the file), after "dabs"
        mapped = model.get("mapped", view["mapped"])
        if not isinstance(mapped, list) or not all(isinstance(b, str) for b in mapped):
            raise ValueError("mapped is a list of bones")
        # (the mesh step) "mesh": "mesh.json" right after it: the window writes both (an older kit reads only the maps)
        if not mapped:
            if "maps" in skin or "mesh" in skin:
                skin = dict(skin)
                skin.pop("maps", None)
                skin.pop("mesh", None)
            return skin
        if skin.get("maps") != "maps.json":
            skin = _put_after(skin, "maps", "maps.json", "dabs" if "dabs" in skin else "skin")   # the file the Studio writes
        if skin.get("mesh") != "mesh.json" or list(skin).index("mesh") != list(skin).index("maps") + 1:
            skin = dict(skin)
            skin.pop("mesh", None)
            skin = _put_after(skin, "mesh", "mesh.json", "maps")
        return skin

    def _build_dabs(self, model, names, sk, view, skin):
        # the model's dabs (1.3 C) after "skin", the file's text kept when the model didn't change them; none: no key
        dabs = model.get("dabs", view["dabs"])
        _dabs_checked(dabs, names, sk)
        if _same(dabs, view["dabs"]):
            return skin
        kept = _kept(dabs, view["dabs"])
        dabs = {b: [[_clean(v) if float(v).is_integer() else v for v in d] for d in ds] for b, ds in kept.items() if ds}
        if not dabs:
            skin = dict(skin)
            skin.pop("dabs", None)
            return skin
        return _put_after(skin, "dabs", dabs, "skin")


def _has_trail(recipe):
    return any(isinstance(t, dict) and t.get("kind") == "trail"
               for chans in recipe.values() if isinstance(chans, dict)
               for terms in chans.values() if isinstance(terms, list) for t in terms)


def _placeholder_maps(names):
    # (1.3 D) maps standing in for the window's (which bones are mapped is all the preview's shaders need): zeros at
    # each grid the tiers draw maps on, as long as real ones, so nothing reading them can fail
    from scrig_core import kitmath
    out = {}
    for t in kitmath.SCMK_TIERS:
        row = kitmath.knobs(t)
        if row.get("paint_maps"):
            cols, rows = row["grid"]
            out["{}x{}".format(cols, rows)] = {b: bytes(cols * rows) for b in names}
    return out


def _parents(model):
    # the model's bones' parents, for a trail (1.3 C) to follow its parent's turn
    return {b["name"]: b.get("parent") for b in model.get("bones") or [] if isinstance(b, dict) and "name" in b}


def _dabs_checked(dabs, names, sk):
    if not isinstance(dabs, dict):
        raise ValueError("dabs are {bone: [[x, y, radius, strength], ...]}")
    for bone, ds in dabs.items():
        if bone not in names or bone not in sk:
            raise ValueError('dabs are for bone "{}", which has no reach circle in this rig'.format(bone))
        if not isinstance(ds, list) or not all(isinstance(d, list) and len(d) == 4 and all(_num(v) for v in d)
                                               for d in ds):
            raise ValueError('the dabs of "{}" are [x, y, radius, strength] as numbers'.format(bone))


def _same(a, b):
    # JSON values the same, numbers within 1e-6 (the window's JSON turns 2.0 into 2)
    if isinstance(a, dict) and isinstance(b, dict):
        return list(a) == list(b) and all(_same(a[k], b[k]) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(_same(x, y) for x, y in zip(a, b))
    if _num(a) and _num(b):
        return _close(a, b)
    return a == b


def _kept(new, old):
    # new JSON with each number old has in the same place, and the same within 1e-6, kept as old wrote it (the
    # window's JSON turns 10.0 into 10): a recipe changed and changed back writes the same text
    if isinstance(new, dict) and isinstance(old, dict):
        return {k: _kept(v, old.get(k)) for k, v in new.items()}
    if isinstance(new, list) and isinstance(old, list):
        return [_kept(v, old[i] if i < len(old) else None) for i, v in enumerate(new)]
    if _num(new) and _num(old) and _close(new, old):
        return old
    return new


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


KIT_FOR_DABS = (1, 3, 0)


def _kit_note(folder, skin):
    # a rig with dabs (1.3 C) in a mod whose mod.json needs a kit before 1.3.0 (or none): a line saying to raise it
    if not (isinstance(skin.get("dabs"), dict) and any(skin["dabs"].values())):
        return ""
    here = os.path.abspath(folder)
    for _ in range(4):
        here = os.path.dirname(here)
        path = os.path.join(here, "mod.json")
        if os.path.isfile(path):
            try:
                needs = (_load(path)[0].get("needs") or {})
            except (ValueError, AttributeError):
                return ""
            # the kit's need, by any of the kit's names for it ("SC Mod Kit": no case, spaces, _ or -)
            specs = [v for k, v in needs.items() if re.sub(r"[\s_\-]", "", str(k)).casefold() == "scmodkit"] \
                if isinstance(needs, dict) else []
            if any(_rules_out_before(spec, KIT_FOR_DABS) for spec in specs):
                return ""
            return "This rig's paint needs SC Mod Kit 1.3.0: raise the kit in mod.json's needs."
    return ""


def _vtuple(v):
    # as the kit's _scmk_vtuple: the digits, trailing zeros dropped (1.3 == 1.3.0)
    nums = [int(x) for x in re.findall(r"\d+", str(v))]
    while len(nums) > 1 and nums[-1] == 0:
        nums.pop()
    return tuple(nums)


def _rules_out_before(spec, want):
    # True if no kit before `want` meets the spec, read as the kit's _scmk_version_ok does (">=1.3,<2", "==1.4",
    # "1.3" for >=): one of its parts is a lower bound at or past `want`
    for part in str(spec or "").split(","):
        m = re.match(r"\s*(>=|<=|==|!=|>|<)?\s*(.+?)\s*$", part)
        if m and (m.group(1) or ">=") in (">=", "==", ">") and _vtuple(m.group(2)) \
                and _vtuple(m.group(2)) >= _vtuple(".".join(map(str, want))):
            return True
    return False


def _json_spans(text, i=0):
    """A JSON value's place in its text, for an edit that leaves the rest byte for byte: (start, end, kind, items),
    items an object's [(key, key start, value)] or an array's [value]; i the place to start reading."""
    ws = " \t\r\n"
    while text[i] in ws:
        i += 1
    start, c = i, text[i]
    if c == "{" or c == "[":
        items, i = [], i + 1
        while True:
            while text[i] in ws:
                i += 1
            if text[i] in "}]":
                return start, i + 1, "object" if c == "{" else "array", items
            if text[i] == ",":
                i += 1
                continue
            if c == "{":
                k0 = i
                key, i = json.decoder.scanstring(text, i + 1)
                while text[i] in ws + ":":
                    i += 1
                v = _json_spans(text, i)
                items.append((key, k0, v))
            else:
                v = _json_spans(text, i)
                items.append(v)
            i = v[1]
    if c == '"':
        return start, json.decoder.scanstring(text, i + 1)[1], "string", None
    m = re.compile(r"-?\d+(\.\d+)?([eE][-+]?\d+)?|true|false|null").match(text, i)
    if not m:
        raise ValueError("scene.json is not JSON")
    return start, m.end(), "plain", None


def _save_scene_after(r, after):
    """(1.4.5 part 2) scene.json's layers placed after a piece ("after"), as the model has them: only the layers that
    change are touched, the rest of the file (and its line endings) as it was. after: {layer index: piece}."""
    path = os.path.join(r.folder, "scene.json")
    layers = r.scene.get("layers") if isinstance(r.scene.get("layers"), list) else None
    if not isinstance(after, dict) or not all(isinstance(v, str) and NAME.match(v) for v in after.values()) or \
            not all(isinstance(k, str) and k.isdigit() and layers is not None and int(k) < len(layers) for k in after):
        raise ValueError('"sceneAfter" is {layer index: piece}, for the layers scene.json has')
    if layers is None:
        return                                     # no scene.json (or no layers): nothing to place
    want = dict((int(k), v) for k, v in after.items())
    have = dict((i, l.get("after")) for i, l in enumerate(layers) if isinstance(l, dict) and "after" in l)
    if want == have:
        return
    with open(path, "rb") as f:
        text = f.read().decode("utf-8")
    nl = "\r\n" if "\r\n" in text else "\n"
    root = _json_spans(text.lstrip("\ufeff"), 0)
    off = len(text) - len(text.lstrip("\ufeff"))
    arr = next(v for k, _, v in root[3] if k == "layers")
    edits = []                                     # (start, end, new text), applied from the end
    for i, obj in enumerate(arr[3]):
        if want.get(i) == have.get(i) or obj[2] != "object":
            continue
        members = obj[3]
        at = next((n for n, (k, _, _) in enumerate(members) if k == "after"), None)
        if at is not None and i in want:
            v = members[at][2]
            edits.append((v[0], v[1], json.dumps(want[i])))
        elif at is not None:
            # taken out with the comma before it (or after it, when it's the first)
            s0 = members[at - 1][2][1] if at > 0 else members[at][1]
            s1 = members[at][2][1] if at > 0 else (members[at + 1][1] if at + 1 < len(members) else members[at][2][1])
            edits.append((s0, s1, ""))
        else:
            last = members[-1][2][1]
            between = text[obj[0] + off + 1:members[0][1] + off]
            if "\n" in between:
                indent = between.split("\n")[-1]
                edits.append((last, last, ',' + nl + indent + '"after": ' + json.dumps(want[i])))
            else:
                edits.append((last, last, ', "after": ' + json.dumps(want[i])))
    for s0, s1, new in sorted(edits, reverse=True):
        text = text[:s0 + off] + new + text[s1 + off:]
    json.loads(text.lstrip("\ufeff"))             # still JSON
    with open(path, "wb") as f:
        f.write(text.encode("utf-8"))


def open_rig(folder):
    r = _Rig(folder)
    return {"model": r.model(), "picture": r.picture(), "errors": _check(r.sk, r.skin),
            "scene_files": r.scene.get("files") if isinstance(r.scene.get("files"), str) else None,
            # (1.4.5) the scene's layers as written: Cut it out lists the pictures they bend, Check the rig what they miss
            "scene": ({"files": r.scene.get("files") if isinstance(r.scene.get("files"), str) else None,
                       "images": r.scene.get("images") if isinstance(r.scene.get("images"), str) else None,
                       "layers": json.loads(json.dumps(r.scene["layers"])),
                       # (1.4.5 part 2) the layers as the Pieces list shows them
                       "draws": r._scene_draws()}
                      if isinstance(r.scene.get("layers"), list) else None),
            "kit_note": _kit_note(r.folder, r.skin)}


def check_rig(folder, model):
    r = _Rig(folder)
    sk, skin = r.build(model)
    return _check(sk, skin)


def save_rig(folder, model, picture=None):
    r = _Rig(folder)
    if picture is not None:
        _safe(picture)
        r.save_picture = picture                # the picture a cut names (stage 2): the one being saved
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
    after = model.get("sceneAfter") if isinstance(model, dict) else None
    if after is not None:
        _save_scene_after(r, after)
    rec = r.built_recipes
    if rec is not None and (rec or (r.motion_file is not None and not r.motion_aside)):
        data = _kept({"format": 1, "animations": rec}, r.motion_file)
        if not (isinstance(r.motion_file, dict) and _same(data, r.motion_file)):
            rigfile.write_json(os.path.join(r.folder, "motion.json"), data, r.motion_end)
    masks = model.get("masks") if isinstance(model, dict) else None
    recipes = masks.get("recipes") if isinstance(masks, dict) else None
    if isinstance(recipes, dict) and (recipes or (r.masks_file is not None and not r.masks_aside)):
        for name, rec in recipes.items():
            if not (isinstance(name, str) and MASK_NAME.match(name) and isinstance(rec, dict)):
                raise ValueError('"{}" can\'t be a mask\'s name: a to z, 0 to 9 and _, ending .png'.format(name))
        data = _kept({"format": 1, "masks": recipes}, r.masks_file)
        if not (isinstance(r.masks_file, dict) and _same(data, r.masks_file)):
            rigfile.write_json(os.path.join(r.folder, "masks.json"), data, r.masks_end)
    return {"errors": _check(sk, skin)}


PREVIEW_KNOBS = ("grid", "max_bones", "rate", "samples", "smooth_keys", "springs", "paint_maps")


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
    # each tier's skin shader by its layout (1.3 C): "n" without dabs, else "n:c0,c1,..." (each drawn bone's dabs);
    # (1.3 D) "|m i,j" after it for the drawn bones mapped there (the window's painted bones, the first 16)
    mapped_names = model.get("mapped") if isinstance(model.get("mapped"), list) else []
    rig.maps = _placeholder_maps(mapped_names)
    shaders, layouts, mapped = {}, {}, {}

    def layout_of(drawn_t, spread=False):
        # the mesh step: the window writes a mesh beside the maps, so every tier draws the painted bones from it
        idx = tuple(i for i, bn in enumerate(drawn_t) if bn[0] in mapped_names)[:kitmath.SCMK_RIG_MAP_BONES] \
            if mapped_names else ()
        layout = rig.dab_layout(drawn_t, idx)
        key = str(len(layout)) + (":" + ",".join(str(c) for c in layout) if any(layout) else "")
        if idx:
            key += "|m" + ",".join(str(i) for i in idx)
        if spread:
            key += "|w"
        if key not in shaders:
            variables, code = kitmath._scmk_rig_skin_shader(len(layout), layout, idx, spread)
            shaders[key] = {"variables": variables, "code": code}
        return key, [drawn_t[i][0] for i in idx]
    for t in kitmath.SCMK_TIERS:
        layouts[t], mapped[t] = layout_of(rig.drawn_skin(t))
    # (stage 2) a cut picture's base: the skin without the cut bones, its own shader at each tier
    cuts = skin.get("cuts") if isinstance(skin.get("cuts"), dict) else None
    cut = None
    spread = None
    if cuts and isinstance(cuts.get("pieces"), list):
        # (1.4.5 part 2) the pieces form: the base leaves out every bound piece's bone; a bound piece with art or a
        # shape reads its weights at its spread points (the "_w" shader, the whole skin)
        bound = set(p.get("bone") for p in cuts["pieces"] if isinstance(p, dict) and p.get("bone"))
        leave = [b[0] for b in rig.skin if b[0] in bound]
        spread = dict((t, layout_of(rig.drawn_skin(t), True)[0]) for t in kitmath.SCMK_TIERS)
    elif cuts and cuts.get("bones"):
        leave = [b for b in cuts["bones"]]
    else:
        leave = None
    if leave or (leave is not None and spread is not None):       # pieces without a bone: a base of the whole skin
        cut = {"leave_out": leave, "drawn": {}, "layouts": {}, "mapped": {}}
        for t in kitmath.SCMK_TIERS:
            base = tuple(b for b in rig.drawn_skin(t) if b[0] not in leave)
            cut["drawn"][t] = [b[0] for b in base]
            cut["layouts"][t], cut["mapped"][t] = layout_of(base)
    knobs = {t: {k: (list(v) if isinstance(v, tuple) else v) for k, v in kitmath.knobs(t).items() if k in PREVIEW_KNOBS}
             for t in kitmath.SCMK_TIERS}
    return {"errors": [], "skeleton": sk, "skin": skin,
            "anim": anim if isinstance(anim, str) and anim in rig.anims else rig.anim, "deep": rig.deep,
            "tiers": list(kitmath.SCMK_TIERS), "knobs": knobs, "drawn": drawn, "shaders": shaders,
            "layouts": layouts, "mapped": mapped, "cut": cut, "spread": spread}


def new_rig(folder, picture, size):
    _safe(picture)
    # [width, height], or (1.3) with the picture's visible box after it: [width, height, x0, y0, x1, y1]
    if not (isinstance(size, list) and len(size) in (2, 6) and all(_num(v) for v in size)
            and size[0] > 0 and size[1] > 0):
        raise ValueError("the picture's size is [width, height] in pixels")
    w, h = int(round(size[0])), int(round(size[1]))
    cx, cy, r = w // 2, h // 2, max(w, h)
    if len(size) == 6:
        x0, y0, x1, y1 = size[2:]
        if not (0 <= x0 < x1 <= w and 0 <= y0 < y1 <= h):
            raise ValueError("the picture's visible box is [x0, y0, x1, y1] inside the picture")
        # the body bone on the figure, its circle over it (not over the whole canvas, which held every part still)
        cx, cy, r = int(round((x0 + x1) / 2.0)), int(round((y0 + y1) / 2.0)), int(round(max(x1 - x0, y1 - y0) / 2.0))
    folder = os.path.abspath(folder)
    if os.path.exists(os.path.join(folder, "skeleton.json")):
        raise ValueError("{} has a rig already: open it".format(folder))
    os.makedirs(folder, exist_ok=True)
    sk = rigfile.skeleton([("root", None, (float(cx), float(cy)))], (w, h), json.loads(json.dumps(STILL)),
                          made_by="SC Mod Studio")
    sk["bones"][0]["x"], sk["bones"][0]["y"] = _clean(sk["bones"][0]["x"]), _clean(sk["bones"][0]["y"])
    rigfile.write_json(os.path.join(folder, "skeleton.json"), sk)
    rigfile.write_json(os.path.join(folder, "skin.json"), rigfile.skin((w, h), {"root": [cx, cy, r]}))
    rigfile.write_json(os.path.join(folder, "studio.json"), {"format": 1, "picture": picture})


STUDIO_FILES = ("studio.json", "motion.json", "masks.json")     # the Studio's own: never exported
CIRCLE = 80                                                     # an imported bone's reach circle (px)


def _bezier(sk):
    # a key with a bezier curve (Spine 4's [c1, c2, c3, c4] or 3.8's number), which the kit plays straight
    for a in (sk.get("animations") or {}).values():
        for kinds in ((a or {}).get("bones") or {}).values() if isinstance(a, dict) else []:
            for keys in (kinds or {}).values() if isinstance(kinds, dict) else []:
                for k in keys if isinstance(keys, list) else []:
                    if isinstance(k, dict) and not isinstance(k.get("curve"), (str, type(None))):
                        return True
    return False


def import_rig(source, folder, picture=None, size=None):
    """A new rig in folder: a rig folder's files copied as they are (byte for byte), or a Spine skeleton (.json) taken
    as it is, with a skin made for it (the picture's size, a reach circle over the whole picture for the first bone,
    CIRCLE px for the next 23). The picture's path goes in studio.json. Notes say what the kit leaves out."""
    folder = os.path.abspath(folder)
    if os.path.exists(os.path.join(folder, "skeleton.json")):
        raise ValueError("{} has a rig already: open it".format(folder))
    if os.path.isdir(folder) and os.listdir(folder):
        raise ValueError("{} has files: import into an empty folder".format(folder))     # none of theirs written over
    if picture is not None:
        _safe(picture)
    if os.path.isdir(source):
        for f in ("skeleton.json", "skin.json"):
            if not os.path.isfile(os.path.join(source, f)):
                raise ValueError("{} has no {}: it isn't a rig".format(source, f))
        os.makedirs(folder, exist_ok=True)
        for n in sorted(os.listdir(source)):
            if os.path.isfile(os.path.join(source, n)):
                shutil.copyfile(os.path.join(source, n), os.path.join(folder, n))
        # (1.3 D) the paintings too, so an exported rig comes back with its exact painting
        paint = os.path.join(source, "paint")
        if os.path.isdir(paint):
            for n in sorted(os.listdir(paint)):
                if n.lower().endswith(".png") and os.path.isfile(os.path.join(paint, n)):
                    os.makedirs(os.path.join(folder, "paint"), exist_ok=True)
                    shutil.copyfile(os.path.join(paint, n), os.path.join(folder, "paint", n))
        if picture is not None:
            rigfile.write_json(os.path.join(folder, "studio.json"), {"format": 1, "picture": picture})
        return {"notes": []}
    sk, _ = _load(source)
    bones = sk.get("bones")
    if not (isinstance(bones, list) and bones and all(isinstance(b, dict) and isinstance(b.get("name"), str)
                                                       for b in bones)):
        raise ValueError("{} isn't a skeleton: its bones are [{{\"name\": ...}}, ...]".format(os.path.basename(source)))
    if picture is None or not (isinstance(size, list) and len(size) == 2 and all(_num(v) and v > 0 for v in size)):
        raise ValueError("a Spine skeleton needs the picture it bends, and its size")
    w, h = int(round(size[0])), int(round(size[1]))
    by = {b["name"]: b for b in bones}
    worlds = _world_matrices(by)
    names = list(by)
    centres = {names[0]: [w // 2, h // 2, max(w, h)]}
    for n in names[1:kitmath.SCMK_RIG_MAX_BONES]:
        m = worlds[n]
        centres[n] = [int(round(m[4] + w / 2.0)), int(round(h / 2.0 - m[5])), CIRCLE]
    os.makedirs(folder, exist_ok=True)
    shutil.copyfile(source, os.path.join(folder, "skeleton.json"))
    rigfile.write_json(os.path.join(folder, "skin.json"), rigfile.skin((w, h), centres))
    rigfile.write_json(os.path.join(folder, "studio.json"), {"format": 1, "picture": picture})
    notes = []
    left = names[kitmath.SCMK_RIG_MAX_BONES:]
    if left:
        notes.append("{} bones have no reach circle (the kit takes {}): {}".format(
            len(left), kitmath.SCMK_RIG_MAX_BONES, ", ".join(left)))
    odd = [b["name"] for b in bones if any(_n(b, k, 1) != 1 for k in ("scaleX", "scaleY")) or
           any(_n(b, k) != 0 for k in ("shearX", "shearY"))]
    if odd:
        notes.append("the kit leaves out scale and shear ({}): the rig can be looked at, not changed".format(", ".join(odd)))
    if sk.get("slots") or sk.get("skins"):
        notes.append("slots and skins (Spine's attachments) are left out: the rig bends the picture you chose")
    if _bezier(sk):
        notes.append("bezier curves play straight in the kit")
    notes.append("the first bone is placed against the picture's centre, as the kit does: move it to fit")
    return {"notes": notes}


def _named_files(scene):
    # the files scene.json names in the rig folder (a path without a folder): its pictures, and their frames
    out = []
    for p in (scene.get("pictures") or {}).values() if isinstance(scene.get("pictures"), dict) else []:
        if not isinstance(p, dict):
            continue
        f = p.get("file")
        if isinstance(f, str) and "/" not in f and "\\" not in f:
            out.append(f)
        fr, count = p.get("frames"), p.get("count")
        if isinstance(fr, str) and "/" not in fr and "\\" not in fr and isinstance(count, int):
            out.extend(fr.format(i) for i in range(count))
    return out


def export_rig(folder, to):
    """The kit's files of a rig into an empty (or new) folder, byte for byte: skeleton.json, skin.json, scene.json and
    the files scene.json names in the rig folder; nothing of the Studio's own. Refused while the kit has mistakes or a
    named file is missing."""
    r = _Rig(folder)
    errors = _check(r.sk, r.skin)
    if errors:
        raise ValueError("The kit says {}: fix it before exporting".format(errors[0]))
    to = os.path.abspath(to)
    if os.path.isdir(to) and os.listdir(to):
        raise ValueError("{} has files: export into an empty folder".format(to))
    names = ["skeleton.json", "skin.json"]
    if os.path.isfile(os.path.join(r.folder, "scene.json")):
        names.append("scene.json")
    for f in _named_files(r.scene):
        if f in STUDIO_FILES or f in names:
            continue
        if not os.path.isfile(os.path.join(r.folder, f)):
            raise ValueError("{} is named in scene.json but isn't in the rig folder".format(f))
        names.append(f)
    # (1.3 D) the paintings and their maps: a rig exported and imported keeps its exact painting
    for f in ("maps.json", "mesh.json"):                 # (the mesh step) its mesh too
        if os.path.isfile(os.path.join(r.folder, f)) and f not in names:
            names.append(f)
    paint = os.path.join(r.folder, "paint")
    if os.path.isdir(paint):
        names += ["paint/" + f for f in sorted(os.listdir(paint))
                  if f.lower().endswith(".png") and os.path.isfile(os.path.join(paint, f))]
    os.makedirs(to, exist_ok=True)
    for n in names:
        os.makedirs(os.path.dirname(os.path.join(to, n)), exist_ok=True)
        shutil.copyfile(os.path.join(r.folder, n), os.path.join(to, n))
    return {"written": sorted(names)}
