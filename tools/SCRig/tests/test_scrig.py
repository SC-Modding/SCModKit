"""SCRig, the rig core library (scrig_core): tests.

    python -I tools/SCRig/tests/test_scrig.py            the pure parts (kitmath, gen, rigfile)
    <ComfyUI>/python_embeded/python.exe -I tools/SCRig/tests/test_scrig.py      all of it (masks need numpy, Pillow,
                                                                                 OpenCV)

Tests that need SC Motion's bandit rig, its script or the game's pictures are skipped where those aren't there:
    SCRIG_BANDIT        SC Motion's rigs/bandit folder (next to the kit's repo, ../SCMotion/rigs/bandit, if not set)
    SCRIG_RIG_BANDIT    SC Motion's rig_bandit.py (../../tools/SCMotion/rig_bandit.py from the kit's repo, if not set)
    SCRIG_GAME_BANDIT   the folder of the bandit scene's pictures in an extracted copy of the game (no default)"""
import importlib
import json
import os
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIG = os.path.dirname(HERE)
KIT_REPO = os.path.dirname(os.path.dirname(SCRIG))
sys.path.insert(0, SCRIG)
sys.path.insert(0, os.path.join(KIT_REPO, "tests"))

BANDIT = os.environ.get("SCRIG_BANDIT") or os.path.join(os.path.dirname(KIT_REPO), "SCMotion", "rigs", "bandit")
HAVE_BANDIT = os.path.isfile(os.path.join(BANDIT, "skeleton.json"))


def bandit_json(name):
    with open(os.path.join(BANDIT, name), encoding="utf-8") as f:
        return json.load(f)


def kit_rig(skeleton, skin, tier):
    # the kit's own rig, as the game runs it (the kit's fake Ren'Py from tests/test_kit.py)
    import test_kit
    t = test_kit.Rig()
    k, motion = t.kit(skeleton=skeleton, skin=skin)
    k["persistent"].scmk_g_quality = tier
    return k, motion.rig("rig/skeleton.json", "rig/skin.json")


