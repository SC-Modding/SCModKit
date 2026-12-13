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

    def rotated(self, key, bone, degrees):
        folder = self.copy(key)
        sk = json.loads(raw(folder, "skeleton.json"))
        next(x for x in sk["bones"] if x["name"] == bone)["rotation"] = degrees
        with open(os.path.join(folder, "skeleton.json"), "w", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(sk, indent=1) + "\n")
        return folder

    def kit_pivots(self, folder):
        # each bone's pivot on the picture as the kit's own maths places it (setup pose) from the files
        from scrig_core import kitmath
        rig = kitmath.Rig(json.loads(raw(folder, "skeleton.json")), json.loads(raw(folder, "skin.json")))
        w, h = rig.size
        return {n: (m[4] + w / 2.0, h / 2.0 - m[5]) for n, m in rig._setup_world.items()}

    def test_rotated_rig_opens_unlocked(self):
        folder = self.rotated("robber", "belly", 30)
        o = self.rp.open_rig(folder)
        self.assertIsNone(o["model"]["locked"])
        kit = self.kit_pivots(folder)
        for b in o["model"]["bones"]:                                       # the pivots are where the kit puts them
            self.assertAlmostEqual(b["px"], kit[b["name"]][0], places=6, msg=b["name"])
            self.assertAlmostEqual(b["py"], kit[b["name"]][1], places=6, msg=b["name"])

    def test_move_under_a_rotated_parent(self):
        folder = self.rotated("robber", "belly", 30)
        model = self.rp.open_rig(folder)["model"]
        before = {b["name"]: (b["px"], b["py"]) for b in model["bones"]}
        bone(model, "chest")["px"] += 10                                  # chest is under the turned belly
        self.rp.save_rig(folder, model)
        kit = self.kit_pivots(folder)
        for n, (x, y) in before.items():
            want = (x + 10, y) if n == "chest" else (x, y)
            self.assertAlmostEqual(kit[n][0], want[0], places=6, msg=n)
            self.assertAlmostEqual(kit[n][1], want[1], places=6, msg=n)

    def test_rotated_round_trip(self):
        folder = self.rotated("robber", "belly", 30)
        before = self.files(folder)
        self.rp.save_rig(folder, json.loads(json.dumps(self.rp.open_rig(folder)["model"])))
        self.assertEqual(self.files(folder), before)

    def with_turned_helper(self):
        # robber with an unanimated helper bone "turn" (30 degrees) at belly's pivot, chest under it (its offset turned
        # so it stays where it was); chest moves in robber's animations
        import math
        folder = self.copy("robber")
        sk = json.loads(raw(folder, "skeleton.json"))
        i = next(k for k, b in enumerate(sk["bones"]) if b["name"] == "chest")
        chest = sk["bones"][i]
        a = math.radians(-30)
        x, y = chest["x"], chest["y"]
        chest.update(parent="turn", x=round(x * math.cos(a) - y * math.sin(a), 9), y=round(x * math.sin(a) + y * math.cos(a), 9))
        sk["bones"].insert(i, {"name": "turn", "parent": "belly", "rotation": 30})
        with open(os.path.join(folder, "skeleton.json"), "w", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(sk, indent=1) + "\n")
        return folder

    def test_a_turned_bone_s_children_keep_their_moves(self):
        # removing "turn", or putting chest under another parent, would turn the frame chest's keys move it in
        folder = self.with_turned_helper()
        before = self.files(folder)
        model = self.rp.open_rig(folder)["model"]
        self.assertEqual(bone(model, "turn")["rotation"], 30)
        gone = dict(model, bones=[dict(b, parent="belly") if b["name"] == "chest" else b
                                  for b in model["bones"] if b["name"] != "turn"])
        moved = dict(model, bones=[dict(b, parent="belly") if b["name"] == "chest" else b for b in model["bones"]])
        for m in (gone, moved):
            with self.assertRaises(ValueError) as e:
                self.rp.save_rig(folder, m)
            self.assertIn('"chest" moves in a turned frame', str(e.exception))
            self.assertEqual(self.files(folder), before)

    def test_scale_still_locks(self):
        folder = self.copy("robber")
        sk = json.loads(raw(folder, "skeleton.json"))
        sk["bones"][1]["scaleX"] = 1.5
        with open(os.path.join(folder, "skeleton.json"), "w", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(sk, indent=1) + "\n")
        before = self.files(folder)
        o = self.rp.open_rig(folder)
        self.assertIn("scale", o["model"]["locked"])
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

    def test_new_rig_starts_on_the_figure(self):
        # 1.3: with the picture's visible box after its size, the body bone starts on the figure and its circle
        # covers it, not the whole canvas (which held every part a newcomer added still)
        folder = os.path.join(self.tmp, "OnFigure")
        self.rp.new_rig(folder, {"game": "images/x.png"}, [1920, 1080, 490, 52, 1158, 626])
        m = self.rp.open_rig(folder)["model"]
        self.assertEqual((m["bones"][0]["px"], m["bones"][0]["py"]), (824, 339))
        self.assertEqual([(c["x"], c["y"], c["r"]) for c in m["skin"]], [(824, 339, 334)])
        whole = os.path.join(self.tmp, "Whole")
        self.rp.new_rig(whole, {"game": "images/x.png"}, [1920, 1080])
        m = self.rp.open_rig(whole)["model"]
        self.assertEqual([(c["x"], c["y"], c["r"]) for c in m["skin"]], [(960, 540, 1920)])
        with self.assertRaises(ValueError):                                # a box that isn't inside the picture
            self.rp.new_rig(os.path.join(self.tmp, "Bad"), {"game": "images/x.png"}, [1920, 1080, 10, 10, 5000, 20])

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
                                              "smooth_keys": False, "springs": False, "paint_maps": True})
        self.assertEqual(p["knobs"]["extreme"]["springs"], True)
        self.assertGreater(p["deep"], 0)


