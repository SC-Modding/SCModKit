"""The numbers the kit's own rig maths gives (scrig_core.kitmath, generated from the kit), for the window's TypeScript
port (ui/src/lib/kitrig.ts) to be tested against.

    python -I tools/SCModStudio/sidecar/kitrig_fixture.py       writes ui/src/lib/fixtures/kitrig.json

The rig is made up here (no scene's data): five bones, one with a setup rotation, straight, stepped and smooth keys,
Spine 3's "angle", strengths, a floor, pinned edges, a detail bone and a spring. tests/test_sidecar.py fails when the
file is not what the kit gives now: run this again after the kit's rig changes (and gen_kitmath.py first).
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIG = os.path.normpath(os.path.join(HERE, "..", "..", "SCRig"))
OUT = os.path.normpath(os.path.join(HERE, "..", "ui", "src", "lib", "fixtures", "kitrig.json"))
if SCRIG not in sys.path:
    sys.path.insert(0, SCRIG)
from scrig_core import kitmath  # noqa: E402

SKELETON = {
    "bones": [
        {"name": "root"},
        {"name": "hip", "parent": "root", "x": 100, "y": -50},
        {"name": "chest", "parent": "hip", "x": 0, "y": 150, "rotation": 10},
        {"name": "head", "parent": "chest", "x": 0, "y": 100},
        {"name": "tail", "parent": "hip", "x": -120, "y": -40},
    ],
    "animations": {
        "thrust": {"bones": {
            "root": {"translate": [{"time": 0, "x": 0, "y": 0}, {"time": 0.4, "x": 30, "y": -10},
                                   {"time": 0.8, "x": 0, "y": 0}]},
            "chest": {"rotate": [{"time": 0, "value": 0, "curve": "stepped"}, {"time": 0.3, "value": 8},
                                 {"time": 0.8, "value": 0}]},
            "head": {"translate": [{"time": 0, "x": 0, "y": 0}, {"time": 0.2, "x": 5, "y": 12},
                                   {"time": 0.5, "x": -6, "y": 4}, {"time": 0.8, "x": 0, "y": 0}]},
            "tail": {"translate": [{"time": 0, "x": 0, "y": 0}, {"time": 0.4, "x": -8, "y": 0},
                                   {"time": 0.8, "x": 0, "y": 0}]},
        }},
        "idle": {"bones": {
            "head": {"rotate": [{"time": 0, "angle": 0}, {"time": 1.0, "value": -12}, {"time": 2.0, "value": 0}]},
        }},
    },
}

SKIN = {
    "size": [800, 600],
    "skin": {"root": [400, 300, 500], "hip": [500, 350, 120, 2], "chest": [400, 200, 150], "head": [400, 100, 80, 40],
             "tail": [280, 390, 60]},
    "root_floor": 0.03,
    "pin": {"right": 40, "bottom": 30},
    "detail": ["tail"],
    "springs": {"tail": {"follow": "hip", "k": 300, "c": 12, "scale": [1, 0.3], "lag": 0.05}},
    "dabs": {"chest": [[420, 180, 60, 20], [380, 230, 40, 6]], "tail": [[270, 400, 30, 5]]},   # 1.3 C
    "maps": "maps.json",                                                                            # 1.3 D
}


def _maps():
    # (1.3 D) the chest's painting at the High grid: a slanted ramp, so the bilinear sampling between points shows
    import base64
    cols, rows = 65, 37
    values = bytes(min(255, (i * 5 + j * 3) % 300) for j in range(rows) for i in range(cols))
    return {"format": 1, "size": [800, 600], "grids": {"65x37": {"chest": base64.b64encode(values).decode("ascii")}}}


MAPS = _maps()


def _mesh():
    # (the mesh step) the chest's painting on a mesh at every tier: the picture's corners, its middle and two points on
    # the chest, fanned into triangles; values that vary, so the triangle reading shows
    import base64
    import struct
    pts = [(0, 0), (800, 0), (800, 600), (0, 600), (400, 300), (400, 180), (520, 300)]
    tris = [(5, 0, 1), (5, 1, 4), (4, 1, 6), (6, 1, 2), (4, 6, 2), (4, 2, 3), (4, 3, 0), (5, 4, 0)]
    vals = bytes([0, 20, 40, 0, 255, 200, 90])
    one = {"points": base64.b64encode(struct.pack("<{}H".format(2 * len(pts)), *[c * 8 for p in pts for c in p])).decode(),
           "triangles": base64.b64encode(struct.pack("<{}H".format(3 * len(tris)), *[i for t in tris for i in t])).decode(),
           "index": 16, "bones": ["chest"], "values": {"chest": base64.b64encode(vals).decode()}}
    return {"format": 1, "size": [800, 600], "tiers": {t: dict(one) for t in ("light", "medium", "high", "ultra", "extreme")}}


MESH = _mesh()

TIMES = [0, 0.1, 0.27, 0.55, 0.8, 1.3]
POINTS = [[400, 300], [10, 10], [790, 590], [500, 350], [280, 390], [420, 180], [380, 230], [270, 400], [433.3, 211.7]]


def _pose(p):
    return {bone: list(m) for bone, m in p.items()}


def fixture():
    rig = kitmath.Rig(json.loads(json.dumps(SKELETON)), json.loads(json.dumps(SKIN)))
    assert rig.set_maps(MAPS) == ""
    cases = []
    for anim in ("thrust", "idle"):
        for t in TIMES:
            for amount in (1, 0.5):
                for samples in (240, None):
                    for smooth in (False, True):
                        p = rig.pose(t, anim, amount, samples=samples, smooth=smooth, springs=False)
                        cases.append({"anim": anim, "t": t, "amount": amount, "samples": samples, "smooth": smooth,
                                      "pose": _pose(p)})
    at = []
    pose = rig.pose(0.27, "thrust", 1.0, samples=None, smooth=False, springs=False)
    for tier in ("light", "high"):
        kitmath.set_tier(tier)
        try:
            at.append({"tier": tier, "anim": "thrust", "t": 0.27, "points": POINTS,
                       "out": [list(rig.at(pose, x, y)) for x, y in POINTS]})
        finally:
            kitmath.set_tier("high")
    meshed = kitmath.Rig(json.loads(json.dumps(SKELETON)), json.loads(json.dumps(SKIN)))
    assert meshed.set_mesh(MESH) == ""
    mesh_at = []
    for tier in ("light", "high"):
        kitmath.set_tier(tier)
        try:
            mesh_at.append({"tier": tier, "anim": "thrust", "t": 0.27, "points": POINTS,
                            "out": [list(meshed.at(pose, x, y)) for x, y in POINTS]})
        finally:
            kitmath.set_tier("high")
    sprung = kitmath.frame_clock(kitmath.Rig(json.loads(json.dumps(SKELETON)), json.loads(json.dumps(SKIN))), 60)
    times = [i / 60.0 for i in range(40)] + [0.1] + [0.1 + i / 60.0 for i in range(1, 6)]
    springs = [{"t": t, "pose": _pose(sprung.pose(t, "thrust", 1.0, samples=None, smooth=True, springs=True))}
               for t in times]
    variables, code = kitmath._scmk_rig_skin_shader(3)
    wv, wc = kitmath._scmk_rig_skin_shader(3, None, (1,), True)      # (1.4.5 part 2) the spread variant, one bone mapped
    layouts = {t: list(rig.dab_layout(rig.drawn_skin(t))) for t in ("light", "high")}
    dv, dc = kitmath._scmk_rig_skin_shader(len(layouts["high"]), layouts["high"])
    return {"skeleton": SKELETON, "skin": SKIN, "deep": rig.deep,
            "drawn": {t: [b[0] for b in rig.drawn_skin(t)] for t in ("light", "high")},
            "cases": cases, "at": at, "springs": springs, "shader3": {"variables": variables, "code": code},
            "shader3_w": {"variables": wv, "code": wc},
            "layouts": layouts, "shader_dabs": {"variables": dv, "code": dc}, "maps": MAPS,
            "mesh": MESH, "mesh_at": mesh_at}


def main():
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(fixture(), indent=1) + "\n")
    print("wrote", OUT)


if __name__ == "__main__":
    main()