class KitMath(unittest.TestCase):
    def test_kitmath_up_to_date(self):
        # Review Focus 1: kitmath.py is the kit's rig maths, generated: a change in the kit not regenerated fails here
        import gen_kitmath
        with open(os.path.join(SCRIG, "scrig_core", "kitmath.py"), encoding="utf-8", newline="") as f:
            shipped = f.read()
        self.assertEqual(gen_kitmath.build(), shipped, "run python -I tools/SCRig/gen_kitmath.py")

    @unittest.skipUnless(HAVE_BANDIT, "SC Motion's bandit rig is not here")
    def test_parity_with_the_kit(self):
        from scrig_core import kitmath
        skeleton, skin = bandit_json("skeleton.json"), bandit_json("skin.json")
        for tier in ("high", "extreme", "light"):
            k, theirs = kit_rig(skeleton, skin, tier)
            kitmath.set_tier(tier)
            mine = kitmath.Rig(skeleton, skin)
            clock = [100.0]
            theirs.spring_time = mine.spring_time = lambda: clock[0]
            for i in range(48):
                t = i * theirs.duration / 48.0
                clock[0] += 1 / 60.0
                for samples in (240, None):
                    a, b = theirs.pose(t, samples=samples), mine.pose(t, samples=samples)
                    self.assertEqual(sorted(a), sorted(b))
                    for bone in a:
                        for x, y in zip(a[bone], b[bone]):
                            self.assertAlmostEqual(x, y, delta=1e-6, msg=(tier, t, samples, bone))
                for x, y in ((100, 100), (640, 500), (1580, 580), (1652, 612), (1070, 370), (965, 615),
                             (1900, 1000), (0, 0), (670, 290), (1200, 540)):
                    pa, pb = theirs.at(a, x, y), mine.at(b, x, y)
                    self.assertAlmostEqual(pa[0], pb[0], delta=1e-6)
                    self.assertAlmostEqual(pa[1], pb[1], delta=1e-6)
            for name in ("light", "medium", "high", "ultra", "extreme"):
                self.assertEqual([b[0] for b in theirs.drawn_skin(name)], [b[0] for b in mine.drawn_skin(name)])
            self.assertEqual(theirs.deep, mine.deep)
        kitmath.set_tier("high")

    def test_skin_shader_text(self):
        # the kit's skin shader as text (SC Mod Studio's preview runs it): its variables and its vertex code
        from scrig_core import kitmath
        var, code = kitmath._scmk_rig_skin_shader(2)
        self.assertIsInstance(var, str)
        self.assertIn("uniform vec4 u_c1;", var)
        self.assertIn("u_c1", code)
        self.assertIn("smoothstep", code)

    def test_dab_shader_text(self):
        # 1.3 C: no dabs, the text as before; dabs added to their bone's pull, bone 0's lines untouched
        from scrig_core import kitmath
        plain = kitmath._scmk_rig_skin_shader(2)
        self.assertEqual(kitmath._scmk_rig_skin_shader(2, (0, 0)), plain)
        var, code = kitmath._scmk_rig_skin_shader(2, (0, 2))
        self.assertIn("uniform vec4 u_d0;", var)
        self.assertIn("uniform vec4 u_d1;", var)
        self.assertNotIn("u_d2", var)
        self.assertLess(code.index("u_c1"), code.index("u_d0"))
        self.assertLess(code.index("u_d1"), code.index("acc += w * (mat2(u_m1"))
        self.assertEqual(code[:code.index("u_c1")], plain[1][:plain[1].index("u_c1")])
        self.assertEqual(kitmath._scmk_rig_shader_name(2), "scmk.rig.skin2")
        self.assertEqual(kitmath._scmk_rig_shader_name((0, 0)), "scmk.rig.skin2")
        self.assertEqual(kitmath._scmk_rig_shader_name((0, 2)), "scmk.rig.skin2_d0_2")

    def _many(self, n):
        # n bones in a row under the root, each with a circle
        bones = [{"name": "root"}] + [{"name": "b{}".format(i), "parent": "root", "x": 10 * i} for i in range(1, n)]
        skeleton = {"bones": bones, "animations": {"still": {"bones": {}}}}
        skin = {"size": [400, 200], "skin": {b["name"]: [200 + 10 * i, 100, 30] for i, b in enumerate(bones)}}
        return skeleton, skin

    def test_dabs_capped_at_32(self):
        from scrig_core import kitmath
        skeleton, skin = self._many(6)
        dab = [[100, 100, 10, 1]]
        skin["dabs"] = {"b{}".format(i): dab * 8 for i in range(1, 5)}
        kitmath.Rig(skeleton, skin)                                  # 32: fine
        skin["dabs"]["b5"] = dab
        with self.assertRaises(ValueError) as e:                     # 33
            kitmath.Rig(skeleton, skin)
        self.assertIn("32", str(e.exception))

    def test_tier_leaves_out_dabs_with_their_bone(self):
        from scrig_core import kitmath
        skeleton, skin = self._many(8)
        skin["dabs"] = {"b7": [[300, 100, 20, 20]]}
        rig = kitmath.Rig(skeleton, skin)
        self.assertEqual(rig.dab_layout(rig.drawn_skin("high")), (0,) * 7 + (1,))
        self.assertEqual(rig.dab_layout(rig.drawn_skin("light")), (0,) * 6)

    def test_dab_parity_with_the_kit(self):
        from scrig_core import kitmath
        skeleton = {"bones": [{"name": "root"}, {"name": "arm", "parent": "root", "x": 100}],
                    "animations": {"move": {"bones": {"arm": {"rotate": [{"time": 0, "value": 0},
                                                                         {"time": 1, "value": 40},
                                                                         {"time": 2, "value": 0}]}}}}}
        skin = {"size": [400, 200], "skin": {"root": [200, 100, 300], "arm": [300, 100, 40]},
                "dabs": {"arm": [[330, 60, 30, 20], [360, 120, 25, 8]]}}
        k, theirs = kit_rig(skeleton, skin, "high")
        kitmath.set_tier("high")
        mine = kitmath.Rig(skeleton, skin)
        a, b = theirs.pose(1), mine.pose(1)
        for x, y in ((330, 60), (360, 120), (250, 100), (10, 10)):
            pa, pb = theirs.at(a, x, y), mine.at(b, x, y)
            self.assertAlmostEqual(pa[0], pb[0], delta=1e-6)
            self.assertAlmostEqual(pa[1], pb[1], delta=1e-6)

    def test_map_shader_text(self):
        # 1.3 D: no mapped bones, the text as part C; a mapped bone's pull from its attribute, its circle not declared
        from scrig_core import kitmath
        self.assertEqual(kitmath._scmk_rig_skin_shader(2, (0, 0), ()), kitmath._scmk_rig_skin_shader(2))
        var, code = kitmath._scmk_rig_skin_shader(2, (0, 0), (1,))
        self.assertIn("attribute vec4 a_m0;", var)
        self.assertNotIn("u_c1", var + code)
        self.assertIn("w = a_m0.x * 20.0;", code)
        self.assertEqual(kitmath._scmk_rig_shader_name((0, 2), (1,)), "scmk.rig.skin2_d0_2_m1")

    def test_map_parity_with_the_kit(self):
        import base64
        from scrig_core import kitmath
        skeleton = {"bones": [{"name": "root"}, {"name": "arm", "parent": "root", "x": 100}],
                    "animations": {"move": {"bones": {"arm": {"rotate": [{"time": 0, "value": 0},
                                                                         {"time": 1, "value": 40},
                                                                         {"time": 2, "value": 0}]}}}}}
        skin = {"size": [400, 200], "skin": {"root": [200, 100, 300], "arm": [300, 100, 40]}, "maps": "maps.json"}
        values = bytes((i * 7 + j * 3) % 256 for j in range(37) for i in range(65))
        data = {"format": 1, "size": [400, 200], "grids": {"65x37": {"arm": base64.b64encode(values).decode()}}}
        k, theirs = kit_rig(skeleton, skin, "high")
        self.assertEqual(theirs.set_maps(data), "")
        kitmath.set_tier("high")
        mine = kitmath.Rig(skeleton, skin)
        self.assertEqual(mine.set_maps(data), "")
        a, b = theirs.pose(1), mine.pose(1)
        for x, y in ((330, 60), (0, 0), (400, 200), (123.4, 77.7)):
            pa, pb = theirs.at(a, x, y), mine.at(b, x, y)
            self.assertAlmostEqual(pa[0], pb[0], delta=1e-6)
            self.assertAlmostEqual(pa[1], pb[1], delta=1e-6)

    # ---- the mesh step: a mesh a tier from mesh.json --------------------------------------------------------------
    @staticmethod
    def _mesh(bones, values, size=(400, 200)):
        import base64, struct
        w, h = size
        pts = [(0, 0), (w, 0), (w, h), (0, h), (w / 2.0, h / 2.0)]
        tris = [(4, 0, 1), (4, 1, 2), (4, 2, 3), (4, 3, 0)]
        one = {"points": base64.b64encode(struct.pack("<10H", *[int(round(c * 8)) for p in pts for c in p])).decode(),
               "triangles": base64.b64encode(struct.pack("<12H", *[i for t in tris for i in t])).decode(), "index": 16,
               "bones": list(bones), "values": {b: base64.b64encode(bytes(values)).decode() for b in bones}}
        return {"format": 1, "size": [w, h], "tiers": {t: dict(one) for t in ("light", "medium", "high", "ultra", "extreme")}}

    def _arm(self):
        skeleton = {"bones": [{"name": "root"}, {"name": "arm", "parent": "root", "x": 100}],
                    "animations": {"move": {"bones": {"arm": {"rotate": [{"time": 0, "value": 0},
                                                                         {"time": 1, "value": 40},
                                                                         {"time": 2, "value": 0}]}}}}}
        skin = {"size": [400, 200], "skin": {"root": [200, 100, 300], "arm": [300, 100, 40]}, "mesh": "mesh.json"}
        return skeleton, skin

    def test_mesh_read_and_refused(self):
        from scrig_core import kitmath
        skeleton, skin = self._arm()
        rig = kitmath.Rig(skeleton, skin)
        self.assertEqual(rig.mesh_file, "mesh.json")
        self.assertEqual(rig.set_mesh(self._mesh(["arm"], [255, 0, 0, 255, 128])), "")
        self.assertEqual(len(rig.meshes["high"][0]), 5)
        bad = [self._mesh(["arm"], [255, 0, 0, 255, 128], size=(800, 200)), self._mesh(["leg"], [0] * 5),
               self._mesh(["arm"], [0] * 4), {"format": 2}, "nothing"]
        many = self._mesh(["arm"], [0] * 5)
        many["tiers"]["high"]["bones"] = ["arm"] * 17
        cut = self._mesh(["arm"], [0] * 5)
        cut["tiers"]["high"]["points"] = cut["tiers"]["high"]["points"][:12]
        outside = self._mesh(["arm"], [0] * 5)
        import base64, struct
        outside["tiers"]["high"]["triangles"] = base64.b64encode(struct.pack("<3H", 0, 1, 9)).decode()
        empty = self._mesh(["arm"], [0] * 5)
        empty["tiers"]["high"]["triangles"] = ""
        holed = self._mesh(["arm"], [0] * 5)                 # one triangle of four gone: a quarter of the picture uncovered
        holed["tiers"]["high"]["triangles"] = base64.b64encode(struct.pack("<9H", 4, 0, 1, 4, 1, 2, 4, 2, 3)).decode()
        huge = self._mesh(["arm"], [0] * 5)
        huge["tiers"]["high"]["points"] = base64.b64encode(bytes(4 * 65536)).decode()
        for data in bad + [many, cut, outside, empty, holed, huge]:
            rig = kitmath.Rig(skeleton, skin)
            self.assertNotEqual(rig.set_mesh(data), "", str(data)[:60])
            self.assertEqual(rig.meshes, {})

    def test_mesh_value_from_its_triangle(self):
        # straight between the triangle's three points (barycentric), exactly the point's value at a point
        from scrig_core import kitmath
        skeleton, skin = self._arm()
        rig = kitmath.Rig(skeleton, skin)
        rig.set_mesh(self._mesh(["arm"], [255, 0, 0, 255, 128]))
        self.assertAlmostEqual(rig.mesh_value("high", "arm", 0, 0), 20.0)
        self.assertAlmostEqual(rig.mesh_value("high", "arm", 200, 100), 128 / 255.0 * 20.0)
        # (100, 40) in the top triangle (centre, (0,0), (400,0)): weights from its corners
        x, y = 100.0, 40.0
        a, b, c = (200.0, 100.0), (0.0, 0.0), (400.0, 0.0)
        den = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
        la = ((b[1] - c[1]) * (x - c[0]) + (c[0] - b[0]) * (y - c[1])) / den
        lb = ((c[1] - a[1]) * (x - c[0]) + (a[0] - c[0]) * (y - c[1])) / den
        lc = 1 - la - lb
        self.assertAlmostEqual(rig.mesh_value("high", "arm", x, y), (la * 128 + lb * 255 + lc * 0) / 255.0 * 20.0)

    def test_mesh_parity_with_the_kit(self):
        from scrig_core import kitmath
        skeleton, skin = self._arm()
        data = self._mesh(["arm"], [255, 0, 0, 255, 128])
        for tier in ("light", "high"):
            k, theirs = kit_rig(skeleton, skin, tier)
            self.assertEqual(theirs.set_mesh(data), "")
            kitmath.set_tier(tier)
            mine = kitmath.Rig(skeleton, skin)
            mine.set_mesh(data)
            a, b = theirs.pose(1), mine.pose(1)
            for x, y in ((330, 60), (0, 0), (400, 200), (123.4, 77.7), (200, 100)):
                pa, pb = theirs.at(a, x, y), mine.at(b, x, y)
                self.assertAlmostEqual(pa[0], pb[0], delta=1e-6)
                self.assertAlmostEqual(pa[1], pb[1], delta=1e-6)
        kitmath.set_tier("high")

    def test_mesh_tier_drops_bones(self):
        # Light draws 6 bones: the mesh's values for the bones it leaves out aren't laid out
        from scrig_core import kitmath
        skeleton, skin = self._many(8)
        skin["mesh"] = "mesh.json"
        rig = kitmath.Rig(skeleton, skin)
        names = ["b{}".format(i) for i in range(1, 8)]
        self.assertEqual(rig.set_mesh(self._mesh(names, [10] * 5)), "")
        self.assertEqual(rig.mesh_layout(rig.drawn_skin("light"), "light"), tuple(range(1, 6)))
        self.assertEqual(rig.mesh_layout(rig.drawn_skin("high"), "high"), tuple(range(1, 8)))

    def test_set_tier(self):
        from scrig_core import kitmath
        with self.assertRaises(ValueError):
            kitmath.set_tier("nonsense")
        kitmath.set_tier("light")
        self.assertEqual(kitmath.knobs()["rate"], 20)
        kitmath.set_tier("high")
        self.assertEqual(sorted(kitmath.TIER_KNOBS), sorted(["light", "medium", "high", "ultra", "extreme"]))

    def test_pure_modules_import_without_numpy(self):
        # Review Focus 5: the pure modules import where numpy isn't (system Python, the Studio's sidecar)
        code = ("import sys; sys.modules['numpy'] = None; sys.path.insert(0, {!r}); "
                "import importlib; [importlib.import_module('scrig_core.' + m) for m in {!r}]").format(SCRIG, PURE)
        r = subprocess.run([sys.executable, "-I", "-c", code], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)