class Motion(Rigs):
    """0.9.12: the rig's motion in the model (keys by hand, or generators kept in motion.json) and back."""

    def anim(self, model, name):
        return next(a for a in model["motion"]["animations"] if a["name"] == name)

    def test_six_rigs_keep_their_motion(self):
        for key in RIGS:
            with self.subTest(key):
                folder = self.copy(key)
                before = self.files(folder)
                o = self.rp.open_rig(folder)
                sk = json.loads(raw(folder, "skeleton.json"))
                self.assertEqual([a["name"] for a in o["model"]["motion"]["animations"]], list(sk["animations"]))
                self.assertTrue(all(a["made"] == "keys" for a in o["model"]["motion"]["animations"]))
                self.rp.save_rig(folder, json.loads(json.dumps(o["model"])))
                self.assertEqual(self.files(folder), before, key)
                self.assertFalse(os.path.exists(os.path.join(folder, "motion.json")))

    def test_one_key_edited(self):
        folder = self.copy("robber")
        before = json.loads(raw(folder, "skeleton.json"))
        model = json.loads(json.dumps(self.rp.open_rig(folder)["model"]))
        idle = self.anim(model, "idle")
        bone_name = next(iter(idle["keys"]))
        idle["keys"][bone_name]["translate"][1]["x"] += 3
        self.rp.save_rig(folder, model)
        after = json.loads(raw(folder, "skeleton.json"))
        before["animations"]["idle"]["bones"][bone_name]["translate"][1]["x"] += 3
        self.assertEqual(after, before)                                         # that key's x, nothing else

    def test_length_scaled_and_back(self):
        folder = self.copy("robber")
        original = raw(folder, "skeleton.json")
        for factor in (2.0, 0.5):
            model = json.loads(json.dumps(self.rp.open_rig(folder)["model"]))
            idle = self.anim(model, "idle")
            idle["length"] *= factor
            for track in idle["keys"].values():
                for keys in track.values():
                    for k in keys:
                        k["time"] *= factor
            self.rp.save_rig(folder, model)
        self.assertEqual(raw(folder, "skeleton.json"), original)                 # keyed: scaled and back
        folder = self.copy("bandit")
        self.rp.save_rig(folder, self.with_recipe(folder))
        original = raw(folder, "skeleton.json")
        for length in (1.6, 0.8):
            model = json.loads(json.dumps(self.rp.open_rig(folder)["model"]))
            self.anim(model, "thrust")["length"] = length
            self.rp.save_rig(folder, model)
        self.assertEqual(raw(folder, "skeleton.json"), original)                 # generators: baked again, and back

    def with_recipe(self, folder):
        from test_rig_motion import bandit_recipe
        model = json.loads(json.dumps(self.rp.open_rig(folder)["model"]))
        thrust = self.anim(model, "thrust")
        thrust.update({"made": "generators", "per_stroke": 16, "generators": bandit_recipe()})
        return model

    def test_generators_saved_and_reopened(self):
        from test_rig_motion import bandit_recipe
        folder = self.copy("bandit")
        original = raw(folder, "skeleton.json")
        self.assertEqual(self.rp.save_rig(folder, self.with_recipe(folder))["errors"], [])
        self.assertEqual(raw(folder, "skeleton.json"), original)                 # the recipe bakes the shipped keys
        self.assertEqual(json.loads(raw(folder, "motion.json")),
                         {"format": 1, "animations": {"thrust": {"per_stroke": 16, "bones": bandit_recipe()}}})
        o = self.rp.open_rig(folder)
        thrust = self.anim(o["model"], "thrust")
        self.assertEqual((thrust["made"], thrust["per_stroke"]), ("generators", 16))
        self.assertEqual(thrust["generators"], bandit_recipe())
        self.assertEqual(o["model"]["motion"]["notes"], [])
        recipe_text = raw(folder, "motion.json")
        for lag in (0.1, 0.08):
            model = json.loads(json.dumps(self.rp.open_rig(folder)["model"]))
            self.anim(model, "thrust")["generators"]["chest"]["x"][0]["lag"] = lag
            self.rp.save_rig(folder, model)
            if lag == 0.1:
                changed = json.loads(raw(folder, "skeleton.json"))
                self.assertNotEqual(changed["animations"]["thrust"], json.loads(original)["animations"]["thrust"])
                changed["animations"] = json.loads(original)["animations"]
                self.assertEqual(changed, json.loads(original))                   # only the thrust changed
        self.assertEqual(raw(folder, "skeleton.json"), original)
        self.assertEqual(raw(folder, "motion.json"), recipe_text)

    def test_trail_saved_with_the_rig_s_parents(self):
        # 1.3 C: a trail follows its parent's turn, the parents taken from the model's bones
        folder = self.copy("bandit")
        model = self.with_recipe(folder)
        child = next(b for b in model["bones"] if b["parent"] == "chest")["name"]
        gens = self.anim(model, "thrust")["generators"]
        gens[child] = {"turn": [{"kind": "trail", "k": 180, "c": 11, "gain": 1}]}
        self.assertEqual(self.rp.save_rig(folder, model)["errors"], [])
        keys = json.loads(raw(folder, "skeleton.json"))["animations"]["thrust"]["bones"][child]["rotate"]
        self.assertTrue(any(abs(k.get("value", 0)) > 0.01 for k in keys))
        gens[child]["turn"][0]["k"] = 0                              # refused with the sidecar's words
        with self.assertRaises(ValueError):
            self.rp.save_rig(folder, model)

    def test_trail_baked_again_when_its_parent_changes(self):
        # review: a trail's keys follow its parent; the same recipe under another parent must bake again
        folder = self.copy("bandit")
        model = self.with_recipe(folder)
        model["bones"].append({"name": "sleeve", "parent": "thigh_u", "px": 1700, "py": 300, "used": []})
        self.anim(model, "thrust")["generators"]["sleeve"] = {"turn": [{"kind": "trail", "k": 180, "c": 11, "gain": 1}]}
        self.assertEqual(self.rp.save_rig(folder, model)["errors"], [])
        keys = lambda: json.loads(raw(folder, "skeleton.json"))["animations"]["thrust"]["bones"]["sleeve"]["rotate"]
        first = keys()
        model = json.loads(json.dumps(self.rp.open_rig(folder)["model"]))
        next(b for b in model["bones"] if b["name"] == "sleeve")["parent"] = "thigh_l"
        self.assertEqual(self.rp.save_rig(folder, model)["errors"], [])
        self.assertNotEqual(keys(), first)
        self.assertEqual(self.rp.open_rig(folder)["model"]["motion"]["notes"], [])

    def test_recipe_numbers_through_the_window(self):
        # the window's JSON writes 2.0 as 2 and -0.0 as 0: a recipe changed and changed back keeps motion.json's bytes
        def as_window(v):
            if isinstance(v, float) and v.is_integer():
                return int(v)
            if isinstance(v, dict):
                return {k: as_window(x) for k, x in v.items()}
            if isinstance(v, list):
                return [as_window(x) for x in v]
            return v
        folder = self.copy("bandit")
        self.rp.save_rig(folder, self.with_recipe(folder))
        recipe_text = raw(folder, "motion.json")
        for lag in (0.05, 0.08):
            model = as_window(self.rp.open_rig(folder)["model"])
            self.anim(model, "thrust")["generators"]["chest"]["x"][0]["lag"] = lag
            self.rp.save_rig(folder, model)
        self.assertEqual(raw(folder, "motion.json"), recipe_text)

    def test_recipe_out_of_step(self):
        from test_rig_motion import bandit_recipe
        folder = self.copy("bandit")
        recipe = bandit_recipe()
        recipe["ghost"] = {"x": [{"kind": "push", "amount": 3, "lag": 0}]}
        recipe["chest"]["turn"][0]["amount"] = 9.0
        with open(os.path.join(folder, "motion.json"), "w", encoding="utf-8") as f:
            json.dump({"format": 1, "animations": {"thrust": {"per_stroke": 16, "bones": recipe},
                                                   "nope": {"per_stroke": 16, "bones": {}}}}, f)
        notes = self.rp.open_rig(folder)["model"]["motion"]["notes"]
        self.assertIn('motion.json: bone "ghost" isn\'t in the rig: its moves are left out', notes)
        self.assertIn('motion.json: there is no animation "nope"', notes)
        self.assertIn("thrust: its keys aren't what its generators make (changed outside the Studio); changing its "
                      "generators bakes them again", notes)
        model = self.rp.open_rig(folder)["model"]
        self.assertNotIn("ghost", self.anim(model, "thrust")["generators"])

    def test_animation_rules(self):
        folder = self.copy("robber")
        model = self.rp.open_rig(folder)["model"]
        model["motion"]["animations"] = [a for a in model["motion"]["animations"] if a["name"] != "idle"]
        with self.assertRaises(ValueError) as e:
            self.rp.save_rig(folder, model)
        self.assertEqual(str(e.exception), 'animation "idle" can\'t go: scene.json names it')
        new = os.path.join(self.tmp, "MyRig")
        self.rp.new_rig(new, {"game": "images/x.png"}, [800, 600])
        model = self.rp.open_rig(new)["model"]
        model["motion"]["animations"] = []
        with self.assertRaises(ValueError) as e:
            self.rp.save_rig(new, model)
        self.assertEqual(str(e.exception), "a rig needs at least one animation")
        model = self.rp.open_rig(new)["model"]
        walk = {"name": "Two words", "length": 0.8, "made": "generators", "per_stroke": 16, "used": [], "keys": {},
                "generators": {"root": {"x": [{"kind": "push", "amount": 5, "lag": 0}]}}}
        model["motion"]["animations"].append(walk)
        with self.assertRaises(ValueError) as e:
            self.rp.save_rig(new, model)
        self.assertEqual(str(e.exception), '"Two words" can\'t be an animation\'s name: a to z, 0 to 9 and _, '
                                           'starting with a letter')
        walk["name"] = "walk"
        self.assertEqual(self.rp.save_rig(new, model)["errors"], [])
        o = self.rp.open_rig(new)["model"]
        self.assertEqual([a["name"] for a in o["motion"]["animations"]], ["still", "walk"])
        self.assertEqual(self.anim(o, "walk")["made"], "generators")
        self.assertEqual(self.anim(o, "still")["length"], 0)

    def test_bone_moved_only_by_unsaved_motion(self):
        new = os.path.join(self.tmp, "MyRig")
        self.rp.new_rig(new, {"game": "images/x.png"}, [800, 600])
        model = self.rp.open_rig(new)["model"]
        model["bones"].append({"name": "hip", "parent": "root", "px": 500, "py": 350, "used": []})
        still = self.anim(model, "still")
        still.update({"made": "generators", "length": 0.8, "per_stroke": 16,
                      "generators": {"hip": {"x": [{"kind": "push", "amount": 25, "lag": 0}]}}})
        model["bones"] = [b for b in model["bones"] if b["name"] != "hip"]
        before = self.files(new)
        with self.assertRaises(ValueError) as e:
            self.rp.save_rig(new, model)
        self.assertEqual(str(e.exception), 'animation "still" moves bone "hip", which this rig doesn\'t have')
        self.assertEqual(self.files(new), before)


