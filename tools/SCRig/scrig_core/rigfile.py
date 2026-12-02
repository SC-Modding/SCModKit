"""The rig's files: skeleton.json, skin.json and scene.json, made, read back and written the same way every time.

    from scrig_core import rigfile
    sk = rigfile.skeleton([("root", None, (960, 540)), ("arm", "root", (1200, 500))], (1920, 1080), anims)
    rigfile.write_json("rigs/myscene/skeleton.json", sk)
    sk = rigfile.read_skeleton("rigs/myscene/skeleton.json")       # its shape checked: a ValueError says what's wrong
    rig = rigfile.check(sk, rigfile.read_skin("rigs/myscene/skin.json"))   # all of the kit's own checks

Pivots and centres are in the picture's pixels (y down, as a picture editor shows them); the skeleton is
Spine-style (y up, each bone where it is against its parent, the first against the picture's centre). Plain Python."""
import io
import json
import os


def skeleton(bones, size, animations, made_by=None):
    # bones: [(name, parent or None, (px, py))], parents first; animations: {name: {"bones": {...}}} (gen.bake)
    w, h = size
    pivots, out = {}, []
    for name, parent, (px, py) in bones:
        if parent is None:
            out.append({"name": name, "x": px - w / 2.0, "y": -(py - h / 2.0)})
        else:
            if parent not in pivots:
                raise ValueError('bone "{}": its parent "{}" comes later or not at all'.format(name, parent))
            ppx, ppy = pivots[parent]
            out.append({"name": name, "parent": parent, "x": px - ppx, "y": -(py - ppy)})
        pivots[name] = (px, py)
    head = {"spine": "4.1.00", "width": w, "height": h}
    if made_by:
        head["made_by"] = made_by
    return {"skeleton": head, "bones": out, "animations": animations}


def skin(size, centres, **extra):
    # centres: {bone: [x, y, radius] or [x, y, radius, strength]}; extra: the skin's other keys, in their order
    # (root_floor, pin, lips and other points, deep, detail, springs)
    out = {"size": list(size), "skin": centres}
    out.update(extra)
    return out


def text(data, end="\n"):
    # numbers that aren't numbers (NaN, infinity: a spring with no damping) are an error, not written
    return json.dumps(data, indent=1, allow_nan=False) + end


def write_json(path, data, end="\n"):
    # indent 1, LF line ends, UTF-8: the same bytes for the same data every time. end: what follows the last brace
    # (SC Motion's skeleton.json and skin.json have always ended without a newline). The text is made first and
    # written to a new file that then takes the old one's place: an error leaves the old file as it was.
    body = text(data, end)
    tmp = path + ".writing"
    try:
        with io.open(tmp, "w", encoding="utf-8", newline="\n") as f:
            f.write(body)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def check(skeleton, skin):
    # the kit's own checks (kitmath.Rig, the same code the game runs): the rig, or a ValueError with the kit's message
    from . import kitmath
    return kitmath.Rig(skeleton, skin)


def _read(path, kind):
    try:
        with io.open(path, encoding="utf-8-sig") as f:
            data = json.load(f)
    except ValueError as e:
        raise ValueError("{}: not valid JSON ({})".format(path, e))
    if not isinstance(data, dict):
        raise ValueError("{}: a {} file is a JSON object".format(path, kind))
    return data


def _num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def read_skeleton(path):
    data = _read(path, "skeleton")
    bones = data.get("bones")
    if not isinstance(bones, list) or not bones:
        raise ValueError("{}: no bones".format(path))
    seen = set()
    for i, b in enumerate(bones):
        name = b.get("name") if isinstance(b, dict) else None
        if not isinstance(name, str) or not name:
            raise ValueError("{}: bone {} has no name".format(path, i))
        parent = b.get("parent")
        if parent is not None and parent not in seen:
            raise ValueError('{}: bone "{}": its parent "{}" comes later or not at all'.format(path, name, parent))
        seen.add(name)
    if not isinstance(data.get("animations", {}), dict):
        raise ValueError("{}: animations is an object".format(path))
    return data


def read_skin(path):
    data = _read(path, "skin")
    size = data.get("size")
    if not (isinstance(size, list) and len(size) == 2 and all(_num(v) for v in size)):
        raise ValueError("{}: no size [w, h]".format(path))
    sk = data.get("skin")
    if not isinstance(sk, dict) or not sk:
        raise ValueError("{}: no skin".format(path))
    for bone, v in sk.items():
        if not (isinstance(v, list) and len(v) in (3, 4) and all(_num(x) for x in v)):
            raise ValueError('{}: skin bone "{}" is [x, y, radius] or [x, y, radius, strength]'.format(path, bone))
    return data


def read_scene(path):
    # the kit's rig_scene checks it all when the game loads it; here, what a script needs to trust it
    data = _read(path, "scene")
    if data.get("format") != 1:
        raise ValueError('{}: "format" is {!r}, this reads 1'.format(path, data.get("format")))
    if not isinstance(data.get("layers"), list):
        raise ValueError('{}: "layers" is a list'.format(path))
    return data