def bandit_motion(gen):
    # the bandit's stroke (Battle: Vaginal Sex), as the spike tools/GalleryMotion/interp_test/skel_bandit.py made it:
    # each bone's local move (dx, dy, degrees) in the picture's pixels, y down, a stroke of 0.8 s
    push_, dx = 20.0, 70
    chest_x = gen.push(-0.5 * push_, 0.08)
    spr_u = gen.spring(chest_x, 180.0, 11.0, 0.8)
    spr_l = gen.spring(gen.shift(chest_x, 0.02), 180.0, 11.0, 0.8)
    z = gen.zero
    return {
        "root": (gen.push(-0.1 * push_, 0.10), z, z),
        "pelvis": (gen.push(-push_, 0.03), gen.push(0.15 * push_, 0.03), z),
        "thigh_u": (z, z, gen.push(-2.5, 0.05)),
        "thigh_l": (z, z, gen.push(2.2, 0.05)),
        "belly": (gen.push(0.3 * push_, 0.06), z, z),
        "chest": (gen.add(chest_x, gen.push(push_, 0.03), gen.push(-0.3 * push_, 0.06)), z, gen.push(1.0, 0.1)),
        "breast_u": (gen.scale(gen.sub(spr_u, chest_x), 1.6), gen.scale(gen.sub(spr_u, chest_x), 1.1), z),
        "breast_l": (gen.scale(gen.sub(spr_l, chest_x), 1.6), gen.scale(gen.sub(spr_l, chest_x), -0.8), z),
        "lips": (gen.push(-6.0, 0.02), z, z),
        "neck": (gen.push(-0.1 * push_, 0.12), z, gen.push(3.0, 0.14)),
        "his": (gen.push(-dx), z, z),
    }


