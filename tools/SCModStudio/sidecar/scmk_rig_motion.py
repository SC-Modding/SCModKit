"""SC Mod Studio's motion recipes: a bone's move as data (terms the Studio's generator panel edits), baked into a
skeleton's keys by scrig_core.gen, the code SC Motion's rig scripts use; and an animation's keys in the picture's terms
(x and y in pixels, y down; turn in degrees, clockwise) and back.

A channel (x, y or turn) is a list of terms, summed:
    {"kind": "push", "amount", "lag"}                                  eased in and out, the most at the deepest moment
    {"kind": "wobble", "amount", "lag", "shift", "k", "c", "gain"}     a damped spring's swing round the push it follows
    {"kind": "points", "points": [[t, value], ...]}                    by hand, straight between, round the loop
    {"kind": "trail", "k", "c", "gain"}      (turn only, 1.3 C) the bone's parent's whole turn followed on a spring:
                                             the bone turns by gain * (spring(P) - P), so it comes late and swings past
lag and shift are parts of a stroke; k is the spring's stiffness, c its damping; gain scales the swing.

    bake_recipe({"chest": {"x": [push...], "turn": [...]}}, stroke=0.8, per_stroke=16) -> {"bones": {...}}

Every term loops by itself (a push eases back, points wrap round, a wobble is one steady stroke of its spring), so a
recipe always bakes as a loop. Wrong terms raise ValueError naming the bone and channel."""
import os
import sys

_SCRIG = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "SCRig"))
if os.path.isdir(_SCRIG) and _SCRIG not in sys.path:
    sys.path.insert(0, _SCRIG)
from scrig_core import gen  # noqa: E402

CHANNELS = ("x", "y", "turn")
FIELDS = {"push": ("amount", "lag"), "wobble": ("amount", "lag", "shift", "k", "c", "gain"),
          "pose": ("up", "down", "lag"), "trail": ("k", "c", "gain")}
NAMES = {"amount": "amount", "lag": "lag", "shift": "shift", "k": "stiffness (k)", "c": "damping (c)", "gain": "gain",
         "up": "up", "down": "down"}


def _num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and v == v and v not in (float("inf"), float("-inf"))


def check_terms(terms, where, stroke=None):
    """ValueError naming `where` ("chest x") for terms the bake can't take; with the stroke (seconds), a wobble whose
    spring can't settle at it too (gen.spring steps 240 times a stroke: too stiff or too damped for the step, it
    swings without end)."""
    if not isinstance(terms, list):
        raise ValueError("{}: its moves are a list".format(where))
    for t in terms:
        kind = t.get("kind") if isinstance(t, dict) else None
        if kind == "points":
            pts = t.get("points")
            if not (isinstance(pts, list) and len(pts) >= 2 and
                    all(isinstance(p, list) and len(p) == 2 and all(_num(x) for x in p) and 0 <= p[0] <= 1
                        for p in pts)):
                raise ValueError("{}: points need two or more [t, value], t from 0 to 1".format(where))
            continue
        if kind not in FIELDS:
            raise ValueError('{}: "{}" isn\'t a kind of move (push, wobble, pose, trail or points)'.format(where, kind))
        for f in FIELDS[kind]:
            if not _num(t.get(f)):
                raise ValueError("{}: a {}'s {} is not a number".format(where, kind, NAMES[f]))
        for f in ("lag", "shift"):
            if f in FIELDS[kind] and not -1 <= t[f] <= 1:
                raise ValueError("{}: a {} is a part of a stroke, -1 to 1".format(where, f))
        if kind in ("wobble", "trail"):
            if t["k"] <= 0:
                raise ValueError("{}: a {}'s stiffness (k) is above 0".format(where, kind))
            if t["c"] < 0:
                raise ValueError("{}: a {}'s damping (c) is 0 or more".format(where, kind))
            if stroke is not None and not settles(t["k"], t["c"], stroke):
                raise ValueError("{}: this {}'s spring can't settle at a {:.2f} s stroke (stiffness {:g}, damping "
                                 "{:g}): make them smaller, or the stroke shorter".format(where, kind, stroke, t["k"],
                                                                                         t["c"]))


