"""Real rigs as SC Mod Studio's Rigs page sees them (scmk_rig_project.open_rig's model), for the window's checks
(ui/src/lib/rigcheck.ts) to be tested on: every rig SC Motion ships (they look right in the game, so they must raise
no warning), a newcomer's first rig before and after it was fixed (tests/data/testing_rig_before, _after) and, since
1.3.1, the 1.3 video's rig with its sleeve, whose arms pull faintly on her head (tests/data/testing_rig_sleeve).

    python -I tools/SCModStudio/sidecar/rig_models_fixture.py      writes ui/src/lib/fixtures/rig_models.json

Each animation's keys are cut to those whose move or turn isn't 0: enough to tell which bones move, and small.
tests/test_sidecar.py fails when the file isn't what the rigs give now: run this again after they change.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SCMOTION = os.path.normpath(os.path.join(HERE, "..", "..", "..", "..", "SCMotion", "rigs"))
DATA = os.path.join(HERE, "tests", "data")
OUT = os.path.normpath(os.path.join(HERE, "..", "ui", "src", "lib", "fixtures", "rig_models.json"))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import scmk_rig_project  # noqa: E402


def _model(folder):
    m = scmk_rig_project.open_rig(folder)["model"]
    for a in (m.get("motion") or {}).get("animations", []):
        keys = {}
        for bone, tr in (a.get("keys") or {}).items():
            cut = {}
            moved = [k for k in tr.get("translate", []) if k.get("x") or k.get("y")]
            turned = [k for k in tr.get("rotate", []) if k.get("turn")]
            if moved:
                cut["translate"] = moved
            if turned:
                cut["rotate"] = turned
            if cut:
                keys[bone] = cut
        a["keys"] = keys
    return m


def build():
    shipped = {}
    for top, dirs, files in os.walk(SCMOTION):
        dirs.sort()
        if "skin.json" in files and "skeleton.json" in files:
            shipped[os.path.relpath(top, SCMOTION).replace("\\", "/")] = _model(top)
    return {"shipped": shipped,
            "testing_before": _model(os.path.join(DATA, "testing_rig_before")),
            "testing_after": _model(os.path.join(DATA, "testing_rig_after")),
            "testing_sleeve": _model(os.path.join(DATA, "testing_rig_sleeve"))}


def main():
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(build(), indent=1) + "\n")
    print("wrote", OUT)


if __name__ == "__main__":
    main()
