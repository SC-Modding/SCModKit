"""The Studio's rig import and export (scmk_rig_project.import_rig, export_rig): a rig folder or a Spine skeleton in,
the kit's files out (nothing of the Studio's own), copied byte for byte. Uses copies of SC Motion's rigs.

    python -I -m unittest discover -s tools/SCModStudio/sidecar/tests
"""
import json
import os
import shutil
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
from test_rig_project import Rigs, raw  # noqa: E402

BANDIT_FILES = ["fold_line.png", "fold_mask.png", "scene.json", "skeleton.json", "skin.json"]


def spine_sample(n_bones=30):
    # a Spine 4.1 export as the kit meets it: a header, rotations, a scale, slots, skins, a bezier curve, 30 bones
    bones = [{"name": "root"}]
    for i in range(1, n_bones):
        b = {"name": "b{}".format(i), "parent": "root" if i < 3 else "b{}".format(i - 1), "x": 12.5, "y": -4,
             "length": 40}
        if i % 5 == 0:
            b["rotation"] = 15 * i
        bones.append(b)
    bones[7]["scaleX"] = 1.2
    return {
        "skeleton": {"hash": "x", "spine": "4.1.24", "x": -400, "y": -300, "width": 800, "height": 600},
        "bones": bones,
        "slots": [{"name": "body", "bone": "root", "attachment": "body"}],
        "skins": [{"name": "default", "attachments": {"body": {"body": {"width": 800, "height": 600}}}}],
        "animations": {"move": {"bones": {
            "b1": {"rotate": [{"value": 0}, {"time": 0.4, "value": 12, "curve": [0.25, 0, 0.75, 1]}, {"time": 0.8}],
                   "translate": [{"time": 0, "x": 0}, {"time": 0.4, "x": 6, "y": 2}, {"time": 0.8, "x": 0}]},
        }}},
    }


class RigIO(Rigs):
    def test_bandit_imported_and_exported(self):
        src = self.copy("bandit")
        p, e = os.path.join(self.tmp, "P"), os.path.join(self.tmp, "E")
        self.assertEqual(self.rp.import_rig(src, p, None, None)["notes"], [])
        self.assertEqual(self.rp.open_rig(p)["errors"], [])
        self.assertEqual(self.rp.export_rig(p, e)["written"], BANDIT_FILES)
        self.assertEqual(sorted(os.listdir(e)), BANDIT_FILES)
        for n in BANDIT_FILES:
            self.assertEqual(raw(e, n), raw(src, n), n)

    def test_spine_import(self):
        spine = os.path.join(self.tmp, "hero.json")
        with open(spine, "w", encoding="utf-8") as f:
            json.dump(spine_sample(), f, indent=2)
        folder = os.path.join(self.tmp, "Hero")
        notes = self.rp.import_rig(spine, folder, {"game": "images/x.png"}, [800, 600])["notes"]
        self.assertEqual(raw(folder, "skeleton.json"), raw(self.tmp, "hero.json"))          # the file as it is
        skin = json.loads(raw(folder, "skin.json"))
        self.assertEqual(skin["size"], [800, 600])
        self.assertEqual(len(skin["skin"]), 24)
        self.assertEqual(skin["skin"]["root"], [400, 300, 800])
        self.assertEqual(skin["skin"]["b1"][2], 80)
        said = " | ".join(notes)
        for part in ("6 bones have no reach circle", "scale", "slots and skins", "bezier", "picture's centre"):
            self.assertIn(part, said)
        o = self.rp.open_rig(folder)
        self.assertEqual(o["errors"], [])
        self.assertEqual(o["picture"], {"game": "images/x.png"})
        self.assertIn("scale", o["model"]["locked"])
        with self.assertRaises(ValueError):
            self.rp.import_rig(spine, folder, {"game": "images/x.png"}, [800, 600])       # a rig is there already

    def test_export_refusals(self):
        src = self.copy("bandit")
        e = os.path.join(self.tmp, "E")
        os.makedirs(e)
        with open(os.path.join(e, "mine.txt"), "w") as f:
            f.write("mine")
        with self.assertRaises(ValueError) as x:
            self.rp.export_rig(src, e)
        self.assertIn("has files", str(x.exception))
        self.assertEqual(os.listdir(e), ["mine.txt"])
        os.remove(os.path.join(src, "fold_line.png"))
        with self.assertRaises(ValueError) as x:
            self.rp.export_rig(src, os.path.join(self.tmp, "E2"))
        self.assertEqual(str(x.exception), "fold_line.png is named in scene.json but isn't in the rig folder")
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "E2")))
        big = self.copy("robber")
        sk, skin = json.loads(raw(big, "skeleton.json")), json.loads(raw(big, "skin.json"))
        for i in range(25 - len(skin["skin"])):
            sk["bones"].append({"name": "extra{}".format(i), "parent": "root"})
            skin["skin"]["extra{}".format(i)] = [10, 10, 5]
        for n, d in (("skeleton.json", sk), ("skin.json", skin)):
            with open(os.path.join(big, n), "w", encoding="utf-8") as f:
                json.dump(d, f)
        with self.assertRaises(ValueError) as x:
            self.rp.export_rig(big, os.path.join(self.tmp, "E3"))
        self.assertEqual(str(x.exception), "The kit says the skin has 25 bones, 24 at most: fix it before exporting")
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "E3")))

    def test_export_leaves_out_the_studio_s_files(self):
        src = self.copy("bandit")
        for n in ("studio.json", "motion.json", "masks.json"):
            with open(os.path.join(src, n), "w", encoding="utf-8") as f:
                f.write('{"format": 1}')
        e = os.path.join(self.tmp, "E")
        self.rp.export_rig(src, e)
        self.assertEqual(sorted(os.listdir(e)), BANDIT_FILES)

    def test_import_into_a_folder_with_files_refused(self):
        # a folder that has the modder's files: nothing of theirs is written over (as export, an empty or new folder)
        src = self.copy("bandit")
        p = os.path.join(self.tmp, "P")
        os.makedirs(p)
        with open(os.path.join(p, "scene.json"), "w", encoding="utf-8") as f:
            f.write("mine")
        for source, picture, size in ((src, None, None), (os.path.join(src, "skeleton.json"), {"game": "images/x.png"}, [800, 600])):
            with self.assertRaises(ValueError) as x:
                self.rp.import_rig(source, p, picture, size)
            self.assertIn("has files", str(x.exception))
            self.assertEqual(os.listdir(p), ["scene.json"])
            self.assertEqual(raw(p, "scene.json"), b"mine")

    def test_import_a_folder_with_a_picture(self):
        src = self.copy("robber")
        p = os.path.join(self.tmp, "P")
        self.rp.import_rig(src, p, {"game": "images/scenes/x.png"}, None)
        self.assertEqual(json.loads(raw(p, "studio.json")), {"format": 1, "picture": {"game": "images/scenes/x.png"}})
        for n in os.listdir(src):
            self.assertEqual(raw(p, n), raw(src, n), n)


if __name__ == "__main__":
    unittest.main()
