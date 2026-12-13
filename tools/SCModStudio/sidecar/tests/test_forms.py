"""The form logic shared by the Mod Maker and SC Mod Studio (scmk_maker_forms.py) against golden cases recorded
from the Mod Maker's window (tools/SCModKit/record_forms.py, outside the repo): the same forms, the same data,
the same scmk.json bytes and the same rows.

    python -I -m unittest discover -s tools/SCModStudio/sidecar/tests
"""
import json
import os
import shutil
import sys
import tempfile
import unittest

SIDECAR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, SIDECAR)
import scmk_maker_core as core  # noqa: E402

with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "golden_forms.json"), encoding="utf-8") as f:
    GOLDEN = json.load(f)
SAYS_OF_THE_WINDOW = ("Not saved yet.", "Opened ", "Text used.")


def jsonish(v):
    return json.loads(json.dumps(v, ensure_ascii=False, default=str))


class Forms(unittest.TestCase):
    def setUp(self):
        import scmk_maker_forms
        self.forms = scmk_maker_forms
        self.tmp = tempfile.mkdtemp(prefix="test_forms_")
        self.folder = os.path.join(self.tmp, GOLDEN["mod_id"])
        os.makedirs(os.path.join(self.folder, "assets", GOLDEN["mod_id"], "images", "sub"))
        with open(os.path.join(self.folder, "mod.json"), "w", encoding="utf-8") as f:
            json.dump({"name": "Form Test", "author": "me", "version": "0.1.0"}, f)
        with open(os.path.join(self.folder, "assets", GOLDEN["mod_id"], "images", "sub", "a.png"), "wb") as f:
            f.write(b"not a picture, only a name")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def placeholder(self, text):
        return text.replace(self.folder, "<MOD>") if isinstance(text, str) else text

    def rows_cells(self, m, lang):
        rows = self.forms.rows(m, lang)
        out = {part: [jsonish([self.placeholder(c) for c in r["cells"]]) for r in rs]
               for part, rs in rows.items() if part != "pictures_state"}
        out["pictures_state"] = jsonish(rows["pictures_state"])
        return out

    def expect_rows(self, m, lang, case):
        got = self.rows_cells(m, lang)
        want = case["after"]["rows"]
        self.assertEqual(sorted(got), sorted(want))
        for part in want:
            self.assertEqual(got[part], want[part], part)

    def replay(self, case):
        op, before = case["op"], case["before"]
        lang, index = before["lang"], before["index"]
        m = core.Mod(self.folder)
        bad = [s["text"] for s in case["said"] if s["bad"] and not s["text"].startswith(SAYS_OF_THE_WINDOW)]
        notes = [s["text"] for s in case["said"] if not s["bad"] and not s["text"].startswith(SAYS_OF_THE_WINDOW)]
        if op["op"] == "open":
            self.forms.touch(m, lang)
        else:
            m.data = json.loads(before["data"])
        if op["op"] == "form":
            if case["form"]:
                sp = self.forms.spec(op["kind"], m, op["at"], index, lang)
                self.assertEqual(sp["title"], case["form"]["title"])
                self.assertEqual([[f["key"], f["label"], f["kind"], f.get("choices")] for f in sp["fields"]],
                                 case["form"]["fields"])
                self.assertEqual(jsonish(sp["values"]), case["form"]["values"])
            answer = case["answer"] if op["kind"] != "pictures" else op["values"]
            if bad and json.loads(before["data"]) == json.loads(case["after"]["data"]):
                if not case["form"]:
                    with self.assertRaises(ValueError) as e:
                        self.forms.spec(op["kind"], m, op["at"], index, lang)
                    self.assertEqual(str(e.exception), bad[0])
                with self.assertRaises(ValueError) as e:
                    self.forms.apply(op["kind"], m, answer or {}, op["at"], lang, index)
                self.assertEqual(self.placeholder(str(e.exception)), bad[0])
            elif answer is not None:
                note = self.forms.apply(op["kind"], m, answer, op["at"], lang, index)
                if json.loads(before["data"]) == json.loads(case["after"]["data"]) and not case["said"]:
                    self.assertIsNone(note)                      # the Mod Maker did nothing with it
                else:
                    self.assertEqual(self.placeholder(note) or None, notes[-1] if notes else None)
        elif op["op"] == "move":
            self.forms.move(m, op["part"], op["at"], op["by"])
        elif op["op"] == "remove":
            self.forms.remove(m, op["part"], op["at"], lang)
        elif op["op"] == "use_text":
            if bad:
                with self.assertRaises(ValueError) as e:
                    self.forms.use_text(m, op["text"], lang)
                self.assertEqual(str(e.exception), bad[0])
            else:
                errors = self.forms.use_text(m, op["text"], lang)
                said = case["said"][0]["text"]
                self.assertEqual("Text used." + ("" if not errors else " Mistakes:\n" + "\n".join(errors)), said)
        elif op["op"] == "rows":
            self.forms.rows(m, lang)
        want_data, want_text = case["after"]["data"], case["after"]["text"]
        if op["op"] == "open" and "game" in json.loads(want_data):
            # recorded from the Mod Maker, which kept "game" in scmk.json; the Studio opens it into mod.json
            # (schema 1, issue #1), the rest as it was; the Mod Maker's ">=0.15" for a mod without scmk.json is not
            # added (minors 41): mod.json had no "game", so it keeps none
            d = json.loads(want_data)
            d.pop("game")
            self.assertNotIn("game", m.info)
            want_data = json.dumps(d, ensure_ascii=False)
            t = json.loads(want_text)
            t.pop("game", None)
            want_text = json.dumps(t, ensure_ascii=False, indent=2) + "\n"
        self.assertEqual(json.dumps(m.data, ensure_ascii=False), want_data)
        self.assertEqual(m.json_text(), want_text)
        self.expect_rows(m, lang, case)

    def test_golden_cases(self):
        self.assertGreaterEqual(len(GOLDEN["cases"]), 60)
        for case in GOLDEN["cases"]:
            with self.subTest(case["name"]):
                self.replay(case)

    def test_parse_gives_what_the_window_gave(self):
        # ask_form's OK, as the Studio's raw strings go through parse()
        n = 0
        for case in GOLDEN["cases"]:
            if case["form"] and case["answer"]:
                fields = [{"key": k, "label": label, "kind": kind} for k, label, kind, _ in case["form"]["fields"]]
                raw = {k: v if isinstance(v, bool) else str(v) for k, v in case["answer"].items()}
                with self.subTest(case["name"]):
                    self.assertEqual(self.forms.parse(fields, raw), case["answer"])
                n += 1
        self.assertGreater(n, 30)

    def test_parse_numbers(self):
        p = self.forms.parse
        f = [{"key": "cost", "label": "Cost", "kind": "num"}]
        self.assertEqual(p(f, {"cost": " 3 "}), {"cost": 3})
        self.assertEqual(p(f, {"cost": "2.5"}), {"cost": 2.5})
        self.assertEqual(p(f, {"cost": ""}), {"cost": ""})
        self.assertEqual(p([{"key": "t", "label": "Turns", "kind": "int"}], {"t": "2.5"}), {"t": 2})
        for bad in ("x", "nan", "inf", "-inf", "1e999"):
            with self.assertRaises(ValueError) as e:
                p(f, {"cost": bad})
            self.assertEqual(str(e.exception), '"Cost" must be a number.')

    def test_parse_fills_what_is_missing(self):
        fields = [{"key": "on", "label": "On", "kind": "check"}, {"key": "1", "label": "Change", "kind": "change"},
                  {"key": "name", "label": "Name", "kind": "text"}]
        self.assertEqual(self.forms.parse(fields, {"how1": " add ", "on": True}),
                         {"on": True, "how1": "add", "what1": "", "by1": "", "name": ""})

    def test_rows_say_which_form_edits_them(self):
        m = core.Mod(self.folder)
        m.data = {"game": ">=0.15", "settings": [{"toggle": "formtest_a", "label": "A", "default": True},
                                                 {"section": "Head"}],
                  "statuses": ["not a dict"], "numbers": {"MAX": 1, "switch": "formtest_a"},
                  "texts": {"ru": {"k": "т"}}, "pictures": {"link": {"images/a.png": "a.png"},
                                                            "edit": {"images/b.png": {"flip": "both"}}}}
        rows = self.forms.rows(m, "ru")
        self.assertEqual([(r["form"], r["at"]) for r in rows["settings"]], [("toggle", 0), ("section", 1)])
        self.assertEqual([(r["form"], r["at"]) for r in rows["statuses"]], [(None, 0)])
        self.assertEqual([(r["form"], r["at"]) for r in rows["numbers"]], [("number", "MAX")])
        self.assertEqual([(r["form"], r["at"]) for r in rows["texts"]], [("text", "k")])
        self.assertEqual([(r["form"], r["at"]) for r in rows["pictures"]],
                         [("link", "images/a.png"), ("edit", "images/b.png")])

    def test_unknown_form(self):
        m = core.Mod(self.folder)
        with self.assertRaises(KeyError):
            self.forms.spec("nope", m, None, None, "en")

    def test_picture_fields_can_browse(self):
        # 1.2.1: a field that names one of the game's pictures gets a Browse button (the game's pictures, or the
        # game's status icons); no other field does
        m = core.Mod(self.folder)
        index = {"numbers": {}, "pictures": ["images/a.png"]}
        got = {}
        for kind in ("link", "edit", "status", "skill", "rule", "toggle"):
            for f in self.forms.spec(kind, m, None, index, "en")["fields"]:
                if f.get("browse"):
                    got[(kind, f["key"])] = f["browse"]
        self.assertEqual(got, {("link", "game"): "game", ("edit", "game"): "game", ("status", "icon"): "status_icon"})

    def test_every_field_says_what_it_does(self):
        # 1.2.1 (the user's round with the Studio): each field has a hint, shown when the mouse is over its name
        m = core.Mod(self.folder)
        index = {"numbers": {"MAX_X": 1}, "pictures": ["images/a.png"]}
        for kind in self.forms.SETTING_KINDS + ("rule", "status", "skill", "number", "text", "link", "edit",
                                                 "pictures"):
            sp = self.forms.spec(kind, m, None, index, "en")
            for f in sp["fields"]:
                with self.subTest(form=kind, field=f["key"]):
                    hint = f.get("hint", "")
                    self.assertTrue(hint.strip(), "no hint")
                    self.assertNotIn("—", hint)
                    self.assertNotIn("\n", hint)
                    self.assertNotEqual(hint.strip().rstrip("."), f["label"].strip())   # says more than the name


