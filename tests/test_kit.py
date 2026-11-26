"""SC Mod Kit self-tests: run without the game.

    python -I tests/test_kit.py          (from the repo folder; Python 3.8+)

They load the kit's Python parts (the init python blocks of its .rpy files, not its screens) with small
stand-ins for Ren'Py, and test the tools. They cover what can be checked without the game: versions,
registration, warnings in plain words, hooks, keys, texts, the lock, file swaps, save data, archives,
the update check and the new-mod generator. The window and the game itself are tested with tools/scmk_test.
"""
import io
import json
import os
import pickle
import re
import shutil
import sys
import tempfile
import textwrap
import types
import zipfile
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


KIT_FILES = sorted(f for f in os.listdir(KIT) if f.startswith("scmk_") and f.endswith(".rpy"))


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
        label_callbacks=[], label_overrides={}, basedir=tmp, gamedir=os.path.join(tmp, "game"),
        file_open_callback=None, version="0.15", developer=False, exception_handler=None, has_autosave=False,
        autosave_slots=10, image_cache_size_mb=400, predict_statements=32, save=True)
    store = types.SimpleNamespace(persistent=Persistent(), NOT_FOUND_TRANSLATE="Translation not found",
                                  main_menu=True, _in_replay=None)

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
        hide_screen=lambda *a, **k: None, has_screen=lambda name: False, context_nesting_level=lambda: 0,
        force_autosave=lambda *a, **k: None, pause=lambda *a, **k: None,
        game=types.SimpleNamespace(CONTROL_EXCEPTIONS=(ControlFlow,),
                                   preferences=types.SimpleNamespace(gl_framerate=None, gl_powersave="auto")),
    )
    renpy.renpy = renpy
    return renpy, config, store


class ControlFlow(Exception):
    """Stands in for Ren'Py's jumps and returns (renpy.game.CONTROL_EXCEPTIONS)."""


class _Base1(object):
    pass


class _Base2(object):
    pass


class _Styles(object):
    def __init__(self):
        self.default = types.SimpleNamespace(font="DejaVuSans.ttf")
        self.button_text = types.SimpleNamespace(font="DejaVuSans.ttf")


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
    renpy.style = types.SimpleNamespace(styles={})
    ns = {"renpy": renpy, "config": config, "persistent": store.persistent, "store": store,
          "Image": lambda p: ("Image", p), "Null": lambda: ("Null",), "im": types.SimpleNamespace(Data=lambda d, n: ("Data", n, d)),
          "BarValue": _Base1, "DictEquality": _Base2, "style": _Styles(), "Style": lambda base: types.SimpleNamespace(),
          "DictInputValue": lambda d, key, **kw: types.SimpleNamespace(d=d, key=key)}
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
        self.assertEqual(k["_scmk_hooks_report"](), [("Target.go", ["B", "A"])])     # in the order they run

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
        self.assertEqual(len(m.warnings), 1)         # a plain warning
        self.assertTrue(m.wrap(T, "s", lambda o: o() + 1))
        self.assertEqual(T.s(), 2)
        self.assertEqual(T().s(), 2)

    def test_class_method_and_property(self):
        k = load_kit()
        m = k["scmk"].register("A")

        class T(object):
            base = 10

            @classmethod
            def make(cls, x):
                return cls.base + x

            @property
            def size(self):
                return 3
        self.assertTrue(m.wrap(T, "make", lambda original, cls, x: original(cls, x) * 2))
        self.assertTrue(m.wrap(T, "size", lambda original, self: original(self) + 1))
        self.assertEqual(T.make(1), 22)
        self.assertEqual(T().size, 4)

    def test_unwrap_and_order(self):
        k = load_kit()
        a, b, c = [k["scmk"].register(n) for n in ("A", "B", "C")]

        class Base(object):
            def go(self):
                return ""

        class T(Base):
            pass
        a.wrap(T, "go", lambda o, s: o(s) + "a")
        b.wrap(T, "go", lambda o, s: o(s) + "b")               # newest runs first: b's original is a's
        c.wrap(T, "go", lambda o, s: o(s) + "c", after=["A"])  # runs after A, inside it
        self.assertEqual(T().go(), "cab")
        self.assertEqual(k["_scmk_hooks_report"](), [("T.go", ["B", "A", "C"])])
        for mod in (a, b, c):
            self.assertTrue(mod.unwrap(T, "go"))
        self.assertNotIn("go", T.__dict__)                    # the inherited method shows again
        self.assertEqual(T().go(), "")

    def test_errors_from_the_game_pass_through(self):
        k = load_kit()
        m = k["scmk"].register("A")

        class T(object):
            def go(self, how):
                if how == "jump":
                    raise ControlFlow("jump")
                raise KeyError("the game's own bug")
        m.wrap(T, "go", lambda original, self, how: original(self, how))
        with self.assertRaises(ControlFlow):
            T().go("jump")
        with self.assertRaises(KeyError):
            T().go("bug")
        hook = [h for h in k["SCMK_HOOKS"] if h.mod == "A"][0]
        self.assertTrue(hook.active)                          # not the hook's fault: it stays on
        self.assertEqual(m.warnings, [])


