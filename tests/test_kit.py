"""SC Mod Kit self-tests: run without the game.

    python -I tests/test_kit.py          (from the repo folder; Python 3.8+)

They load the kit's Python parts (the init python blocks of its .rpy files, not its screens) with small
stand-ins for Ren'Py, and test the tools. They cover what can be checked without the game: versions,
registration, warnings in plain words, hooks, keys, texts, the lock, file swaps, save data, archives,
the update check and the new-mod generator. The window and the game itself are tested with tools/scmk_test.
"""
import io
import os
import pickle
import re
import shutil
import sys
import tempfile
import textwrap
import types
import unittest
import zlib

REPO = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
KIT = os.path.join(REPO, "SCModKit")
TOOLS = os.path.join(REPO, "tools")
sys.path.insert(0, TOOLS)

import scmk_pack  # noqa: E402
import scmk_update_check  # noqa: E402

def _read(path, encoding=None):
    # read a whole file and close it
    if encoding is None:
        with open(path, "rb") as f:
            return f.read()
    with open(path, encoding=encoding, errors="replace") as f:
        return f.read()


def _write(path, data):
    with open(path, "wb") as f:
        f.write(data)


KIT_FILES = ["scmk_05_texts.rpy", "scmk_00_core.rpy", "scmk_15_hooks.rpy", "scmk_20_keys.rpy",
             "scmk_25_text.rpy", "scmk_30_lock.rpy", "scmk_35_swap.rpy", "scmk_50_data.rpy"]


def python_blocks(path):
    """[(priority, code)] of the 'init N python:' blocks of an .rpy file."""
    lines = _read(path, "utf-8").splitlines()
    out, i = [], 0
    while i < len(lines):
        m = re.match(r"^init\s+(-?\d+)\s+python\s*:", lines[i])
        if m:
            body = []
            i += 1
            while i < len(lines) and (not lines[i].strip() or lines[i].startswith(" ")):
                body.append(lines[i])
                i += 1
            out.append((int(m.group(1)), textwrap.dedent("\n".join(body))))
            continue
        i += 1
    return out


class Persistent(object):
    def __getattr__(self, name):
        return None


def make_renpy(tmp, files=None):
    """A stand-in for the parts of Ren'Py the kit's logic uses."""
    files = files or {}
    config = types.SimpleNamespace(
        keymap={"profile_once": ["K_F8"], "game_menu": ["K_ESCAPE"]}, underlay=[], start_interact_callbacks=[],
        interact_callbacks=[], periodic_callbacks=[], start_callbacks=[], after_load_callbacks=[],
        basedir=tmp, file_open_callback=None, version="0.15", developer=False)
    store = types.SimpleNamespace(persistent=Persistent(), NOT_FOUND_TRANSLATE="Translation not found")

    class FakeFile(io.BytesIO):
        pass

    renpy = types.SimpleNamespace(
        config=config, store=store, log=lambda msg: None, notify=lambda msg: None,
        restart_interaction=lambda: None, save_persistent=lambda: None, clear_keymap_cache=lambda: None,
        loadable=lambda p: p in files, file=lambda p: FakeFile(files[p]),
        get_filename_line=lambda: ("x.rpy", 1), map_event=lambda ev, name: False,
        Displayable=object, Render=lambda w, h: None, IgnoreEvent=Exception,
        loader=types.SimpleNamespace(load=lambda p: FakeFile(files[p])),
        show_screen=lambda *a, **k: None, get_screen=lambda name: None, has_label=lambda l: l == "start",
    )
    return renpy, config, store