class Gen(unittest.TestCase):
    @unittest.skipUnless(HAVE_BANDIT, "SC Motion's bandit rig is not here")
    def test_bandit_keys_from_generators(self):
        from scrig_core import gen
        baked = gen.bake(bandit_motion(gen), 0.8, keys=16)
        shipped = bandit_json("skeleton.json")["animations"]["thrust"]
        self.assertEqual(json.dumps(baked, indent=1), json.dumps(shipped, indent=1))

    def test_loop_seam(self):
        # Review Focus 4: every baked track ends on its first key's value, so the kit's smooth keys wrap round it
        from scrig_core import gen
        baked = gen.bake({"a": (gen.push(5.0, 0.3), gen.manual([(0, 0), (0.4, 3), (0.7, -1)]), gen.push(2.0))},
                         0.8, keys=7)
        for kind, fields in (("translate", ("x", "y")), ("rotate", ("value",))):
            keys = baked["bones"]["a"][kind]
            self.assertEqual(keys[0]["time"], 0.0)
            self.assertEqual(keys[-1]["time"], 0.8)
            for f in fields:
                self.assertEqual(keys[-1][f], keys[0][f])

    def test_manual_keys(self):
        from scrig_core import gen
        m = gen.manual([(0.0, 0.0), (0.5, 10.0), (0.75, -2.0)])
        self.assertAlmostEqual(m(0.25), 5.0)
        self.assertAlmostEqual(m(0.625), 4.0)
        self.assertAlmostEqual(m(0.875), -1.0)                    # back to the first point across the loop
        self.assertAlmostEqual(m(1.25), 5.0)
        with self.assertRaises(ValueError):
            gen.manual([(0.5, 1.0)])

    def test_spring_steady_state(self):
        # the spike's damped spring: a still target gives the target; a moving one lags and overshoots, the same every
        # stroke (steady state)
        from scrig_core import gen
        self.assertAlmostEqual(gen.spring(lambda t: 3.0, 180.0, 11.0, 0.8)(0.3), 3.0, delta=1e-5)   # 4 strokes in
        s = gen.spring(gen.push(10.0), 180.0, 11.0, 0.8)
        self.assertEqual(s(0.1), s(1.1))
        self.assertGreater(max(s(i / 240.0) for i in range(240)), 10.0)

    def test_ease(self):
        from scrig_core import gen
        self.assertAlmostEqual(gen.ease(0.0), 0.0)
        self.assertAlmostEqual(gen.ease(0.5), 1.0)
        self.assertAlmostEqual(gen.push(4.0, 0.25)(0.75), 4.0)