class MotionReview(Rigs):
    """0.9.12's review: what a save keeps, what a recipe or motion.json may hold."""

    def anim(self, model, name):
        return next(a for a in model["motion"]["animations"] if a["name"] == name)

    def edit_json(self, folder, name, change):
        path = os.path.join(folder, name)
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        change(data)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=1)

    def test_empty_new_animation_doesnt_block_saves(self):
        new = os.path.join(self.tmp, "MyRig")
        self.rp.new_rig(new, {"game": "images/x.png"}, [800, 600])
        model = self.rp.open_rig(new)["model"]
        model["motion"]["animations"].append({"name": "walk", "length": 0.8, "made": "generators", "per_stroke": 16,
                                              "used": [], "keys": {}, "generators": {}})
        self.rp.save_rig(new, model)
        model = self.rp.open_rig(new)["model"]
        self.assertEqual(self.anim(model, "walk")["length"], 0.8)
        model["bones"][0]["px"] += 1
        self.assertEqual(self.rp.save_rig(new, model)["errors"], [])          # a later save isn't refused

    def test_untouched_keys_keep_curves_and_omissions(self):
        folder = self.copy("robber")

        def curved(sk):
            k = sk["animations"]["idle"]["bones"]["root"]["translate"]
            k[1]["curve"] = [0.25, 0, 0.75, 1]
            del k[0]["time"]
        self.edit_json(folder, "skeleton.json", curved)
        before = self.files(folder)
        self.rp.save_rig(folder, json.loads(json.dumps(self.rp.open_rig(folder)["model"])))
        self.assertEqual(self.files(folder), before)
        # a locked rig (a scale) with such keys: its picture can still be saved
        self.edit_json(folder, "skeleton.json", lambda sk: sk["bones"][1].update(scaleX=1.5))
        o = self.rp.open_rig(folder)
        self.assertTrue(o["model"]["locked"])
        self.rp.save_rig(folder, o["model"], {"game": "images/x.png"})
        self.assertEqual(json.loads(raw(folder, "studio.json"))["picture"], {"game": "images/x.png"})

    def test_unstable_wobble_refused(self):
        new = os.path.join(self.tmp, "MyRig")
        self.rp.new_rig(new, {"game": "images/x.png"}, [800, 600])
        for length, c in ((0.8, 700), (25, 11)):
            model = self.rp.open_rig(new)["model"]
            still = self.anim(model, "still")
            still.update({"made": "generators", "length": length, "per_stroke": 16, "generators": {"root": {"x": [
                {"kind": "wobble", "amount": 10, "lag": 0, "shift": 0, "k": 180, "c": c, "gain": 1}]}}})
            before = self.files(new)
            with self.assertRaises(ValueError) as e:
                self.rp.save_rig(new, model)
            self.assertTrue(str(e.exception).startswith("root x: this wobble's spring can't settle at a "), str(e.exception))
            self.assertEqual(self.files(new), before)

    def test_bad_per_stroke_in_motion_json(self):
        for per in (0, 1000, True):
            with self.subTest(per):
                folder = self.copy("robber")
                with open(os.path.join(folder, "motion.json"), "w", encoding="utf-8") as f:
                    json.dump({"format": 1, "animations": {"idle": {"per_stroke": per, "bones": {"root": {}}}}}, f)
                o = self.rp.open_rig(folder)
                self.assertEqual(self.anim(o["model"], "idle")["made"], "keys")
                self.assertIn("motion.json, idle: keys a stroke is a whole number, 2 to 120: its keys are edited by "
                              "hand", o["model"]["motion"]["notes"])
                shutil.rmtree(folder)

    def test_motion_json_left_aside_is_kept(self):
        for text in ("not json", '{"format": 2, "animations": {}}', '{"format": 1, "animations": []}'):
            with self.subTest(text):
                folder = self.copy("robber")
                with open(os.path.join(folder, "motion.json"), "w", encoding="utf-8") as f:
                    f.write(text)
                model = self.rp.open_rig(folder)["model"]
                self.assertTrue(any("left aside" in n for n in model["motion"]["notes"]), model["motion"]["notes"])
                model["bones"][1]["px"] += 1
                self.rp.save_rig(folder, model)
                self.assertEqual(raw(folder, "motion.json").decode("utf-8"), text)       # not written over
                shutil.rmtree(folder)

    def test_broken_keys_open_with_the_kit_s_words(self):
        folder = self.copy("robber")
        self.edit_json(folder, "skeleton.json",
                       lambda sk: sk["animations"]["idle"]["bones"]["root"].update(translate=[5]))
        before = self.files(folder)
        o = self.rp.open_rig(folder)
        self.assertEqual(o["errors"], ["idle translate of root is not a list of keys"])
        self.rp.save_rig(folder, json.loads(json.dumps(o["model"])))
        self.assertEqual(self.files(folder), before)


