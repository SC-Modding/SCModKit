"""The Studio's rig project (scmk_rig_project.py): a rig's files as an editing model and back, changing only what the
model changed. Uses copies of SC Motion's six rigs (skipped without C:\\games\\modding\\mods\\SCMotion).

    python -I -m unittest discover -s tools/SCModStudio/sidecar/tests
"""
import copy
import json
import os
import shutil
import sys
import tempfile
import unittest

SIDECAR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, SIDECAR)
SCMOTION_RIGS = os.environ.get("SCRIG_SCMOTION_RIGS", r"C:\games\modding\mods\SCMotion\rigs")
RIGS = ["ass1", "bandit", "beggar", "lose1", "lose2", "robber"]


def raw(folder, name):
    with open(os.path.join(folder, name), "rb") as f:
        return f.read()


def bone(model, name):
    return next(b for b in model["bones"] if b["name"] == name)


class Rigs(unittest.TestCase):
    """Copies of SC Motion's rigs in a temp folder."""

    def setUp(self):
        import scmk_rig_project
        self.rp = scmk_rig_project
        self.tmp = tempfile.mkdtemp(prefix="test_rig_project_")
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def copy(self, key):
        if not os.path.isdir(os.path.join(SCMOTION_RIGS, key)):
            self.skipTest("SC Motion's rigs aren't here")
        dst = os.path.join(self.tmp, key)
        shutil.copytree(os.path.join(SCMOTION_RIGS, key), dst)
        return dst

    def files(self, folder):
        return {n: raw(folder, n) for n in sorted(os.listdir(folder))}