BANDIT_PIVOTS = [("root", None, (960, 540)), ("pelvis", "root", (1560, 600)), ("thigh_u", "pelvis", (1660, 470)),
                 ("thigh_l", "pelvis", (1620, 700)), ("belly", "pelvis", (1450, 560)), ("chest", "belly", (1200, 540)),
                 ("breast_u", "chest", (1080, 440)), ("breast_l", "chest", (1010, 560)), ("lips", "pelvis", (1660, 612)),
                 ("neck", "chest", (870, 420)), ("his", "root", (1800, 620))]


class RigFile(unittest.TestCase):
    @unittest.skipUnless(HAVE_BANDIT, "SC Motion's bandit rig is not here")
    def test_round_trip_bandit_files(self):
        # read each file and write it again: the same bytes (scene.json ends with a newline, the two others don't,
        # as their scripts have always written them)
        import tempfile
        from scrig_core import rigfile
        tmp = tempfile.mkdtemp(prefix="scrig_")
        for name, read, end in (("skeleton.json", rigfile.read_skeleton, ""), ("skin.json", rigfile.read_skin, ""),
                                ("scene.json", rigfile.read_scene, "\n")):
            data = read(os.path.join(BANDIT, name))
            rigfile.write_json(os.path.join(tmp, name), data, end=end)
            with open(os.path.join(BANDIT, name), "rb") as a, open(os.path.join(tmp, name), "rb") as b:
                self.assertEqual(a.read(), b.read(), name)

    @unittest.skipUnless(HAVE_BANDIT, "SC Motion's bandit rig is not here")
    def test_skeleton_from_pivots(self):
        from scrig_core import rigfile
        shipped = bandit_json("skeleton.json")
        made = rigfile.skeleton(BANDIT_PIVOTS, (1920, 1080), shipped["animations"], made_by="rig_bandit.py")
        self.assertEqual(json.dumps(made, indent=1), json.dumps(shipped, indent=1))

    def test_skin_keeps_its_order(self):
        from scrig_core import rigfile
        s = rigfile.skin((400, 200), {"root": [200, 100, 30]}, root_floor=0.02, lips=[350, 100])
        self.assertEqual(list(s), ["size", "skin", "root_floor", "lips"])
        self.assertEqual(s["size"], [400, 200])

    def test_bad_file_says_why(self):
        import tempfile
        from scrig_core import rigfile
        tmp = tempfile.mkdtemp(prefix="scrig_")
        cases = [
            ("skeleton.json", rigfile.read_skeleton, {"bones": [{"name": "root"}, {"name": "arm", "parent": "tail"}],
                                                      "animations": {}}, "tail"),
            ("skeleton.json", rigfile.read_skeleton, {"bones": []}, "bones"),
            ("skin.json", rigfile.read_skin, {"skin": {"root": [1, 2, 3]}}, "size"),
            ("skin.json", rigfile.read_skin, {"size": [4, 4], "skin": {"root": [1, 2]}}, "root"),
            ("scene.json", rigfile.read_scene, {"format": 2}, "format"),
        ]
        for name, read, data, word in cases:
            with self.subTest(word):
                path = os.path.join(tmp, name)
                rigfile.write_json(path, data)
                with self.assertRaises(ValueError) as e:
                    read(path)
                self.assertIn(word, str(e.exception))
                self.assertIn(name, str(e.exception))
        with open(os.path.join(tmp, "broken.json"), "w") as f:
            f.write("{nope")
        with self.assertRaises(ValueError) as e:
            rigfile.read_skin(os.path.join(tmp, "broken.json"))
        self.assertIn("JSON", str(e.exception))