class Masks(Rigs):
    """0.9.13: the model's masks: the PNG files in the rig folder, and the recipes kept in masks.json."""

    def test_masks_json_kept(self):
        folder = self.copy("bandit")
        before = self.files(folder)
        model = self.rp.open_rig(folder)["model"]
        self.assertEqual(model["masks"], {"files": ["fold_line.png", "fold_mask.png"], "recipes": {}})
        self.rp.save_rig(folder, json.loads(json.dumps(model)))
        self.assertEqual(self.files(folder), before)                       # no recipes: no masks.json
        recipe = {"from": "polygon", "points": [[10, 10], [200, 15], [120, 300]], "feather": 2.0, "colour": [255, 255, 255]}
        model["masks"]["recipes"]["clip.png"] = recipe
        self.rp.save_rig(folder, model)
        self.assertEqual(json.loads(raw(folder, "masks.json")), {"format": 1, "masks": {"clip.png": recipe}})
        text = raw(folder, "masks.json")
        again = self.rp.open_rig(folder)["model"]
        self.assertEqual(again["masks"]["recipes"], {"clip.png": recipe})
        win = json.loads(json.dumps(again).replace("2.0", "2"))              # the window's JSON: 2.0 is 2
        win["bones"][1]["px"] += 1
        self.rp.save_rig(folder, win)
        self.assertEqual(raw(folder, "masks.json"), text)                   # kept as written

    def test_the_rig_s_picture_isnt_a_mask(self):
        folder = self.copy("bandit")
        with open(os.path.join(folder, "body.png"), "wb") as f:
            f.write(b"not really a picture")
        with open(os.path.join(folder, "studio.json"), "w", encoding="utf-8") as f:
            json.dump({"format": 1, "picture": {"file": "body.png"}}, f)
        self.assertEqual(self.rp.open_rig(folder)["model"]["masks"]["files"], ["fold_line.png", "fold_mask.png"])

    def test_masks_json_left_aside(self):
        folder = self.copy("robber")
        with open(os.path.join(folder, "masks.json"), "w", encoding="utf-8") as f:
            f.write('{"format": 7}')
        model = self.rp.open_rig(folder)["model"]
        self.assertTrue(any("masks.json" in n for n in model["motion"]["notes"]))
        model["bones"][1]["px"] += 1
        self.rp.save_rig(folder, model)
        self.assertEqual(raw(folder, "masks.json"), b'{"format": 7}')


if __name__ == "__main__":
    unittest.main()


