"""SC Mod Studio's sidecar: the JSON-over-stdio protocol and the Mod Maker's core behind it.

    python -I tools/SCModStudio/sidecar/tests/test_sidecar.py

Runs the real script as a process (and the built scmk-sidecar.exe too when sidecar/dist has it)."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SIDECAR = os.path.normpath(os.path.join(HERE, ".."))
REPO = os.path.normpath(os.path.join(SIDECAR, "..", "..", ".."))
SCRIPT = os.path.join(SIDECAR, "scmk_sidecar.py")
EXE = os.path.join(SIDECAR, "dist", "scmk-sidecar.exe")
TEMPLATES = ["NoCodeRules", "NoCodeBalance", "NoCodePictures"]


class Proc(object):
    """The sidecar as a process: one line in, one line out."""

    def __init__(self, cmd, env=None):
        env = dict(os.environ, PYTHONIOENCODING="", **(env or {}))   # it must set UTF-8 itself, whatever the console
        self.p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                  env=env)
        self.n = 0

    def call_long(self, method, **params):
        """A long job: its progress lines, then its answer (the last item)."""
        self.n += 1
        self.p.stdin.write(json.dumps({"id": self.n, "method": method, "params": params}).encode("utf-8") + b"\n")
        self.p.stdin.flush()
        lines = []
        while True:
            line = json.loads(self.p.stdout.readline().decode("utf-8"))
            lines.append(line)
            if "progress" not in line:
                return lines

    def raw(self, line):
        self.p.stdin.write(line.encode("utf-8") + b"\n")
        self.p.stdin.flush()
        return json.loads(self.p.stdout.readline().decode("utf-8"))

    def call(self, method, **params):
        self.n += 1
        answer = self.raw(json.dumps({"id": self.n, "method": method, "params": params}, ensure_ascii=False))
        assert answer["id"] == self.n, answer
        return answer

    def close(self):
        self.p.stdin.close()
        self.p.wait(10)
        self.p.stdout.close()
        if self.p.stderr:
            self.p.stderr.close()


class Sidecar(unittest.TestCase):
    cmd = [sys.executable, "-I", SCRIPT]

    def setUp(self):
        self.s = Proc(self.cmd)
        self.tmp = tempfile.mkdtemp(prefix="scmk sidecar é ")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.addCleanup(self.s.close)

    def test_ping(self):
        r = self.s.call("ping")["result"]
        self.assertEqual(r["studio_sidecar"], "0.12.0")
        self.assertRegex(r["kit"], r"^\d+\.\d+\.\d+$")

    def test_unknown_method(self):
        self.assertEqual(self.s.call("nope")["error"]["kind"], "bad_request")

    def test_not_json(self):
        a = self.s.raw("{not json")
        self.assertIsNone(a["id"])
        self.assertEqual(a["error"]["kind"], "bad_request")
        self.assertIn("result", self.s.call("ping"))                      # still answering

    def test_templates(self):
        self.assertEqual([t["id"] for t in self.s.call("templates")["result"]], TEMPLATES)

    def test_new_open_save_round_trip(self):
        for t in TEMPLATES:
            folder = self.s.call("mod.new", template=t, mod_id="Self" + t[6:], name="", author="me",
                                 out=self.tmp)["result"]["folder"]
            opened = self.s.call("mod.open", folder=folder)["result"]
            self.assertEqual(opened["errors"], [], t)
            self.assertEqual(self.s.call("mod.check", folder=folder)["result"]["errors"], [], t)
            opened["info"]["version"] = "0.2.0"
            saved = self.s.call("mod.save", folder=folder, info=opened["info"], data=opened["data"])["result"]
            self.assertEqual(saved["errors"], [], t)
            again = self.s.call("mod.open", folder=folder)["result"]
            self.assertEqual(again["info"]["version"], "0.2.0")
            self.assertEqual(again["data"], opened["data"])

    def test_save_with_mistakes_saves_and_says(self):
        # as the Mod Maker: saved anyway (the game keeps it off until the mistakes are fixed), the mistakes said
        folder = self.s.call("mod.new", template="NoCodeRules", mod_id="SelfBad", name="", author="me",
                             out=self.tmp)["result"]["folder"]
        opened = self.s.call("mod.open", folder=folder)["result"]
        opened["data"]["rules"] = [{"when": "no_such_event", "do": []}]
        saved = self.s.call("mod.save", folder=folder, info=opened["info"], data=opened["data"])["result"]
        self.assertNotEqual(saved["errors"], [])
        self.assertIn("no_such_event", open(os.path.join(folder, "scmk.json"), encoding="utf-8").read())

    def new_mod(self, mod_id="SelfForms", template="NoCodeRules"):
        folder = self.s.call("mod.new", template=template, mod_id=mod_id, name="", author="me",
                             out=self.tmp)["result"]["folder"]
        return folder, self.s.call("mod.open", folder=folder)["result"]

    def test_open_adds_the_parts_as_the_mod_maker(self):
        # the parts the Mod Maker's lists add when it opens a mod, in its order: where a new part lands in scmk.json
        folder, m = self.new_mod(template="NoCodeBalance")
        on_disk = list(json.load(open(os.path.join(folder, "scmk.json"), encoding="utf-8")))
        parts = ["settings", "rules", "statuses", "skills", "numbers", "texts"]
        self.assertEqual(list(m["data"]), on_disk + [p for p in parts if p not in on_disk])
        self.assertIn("en", m["data"]["texts"])

    def test_form_round_trip(self):
        folder, m = self.new_mod()
        info, data = m["info"], m["data"]
        n_settings = len(data["settings"])

        def apply(kind, values, at=None, lang="en"):
            r = self.s.call("form.apply", kind=kind, folder=folder, info=info, data=data, values=values, at=at,
                            lang=lang, index=None)
            self.assertIn("result", r, r)
            return r["result"]

        sp = self.s.call("form.spec", kind="toggle", folder=folder, info=info, data=data, at=None, lang="en",
                         index=None)["result"]
        self.assertEqual(sp["title"], "Switch")
        self.assertEqual([f["key"] for f in sp["fields"]], ["name", "label", "default", "tip", "show_if", "at_once"])
        r = apply("toggle", {"name": " selfforms_x ", "label": "X", "default": True, "tip": "", "show_if": "",
                             "at_once": True})
        data = r["data"]
        self.assertEqual(data["settings"][-1], {"toggle": "selfforms_x", "label": "X", "default": True})
        self.assertEqual(r["rows"]["settings"][-1]["cells"], ["switch", "selfforms_x", "X", True])
        self.assertEqual(r["rows"]["settings"][-1]["form"], "toggle")
        self.assertIsNone(r["note"])
        r = apply("number", {"name": "MAX_X", "value": "2.5", "switch": ""})
        data = r["data"]
        self.assertEqual(data["numbers"], {"MAX_X": 2.5})
        r = apply("text", {"key": "k", "text": "Привет"}, lang="ru")
        data = r["data"]
        self.assertEqual(data["texts"]["ru"], {"k": "Привет"})
        self.assertEqual(r["rows"]["texts"], [{"cells": ["k", "Привет"], "form": "text", "at": "k"}])
        r = apply("link", {"game": "images/a.png", "mine": "a.png"})
        data = r["data"]
        self.assertIn("Linked.", r["note"])
        bad = self.s.call("form.apply", kind="slider", folder=folder, info=info, data=data, at=None, lang="en",
                          index=None, values={"name": "s", "label": "S", "min": "x"})["error"]
        self.assertEqual((bad["kind"], bad["message"]), ("failed", '"Lowest" must be a number.'))
        r = self.s.call("list.move", folder=folder, info=info, data=data, part="settings", at=n_settings, by=-1,
                        lang="en")["result"]
        self.assertTrue(r["moved"])
        data = r["data"]
        self.assertEqual(data["settings"][n_settings - 1]["toggle"], "selfforms_x")
        r = self.s.call("list.remove", folder=folder, info=info, data=data, part="numbers", at="MAX_X",
                        lang="en")["result"]
        data = r["data"]
        self.assertEqual(data["numbers"], {})
        r = self.s.call("mod.rows", folder=folder, info=info, data=data, lang="de")["result"]
        self.assertIn("de", r["data"]["texts"])
        text = self.s.call("json.text", folder=folder, info=info, data=data)["result"]["text"]
        self.s.call("mod.save", folder=folder, info=info, data=data)
        self.assertEqual(open(os.path.join(folder, "scmk.json"), encoding="utf-8").read(), text)
        used = self.s.call("json.use", folder=folder, info=info, data=data, lang="en",
                           text='{"game": ">=0.15", "rules": [{"on": "nope"}]}')["result"]
        self.assertEqual(used["data"]["rules"], [{"on": "nope"}])
        self.assertNotEqual(used["errors"], [])
        e = self.s.call("json.use", folder=folder, info=info, data=data, lang="en", text="{")["error"]
        self.assertTrue(e["message"].startswith("The text can't be used:"), e)

    def test_edit_a_status_that_is_not_a_dict(self):
        folder, m = self.new_mod()
        data = dict(m["data"], statuses=["oops"])
        e = self.s.call("form.spec", kind="status", folder=folder, info=m["info"], data=data, at=0, lang="en",
                        index=None)["error"]
        self.assertEqual(e["message"], "This one isn't { ... }: change it on the scmk.json tab.")

    def fake_game(self):
        game = os.path.join(self.tmp, "Game")
        for d in ("game", "renpy"):
            os.makedirs(os.path.join(game, d))
        open(os.path.join(game, "Game.exe"), "wb").close()
        with open(os.path.join(game, "game", "x.png"), "wb") as f:
            f.write(b"x")
        return game

    def test_take_picture_refuses_the_game(self):
        folder, m = self.new_mod()
        game = self.fake_game()
        e = self.s.call("picture.take", folder=folder, src=os.path.join(game, "game", "x.png"))["error"]
        self.assertEqual(e["kind"], "failed")
        self.assertIn("That picture is in the game's folder", e["message"])
        mine = os.path.join(self.tmp, "calm.png")
        with open(mine, "wb") as f:
            f.write(b"mine")
        self.assertEqual(self.s.call("picture.take", folder=folder, src=mine)["result"]["name"], "calm.png")
        self.assertTrue(os.path.isfile(os.path.join(folder, "assets", "SelfForms", "calm.png")))

    # ---- 1.0.6: the guided Convert -------------------------------------------------------------------------
    def old_mod(self):
        # an old mod in a folder unlike its id: the copy's folder (SelfOld) differs from the original's (SelfOld-1.0)
        old = os.path.join(self.tmp, "SelfOld-1.0")
        os.makedirs(old)
        with open(os.path.join(old, "mod.json"), "w", encoding="utf-8") as f:
            f.write('{"name": "Self Old", "version": "1.0", "author": "selftest"}')
        with open(os.path.join(old, "old.rpy"), "w", encoding="utf-8") as f:
            f.write("init -1 python:\n    SELF_COST = 5\n\ninit 10 python:\n    _self_keep = Hero.rest\n\n"
                    "    def _self_rest(self):\n        return _self_keep(self)\n\n    Hero.rest = _self_rest\n")
        return old

    def test_convert_skip_through_the_sidecar(self):
        old = self.old_mod()
        p = self.s.call("convert.run", src=old, out="", mod_id="", write=False, skip=[])["result"]
        ids = [c["id"] for c in p["changes"]]
        self.assertIn("hook-1", ids)
        self.assertTrue(all(isinstance(c["where"], str) for c in p["changes"]))
        self.assertIsInstance(p["manual"], list)
        self.assertEqual(p["manual_count"], len(p["manual"]))
        r = self.s.call("convert.run", src=old, out="", mod_id="", write=True, skip=["hook-1"])["result"]
        with open(os.path.join(r["dst"], "old.rpy"), encoding="utf-8") as f:
            self.assertIn("    Hero.rest = _self_rest\n", f.read())
        self.assertFalse(next(c for c in r["changes"] if c["id"] == "hook-1")["applied"])
        self.assertIn("change(s)", r["said"])

    def test_convert_never_touches_the_original(self):
        old = self.old_mod()
        def files():
            out = {}
            for f in os.listdir(old):
                with open(os.path.join(old, f), "rb") as fh:
                    out[f] = fh.read()
            return out
        before = files()
        self.s.call("convert.run", src=old, out="", mod_id="", write=True, skip=[])
        self.assertEqual(files(), before)

    def _files(self, folder):
        out = {}
        for root, _, names in os.walk(folder):
            for n in names:
                with open(os.path.join(root, n), "rb") as f:
                    out[os.path.relpath(os.path.join(root, n), folder)] = f.read()
        return out

    def test_convert_install_never_replaces_the_original(self):
        # review of 1.0.6, Critical 1: the original installed under the copy's folder name (any case), or converted from
        # the game's own mods folder, was rmtree'd and replaced by Try it
        old = self.old_mod()
        r = self.s.call("convert.run", src=old, out="", mod_id="", write=True, skip=[])["result"]
        for name in ("SelfOld", "selfold"):
            game = self.fake_game() if name == "SelfOld" else os.path.join(self.tmp, "Game")
            inst = os.path.join(game, "mods", name)
            shutil.rmtree(os.path.join(game, "mods"), ignore_errors=True)
            shutil.copytree(old, inst)
            with open(os.path.join(inst, "mine_only.txt"), "w") as f:
                f.write("mine")
            before = self._files(inst)
            e = self.s.call("convert.install", folder=r["dst"], original=old, game=game)["error"]
            self.assertIn("nothing was changed", e["message"])
            self.assertEqual(self._files(inst), before)
        # converted straight from the game's mods folder: Try it would replace the only original
        game2 = os.path.join(self.tmp, "Game2")
        for d in ("game", "renpy"):
            os.makedirs(os.path.join(game2, d))
        open(os.path.join(game2, "Game2.exe"), "wb").close()
        src = os.path.join(game2, "mods", "SelfOld")
        shutil.copytree(old, src)
        before = self._files(src)
        r2 = self.s.call("convert.run", src=src, out=os.path.join(self.tmp, "out2"), mod_id="", write=True, skip=[])
        e = self.s.call("convert.install", folder=r2["result"]["dst"], original=src, game=game2)["error"]
        self.assertIn("nothing was changed", e["message"])
        self.assertEqual(self._files(src), before)

    def test_convert_install_says_why_it_switches_off(self):
        # review of 1.0.6, Important 4: another mod with the same name is switched off, said as the same mod, not
        # "the original"; enabled.json written with LF (Minor 13)
        old = self.old_mod()
        r = self.s.call("convert.run", src=old, out="", mod_id="", write=True, skip=[])["result"]
        game = self.fake_game()
        other = os.path.join(game, "mods", "OtherSelf")
        os.makedirs(other)
        with open(os.path.join(other, "mod.json"), "w", encoding="utf-8") as f:
            f.write('{"name": "Self Old", "version": "2.0", "author": "someone else"}')
        with open(os.path.join(game, "mods", "enabled.json"), "w", encoding="utf-8") as f:
            json.dump(["OtherSelf"], f)
        i = self.s.call("convert.install", folder=r["dst"], original=old, game=game)["result"]
        self.assertEqual(i["off"], ["OtherSelf"])
        line = next(x for x in i["said"] if "OtherSelf" in x)
        self.assertIn("same mod name or id", line)
        self.assertNotIn("the original", line)
        with open(os.path.join(game, "mods", "enabled.json"), "rb") as f:
            self.assertNotIn(b"\r\n", f.read())

    def test_convert_copy_again_says_where(self):
        # review of 1.0.6, Important 5: making the copy again into the same place was refused in command-line words
        old = self.old_mod()
        self.s.call("convert.run", src=old, out="", mod_id="", write=True, skip=[])
        e = self.s.call("convert.run", src=old, out="", mod_id="", write=True, skip=[])["error"]
        self.assertIn("Put the copy in", e["message"])
        self.assertNotIn("--out", e["message"])

    def test_convert_install_switches_the_original_off(self):
        old = self.old_mod()
        r = self.s.call("convert.run", src=old, out="", mod_id="", write=True, skip=[])["result"]
        game = self.fake_game()
        shutil.copytree(old, os.path.join(game, "mods", "SelfOld-1.0"))          # the original, installed and on
        with open(os.path.join(game, "mods", "enabled.json"), "w", encoding="utf-8") as f:
            json.dump(["SelfOld-1.0"], f)
        i = self.s.call("convert.install", folder=r["dst"], original=old, game=game)["result"]
        with open(os.path.join(game, "mods", "enabled.json"), encoding="utf-8") as f:
            enabled = json.load(f)
        self.assertIn(os.path.basename(r["dst"]), enabled)
        self.assertNotIn("SelfOld-1.0", enabled)                                  # off, still there
        self.assertTrue(os.path.isdir(os.path.join(game, "mods", "SelfOld-1.0")))
        self.assertEqual(i["off"], ["SelfOld-1.0"])
        e = self.s.call("convert.install", folder=os.path.join(self.tmp, "nope"), original=old, game=game)["error"]
        self.assertIn("mod.json", e["message"])

    def test_zip_and_install(self):
        folder, m = self.new_mod()
        game = self.fake_game()
        r = self.s.call("mod.install", folder=folder, game=game)["result"]
        self.assertTrue(os.path.isfile(os.path.join(game, "mods", "SelfForms", "scmk.json")))
        self.assertIn("switched SelfForms on", r["said"])
        self.assertEqual(os.path.normcase(r["exe"]), os.path.normcase(os.path.join(game, "Game.exe")))
        out = os.path.join(self.tmp, "zips")
        path = self.s.call("mod.zip", folder=folder, out=out)["result"]["path"]
        self.assertTrue(os.path.isfile(path))
        self.assertTrue(os.path.basename(path).startswith("SelfForms-"))
        e = self.s.call("mod.install", folder=folder, game=self.tmp)["error"]
        self.assertIn("not a game folder", e["message"])

    def test_zip_into_the_mod_s_own_folder(self):
        # 0.9.23's review: Make the zip with the mod's own folder as the place to put it: the zip doesn't go inside
        # itself, nor does an older version's zip lying there (Try it would copy it into the game too)
        folder, m = self.new_mod()
        first = self.s.call("mod.zip", folder=folder, out=folder)["result"]["path"]
        with open(os.path.join(folder, "SelfForms-0.0.9.zip"), "wb") as f:
            f.write(b"an older zip")
        second = self.s.call("mod.zip", folder=folder, out=folder)["result"]["path"]
        self.assertEqual(first, second)
        import zipfile
        with zipfile.ZipFile(second) as z:
            names = z.namelist()
        self.assertTrue(names)
        self.assertEqual([n for n in names if n.lower().endswith(".zip")], [])

    def test_zip_has_fills_only_packed(self):
        # stage 2: a rig's fill pictures (made from the game's art) never go loose in the zip: the core packs them in
        # <mod id>_fills.rpa first, which goes in; Export the hole's working files go nowhere
        folder, m = self.new_mod()
        rig = os.path.join(folder, "rigs", "hero")
        os.makedirs(os.path.join(rig, "fill"))
        for n in ("skin.json", "skeleton.json"):
            with open(os.path.join(rig, n), "w") as f:
                f.write("{}")
        for n in ("bone3.png", "bone3_hole.png", "bone3_start.png"):
            with open(os.path.join(rig, "fill", n), "wb") as f:
                f.write(b"art")
        with open(os.path.join(folder, "SelfForms_fills.rpa"), "wb") as f:
            f.write(b"RPA-3.0 the fills")
        path = self.s.call("mod.zip", folder=folder, out=os.path.join(self.tmp, "zips"))["result"]["path"]
        import zipfile
        with zipfile.ZipFile(path) as z:
            names = z.namelist()
        self.assertEqual([n for n in names if "/fill/" in n], [])
        self.assertIn("SelfForms/SelfForms_fills.rpa", names)
        self.assertIn("SelfForms/rigs/hero/skin.json", names)

    def test_zip_has_no_art_nor_psd(self):
        # 1.4.5 part 2: a rig's piece art (the modder's drawing over the game's art) goes only packed, in the fills
        # archive; a PSD (a working file) never goes anywhere; shapes ship with the rig like paintings
        folder, m = self.new_mod()
        rig = os.path.join(folder, "rigs", "hero")
        for d in ("art/hero_0", "piece", "paint"):
            os.makedirs(os.path.join(rig, *d.split("/")))
        for n in ("skin.json", "skeleton.json"):
            with open(os.path.join(rig, n), "w") as f:
                f.write("{}")
        for n in ("art/hero_0/arm.png", "piece/torso.png", "paint/arm.png", "arm_over_body.psd"):
            with open(os.path.join(rig, *n.split("/")), "wb") as f:
                f.write(b"pixels")
        with open(os.path.join(folder, "notes.PSD"), "wb") as f:
            f.write(b"8BPS")
        path = self.s.call("mod.zip", folder=folder, out=os.path.join(self.tmp, "zips"))["result"]["path"]
        import zipfile
        with zipfile.ZipFile(path) as z:
            names = z.namelist()
        self.assertEqual([n for n in names if "/art/" in n or n.lower().endswith(".psd")], [])
        self.assertIn("SelfForms/rigs/hero/piece/torso.png", names)
        self.assertIn("SelfForms/rigs/hero/paint/arm.png", names)

    def test_convert_preview_and_run(self):
        old = os.path.join(self.tmp, "SelfOld")
        os.makedirs(old)
        with open(os.path.join(old, "mod.json"), "w", encoding="utf-8") as f:
            f.write('{"name": "Self Old", "version": "1.0", "author": "selftest"}')
        with open(os.path.join(old, "old.rpy"), "w", encoding="utf-8") as f:
            f.write("init -1 python:\n    SELF_COST = 5\n\ninit 10 python:\n    _self_keep = Hero.rest\n\n"
                    "    def _self_rest(self):\n        return _self_keep(self)\n\n    Hero.rest = _self_rest\n")
        p = self.s.call("convert.run", src=old, out="", mod_id="", write=False)["result"]
        self.assertIsNone(p["dst"])
        self.assertTrue(p["shown"].startswith("PREVIEW: nothing written yet."))
        self.assertEqual((p["converted"], p["settings"]), (1, 1))
        r = self.s.call("convert.run", src=old, out="", mod_id=p["mod_id"], write=True)["result"]
        self.assertTrue(os.path.isfile(os.path.join(r["dst"], "selfold_00_kit.rpy")))
        self.assertTrue(r["shown"].startswith("Made the copy: "))
        self.assertIn("Try it in the game, or put it in the game's mods folder", r["said"])
        e = self.s.call("convert.run", src=os.path.join(self.tmp, "nope"), out="", mod_id="", write=False)["error"]
        self.assertEqual(e["message"], "Choose the mod's folder first.")

    def test_check_unsaved_data(self):
        # Check without saving: the data given is checked, the files stay as they are
        folder = self.s.call("mod.new", template="NoCodeRules", mod_id="SelfCheck", name="", author="me",
                             out=self.tmp)["result"]["folder"]
        before = open(os.path.join(folder, "scmk.json"), "rb").read()
        opened = self.s.call("mod.open", folder=folder)["result"]
        bad = dict(opened["data"], rules=[{"when": "no_such_event", "do": []}])
        self.assertNotEqual(self.s.call("mod.check", folder=folder, info=opened["info"], data=bad)["result"]["errors"],
                            [])
        self.assertEqual(self.s.call("mod.check", folder=folder, info=opened["info"],
                                     data=opened["data"])["result"]["errors"], [])
        self.assertEqual(open(os.path.join(folder, "scmk.json"), "rb").read(), before)

    def test_check_scenes(self):
        # "scenes" (MOD.scene in scmk.json): checked by the kit's own scmk_scene_check, as in the game
        folder = self.s.call("mod.new", template="NoCodeRules", mod_id="SelfScene", name="", author="me",
                             out=self.tmp)["result"]["folder"]
        opened = self.s.call("mod.open", folder=folder)["result"]
        scene = {"title": "Grind", "desire": "pussy", "enemies": ["bandit"], "layers": ["body"],
                 "pictures": {"body": "images/scenes/sex_event_type_bandit/body.png"},
                 "positions": [{"key": "main", "main": True, "steps": [{"status": "vaginal_sex", "act": "pussy_fuck"}]}]}
        good = dict(opened["data"], scenes={"selfscene_grind": scene})
        self.assertEqual(self.s.call("mod.check", folder=folder, info=opened["info"], data=good)["result"]["errors"], [])
        bad_scene = dict(scene, positions=[{"key": "main", "main": True,
                                            "steps": [{"status": "vaginal_sex", "act": "pussy_fukc"}]}])
        errors = self.s.call("mod.check", folder=folder, info=opened["info"],
                             data=dict(opened["data"], scenes={"selfscene_grind": bad_scene}))["result"]["errors"]
        self.assertEqual(len(errors), 1, errors)
        self.assertIn("act", errors[0])
        self.assertIn("pussy_fukc", errors[0])

    def test_open_not_a_mod(self):
        e = self.s.call("mod.open", folder=self.tmp)["error"]
        self.assertEqual(e["kind"], "failed")
        self.assertIn(os.path.basename(self.tmp), e["message"])

    def test_open_broken_json(self):
        folder = self.s.call("mod.new", template="NoCodeRules", mod_id="SelfCut", name="", author="me",
                             out=self.tmp)["result"]["folder"]
        path = os.path.join(folder, "scmk.json")
        text = open(path, "rb").read()
        open(path, "wb").write(text[:len(text) // 2])
        e = self.s.call("mod.open", folder=folder)["error"]
        self.assertEqual(e["kind"], "failed")
        self.assertIn("scmk.json", e["message"])

    def strict(self, request):
        # the answer line as the Rust core reads it: NaN and Infinity are not JSON there
        def no(word):
            raise ValueError("{} in the answer".format(word))
        self.s.p.stdin.write(json.dumps(request, ensure_ascii=False).encode("utf-8") + b"\n")
        self.s.p.stdin.flush()
        return json.loads(self.s.p.stdout.readline().decode("utf-8"), parse_constant=no)

    def test_open_nan_is_not_valid_json(self):
        # minors 3: NaN or Infinity in a mod's files is "not valid JSON", by the file's name
        folder = self.s.call("mod.new", template="NoCodeRules", mod_id="SelfNaN", name="", author="me",
                             out=self.tmp)["result"]["folder"]
        for name, text in (("scmk.json", '{"numbers": {"min": NaN}}'), ("mod.json", '{"name": "N", "x": -Infinity}')):
            path = os.path.join(folder, name)
            before = open(path, "rb").read()
            open(path, "w", encoding="utf-8").write(text)
            e = self.strict({"id": 7, "method": "mod.open", "params": {"folder": folder}})["error"]
            self.assertEqual(e["kind"], "failed")
            self.assertIn("{} in SelfNaN is not valid JSON".format(name), e["message"])
            open(path, "wb").write(before)

    def test_answer_is_always_json(self):
        # minors 8: a NaN that gets in another way (the scmk.json tab's text) never reaches the core as a line it
        # can't read ("a strange answer"): the request fails with words instead, and the sidecar goes on
        folder, m = self.new_mod("SelfNaNText")
        a = self.strict({"id": 8, "method": "json.use", "params": {"folder": folder, "info": m["info"], "data": m["data"],
                                                                    "text": '{"numbers": {"min": Infinity}}'}})
        self.assertEqual((a["id"], a["error"]["kind"]), (8, "failed"))
        self.assertIn("NaN or Infinity", a["error"]["message"])
        self.assertIn("result", self.s.call("ping"))

    def test_non_latin(self):
        folder = self.s.call("mod.new", template="NoCodeRules", mod_id="SelfName", name="Святая", author="Лена",
                             out=self.tmp)["result"]["folder"]
        self.assertTrue(os.path.isdir(folder))
        opened = self.s.call("mod.open", folder=folder)["result"]
        self.assertEqual(opened["info"]["name"], "Святая")
        self.assertEqual(opened["info"]["author"], "Лена")


class Server(object):
    """A small web server on this PC for the download tests: an Argos-like index and its model zips."""

    def __init__(self, files):
        import http.server
        import threading
        files_ = files

        class H(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                body = files_.get(self.path)
                if body is None:
                    self.send_error(404)
                    return
                short = isinstance(body, tuple)          # (bytes, the length it claims): it stops early
                data, length = body if short else (body, len(body))
                self.send_response(200)
                self.send_header("Content-Length", str(length))
                self.end_headers()
                self.wfile.write(data)
                self.wfile.flush()
                if short:
                    self.close_connection = True

            def log_message(self, *a):
                pass

        self.httpd = http.server.HTTPServer(("127.0.0.1", 0), H)
        self.url = "http://127.0.0.1:{}".format(self.httpd.server_address[1])
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def close(self):
        self.httpd.shutdown()
        self.httpd.server_close()


def model_zip():
    import io
    import zipfile
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("translate-en_ru-1_0/metadata.json", json.dumps({"from_code": "en", "to_code": "ru",
                                                                     "package_version": "1.0"}))
        z.writestr("translate-en_ru-1_0/model/model.bin", b"0" * 5000)
        z.writestr("translate-en_ru-1_0/sentencepiece.model", b"sp")
    return b.getvalue()


SCMOTION_RIGS = r"C:\games\modding\mods\SCMotion\rigs"


class Rigs(unittest.TestCase):
    """The rig project through the protocol (scmk_rig_project.py's own tests cover the rest)."""

    def setUp(self):
        self.s = Proc([sys.executable, "-I", SCRIPT])
        self.tmp = tempfile.mkdtemp(prefix="scmk sidecar rig ")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.addCleanup(self.s.close)

    def test_rig_round_trip_through_the_protocol(self):
        if not os.path.isdir(os.path.join(SCMOTION_RIGS, "bandit")):
            self.skipTest("SC Motion's rigs aren't here")
        folder = os.path.join(self.tmp, "bandit")
        shutil.copytree(os.path.join(SCMOTION_RIGS, "bandit"), folder)
        before = {n: open(os.path.join(folder, n), "rb").read() for n in os.listdir(folder)}
        o = self.s.call("rig.open", folder=folder)["result"]
        self.assertEqual(o["errors"], [])
        self.assertEqual(self.s.call("rig.check", folder=folder, model=o["model"])["result"], {"errors": []})
        self.assertEqual(self.s.call("rig.save", folder=folder, model=o["model"], picture=None)["result"], {"errors": []})
        self.assertEqual({n: open(os.path.join(folder, n), "rb").read() for n in os.listdir(folder)}, before)

    def test_rig_refusals_are_failed(self):
        folder = os.path.join(self.tmp, "MyRig")
        o = self.s.call("rig.new", folder=folder, picture={"game": "images/x.png"}, size=[800, 600])["result"]
        self.assertEqual(o["errors"], [])
        m = o["model"]
        m["bones"].append({"name": "root", "parent": "root", "px": 1, "py": 1, "used": []})
        e = self.s.call("rig.save", folder=folder, model=m, picture=None)["error"]
        self.assertEqual((e["kind"], e["message"]), ("failed", 'two bones are called "root"'))
        e = self.s.call("rig.open", folder=self.tmp)["error"]
        self.assertEqual(e["kind"], "failed")
        self.assertIn("isn't a rig", e["message"])

    def test_rig_preview_through_the_protocol(self):
        folder = os.path.join(self.tmp, "MyRig")
        o = self.s.call("rig.new", folder=folder, picture={"game": "images/x.png"}, size=[800, 600])["result"]
        before = {n: open(os.path.join(folder, n), "rb").read() for n in os.listdir(folder)}
        m = o["model"]
        m["bones"].append({"name": "hip", "parent": "root", "px": 500, "py": 350, "used": []})
        p = self.s.call("rig.preview", folder=folder, model=m)["result"]
        self.assertEqual(p["errors"], [])
        self.assertEqual([b["name"] for b in p["skeleton"]["bones"]], ["root", "hip"])   # the unsaved model's
        self.assertEqual((p["anim"], p["deep"]), ("still", 0.0))
        self.assertEqual(p["drawn"]["high"], ["root"])
        self.assertIn("1", p["shaders"])
        self.assertEqual({n: open(os.path.join(folder, n), "rb").read() for n in os.listdir(folder)}, before)
        m["bones"].append({"name": "hip", "parent": "root", "px": 1, "py": 1, "used": []})
        e = self.s.call("rig.preview", folder=folder, model=m)["error"]
        self.assertEqual((e["kind"], e["message"]), ("failed", 'two bones are called "hip"'))

    def test_motion_through_the_protocol(self):
        # 0.9.12: a new rig's bone given a push through rig.save; rig.preview bakes it, rig.open gives it back
        folder = os.path.join(self.tmp, "MyRig")
        m = self.s.call("rig.new", folder=folder, picture={"game": "images/x.png"}, size=[800, 600])["result"]["model"]
        m["bones"].append({"name": "hip", "parent": "root", "px": 500, "py": 350, "used": []})
        still = m["motion"]["animations"][0]
        still.update({"made": "generators", "length": 0.8, "per_stroke": 16,
                      "generators": {"hip": {"x": [{"kind": "push", "amount": 25, "lag": 0}]}}})
        p = self.s.call("rig.preview", folder=folder, model=m)["result"]
        keys = p["skeleton"]["animations"]["still"]["bones"]["hip"]["translate"]
        self.assertEqual((keys[8]["time"], keys[8]["x"]), (0.4, 25.0))                  # the deepest moment
        self.assertEqual(self.s.call("rig.save", folder=folder, model=m, picture=None)["result"], {"errors": []})
        o = self.s.call("rig.open", folder=folder)["result"]["model"]["motion"]["animations"][0]
        self.assertEqual((o["made"], o["generators"]), ("generators", still["generators"]))
        bad = dict(still, generators={"hip": {"x": [{"kind": "push", "amount": 25, "lag": 7}]}})
        m["motion"]["animations"][0] = bad
        e = self.s.call("rig.save", folder=folder, model=m, picture=None)["error"]
        self.assertEqual((e["kind"], e["message"]), ("failed", "hip x: a lag is a part of a stroke, -1 to 1"))

    def test_import_export_through_the_protocol(self):
        if not os.path.isdir(os.path.join(SCMOTION_RIGS, "robber")):
            self.skipTest("SC Motion's rigs aren't here")
        src = os.path.join(self.tmp, "robber")
        shutil.copytree(os.path.join(SCMOTION_RIGS, "robber"), src)
        p, e = os.path.join(self.tmp, "P"), os.path.join(self.tmp, "E")
        self.assertEqual(self.s.call("rig.import", source=src, folder=p, picture=None, size=None)["result"], {"notes": []})
        self.assertEqual(self.s.call("rig.export", folder=p, to=e)["result"],
                         {"written": ["scene.json", "skeleton.json", "skin.json"]})
        err = self.s.call("rig.export", folder=p, to=e)["error"]
        self.assertEqual(err["kind"], "failed")
        self.assertIn("has files", err["message"])

    def test_kitrig_fixture_current(self):
        # the window's rig maths (ui/src/lib/kitrig.ts) is tested against numbers the kit's own maths gave: a change in
        # the kit not exported again fails here (python -I tools/SCModStudio/sidecar/kitrig_fixture.py)
        sys.path.insert(0, SIDECAR)
        import kitrig_fixture
        with open(kitrig_fixture.OUT, encoding="utf-8") as f:
            self.assertEqual(json.loads(json.dumps(kitrig_fixture.fixture())), json.load(f))

    def test_cuts_fixture_current(self):
        # stage 2: the window's cut maths (ui/src/lib/cuts.ts) matches the kit's byte for byte: a change in the kit not
        # exported again fails here (python -I tools/SCModStudio/sidecar/cuts_fixture.py)
        sys.path.insert(0, SIDECAR)
        import cuts_fixture
        with open(cuts_fixture.OUT, encoding="utf-8") as f:
            self.assertEqual(json.loads(json.dumps(cuts_fixture.fixture())), json.load(f))

    def test_rig_models_fixture_is_current(self):
        # 1.3: the Rigs page's checks (ui/src/lib/rigcheck.ts) are tested on real rigs: SC Motion's and a newcomer's
        # (python -I tools/SCModStudio/sidecar/rig_models_fixture.py); without SC Motion's folder there's nothing to
        # compare with (the committed file still feeds the window's tests)
        sys.path.insert(0, SIDECAR)
        import rig_models_fixture
        if not os.path.isdir(rig_models_fixture.SCMOTION):
            self.skipTest("no SC Motion folder beside the kit")
        with open(rig_models_fixture.OUT, encoding="utf-8") as f:
            self.assertEqual(json.loads(json.dumps(rig_models_fixture.build())), json.load(f))

    def test_rig_models_has_the_sleeve_rig(self):
        # 1.3.1: the 1.3 video's rig after its sleeve and trail (tests/data/testing_rig_sleeve), where both arms pull
        # faintly on her head and chest: the faint-reach warning and its fix are tested on it
        sys.path.insert(0, SIDECAR)
        import rig_models_fixture
        with open(rig_models_fixture.OUT, encoding="utf-8") as f:
            m = json.load(f).get("testing_sleeve")
        self.assertIsNotNone(m)
        self.assertEqual([b["name"] for b in m["bones"]], ["root", "bone1", "bone2", "bone3"])
        self.assertEqual(sorted(m["dabs"]), ["bone3"])         # the sleeve painted; both arms plain circles


class LongJobs(unittest.TestCase):
    """Progress lines before the answer, and the model downloads (from a server on this PC)."""

    def start(self, **env):
        self.tmp = tempfile.mkdtemp(prefix="scmk sidecar long ")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.models = os.path.join(self.tmp, "models")
        env = dict(env, SCMK_SIDECAR_TEST="1", SCMK_MODELS=self.models)
        self.s = Proc([sys.executable, "-I", SCRIPT], env)
        self.addCleanup(self.s.close)

    def test_progress_lines_come_first(self):
        self.start()
        lines = self.s.call_long("debug.progress", n=3, every=0.05)
        self.assertEqual([l["progress"]["done"] for l in lines[:-1]], [1, 2, 3])
        self.assertTrue(all(l["id"] == self.s.n for l in lines))
        self.assertEqual(lines[-1]["result"], {"sent": 3})

    def test_download_that_stops(self):
        whole = model_zip()
        files = {"/m.zip": (whole[:100], len(whole))}
        srv = Server(files)
        self.addCleanup(srv.close)
        files["/index.json"] = json.dumps([{"from_code": "en", "to_code": "ru",
                                            "links": [srv.url + "/m.zip"]}]).encode("utf-8")
        self.start(SCMK_TRANSLATE_INDEX=srv.url + "/index.json")
        lines = self.s.call_long("translate.download", langs=["ru"])
        self.assertIn("error", lines[-1], lines[-1])
        self.assertEqual(lines[-1]["error"]["kind"], "failed")
        self.assertEqual(os.listdir(self.models) if os.path.isdir(self.models) else [], [])   # nothing half there
        st = self.s.call("translate.status")["result"]
        self.assertFalse(st["langs"]["ru"]["ready"])
        files["/m.zip"] = whole                                                   # the next try starts again
        lines = self.s.call_long("translate.download", langs=["ru"])
        self.assertIn("result", lines[-1], lines[-1])
        self.assertTrue(any(l.get("progress", {}).get("lang") == "ru" for l in lines[:-1]))
        self.assertTrue(self.s.call("translate.status")["result"]["langs"]["ru"]["ready"])
        self.assertEqual(os.listdir(self.models), ["translate-en_ru-1_0"])

    def test_translate_status_without_engine(self):
        self.start(SCMK_TRANSLATE_HIDE="1")
        st = self.s.call("translate.status")["result"]
        self.assertIn("ctranslate2", st["engine"])
        self.assertEqual(st["langs"]["ru"], {"name": "Russian", "ready": False, "mb": 196})
        self.assertEqual(list(st["langs"]), ["ru", "fr", "es", "de", "zh-Hans"])


@unittest.skipUnless(os.path.isfile(EXE), "scmk-sidecar.exe isn't built (sidecar/build_sidecar.ps1)")
class BuiltSidecar(unittest.TestCase):
    def test_ping(self):
        s = Proc([EXE])
        try:
            self.assertEqual(s.call("ping")["result"]["studio_sidecar"], "0.12.0")
        finally:
            s.close()

    def test_rig_inside(self):
        s = Proc([EXE])
        tmp = tempfile.mkdtemp(prefix="scmk sidecar exe rig ")
        try:
            o = s.call("rig.new", folder=os.path.join(tmp, "R"), picture={"game": "images/x.png"}, size=[640, 480])
            self.assertEqual(o["result"]["errors"], [], o)
            p = s.call("rig.preview", folder=os.path.join(tmp, "R"), model=o["result"]["model"])["result"]
            self.assertIn("gl_Position", p["shaders"]["1"]["code"])           # the kit's shader, bundled
            m = o["result"]["model"]
            m["motion"]["animations"][0].update({"made": "generators", "length": 0.8, "per_stroke": 4,
                                                 "generators": {"root": {"x": [{"kind": "push", "amount": 5, "lag": 0}]}}})
            p = s.call("rig.preview", folder=os.path.join(tmp, "R"), model=m)["result"]
            self.assertEqual(p["skeleton"]["animations"]["still"]["bones"]["root"]["translate"][2]["x"], 5.0)   # gen, bundled
        finally:
            s.close()
            shutil.rmtree(tmp, True)

    def test_translation_and_convert_are_inside(self):
        s = Proc([EXE])
        tmp = tempfile.mkdtemp(prefix="scmk sidecar exe ")
        try:
            self.assertIsNone(s.call("translate.status")["result"]["engine"])
            old = os.path.join(tmp, "SelfOld")
            os.makedirs(old)
            with open(os.path.join(old, "mod.json"), "w", encoding="utf-8") as f:
                f.write('{"name": "Self Old", "version": "1.0", "author": "selftest"}')
            with open(os.path.join(old, "old.rpy"), "w", encoding="utf-8") as f:
                f.write("init -1 python:\n    SELF_COST = 5\n")
            self.assertIn("result", s.call("convert.run", src=old, out="", mod_id="", write=False))
        finally:
            s.close()
            shutil.rmtree(tmp, True)


class Heartbeat(unittest.TestCase):
    def test_translation_reports_each_text(self):
        # one language of a long mod can take minutes: every text translated sends a line, so the Studio's
        # 120 s wait counts from the last text, not from the start of the language
        sys.path.insert(0, SIDECAR)
        import scmk_sidecar

        class Engine(object):
            def translate(self, sentences):
                return [x.upper() for x in sentences]

        sent = []
        e = scmk_sidecar.Heard(Engine(), sent.append, {"step": "translate", "lang": "ru", "done": 0, "total": 2})
        self.assertEqual(e.translate(["a", "b"]), ["A", "B"])
        self.assertEqual(e.translate(["c"]), ["C"])
        self.assertEqual(len(sent), 2)
        self.assertEqual(sent[0], {"step": "translate", "lang": "ru", "done": 0, "total": 2})


class CoreUnchanged(unittest.TestCase):
    def test_core_logic_unchanged(self):
        # the Mod Maker's core moved here with its logic unchanged: only the BASE line (one folder deeper) differs
        old = subprocess.run(["git", "-C", REPO, "show", "618a72c:tools/SCModMaker/scmk_maker_core.py"],
                             capture_output=True, check=True).stdout.decode("utf-8").splitlines()
        new = open(os.path.join(SIDECAR, "scmk_maker_core.py"), encoding="utf-8").read().splitlines()

        def without_checker(lines):
            # checker() reads the kit's scene checker too since step 0.9.19 ("scenes" in scmk.json): left out here
            a, b = lines.index("def checker():"), lines.index("def _form(name):")
            return lines[:a] + lines[b:]

        def without_mod_files(lines):
            # the Mod class's reading, check and save write mod.json schema 1 since step 0.9.21 (issue #1): left out
            first = [i for i, line in enumerate(lines) if line.startswith("MOD_JSON_FIRST = ")]
            a = first[0] if first else lines.index("class Mod(object):")
            b = lines.index("    def picture_files(self):")
            return lines[:a] + lines[b:]
        def without_release_zip(lines):
            # release_zip leaves the mod's own release zips out since step 0.9.23 (the zip inside the next zip)
            a = lines.index("def release_zip(mod_folder, out_dir):")
            b = next((i for i in range(a + 1, len(lines)) if lines[i].startswith(("def ", "class "))), len(lines))
            return lines[:a] + lines[b:]
        old, new = (without_release_zip(without_mod_files(without_checker(x))) for x in (old, new))
        self.assertEqual(len(old), len(new))
        diff = [(a, b) for a, b in zip(old, new) if a != b]
        self.assertEqual(len(diff), 1, diff)
        self.assertTrue(diff[0][0].startswith("BASE = ") and diff[0][1].startswith("BASE = "), diff)


if __name__ == "__main__":
    unittest.main(verbosity=2)