try:
    import numpy as np
    import cv2  # noqa: F401
    from PIL import Image
    HAVE_IMAGING = True
except ImportError:
    HAVE_IMAGING = False

GAME_BANDIT = os.environ.get("SCRIG_GAME_BANDIT", "")
HAVE_GAME = bool(GAME_BANDIT) and os.path.isfile(os.path.join(GAME_BANDIT, "penis_in.png"))


def bandit_fold(masks, penis_in):
    # the fold over the bandit's shaft, as the spike made it: the skin above the shaft's top edge where it goes in
    # (x 1640 to 1805), fading out toward his body; its outline over the shaft, fading out over its last 40 px
    alpha = masks.read_alpha(penis_in)
    xs = list(range(1640, 1806))
    edge = masks.top_edge(alpha, xs, 480, 760, threshold=0.5, blur=2.0)
    mask = masks.fill_above(edge, xs, 400, alpha.shape)
    masks.fade_x(mask, 1775, 1806)
    line = masks.outline(edge, xs, alpha.shape, width=2, scale=float(mask.max()))
    masks.fade_x(line, 1775, 1806)
    line = line.astype("float32")
    masks.fade_end(line, 40)
    return mask, line


@unittest.skipUnless(HAVE_IMAGING, "numpy, Pillow and OpenCV aren't in this Python")
class Masks(unittest.TestCase):
    def colours(self, path):
        img = np.asarray(Image.open(path).convert("RGBA"))
        return set(map(tuple, img[..., :3].reshape(-1, 3)))

    def test_masks_are_one_colour(self):
        import tempfile
        from scrig_core import masks
        tmp = tempfile.mkdtemp(prefix="scrig_")
        a = np.zeros((20, 30), np.float32)
        a[5:15, 10:20] = 0.5
        masks.write_mask(os.path.join(tmp, "m.png"), a, 255)
        masks.write_mask(os.path.join(tmp, "n.png"), a, (20, 30, 40))
        self.assertEqual(self.colours(os.path.join(tmp, "m.png")), {(255, 255, 255)})
        self.assertEqual(self.colours(os.path.join(tmp, "n.png")), {(20, 30, 40)})
        alpha = np.asarray(Image.open(os.path.join(tmp, "m.png")))[..., 3]
        self.assertEqual(int(alpha[10, 15]), 127)

    def test_no_game_picture_written(self):
        # Review Focus 2: "game" pictures of random colours with a shape in their alpha: the fold build writes files of
        # one colour each, and nothing in scrig_core writes an image but write_mask
        import tempfile
        from scrig_core import masks
        tmp = tempfile.mkdtemp(prefix="scrig_")
        rng = np.random.default_rng(7)
        img = rng.integers(0, 256, (1080, 1920, 4), dtype=np.uint8)
        yy, xx = np.mgrid[0:1080, 0:1920]
        img[..., 3] = np.where(((xx - 1720) / 140.0) ** 2 + ((yy - 640) / 60.0) ** 2 <= 1, 255, 0)
        fake = os.path.join(tmp, "penis_in.png")
        Image.fromarray(img).save(fake)
        mask, line = bandit_fold(masks, fake)
        for name, arr, rgb in (("fold_mask.png", mask, 255), ("fold_line.png", line, 20)):
            masks.write_mask(os.path.join(tmp, name), arr, rgb)
            self.assertEqual(len(self.colours(os.path.join(tmp, name))), 1, name)
            self.assertGreater(int(np.asarray(Image.open(os.path.join(tmp, name)))[..., 3].max()), 0, name)
        writers = []
        core = os.path.join(SCRIG, "scrig_core")
        for fn in os.listdir(core):
            if fn.endswith(".py"):
                with open(os.path.join(core, fn), encoding="utf-8") as f:
                    for n, line_ in enumerate(f, 1):
                        if ".save(" in line_ or "imwrite" in line_ or "tofile(" in line_:
                            writers.append((fn, n))
        self.assertEqual([w[0] for w in writers], ["masks.py"], writers)

    @unittest.skipUnless(HAVE_GAME and HAVE_BANDIT, "the extracted game or SC Motion's bandit rig is not here")
    def test_bandit_fold_masks(self):
        import tempfile
        from scrig_core import masks
        tmp = tempfile.mkdtemp(prefix="scrig_")
        mask, line = bandit_fold(masks, os.path.join(GAME_BANDIT, "penis_in.png"))
        for name, arr, rgb in (("fold_mask.png", mask, 255), ("fold_line.png", line, 20)):
            masks.write_mask(os.path.join(tmp, name), arr, rgb)
            with open(os.path.join(tmp, name), "rb") as a, open(os.path.join(BANDIT, name), "rb") as b:
                self.assertEqual(a.read(), b.read(), name)