def settles(k, c, stroke, n=240):
    # gen.spring's step (semi-implicit Euler, n a stroke) is stable for these: the swing dies down instead of growing
    dt = stroke / float(n)
    return c * dt < 2 and k * dt * dt < 4 - 2 * c * dt


def _term(t, stroke, parent=None):
    if t["kind"] == "trail":                         # parent: the parent's whole turn channel (bake_recipe gives it)
        return gen.scale(gen.sub(gen.spring(parent, t["k"], t["c"], stroke), parent), t["gain"])
    if t["kind"] == "push":
        return gen.push(t["amount"], t["lag"])
    if t["kind"] == "points":
        return gen.manual([(p[0], p[1]) for p in t["points"]])
    if t["kind"] == "pose":
        return gen.pose(t["up"], t["down"], t["lag"])
    follow = gen.push(t["amount"], t["lag"])
    led = gen.shift(follow, t["shift"]) if t["shift"] else follow
    return gen.scale(gen.sub(gen.spring(led, t["k"], t["c"], stroke), follow), t["gain"])


def channel(terms, stroke, parent=None):
    """A channel's terms as one function of the phase: nothing moves (gen.zero), the one term itself, or their sum in
    order, as SC Motion's scripts write them (so a recipe of theirs bakes their keys byte for byte)."""
    fns = [_term(t, stroke, parent) for t in terms]
    if not fns:
        return gen.zero
    return fns[0] if len(fns) == 1 else gen.add(*fns)


def _trails(terms):
    return any(isinstance(t, dict) and t.get("kind") == "trail" for t in terms)


def bake_recipe(recipe, stroke, per_stroke, parents=None):
    """{bone: {"x": [terms], "y": [...], "turn": [...]}} -> a skeleton animation {"bones": ...}, per_stroke + 1 keys a
    track (gen.bake). parents ({bone: parent or None}): needed by a trail, which follows its parent's turn."""
    for bone, chans in recipe.items():
        for ch in chans:
            if ch not in CHANNELS:
                raise ValueError('{}: "{}" isn\'t a channel (x, y or turn)'.format(bone, ch))
        for ch in CHANNELS:
            check_terms(chans.get(ch, []), "{} {}".format(bone, ch), stroke)
            if ch != "turn" and _trails(chans.get(ch, [])):
                raise ValueError("{} {}: a trail only turns: put it on turn".format(bone, ch))
    turns = {}

    def turn_of(bone):
        # a bone's whole turn channel, its parent's worked out first when it trails it
        if bone not in turns:
            terms = (recipe.get(bone) or {}).get("turn", [])
            parent = None
            if _trails(terms):
                if parents is None or bone not in parents:
                    raise ValueError("{}: a trail needs the rig's bones".format(bone))
                p = parents[bone]
                if p is None:
                    raise ValueError("{} holds the rest: it has no parent to trail.".format(bone))
                if not (recipe.get(p) or {}).get("turn"):
                    raise ValueError("{} doesn't turn here, so {} has nothing to trail.".format(p, bone))
                parent = turn_of(p)
            turns[bone] = channel(terms, stroke, parent)
        return turns[bone]
    motions = {}
    for bone, chans in recipe.items():
        motions[bone] = (channel(chans.get("x", []), stroke), channel(chans.get("y", []), stroke), turn_of(bone))
    baked = gen.bake(motions, stroke, keys=per_stroke)
    for bone, kinds in baked["bones"].items():
        for keys in kinds.values():
            for k in keys:
                for f in ("x", "y", "value"):
                    if f in k and not (_num(k[f]) and abs(k[f]) <= 1e5):
                        raise ValueError("{}: its moves reach {:g}: too far for a picture".format(bone, k[f]))
    return baked


# ---- keys: the file's (Spine: y up, degrees counter-clockwise) and the picture's ------------------------------------
def _keys(track):
    # a track's keys the Studio can show (a key that isn't an object is the kit's to refuse, not the Studio's)
    return [k for k in track if isinstance(k, dict)] if isinstance(track, list) else []