def load_kit(files=None, active=None):
    tmp = tempfile.mkdtemp(prefix="scmk_test_")
    renpy, config, store = make_renpy(tmp, files)
    if active is not None:
        store.mod_support = types.SimpleNamespace(
            active={k: os.path.join(tmp, k) for k in active},
            metadata=lambda path: active[os.path.basename(path)])
    pygame = types.ModuleType("pygame_sdl2")
    for i, n in enumerate(["K_a", "K_F8", "K_SLASH", "K_PERIOD", "K_ESCAPE", "K_DELETE", "K_BACKSPACE", "K_LSHIFT",
                           "K_RSHIFT", "K_LCTRL", "K_RCTRL", "K_LALT", "K_RALT", "K_LGUI", "K_RGUI"]):
        setattr(pygame, n, 100 + i)
    pygame.KEYDOWN, pygame.KMOD_CTRL, pygame.KMOD_ALT, pygame.KMOD_SHIFT = 1, 2, 4, 8
    sys.modules["pygame_sdl2"] = pygame
    ns = {"renpy": renpy, "config": config, "persistent": store.persistent, "store": store,
          "Image": lambda p: ("Image", p), "Null": lambda: ("Null",), "im": types.SimpleNamespace(Data=lambda d, n: ("Data", n, d))}
    blocks = []
    for fn in KIT_FILES:
        for prio, code in python_blocks(os.path.join(KIT, fn)):
            blocks.append((prio, fn, code))
    for prio, fn, code in sorted(blocks, key=lambda b: (b[0], b[1])):
        exec(compile(code, fn, "exec"), ns)
    for k in ("scmk", "SCMK_HOOKS", "SCMK_KEYS"):
        setattr(store, k, ns[k])
    ns["_tmp"] = tmp
    return ns


class Versions(unittest.TestCase):
    def setUp(self):
        self.k = load_kit()

    def test_tuple(self):
        v = self.k["_scmk_vtuple"]
        self.assertEqual(v("1.2.20"), (1, 2, 20))
        self.assertEqual(v("1.2.0"), (1, 2))
        self.assertEqual(v("1.2.8b"), (1, 2, 8))

    def test_specs(self):
        ok = self.k["_scmk_version_ok"]
        self.assertTrue(ok("0.15", ">=0.15"))
        self.assertTrue(ok("0.16", ">=0.15,<1"))
        self.assertFalse(ok("0.14", ">=0.15"))
        self.assertTrue(ok("0.15", "==0.15.0"))
        self.assertTrue(ok("2.0", None))
        self.assertTrue(ok("0.15", "0.15"))


class Registration(unittest.TestCase):
    def test_register_and_warnings_are_plain(self):
        k = load_kit(active={"Other": {"name": "Other Mod", "version": "1.0"}})
        m = k["scmk"].register("MyTest", version="1.0", game=">=0.99", needs={"Other Mod": ">=2.0"})
        self.assertTrue(m.enabled)
        self.assertEqual(len(m.warnings), 2)
        for w in m.warnings:
            self.assertNotRegex(w, r"store\.|Traceback|\w+\.\w+\(")
        self.assertTrue(k["scmk"].has_mod("other mod"))
        self.assertFalse(k["scmk"].has_mod("Other Mod", ">=2"))

    def test_bad_id(self):
        k = load_kit()
        with self.assertRaises(ValueError):
            k["scmk"].register("my mod")

    def test_guard_switches_off(self):
        k = load_kit()
        m = k["scmk"].register("Crashy")

        @m.init
        def setup():
            raise RuntimeError("boom")
        self.assertFalse(m.enabled)
        self.assertTrue(any("boom" not in w for w in m.warnings))
        self.assertTrue(os.path.isfile(os.path.join(k["_tmp"], "mod_logs", "Crashy.txt")))
        self.assertIn("boom", _read(os.path.join(k["_tmp"], "mod_logs", "Crashy.txt"), "utf-8"))