class Events(unittest.TestCase):
    def test_order_errors_and_custom(self):
        k = load_kit()
        a, b = k["scmk"].register("A"), k["scmk"].register("B")
        seen = []
        a.on("A.hello", lambda e: seen.append(("a", e.who)))

        def broken(e):
            raise ValueError("x")
        b.on("A.hello", broken)
        b.on("A.hello", lambda e: seen.append(("b", e.who)))
        k["scmk"].emit("A.hello", who=1)
        k["scmk"].emit("A.hello", who=2)
        self.assertEqual(seen, [("a", 1), ("b", 1), ("a", 2), ("b", 2)])
        self.assertEqual(len(b.warnings), 1)

    def test_orgasm_from_the_game(self):
        k = load_kit()
        store = k["store"]

        class Status(object):
            def __init__(self, key):
                self.key = key

        class Hero(object):
            def apply_status(self, status):
                return True
        store.Hero, store.orgasm_status = Hero, Status("orgasm")
        store.hero = Hero()
        m = k["scmk"].register("A")
        got = []
        m.on("orgasm", lambda e: got.append(e.status.key))
        m.on("status_gained", lambda e: got.append(("any", e.status.key, e.hero)))
        k["SCMK_EVENT_STATE"]["ready"] = True
        for ev in list(k["SCMK_LISTENERS"]):
            k["_scmk_ev_install"](ev)
        store.hero.apply_status(Status("tired"))
        store.hero.apply_status(Status("orgasm"))
        Hero().apply_status(Status("orgasm"))                 # not the heroine
        self.assertEqual(got, [("any", "tired", True), ("any", "orgasm", True), "orgasm", ("any", "orgasm", False)])


class GamePage(unittest.TestCase):
    def test_page_and_saving_rules(self):
        k = load_kit()
        page = k["scmk"].me.page
        keys = [i.key for i in page.items if i.key]
        for key in ("scmk_g_crash", "scmk_g_autosave", "scmk_g_pauses", "scmk_g_cache"):
            self.assertIn(key, keys)
        store = k["store"]
        self.assertFalse(k["scmk_can_save"]())                # main menu
        store.main_menu = False
        store.game = types.SimpleNamespace(is_normal_difficulty=lambda: False)
        self.assertFalse(k["scmk_can_save"]())                # hard: the game has no saves there
        store.game = types.SimpleNamespace(is_normal_difficulty=lambda: True)
        self.assertTrue(k["scmk_can_save"]())
        store._in_replay = "some_label"
        self.assertFalse(k["scmk_can_save"]())

    def test_crash_blame(self):
        k = load_kit(active={"SCModKit": {"name": "SC Mod Kit"}, "Pics": {"name": "Pics"}})
        blame = k["scmk_blame"]
        self.assertEqual(blame(["game/script.rpy", "mods/Pics/pics.rpy"]), "Pics")
        self.assertEqual(blame(["mods/Pics/pics.rpy", "game/source/core/battle.rpy"]), "Pics")   # a mod called the game
        self.assertIsNone(blame(["game/script.rpy", "renpy/display/core.py"]))                     # the game's own
        self.assertIsNone(blame(["mods/SCModKit/scmk_15_hooks.rpy", "game/source/core/battle.rpy"]))  # passed through the kit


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