RIG_BANDIT = os.environ.get("SCRIG_RIG_BANDIT") or os.path.join(os.path.dirname(os.path.dirname(KIT_REPO)), "tools",
                                                               "SCMotion", "rig_bandit.py")


@unittest.skipUnless(HAVE_IMAGING and HAVE_GAME and HAVE_BANDIT and os.path.isfile(RIG_BANDIT),
                     "numpy/Pillow/OpenCV, the extracted game, SC Motion's rig or tools/SCMotion is not here")
class RigBandit(unittest.TestCase):
    def test_rig_bandit_writes_the_same_files(self):
        # SC Motion's script, on this core: the five files it ships, byte for byte, and no spike behind it
        import tempfile
        tmp = tempfile.mkdtemp(prefix="scrig_bandit_")
        r = subprocess.run([sys.executable, "-I", RIG_BANDIT, tmp], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        for name in ("scene.json", "skeleton.json", "skin.json", "fold_mask.png", "fold_line.png"):
            with open(os.path.join(tmp, name), "rb") as a, open(os.path.join(BANDIT, name), "rb") as b:
                self.assertEqual(a.read(), b.read(), name)
        with open(RIG_BANDIT, encoding="utf-8") as f:
            self.assertFalse("skel_bandit" in f.read(), "rig_bandit.py still names the spike")


class ReviewFixes(unittest.TestCase):
    # the phase C review's findings, each a test that failed first
    @unittest.skipUnless(HAVE_BANDIT, "SC Motion's bandit rig is not here")
    def test_frame_clock(self):
        # a script or a preview stepping poses in a loop: the springs move one frame (1/fps s) per pose, as in the
        # game at that rate, not by the PC's clock
        from scrig_core import kitmath
        skeleton, skin = bandit_json("skeleton.json"), bandit_json("skin.json")
        kitmath.set_tier("extreme")
        try:
            a = kitmath.frame_clock(kitmath.Rig(skeleton, skin), 60)
            b = kitmath.Rig(skeleton, skin)
            clock = [0.0]
            b.spring_time = lambda: clock[0]
            for i in range(3 * 48):
                t = (i % 48) * a.duration / 48.0
                clock[0] += 1 / 60.0
                pa, pb = a.pose(t, samples=None), b.pose(t, samples=None)
                for x, y in zip(pa["breast_u"], pb["breast_u"]):
                    self.assertAlmostEqual(x, y, delta=1e-9)
        finally:
            kitmath.set_tier("high")

    def test_write_json_keeps_the_old_file_on_an_error(self):
        import tempfile
        from scrig_core import rigfile
        path = os.path.join(tempfile.mkdtemp(prefix="scrig_"), "skeleton.json")
        rigfile.write_json(path, {"bones": [1]})
        with self.assertRaises(TypeError):
            rigfile.write_json(path, {"a": object()})
        with self.assertRaises(ValueError):
            rigfile.write_json(path, {"x": float("nan")})
        with open(path, encoding="utf-8") as f:
            self.assertEqual(json.load(f), {"bones": [1]})
        self.assertEqual(os.listdir(os.path.dirname(path)), ["skeleton.json"])        # no temp file left

    def test_bake_refuses_a_ramp_as_a_loop(self):
        from scrig_core import gen
        ramp = {"arm": (lambda t: 10 * t, gen.zero, gen.zero)}
        with self.assertRaises(ValueError) as e:
            gen.bake(ramp, 0.8, keys=4)
        self.assertIn("arm", str(e.exception))
        once = gen.bake(ramp, 0.8, keys=4, loop=False)["bones"]["arm"]["translate"]
        self.assertEqual([k["x"] for k in once], [0.0, 2.5, 5.0, 7.5, 10.0])

    def test_generator_catches_names_it_lacks(self):
        # Review Focus 1: kitmath calling something the generator didn't copy, or the kit changing the tier table
        # after defining it, stops the generator instead of writing a kitmath that fails later or differs
        import gen_kitmath
        with self.assertRaises(ValueError) as e:
            gen_kitmath.check_names("import math\n\ndef f(x):\n    return _scmk_new_helper(math.sqrt(x))\n")
        self.assertIn("_scmk_new_helper", str(e.exception))
        gen_kitmath.check_names("import math\n\ndef f(x):\n    return len([math.sqrt(x)])\n")
        with self.assertRaises(ValueError) as e:
            gen_kitmath.check_tiers('SCMK_TIER_KNOBS = {"high": {}}\nSCMK_TIER_KNOBS["high"]["rate"] = 5\n')
        self.assertIn("SCMK_TIER_KNOBS", str(e.exception))
        with self.assertRaises(ValueError):
            gen_kitmath.check_tiers('SCMK_TIER_KNOBS = {}\nSCMK_TIER_KNOBS.update(x=1)\n')
        gen_kitmath.check_tiers('SCMK_TIER_KNOBS = {}\nrow = SCMK_TIER_KNOBS.get("high")\n')

    def test_check_is_the_kits(self):
        # rigfile.check runs the kit's own checks (kitmath.Rig): what the game would refuse, refused here
        from scrig_core import rigfile
        anims = {"move": {"bones": {"root": {"translate": [{"time": 0, "x": 0}, {"time": 1, "x": 1}]}}}}
        sk = {"bones": [{"name": "root"}, {"name": "arm", "parent": "root", "x": 10}], "animations": anims}
        good = {"size": [40, 20], "skin": {"root": [20, 10, 5]}}
        self.assertIsNotNone(rigfile.check(sk, good))
        twice = {"bones": [{"name": "root"}, {"name": "root"}], "animations": anims}
        for skeleton, skin in ((twice, good), (sk, {"size": [40, 20], "skin": {"tail": [1, 1, 5]}})):
            with self.assertRaises(ValueError):
                rigfile.check(skeleton, skin)


@unittest.skipUnless(HAVE_IMAGING, "numpy, Pillow and OpenCV aren't in this Python")
class ReviewFixesMasks(unittest.TestCase):
    def test_write_mask_takes_one_colour_only(self):
        import tempfile
        from scrig_core import masks
        tmp = tempfile.mkdtemp(prefix="scrig_")
        a = np.ones((4, 5), np.float32)
        picture = np.random.default_rng(1).integers(0, 256, (4, 5, 3), dtype=np.uint8)
        with self.assertRaises(ValueError):
            masks.write_mask(os.path.join(tmp, "x.png"), a, picture)
        self.assertEqual(os.listdir(tmp), [])


PURE = ["kitmath", "gen", "rigfile"]


if __name__ == "__main__":
    unittest.main(verbosity=2)