class Hooks(unittest.TestCase):
    def test_chain_and_fallback(self):
        k = load_kit()
        a = k["scmk"].register("A")
        b = k["scmk"].register("B")

        class Target(object):
            def go(self, x):
                return x * 2
        a.wrap(Target, "go", lambda original, self, x: original(self, x) + 1)

        def broken(original, self, x):
            raise ValueError("broken")
        b.wrap(Target, "go", broken)
        self.assertEqual(Target().go(3), 7)          # B fell back to A's version, which calls the original
        self.assertEqual(Target().go(3), 7)
        infos = k["SCMK_HOOKS"]
        self.assertFalse(infos[1].active)
        self.assertEqual(k["_scmk_hooks_report"](), [("Target.go", ["A", "B"])])

    def test_inherited_method(self):
        k = load_kit()
        m = k["scmk"].register("A")

        class Base(object):
            def go(self):
                return "base"

        class Child(Base):
            pass
        self.assertTrue(m.wrap(Child, "go", lambda original, self: original(self) + "+"))
        self.assertEqual(Child().go(), "base+")
        self.assertEqual(Base().go(), "base")

    def test_missing_and_static(self):
        k = load_kit()
        m = k["scmk"].register("A")

        class T(object):
            @staticmethod
            def s():
                return 1
        self.assertFalse(m.wrap(T, "nope", lambda o: o()))
        self.assertFalse(m.wrap(T, "s", lambda o: o()))
        self.assertEqual(len(m.warnings), 1)         # the same plain warning once


class Keys(unittest.TestCase):
    def test_clash_and_rebind(self):
        k = load_kit()
        a = k["scmk"].register("A")
        b = k["scmk"].register("B")
        a.key("open", "K_SLASH", lambda: None, "Open A")
        b.key("open", "K_SLASH", lambda: None, lambda: "Open B")
        k["SCMK_KEYS_STATE"]["ready"] = True
        k["_scmk_keys_apply"]()
        ka, kb = [x for x in k["SCMK_KEYS"] if x.mod.id in ("A", "B")]
        self.assertEqual(ka.bound, "K_SLASH")
        self.assertEqual(kb.bound, "")
        self.assertTrue(kb.clash)
        self.assertIn("/", kb.note)                    # the key in player words, not K_SLASH
        self.assertEqual(kb.label_text(), "Open B")
        k["scmk_set_key"]("B.open", "K_PERIOD")
        self.assertEqual(kb.bound, "K_PERIOD")

    def test_dev_keys_are_no_clash(self):
        k = load_kit()
        a = k["scmk"].register("A")
        a.key("f8", "K_F8", lambda: None)
        k["_scmk_keys_apply"]()
        ka = [x for x in k["SCMK_KEYS"] if x.mod.id == "A"][0]
        self.assertFalse(ka.clash)                     # profile_once is a developer key


class Texts(unittest.TestCase):
    def test_fallback_and_placeholders(self):
        k = load_kit()
        k["store"].persistent.translation = "ru"
        self.assertIn("F8", k["scmk_t"]("key_taken", key="F8", mod="X", label="Y"))
        self.assertNotEqual(k["scmk_t"]("close"), "Close")
        self.assertEqual(k["scmk_t"]("no_such_text"), "no_such_text")

    def test_every_language_has_every_text(self):
        k = load_kit()
        texts = k["SCMK_TEXTS_BUILTIN"]
        for lang, d in texts.items():
            self.assertEqual(set(d), set(texts["en"]), lang)
            for key, value in d.items():
                self.assertEqual(set(re.findall(r"{(\w+)}", value)), set(re.findall(r"{(\w+)}", texts["en"][key])),
                                 "{} {}".format(lang, key))


class Lock(unittest.TestCase):
    def test_same_as_pack_tool(self):
        files = {"images/a.png": b"AAAA", "images/b.png": b"BB"}
        k = load_kit(files=files)
        m = k["scmk"].register("L")
        tmp = tempfile.mkdtemp()
        os.makedirs(os.path.join(tmp, "game", "images"))
        for n, d in files.items():
            _write(os.path.join(tmp, "game", *n.split("/")), d)
        key = scmk_pack.lock_key(tmp, list(files))
        files["x/check.gmx"] = scmk_pack.xor_stream(key, "x/check", b"hello")
        files["x/pic.webp.gmx"] = scmk_pack.xor_stream(key, "x/pic.webp", b"PICTURE")
        lock = m.lock(list(f for f in ("images/a.png", "images/b.png")), "x/check", b"hello")
        self.assertTrue(lock.ready())
        self.assertEqual(lock.data("x/pic.webp"), b"PICTURE")

    def test_wrong_build(self):
        k = load_kit(files={"x/check.gmx": b"zzzzz"})
        lock = k["scmk"].register("L").lock(("images/a.png",), "x/check", b"hello")
        self.assertFalse(lock.ready())