class ModJsonSchema1(unittest.TestCase):
    # issue #1: the Studio writes mod.json schema 1 (id, game, needs with SCModKit); scmk.json keeps only "kit",
    # equal to mod.json's, as the guard for kits before 0.9.20
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="test_modjson_")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def files(self, folder):
        with open(os.path.join(folder, "mod.json"), encoding="utf-8") as f:
            mj = json.load(f)
        with open(os.path.join(folder, "scmk.json"), encoding="utf-8") as f:
            sj = json.load(f)
        return mj, sj

    def test_old_mod_saves_as_schema_1(self):
        folder = os.path.join(self.tmp, "OldMod")
        os.makedirs(folder)
        settings = [{"toggle": "oldmod_on", "label": "On", "default": True}]
        with open(os.path.join(folder, "mod.json"), "w", encoding="utf-8") as f:
            json.dump({"name": "Old Mod", "author": "me", "version": "0.2.0"}, f)
        with open(os.path.join(folder, "scmk.json"), "w", encoding="utf-8") as f:
            json.dump({"game": ">=0.15", "needs": {"Other": ">=1"}, "kit": ">=0.7.2", "settings": settings}, f)
        m = core.Mod(folder)
        self.assertNotIn("game", m.data)
        self.assertEqual(m.info["game"], ">=0.15")
        m.save()
        mj, sj = self.files(folder)
        self.assertEqual(mj, {"schema_version": 1, "id": "OldMod", "name": "Old Mod", "version": "0.2.0", "author": "me",
                              "game": ">=0.15", "needs": {"Other": ">=1", "SCModKit": ">=0.7.2"}})
        self.assertEqual(list(mj)[:5], ["schema_version", "id", "name", "version", "author"])
        self.assertEqual(sj, {"kit": ">=0.7.2", "settings": settings})
        self.assertEqual(core.Mod(folder).check(), [])

    def test_broken_mod_json_keeps_scmk_json_checks(self):
        # review of 0.9.21 (I-2): an old mod whose mod.json fails schema 1 ("1.0b") is read by the kit as legacy,
        # so a save must not take "game" and "needs" out of scmk.json: its warnings would be gone without a word
        folder = os.path.join(self.tmp, "OldBeta")
        os.makedirs(folder)
        with open(os.path.join(folder, "mod.json"), "w", encoding="utf-8") as f:
            json.dump({"name": "Old Beta", "author": "me", "version": "1.0b"}, f)
        with open(os.path.join(folder, "scmk.json"), "w", encoding="utf-8") as f:
            json.dump({"game": "==0.15", "needs": {"Other": ">=1"}, "kit": ">=0.3", "title": "T"}, f)
        m = core.Mod(folder)
        m.save()
        mj, sj = self.files(folder)
        self.assertEqual((sj.get("game"), sj.get("needs"), sj.get("kit")), ("==0.15", {"Other": ">=1"}, ">=0.3"))
        self.assertEqual(mj["version"], "1.0b")                         # nothing of the author's is lost
        self.assertTrue(any(e.startswith("mod.json: ") and "1.0b" in e for e in core.Mod(folder).check()))
        # fixed, the next save moves them
        m = core.Mod(folder)
        m.info["version"] = "1.0.1"
        m.save()
        mj, sj = self.files(folder)
        self.assertNotIn("game", sj)
        self.assertEqual(mj["game"], "==0.15")

    def test_new_mod_is_schema_1(self):
        folder = core.new_mod("NoCodeRules", "FreshRules", "", "me", self.tmp)
        mj, sj = self.files(folder)
        self.assertEqual((mj["schema_version"], mj["id"], mj["author"]), (1, "FreshRules", "me"))
        self.assertEqual(mj["needs"]["SCModKit"], sj["kit"])
        self.assertNotIn("game", sj)

    def test_check_names_mod_json_mistakes(self):
        folder = core.new_mod("NoCodeRules", "BadVersion", "", "me", self.tmp)
        m = core.Mod(folder)
        m.info["version"] = "1.0-beta"
        errors = m.check()
        self.assertTrue(any(e.startswith("mod.json: ") and "1.0-beta" in e for e in errors), errors)

    def test_scenes_kept_and_checked(self):
        # 0.9.22, tutorial 9: a scene is written into scmk.json by hand (the Studio has no form for it); opening and
        # saving the mod keeps it as it was, and Check names a mistake in it
        folder = core.new_mod("NoCodeRules", "SceneKeep", "", "me", self.tmp)
        b = "images/scenes/sex_event_type_bandit/"
        scene = {"title": "Slow Grind", "desire": "pussy", "enemies": ["bandit"], "layers": ["body", "penis"],
                 "pictures": {"body": b + "body.png", "penis": "image_sex_event_type_bandit_penis_out"},
                 "positions": [{"key": "main", "main": True, "cum": ["pussy_on"],
                                "steps": [{"status": "vaginal_sex", "act": "pussy_fukc"}]}]}
        sj = os.path.join(folder, "scmk.json")
        with open(sj, encoding="utf-8") as f:
            data = json.load(f)
        data["scenes"] = {"scenekeep_grind": scene}
        with open(sj, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        m = core.Mod(folder)
        errors = m.check()
        self.assertEqual(len([e for e in errors if "scenes" in e]), 1, errors)
        self.assertTrue(any("pussy_fukc" in e for e in errors), errors)
        m.save()
        with open(sj, encoding="utf-8") as f:
            self.assertEqual(json.load(f)["scenes"], {"scenekeep_grind": scene})

    def test_scenes_raise_the_kit_in_both(self):
        # review of 0.9.22, Critical 1 (tutorial 9): scenes in scmk.json work from kit 0.9.21, so a save (Try it, Make
        # the zip) raises "kit" and mod.json's "SCModKit" to it, as skills raise them to 0.7.2; and the reader's flow,
        # a Notepad edit (the rig line) then the mod opened again before Try it, keeps the edit
        folder = core.new_mod("NoCodeRules", "SceneKit", "", "me", self.tmp)
        b = "images/scenes/sex_event_type_bandit/"
        scene = {"title": "Slow Grind", "desire": "pussy", "enemies": ["bandit"], "layers": ["body", "penis"],
                 "pictures": {"body": b + "body.png", "penis": "image_sex_event_type_bandit_penis_out"},
                 "positions": [{"key": "main", "main": True, "cum": ["pussy_on"],
                                "steps": [{"status": "vaginal_sex", "act": "pussy_fuck"}]}]}
        sj = os.path.join(folder, "scmk.json")
        with open(sj, "w", encoding="utf-8") as f:
            json.dump({"kit": ">=0.9.21", "title": "Scene Kit", "scenes": {"scenekit_grind": scene}}, f, indent=2)
        m = core.Mod(folder)                     # opened in the Studio: mod.json still asks for the template's >=0.3
        m.save()                                 # Try it in the game saves first
        mj, data = self.files(folder)
        self.assertEqual((mj["needs"]["SCModKit"], data["kit"]), (">=0.9.21", ">=0.9.21"))
        data["scenes"]["scenekit_grind"]["rig"] = "assets/SceneKit/rigs/grind/scene.json"      # Notepad
        with open(sj, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        core.Mod(folder).save()                  # opened again (Recent), then Try it
        mj, data = self.files(folder)
        self.assertEqual(data["scenes"]["scenekit_grind"]["rig"], "assets/SceneKit/rigs/grind/scene.json")
        self.assertEqual((mj["needs"]["SCModKit"], data["kit"]), (">=0.9.21", ">=0.9.21"))

    def test_skills_raise_the_kit_in_both(self):
        folder = core.new_mod("NoCodeRules", "WithSkill", "", "me", self.tmp)
        m = core.Mod(folder)
        m.data["skills"] = [{"key": "withskill_x"}]
        m.save()
        mj, sj = self.files(folder)
        self.assertEqual(mj["needs"]["SCModKit"], ">=0.7.2")
        self.assertEqual(sj["kit"], ">=0.7.2")

    def test_save_adds_no_game_and_keeps_an_explicit_empty_one(self):
        # minors 41: a mod with no game range gets none on save (not ">=0.15"), and mod.json's own "game": "" (any
        # game) wins over scmk.json's, as every other mod.json field does
        folder = os.path.join(self.tmp, "NoGame")
        os.makedirs(folder)
        with open(os.path.join(folder, "mod.json"), "w", encoding="utf-8") as f:
            json.dump({"name": "No Game", "author": "me", "version": "0.1.0"}, f)
        with open(os.path.join(folder, "scmk.json"), "w", encoding="utf-8") as f:
            json.dump({"title": "T"}, f)
        core.Mod(folder).save()
        self.assertNotIn("game", self.files(folder)[0])
        folder = os.path.join(self.tmp, "AnyGame")
        os.makedirs(folder)
        with open(os.path.join(folder, "mod.json"), "w", encoding="utf-8") as f:
            json.dump({"name": "Any Game", "author": "me", "version": "0.1.0", "game": ""}, f)
        with open(os.path.join(folder, "scmk.json"), "w", encoding="utf-8") as f:
            json.dump({"game": "==0.15", "title": "T"}, f)
        self.assertEqual(core.Mod(folder).info["game"], "")
        core.Mod(folder).save()
        mj, sj = self.files(folder)
        self.assertEqual(mj["game"], "")
        self.assertNotIn("game", sj)

    def test_check_names_an_id_that_is_not_the_folder(self):
        # minors 39: the kit's w_folder notice, in Check too (the zip and the install use the folder's name)
        folder = core.new_mod("NoCodeRules", "RightName", "", "me", self.tmp)
        m = core.Mod(folder)
        self.assertEqual(m.check(), [])
        m.info["id"] = "rightname"                     # the kit compares without case
        self.assertEqual(m.check(), [])
        m.info["id"] = "OtherName"
        self.assertIn("{} is in the folder RightName, but its id is OtherName: rename the folder to OtherName."
                      .format(m.info["name"]), m.check())


if __name__ == "__main__":
    unittest.main()