class Dabs(Rigs):
    # 1.3 C: a bone's painting as soft circles in skin.json's "dabs"; the paintings themselves (paint/<bone>.png)
    # are the window's and the core's, the sidecar only says which bones have one
    def dabbed(self):
        folder = self.copy("bandit")
        model = json.loads(json.dumps(self.rp.open_rig(folder)["model"]))
        bone = model["skin"][1]["bone"]
        model["dabs"] = {bone: [[500, 400, 60, 20], [520, 430, 40, 7.5]]}
        return folder, model, bone

    def test_dabs_round_trip(self):
        folder, model, bone = self.dabbed()
        self.assertEqual(self.rp.save_rig(folder, model)["errors"], [])
        skin = json.loads(raw(folder, "skin.json"))
        keys = list(skin)
        self.assertEqual(keys[keys.index("skin") + 1], "dabs")
        self.assertEqual(skin["dabs"], {bone: [[500, 400, 60, 20], [520, 430, 40, 7.5]]})
        self.assertEqual(self.rp.open_rig(folder)["model"]["dabs"], skin["dabs"])

    def test_no_dabs_no_key(self):
        folder = self.copy("bandit")
        model = self.rp.open_rig(folder)["model"]
        self.assertEqual(model["dabs"], {})
        self.assertEqual(model["painted"], [])

    def test_dabs_all_erased(self):
        # Review Focus 3: the last dab gone, the key goes
        folder, model, bone = self.dabbed()
        self.rp.save_rig(folder, model)
        model["dabs"] = {}
        self.assertEqual(self.rp.save_rig(folder, model)["errors"], [])
        self.assertNotIn("dabs", json.loads(raw(folder, "skin.json")))

    def test_dabs_checked(self):
        folder, model, bone = self.dabbed()
        for bad in ({"nobone": [[1, 1, 5, 1]]}, {bone: [[1, 1, 5]]}, {bone: [[1, 1, "x", 1]]}, {bone: "x"}, []):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    self.rp.save_rig(folder, dict(model, dabs=bad))

    def test_painted_listed(self):
        folder = self.copy("bandit")
        bone = self.rp.open_rig(folder)["model"]["skin"][1]["bone"]
        os.makedirs(os.path.join(folder, "paint"))
        for name in (bone + ".png", "nobone.png", "notes.txt"):
            with open(os.path.join(folder, "paint", name), "wb") as f:
                f.write(b"x")
        self.assertEqual(self.rp.open_rig(folder)["model"]["painted"], [bone])

    def test_preview_layout_keys(self):
        folder, model, bone = self.dabbed()
        p = json.loads(json.dumps(self.rp.preview_rig(folder, model)))
        drawn = p["drawn"]["high"]
        key = "{}:{}".format(len(drawn), ",".join("2" if b == bone else "0" for b in drawn))
        self.assertEqual(p["layouts"]["high"], key)
        self.assertIn("uniform vec4 u_d1;", p["shaders"][key]["variables"])
        plain = json.loads(json.dumps(self.rp.preview_rig(folder, self.rp.open_rig(folder)["model"])))
        self.assertEqual(plain["layouts"]["high"], str(len(drawn)))

    def test_kit_note_when_the_mod_needs_an_older_kit(self):
        # a rig with dabs inside a mod whose mod.json needs a kit before 1.3.0: open says so (shown after a save)
        folder, model, bone = self.dabbed()
        self.assertEqual(self.rp.open_rig(folder)["kit_note"], "")              # no dabs yet, no mod.json
        self.rp.save_rig(folder, model)
        self.assertEqual(self.rp.open_rig(folder)["kit_note"], "")              # no mod.json above it
        mod = os.path.dirname(folder)
        for need, said in ((">=1.2.0", True), (">=1.3.0", False), (">=1.3", False), (">=1.10.0", False), (None, True)):
            with open(os.path.join(mod, "mod.json"), "w", encoding="utf-8") as f:
                json.dump({"id": "X", "needs": {"SCModKit": need} if need else {}}, f)
            note = self.rp.open_rig(folder)["kit_note"]
            self.assertEqual(note == "This rig's paint needs SC Mod Kit 1.3.0: raise the kit in mod.json's needs.",
                             said, need)

    def test_kit_note_reads_the_need_as_the_kit_does(self):
        # minors 156: the kit's other names for itself ("SC Mod Kit", "sc_mod_kit") and its other specs ("1.3.0" is
        # >=, ==, >, a range): no false "raise the kit" when the need already rules out a kit before 1.3.0
        folder, model, bone = self.dabbed()
        self.rp.save_rig(folder, model)
        mod = os.path.dirname(folder)
        for key, need, said in (("SC Mod Kit", ">=1.3.0", False), ("sc_mod_kit", ">=1.4", False),
                                ("SCModKit", "1.3.0", False), ("SCModKit", "==1.4.0", False),
                                ("SCModKit", ">1.3.0", False), ("SCModKit", ">=1.3,<2", False),
                                ("SCModKit", " >= 1.3.0 ", False), ("SC Mod Kit", ">=1.2.0", True),
                                ("SCModKit", "<2", True), ("SCModKit", ">=1.2,<2", True), ("SCModKit", ">1.2.9", True),
                                ("SCModKit", "1.2", True), ("SCModKitPlus", ">=1.3.0", True)):
            with open(os.path.join(mod, "mod.json"), "w", encoding="utf-8") as f:
                json.dump({"id": "X", "needs": {key: need}}, f)
            note = self.rp.open_rig(folder)["kit_note"]
            self.assertEqual(note == "This rig's paint needs SC Mod Kit 1.3.0: raise the kit in mod.json's needs.",
                             said, (key, need))