class Swap(unittest.TestCase):
    def test_swap_switch_and_clash(self):
        files = {"assets/A/a.png": b"MINE", "assets/B/a.png": b"THEIRS"}
        k = load_kit(files=files)
        a = k["scmk"].register("A")
        b = k["scmk"].register("B")
        state = {"on": True}
        self.assertTrue(a.swap_file("images/a.png", "assets/A/a.png", when=lambda: state["on"]))
        self.assertFalse(b.swap_file("images/a.png", "assets/B/a.png"))
        cb = k["config"].file_open_callback
        self.assertEqual(cb("images/a.png").read(), b"MINE")
        state["on"] = False
        self.assertIsNone(cb("images/a.png"))
        self.assertIsNone(cb("images/other.png"))


class SaveData(unittest.TestCase):
    def test_plain_only(self):
        k = load_kit()
        m = k["scmk"].register("S")
        k["store"].scmk_save_data = {}
        self.assertTrue(m.save_set("n", [1, {"a": (2, "x")}]))
        self.assertEqual(m.save_get("n"), [1, {"a": (2, "x")}])
        with self.assertRaises(TypeError):
            m.save_set("bad", object())
        self.assertEqual(m.save_get("missing", 5), 5)

    def test_outside_a_game(self):
        k = load_kit()
        m = k["scmk"].register("S")
        self.assertFalse(m.save_set("n", 1))
        self.assertEqual(m.save_get("n", 0), 0)


class Archives(unittest.TestCase):
    def test_round_trip(self):
        tmp = tempfile.mkdtemp()
        p = os.path.join(tmp, "a.rpa")
        scmk_pack.build_rpa(p, [("img/a.png", b"123"), ("img/b.png", b"")])
        self.assertEqual(scmk_pack.read_rpa(p), {"img/a.png": b"123", "img/b.png": b""})

    def test_refuses_code_in_an_index(self):
        class Evil(object):
            def __reduce__(self):
                return (print, ("should never run",))
        tmp = tempfile.mkdtemp()
        p = os.path.join(tmp, "evil.rpa")
        idx = zlib.compress(pickle.dumps({"a": Evil()}, 2))
        head = b"RPA-3.0 %016x %08x\n" % (len(b"RPA-3.0 0000000000000000 00000000\n"), 0)
        _write(p, head + idx)
        with self.assertRaises(pickle.UnpicklingError):
            scmk_pack.rpa_index(p)


class UpdateCheck(unittest.TestCase):
    def test_inheritance(self):
        syms = {"function": {"StatusInterface.apply_status"}, "bases": {"Hero": ["EAPInterface", "StatusInterface"]}}
        self.assertTrue(scmk_update_check.has_method(syms, "Hero", "apply_status"))
        self.assertFalse(scmk_update_check.has_method(syms, "Hero", "nope"))


class NewMod(unittest.TestCase):
    def test_every_template(self):
        out = tempfile.mkdtemp()
        import subprocess
        for tpl in ("MyMod", "MyPictures", "MyTweak", "MyTranslation", "MyAddon"):
            new_id = "Gen" + tpl[2:]
            r = subprocess.run([sys.executable, "-I", os.path.join(TOOLS, "scmk_new.py"), new_id, "--from", tpl,
                                "--out", out], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertNotIn("an old name is still", r.stdout, r.stdout)
            folder = os.path.join(out, new_id)
            for root, _, fs in os.walk(folder):
                for fn in fs:
                    self.assertNotIn(tpl.lower(), fn.lower())
        shutil.rmtree(out, ignore_errors=True)


if __name__ == "__main__":
    unittest.main(verbosity=2)
