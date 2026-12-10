"""The Studio's motion recipes (scmk_rig_motion.py): generator terms as data, baked by scrig_core.gen (the code SC
Motion's rig scripts use), and keys in the picture's terms and back. Uses SC Motion's bandit rig where it's there.

    python -I -m unittest discover -s tools/SCModStudio/sidecar/tests
"""
import json
import math
import os
import sys
import unittest

SIDECAR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, SIDECAR)
SCMOTION_RIGS = os.environ.get("SCRIG_SCMOTION_RIGS", r"C:\games\modding\mods\SCMotion\rigs")


def push(amount, lag=0.0):
    return {"kind": "push", "amount": amount, "lag": lag}


def wobble(amount, lag, shift, k, c, gain):
    return {"kind": "wobble", "amount": amount, "lag": lag, "shift": shift, "k": k, "c": c, "gain": gain}


def bandit_recipe():
    # SC Motion's bandit thrust (test_scrig.py's bandit_motion), written as the Studio's terms, numbers as made there
    push_, dx = 20.0, 70
    chest_x = (-0.5 * push_, 0.08)
    return {
        "root": {"x": [push(-0.1 * push_, 0.10)]},
        "pelvis": {"x": [push(-push_, 0.03)], "y": [push(0.15 * push_, 0.03)]},
        "thigh_u": {"turn": [push(-2.5, 0.05)]},
        "thigh_l": {"turn": [push(2.2, 0.05)]},
        "belly": {"x": [push(0.3 * push_, 0.06)]},
        "chest": {"x": [push(*chest_x), push(push_, 0.03), push(-0.3 * push_, 0.06)], "turn": [push(1.0, 0.1)]},
        "breast_u": {"x": [wobble(*chest_x, 0, 180.0, 11.0, 1.6)], "y": [wobble(*chest_x, 0, 180.0, 11.0, 1.1)]},
        "breast_l": {"x": [wobble(*chest_x, 0.02, 180.0, 11.0, 1.6)], "y": [wobble(*chest_x, 0.02, 180.0, 11.0, -0.8)]},
        "lips": {"x": [push(-6.0, 0.02)]},
        "neck": {"x": [push(-0.1 * push_, 0.12)], "turn": [push(3.0, 0.14)]},
        "his": {"x": [push(-dx)]},
    }