class DataMods(unittest.TestCase):
    def setUp(self):
        self.k = load_kit()
        self.check = self.k["scmk_json_check"]

    def test_mistakes_in_plain_words(self):
        data, errors = self.check('{\n  "game": ">=0.15",\n  "settings": [\n    {"toggle": "a_on", "label": "On"}\n    {"note": "x"}\n  ]\n}')
        self.assertIsNone(data)
        self.assertEqual(errors, ["line 5: a comma is missing (between two entries, after a value)"])
        data, errors = self.check('{"version": "1.0", "rules": [{"on": "battle_won", "add": {"stamina": "$nope"}}]}')
        text = " | ".join(errors)
        self.assertIn("goes in mod.json", text)
        self.assertIn("\"on\" is when it happens", text)
        self.assertIn("\"nope\" is not a setting", text)
        _, errors = self.check('{"settings": [{"slider": "s", "label": "S", "min": 5, "max": 1}]}')
        self.assertIn("min smaller than max", errors[0])
        _, errors = self.check('{"numbers": {"lowercase_name": 1}}')
        self.assertIn("CAPITALS", errors[0])

    def test_every_shipped_file_is_right(self):
        for root, _, files in os.walk(REPO):
            if "scmk.json" in files and ".git" not in root:
                data, errors = self.check(_read(os.path.join(root, "scmk.json"), "utf-8"))
                self.assertEqual(errors, [], root)
                self.assertIsInstance(data, dict)

    def test_rules_change_the_heroine(self):
        k = self.k
        store = k["store"]

        class Status(object):
            def __init__(self, key):
                self.key = key

        class Hero(object):
            stamina, energy = 100, 50

            def apply_status(self, status):
                return True
        store.Hero, store.orgasm_status, store.hero = Hero, Status("orgasm"), Hero()
        store.main_menu = False
        store.game = types.SimpleNamespace(is_normal_difficulty=lambda: True, day=1)
        k["renpy"].random = types.SimpleNamespace(random=lambda: 0.5)
        data, errors = self.check(json.dumps({
            "settings": [{"toggle": "t_on", "label": "On"}, {"slider": "t_n", "label": "N", "min": 0, "max": 99, "default": 30}],
            "rules": [{"on": "orgasm", "if": "t_on", "add": {"stamina": "$t_n"}, "mult": {"energy": 0.5}},
                      {"on": "orgasm", "if": "!t_on", "set": {"stamina": 1}}]}))
        self.assertEqual(errors, [])
        tmp = tempfile.mkdtemp()
        os.makedirs(os.path.join(tmp, "Data"))
        _write(os.path.join(tmp, "Data", "scmk.json"), json.dumps(data).encode("utf-8"))
        m = k["_scmk_data_load"]("Data", {"path": os.path.join(tmp, "Data"), "version": "1.0", "name": "Data"})
        self.assertTrue(m.enabled)
        k["SCMK_EVENT_STATE"]["ready"] = True
        k["_scmk_ev_install"]("orgasm")
        store.hero.apply_status(Status("orgasm"))
        self.assertEqual((store.hero.stamina, store.hero.energy), (130, 25))
        store.persistent.t_on = False
        store.hero.apply_status(Status("orgasm"))
        self.assertEqual(store.hero.stamina, 1)