class RigProject(Rigs):
    def test_six_rigs_round_trip(self):
        for key in RIGS:
            with self.subTest(key):
                folder = self.copy(key)
                before = self.files(folder)
                o = self.rp.open_rig(folder)
                self.assertEqual(o["errors"], [], key)
                model = json.loads(json.dumps(o["model"]))         # as it comes back through the window
                self.assertEqual(self.rp.save_rig(folder, model)["errors"], [])
                self.assertEqual(self.files(folder), before, key)
        self.assertFalse(raw(os.path.join(self.tmp, "bandit"), "skeleton.json").endswith(b"\n"))

    def test_bandit_picture_and_files(self):
        o = self.rp.open_rig(self.copy("bandit"))
        self.assertEqual(o["picture"], {"game": "images/scenes/sex_event_type_bandit/body.png"})
        self.assertEqual(o["scene_files"], "images/scenes/sex_event_type_bandit/")
        self.assertEqual(o["model"]["size"], [1920, 1080])
        self.assertEqual((bone(o["model"], "pelvis")["px"], bone(o["model"], "pelvis")["py"]), (1560, 600))
        self.assertIn("animation thrust", bone(o["model"], "chest")["used"])
        self.assertIn("scene.json", bone(o["model"], "neck")["used"])
        self.assertEqual(o["model"]["skin"][0], {"bone": "root", "x": 640, "y": 500, "r": 330, "s": None})
        self.assertEqual(o["model"]["pin"], {"right": 140})
        self.assertEqual(o["model"]["root_floor"], 0.02)
        self.assertIsNone(o["model"]["locked"])

    def test_move_one_bone(self):
        folder = self.copy("bandit")
        sk0 = json.loads(raw(folder, "skeleton.json"))
        skin0 = raw(folder, "skin.json")
        m = self.rp.open_rig(folder)["model"]
        chest = dict(bone(m, "chest"))
        bone(m, "belly")["px"] += 10
        self.assertEqual(self.rp.save_rig(folder, m)["errors"], [])
        sk = json.loads(raw(folder, "skeleton.json"))
        changed = [b["name"] for a, b in zip(sk0["bones"], sk["bones"]) if a != b]
        self.assertEqual(changed, ["belly", "chest"])
        self.assertEqual(sk["animations"], sk0["animations"])
        self.assertEqual(raw(folder, "skin.json"), skin0)
        again = self.rp.open_rig(folder)["model"]
        self.assertEqual((bone(again, "chest")["px"], bone(again, "chest")["py"]), (chest["px"], chest["py"]))
        bone(again, "belly")["px"] -= 10                                   # and back: the old bytes
        self.rp.save_rig(folder, again)
        self.assertEqual(json.loads(raw(folder, "skeleton.json")), sk0)

    def test_reparent_keeps_parents_first(self):
        folder = self.copy("bandit")
        m = self.rp.open_rig(folder)["model"]
        neck = dict(bone(m, "neck"))
        # neck moves before its new parent: the files still list parents first
        names = [b["name"] for b in m["bones"]]
        m["bones"].insert(1, m["bones"].pop(names.index("neck")))
        bone(m, "neck")["parent"] = "belly"
        self.assertEqual(self.rp.save_rig(folder, m)["errors"], [])
        sk = json.loads(raw(folder, "skeleton.json"))
        seen = set()
        for b in sk["bones"]:
            self.assertTrue(b.get("parent") is None or b["parent"] in seen, b)
            seen.add(b["name"])
        again = self.rp.open_rig(folder)["model"]
        self.assertEqual(bone(again, "neck")["parent"], "belly")
        self.assertEqual((bone(again, "neck")["px"], bone(again, "neck")["py"]), (neck["px"], neck["py"]))
        with self.assertRaises(ValueError):                                # a cycle
            m2 = copy.deepcopy(again)
            bone(m2, "belly")["parent"] = "neck"
            self.rp.save_rig(folder, m2)

    def test_add_bone_and_circle(self):
        folder = self.copy("robber")
        m = self.rp.open_rig(folder)["model"]
        m["bones"].append({"name": "knee", "parent": "hips", "px": 700, "py": 1000, "used": []})
        m["skin"].append({"bone": "knee", "x": 700, "y": 1000, "r": 90, "s": None})
        self.assertEqual(self.rp.save_rig(folder, m)["errors"], [])
        sk, skin = json.loads(raw(folder, "skeleton.json")), json.loads(raw(folder, "skin.json"))
        hips = bone(m, "hips")
        self.assertEqual(sk["bones"][-1], {"name": "knee", "parent": "hips", "x": 700 - hips["px"],
                                           "y": -(1000 - hips["py"])})
        self.assertEqual(list(skin["skin"])[-1], "knee")
        self.assertEqual(skin["skin"]["knee"], [700, 1000, 90])

    def test_remove_guarded(self):
        folder = self.copy("bandit")
        before = self.files(folder)
        m = self.rp.open_rig(folder)["model"]
        m["bones"] = [b for b in m["bones"] if b["name"] != "chest"]
        with self.assertRaises(ValueError) as e:
            self.rp.save_rig(folder, m)
        self.assertIn("chest", str(e.exception))
        self.assertIn("animation thrust", str(e.exception))
        self.assertEqual(self.files(folder), before)
        # a bone of one's own goes; its child moves to its parent
        m = self.rp.open_rig(folder)["model"]
        m["bones"] += [{"name": "extra", "parent": "root", "px": 100, "py": 100, "used": []},
                       {"name": "tip", "parent": "extra", "px": 120, "py": 90, "used": []}]
        self.rp.save_rig(folder, m)
        m = self.rp.open_rig(folder)["model"]
        m["bones"] = [b for b in m["bones"] if b["name"] != "extra"]
        bone(m, "tip")["parent"] = "root"
        self.assertEqual(self.rp.save_rig(folder, m)["errors"], [])
        again = self.rp.open_rig(folder)["model"]
        self.assertEqual((bone(again, "tip")["parent"], bone(again, "tip")["px"]), ("root", 120))

    def test_names(self):
        folder = self.copy("bandit")
        before = self.files(folder)
        for name in ("грудь", "two words", "chest", "", "9lives", "Big"):
            with self.subTest(name):
                m = self.rp.open_rig(folder)["model"]
                m["bones"].append({"name": name, "parent": "root", "px": 10, "py": 10, "used": []})
                with self.assertRaises(ValueError):
                    self.rp.save_rig(folder, m)
        self.assertEqual(self.files(folder), before)

    def test_floor_and_pin(self):
        folder = self.copy("bandit")
        m = self.rp.open_rig(folder)["model"]
        m["root_floor"] = 0.05
        m["pin"] = {"right": 140, "bottom": 30}
        self.rp.save_rig(folder, m)
        skin = json.loads(raw(folder, "skin.json"))
        self.assertEqual((skin["root_floor"], skin["pin"]), (0.05, {"right": 140, "bottom": 30}))
        self.assertEqual(list(skin)[:4], ["size", "skin", "root_floor", "pin"])
        m = self.rp.open_rig(folder)["model"]
        m["root_floor"] = None
        m["pin"] = {"right": 0, "bottom": 30}
        self.rp.save_rig(folder, m)
        skin = json.loads(raw(folder, "skin.json"))
        self.assertNotIn("root_floor", skin)
        self.assertEqual(skin["pin"], {"bottom": 30})
        m = self.rp.open_rig(folder)["model"]
        m["pin"] = {}
        self.rp.save_rig(folder, m)
        self.assertNotIn("pin", json.loads(raw(folder, "skin.json")))

    def test_a_bone_move_leaves_skin_json_alone(self):
        # skin.json values the model doesn't show (a pin side of 0, a circle the kit would refuse, a floor written as
        # text) stay as they are when only bones change: the file isn't written at all
        folder = self.copy("robber")
        skin = json.loads(raw(folder, "skin.json"))
        skin["pin"] = {"left": 0, "bottom": 40}
        skin["skin"]["chest"] = [1, 2]
        skin["root_floor"] = "0.05"
        with open(os.path.join(folder, "skin.json"), "w", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(skin, indent=1) + "\n")
        before = raw(folder, "skin.json")
        m = self.rp.open_rig(folder)["model"]
        m["bones"][1]["px"] += 7
        self.rp.save_rig(folder, json.loads(json.dumps(m)))
        self.assertEqual(raw(folder, "skin.json"), before)
        m = self.rp.open_rig(folder)["model"]
        self.rp.save_rig(folder, json.loads(json.dumps(m)))
        self.assertEqual(raw(folder, "skin.json"), before)

    def test_rotation_locks(self):
        folder = self.copy("robber")
        sk = json.loads(raw(folder, "skeleton.json"))
        sk["bones"][1]["rotation"] = 10
        with open(os.path.join(folder, "skeleton.json"), "w", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(sk, indent=1) + "\n")
        before = self.files(folder)
        o = self.rp.open_rig(folder)
        self.assertIn("rotation", o["model"]["locked"])
        self.rp.save_rig(folder, o["model"])                               # unchanged: nothing written
        self.assertEqual(self.files(folder), before)
        o["model"]["bones"][1]["px"] += 5
        with self.assertRaises(ValueError):
            self.rp.save_rig(folder, o["model"])
        self.assertEqual(self.files(folder), before)

    def test_kit_errors_shown(self):
        folder = self.copy("robber")
        skin = json.loads(raw(folder, "skin.json"))
        skin["skin"]["ghost"] = [1, 2, 3]
        with open(os.path.join(folder, "skin.json"), "w", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(skin, indent=1) + "\n")
        o = self.rp.open_rig(folder)
        self.assertTrue(any("ghost" in e for e in o["errors"]), o["errors"])
        # a skeleton listing a bone before its parent: it opens, the kit's words shown, an unchanged save keeps it
        folder = self.copy("lose1")
        sk = json.loads(raw(folder, "skeleton.json"))
        sk["bones"].append(sk["bones"].pop(0))                             # the root last: all before it
        with open(os.path.join(folder, "skeleton.json"), "w", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(sk, indent=1) + "\n")
        before = self.files(folder)
        o = self.rp.open_rig(folder)
        self.assertTrue(any("before its parent" in e for e in o["errors"]), o["errors"])
        self.rp.save_rig(folder, json.loads(json.dumps(o["model"])))
        self.assertEqual(self.files(folder), before)

    def test_new_rig(self):
        folder = os.path.join(self.tmp, "MyRig")
        self.rp.new_rig(folder, {"game": "images/scenes/x/body.png"}, [1920, 1080])
        o = self.rp.open_rig(folder)
        self.assertEqual(o["errors"], [])
        self.assertEqual([b["name"] for b in o["model"]["bones"]], ["root"])
        self.assertEqual((o["model"]["bones"][0]["px"], o["model"]["bones"][0]["py"]), (960, 540))
        sk = json.loads(raw(folder, "skeleton.json"))
        self.assertEqual(list(sk["animations"]), ["still"])
        self.assertEqual(self.rp.check_rig(folder, o["model"]), [])
        self.assertEqual(o["picture"], {"game": "images/scenes/x/body.png"})
        with self.assertRaises(ValueError):                                # a rig is there already
            self.rp.new_rig(folder, {"game": "images/scenes/x/body.png"}, [1920, 1080])

    def test_project_paths_only(self):
        folder = self.copy("robber")
        m = self.rp.open_rig(folder)["model"]
        self.rp.save_rig(folder, m, {"game": "images/scenes/sex_event_type_robber/body_1.png"})
        self.assertEqual(json.loads(raw(folder, "studio.json")),
                         {"format": 1, "picture": {"game": "images/scenes/sex_event_type_robber/body_1.png"}})
        self.assertEqual(self.rp.open_rig(folder)["picture"], {"game": "images/scenes/sex_event_type_robber/body_1.png"})
        for bad in ({"game": "../x.png"}, {"file": "C:/x.png"}, {"game": "images/x.png", "data": "..."}, {"url": "x"}):
            with self.subTest(bad):
                with self.assertRaises(ValueError):
                    self.rp.save_rig(folder, m, bad)