class Recipes(unittest.TestCase):
    def setUp(self):
        import scmk_rig_motion
        self.m = scmk_rig_motion

    def test_bandit_recipe_bakes_the_shipped_thrust(self):
        path = os.path.join(SCMOTION_RIGS, "bandit", "skeleton.json")
        if not os.path.isfile(path):
            self.skipTest("SC Motion's rigs aren't here")
        with open(path, encoding="utf-8") as f:
            shipped = json.load(f)["animations"]["thrust"]
        baked = self.m.bake_recipe(bandit_recipe(), 0.8, 16)
        self.assertEqual(json.dumps(baked, indent=1), json.dumps(shipped, indent=1))

    def test_terms_checked(self):
        bad = [([push(5, 3)], "chest x: a lag is a part of a stroke, -1 to 1"),
               ([push(float("nan"))], "chest x: a push's amount is not a number"),
               ([{"kind": "spin", "amount": 1}], 'chest x: "spin" isn\'t a kind of move (push, wobble, pose, trail or points)'),
               ([wobble(5, 0, 0, 0, 11, 1)], "chest x: a wobble's stiffness (k) is above 0"),
               ([{"kind": "points", "points": [[0, 1]]}], "chest x: points need two or more [t, value], t from 0 to 1"),
               ("push", "chest x: its moves are a list")]
        for terms, said in bad:
            with self.subTest(said):
                with self.assertRaises(ValueError) as e:
                    self.m.check_terms(terms, "chest x")
                self.assertEqual(str(e.exception), said)
        self.m.check_terms([push(5, 0.25), wobble(5, 0.1, 0.02, 180, 11, 1.2)], "chest x")

    def test_unstable_springs_refused(self):
        # gen.spring steps 240 times a stroke: too stiff or too damped for the step, it swings without end
        for terms, stroke in (([wobble(10, 0, 0, 180, 700, 1)], 0.8), ([wobble(10, 0, 0, 180, 11, 1)], 25),
                              ([wobble(10, 0, 0, 4e5, 11, 1)], 0.8)):
            with self.subTest(stroke=stroke):
                with self.assertRaises(ValueError) as e:
                    self.m.check_terms(terms, "chest x", stroke)
                self.assertTrue(str(e.exception).startswith("chest x: this wobble's spring can't settle at a "))
        self.m.check_terms([wobble(10, 0, 0, 180, 11, 1)], "chest x", 0.8)
        with self.assertRaises(ValueError):
            self.m.bake_recipe({"a": {"x": [wobble(10, 0, 0, 180, 700, 1)]}}, 0.8, 16)

    def test_every_term_loops(self):
        # pushes ease back, points wrap round from the last to the first, a wobble's spring is one steady stroke: a
        # recipe always bakes as a loop, even points that end away from where they start
        baked = self.m.bake_recipe({"a": {"x": [{"kind": "points", "points": [[0, 0], [0.5, 10], [0.9, 7]]}],
                                          "y": [wobble(8, 0.1, 0.02, 40, 0.5, 2)], "turn": [push(3, 0.4)]}}, 0.8, 16)
        for kind, fields in (("translate", ("x", "y")), ("rotate", ("value",))):
            keys = baked["bones"]["a"][kind]
            for f in fields:
                self.assertEqual(keys[-1][f], keys[0][f])

    def test_pose_bakes_both_sides(self):
        # step 1.3 B: a pose move, up at the deepest moment (half way), down at the loop's start, the drawing between
        pose = {"kind": "pose", "up": 20, "down": -10, "lag": 0}
        rot = {k["time"]: k["value"] for k in self.m.bake_recipe({"a": {"turn": [pose]}}, 0.8, 16)["bones"]["a"]["rotate"]}
        pushed = {k["time"]: k["value"] for k in
                  self.m.bake_recipe({"a": {"turn": [push(20)]}}, 0.8, 16)["bones"]["a"]["rotate"]}
        self.assertAlmostEqual(rot[0.4], pushed[0.4])                     # up, signed as a turn push bakes it
        self.assertAlmostEqual(rot[0.0], pushed[0.4] * -10 / 20)          # down: -10 clockwise
        self.assertAlmostEqual(rot[0.2], 0, places=6)
        self.assertAlmostEqual(rot[0.6], 0, places=6)

    def test_pose_eases_out_of_the_drawing(self):
        # squared: it leaves the drawn pose gently on both sides, even with nothing on the other side
        f = self.m.channel([{"kind": "pose", "up": 30, "down": 0, "lag": 0}], 0.8)
        # a hundredth of a stroke from the drawing: under 1% of the way (a curve not squared is about 6% there)
        self.assertLess(abs(f(0.26)), 0.01 * 30)
        self.assertLess(abs(f(0.74)), 0.01 * 30)
        self.assertEqual(f(0.0), 0)
        self.assertAlmostEqual(f(0.5), 30)

    def test_pose_checked(self):
        for bad, said in (({"kind": "pose", "up": 1, "lag": 0}, "a turn: a pose's down is not a number"),
                          ({"kind": "pose", "up": "x", "down": 0, "lag": 0}, "a turn: a pose's up is not a number")):
            with self.assertRaises(ValueError) as e:
                self.m.check_terms([bad], "a turn")
            self.assertEqual(str(e.exception), said)
        with self.assertRaises(ValueError):                              # too far for a picture
            self.m.bake_recipe({"a": {"turn": [{"kind": "pose", "up": 1e6, "down": 0, "lag": 0}]}}, 0.8, 16)

    # ---- Trail (1.3 C): a child's turn following its parent's a little late, swinging past ----------------------
    TRAIL = {"kind": "trail", "k": 180, "c": 11, "gain": 1}
    PARENTS = {"root": None, "arm": "root", "sleeve": "arm"}

    def world(self, recipe, stroke=0.8, per=64):
        rot = self.m.bake_recipe(recipe, stroke, per, parents=self.PARENTS)["bones"]
        arm = [k["value"] for k in rot["arm"]["rotate"]]
        sleeve = [a + k["value"] for a, k in zip(arm, rot["sleeve"]["rotate"])]
        return arm[:-1], sleeve[:-1]                     # one loop (the last key is the first again)

    def test_trail_lags_and_swings_past(self):
        arm, sleeve = self.world({"arm": {"turn": [push(30)]}, "sleeve": {"turn": [dict(self.TRAIL)]}})
        n = len(arm)
        lag = (sleeve.index(max(sleeve)) - arm.index(max(arm))) % n
        self.assertGreaterEqual(lag / float(n), 0.03)                   # its furthest at least 3% of a stroke later
        self.assertLess(lag / float(n), 0.5)
        self.assertLess(min(sleeve), min(arm) - 0.02 * 30)               # past where the arm leaves it

    def test_trail_follows_a_pose(self):
        pose = {"kind": "pose", "up": 25, "down": -15, "lag": 0}
        arm, sleeve = self.world({"arm": {"turn": [pose]}, "sleeve": {"turn": [dict(self.TRAIL)]}})
        n = len(arm)
        for pick in (max, min):
            lag = (sleeve.index(pick(sleeve)) - arm.index(pick(arm))) % n
            self.assertTrue(0 < lag < n / 2, (pick.__name__, lag))

    def test_trail_refused(self):
        trail = dict(self.TRAIL)
        for recipe, said in (({"root": {"turn": [trail]}}, "root holds the rest: it has no parent to trail."),
                             ({"arm": {"x": [push(5)]}, "sleeve": {"turn": [trail]}},
                              "arm doesn't turn here, so sleeve has nothing to trail."),
                             ({"sleeve": {"turn": [trail]}}, "arm doesn't turn here, so sleeve has nothing to trail."),
                             ({"arm": {"turn": [push(5)]}, "sleeve": {"x": [trail]}},
                              "sleeve x: a trail only turns: put it on turn")):
            with self.assertRaises(ValueError) as e:
                self.m.bake_recipe(recipe, 0.8, 16, parents=self.PARENTS)
            self.assertEqual(str(e.exception), said)
        with self.assertRaises(ValueError) as e:                         # a spring that can't settle
            self.m.bake_recipe({"arm": {"turn": [push(5)]}, "sleeve": {"turn": [dict(trail, k=1e6)]}}, 0.8, 16,
                               parents=self.PARENTS)
        self.assertIn("can't settle", str(e.exception))

    def test_parents_change_no_old_recipe(self):
        parents = {b: None for b in bandit_recipe()}
        self.assertEqual(self.m.bake_recipe(bandit_recipe(), 0.8, 16, parents=parents),
                         self.m.bake_recipe(bandit_recipe(), 0.8, 16))

    def test_channel_shapes(self):
        # no terms: zero (y bakes as -0.0, as the scripts'); one term: itself (not 0.0 + it)
        baked = self.m.bake_recipe({"a": {"x": [push(-0.0)]}}, 0.8, 4)
        self.assertEqual(json.dumps(baked["bones"]["a"]["translate"][1]), '{"time": 0.2, "x": -0.0, "y": -0.0}')
        f = self.m.channel([push(2, 0), push(3, 0.25)], 0.8)
        self.assertAlmostEqual(f(0.5), 2 + 3 * (0.5 - 0.5 * math.cos(2 * math.pi * 0.25)))

    def test_keys_both_ways(self):
        anim = {"bones": {"a": {"translate": [{"time": 0, "x": 1.5, "y": -0.0}, {"time": 0.4, "x": 2, "y": 3}],
                                "rotate": [{"time": 0, "value": 10, "curve": "stepped"}, {"time": 0.4, "value": -5}],
                                "scale": [{"time": 0}]}}}
        pic = self.m.to_picture(anim)
        self.assertEqual(pic["a"]["translate"][1], {"time": 0.4, "x": 2, "y": -3, "stepped": False})
        self.assertEqual(pic["a"]["rotate"][0], {"time": 0, "turn": -10, "stepped": True})
        back = self.m.from_picture(json.loads(json.dumps(pic)), anim)
        self.assertEqual(json.dumps(back), json.dumps(anim))                  # unchanged keys keep their dicts
        pic["a"]["translate"][1]["x"] = 4
        back = self.m.from_picture(pic, anim)
        self.assertEqual(back["bones"]["a"]["translate"][1], {"time": 0.4, "x": 4, "y": 3})
        self.assertIs(back["bones"]["a"]["translate"][0], anim["bones"]["a"]["translate"][0])
        self.assertEqual(back["bones"]["a"]["scale"], [{"time": 0}])           # what the Studio doesn't edit stays


if __name__ == "__main__":
    unittest.main()