class Maps(Rigs):
    # 1.3 D: the painted bones' maps (maps.json, the window writes it), named by skin.json's "maps"
    def mapped(self, bones=("pelvis",)):
        folder = self.copy("bandit")
        model = json.loads(json.dumps(self.rp.open_rig(folder)["model"]))
        model["mapped"] = list(bones)
        return folder, model

    @staticmethod
    def maps_text(bones, size=(1920, 1080)):
        import base64
        grids = {}
        for cols, rows in ((65, 37), (97, 55), (129, 73)):
            grids["{}x{}".format(cols, rows)] = {b: base64.b64encode(bytes(cols * rows)).decode() for b in bones}
        return json.dumps({"format": 1, "size": list(size), "grids": grids})

    def test_maps_key_round_trip(self):
        folder, model = self.mapped()
        self.assertEqual(self.rp.save_rig(folder, model)["errors"], [])
        skin = json.loads(raw(folder, "skin.json"))
        self.assertEqual(skin["maps"], "maps.json")
        keys = list(skin)
        self.assertEqual(keys[keys.index("skin") + 1], "maps")                     # no dabs: right after "skin"
        model["mapped"] = []
        self.rp.save_rig(folder, model)
        self.assertNotIn("maps", json.loads(raw(folder, "skin.json")))

    def test_mesh_named_with_maps(self):
        # the mesh step: skin.json names mesh.json right after maps.json while a bone is mapped, neither when none is
        folder, model = self.mapped()
        self.rp.save_rig(folder, model)
        keys = list(json.loads(raw(folder, "skin.json")))
        self.assertEqual(keys[keys.index("maps") + 1], "mesh")
        self.assertEqual(json.loads(raw(folder, "skin.json"))["mesh"], "mesh.json")
        model["mapped"] = []
        self.rp.save_rig(folder, model)
        skin = json.loads(raw(folder, "skin.json"))
        self.assertNotIn("maps", skin)
        self.assertNotIn("mesh", skin)

    def test_open_says_whether_the_mesh_is_there(self):
        # the final review: a rig saved before the mesh step has maps.json but no mesh: the window asks for a Save
        folder, model = self.mapped()
        self.rp.save_rig(folder, model)
        with open(os.path.join(folder, "maps.json"), "w", encoding="utf-8") as f:
            f.write(self.maps_text(["pelvis"]))
        self.assertFalse(self.rp.open_rig(folder)["model"]["meshed"])                # named, but no mesh.json
        with open(os.path.join(folder, "mesh.json"), "w", encoding="utf-8") as f:
            f.write('{"format": 1}')
        self.assertTrue(self.rp.open_rig(folder)["model"]["meshed"])
        skin = json.loads(raw(folder, "skin.json"))
        skin.pop("mesh")
        with open(os.path.join(folder, "skin.json"), "w", encoding="utf-8") as f:
            json.dump(skin, f)
        self.assertFalse(self.rp.open_rig(folder)["model"]["meshed"])                # a 1.3.1 rig: not named

    def test_export_copies_mesh(self):
        folder, model = self.mapped()
        self.rp.save_rig(folder, model)
        with open(os.path.join(folder, "maps.json"), "w", encoding="utf-8") as f:
            f.write(self.maps_text(["pelvis"]))
        with open(os.path.join(folder, "mesh.json"), "w", encoding="utf-8") as f:
            f.write('{"format": 1}')
        written = self.rp.export_rig(folder, os.path.join(self.tmp, "out"))["written"]
        self.assertIn("mesh.json", written)

    def test_maps_after_dabs(self):
        folder, model = self.mapped()
        model["dabs"] = {"pelvis": [[1500, 600, 60, 20]]}
        self.rp.save_rig(folder, model)
        keys = list(json.loads(raw(folder, "skin.json")))
        self.assertEqual(keys[keys.index("dabs") + 1], "maps")

    def test_open_lists_mapped_and_problems(self):
        folder, model = self.mapped()
        self.rp.save_rig(folder, model)
        with open(os.path.join(folder, "maps.json"), "w", encoding="utf-8") as f:
            f.write(self.maps_text(["pelvis"]))
        o = self.rp.open_rig(folder)
        self.assertEqual((o["model"]["mapped"], o["model"]["maps_problem"]), (["pelvis"], ""))
        with open(os.path.join(folder, "maps.json"), "w", encoding="utf-8") as f:
            f.write(self.maps_text(["pelvis", "nobone"]))
        o = self.rp.open_rig(folder)
        self.assertIn("nobone", o["model"]["maps_problem"])
        self.assertEqual(o["errors"], [])                                         # a warning, never the kit's error

    def test_preview_mapped_layouts(self):
        folder, model = self.mapped()
        p = json.loads(json.dumps(self.rp.preview_rig(folder, model)))
        i = p["drawn"]["high"].index("pelvis")
        self.assertTrue(p["layouts"]["high"].endswith("|m{}".format(i)))
        # the mesh step: the window writes a mesh with the maps, and every tier draws the painted bones from it
        j = p["drawn"]["light"].index("pelvis")
        self.assertTrue(p["layouts"]["light"].endswith("|m{}".format(j)))
        self.assertEqual(p["mapped"]["high"], ["pelvis"])
        self.assertEqual(p["mapped"]["light"], ["pelvis"])
        self.assertIn("attribute vec4 a_m0;", p["shaders"][p["layouts"]["high"]]["variables"])
        self.assertTrue(p["knobs"]["high"]["paint_maps"])
        self.assertFalse(p["knobs"]["medium"]["paint_maps"])

    def test_seventeen_painted(self):
        # Review Focus 4: 17 named: the first 16 in skin order are mapped
        folder = self.copy("bandit")
        model = json.loads(json.dumps(self.rp.open_rig(folder)["model"]))
        names = ["extra{}".format(i) for i in range(17)]
        model["bones"] += [{"name": n, "parent": "root", "px": 100 + i, "py": 100, "used": []} for i, n in enumerate(names)]
        detail = [c for c in model["skin"][1:] if c["bone"] in ("belly", "breast_u", "breast_l")]   # its "detail"
        model["skin"] = model["skin"][:1] + detail + [{"bone": n, "x": 100 + i, "y": 100, "r": 20, "s": None}
                                                      for i, n in enumerate(names)]
        model["mapped"] = names
        p = json.loads(json.dumps(self.rp.preview_rig(folder, model)))
        self.assertEqual(p["errors"], [])
        self.assertEqual(p["mapped"]["high"], names[:16])

    def test_export_carries_paintings_and_maps(self):
        folder, model = self.mapped()
        self.rp.save_rig(folder, model)
        with open(os.path.join(folder, "maps.json"), "w", encoding="utf-8") as f:
            f.write(self.maps_text(["pelvis"]))
        os.makedirs(os.path.join(folder, "paint"))
        with open(os.path.join(folder, "paint", "pelvis.png"), "wb") as f:
            f.write(b"png")
        to = os.path.join(self.tmp, "out")
        written = self.rp.export_rig(folder, to)["written"]
        self.assertIn("maps.json", written)
        self.assertIn("paint/pelvis.png", written)
        self.assertEqual(raw(to, os.path.join("paint", "pelvis.png")), b"png")

    def test_export_then_import_keeps_the_paintings(self):
        # review of 1.3 D, Important 1: a rig exported and imported keeps its exact painting (paint/ comes along)
        folder, model = self.mapped()
        self.rp.save_rig(folder, model)
        with open(os.path.join(folder, "maps.json"), "w", encoding="utf-8") as f:
            f.write(self.maps_text(["pelvis"]))
        os.makedirs(os.path.join(folder, "paint"))
        with open(os.path.join(folder, "paint", "pelvis.png"), "wb") as f:
            f.write(b"png")
        out, back = os.path.join(self.tmp, "out"), os.path.join(self.tmp, "back")
        self.rp.export_rig(folder, out)
        self.rp.import_rig(out, back)
        self.assertEqual(raw(back, os.path.join("paint", "pelvis.png")), b"png")
        self.assertEqual(self.rp.open_rig(back)["model"]["painted"], ["pelvis"])

    def test_maps_name_is_always_maps_json(self):
        # review of 1.3 D (minor): the Studio always writes maps.json, so the skin names that, not a hand-set name
        folder, model = self.mapped()
        skin = json.loads(raw(folder, "skin.json"))
        skin["maps"] = "weights.json"
        with open(os.path.join(folder, "skin.json"), "w", encoding="utf-8") as f:
            json.dump(skin, f)
        model = json.loads(json.dumps(self.rp.open_rig(folder)["model"]))
        model["mapped"] = ["pelvis"]
        self.rp.save_rig(folder, model)
        self.assertEqual(json.loads(raw(folder, "skin.json"))["maps"], "maps.json")

    def test_maps_problem_of_any_file_name(self):
        # review of 1.3 D (minor): a broken maps file is said whatever its name (not only when "maps" is in it)
        folder, model = self.mapped()
        skin = json.loads(raw(folder, "skin.json"))
        skin["maps"] = "weights.json"
        with open(os.path.join(folder, "skin.json"), "w", encoding="utf-8") as f:
            json.dump(skin, f)
        with open(os.path.join(folder, "weights.json"), "w", encoding="utf-8") as f:
            f.write("not json")
        self.assertIn("weights.json", self.rp.open_rig(folder)["model"]["maps_problem"])

    def test_preview_placeholders_have_the_grids_size(self):
        # review of 1.3 D (minor): the preview's stand-in maps are as long as real ones, so a lookup there can't fail
        maps = self.rp._placeholder_maps(["pelvis"])
        self.assertEqual(len(maps["129x73"]["pelvis"]), 129 * 73)
        self.assertEqual(sorted(maps), ["129x73", "65x37", "97x55"])