class ModMaker(unittest.TestCase):
    def test_same_files_as_the_generator(self):
        k = load_kit()
        import subprocess
        out = tempfile.mkdtemp()
        for tpl in ("NoCodeRules", "NoCodeBalance", "NoCodePictures"):
            mod_id = "Made" + tpl[6:]
            r = subprocess.run([sys.executable, "-I", os.path.join(TOOLS, "scmk_new.py"), mod_id, "--from", tpl,
                                "--author", "Ann", "--out", out], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            made = k["scmk_maker_files"](tpl, mod_id, author="Ann")
            on_disk = {}
            for root, _, fs in os.walk(os.path.join(out, mod_id)):
                for f in fs:
                    full = os.path.join(root, f)
                    on_disk[os.path.relpath(full, os.path.join(out, mod_id)).replace(os.sep, "/")] = _read(full, "utf-8")
            self.assertEqual(made, on_disk, tpl)
            self.assertEqual(self_check(k, made["scmk.json"]), [])
        shutil.rmtree(out, ignore_errors=True)

    def test_templates_copy_is_current(self):
        import subprocess
        r = subprocess.run([sys.executable, "-I", os.path.join(TOOLS, "scmk_maker_sync.py"), "--check"],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_bad_names(self):
        k = load_kit()
        tmp = tempfile.mkdtemp()
        with self.assertRaises(ValueError):
            k["scmk_maker_make"]("NoCodeRules", "", "", "me", tmp)
        k["scmk_maker_make"]("NoCodeRules", "Mine", "", "me", tmp)
        with self.assertRaises(ValueError):
            k["scmk_maker_make"]("NoCodeRules", "Mine", "", "me", tmp)


class DesktopApp(unittest.TestCase):
    """The Mod Maker app's logic (its window is checked by hand)."""

    def test_make_edit_check_zip_install(self):
        sys.path.insert(0, os.path.join(TOOLS, "SCModMaker"))
        import scmk_maker_core as core
        sys.path.pop(0)
        out = tempfile.mkdtemp()
        m = core.Mod(core.new_mod("NoCodeRules", "AppTest", "App Test", "Ann", out))
        self.assertEqual(m.check(), [])
        m.rules().append({"on": "battle_end", "won": True, "add": {"energy": 5}})
        m.texts("ru")["ui.x"] = "y"
        self.assertEqual(m.check(), [])
        m.save()
        self.assertEqual(core.Mod(m.folder).clean(), m.clean())
        m.rules().append({"on": "sunrise"})
        self.assertTrue(m.check())
        with self.assertRaises(ValueError):          # the zip refuses a mod with mistakes on disk
            m.save()
            core.release_zip(m.folder, out)
        m.rules().pop()
        m.save()
        z = core.release_zip(m.folder, out)
        self.assertIn("AppTest/scmk.json", zipfile.ZipFile(z).namelist())
        game = os.path.join(out, "game")
        os.makedirs(game)
        _write(os.path.join(game, "Game.exe"), b"")
        core.install(m.folder, game)
        self.assertEqual(json.loads(_read(os.path.join(game, "mods", "enabled.json"), "utf-8")), ["AppTest", "SCModKit"])
        shutil.rmtree(out, ignore_errors=True)


def self_check(k, text):
    return k["scmk_json_check"](text)[1]


class Reference(unittest.TestCase):
    def test_every_doc_link_works(self):
        bad = []
        for root, dirs, files in os.walk(REPO):
            dirs[:] = [d for d in dirs if d != ".git"]
            for f in files:
                if f.endswith(".md"):
                    p = os.path.join(root, f)
                    for m in re.finditer(r"\]\(([^)#]+?)(#[^)]*)?\)", _read(p, "utf-8")):
                        link = m.group(1)
                        if not link.startswith("http") and not os.path.exists(os.path.normpath(os.path.join(root, link))):
                            bad.append("{}: {}".format(os.path.relpath(p, REPO), link))
        self.assertEqual(bad, [])

    def test_up_to_date_and_complete(self):
        import scmk_docs
        text, missing = scmk_docs.build()
        self.assertEqual(missing, [])
        self.assertEqual(_read(scmk_docs.OUT, "utf-8"), text, "run python -I tools/scmk_docs.py")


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
        for tpl in ("MyMod", "MyPictures", "MyTweak", "MyTranslation", "MyAddon",
                    "NoCodePictures", "NoCodeBalance", "NoCodeRules"):
            new_id = "Gen" + tpl[2:] if tpl.startswith("My") else "GenNC" + tpl[6:]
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
