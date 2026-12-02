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

    def __init__(self, cmd):
        env = dict(os.environ, PYTHONIOENCODING="")         # it must set UTF-8 itself, whatever the console has
        self.p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                  env=env)
        self.n = 0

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
        self.assertEqual(r["studio_sidecar"], "0.1.0")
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

    def test_save_with_mistakes_writes_nothing(self):
        folder = self.s.call("mod.new", template="NoCodeRules", mod_id="SelfBad", name="", author="me",
                             out=self.tmp)["result"]["folder"]
        before = open(os.path.join(folder, "scmk.json"), "rb").read()
        opened = self.s.call("mod.open", folder=folder)["result"]
        opened["data"]["rules"] = [{"when": "no_such_event", "do": []}]
        saved = self.s.call("mod.save", folder=folder, info=opened["info"], data=opened["data"])["result"]
        self.assertNotEqual(saved["errors"], [])
        self.assertEqual(open(os.path.join(folder, "scmk.json"), "rb").read(), before)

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

    def test_non_latin(self):
        folder = self.s.call("mod.new", template="NoCodeRules", mod_id="SelfName", name="Святая", author="Лена",
                             out=self.tmp)["result"]["folder"]
        self.assertTrue(os.path.isdir(folder))
        opened = self.s.call("mod.open", folder=folder)["result"]
        self.assertEqual(opened["info"]["name"], "Святая")
        self.assertEqual(opened["info"]["author"], "Лена")


@unittest.skipUnless(os.path.isfile(EXE), "scmk-sidecar.exe isn't built (sidecar/build_sidecar.ps1)")
class BuiltSidecar(unittest.TestCase):
    def test_ping(self):
        s = Proc([EXE])
        try:
            self.assertEqual(s.call("ping")["result"]["studio_sidecar"], "0.1.0")
        finally:
            s.close()


class CoreUnchanged(unittest.TestCase):
    def test_core_logic_unchanged(self):
        # the Mod Maker's core moved here with its logic unchanged: only the BASE line (one folder deeper) differs
        old = subprocess.run(["git", "-C", REPO, "show", "618a72c:tools/SCModMaker/scmk_maker_core.py"],
                             capture_output=True, check=True).stdout.decode("utf-8").splitlines()
        new = open(os.path.join(SIDECAR, "scmk_maker_core.py"), encoding="utf-8").read().splitlines()
        self.assertEqual(len(old), len(new))
        diff = [(a, b) for a, b in zip(old, new) if a != b]
        self.assertEqual(len(diff), 1, diff)
        self.assertTrue(diff[0][0].startswith("BASE = ") and diff[0][1].startswith("BASE = "), diff)


if __name__ == "__main__":
    unittest.main(verbosity=2)