def _value(k):
    v = k.get("value")
    return k.get("angle", 0) if v is None else v


def to_picture(anim):
    """An animation's keys as the keys table shows them: {bone: {"translate": [{time, x, y, stepped}], "rotate":
    [{time, turn, stepped}]}}, y down and turns clockwise."""
    out = {}
    bones = (anim or {}).get("bones") if isinstance(anim, dict) else None
    for bone, kinds in (bones if isinstance(bones, dict) else {}).items():
        tracks = {}
        if not isinstance(kinds, dict):
            out[bone] = tracks
            continue
        for k in _keys(kinds.get("translate")):
            tracks.setdefault("translate", []).append({"time": k.get("time", 0), "x": k.get("x", 0),
                                                       "y": -k.get("y", 0), "stepped": k.get("curve") == "stepped"})
        for k in _keys(kinds.get("rotate")):
            tracks.setdefault("rotate", []).append({"time": k.get("time", 0), "turn": -_value(k),
                                                    "stepped": k.get("curve") == "stepped"})
        out[bone] = tracks
    return out


def _close(a, b):
    return _num(a) and _num(b) and abs(float(a) - float(b)) <= 1e-6


def _field(new, old):
    # a number as the file had it when it's the same (-0.0, 2.0 kept), else the new one, a float where the file's was
    if _close(new, old):
        return old
    return float(new) if old is None or isinstance(old, float) else new


def _key(k, old, kind):
    old = old or {}
    out = {}

    def put(f, v):
        # a number the key left out (Spine's 0) stays left out while it's still 0
        if f in old or not _close(v, 0):
            out[f] = _field(v, old.get(f))
    put("time", k["time"])
    if kind == "translate":
        put("x", k["x"])
        put("y", -k["y"])
    else:
        name = "angle" if "angle" in old and "value" not in old else "value"
        put(name, -k["turn"])
    if k.get("stepped"):
        out["curve"] = "stepped"
    elif old.get("curve") not in (None, "stepped"):
        out["curve"] = old["curve"]                  # a curve the Studio doesn't draw (bezier) stays as it was
    for f, v in old.items():                     # what else the key had
        if f not in out and f != "curve":
            out[f] = v
    return out


def from_picture(keys, original):
    """The keys table's keys back into an animation dict. A key whose numbers are the file's keeps its dict; a changed
    number keeps the others' text; a bone's other tracks (scale, shear) stay as they were."""
    obones = ((original or {}).get("bones") or {})
    bones = {}
    for bone, tracks in keys.items():
        okinds = obones.get(bone) or {}
        kinds = {}
        for kind in ("translate", "rotate"):
            rows = tracks.get(kind) or []
            if not rows:
                continue
            oldk = okinds.get(kind) or []
            out = []
            for i, k in enumerate(rows):
                for f in ("time",) + (("x", "y") if kind == "translate" else ("turn",)):
                    if not _num(k.get(f)):
                        raise ValueError("{}: a key's {} is not a number".format(bone, f))
                o = oldk[i] if i < len(oldk) and isinstance(oldk[i], dict) else None
                made = _key(k, o, kind)
                out.append(o if o is not None and made == o else made)
            kinds[kind] = oldk if len(oldk) == len(out) and all(a is b for a, b in zip(oldk, out)) else out
        for kind, v in okinds.items():
            if kind not in ("translate", "rotate"):
                kinds[kind] = v
        bones[bone] = okinds if kinds == okinds else kinds
    anim = dict(original or {})
    anim["bones"] = obones if bones == obones else bones
    return anim


def duration(anim):
    """An animation's length as the kit reads it: its last key's time."""
    end = 0.0
    bones = (anim or {}).get("bones") if isinstance(anim, dict) else None
    for kinds in (bones if isinstance(bones, dict) else {}).values():
        for kind in ("translate", "rotate"):
            for k in _keys(kinds.get(kind) if isinstance(kinds, dict) else None):
                if _num(k.get("time", 0)):
                    end = max(end, k.get("time", 0))
    return end