class Cuts(Rigs):
    """Stage 2: skin.json's "cuts" (painted parts cut out of the rig's picture) through the model and back."""
    SLEEVE = os.path.join(SIDECAR, "tests", "data", "testing_rig_sleeve")

    def sleeve(self):
        dst = os.path.join(self.tmp, "sleeve")
        shutil.copytree(self.SLEEVE, dst)
        return dst

    def skin(self, folder):
        with open(os.path.join(folder, "skin.json"), encoding="utf-8") as f:
            return json.load(f)

    def save(self, folder, cuts, picture=None):
        model = json.loads(json.dumps(self.rp.open_rig(folder)["model"]))
        if cuts is None:
            model.pop("cuts", None)
        else:
            model["cuts"] = cuts
        return self.rp.save_rig(folder, model, picture)

    HERO = "images/scenes/rite/hero_0.png"

    def test_cuts_round_trip(self):
        # (1.4.5) every picture the rig bends is cut: "bones", prepared fills by picture in "fills", pictures left in
        # "skip"; no "picture"
        folder = self.sleeve()
        cuts = {"bones": {"bone3": {}}, "fills": {self.HERO: {"bone3": {"fill": "fill/hero_0/bone3.png", "at": [520, 140]}}},
                "skip": ["images/scenes/rite/red.png"]}
        self.save(folder, cuts)
        skin = self.skin(folder)
        self.assertEqual(skin["cuts"], cuts)
        keys = list(skin)
        self.assertEqual(keys.index("cuts"), keys.index("mesh" if "mesh" in skin else "maps") + 1)
        self.assertEqual(self.rp.open_rig(folder)["model"]["cuts"], cuts)
        before = raw(folder, "skin.json")
        self.save(folder, self.rp.open_rig(folder)["model"]["cuts"])       # unchanged: the file as it was
        self.assertEqual(raw(folder, "skin.json"), before)
        self.save(folder, {"bones": {"bone3": {}}})
        self.assertEqual(self.skin(folder)["cuts"], {"bones": {"bone3": {}}})   # no empty "fills" or "skip"

    def test_open_gives_the_scene(self):
        # (1.4.5) the scene's layers as written, for Cut it out's picture list and Check the rig
        folder = self.sleeve()
        scene = {"format": 1, "skeleton": "skeleton.json", "skin": "skin.json", "files": "images/scenes/rite/",
                 "layers": [{"for": {"file_prefix": "hero_"}, "draw": {"skin": "self"}}]}
        with open(os.path.join(folder, "scene.json"), "w", encoding="utf-8") as f:
            json.dump(scene, f)
        got = self.rp.open_rig(folder)["scene"]
        got.pop("draws")                                         # (part 2) the layers as the Pieces list shows them
        self.assertEqual(got, {"files": "images/scenes/rite/", "images": None, "layers": scene["layers"]})
        os.remove(os.path.join(folder, "scene.json"))
        self.assertIsNone(self.rp.open_rig(folder)["scene"])

    def test_old_cuts_open_in_the_new_form(self):
        # a rig cut by 1.4.0 (one picture, its fills in "bones"): opened as the new form, saved so
        folder = self.sleeve()
        skin = self.skin(folder)
        skin["cuts"] = {"picture": self.HERO, "bones": {"bone3": {"fill": "fill/bone3.png", "at": [520, 140]}}}
        with open(os.path.join(folder, "skin.json"), "w", encoding="utf-8", newline="\n") as f:
            json.dump(skin, f, indent=1)
        model = self.rp.open_rig(folder)["model"]
        self.assertEqual(model["cuts"], {"bones": {"bone3": {}},
                                         "fills": {self.HERO: {"bone3": {"fill": "fill/bone3.png", "at": [520, 140]}}}})
        # the final review: saved with its cuts as they were opened, it keeps 1.4.0's form (no silent switch to
        # every picture, nor to needing kit 1.4.5); once its cuts change, it is written in the new form
        self.save(folder, model["cuts"])
        self.assertEqual(self.skin(folder)["cuts"], skin["cuts"])
        self.save(folder, dict(model["cuts"], skip=["images/scenes/rite/red.png"]))
        self.assertNotIn("picture", self.skin(folder)["cuts"])

    # ---- 1.4.5 part 2: pieces ------------------------------------------------------------------------------------
    PIECES = {"pieces": [{"name": "torso", "shape": "piece/torso.png"},
                         {"name": "bone3", "bone": "bone3",
                          "art": {"images/scenes/rite/hero_0.png": {"file": "art/hero_0/bone3.png", "at": [500, 120]}}},
                         {"name": "glove", "bone": "bone3", "shape": "piece/glove.png"}],
              "fills": {"images/scenes/rite/hero_0.png": {"bone3": {"fill": "fill/hero_0/bone3.png", "at": [520, 140]}}},
              "skip": ["images/scenes/rite/red.png"]}

    def test_pieces_form_round_trip(self):
        folder = self.sleeve()
        self.save(folder, self.PIECES)
        skin = self.skin(folder)
        self.assertEqual(skin["cuts"], self.PIECES)
        keys = list(skin)
        self.assertEqual(keys.index("cuts"), keys.index("mesh" if "mesh" in skin else "maps") + 1)
        self.assertEqual(self.rp.open_rig(folder)["model"]["cuts"], self.PIECES)
        before = raw(folder, "skin.json")
        self.save(folder, self.rp.open_rig(folder)["model"]["cuts"])       # unchanged: the file as it was
        self.assertEqual(raw(folder, "skin.json"), before)
        # pieces the kit would leave out aren't written (a bone the skin doesn't have, the first bone), nor their fills
        cuts = json.loads(json.dumps(self.PIECES))
        cuts["pieces"] += [{"name": "leg", "bone": "nope"}, {"name": "body", "bone": "root"}]
        cuts["fills"][self.HERO]["leg"] = {"fill": "fill/hero_0/leg.png", "at": [1, 2]}
        self.save(folder, cuts)
        self.assertEqual(self.skin(folder)["cuts"], self.PIECES)
        for bad in ({"pieces": {}}, {"pieces": [{"name": "Arm", "bone": "bone3"}]},
                    {"pieces": [{"name": "arm", "bone": "bone3"}, {"name": "arm", "shape": "piece/a.png"}]},
                    {"pieces": [{"name": "arm"}]}, {"pieces": [{"name": "arm", "shape": 3}]},
                    {"pieces": [{"name": "arm", "bone": "bone3", "art": {self.HERO: {"file": "art/a.png"}}}]},
                    {"pieces": [{"name": "arm", "bone": "bone3", "extra": 1}]}):
            with self.subTest(bad):
                with self.assertRaises(ValueError):
                    self.save(folder, bad)

    def test_old_form_kept_until_pieces_change(self):
        # a rig cut by part 1 ("bones"): the model may come back as pieces of its bones; while they equal what it
        # opened, the file keeps part 1's form, byte for byte (it needs no newer kit); a change writes the pieces form
        folder = self.sleeve()
        old = {"bones": {"bone3": {}}, "fills": {self.HERO: {"bone3": {"fill": "fill/hero_0/bone3.png", "at": [520, 140]}}}}
        self.save(folder, old)
        before = raw(folder, "skin.json")
        as_pieces = {"pieces": [{"name": "bone3", "bone": "bone3"}], "fills": old["fills"]}
        self.save(folder, as_pieces)
        self.assertEqual(raw(folder, "skin.json"), before)
        self.save(folder, self.rp.open_rig(folder)["model"]["cuts"])
        self.assertEqual(raw(folder, "skin.json"), before)
        changed = dict(as_pieces, pieces=as_pieces["pieces"] + [{"name": "torso", "shape": "piece/torso.png"}])
        self.save(folder, changed)
        self.assertEqual(self.skin(folder)["cuts"], changed)

    SCENE_TEXT = ('{\r\n  "format": 1,\r\n  "skeleton": "skeleton.json",\r\n  "skin": "skin.json",\r\n'
                  '  "files": "images/scenes/rite/",\r\n  "layers": [\r\n'
                  '    {"for": {"file": "body.png"}, "draw": {"skin": "self"}},\r\n'
                  '    {\r\n      "for": {"file_prefix": "eyes_"},\r\n      "draw": {"ride": "bone3"}\r\n    },\r\n'
                  '    {"for": {"file": "glove.png"}, "draw": {"ride": "bone3"}, "after": "bone3"},\r\n'
                  '    {"for": {"image": "visitor"}, "draw": {"rig": "visitor", "picture": "self"}}\r\n'
                  '  ]\r\n}\r\n')

    def scene_folder(self):
        folder = self.sleeve()
        with open(os.path.join(folder, "scene.json"), "wb") as f:
            f.write(self.SCENE_TEXT.encode("utf-8"))
        return folder

    def save_after(self, folder, after):
        model = json.loads(json.dumps(self.rp.open_rig(folder)["model"]))
        model["sceneAfter"] = after
        return self.rp.save_rig(folder, model)

    def test_after_saved_into_scene_json(self):
        folder = self.scene_folder()
        self.save_after(folder, {"2": "bone3"})                   # as it is: the file untouched
        self.assertEqual(raw(folder, "scene.json"), self.SCENE_TEXT.encode("utf-8"))
        self.save_after(folder, {"1": "torso", "2": "bone3"})     # the eyes placed after the torso
        want = self.SCENE_TEXT.replace('      "draw": {"ride": "bone3"}\r\n    },',
                                       '      "draw": {"ride": "bone3"},\r\n      "after": "torso"\r\n    },')
        self.assertEqual(raw(folder, "scene.json"), want.encode("utf-8"))
        self.save_after(folder, {"0": "bone3", "1": "torso"})      # the glove among the pictures again; the body placed
        want = want.replace(', "after": "bone3"},', '},').replace(
            '{"for": {"file": "body.png"}, "draw": {"skin": "self"}}', '{"for": {"file": "body.png"}, "draw": {"skin": "self"}, "after": "bone3"}')
        self.assertEqual(raw(folder, "scene.json"), want.encode("utf-8"))
        self.save_after(folder, {"2": "bone3"})
        self.assertEqual(raw(folder, "scene.json"), self.SCENE_TEXT.encode("utf-8"))
        self.assertEqual(self.rp.open_rig(folder)["model"]["sceneAfter"], {"2": "bone3"})
        model = json.loads(json.dumps(self.rp.open_rig(folder)["model"]))
        model.pop("sceneAfter")
        self.rp.save_rig(folder, model)                           # none given: scene.json untouched
        self.assertEqual(raw(folder, "scene.json"), self.SCENE_TEXT.encode("utf-8"))
        for bad in ({"9": "torso"}, {"x": "torso"}, {"1": 3}, []):
            with self.subTest(bad):
                with self.assertRaises(ValueError):
                    self.save_after(folder, bad)

    def test_scene_layers_listed(self):
        folder = self.scene_folder()
        draws = self.rp.open_rig(folder)["scene"]["draws"]
        self.assertEqual(draws, [
            {"index": 0, "label": "body.png", "kind": "skin", "after": None, "picture": "images/scenes/rite/body.png"},
            {"index": 1, "label": "eyes_*", "kind": "ride", "after": None, "picture": None},
            {"index": 2, "label": "glove.png", "kind": "ride", "after": "bone3", "picture": "images/scenes/rite/glove.png"},
            {"index": 3, "label": "visitor", "kind": "rig", "after": None, "picture": None}])

    def test_cuts_that_cant_be_go(self):
        # a bone without a circle, the first bone: not written, nor its fills; none left: no "cuts" key; the fill
        # files untouched
        folder = self.sleeve()
        os.makedirs(os.path.join(folder, "fill"))
        with open(os.path.join(folder, "fill", "bone3.png"), "wb") as f:
            f.write(b"png")
        self.save(folder, {"bones": {"bone3": {}, "root": {}, "nope": {}},
                           "fills": {self.HERO: {"nope": {"fill": "fill/hero_0/nope.png", "at": [1, 2]}}}})
        self.assertEqual(self.skin(folder)["cuts"], {"bones": {"bone3": {}}})
        self.save(folder, {"bones": {}})
        self.assertNotIn("cuts", self.skin(folder))
        self.save(folder, {"bones": {"bone3": {}}})
        self.save(folder, None)
        self.assertNotIn("cuts", self.skin(folder))
        self.assertTrue(os.path.isfile(os.path.join(folder, "fill", "bone3.png")))

    def test_cut_entry_shapes(self):
        folder = self.sleeve()
        for bad in ({"bones": {"bone3": {"fill": "fill/bone3.png", "at": [1, 2]}}},        # fills go in "fills" now
                    {"bones": {"bone3": []}}, {"bones": []}, [],
                    {"bones": {"bone3": {}}, "fills": {self.HERO: {"bone3": {"fill": "fill/x.png"}}}},
                    {"bones": {"bone3": {}}, "fills": {self.HERO: {"bone3": {"fill": "", "at": [1, 2]}}}},
                    {"bones": {"bone3": {}}, "fills": []},
                    {"bones": {"bone3": {}}, "skip": "red.png"}, {"bones": {"bone3": {}}, "skip": [1]}):
            with self.subTest(bad):
                with self.assertRaises(ValueError):
                    self.save(folder, bad)

    def test_preview_gives_the_base_its_shader(self):
        # the base of a cut picture draws the skin without the cut bones: the preview says which and gives its shaders
        folder = self.sleeve()
        model = json.loads(json.dumps(self.rp.open_rig(folder)["model"]))
        model["cuts"] = {"bones": {"bone3": {}}}
        model["mapped"] = ["bone3"]
        p = self.rp.preview_rig(folder, model)
        self.assertEqual(p["cut"]["leave_out"], ["bone3"])
        for t in p["tiers"]:
            self.assertEqual(p["cut"]["drawn"][t], [b for b in p["drawn"][t] if b != "bone3"], t)
            self.assertIn(p["cut"]["layouts"][t], p["shaders"], t)
            self.assertEqual(p["cut"]["mapped"][t], [], t)
            self.assertNotEqual(p["cut"]["layouts"][t], p["layouts"][t], t)
        model["cuts"] = None
        self.assertIsNone(self.rp.preview_rig(folder, model)["cut"])