class Preview(Rigs):
    """0.9.11: what the kit would play after a save (rig.preview), written nowhere."""

    def stamps(self, folder):
        return {n: (raw(folder, n), os.stat(os.path.join(folder, n)).st_mtime_ns) for n in sorted(os.listdir(folder))}

    def test_preview_is_what_saving_writes(self):
        for key in RIGS:
            with self.subTest(key):
                folder = self.copy(key)
                before = self.stamps(folder)
                model = json.loads(json.dumps(self.rp.open_rig(folder)["model"]))
                p = self.rp.preview_rig(folder, model)
                self.assertEqual(p["errors"], [], key)
                self.assertEqual(p["skeleton"], json.loads(raw(folder, "skeleton.json")))
                self.assertEqual(p["skin"], json.loads(raw(folder, "skin.json")))
                self.assertEqual(self.stamps(folder), before, key)
        folder = os.path.join(self.tmp, "bandit")
        before = self.stamps(folder)
        model = self.rp.open_rig(folder)["model"]
        bone(model, "belly")["px"] += 10
        p = self.rp.preview_rig(folder, model)
        sk, skin = self.rp._Rig(folder).build(model)
        self.assertEqual((p["skeleton"], p["skin"]), (sk, skin))
        self.assertNotEqual(p["skeleton"], json.loads(raw(folder, "skeleton.json")))
        self.assertEqual(self.stamps(folder), before)                       # nothing written
        self.assertEqual(p["anim"], "thrust")                               # scene.json's

    def test_preview_kit_refusal(self):
        folder = self.copy("robber")
        model = self.rp.open_rig(folder)["model"]
        root = model["bones"][0]["name"]
        i = 0
        while len(model["skin"]) < 25:
            model["bones"].append({"name": "extra{}".format(i), "parent": root, "px": 100 + i, "py": 100, "used": []})
            model["skin"].append({"bone": "extra{}".format(i), "x": 100 + i, "y": 100, "r": 20, "s": None})
            i += 1
        self.assertEqual(self.rp.preview_rig(folder, model), {"errors": ["the skin has 25 bones, 24 at most"]})

    def test_preview_still_rig(self):
        folder = os.path.join(self.tmp, "MyRig")
        self.rp.new_rig(folder, {"game": "images/scenes/x/body.png"}, [800, 600])
        p = self.rp.preview_rig(folder, self.rp.open_rig(folder)["model"])
        self.assertEqual(p["errors"], [])
        self.assertEqual(p["anim"], "still")
        self.assertEqual(p["deep"], 0.0)

    def test_preview_tiers(self):
        folder = self.copy("bandit")
        p = json.loads(json.dumps(self.rp.preview_rig(folder, self.rp.open_rig(folder)["model"])))
        self.assertEqual(p["tiers"], ["light", "medium", "high", "ultra", "extreme"])
        detail = p["skin"].get("detail", [])
        self.assertTrue(detail)
        self.assertLessEqual(len(p["drawn"]["light"]), 6)
        self.assertFalse(set(p["drawn"]["light"]) & set(detail))
        self.assertEqual(p["drawn"]["high"], list(p["skin"]["skin"]))
        self.assertEqual(set(p["shaders"]), {str(len(v)) for v in p["drawn"].values()})
        n = len(p["drawn"]["high"])
        self.assertIn("uniform vec4 u_c{};".format(n - 1), p["shaders"][str(n)]["variables"])
        self.assertEqual(p["knobs"]["high"], {"grid": [65, 37], "max_bones": 24, "rate": 0, "samples": 240,
                                              "smooth_keys": False, "springs": False})
        self.assertEqual(p["knobs"]["extreme"]["springs"], True)
        self.assertGreater(p["deep"], 0)


if __name__ == "__main__":
    unittest.main()
