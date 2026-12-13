"""SC Mod Kit self-tests: run without the game.

    python -I tests/test_kit.py          (from the repo folder; Python 3.8+)

They load the kit's Python parts (the init python blocks of its .rpy files, not its screens) with small
stand-ins for Ren'Py, and test the tools. They cover what can be checked without the game: versions,
registration, warnings in plain words, hooks, keys, texts, the lock, file swaps, save data, archives,
the update check and the new-mod generator. The window and the game itself are tested with tools/scmk_test.
"""
import copy
import io
import json
import math
import os
import pickle
import re
import shutil
import sys
import tempfile
import textwrap
import time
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
import scmk_translate  # noqa: E402
import scmk_convert  # noqa: E402

# every temp folder the tests make is removed when they end
_TMPS = []
_mkdtemp = tempfile.mkdtemp


def _tracked_mkdtemp(*args, **kwargs):
    d = _mkdtemp(*args, **kwargs)
    _TMPS.append(d)
    return d


tempfile.mkdtemp = _tracked_mkdtemp


@__import__("atexit").register
def _remove_tmps():
    for d in _TMPS:
        shutil.rmtree(d, ignore_errors=True)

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
        autosave_slots=10, image_cache_size_mb=400, predict_statements=32, save=True,
        save_json_callbacks=[], screen_width=1920, screen_height=1080, python_exit_callbacks=[])
    store = types.SimpleNamespace(persistent=Persistent(), NOT_FOUND_TRANSLATE="Translation not found",
                                  main_menu=True, _in_replay=None)

    class FakeFile(io.BytesIO):
        pass

    renpy = types.SimpleNamespace(
        config=config, store=store, log=lambda msg: None, notify=lambda msg: None,
        restart_interaction=lambda: None, save_persistent=lambda: None, clear_keymap_cache=lambda: None,
        loadable=lambda p: p in files, file=lambda p: FakeFile(files[p]),
        get_filename_line=lambda: ("x.rpy", 1), map_event=lambda ev, name: False,
        Displayable=FakeRenpyObject, Render=lambda w, h: None, IgnoreEvent=Exception,
        loader=types.SimpleNamespace(load=lambda p: FakeFile(files[p])),
        show_screen=lambda *a, **k: None, get_screen=lambda name: None, has_label=lambda l: l == "start",
        hide_screen=lambda *a, **k: None, has_screen=lambda name: False, context_nesting_level=lambda: 0,
        force_autosave=lambda *a, **k: None, pause=lambda *a, **k: None, load=lambda *a, **k: None,
        game=types.SimpleNamespace(CONTROL_EXCEPTIONS=(ControlFlow,),
                                   preferences=types.SimpleNamespace(gl_framerate=None, gl_powersave="auto")),
    )
    renpy.renpy = renpy
    renpy.session = {}              # Ren'Py's: kept through a reload of the scripts
    renpy._files = files            # the tests' file table (a test changes a file in it, as a modder saving one)
    renpy.display = types.SimpleNamespace(im=make_fake_im())
    renpy.music = FakeMusic()
    return renpy, config, store


class FakeMusic(object):
    # renpy.music, recording: what was played on which channel, what stopped; `playing` is what each channel plays now
    def __init__(self):
        self.channels, self.plays, self.stops, self.playing = {}, [], [], {}

    def register_channel(self, name, mixer=None, loop=None, **kw):
        self.channels[name] = mixer

    def play(self, path, channel=None, loop=None, relative_volume=1.0, **kw):
        self.plays.append((channel, path, relative_volume))
        self.playing[channel] = path

    def stop(self, channel=None, fadeout=None, **kw):
        self.stops.append((channel, fadeout))
        self.playing.pop(channel, None)

    def get_playing(self, channel=None):
        return self.playing.get(channel)


class FakeSurface(object):
    """A loaded picture: its size and what was done to it."""

    def __init__(self, size, steps):
        self.size, self.steps = size, steps

    def get_size(self):
        return self.size


def make_fake_im():
    """Ren'Py's image manipulators, reduced to recording what each one does."""
    im = types.SimpleNamespace()

    class ImageBase(object):
        def __init__(self, *args, **properties):
            self.cache = properties.pop("cache", True)
            self.identity = (type(self).__name__,) + args

    class Image(ImageBase):
        def __init__(self, filename, **properties):
            super(Image, self).__init__(filename, **properties)
            self.filename = filename

        def load(self, *args, **kwargs):
            return FakeSurface((1920, 1080), [("file", self.filename)])

        def __eq__(self, other):
            # as Ren'Py's: two Images of one file are equal
            return type(other) is type(self) and other.filename == self.filename

        def __ne__(self, other):
            return not self == other

        def __hash__(self):
            return hash(self.filename)

    def op(name):
        class Op(ImageBase):
            def __init__(self, child, *params, **properties):
                super(Op, self).__init__(child, *params, **properties)
                self.child, self.params = child, params

            def load(self):
                s = self.child.load()
                return FakeSurface(s.size, s.steps + [(name,) + tuple(self.params)])
        Op.__name__ = name
        return Op

    class Composite(ImageBase):
        def __init__(self, size, *args, **properties):
            super(Composite, self).__init__(size, *args, **properties)
            self.size, self.parts = size, args

        def load(self):
            base = self.parts[1].load()
            top = self.parts[3].load()
            return FakeSurface(self.size, base.steps + [("layer", top.steps)])

    class Matrix(object):
        def __init__(self, names):
            self.names = names

        def __mul__(self, other):
            return Matrix(other.names + self.names)

        def __repr__(self):
            return "+".join(self.names)

    im.ImageBase, im.Image, im.Composite = ImageBase, Image, Composite
    im.MatrixColor, im.Flip, im.Crop, im.Scale = op("color"), op("flip"), op("crop"), op("scale")
    im.matrix = types.SimpleNamespace(
        brightness=lambda b: Matrix(["brightness"]), saturation=lambda s: Matrix(["saturation"]),
        contrast=lambda c: Matrix(["contrast"]), tint=lambda r, g, b: Matrix(["tint"]),
        opacity=lambda o: Matrix(["opacity"]))
    return im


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
          "DictInputValue": lambda d, key, **kw: types.SimpleNamespace(d=d, key=key), "NoRollback": FakeNoRollback}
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

    def test_version_said_the_same_everywhere(self):
        # 0.9.23's review: the kit's version is one number in every place a player or a tool reads it (SCMK_VERSION,
        # mod.json, the six READMEs' first line, README.md's status, the CHANGELOG's top entry), and README.md never
        # names a step ("0.9.23") as if it were a version
        version = json.loads(_read(os.path.join(REPO, "SCModKit", "mod.json"), "utf-8"))["version"]
        self.assertEqual(self.k["SCMK_VERSION"], version)
        for f in sorted(os.listdir(os.path.join(REPO, "SCModKit"))):
            if f.startswith("README") and f.endswith(".txt"):
                first = _read(os.path.join(REPO, "SCModKit", f), "utf-8").splitlines()[0]
                self.assertRegex(first, r"(?<![\d.])" + re.escape(version) + r"(?![\d.])", f)
        readme = _read(os.path.join(REPO, "README.md"), "utf-8")
        status = readme[readme.index("## Status"):]
        self.assertTrue(status.split("\n", 1)[1].startswith(version + ","), status[:80])
        # 1.0's steps are named 1.0.1 to 1.0.17 (kit 0.9.23 was the first step's version): none is a version yet,
        # but the kit's own version since 1.0.1
        # (1.1.5, after a player's bug in 1.0.1: nor one released since, as the CHANGELOG's "release" entries name them)
        released = set(re.findall(r"(?m)^## (\S+) \([^)]*release\)", _read(os.path.join(REPO, "CHANGELOG.md"), "utf-8")))
        steps = re.findall(r"(?<![\d.])1\.0\.(?:[1-9]|1[0-7])(?![\d.])", readme)
        self.assertEqual([s for s in steps if s != version and s not in released], [])
        top = re.search(r"(?m)^## (\S+) ", _read(os.path.join(REPO, "CHANGELOG.md"), "utf-8")).group(1)
        self.assertEqual(top, version)

    def test_changelog_release_entry(self):
        # 0.9.23: the release's entry is a download (a test build), and names the two zips players and modders get
        # 1.0.3: the newest entry with a download (versions without one, like 0.9.23, say "no download")
        # 1.0.17: from 1.0.0 the entry with a download says "release" and names SCModKit-<v>.zip and -modder.zip; the
        # kit's own version is that entry's (the version being shipped has its download)
        text = _read(os.path.join(REPO, "CHANGELOG.md"), "utf-8").replace("\r\n", "\n")
        m = re.search(r"(?m)^## (\S+) \([^)]*(test build|release)\)", text)
        version, kind = m.group(1), m.group(2)
        start = text.index("\n## " + version + " ")
        entry = text[start:text.index("\n## ", start + 1)]
        heading = entry.strip().splitlines()[0]
        self.assertNotIn("no download", heading)
        for h in re.findall(r"(?m)^## .*$", text[:start]):
            self.assertIn("no download", h)          # every entry above it says it has none
        tag = "" if kind == "release" else "-wip"
        for name in ("SCModKit-{}{}.zip".format(version, tag), "SCModKit-{}{}-modder.zip".format(version, tag)):
            self.assertIn(name, entry)
        mj = json.loads(_read(os.path.join(KIT, "mod.json"), "utf-8"))
        self.assertEqual(mj["version"], version)
        self.assertEqual(kind, "release" if version.split(".")[0] != "0" else "test build")

    def test_repo_carries_no_archive(self):
        # 1.1.5 (a player's bug in 1.0.1): the modder download is this repo, and the game reads every .rpa or .rpi under its
        # folders at boot; SC Mod Studio's test archives (a broken RPA-2.0 among them) stopped a game the modder zip
        # was unzipped into. No file in the repo has those endings (the Studio's test archives end in .fixture)
        skip = {".git", "node_modules", "target", "dist", "build", "__pycache__", "app"}
        found = []
        for root, dirs, files in os.walk(REPO):
            dirs[:] = [d for d in dirs if d not in skip]
            found += [os.path.join(root, f) for f in files if f.lower().endswith((".rpa", ".rpi"))]
        self.assertEqual(found, [])

    def test_readmes_say_1_0_0(self):
        # 1.0.17: the kit's six READMEs and README.md's status say 1.0.0, not a test build, in their own words
        # 1.0.1: the release they say is the kit's version (1.0.0 or later)
        version = json.loads(_read(os.path.join(KIT, "mod.json"), "utf-8"))["version"]
        self.assertNotEqual(version.split(".")[0], "0")
        test_words = {"": "test build", ".ru": "тестовая сборка", ".de": "Testversion", ".fr": "version de test",
                      ".es": "versión de prueba", ".zh-Hans": "测试版"}
        for lang, words in test_words.items():
            first = _read(os.path.join(KIT, "README{}.txt".format(lang)), "utf-8").splitlines()[0]
            self.assertRegex(first, r"^SC Mod Kit " + re.escape(version) + r"(?![\d.])", lang)
            self.assertNotIn(words, first, lang)
        readme = _read(os.path.join(REPO, "README.md"), "utf-8")
        status = readme.split("## Status\n")[1].split("\n## ")[0]
        self.assertTrue(status.startswith(version), status[:40])
        self.assertNotIn("about half of what", status)
        self.assertNotIn("-wip.zip", readme)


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

    def test_need_on_a_mod_that_is_off(self):
        # 1.1 (a player's report): Battle Motion said it needed SC Motion 0.3.1 when SC Motion 0.3.1 was there but had
        # switched itself off (old Gallery Motion files): the warning says that, and points to the other's notice
        k = load_kit()
        b = k["scmk"].register("B", version="0.3.1")
        b.enabled = False
        a = k["scmk"].register("A", version="1.0", needs={"B": ">=0.2.4"})
        self.assertEqual(a.warnings, [k["scmk_t"]("w_needs_off", other="B")])
        self.assertIn("switched itself off", a.warnings[0])
        c = k["scmk"].register("C", version="1.0", needs={"B": ">=0.4"})       # too old as well: the usual warning
        self.assertEqual(c.warnings, [k["scmk_t"]("w_needs", other="B", spec=">=0.4")])
        d = k["scmk"].register("D", version="1.0", needs={"Gone": ">=1.0"})    # not there: the usual warning
        self.assertEqual(d.warnings, [k["scmk_t"]("w_needs", other="Gone", spec=">=1.0")])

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


    def test_guarded_function_stays_off(self):
        k = load_kit()
        m = k["scmk"].register("A")
        calls = []

        @m.guard
        def tick():
            calls.append(1)
            raise ValueError("x")
        self.assertIsNone(tick())
        self.assertIsNone(tick())
        self.assertEqual(calls, [1])
        self.assertTrue(m.enabled)

    def test_data_events_are_the_kits(self):
        k = load_kit()
        # a battle's turn and close-up events are for code only (rules for them come with no-code skills, 0.7)
        self.assertEqual(sorted(k["SCMK_DATA_EVENTS"]),
                         sorted(e for e in k["SCMK_EVENTS"] if e != "label" and e not in k["SCMK_CODE_ONLY_EVENTS"]))


class ModJson(unittest.TestCase):
    # issue #1: one mod.json per mod; its "needs" (SCModKit included) and "game" win over the old kit=, needs=,
    # game= and scmk.json's "kit"; the old ones are the fallback
    def kit(self, mods):
        # mods: {folder: (game's metadata, mod.json as a dict, bytes, or None for no file)}
        k = load_kit(active={f: meta for f, (meta, mj) in mods.items()})
        for f, (meta, mj) in mods.items():
            root = k["store"].mod_support.active[f]
            os.makedirs(root, exist_ok=True)
            if mj is not None:
                _write(os.path.join(root, "mod.json"), mj if isinstance(mj, bytes) else json.dumps(mj).encode("utf-8"))
        return k

    def mj(self, mod_id, **more):
        d = {"schema_version": 1, "id": mod_id, "name": mod_id, "version": "1.0", "author": "me"}
        d.update(more)
        return d

    def log(self, k, mod_id):
        p = os.path.join(k["_tmp"], "mod_logs", mod_id + ".txt")
        return _read(p, "utf-8") if os.path.isfile(p) else ""

    def needs_warnings(self, k, m):
        return [w for w in m.warnings if w.startswith(k["scmk_t"]("w_needs", other="", spec="").split(" ")[0])]

    def test_mod_json_needs_win(self):
        k = self.kit({"A": ({"name": "A"}, self.mj("A", needs={"scmodkit": ">=9.0"}))})
        m = k["scmk"].register("A", kit=">=0.3")
        self.assertFalse(m.enabled)
        self.assertTrue(any("9.0" in w for w in m.warnings))
        log = self.log(k, "A")
        self.assertIn(">=9.0", log)
        self.assertIn(">=0.3", log)
        self.assertIn("following mod.json", log)
        k = self.kit({"B": ({"name": "B"}, self.mj("B", needs={"SCModKit": ">=0.3"}))})
        self.assertTrue(k["scmk"].register("B", kit=">=9.0").enabled)

    def test_kit_fallback_without_entry(self):
        for mj in ({"name": "A", "author": "me", "version": "1.0"}, self.mj("A", needs={"Other": ">=1"})):
            k = self.kit({"A": ({"name": "A"}, mj), "Other": ({"name": "Other", "version": "1.0"}, None)})
            m = k["scmk"].register("A", kit=">=9.0")
            self.assertFalse(m.enabled)
            self.assertIn("move it into mod.json", self.log(k, "A"))

    def test_equal_ranges_are_quiet(self):
        k = self.kit({"A": ({"name": "A"}, self.mj("A", game=">=0.15", needs={"SCModKit": ">=0.3"}))})
        m = k["scmk"].register("A", kit=">=0.3", game=">=0.15")
        self.assertTrue(m.enabled)
        log = self.log(k, "A")
        self.assertNotIn("following mod.json", log)
        self.assertNotIn("move it into mod.json", log)
        self.assertEqual(m.warnings, [])

    def test_needs_per_mod(self):
        k = self.kit({"A": ({"name": "A"}, self.mj("A", needs={"Other": ">=2.0"})),
                      "Other": ({"name": "Other", "version": "1.5"}, None)})
        m = k["scmk"].register("A", needs={"Other": ">=1.0"})
        needs = self.needs_warnings(k, m)
        self.assertEqual(len(needs), 1)
        self.assertIn("2.0", needs[0])
        # the same mod by display name in the code and by id in mod.json, not installed: one notice
        k = self.kit({"A": ({"name": "A"}, self.mj("A", needs={"SCMotion": ">=1"}))})
        m = k["scmk"].register("A", needs={"SC Motion": ">=1"})
        self.assertEqual(len(self.needs_warnings(k, m)), 1)
        self.assertIn("SC Motion", self.needs_warnings(k, m)[0])     # the code's readable name, mod.json's range
        # a need only the code names is still checked, and the author is asked to move it
        k = self.kit({"A": ({"name": "A"}, self.mj("A", needs={"SCModKit": ">=0.3"}))})
        m = k["scmk"].register("A", needs={"Third": ">=1"})
        self.assertEqual(len(self.needs_warnings(k, m)), 1)
        self.assertIn("Third", self.log(k, "A"))
        self.assertIn("move it into mod.json", self.log(k, "A"))

    def test_game_from_mod_json(self):
        k = self.kit({"A": ({"name": "A"}, self.mj("A", game=">=9.0"))})
        m = k["scmk"].register("A", game=">=0.15")
        games = [w for w in m.warnings if "9.0" in w]
        self.assertEqual(len(games), 1)
        self.assertEqual(len(m.warnings), 1)

    def test_broken_mod_json(self):
        good = json.dumps(self.mj("A", needs={"SCModKit": ">=9.0"})).encode("utf-8")
        k = self.kit({"A": ({"name": "A"}, b"\xef\xbb\xbf" + good)})
        self.assertFalse(k["scmk"].register("A").enabled)          # read through its BOM
        bad_needs = json.dumps(self.mj("A", needs=["x"])).encode("utf-8")
        for raw in (b"[1]", b"7", b"not json", bad_needs):
            k = self.kit({"A": ({"name": "A"}, raw)})
            m = k["scmk"].register("A", kit=">=9.0", game=">=0.15")
            self.assertFalse(m.enabled, raw)                        # the code's kit= is used
            self.assertIn("mod.json", self.log(k, "A"))

    def test_mod_json_check(self):
        check = k = load_kit()["scmk_mod_json_check"]
        base = self.mj("A")

        def errs(**change):
            d = dict(base)
            for key, v in change.items():
                if v is None:
                    d.pop(key, None)
                else:
                    d[key] = v
            return check(json.dumps(d))[1]
        self.assertEqual(errs(), [])
        self.assertTrue(errs(id=None))
        self.assertTrue(errs(id="my mod"))
        self.assertTrue(errs(version="1.2.0-beta2"))
        self.assertTrue(errs(needs=["x"]))
        self.assertTrue(errs(needs={"X": ">>1"}))
        self.assertTrue(errs(game=">=0.15,"))
        for ok in ("", "0.15", ">=0.8,<1", "==1.0", "!=2"):
            self.assertEqual(errs(needs={"X": ok}, game=ok), [], ok)
        self.assertEqual(errs(colour="blue"), [])
        self.assertEqual(check('{"name": "A", "author": "me", "version": "1.0"}')[1], [])
        self.assertTrue(check("[1]")[1])
        self.assertTrue(check("not json")[1])

    def test_plain_mods_needs_noticed(self):
        k = self.kit({"Plain": ({"name": "Plain"}, self.mj("Plain", needs={"Missing": ">=1"}, game=">=9"))})
        k["scmk"]._show_notices()
        notes = [n for n in k["scmk"].notices if n.startswith("Plain: ")]
        self.assertEqual(len(notes), 2)
        self.assertTrue(any("Missing" in n for n in notes))
        self.assertTrue(any(">=9" in n for n in notes))
        k = self.kit({"Plain": ({"name": "Plain"}, {"name": "Plain", "author": "me", "version": "1.0"})})
        k["scmk"]._show_notices()
        self.assertFalse([n for n in k["scmk"].notices if n.startswith("Plain")])

    def test_folder_and_id(self):
        k = self.kit({"Other": ({"name": "Real", "version": "1.0"}, self.mj("RealId"))})
        self.assertTrue(k["scmk"].has_mod("RealId"))
        self.assertEqual(k["scmk"].mod_version("realid"), "1.0")
        k["scmk"]._show_notices()
        notes = [n for n in k["scmk"].notices if "RealId" in n and "Other" in n]
        self.assertEqual(len(notes), 1)

    def test_data_mod_kit_from_mod_json(self):
        k = self.kit({"Data": ({"name": "Data", "version": "1.0"}, self.mj("Data", needs={"SCModKit": ">=9.0"}))})
        root = k["store"].mod_support.active["Data"]
        _write(os.path.join(root, "scmk.json"), b'{"kit": ">=0.3", "title": "Data"}')
        m = k["_scmk_data_load"]("Data", dict(k["scmk"].active_mods()["Data"]))
        self.assertFalse(m.enabled)
        self.assertTrue(any("9.0" in w for w in m.warnings))
        self.assertFalse(any(w == k["scmk_t"]("w_data", log=m._log_name()) for w in m.warnings))

    def test_needs_notice_once_for_code_and_data(self):
        # 1.0.16 M6: a mod with an scmk.json and code: its data registers first (mod.json's id "SCMotion"), then its
        # code (the name "SC Motion"): one needs notice for the one mod; a need only the code names still warns
        k = self.kit({"A": ({"name": "A", "version": "1.0"}, self.mj("A", needs={"SCMotion": ">=1"}))})
        root = k["store"].mod_support.active["A"]
        _write(os.path.join(root, "scmk.json"), b'{"title": "A"}')
        m = k["_scmk_data_load"]("A", dict(k["scmk"].active_mods()["A"]))
        self.assertEqual(len(self.needs_warnings(k, m)), 1)
        k["scmk"].register("A", needs={"SC Motion": ">=1", "Third": ">=1"})
        needs = self.needs_warnings(k, m)
        self.assertEqual(len(needs), 2, needs)
        self.assertEqual(sum("Third" in w for w in needs), 1)
        self.assertEqual(len([n for n in k["scmk"].notices if "SCMotion" in n or "SC Motion" in n]), 1)

    def test_no_kit_notice_uses_w_kit_words(self):
        # 1.0.16 M7: a mod without the kit whose mod.json needs a newer kit: the kit's own words (update SC Mod Kit),
        # not "needs SCModKit >=X. Install or update it"; it isn't switched off, so the words don't say so
        k = self.kit({"Plain": ({"name": "Plain"}, self.mj("Plain", needs={"SCModKit": ">=9.0"}))})
        k["scmk"]._show_notices()
        notes = [n for n in k["scmk"].notices if n.startswith("Plain: ")]
        have = k["scmk"].version
        self.assertEqual(notes, ["Plain: " + k["scmk_t"]("w_kit_plain", spec=">=9.0", have=have)])
        self.assertNotEqual(k["scmk_t"]("w_kit_plain", spec="", have=""), "w_kit_plain")
        for lang, d in k["SCMK_TEXTS_BUILTIN"].items():
            self.assertNotEqual(d["w_kit_plain"], d["w_kit"], lang)
        k = self.kit({"Plain": ({"name": "Plain"}, self.mj("Plain", needs={"SCModKit": ">=0.1"}))})
        k["scmk"]._show_notices()
        self.assertFalse([n for n in k["scmk"].notices if n.startswith("Plain")])

    def test_mod_info(self):
        k = self.kit({"A": ({"name": "A"}, self.mj("A", needs={"X": ">=1"})),
                      "L": ({"name": "L"}, {"name": "L", "author": "me", "version": "2.0"}),
                      "N": ({"name": "N"}, None)})
        self.assertEqual(k["scmk"].mod_info("A")["needs"], {"X": ">=1"})
        self.assertEqual(k["scmk"].mod_info("L")["version"], "2.0")
        self.assertEqual(k["scmk"].mod_info("N"), {})
        self.assertIsNone(k["scmk"].mod_info("Nope"))

    def test_read_in_renpys_store(self):
        # found in the game (Task 95): in Ren'Py's store `dict` and `list` are its revertable classes, which a
        # json.loads result isn't an instance of; mod.json must still read there
        ns = {"dict": type("RevertableDict", (dict,), {}), "list": type("RevertableList", (list,), {})}
        for prio, code in python_blocks(os.path.join(KIT, "scmk_70_datamods.rpy")):
            if prio == -901:
                exec(compile(code, "scmk_70_datamods.rpy", "exec"), ns)
        data, errors = ns["scmk_mod_json_check"](json.dumps(self.mj("A", needs={"SCModKit": ">=0.3"})))
        self.assertEqual(errors, [])
        k = self.kit({"A": ({"name": "A"}, self.mj("A", needs={"SCModKit": ">=9.0"}))})
        k["scmk"]._mod_jsons.clear()
        k["dict"], k["list"] = ns["dict"], ns["list"]                # the kit's own code as the store sees it
        self.assertFalse(k["scmk"].register("A").enabled)
        self.assertNotIn("mistakes", self.log(k, "A"))

    def test_templates_and_examples_use_mod_json(self):
        # our own mods show the way: schema 1, every need in mod.json; the old kit= / "kit" only as the guard for
        # kits before 0.9.20, equal to mod.json's (issue #1)
        check = load_kit()["scmk_mod_json_check"]
        reg = re.compile(r"scmk\.register\((.*?)\)\s*(#.*)?$", re.M)
        for top in ("template", "examples"):
            for folder in sorted(os.listdir(os.path.join(REPO, top))):
                root = os.path.join(REPO, top, folder)
                if not os.path.isdir(root):
                    continue
                data, errors = check(_read(os.path.join(root, "mod.json"), "utf-8"))
                self.assertEqual(errors, [], folder)
                self.assertEqual(data.get("schema_version"), 1, folder)
                self.assertEqual(data["id"], folder)
                if folder == "PictureSwap":
                    # it works without the kit (issue #1: only mods built on the kit list it); its game is its need
                    self.assertNotIn("needs", data)
                    self.assertEqual(data.get("game"), "==0.15")
                    continue
                self.assertIn("SCModKit", data.get("needs", {}), folder)
                kit = data["needs"]["SCModKit"]
                for fn in os.listdir(root):
                    if fn.endswith(".rpy"):
                        for args, _ in reg.findall(_read(os.path.join(root, fn), "utf-8")):
                            self.assertNotIn("game=", args, folder)
                            self.assertNotIn("needs=", args, folder)
                            m = re.search(r'kit="([^"]*)"', args)
                            if m:
                                self.assertEqual(m.group(1), kit, folder)
                sj = os.path.join(root, "scmk.json")
                if os.path.isfile(sj):
                    d = json.loads(_read(sj, "utf-8"))
                    self.assertNotIn("game", d, folder)
                    self.assertNotIn("needs", d, folder)
                    if "kit" in d:
                        self.assertEqual(d["kit"], kit, folder)
        # a new mod made from a template carries its own id; the in-game Mod Maker's copies pass the check too
        out = tempfile.mkdtemp()
        sys.path.insert(0, TOOLS)
        try:
            import scmk_new
        finally:
            sys.path.pop(0)
        dst = scmk_new.make_mod("MyMod", "Fresh", out=out)[0]
        self.assertEqual(json.loads(_read(os.path.join(dst, "mod.json"), "utf-8"))["id"], "Fresh")
        k = load_kit()
        for tpl, files in k["SCMK_MAKER_TEMPLATES"].items():
            data, errors = check(files["mod.json"])
            self.assertEqual((data.get("schema_version"), errors), (1, []), tpl)
        made = k["scmk_maker_files"]("NoCodeRules", "MyRules")
        self.assertEqual(json.loads(made["mod.json"])["id"], "MyRules")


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
        infos = [h for h in k["SCMK_HOOKS"] if h.mod in ("A", "B")]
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
        for key in ("scmk_g_crash", "scmk_g_autosave", "scmk_g_pauses", "scmk_g_cache", "scmk_g_quality"):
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


class SavesInTheGamesList(unittest.TestCase):
    def test_never_the_players_saves(self):
        k = load_kit()
        renpy, config = k["renpy"], k["config"]
        disk = {}                                            # slot -> json
        clock = [0]

        def save(slot, extra_info=""):
            d = {"_save_name": extra_info}
            for cb in config.save_json_callbacks:
                cb(d)
            clock[0] += 1
            d["_t"] = clock[0]
            disk[slot] = d
        renpy.list_slots = lambda regexp=None: list(disk)
        renpy.slot_json = lambda s: disk.get(s)
        renpy.slot_mtime = lambda s: disk[s]["_t"] if s in disk else None
        renpy.save = save
        renpy.unlink_save = lambda s: disk.pop(s, None)
        renpy.take_screenshot = lambda: None
        renpy.notify = lambda m: None
        k["scmk_can_save"] = lambda **kw: True
        disk["1-1"] = {"_save_name": "", "_t": 0}             # the player's own saves
        disk["1-3"] = {"_save_name": "My run", "_t": 0}
        saves = [k["scmk_kit_save"]("auto", 2, "Autosave") for _ in range(4)]
        self.assertEqual(saves, [2, 4, 2, 4])                 # free slots, then the oldest autosave
        self.assertEqual(disk["1-1"]["_save_name"], "")       # never written over
        self.assertEqual(disk["1-3"]["_save_name"], "My run")
        disk["1-2"]["_save_name"] = "Before the boss"         # renamed by the player: theirs now
        self.assertEqual(k["scmk_kit_save"]("auto", 2, "Autosave"), 5)
        self.assertEqual(disk["1-2"]["_save_name"], "Before the boss")
        self.assertEqual(k["scmk_kit_save"]("quick", 1, "Quick save"), 6)
        self.assertEqual(k["scmk_kit_save"]("quick", 1, "Quick save"), 6)     # one quick save, replaced
        self.assertIn(k["scmk_kit_save"]("auto", 1, "Autosave"), (4, 5))
        self.assertEqual(len(k["scmk_kit_slots"]("auto")), 1)                  # keeping fewer: the kit's extra ones go
        self.assertEqual(disk["1-2"]["_save_name"], "Before the boss")
        for n in range(7, 51):
            disk["1-{}".format(n)] = {"_save_name": "", "_t": 0}
        disk.pop("1-4", None)
        disk.pop("1-5", None)
        for n in (4, 5):
            disk["1-{}".format(n)] = {"_save_name": "", "_t": 0}
        self.assertIsNone(k["scmk_kit_save"]("crash", 1, "Crash save"))       # every slot is the player's: none


class SaveMods(unittest.TestCase):
    # 1.0.3: every save records the mods that were on; a save whose mods differ is marked and warns before loading
    def kit(self, off=None):
        k = load_kit(active={"SCModKit": {"name": "SC Mod Kit", "version": "0.9.23"}, "Pics": {"name": "Pics"}})
        tmp, ms = k["_tmp"], k["store"].mod_support
        os.makedirs(os.path.join(tmp, "SCModKit"), exist_ok=True)
        with open(os.path.join(tmp, "SCModKit", "mod.json"), "w", encoding="utf-8") as f:
            json.dump({"schema_version": 1, "id": "SCModKit", "name": "SC Mod Kit", "version": "0.9.23"}, f)
        found = dict(ms.active)
        for folder in (off or {}):
            found[folder] = os.path.join(tmp, folder)
        meta = dict({k2: {"name": "SC Mod Kit", "version": "0.9.23"} if k2 == "SCModKit" else {"name": "Pics"}
                     for k2 in ms.active}, **(off or {}))
        ms.discover = lambda: dict(found)
        ms.metadata = lambda path: meta[os.path.basename(path)]
        return k

    def test_record_written(self):
        k = self.kit()
        d = {}
        for cb in k["config"].save_json_callbacks:
            cb(d)
        self.assertEqual(d["scmk_mods"], {"format": 1, "mods": {
            "SCModKit": {"name": "SC Mod Kit", "version": "0.9.23", "folder": "SCModKit"},
            "Pics": {"name": "Pics", "version": "", "folder": "Pics"}}})

    def test_off_mods_listed(self):
        k = self.kit(off={"Calm": {"name": "Calm", "version": "2.0"}})
        self.assertEqual(k["scmk_save_mods_off"](), {"Calm": {"name": "Calm", "version": "2.0", "folder": "Calm"}})
        self.assertNotIn("Calm", k["scmk_save_mods_now"]())

    def test_diff(self):
        k = self.kit()
        rec = {"format": 1, "mods": {
            "a": {"name": "A", "version": "1.2", "folder": "A"},        # not installed now
            "b": {"name": "B", "version": "1.0", "folder": "B"},        # installed, switched off
            "c": {"name": "C", "version": "2.0", "folder": "C"},        # on, 1.9 now: older
            "d": {"name": "D", "version": "1.0", "folder": "D"}}}       # on, 1.1 now: newer, fine
        now = {"c": {"name": "C", "version": "1.9", "folder": "C"}, "d": {"name": "D", "version": "1.1", "folder": "D"},
               "e": {"name": "E", "version": "1", "folder": "E"}}         # added since: fine
        off = {"b": {"name": "B", "version": "1.0", "folder": "B"}}
        diff = k["scmk_save_mods_diff"](rec, now, off)
        self.assertEqual([m["name"] for m in diff["missing"]], ["A"])
        self.assertEqual([m["name"] for m in diff["off"]], ["B"])
        self.assertEqual([(m["name"], v) for m, v in diff["older"]], [("C", "1.9")])
        self.assertIsNone(k["scmk_save_mods_diff"](rec, dict(now, a=rec["mods"]["a"], b=rec["mods"]["b"],
                                                              c=rec["mods"]["c"]), {}))

    def test_no_record_no_warning(self):
        k = self.kit()
        for rec in (None, {}, "x", {"format": 2, "mods": {"a": {}}}, {"format": 1, "mods": "x"}, {"format": 1},
                    {"format": 1, "mods": {"a": "x"}}):
            self.assertIsNone(k["scmk_save_mods_diff"](rec, {}, {}), rec)

    def test_matched_by_id_or_folder(self):
        k = self.kit()
        now = {"pics_mod": {"name": "Pics", "version": "1", "folder": "Pics"}}
        by_folder = {"format": 1, "mods": {"Pics": {"name": "Pics", "version": "1", "folder": "Pics"}}}  # no id then
        moved = {"format": 1, "mods": {"pics_mod": {"name": "Pics", "version": "1", "folder": "Pics_old"}}}
        self.assertIsNone(k["scmk_save_mods_diff"](by_folder, now, {}))
        self.assertIsNone(k["scmk_save_mods_diff"](moved, now, {}))

    def test_odd_versions(self):
        k = self.kit()
        for saved, have, older in (("1.0", "", False), ("", "1.0", False), ("v2", "v1", True), ("1.0-beta", "1.0", False),
                                   (None, "1", False), (3, "2", True)):
            rec = {"format": 1, "mods": {"a": {"name": "A", "version": saved, "folder": "A"}}}
            diff = k["scmk_save_mods_diff"](rec, {"a": {"name": "A", "version": have, "folder": "A"}}, {})
            self.assertEqual(bool(diff and diff["older"]), older, (saved, have))

    def test_no_mod_support_no_record(self):
        k = load_kit()
        d = {}
        k["_scmk_save_mods_json"](d)
        self.assertNotIn("scmk_mods", d)
        self.assertEqual(k["scmk_save_mods_now"](), {})

    # ---- the warning and the mark ----
    def hooked(self):
        # slot 3: saved with mod "a", not installed now; 4: the same mods as now; 5: from before (no record); 9: empty
        k = self.kit()
        renpy, store = k["renpy"], k["store"]
        gone = {"name": "Gone", "version": "1.0", "folder": "Gone"}
        disk = {"1-3": {"scmk_mods": {"format": 1, "mods": dict(k["scmk_save_mods_now"](), a=gone)}},
                "1-4": {"scmk_mods": {"format": 1, "mods": k["scmk_save_mods_now"]()}},
                "1-5": {"_save_name": "old"}}
        self.loaded, self.shown, self.hidden = [], [], []
        renpy.slot_json = lambda s: disk.get(s)
        renpy.slot_mtime = lambda s: 1 if s in disk else None
        renpy.load = lambda filename: self.loaded.append(filename)
        renpy.show_screen = lambda name, *a, **kw: self.shown.append((name, kw))
        renpy.hide_screen = lambda name, *a, **kw: self.hidden.append(name)
        renpy.restart_interaction = lambda: None
        store.FileCurrentPage = lambda: "1"

        class FileLoad(object):              # Ren'Py's action, as far as "Load anyway" uses it (slot=True: a file name)
            def __init__(self, name, confirm=True, page=None, newest=True, cycle=False, slot=False):
                self.name = name

            def __call__(self):
                renpy.load(self.name)
        store.FileLoad = FileLoad
        renpy.run = lambda action: action()
        store.FileTime = lambda name, format="%b %d", empty="", page=None, slot=False: (
            "06.12.2026" if (name if slot else "{}-{}".format(page or "1", name)) in disk else empty)
        k["_scmk_save_mods_hook"]()
        return k

    def test_load_warns_then_loads(self):
        k = self.hooked()
        k["renpy"].load("1-4")
        self.assertEqual(self.loaded, ["1-4"])
        self.assertEqual(self.shown, [])
        k["renpy"].load("1-5")                      # a save from before: as today
        self.assertEqual(self.loaded, ["1-4", "1-5"])
        k["renpy"].load("1-3")
        self.assertEqual(self.loaded, ["1-4", "1-5"])
        self.assertEqual(self.shown[0][0], "scmk_save_mods")
        self.assertEqual(self.shown[0][1]["filename"], "1-3")
        self.assertEqual([m["name"] for m in self.shown[0][1]["diff"]["missing"]], ["Gone"])
        k["scmk_save_mods_load_anyway"]("1-3")
        self.assertEqual(self.loaded, ["1-4", "1-5", "1-3"])
        self.assertIn("scmk_save_mods", self.hidden)
        k["renpy"].load("1-3")                      # "Load anyway" is for that one load only
        self.assertEqual(self.loaded, ["1-4", "1-5", "1-3"])
        self.assertEqual(len(self.shown), 2)

    def test_load_anyway_through_the_games_guarded_load(self):
        # review of 1.0.3, Important 1: "Load anyway" goes through the game's own FileLoad (which catches a save that
        # fails to load and shows the game's message), not renpy.load directly
        k = self.hooked()
        runs = []

        class FileLoad(object):
            def __init__(self, name, confirm=True, page=None, newest=True, cycle=False, slot=False):
                self.args = (name, confirm, page, slot)

            def __call__(self):
                runs.append(self.args)
                k["renpy"].load(self.args[0])
        k["store"].FileLoad = FileLoad
        k["renpy"].run = lambda action: action()
        k["renpy"].load("1-3")
        k["scmk_save_mods_load_anyway"]("1-3")
        self.assertEqual(runs, [("1-3", False, None, True)])
        self.assertEqual(self.loaded, ["1-3"])

    def test_renpys_own_slots_pass(self):
        # review of 1.0.3, Important 2: Ren'Py's internal saves (Shift+R's "_reload-1") load without the warning
        k = self.hooked()
        k["renpy"].slot_json = lambda s: {"scmk_mods": {"format": 1, "mods": {"a": {"name": "Gone", "folder": "G"}}}}
        k["renpy"].slot_mtime = lambda s: 1
        k["renpy"].load("_reload-1")
        self.assertEqual(self.loaded, ["_reload-1"])
        self.assertEqual(self.shown, [])

    def test_mark_only_on_differing_saves(self):
        k = self.hooked()
        ft = k["store"].FileTime
        mark = k["scmk_t"]("save_mods_mark")
        # on the date's own line, before it (a second line touched the card's delete button in the game)
        self.assertEqual(ft(3, format="%d.%m.%Y"), "{color=#a8321e}" + mark + "{/color}  ·  06.12.2026")
        self.assertIn(mark, ft("1-3", format="%d.%m.%Y", slot=True))
        self.assertEqual(ft(4, format="%d.%m.%Y"), "06.12.2026")      # same mods
        self.assertEqual(ft(9, format="%d.%m.%Y"), "")                # an empty slot stays empty
        self.assertEqual(ft(5, format="%d.%m.%Y"), "06.12.2026")      # a save from before 1.0 (no record)

    def test_lines_escaped_and_capped(self):
        k = self.hooked()
        diff = {"missing": [{"name": "{b}Bad[x]", "version": "1", "folder": "B"}] +
                           [{"name": "M%d" % i, "version": "", "folder": "M%d" % i} for i in range(9)],
                "off": [{"name": "Off", "version": "", "folder": "Off"}],
                "older": [({"name": "Old", "version": "2", "folder": "Old"}, "1")]}
        lines = k["scmk_save_mods_lines"](diff)
        self.assertIn("{{b}Bad[x]", lines[0])
        self.assertEqual(len(lines), 9)
        self.assertEqual(lines[-1], k["scmk_t"]("save_mods_more", n=4))
        short = k["scmk_save_mods_lines"]({"missing": [], "off": diff["off"], "older": diff["older"]})
        self.assertEqual(short, [k["scmk_t"]("save_mods_off", name="Off"),
                                 k["scmk_t"]("save_mods_older", name="Old", saved="2", now="1")])

    def test_save_mods_in_renpys_store(self):
        # final review of 1.0, kit Important 2: in Ren'Py's store `dict` is RevertableDict, which a json.loads result
        # (a mod.json, a save's json) isn't an instance of: the id and the record must still be read there
        k = self.kit()

        class RevertableDict(dict):
            pass
        k["dict"] = RevertableDict
        root = os.path.join(k["_tmp"], "Tint-main")
        os.makedirs(root, exist_ok=True)
        with open(os.path.join(root, "mod.json"), "w", encoding="utf-8") as f:
            json.dump({"schema_version": 1, "id": "Tint", "name": "Tint", "version": "1.0", "author": "a"}, f)
        self.assertEqual(k["_scmk_save_mods_id"](root), "Tint")
        rec = json.loads(json.dumps({"format": 1, "mods": {"Gone": {"name": "Gone", "version": "1", "folder": "G"}}}))
        diff = k["scmk_save_mods_diff"](rec, {}, {})
        self.assertIsNotNone(diff)
        self.assertEqual([m["name"] for m in diff["missing"]], ["Gone"])

    # ---- 1.0.16: the minors ----
    def test_cancel_drops_the_loaded_note(self):
        # M1: the bug report notes the loaded save only once a load really happens; the warning's Cancel leaves the
        # note of the save loaded before
        k = self.hooked()
        bug = k["SCMK_BUG"]
        bug["load_hooked"] = False
        k["_scmk_bug_hook_load"]()

        def after_load():
            for cb in k["config"].after_load_callbacks:
                cb()
        k["renpy"].load("1-4")
        after_load()
        self.assertEqual(bug["loaded"]["slot"], "1-4")
        k["renpy"].load("1-3")                      # the warning shows; the player cancels
        self.assertEqual(self.shown[-1][0], "scmk_save_mods")
        self.assertEqual(bug["loaded"]["slot"], "1-4")
        k["scmk_save_mods_load_anyway"]("1-3")
        after_load()
        self.assertEqual(bug["loaded"]["slot"], "1-3")

    def test_save_mods_unknown_enabled_list_no_warning(self):
        # M2: with the enabled mods unreadable, no save warns (every mod would look missing) and saves get no record
        k = self.hooked()

        class Unreadable(object):
            def __iter__(self):
                raise OSError("enabled.json can't be read")
        ms = k["store"].mod_support
        readable = ms.active
        ms.active = Unreadable()
        k["SCMK_SAVEMODS"].update(now=None, off=None, cache={})
        self.assertIsNone(k["scmk_save_mods_check"]("1-3"))
        k["renpy"].load("1-3")
        self.assertEqual((self.loaded, self.shown), (["1-3"], []))
        d = {}
        k["_scmk_save_mods_json"](d)
        self.assertNotIn("scmk_mods", d)
        ms.active = readable                        # readable again: a missing mod still warns
        k["SCMK_SAVEMODS"].update(now=None, off=None, cache={})
        self.assertEqual([m["name"] for m in k["scmk_save_mods_check"]("1-3")["missing"]], ["Gone"])

    def test_save_mods_prerelease_order(self):
        # M3: the release part first, then a pre-release before its release: 1.0.0-beta.2 < 1.0.0 < 1.0.1
        k = self.kit()
        for saved, have, older in (("1.0.0-beta.2", "1.0.0", False), ("1.0.0", "1.0.0-beta.2", True),
                                   ("1.0.0", "1.0.1", False), ("1.0.1", "1.0.0", True),
                                   ("1.0.0-beta.1", "1.0.0-beta.2", False), ("1.0.0-beta.2", "1.0.0-beta.1", True),
                                   ("0.9.27", "1.0.0-beta.1", False), ("1.0.0-beta.1", "0.9.27", True),
                                   ("1.0.0+build5", "1.0.0", False), ("1.0", "1.0.0", False), ("v2", "v1", True),
                                   # review of 1.0.16, Important 1: a suffix that isn't a pre-release label is a
                                   # release (a hotfix), and the labels go alpha < beta < rc
                                   ("1.2.0", "1.2.0-hotfix", False), ("1.2", "1.2-fix1", False),
                                   ("1.2.0-hotfix", "1.2.0", False), ("1.0.0-rc.1", "1.0.0-beta.3", True),
                                   ("1.0.0-beta.3", "1.0.0-rc.1", False), ("1.0.0-alpha.2", "1.0.0-beta.1", False),
                                   ("1.0.0", "1.0.0-rc.1", True)):
            rec = {"format": 1, "mods": {"a": {"name": "A", "version": saved, "folder": "A"}}}
            diff = k["scmk_save_mods_diff"](rec, {"a": {"name": "A", "version": have, "folder": "A"}}, {})
            self.assertEqual(bool(diff and diff["older"]), older, (saved, have))


class ModSets(unittest.TestCase):
    # 1.0.4: named sets of which mods are on and their kit settings, in mods/mod_sets.json, switched from the kit
    def kit(self, off=None):
        k = SaveMods.kit(self, off=off)
        tmp, ms = k["_tmp"], k["store"].mod_support
        m = k["scmk"].register("Pics", version="1.0")
        m.folder = "Pics"
        page = m.settings()
        page.toggle("pics_on", "On", default=True)
        page.slider("pics_size", "Size", 0, 10, default=5)
        with open(os.path.join(tmp, "enabled.json"), "w", encoding="utf-8") as f:
            json.dump(["Pics", "SCModKit"], f)
        self.applied, self.notified = [], []
        ms.root = tmp
        ms.apply = lambda sel: self.applied.append(sorted(sel))
        k["renpy"].notify = lambda msg: self.notified.append(msg)
        self.tmp = tmp
        return k, ms

    def raise_restart(self, sel):
        self.applied.append(sorted(sel))
        raise self.Restart()

    class Restart(ControlFlow):
        # Ren'Py's restart (QuitException) is one of renpy.game.CONTROL_EXCEPTIONS, as ControlFlow stands in for here
        pass

    def path(self, name="mod_sets.json"):
        return os.path.join(self.tmp, name)

    def write_file(self, data):
        self.write_raw(json.dumps(data))

    def write_raw(self, text):
        with open(self.path(), "w", encoding="utf-8") as f:
            f.write(text)

    def read_file(self):
        return json.loads(self.read_raw())

    def read_raw(self, name="mod_sets.json"):
        with open(self.path(name), encoding="utf-8") as f:
            return f.read()

    # ---- Task 1: the file and the sets ----------------------------------------
    def test_save_then_read(self):
        k, ms = self.kit()                              # enabled.json lists ["Pics", "SCModKit"]
        k["persistent"].pics_size = 7
        self.assertTrue(k["scmk_modsets_save"]("  Story  "))
        data, state = k["scmk_modsets_read"]()
        self.assertEqual(state, "ok")
        s = data["sets"][0]
        self.assertEqual(s["name"], "Story")
        self.assertEqual([m["folder"] for m in s["mods"]], ["Pics", "SCModKit"])          # enabled.json's order
        self.assertEqual(s["mods"][1], {"id": "SCModKit", "name": "SC Mod Kit", "version": "0.9.23",
                                        "folder": "SCModKit"})
        self.assertEqual(s["settings"], {"Pics": {"pics_on": True, "pics_size": 7}})       # no kit Game page
        self.assertRegex(s["saved"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d$")
        self.assertEqual(data["schema_version"], 1)

    def test_same_name_replaces_in_place(self):
        k, ms = self.kit()
        for n in ("A", "B", "a"):
            k["scmk_modsets_save"](n)
        self.assertEqual([s["name"] for s in k["scmk_modsets_list"]()], ["a", "B"])
        k["scmk_modsets_delete"]("b")
        self.assertEqual([s["name"] for s in k["scmk_modsets_list"]()], ["a"])

    def test_unknown_fields_kept(self):
        k, ms = self.kit()
        self.write_file({"schema_version": 1, "store": {"x": 1}, "sets": [{"name": "Old", "icon": "star"}, 5]})
        k["scmk_modsets_save"]("New")
        data, _ = k["scmk_modsets_read"]()
        self.assertEqual(data["store"], {"x": 1})
        self.assertEqual(data["sets"][0], {"name": "Old", "icon": "star"})
        self.assertEqual(data["sets"][1], 5)
        self.assertEqual([s["name"] for s in k["scmk_modsets_list"]()], ["Old", "New"])

    def test_broken_file_kept_aside(self):
        k, ms = self.kit()
        self.write_raw("{not json")
        self.assertEqual(k["scmk_modsets_read"](), (None, "broken"))
        self.assertTrue(k["scmk_modsets_save"]("A"))
        kept = k["SCMK_MODSETS"]["kept"]
        self.assertRegex(kept, r"^mod_sets\.broken-\d{8}-\d{6}\.json$")
        self.assertEqual(self.read_raw(kept), "{not json")
        self.assertEqual([s["name"] for s in self.read_file()["sets"]], ["A"])

    def test_newer_schema_read_only(self):
        k, ms = self.kit()
        self.write_file({"schema_version": 2, "sets": [{"name": "X"}]})
        self.assertEqual(k["scmk_modsets_read"](), (None, "newer"))
        self.assertEqual(k["scmk_modsets_list"](), [])
        self.assertFalse(k["scmk_modsets_save"]("A"))
        self.assertEqual(self.read_file()["schema_version"], 2)

    def test_resolve_by_id_or_folder_kit_always_on(self):
        k, ms = self.kit(off={"Calm": {"name": "Calm"}})
        entry = {"name": "S", "mods": [{"id": "Calm", "folder": "Calm_old"}, {"id": "gone", "folder": "Gone"}]}
        folders, missing = k["scmk_modsets_resolve"](entry)
        self.assertEqual(folders, ["Calm", "SCModKit"])
        self.assertEqual([m["id"] for m in missing], ["gone"])
        k["scmk_modsets_save"]("Now")
        self.assertEqual(k["scmk_modsets_list"](), [{"name": "Now", "on_now": True, "missing": 0}])

    def test_on_now_compares_settings(self):
        # Task 4's game run: two sets of the same mods with other settings both showed "on now" (Switch greyed out), so
        # a player couldn't switch between them; "on now" needs the same mods and the same settings
        k, ms = self.kit()
        k["persistent"].pics_size = 7
        k["scmk_modsets_save"]("Seven")
        k["persistent"].pics_size = 2
        k["scmk_modsets_save"]("Two")
        self.assertEqual([(s["name"], s["on_now"]) for s in k["scmk_modsets_list"]()], [("Seven", False), ("Two", True)])
        k["persistent"].pics_size = None                       # back to the default (5): neither
        self.assertEqual([s["on_now"] for s in k["scmk_modsets_list"]()], [False, False])

    def test_store_stays_on(self):
        # Task 4's game run: a set saved before SCModStore was installed switched the store off; a mod manager that's
        # on now stays on, like the kit (one that's installed but off isn't switched on)
        k, ms = self.kit(off={"Calm": {"name": "Calm"}})
        ms.active["SCModStore"] = os.path.join(self.tmp, "SCModStore")
        k["SCMK_SAVEMODS"]["now"] = None
        k["store"].mod_support.metadata = (lambda old: lambda path: {"name": "SCModStore"}
                                           if os.path.basename(path) == "SCModStore" else old(path))(ms.metadata)
        folders, missing = k["scmk_modsets_resolve"]({"name": "S", "mods": [{"id": "Calm", "folder": "Calm"}]})
        self.assertEqual(folders, ["Calm", "SCModKit", "SCModStore"])
        del ms.active["SCModStore"]
        k["SCMK_SAVEMODS"]["now"] = k["SCMK_SAVEMODS"]["off"] = None
        folders, missing = k["scmk_modsets_resolve"]({"name": "S", "mods": [{"id": "Calm", "folder": "Calm"}]})
        self.assertEqual(folders, ["Calm", "SCModKit"])

    def test_names_trimmed_capped_escaped(self):
        k, ms = self.kit()
        self.assertIsNone(k["scmk_modsets_name"]("   "))
        self.assertIsNone(k["scmk_modsets_name"](None))
        self.assertEqual(len(k["scmk_modsets_name"]("x" * 99)), 40)
        self.assertFalse(k["scmk_modsets_save"](" "))
        k["scmk_modsets_save"]("{b}[x]")
        self.assertEqual(k["scmk_modsets_list"]()[0]["name"], "{b}[x]")      # escaping is the screens' (Task 3)

    def test_store_types_dont_break_the_file(self):
        # Task 4's game run: in Ren'Py's store "dict" and "list" are its own revertable types, so a check against them
        # called the kit's own file broken (json gives plain dicts). The kit checks against the builtins.
        k, ms = self.kit()

        class RDict(dict):
            pass

        class RList(list):
            pass
        k["dict"], k["list"], k["tuple"] = RDict, RList, type("RTuple", (tuple,), {})
        self.assertTrue(k["scmk_modsets_save"]("A"))
        self.assertEqual(k["scmk_modsets_read"]()[1], "ok")
        self.assertTrue(k["scmk_modsets_save"]("B"))
        self.assertIsNone(k["SCMK_MODSETS"]["kept"])
        self.assertEqual([s["name"] for s in k["scmk_modsets_list"]()], ["A", "B"])
        self.assertEqual(k["_scmk_modsets_plain"]({"x": [1, 2]}), (True, {"x": [1, 2]}))

    def test_no_mod_support_no_sets(self):
        k = load_kit()
        self.assertIsNone(k["scmk_modsets_path"]())
        self.assertEqual(k["scmk_modsets_list"](), [])
        self.assertFalse(k["scmk_modsets_save"]("A"))

    # ---- Task 2: switching and the next start ---------------------------------
    def test_switch_lets_the_restart_through(self):
        k, ms = self.kit(off={"Calm": {"name": "Calm"}})
        self.write_file({"schema_version": 1, "sets": [{"name": "S",
            "mods": [{"id": "Calm", "folder": "Calm"}, {"id": "Pics", "folder": "Pics"}],
            "settings": {"Pics": {"pics_size": 2}}}]})
        ms.apply = self.raise_restart
        with self.assertRaises(self.Restart):
            k["scmk_modsets_switch"]("S")
        self.assertEqual(self.applied, [["Calm", "Pics", "SCModKit"]])
        self.assertEqual(k["persistent"].pics_size, 2)
        self.assertEqual(k["persistent"].scmk_modset_undo, {"name": "S", "old": {"pics_size": None}})

    def test_refused_apply_rolls_back_settings(self):
        k, ms = self.kit()                              # apply records and returns, as the store's on a refusal
        k["persistent"].pics_size = 7
        self.write_file({"schema_version": 1, "sets": [{"name": "S", "mods": [{"id": "Pics", "folder": "Pics"}],
                                                         "settings": {"Pics": {"pics_size": 2}}}]})
        k["scmk_modsets_switch"]("S")
        self.assertEqual(self.applied, [["Pics", "SCModKit"]])
        self.assertEqual(k["persistent"].pics_size, 7)
        self.assertIsNone(k["persistent"].scmk_modset_undo)
        self.assertEqual(self.notified, [k["scmk_t"]("sets_refused")])

    def test_games_own_apply_notice_stays(self):
        # minors sweep 112: the game's apply that can't write its list says so itself and returns: the kit's
        # "sets_refused" doesn't replace that notice; an apply that returns without a word still gets the kit's
        k, ms = self.kit()
        told = []
        notify = k["renpy"].config.notify = told.append
        k["renpy"].notify = lambda msg: k["renpy"].config.notify(msg)     # as Ren'Py's: it calls config.notify
        self.write_file({"schema_version": 1, "sets": [{"name": "S", "mods": [{"id": "Pics", "folder": "Pics"}],
                                                         "settings": {"Pics": {"pics_size": 2}}}]})
        ms.apply = lambda sel: k["renpy"].notify("Unable to save the mod selection")
        k["scmk_modsets_switch"]("S")
        self.assertEqual(told, ["Unable to save the mod selection"])
        self.assertIs(k["renpy"].config.notify, notify)                    # put back
        ms.apply = lambda sel: None
        k["scmk_modsets_switch"]("S")
        self.assertEqual(told[1:], [k["scmk_t"]("sets_refused")])

    def test_switch_checks_whole_numbers_and_choice_lists(self):
        # minors sweep 109: a whole-number slider takes whole numbers only (2.5 is no value its row gives); a choice
        # whose values are tuples is restored from the JSON list a set keeps, as the tuple itself
        k, ms = self.kit()
        k["scmk"].mods["Pics"].page.choice("pics_spot", "Spot", [((1, 2), "Left"), ((3, 4), "Right")])
        ms.apply = self.raise_restart
        self.write_file({"schema_version": 1, "sets": [{"name": "S", "mods": [{"id": "Pics", "folder": "Pics"}],
                                                         "settings": {"Pics": {"pics_size": 2.5, "pics_spot": [3, 4]}}}]})
        with self.assertRaises(self.Restart):
            k["scmk_modsets_switch"]("S")
        self.assertIsNone(getattr(k["persistent"], "pics_size", None))
        self.assertEqual(k["persistent"].pics_spot, (3, 4))
        self.assertIsInstance(k["persistent"].pics_spot, tuple)

    def test_bad_settings_never_written(self):
        k, ms = self.kit()
        ms.apply = self.raise_restart
        self.write_file({"schema_version": 1, "sets": [{"name": "S", "mods": [{"id": "Pics", "folder": "Pics"}],
            "settings": {"Pics": {"_hidden": 1, "scmk_g_fps": 30, "a b": 1, "pics_on": "yes", "pics_size": 99},
                         "Gone": {"gone_x": 1}}}]})               # Gone isn't installed: its settings aren't written
        with self.assertRaises(self.Restart):
            k["scmk_modsets_switch"]("S")
        for key in ("_hidden", "scmk_g_fps", "a b", "gone_x"):
            self.assertIsNone(getattr(k["persistent"], key, None))
        self.assertIsNone(getattr(k["persistent"], "pics_on", None))      # its row takes a bool only
        self.assertIsNone(getattr(k["persistent"], "pics_size", None))    # 99 is past the slider's 10

    def test_settings_keyed_by_the_mods_list_id(self):
        # review of 1.0.4, Important 1: a mod whose register id isn't its folder (a kit mod unzipped as "Tint-main")
        # had its settings saved under the register id but matched by folder, so a switch skipped them
        k, ms = self.kit()
        ms.active["Tint-main"] = os.path.join(self.tmp, "Tint-main")
        k["SCMK_SAVEMODS"]["now"] = None
        m = k["scmk"].register("Tint", version="1.0")
        m.folder = "Tint-main"
        m.settings().toggle("tint_on", "On", default=False)
        k["persistent"].tint_on = True
        k["scmk_modsets_save"]("S")
        self.assertEqual(self.read_file()["sets"][0]["settings"]["Tint-main"], {"tint_on": True})
        k["persistent"].tint_on = False
        ms.apply = self.raise_restart
        with self.assertRaises(self.Restart):
            k["scmk_modsets_switch"]("S")
        self.assertIs(k["persistent"].tint_on, True)
        # a file keyed by the register id (as 0.9.24's first builds wrote it) still applies
        k["persistent"].tint_on = False
        self.write_file({"schema_version": 1, "sets": [{"name": "Old", "mods": [{"id": "Tint-main", "folder": "Tint-main"}],
                                                         "settings": {"Tint": {"tint_on": True}}}]})
        with self.assertRaises(self.Restart):
            k["scmk_modsets_switch"]("Old")
        self.assertIs(k["persistent"].tint_on, True)

    def test_apply_error_puts_settings_back(self):
        # review of 1.0.4, Minor 3 graded Important: an apply failing with an error (not the restart) left the settings
        # switched while the mods weren't
        k, ms = self.kit()
        k["persistent"].pics_size = 7
        self.write_file({"schema_version": 1, "sets": [{"name": "S", "mods": [{"id": "Pics", "folder": "Pics"}],
                                                         "settings": {"Pics": {"pics_size": 2}}}]})

        def broken(sel):
            raise ValueError("a bug in an apply")
        ms.apply = broken
        with self.assertRaises(ValueError):
            k["scmk_modsets_switch"]("S")
        self.assertEqual(k["persistent"].pics_size, 7)
        self.assertIsNone(k["persistent"].scmk_modset_undo)

    def test_loaded_mods_write_only_declared_keys(self):
        # review of 1.0.4, Minor 4 graded Important: an entry under the kit's id or a loaded mod could write any plain
        # persistent key (the game's own too); a loaded mod's entry writes only keys its page declares, the kit's none
        k, ms = self.kit(off={"Calm": {"name": "Calm"}})
        ms.apply = self.raise_restart
        self.write_file({"schema_version": 1, "sets": [{"name": "S",
            "mods": [{"id": "Pics", "folder": "Pics"}, {"id": "Calm", "folder": "Calm"}],
            "settings": {"Pics": {"gallery_all": True, "pics_size": 3}, "SCModKit": {"game_flag": 1},
                         "Calm": {"calm_level": 2}}}]})          # Calm isn't loaded: checked at the next start
        with self.assertRaises(self.Restart):
            k["scmk_modsets_switch"]("S")
        self.assertIsNone(getattr(k["persistent"], "gallery_all", None))
        self.assertIsNone(getattr(k["persistent"], "game_flag", None))
        self.assertEqual(k["persistent"].pics_size, 3)
        self.assertEqual(k["persistent"].calm_level, 2)

    def test_long_names_wrap_in_the_row(self):
        # review of 1.0.4, Important 2: a frame doesn't clip, so a long name on one line ("nobreak") drew over the
        # row's mark and buttons (40 Chinese characters at size 20 are ~800 px); the name wraps in its column instead
        with open(os.path.join(KIT, "scmk_62_modsets.rpy"), encoding="utf-8") as f:
            row = f.read().split("screen scmk_modsets_row")[1].split("\nscreen ")[0]
        name_line = next(l for l in row.splitlines() if "scmk_modsets_esc(_s[\"name\"])" in l)
        self.assertNotIn("nobreak", name_line)
        self.assertIn("xsize", name_line)
        self.assertIn('language "anywhere"', name_line)     # one long word (40 W's in the game check) breaks too

    def test_next_start_waits_for_late_pages(self):
        # final review of 1.0, kit Important 1: SC Motion declares "New motion" and Force at init 9999, after the
        # kit's init 1001; the check after a switch runs when the game starts, so a row declared late keeps the set's
        # value, and a key no page declares still goes back
        k, ms = self.kit()
        k["persistent"].other_mode = "new"
        k["persistent"].late_force = 50
        k["persistent"].scmk_modset_undo = {"name": "S", "old": {"other_mode": "old", "late_force": 100}}
        late = k["scmk"].register("Late", version="1.0")
        late.folder = "Pics"
        late.settings().slider("late_force", "Force", 0, 150, default=100)       # declared after init 1001
        for cb in list(k["config"].start_callbacks):
            cb()
        self.assertEqual(k["persistent"].late_force, 50)
        self.assertEqual(k["persistent"].other_mode, "old")
        self.assertIsNone(k["persistent"].scmk_modset_undo)

    def test_next_start_puts_back_undeclared_keys(self):
        k, ms = self.kit()
        k["persistent"].other_mode = "new"
        k["persistent"].pics_size = 3
        k["persistent"].scmk_modset_undo = {"name": "S", "old": {"other_mode": "old", "pics_size": 5}}
        k["_scmk_modsets_next_start"]()
        self.assertEqual(k["persistent"].other_mode, "old")     # no loaded page declares it
        self.assertEqual(k["persistent"].pics_size, 3)          # Pics declares it and 3 is fine
        self.assertIsNone(k["persistent"].scmk_modset_undo)

    # ---- Task 3: the Game page section and the dialogs ------------------------
    def test_page_has_the_section(self):
        k, ms = self.kit()
        rows = [i for i in k["scmk"].me.page.items if i.kind == "custom"]
        self.assertEqual([i.screen for i in rows], ["scmk_modsets_row"])
        self.assertTrue(k["scmk"].me.page.visible(rows[0]))

    def test_section_hidden_without_mod_support(self):
        k = load_kit()
        row = next(i for i in k["scmk"].me.page.items if i.kind == "custom")
        self.assertFalse(k["scmk"].me.page.visible(row))

    def test_missing_lines_escaped_and_capped(self):
        k, ms = self.kit()
        missing = [{"id": "m%d" % i, "name": "{b}M%d" % i, "version": "1", "folder": "M%d" % i} for i in range(10)]
        lines = k["scmk_modsets_missing_lines"](missing)
        self.assertEqual(lines[0], k["scmk_t"]("sets_missing", name="{{b}M0", version="1"))
        self.assertEqual(len(lines), 9)
        self.assertEqual(lines[-1], k["scmk_t"]("save_mods_more", n=2))
        self.assertEqual(k["scmk_modsets_missing_lines"]([{"id": "x"}]), [k["scmk_t"]("sets_missing", name="x",
                                                                                         version="").strip()])

    def test_saving_from_the_dialog(self):
        k, ms = self.kit()
        self.write_raw("{not json")
        k["scmk_modsets_ask_name"]()
        k["SCMK_MODSETS"]["typed"] = "  Mine "
        k["scmk_modsets_save_typed"]()
        self.assertEqual([s["name"] for s in k["scmk_modsets_list"]()], ["Mine"])
        self.assertEqual(self.notified, [k["scmk_t"]("sets_kept", file=k["SCMK_MODSETS"]["kept"])])

    # ---- 1.0.16: the minors ----
    def test_mod_sets_unreadable_file_says_so(self):
        # M4: the row's note says the file couldn't be read, not "No sets saved yet."
        k, ms = self.kit()
        t = k["scmk_t"]
        self.assertEqual(k["scmk_modsets_note"](), t("sets_none"))          # no file yet
        self.write_raw("{not json")
        self.assertEqual(k["scmk_modsets_note"](), t("sets_broken"))
        self.assertNotEqual(t("sets_broken"), "sets_broken")
        self.write_file({"schema_version": 2, "sets": [{"name": "X"}]})
        self.assertEqual(k["scmk_modsets_note"](), t("sets_newer"))
        self.write_file({"schema_version": 1, "sets": [{"name": "X"}]})
        self.assertIsNone(k["scmk_modsets_note"]())
        with open(os.path.join(KIT, "scmk_62_modsets.rpy"), encoding="utf-8") as f:
            row = f.read().split("screen scmk_modsets_row")[1].split("\nscreen ")[0]
        self.assertIn("scmk_modsets_note()", row)
        self.assertNotIn('scmk_t("sets_none")', row)

    def test_mod_sets_write_failed_after_keeping_aside(self):
        # M5: the old file was kept aside, then the new one couldn't be written: both are said
        k, ms = self.kit()
        self.write_raw("{not json")
        k["scmk_modsets_write"] = lambda data: False
        k["scmk_modsets_ask_name"]()
        k["SCMK_MODSETS"]["typed"] = "Mine"
        k["scmk_modsets_save_typed"]()
        self.assertEqual(len(self.notified), 1)
        self.assertIn(k["scmk_t"]("sets_kept", file=k["SCMK_MODSETS"]["kept"]), self.notified[0])
        self.assertIn(k["scmk_t"]("sets_not_saved"), self.notified[0])


class BugReport(unittest.TestCase):
    TB = """While running game code:
  File "game/source/scenes/map.rpy", line 46, in script
  File "game/source/gui/sleep.rpy", line 24, in <module>
NameError: name 'int_size' is not defined

-- Full traceback --
Traceback (most recent call last):
  File "renpy/ast.py", line 2251, in execute
NameError: name 'int_size' is not defined
"""

    def test_made_by_the_kit(self):
        k = load_kit()
        self.assertIn("scmk_g_bug_mode", [i.key for i in k["scmk"].me.page.items if i.key])
        self.assertIn("SCModKit.bugreport", [x.full for x in k["SCMK_KEYS"]])
        self.assertEqual(k["scmk_bug_mode"](), "ask")               # asks first, until the player says otherwise
        what = k["scmk_bug_what"](self.TB)
        self.assertEqual(what, "NameError: name 'int_size' is not defined (game/source/gui/sleep.rpy, line 24)")
        text = k["scmk_bug_report_text"]({
            "kit": "0.2.0", "game": "0.15", "renpy": "8.5.3", "system": "Windows 11", "date": "2026-11-27 16:00",
            "lang": "ru", "difficulty": "normal", "day": 3, "where": "game/source/scenes/map.rpy:46",
            "screens": ["map_screen"], "said": "Hello.", "error": self.TB, "crash_save": True,
            "begin": {"kind": "load", "day": 3},
            "steps": [{"t": "15:59:01", "day": 3, "kind": "place", "text": "the story went to map"},
                      {"t": "15:59:40", "day": 3, "kind": "click", "text": 'clicked "Sump City"  -> Jump(sump)'}],
            "mods": [("SCModKit", "0.2.0", "SC Mod Kit"), ("Pics", "1.0", "Pics")],
            "hooks": [("Hero.apply_status", ["SCModKit"])],
            "logs": [("SCModKit", "12:00 registered\n12:01 key Pics.open: can't use F8")],
            "onscreen": [("screen sleep_screen", ['"Riot Risk: -36%"', "picture images/a.png   MISSING: the game can't find this file"])]})
        top, _, details = text.partition("-------- Details (only if you need them) --------")
        for part in ("after an error in the game", "Saintly Corruption 0.15: bug report",
                     "Error:     NameError: name 'int_size' is not defined (game/source/gui/sleep.rpy, line 24)",
                     "Where:     game/source/scenes/map.rpy:46", "Last line: Hello.", "Game:      day 3, normal difficulty, language ru",
                     "Missing:   the game can't find images/a.png",
                     "  1. Load the player's save from day 3", '  2. Click "Sump City".', "  3. The error happens.",
                     "\"Crash save\"", "Other mods on: Pics 1.0", "fan-made mod"):
            self.assertIn(part, top)                                # what fixes it, first
        for part in ("Versions: game 0.15, SC Mod Kit 0.2.0, Ren'Py 8.5.3, Windows 11", "Hero.apply_status (SCModKit)",
                     '15:59:40 day 3  click "Sump City"  -> Jump(sump)', "Loaded a save: map", "The error in full:",
                     "  [screen sleep_screen]", "    texts: Riot Risk: -36%", "    picture images/a.png   MISSING",
                     "Log of SCModKit: its errors and warnings", "can't use F8"):
            self.assertIn(part, details)                            # the rest, below the line
        self.assertNotIn("12:00 registered", text)                 # a log's ordinary lines are left out
        for gone in ("screenshot", ".save", "steps/"):            # text only: no pictures, no save
            self.assertNotIn(gone, text)
        key = k["scmk_bug_report_text"]({"mods": [("SCModKit", "0.2.0", "SC Mod Kit")]})
        self.assertIn("when the player pressed the report key", key)
        self.assertIn("ask them what it was", key)
        self.assertIn("Here the player sees the problem.", key)
        self.assertNotIn("Crash save", key)
        self.assertNotIn("Other mods on", key)                     # no other mod to suspect

    def test_steps_in_a_developers_words(self):
        k = load_kit()
        steps = [{"kind": "place", "text": "the story went to map"},
                 {"kind": "click", "words": "Chapel", "act": "Jump(church)", "on": "map_screen",
                  "now": {"screens": ["map_screen", "quick_menu"], "where": "game/map.rpy:10"}},
                 {"kind": "place", "text": "the story went to church.main"},
                 {"kind": "click", "words": "", "act": "SetVariable(game.location = church), Jump(map.enter)",
                  "pic": "images/map/church.png", "now": {"screens": ["church_screen", "quick_menu"], "where": "game/church.rpy:5"}}]
        now = {"screens": ["church_screen", "location_ui", "quick_menu"], "where": "game/church.rpy:108"}
        lines = k["scmk_bug_repro"](steps, {"kind": "new"}, now)
        self.assertEqual(lines[0], "Start a new game.")
        self.assertEqual(lines[1], 'On map_screen, click "Chapel". Then church_screen opens, at game/church.rpy:5.')
        self.assertEqual(lines[2], "Click the button showing images/map/church.png (sets game.location = church). "
                                   "Then location_ui opens.")       # where it ends is the report's Where line
        used = [{"kind": "click", "words": "Go", "on": ["location_ui", "map_screen"],
                 "now": {"screens": ["location_ui", "map_screen"]}}]
        self.assertTrue(k["scmk_bug_repro"](used, None, {"screens": ["location_ui"]})[0].startswith("On map_screen,"))
        tb = k["_scmk_bug_tb"]('  File "a.py", line 1\n    f(x)\n    ~^^^\nNameError: x')
        self.assertNotIn("^", tb)
        self.assertIn("NameError: x", tb)
        many = [{"kind": "click", "words": str(i)} for i in range(15)]
        lines = k["scmk_bug_repro"](many)
        self.assertEqual(len(lines), 11)                           # the last clicks, and a line for the rest
        self.assertIn("5 more clicks", lines[0])

    def test_form_filled_in_and_about_a_mod(self):
        k = load_kit()
        steps = [{"kind": "place", "text": "the story went to map"},
                 {"kind": "click", "text": 'clicked "Chapel"  -> Jump(church)'},
                 {"kind": "place", "text": "the story went to church.main"}]
        self.assertEqual(k["scmk_bug_prefill"](steps), '1. Click "Chapel".')
        auto = k["scmk_bug_prefill"](steps, {"kind": "new"})
        self.assertEqual(auto, '1. Start a new game.\n2. Click "Chapel".')
        info = {"about": ("GalleryMotion", "Gallery Motion", "1.3.0", "gAmb1t"), "wrong": "The frames jump.",
                "expect": "Smooth motion.", "how": auto, "how_auto": auto, "steps": steps, "mods": []}
        text = k["scmk_bug_report_text"](info)
        for part in ("Bug report for the mod Gallery Motion 1.3.0 (by gAmb1t)", "Problem:   The frames jump.",
                     "Expected:  Smooth motion."):
            self.assertIn(part, text)
        self.assertNotIn("The player's own words", text)           # not changed: the steps aren't given twice
        info["how"] = "I went to the gallery and pressed Play twice"
        self.assertIn("I went to the gallery and pressed Play twice", k["scmk_bug_report_text"](info))
        self.assertEqual(k["SCMK_BUG_FORM"]["wrong"], "")         # the one thing only the player can say starts empty

    def test_check_first_the_usual_false_reports(self):
        files = {"assets/Pics/a.png": b"MINE"}
        k = load_kit(files=files)
        pics = k["scmk"].register("Pics", name="Picture Pack")
        state = {"on": True}
        pics.swap_file("images/a.png", "assets/Pics/a.png", when=lambda: state["on"])
        info = {"onscreen": [("scene", ["picture images/a.png", "picture images/b.png"])], "screens": []}
        facts = k["_scmk_bug_facts"](info)
        self.assertEqual(facts["pics"], [("images/a.png", "Picture Pack")])
        state["on"] = False                                         # its switch is off: not its picture now
        self.assertEqual(k["_scmk_bug_facts"](info)["pics"], [])
        lines = k["scmk_bug_check_lines"]({"pics": [("images/a.png", "Picture Pack")],
                                           "screens": [("journal_screen", "Battle Journal")],
                                           "changers": [("Balance Tweak", "game numbers")],
                                           "save_version": "0.14", "console": True}, "0.15")
        text = "\n".join(lines)
        for part in ("Picture Pack changes pictures on screen (images/a.png)", "send the report to its author",
                     "A screen of the mod Battle Journal is open (journal_screen)", "Balance Tweak changes game numbers",
                     "a save made in version 0.14 (the game is now 0.15)", "console was opened"):
            self.assertIn(part, text)
        self.assertEqual(k["scmk_bug_check_lines"]({"save_version": "0.15"}, "0.15"), [])     # a save of this version is fine
        about = k["scmk_bug_check_lines"]({"screens": [("journal_screen", "Battle Journal")]}, "0.15", "Battle Journal")
        self.assertEqual(about, [])                                 # a report about that mod: no need to point at it
        report = k["scmk_bug_report_text"]({"game": "0.15", "facts": {"console": True}, "mods": []})
        self.assertIn("Check first (these, not the game, may cause it):", report.split("Steps to make it happen again")[0])

    def test_one_report_for_the_same_thing(self):
        k = load_kit()
        S = k["scmk_bug_sig"]
        self.assertEqual(S(self.TB), S(self.TB + "\nmore"))         # the same error, however long
        self.assertEqual(S(wrong="The  candles flicker", where="a.rpy:1"), S(wrong="the candles flicker ", where="a.rpy:1"))
        self.assertNotEqual(S(wrong="The candles flicker", where="a.rpy:1"), S(wrong="The candles flicker", where="b.rpy:9"))

    def test_the_key_needs_the_players_words(self):
        k = load_kit()
        F = k["SCMK_BUG_FORM"]
        F["wrong"] = "   "
        self.assertFalse(k["scmk_bug_form_ready"]())
        F["wrong"] = "bad"
        self.assertFalse(k["scmk_bug_form_ready"]())
        F["wrong"] = "The candles flicker"
        self.assertTrue(k["scmk_bug_form_ready"]())
        F["wrong"] = ""

    def test_a_new_game_starts_the_steps_again(self):
        k = load_kit()
        for name in ("splashscreen", "main_menu_screen", "start.init_variables", "start.populate_breadcrumbs", "map"):
            k["_scmk_bug_label"](name, False)
        self.assertEqual(k["SCMK_BUG"]["begin"]["kind"], "new")
        self.assertEqual([s["label"] for s in k["SCMK_BUG"]["steps"]],
                         ["start.init_variables", "start.populate_breadcrumbs", "map"])

    def test_no_screenshots_anywhere(self):
        code = _read(os.path.join(KIT, "scmk_64_bugreport.rpy"), "utf-8") + _read(os.path.join(KIT, "scmk_61_crash.rpy"), "utf-8")
        for call in ("renpy.screenshot(", "screenshot_to_bytes", "renpy.save(\"bug"):
            self.assertNotIn(call, code)

    def test_no_user_names(self):
        k = load_kit()
        game = r"C:\Users\Someone\Games\SC"
        out = k["scmk_bug_clean"]('File "' + game + r'\game\a.rpy"' + "\nC:/Users/Someone/AppData/x.txt",
                                  game, r"C:\Users\Someone")
        self.assertNotIn("Someone", out)
        self.assertIn("<game>", out)

    def test_actions_in_words(self):
        k = load_kit()
        A = k["scmk_bug_action_text"]
        Jump = type("Jump", (), {})
        j = Jump()
        j.label = "chapel_menu"
        Function = type("Function", (), {})
        f = Function()
        f.callable, f.args, f.kwargs = (lambda: None), ("church",), {"fast": True}
        f.callable.__name__ = "go_to"
        self.assertEqual(A(j), "Jump(chapel_menu)")
        self.assertEqual(A(f), "Function go_to(church, fast=True)")
        self.assertEqual(A([j, None]), "Jump(chapel_menu)")
        SetVariable = type("SetVariable", (), {})
        s = SetVariable()
        s.variable, s.value = "game.location", type("Location", (), {"key": "church"})()
        self.assertEqual(A(s), "SetVariable(game.location = church)")

    def test_last_steps_only(self):
        k = load_kit()
        for i in range(100):
            k["_scmk_bug_label"]("place_{}".format(i), False)
        k["_scmk_bug_label"]("_hidden", False)                     # Ren'Py's own labels aren't places
        steps = k["SCMK_BUG"]["steps"]
        self.assertEqual(len(steps), k["SCMK_BUG_KEEP"])
        self.assertEqual(steps[-1]["text"], "the story went to place_99")


class Performance(unittest.TestCase):
    def test_auto_picture_memory(self):
        k = load_kit()
        F = k["scmk_perf_cache_for"]
        self.assertIsNone(F(None))                   # can't read it: Ren'Py's own size
        self.assertIsNone(F(4))
        self.assertIsNone(F(6))
        self.assertEqual(F(7.8), 800)                # sold as 8 GB
        self.assertEqual(F(15.7), 1200)              # sold as 16 GB
        self.assertEqual(F(32), 1200)
        self.assertIn("auto", [o[0] for i in k["scmk"].me.page.items if i.key == "scmk_g_cache" for o in i.options])

    def test_stops_counted(self):
        k = load_kit()
        s = {"stops": 0, "longest": 0.0}
        for gap in (0.05, 0.05, 0.4, 0.2, 30.0):     # 30 s: the PC slept, not a stop
            k["scmk_perf_count"](s, gap)
        self.assertEqual(s["stops"], 2)
        self.assertAlmostEqual(s["longest"], 0.4)

    def test_places_one_of_each_first(self):
        k = load_kit()
        order = k["scmk_places_order"]({"church": ["c1"], "bay": ["b1", "b2", "b3"], "deck": ["d1", "d2"]}, 4)
        self.assertEqual(order, ["b1", "c1", "d1", "b2"])
        self.assertEqual(len(k["scmk_places_order"]({"a": ["x"] * 20}, 5)), 5)    # never more than memory holds

    def test_frame_cap(self):
        k = load_kit()
        seen = []
        original = lambda d, when: seen.append(when)
        cap = k["SCMK_FPS_CAP"]
        cap["cap"] = 60
        k["_scmk_redraw_capped"](original, "star", 0)
        k["_scmk_redraw_capped"](original, "blink", 2.5)          # a later redraw is left as it is
        cap["cap"] = None
        k["_scmk_redraw_capped"](original, "star", 0)             # no cap chosen: Ren'Py's own timing
        self.assertAlmostEqual(seen[0], 1 / 60.0)
        self.assertEqual(seen[1:], [2.5, 0])

    def test_map_stars_move_like_the_games(self):
        k = load_kit()
        X = k["scmk_star_x"]
        self.assertAlmostEqual(X(0, 0.2, 10), 0.2)              # starts where the game puts it
        self.assertAlmostEqual(X(5, 0.2, 10), 0.625)            # halfway to the right edge (1.05)
        self.assertAlmostEqual(X(10, 0.2, 10), -0.05)           # then jumps to the left edge
        self.assertAlmostEqual(X(15, 0.2, 10), 0.5)             # and crosses the whole screen in `duration`
        self.assertAlmostEqual(X(30, 0.2, 10), -0.05)
        self.assertEqual(X(3, 0.4, 0), 0.4)                     # a broken duration doesn't crash the map

    def test_in_bug_reports(self):
        k = load_kit()
        text = k["scmk_bug_report_text"]({"perf": "graphics NVIDIA (gl2); stops over 0.15 s this session: 2", "mods": []})
        self.assertIn("Performance: graphics NVIDIA (gl2); stops over 0.15 s this session: 2",
                      text.split("Details (only if you need them)")[1])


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
        self.assertEqual(k["scmk_key_text"]("shift_K_DOWN"), "Shift + Down")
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

    def test_game_texts_name_the_studio(self):
        # the in-game skills help points to the desktop app, which is SC Mod Studio since 0.9.13
        texts = load_kit()["SCMK_TEXTS_BUILTIN"]
        self.assertEqual(len(texts), 6)
        for lang, d in texts.items():
            self.assertIn("SC Mod Studio", d["mk_skills_help"], lang)
            self.assertNotIn("Mod Maker", d["mk_skills_help"], lang)


class DataMods(unittest.TestCase):
    def setUp(self):
        self.k = load_kit()
        self.check = self.k["scmk_json_check"]

    # ---- 0.8.1: the 0.7 review's checker gaps ----
    SK = {"key": "m_word", "menu": "willpower", "cost": 5, "cost_type": "willpower", "target": "none",
          "does": [{"add": {"stamina": 1}}]}
    ST = {"key": "m_calm", "icon": "debuff", "turns": 2}

    def errors_of(self, data, **kw):
        return self.check(json.dumps(data, indent=2), **kw)[1]

    def test_every_turn_checked_like_a_skill(self):
        for bad, word in (({"add": {"stamina": 1}, "ad": {"energy": 1}}, '"ad"'),
                          ({"sub": {"enemy.arousal": 5}}, "enemy"),
                          ({"start_scene": "mouth"}, "start_scene")):
            errors = self.errors_of({"statuses": [dict(self.ST, every_turn=bad)]})
            self.assertEqual(len(errors), 1, errors)
            self.assertIn(word, errors[0])
            self.assertRegex(errors[0], r"^line \d+")
        self.assertEqual(self.errors_of({"statuses": [dict(self.ST, every_turn={"add": {"stamina": 1}})]}), [])

    def test_types_of_infinite_and_group(self):
        errors = self.errors_of({"statuses": [dict(self.ST, infinite="no", group=3)]})
        self.assertEqual(len(errors), 2, errors)
        self.assertTrue(any('"infinite"' in e for e in errors) and any('"group"' in e for e in errors))
        self.assertEqual(self.errors_of({"statuses": [dict(self.ST, infinite=True, group="calm")]}), [])

    def test_a_key_twice_in_one_file(self):
        errors = self.errors_of({"statuses": [self.ST, dict(self.ST, turns=3)], "skills": [self.SK, self.SK]})
        self.assertEqual(len(errors), 2, errors)
        self.assertTrue(all("twice" in e for e in errors))
        self.assertTrue(any("m_calm" in e for e in errors) and any("m_word" in e for e in errors))

    def test_a_status_named_but_not_there(self):
        sk = dict(self.SK, not_while="m_gone", does=[{"add": {"stamina": 1}, "give_status": ["m_calm", "orgasm"]}])
        rule = {"on": "battle_end", "give_status": "m_lost"}
        data = {"statuses": [self.ST], "skills": [sk], "rules": [rule]}
        self.assertEqual(self.errors_of(data), [])                        # nothing to compare with: not checked
        errors = self.errors_of(data, known_statuses=["orgasm"])           # in the game: every status it has
        self.assertEqual(len(errors), 2, errors)
        self.assertTrue(any("m_gone" in e for e in errors) and any("m_lost" in e for e in errors))
        errors = self.errors_of(dict(data, rules=[{"on": "battle_end", "give_status": "stun"}]), own_prefix="m_")
        self.assertEqual(len(errors), 1, errors)                           # the desktop app: only this mod's keys
        self.assertIn("m_gone", errors[0])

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
        _, errors = self.check('{"settings": [{"toggle": "a_on", "label": "On", "defualt": false}]}')
        self.assertIn('unknown part "defualt"', errors[0])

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

    def test_picture_finder_never_copies_the_games_art(self):
        # the picker keeps references to the game's picture: a link to a picture of the modder's, or edits.
        # Its only file is the mod's scmk.json; the game's picture is never written anywhere.
        files = {"images/scenes/map/map_bg.png": b"THE GAME'S ART"}
        k = load_kit(files=files, active={"MyPack": {"name": "My Pack"}})
        root = k["store"].mod_support.active["MyPack"]
        os.makedirs(root)
        _write(os.path.join(root, "scmk.json"), b'{"game": ">=0.15", "pictures": true}')
        k["renpy"].run = lambda action: None
        k["OpenDirectory"] = lambda path: None
        k["renpy"].image_size = lambda path: (1920, 1080)
        game = "images/scenes/map/map_bg.png"
        k["scmk_maker_link_open"](game)
        k["SCMK_MAKER"]["link_file"] = "skies/my_sky.png"
        k["scmk_maker_link_save"]()
        self.assertIn("1920 x 1080", k["SCMK_MAKER"]["msg"])
        k["scmk_maker_edit_open"](game)
        k["SCMK_MAKER"]["ed"].update(brightness=0.2, tint="#a8c8ff", flip="horizontal")
        k["scmk_maker_edit_save"]()
        made = [os.path.relpath(os.path.join(r, f), root) for r, _, fs in os.walk(root) for f in fs]
        self.assertEqual(made, ["scmk.json"])
        self.assertTrue(os.path.isdir(os.path.join(root, "assets", "MyPack", "skies")))
        pics = json.loads(_read(os.path.join(root, "scmk.json"), "utf-8"))["pictures"]
        self.assertEqual(pics["link"], {game: "skies/my_sky.png"})
        self.assertEqual(pics["edit"], {game: {"brightness": 0.2, "tint": "#a8c8ff", "flip": "horizontal"}})
        self.assertEqual(k["scmk_json_check"](_read(os.path.join(root, "scmk.json"), "utf-8"))[1], [])
        k["scmk_maker_edit_open"](game)
        k["scmk_maker_edit_remove"]()
        self.assertNotIn("edit", json.loads(_read(os.path.join(root, "scmk.json"), "utf-8"))["pictures"])

    def test_bad_names(self):
        k = load_kit()
        tmp = tempfile.mkdtemp()
        with self.assertRaises(ValueError):
            k["scmk_maker_make"]("NoCodeRules", "", "", "me", tmp)
        k["scmk_maker_make"]("NoCodeRules", "Mine", "", "me", tmp)
        with self.assertRaises(ValueError):
            k["scmk_maker_make"]("NoCodeRules", "Mine", "", "me", tmp)

    # ---- skills and statuses (0.7.3) ----
    def core(self):
        sys.path.insert(0, os.path.join(TOOLS, "SCModStudio", "sidecar"))
        import scmk_maker_core as core
        sys.path.pop(0)
        return core

    def test_skill_and_status_rows(self):
        core = self.core()
        m = core.Mod(os.path.join(REPO, "examples", "CalmingWordNoCode"))
        st, sk = m.statuses()[0], m.skills()[0]
        self.assertEqual(core.status_words(st), "Calm: 3 turns, stamina +5 each turn, battle only")
        self.assertEqual(core.skill_words(sk, m.statuses()), "Calming Word: willpower 30, enemy arousal -15, gives Calm")
        self.assertEqual(core.skill_words({"key": "a_b", "menu": "stamina", "cost": 0, "cost_type": "stamina",
                                           "target": "none", "does": [{"add": {"energy": 5}, "set": {"fatigue": 0}}]}),
                         "a_b: stamina 0, energy +5, fatigue = 0")

    def test_forms_round_trip(self):
        core = self.core()
        out = tempfile.mkdtemp()
        folder = os.path.join(out, "Soothing")
        os.makedirs(folder)
        _write(os.path.join(folder, "mod.json"), b'{"name": "Soothing", "author": "Ann", "version": "0.1.0"}')
        m = core.Mod(folder)
        st = core.status_from_form({"key": "", "name": "Soothed", "text": "Stamina back each turn.", "icon": "debuff",
                                    "turns": 2, "infinite": False, "battle_only": True, "group": "", "short": "",
                                    "stats": "", "how1": "add", "what1": "stamina", "by1": "5",
                                    "how2": "", "what2": "", "by2": ""}, m.id)
        self.assertEqual(st, {"key": "soothing_soothed", "icon": "debuff", "turns": 2, "battle_only": True,
                              "every_turn": {"add": {"stamina": 5}},
                              "tooltip": "{size=+3}Soothed{/size}\n{i}Stamina back each turn.{/i}"})
        sk = core.skill_from_form({"key": "", "name": "Soothe", "text": "", "menu": "willpower", "cost": 20,
                                   "cost_type": "willpower", "target": "enemy", "cutin": "", "icon": "",
                                   "not_while": "soothing_soothed", "how1": "sub", "what1": "enemy.arousal", "by1": "10",
                                   "how2": "", "what2": "", "by2": "", "how3": "", "what3": "", "by3": "",
                                   "give": "soothing_soothed", "message": "Soothed."}, m.id)
        self.assertEqual(sk["key"], "soothing_soothe")
        self.assertEqual(sk["does"], [{"sub": {"enemy.arousal": 10}, "give_status": "soothing_soothed"}])
        m.statuses().append(st)
        m.skills().append(sk)
        self.assertEqual(m.check(), [])
        m.save()
        again = core.Mod(folder)
        self.assertEqual(again.data["kit"], ">=0.7.2")         # skills need the kit that has them
        again.data["kit"] = ">=0.3"
        self.assertEqual(json.loads(again.json_text())["kit"], ">=0.7.2")
        again.data["kit"] = ">=0.8"
        self.assertEqual(json.loads(again.json_text())["kit"], ">=0.8")
        self.assertEqual(again.statuses(), [st])
        self.assertEqual(again.skills(), [sk])
        # an entry shown in the form and saved unchanged stays the same, other languages and all
        cw = core.Mod(os.path.join(REPO, "examples", "CalmingWordNoCode"))
        for e, values, back in ((cw.statuses()[0], core.status_form_values, core.status_from_form),
                                (cw.skills()[0], core.skill_form_values, core.skill_from_form)):
            self.assertEqual(back(values(e), cw.id, old=e), e)
        # a new English text drops the old translations; changes the form doesn't show are kept
        sk2 = dict(cw.skills()[0], does=cw.skills()[0]["does"] + [{"notify": "x"}])
        v = core.skill_form_values(sk2)
        v["name"] = "Calm Word"
        new = core.skill_from_form(v, cw.id, old=sk2)
        self.assertEqual(new["name"], "Calm Word")
        self.assertEqual(new["does"][1], {"notify": "x"})
        shutil.rmtree(out, ignore_errors=True)

    def test_forms_keep_what_they_dont_show(self):
        # opened in a form and saved with no change, an entry stays the same, even with more changes than the
        # form has rows, or a tooltip written by hand
        core = self.core()
        st = {"key": "m_calm", "icon": "debuff", "turns": 2,
              "every_turn": {"add": {"stamina": 5, "energy": 2}, "sub": {"arousal": 3}},
              "tooltip": {"en": "Calm: rest", "ru": "Покой"}}
        sk = {"key": "m_word", "name": "Word", "menu": "willpower", "cost": 5, "cost_type": "willpower", "target": "enemy",
              "tooltip": {"en": "A word, said softly.", "ru": "Слово"},
              "does": [{"add": {"stamina": 1, "energy": 1}, "sub": {"arousal": 1}, "mult": {"fatigue": 0.5},
                        "set": {"momentum": True}}]}
        self.assertEqual(core.status_from_form(core.status_form_values(st), "M", old=st), st)
        self.assertEqual(core.skill_from_form(core.skill_form_values(sk), "M", old=sk), sk)
        # a new value in a row still replaces what that row showed
        v = core.status_form_values(st)
        v["by1"] = "9"
        self.assertEqual(core.status_from_form(v, "M", old=st)["every_turn"],
                         {"add": {"stamina": 9, "energy": 2}, "sub": {"arousal": 3}})

    def test_in_game_short_form_raises_mod_json_too(self):
        # review of 0.9.21 (I-1): skills came in kit 0.7.2; the in-game short form raised only scmk.json's "kit", so
        # mod.json's "SCModKit" (which wins, and which SCModStore reads) still said >=0.3
        k = load_kit(active={"Soothing": {"name": "Soothing"}})
        root = k["store"].mod_support.active["Soothing"]
        os.makedirs(root)
        _write(os.path.join(root, "scmk.json"), b'{"kit": ">=0.3"}')
        _write(os.path.join(root, "mod.json"), json.dumps(
            {"schema_version": 1, "id": "Soothing", "name": "Soothing", "version": "0.1.0", "author": "me",
             "game": ">=0.15", "needs": {"SCModKit": ">=0.3", "Other": ">=1"}}).encode("utf-8"))
        q = k["SCMK_MAKER"]["q"]
        q.update(name="Soothe", menu="willpower", cost="20", what="enemy.arousal", how="sub", by="10", turns="0")
        k["scmk_maker_quick_save"]()
        self.assertEqual(json.loads(_read(os.path.join(root, "scmk.json"), "utf-8"))["kit"], ">=0.7.2")
        mj = json.loads(_read(os.path.join(root, "mod.json"), "utf-8"))
        self.assertEqual(mj["needs"], {"SCModKit": ">=0.7.2", "Other": ">=1"})
        self.assertEqual(list(mj["needs"]), ["SCModKit", "Other"])          # in place, the order kept
        self.assertEqual(list(mj)[:3], ["schema_version", "id", "name"])
        # a legacy mod.json is left as it is (the kit falls back to scmk.json's "kit" there)
        _write(os.path.join(root, "mod.json"), b'{"name": "Soothing", "author": "me", "version": "0.1.0"}')
        q.update(name="Calm", turns="0")
        k["scmk_maker_quick_save"]()
        self.assertNotIn("needs", json.loads(_read(os.path.join(root, "mod.json"), "utf-8")))

    def test_in_game_short_form(self):
        core = self.core()
        k = load_kit(active={"Soothing": {"name": "Soothing"}})
        root = k["store"].mod_support.active["Soothing"]
        os.makedirs(root)
        _write(os.path.join(root, "scmk.json"), b'{"game": ">=0.15"}')
        q = k["SCMK_MAKER"]["q"]
        q.update(name="Soothe", menu="willpower", cost="20", what="enemy.arousal", how="sub", by="10", turns="2")
        k["scmk_maker_quick_save"]()
        saved = json.loads(_read(os.path.join(root, "scmk.json"), "utf-8"))
        # the desktop forms, given the same answers
        st = core.status_from_form({"key": "soothing_soothe_wait", "name": "Soothe", "icon": "debuff", "turns": 2,
                                    "battle_only": True}, "Soothing")
        sk = core.skill_from_form({"name": "Soothe", "menu": "willpower", "cost": "20", "cost_type": "willpower",
                                   "target": "enemy", "not_while": "soothing_soothe_wait", "how1": "sub",
                                   "what1": "enemy.arousal", "by1": "10", "give": "soothing_soothe_wait"}, "Soothing")
        self.assertEqual(saved["statuses"], [st])
        self.assertEqual(saved["skills"], [sk])
        self.assertEqual(saved["kit"], ">=0.7.2")
        self.assertEqual(k["scmk_json_check"](_read(os.path.join(root, "scmk.json"), "utf-8"))[1], [])
        self.assertIn("Soothing", k["SCMK_MAKER"]["msg"])
        rows = k["SCMK_MAKER"]["skill_rows"]
        self.assertEqual(rows, ["Soothe: 2 turns, battle only", "Soothe: willpower 20, enemy arousal -10, gives Soothe"])
        # the same name again is refused; no number, no status
        k["scmk_maker_quick_save"]()
        self.assertEqual(len(json.loads(_read(os.path.join(root, "scmk.json"), "utf-8"))["skills"]), 1)
        q.update(name="Rest", menu="stamina", cost="x", what="stamina", how="add", by="10", turns="")
        k["scmk_maker_quick_save"]()
        self.assertEqual(len(json.loads(_read(os.path.join(root, "scmk.json"), "utf-8"))["skills"]), 1)
        q["cost"] = "-5"                 # the checker refuses a cost below 0: the mod would stay off
        k["scmk_maker_quick_save"]()
        self.assertEqual(len(json.loads(_read(os.path.join(root, "scmk.json"), "utf-8"))["skills"]), 1)
        q["cost"] = "0"
        k["scmk_maker_quick_save"]()
        saved = json.loads(_read(os.path.join(root, "scmk.json"), "utf-8"))
        self.assertEqual(len(saved["statuses"]), 1)
        self.assertEqual(saved["skills"][1], {"key": "soothing_rest", "name": "Rest", "tooltip": "{size=+3}Rest{/size}",
                                              "menu": "stamina", "cost": 0, "cost_type": "stamina", "target": "none",
                                              "does": [{"add": {"stamina": 10}}]})

    def test_kit_raise_reads_every_spec(self):
        core = self.core()
        need = core._form("scmk_form_kit_need")
        for spec, want in ((None, ">=0.7.2"), ("0.6.8", ">=0.7.2"), (">=0.6.8,<1", ">=0.7.2,<1"), (">=0.8", ">=0.8"),
                           ("<1", ">=0.7.2,<1"), ("==0.6.8", ">=0.7.2")):
            self.assertEqual(need(spec), want, spec)
        # the desktop app and the in-game form give the same
        out = tempfile.mkdtemp()
        folder = os.path.join(out, "Soothing")
        os.makedirs(folder)
        m = core.Mod(folder)
        m.data["kit"] = ">=0.6.8,<1"
        m.statuses().append({"key": "soothing_x", "icon": "debuff", "turns": 1})
        self.assertEqual(json.loads(m.json_text())["kit"], ">=0.7.2,<1")
        k = load_kit(active={"Soothing": {"name": "Soothing"}})
        root = k["store"].mod_support.active["Soothing"]
        os.makedirs(root)
        _write(os.path.join(root, "scmk.json"), b'{"kit": ">=0.6.8,<1"}')
        k["SCMK_MAKER"]["q"].update(name="Soothe", cost="0", by="1", turns="")
        k["scmk_maker_quick_save"]()
        self.assertEqual(json.loads(_read(os.path.join(root, "scmk.json"), "utf-8"))["kit"], ">=0.7.2,<1")
        shutil.rmtree(out, ignore_errors=True)

    def test_keys_from_other_alphabets(self):
        core = self.core()
        f = {"name": "Покой", "menu": "willpower", "cost": 1, "how1": "add", "what1": "stamina", "by1": "1"}
        a = core.skill_from_form(f, "Calm")
        b = core.skill_from_form(dict(f, name="Тишина"), "Calm", taken=[a["key"]])
        self.assertEqual((a["key"], b["key"]), ("calm_skill", "calm_skill_2"))
        self.assertEqual(core.status_from_form({"name": "Покой", "turns": 1}, "Calm")["key"], "calm_status")
        k = load_kit(active={"Calm": {"name": "Calm"}})
        root = k["store"].mod_support.active["Calm"]
        os.makedirs(root)
        _write(os.path.join(root, "scmk.json"), b'{"game": ">=0.15"}')
        q = k["SCMK_MAKER"]["q"]
        for name in ("Покой", "Тишина", "Покой"):                      # the same name twice: refused
            q.update(name=name, cost="0", by="1", turns="")
            k["scmk_maker_quick_save"]()
        keys = [s["key"] for s in json.loads(_read(os.path.join(root, "scmk.json"), "utf-8"))["skills"]]
        self.assertEqual(keys, ["calm_skill", "calm_skill_2"])

    def test_same_target_from_both_forms(self):
        # the desktop form starts with no target, so the same answers give what the in-game form gives
        core = self.core()
        self.assertNotIn("target", core.SKILL_FORM_DEFAULTS)
        f = dict(core.SKILL_FORM_DEFAULTS, name="Rest", how1="add", what1="stamina", by1="5")
        self.assertEqual(core.skill_from_form(f, "M")["target"], "none")
        self.assertEqual(core.skill_from_form(dict(f, how1="sub", what1="enemy.arousal"), "M")["target"], "enemy")

    def test_status_names_checked_where_they_can_be(self):
        # the desktop app checks the mod's own keys; the in-game check knows the game's statuses too
        core = self.core()
        out = tempfile.mkdtemp()
        folder = os.path.join(out, "Calm")
        os.makedirs(folder)
        m = core.Mod(folder)
        m.skills().append({"key": "calm_word", "menu": "willpower", "cost": 0, "cost_type": "willpower",
                           "target": "none", "not_while": "calm_gone", "does": [{"give_status": "stun"}]})
        errors = m.check()
        self.assertEqual(len(errors), 1, errors)
        self.assertIn("calm_gone", errors[0])
        m.save()
        k = load_kit(active={"Calm": {"name": "Calm"}})
        root = k["store"].mod_support.active["Calm"]
        shutil.copytree(folder, root)
        k["store"].stun_status = _GameStatus("stun", "stun", {}, 1)
        k["scmk_maker_check_all"]()
        errors = dict(k["SCMK_MAKER"]["check"])["Calm"]
        self.assertEqual(len(errors), 1, errors)                     # "stun" is the game's: fine
        self.assertIn("calm_gone", errors[0])
        shutil.rmtree(out, ignore_errors=True)

    def test_picture_picker_never_takes_the_games_files(self):
        core = self.core()
        out = tempfile.mkdtemp()
        game = os.path.join(out, "Game")
        for d in ("game/images/interface", "renpy", "mods/Other/assets/Other"):
            os.makedirs(os.path.join(game, *d.split("/")))
        _write(os.path.join(game, "game", "images", "interface", "icon.png"), b"THE GAME'S ART")
        _write(os.path.join(game, "mods", "Other", "assets", "Other", "theirs.png"), b"a modder's")
        mine = os.path.join(out, "drawn")
        os.makedirs(mine)
        _write(os.path.join(mine, "calm.png"), b"mine")
        folder = os.path.join(out, "Soothing")
        os.makedirs(folder)
        m = core.Mod(folder)
        with self.assertRaises(ValueError) as e:
            core.take_picture(m, os.path.join(game, "game", "images", "interface", "icon.png"))
        self.assertIn("game", str(e.exception))
        self.assertEqual(core.take_picture(m, os.path.join(mine, "calm.png")), "calm.png")
        self.assertEqual(_read(os.path.join(folder, "assets", "Soothing", "calm.png"), "utf-8"), "mine")
        self.assertEqual(core.take_picture(m, os.path.join(mine, "calm.png")), "calm.png")     # the same file: no copy
        _write(os.path.join(mine, "calm.png"), b"mine, redrawn")
        self.assertEqual(core.take_picture(m, os.path.join(mine, "calm.png")), "calm_2.png")
        self.assertEqual(core.take_picture(m, os.path.join(folder, "assets", "Soothing", "calm.png")), "calm.png")
        with self.assertRaises(ValueError):           # another mod's pictures, in the game: maybe made from its art
            core.take_picture(m, os.path.join(game, "mods", "Other", "assets", "Other", "theirs.png"))
        inside = core.Mod(os.path.join(game, "mods", "Other"))             # a mod made in the game's mods folder
        self.assertEqual(core.take_picture(inside, os.path.join(game, "mods", "Other", "assets", "Other", "theirs.png")),
                         "theirs.png")                                      # its own picture: fine
        made = sorted(os.listdir(os.path.join(folder, "assets", "Soothing")))
        self.assertEqual(made, ["calm.png", "calm_2.png"])
        shutil.rmtree(out, ignore_errors=True)


class DesktopApp(unittest.TestCase):
    """The Mod Maker app's logic (its window is checked by hand)."""

    def test_make_edit_check_zip_install(self):
        sys.path.insert(0, os.path.join(TOOLS, "SCModStudio", "sidecar"))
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


class PictureEdits(unittest.TestCase):
    def test_edits_are_made_in_memory(self):
        files = {"images/map/bg.png": b"x", "assets/A/stars.png": b"y"}
        k = load_kit(files=files)
        a = k["scmk"].register("A")
        state = {"on": True}
        self.assertTrue(a.edit_picture("images/map/bg.png", when=lambda: state["on"], tint="#80a0ff",
                                       brightness=0.1, flip="horizontal", layer="assets/A/stars.png"))
        IM = k["renpy"].display.im
        steps = IM.Image("images/map/bg.png").load().steps
        self.assertEqual(steps[0], ("file", "images/map/bg.png"))          # the game's own picture, loaded as usual
        self.assertEqual([s[0] for s in steps[1:]], ["color", "flip", "layer"])
        self.assertEqual(steps[-1][1], [("file", "assets/A/stars.png")])
        state["on"] = False
        self.assertEqual(IM.Image("images/map/bg.png").load().steps, [("file", "images/map/bg.png")])
        self.assertEqual(IM.Image("images/other.png").load().steps, [("file", "images/other.png")])
        # the Mod Maker's preview starts from the game's picture without edits
        self.assertEqual(k["SCMKRawPicture"]("images/map/bg.png").load().steps, [("file", "images/map/bg.png")])

    def test_mistakes_and_clashes(self):
        k = load_kit(files={"images/map/bg.png": b"x"})
        a, b = k["scmk"].register("A"), k["scmk"].register("B")
        self.assertFalse(a.edit_picture("images/map/bg.png", flip="sideways"))
        self.assertFalse(a.edit_picture("images/nope.png", tint="#fff"))
        self.assertTrue(a.edit_picture("images/map/bg.png", crop=[0, 0, 960, 540]))
        self.assertFalse(b.edit_picture("images/map/bg.png", tint="#fff"))   # the first mod keeps it
        check = k["scmk_check_picture_edits"]
        self.assertEqual(check({"brightness": 0.2, "saturation": 1.5, "tint": "#abc"}), [])
        self.assertEqual(len(check({"brightness": 5, "crop": [1, 2, 3], "glow": 1})), 3)

    def test_link_and_edit_from_scmk_json(self):
        files = {"images/map/bg.png": b"x", "images/map/logo.png": b"z", "assets/Data/my_bg.png": b"mine",
                 "assets/Data/stars.png": b"y"}
        k = load_kit(files=files)
        k["renpy"].list_files = lambda: list(files)
        data = {"settings": [{"toggle": "d_on", "label": "On"}],
                "pictures": {"switch": "d_on", "link": {"images/map/logo.png": "my_bg.png"},
                             "edit": {"images/map/bg.png": {"tint": "#80a0ff", "layer": "stars.png"}}}}
        self.assertEqual(k["scmk_json_check"](json.dumps(data))[1], [])
        bad = dict(data, pictures={"edit": {"images/map/bg.png": {"flip": "up"}}, "linky": 1})
        self.assertEqual(len(k["scmk_json_check"](json.dumps(bad))[1]), 2)
        tmp = tempfile.mkdtemp()
        os.makedirs(os.path.join(tmp, "Data"))
        _write(os.path.join(tmp, "Data", "scmk.json"), json.dumps(data).encode("utf-8"))
        m = k["_scmk_data_load"]("Data", {"path": os.path.join(tmp, "Data"), "version": "1.0", "name": "Data"})
        self.assertTrue(m.enabled, m.warnings)
        self.assertEqual(k["config"].file_open_callback("images/map/logo.png").read(), b"mine")
        steps = k["renpy"].display.im.Image("images/map/bg.png").load().steps
        self.assertEqual(steps[-1], ("layer", [("file", "assets/Data/stars.png")]))
        self.assertEqual(m.warnings, [])


class Reference(unittest.TestCase):
    def test_every_doc_link_works(self):
        bad = []
        for root, dirs, files in os.walk(REPO):
            # the repo's own docs: not .git, nor the git-ignored folders packages and builds go in (SC Mod Studio's)
            dirs[:] = [d for d in dirs if d not in (".git", "node_modules", "target", "dist", "build")]
            for f in files:
                if f.endswith(".md"):
                    p = os.path.join(root, f)
                    for m in re.finditer(r"\]\(([^)#]+?)(#[^)]*)?\)", _read(p, "utf-8")):
                        link = m.group(1)
                        if not link.startswith("http") and not os.path.exists(os.path.normpath(os.path.join(root, link))):
                            bad.append("{}: {}".format(os.path.relpath(p, REPO), link))
        self.assertEqual(bad, [])

    def test_docs_name_the_studio(self):
        # 0.9.13: SC Mod Studio replaces the desktop Mod Maker; no doc or readme sends anyone to tools/SCModMaker (the
        # changelog's history aside), and the app's page is MOD_STUDIO.md
        bad = []
        for root, dirs, files in os.walk(REPO):
            dirs[:] = [d for d in dirs if d not in (".git", "node_modules", "target", "dist", "build")]
            for f in files:
                if f.endswith((".md", ".txt")) and f != "CHANGELOG.md":
                    p = os.path.join(root, f)
                    if "SCModMaker" in _read(p, "utf-8"):
                        bad.append(os.path.relpath(p, REPO))
        self.assertEqual(bad, [])
        self.assertTrue(os.path.isfile(os.path.join(REPO, "docs", "nocode", "MOD_STUDIO.md")))
        self.assertFalse(os.path.exists(os.path.join(REPO, "docs", "nocode", "MOD_MAKER.md")))
        self.assertFalse(os.path.exists(os.path.join(REPO, "tools", "SCModMaker")))

    def test_the_studio_s_mods_live_outside_the_game(self):
        # SC Mod Studio never writes in a game folder (only Try it copies a mod in): no doc tells to make or keep a
        # Studio mod in the game's mods folder, and its page says where a mod goes
        for t in ("04_RULES_AND_NUMBERS.md", "07_SKILL_WITHOUT_CODE.md"):
            text = _read(os.path.join(REPO, "docs", "tutorials", t), "utf-8")
            self.assertNotIn("the game's `mods` folder is easiest", text, t)
            self.assertNotIn("If you made the mod in the game's `mods` folder", text, t)
        page = _read(os.path.join(REPO, "docs", "nocode", "MOD_STUDIO.md"), "utf-8")
        self.assertIn("never writes in the game's folder", page)

    def test_docs_say_what_the_studio_does(self):
        # review of 0.9.21 part B: the mod's fields are in the panel on the right (Inspector), not the Mod section; a
        # Notepad edit of mod.json survives only if the Studio doesn't save its own copy over it; a pin fades the
        # bending out (the edge itself never moves); New rig's folder is a full path (a short one lands elsewhere)
        studio = _read(os.path.join(REPO, "docs", "nocode", "MOD_STUDIO.md"), "utf-8")
        self.assertNotIn("are the Mod section's fields", studio)
        self.assertNotIn("With a mod open: its name, version", studio)
        self.assertIn("**The mod**", studio)
        i = studio.index("in Notepad, by its id")
        self.assertIn("closed in the Studio", studio[i - 300:i + 300])
        t8 = _read(os.path.join(REPO, "docs", "tutorials", "08_FIRST_RIG.md"), "utf-8")
        self.assertNotIn("never move, so the feet stay", t8)
        self.assertIn("fades", t8[t8.index("Pinned bottom (px)"):][:500])
        self.assertNotIn("for example `Documents\\MyMods\\FirstRig`", t8)
        self.assertIn("full path", t8[:t8.index("## 3.")])

    def test_reference_contents_once(self):
        # 0.9.21: a part the reference has in several files (Motion: scmk_66, 67 and 68) is listed once in its contents
        text = _read(os.path.join(REPO, "docs", "reference", "API_REFERENCE.md"), "utf-8")
        start = text.index("## Contents")
        contents = text[start:text.index("\n## ", start + 1)]
        names = re.findall(r"(?m)^- \[([^\]]+)\]\(#", contents)
        self.assertTrue(names)
        self.assertEqual(len(names), len(set(names)), [n for n in names if names.count(n) > 1])
        self.assertEqual(len(re.findall(r"(?m)^## Motion$", text)), 1)

    def test_glossary_has_rigs(self):
        # 0.9.21: the words of tutorial 8 and the Rigs section, and mod.json as SCModStore and the kit read it
        text = _read(os.path.join(REPO, "docs", "GLOSSARY.md"), "utf-8")
        for word in ("**Rig**", "**Bone**", "**Weights**"):
            self.assertIn(word, text)
        self.assertIn("needs", text[text.index("**mod.json**"):text.index("**scmk.json**")])

    def test_tutorials_show_the_studio(self):
        # 0.9.21: tutorials 4 and 7's pictures are retaken in SC Mod Studio: the notes promising it are gone
        for t in ("04_RULES_AND_NUMBERS.md", "07_SKILL_WITHOUT_CODE.md"):
            text = _read(os.path.join(REPO, "docs", "tutorials", t), "utf-8")
            self.assertNotIn("still show the desktop Mod Maker", text, t)
            self.assertNotIn("redone with the docs in kit 0.9.21", text, t)

    def test_studio_guide_shows_the_studio(self):
        # 0.9.21: SC Mod Studio's guide is the Studio's (its title), with pictures of its window, a Rigs part and what
        # Save writes in mod.json; the anchors other pages link to stay
        page = _read(os.path.join(REPO, "docs", "nocode", "MOD_STUDIO.md"), "utf-8")
        self.assertTrue(page.startswith("# SC Mod Studio\n") or page.startswith("# SC Mod Studio\r\n"))
        self.assertIn("](../img/studio/", page)
        self.assertRegex(page, r"(?m)^## Rigs$")
        self.assertRegex(page, r"(?m)^#+ mod\.json$")
        for anchor in ("### Translate", "### Convert a mod"):
            self.assertIn(anchor, page)
        self.assertNotIn("with the Mod Maker or in the game", page)

    def test_up_to_date_and_complete(self):
        import scmk_docs
        text, missing = scmk_docs.build()
        self.assertEqual(missing, [])
        self.assertEqual(_read(scmk_docs.OUT, "utf-8"), text, "run python -I tools/scmk_docs.py")

    def test_rig_format_names_every_key(self):
        # 0.9.22: RIG_FORMAT.md describes every rig file and names every key the kit reads, taken from the kit's own
        # tables and readers: a key added later without its line here fails this test
        page = _read(os.path.join(REPO, "docs", "code", "RIG_FORMAT.md"), "utf-8")
        for heading in ("## skeleton.json", "## skin.json", "### Springs", "## scene.json", "## The Studio's files"):
            self.assertRegex(page, r"(?m)^" + re.escape(heading) + r"$")
        k = load_kit()
        keys = set(k["_SCMK_RS_FOR"]) | set(k["_SCMK_RS_DRAWS"])
        for names in k["_SCMK_RS_KEYS"].values():
            keys.update(names)
        code = os.path.join(REPO, "SCModKit")
        scene = _read(os.path.join(code, "scmk_68_rigscene.rpy"), "utf-8")
        keys.update(re.findall(r'data\.get\("([a-z_]+)"', scene))
        keys.update(re.findall(r'data\["([a-z_]+)"\]', scene))
        keys.update(re.findall(r'skin\.get\("([a-z_]+)"', _read(os.path.join(code, "scmk_67_rig.rpy"), "utf-8")))
        keys.update("bones name parent x y rotation animations translate rotate time value curve".split())
        keys.update("follow k c scale lag".split())
        keys.update("when shows in when_fn anim pace strokes mix deep".split())
        keys.update("file frames count at crop".split())
        self.assertGreater(len(keys), 50)
        missing = sorted(key for key in keys if '`"{}"`'.format(key) not in page)
        self.assertEqual(missing, [])
        self.assertIn("24", page)
        self.assertIn('"format": 1', page)

    def test_no_docs_promise_left(self):
        # 0.9.22: the docs promised tutorials 9 and 10 "with the next update": they're here, so no page promises them
        # any more, the pages that name them link them, and the glossary has their words
        promises = ("come with the next update", "comes with the next update", "comes with the kit's docs update")
        bad = []
        files = [os.path.join(REPO, "README.md")]
        for root, dirs, names in os.walk(os.path.join(REPO, "docs")):
            files += [os.path.join(root, n) for n in names if n.endswith(".md")]
        for p in files:
            text = _read(p, "utf-8")
            bad += ["{}: {}".format(os.path.relpath(p, REPO), w) for w in promises if w in text]
        self.assertEqual(bad, [])
        for page in (("docs", "code", "RIG_FORMAT.md"), ("docs", "tutorials", "08_FIRST_RIG.md"),
                     ("docs", "nocode", "MOD_STUDIO.md")):
            text = _read(os.path.join(REPO, *page), "utf-8")
            for t in ("09_NEW_SCENE.md", "10_RIG_A_GAME_SCENE.md"):
                self.assertIn(t + ")", text, page[-1])
        self.assertIn("(10_RIG_A_GAME_SCENE.md)", _read(os.path.join(REPO, "docs", "tutorials", "09_NEW_SCENE.md"), "utf-8"))
        self.assertIn("/09_NEW_SCENE.md)", _read(os.path.join(REPO, "docs", "nocode", "NUMBERS_AND_RULES.md"), "utf-8"))
        api = _read(os.path.join(REPO, "docs", "code", "API.md"), "utf-8")
        self.assertIn("10_RIG_A_GAME_SCENE.md)", api)
        glossary = _read(os.path.join(REPO, "docs", "GLOSSARY.md"), "utf-8")
        for word in ("**New scene**", "**Rig scene**", "**scene.json**"):
            self.assertIn(word, glossary)

    def test_docs_after_the_0922_review(self):
        # review of 0.9.22: tutorial 9 opens the mod again after each Notepad edit (the Studio saves its own copy at
        # Try it) and lets the Studio raise the kit (no hand edit of mod.json that Try it would undo); a Studio rig's
        # first animation is a still one, so a scene names its own; a scene in scmk.json needs mod.json's SCModKit too
        t9 = _read(os.path.join(REPO, "docs", "tutorials", "09_NEW_SCENE.md"), "utf-8")
        self.assertNotIn('change `"SCModKit": ">=0.3"`', t9)
        motion = t9[t9.index("## 5. Give it motion"):t9.index("## 6.")]
        self.assertIn("**Recent**", motion[motion.index("The whole `scmk.json` now"):])
        self.assertIn("`still`", t9[t9.index("## Next"):])
        fmt = _read(os.path.join(REPO, "docs", "code", "RIG_FORMAT.md"), "utf-8")
        row = [line for line in fmt.splitlines() if line.startswith('| `"anim"` |')][0]
        self.assertIn("`still`", row)
        rules = _read(os.path.join(REPO, "docs", "nocode", "NUMBERS_AND_RULES.md"), "utf-8")
        self.assertIn('"SCModKit": ">=0.9.21"', rules)

    def test_docs_minors_0923(self):
        # 0.9.23: the deferred docs minors a reader meets
        t9 = _read(os.path.join(REPO, "docs", "tutorials", "09_NEW_SCENE.md"), "utf-8")
        self.assertIn("(../nocode/NUMBERS_AND_RULES.md#numbers)", t9)                 # the game index's section
        fmt = _read(os.path.join(REPO, "docs", "code", "RIG_FORMAT.md"), "utf-8")
        for key in ('`"skeleton"`', '`"spine"`', '`"width"`', '`"height"`'):
            self.assertIn(key, fmt[fmt.index("## skeleton.json"):fmt.index("## skin.json")])
        t8 = _read(os.path.join(REPO, "docs", "tutorials", "08_FIRST_RIG.md"), "utf-8")
        self.assertIn("root already has one", t8)
        self.assertNotIn("kit's Performance page", t8)
        self.assertNotIn("and the motion (`motion.json`)", t8)
        t10 = _read(os.path.join(REPO, "docs", "tutorials", "10_RIG_A_GAME_SCENE.md"), "utf-8")
        self.assertNotIn("without this line the scene would start from that one", t10)
        readme = _read(os.path.join(REPO, "README.md"), "utf-8")
        # 1.0.6: tutorial 11 and its video
        self.assertIn("videos for tutorials 7 to 11 (in the release posts)", readme)
        self.assertIn("[Tutorials](docs/tutorials/README.md): eleven,", readme)
        # 0.9.23's review: the default animation as the kit now picks it (the first; without a clock, the first with
        # a length), in RIG_FORMAT and the api note the reference is made from
        row = [line for line in fmt.splitlines() if line.startswith('| `"anim"` | the skeleton')][0]
        self.assertNotIn("is refused", row)
        self.assertIn("without a clock", row)
        api = [line for line in _read(os.path.join(REPO, "SCModKit", "scmk_68_rigscene.rpy"), "utf-8").splitlines()
               if line.startswith("## A scene on a rig")][0]
        self.assertIn("without a clock, its first with a length", api)

    def test_docs_minors_1016(self):
        # 1.0.16: the deferred docs minors a reader meets (M18)
        rs = _read(os.path.join(REPO, "SCModKit", "scmk_68_rigscene.rpy"), "utf-8")
        self.assertIn("## api: RigScene.subrigs", rs)
        self.assertIn("## api: RigScene.subpose_now", rs)
        self.assertIn("1/n for an entry with `\"strokes\": n`", rs)
        self.assertIn("or in the frame before this one", rs)
        api = _read(os.path.join(REPO, "docs", "code", "API.md"), "utf-8")
        self.assertIn("If you change the spec between a save and its load", api)
        self.assertIn("SCENE.subpose_now(name)", api)
        t8 = _read(os.path.join(REPO, "docs", "tutorials", "08_FIRST_RIG.md"), "utf-8")
        self.assertNotIn("one wave a second", t8)
        self.assertIn("**Clock** (0.8 s a stroke", t8)
        ms = _read(os.path.join(REPO, "docs", "nocode", "MOD_STUDIO.md"), "utf-8")
        self.assertNotIn("letters only", ms)
        self.assertIn("WebView2 Runtime", ms)
        self.assertNotIn("(an empty folder of yours)", ms)
        self.assertIn("The Studio's own `studio.json`, `motion.json` and `masks.json` stay", ms)
        studio = _read(os.path.join(REPO, "tools", "SCModStudio", "README.md"), "utf-8")
        self.assertNotIn("Next: the packaged Studio", studio)
        self.assertNotIn("shared with the Mod Maker", studio)
        self.assertIn("-File tools/SCModStudio/package.ps1", studio)
        self.assertIn("Smart App Control", _read(os.path.join(REPO, "tools", "SCModStudio", "package.ps1"), "utf-8"))
        trouble = _read(os.path.join(REPO, "docs", "TROUBLESHOOTING.md"), "utf-8")
        self.assertNotIn("a set only writes keys a page of a mod that's", trouble)
        self.assertIn("checks them at the\nnext start", trouble)
        self.assertIn("drops what it returns", _read(os.path.join(REPO, "docs", "code", "CONVERT.md"), "utf-8"))
        t11 = _read(os.path.join(REPO, "docs", "tutorials", "11_MOVE_ONTO_THE_KIT.md"), "utf-8")
        self.assertNotIn("Each is optional: the copy runs without them.", t11)
        self.assertIn("shows each change as if every one were ticked", t11)

    def test_docs_final_review_1017(self):
        # final review of 1.0, tools Minor 1 and 4 (re-graded): Try it replaces an earlier converted copy in the game,
        # so the confirm and tutorial 11 say where to make edits; Smart App Control's reinstall claim is softened
        app = _read(os.path.join(REPO, "tools", "SCModStudio", "ui", "src", "App.svelte"), "utf-8")
        self.assertIn("An earlier converted copy there is replaced", app)
        t11 = _read(os.path.join(REPO, "docs", "tutorials", "11_MOVE_ONTO_THE_KIT.md"), "utf-8")
        self.assertIn("in the copy you made, not the one in the game's mods folder", " ".join(t11.split()))
        pkg = _read(os.path.join(REPO, "tools", "SCModStudio", "package.ps1"), "utf-8")
        self.assertNotIn("can't turn it back on later without a\nreinstall", pkg.replace("\r\n", "\n"))
        self.assertIn("may need a reinstall", pkg)
        sets = _read(os.path.join(REPO, "docs", "code", "MOD_SETS.md"), "utf-8")
        self.assertNotIn("init 1001", sets)

    def test_players_are_told_about_animation_quality(self):
        # 0.9.23's review: 0.9's main option for players (Animation quality, Auto, Measure again) is in the players'
        # page and in each README in its own language, with the kit window's own words
        players = _read(os.path.join(REPO, "docs", "PLAYERS.md"), "utf-8")
        for words in ("**Animation quality**", "Auto", "Measure again"):
            self.assertIn(words, players)
        texts = _read(os.path.join(REPO, "SCModKit", "scmk_06_texts_game.rpy"), "utf-8")
        langs = ("", ".ru", ".de", ".fr", ".es", ".zh-Hans")          # the texts file's order: en, ru, de, fr, es, zh
        for key in ("g_quality", "g_q_measure"):
            found = re.findall(r'"{}": "([^"]+)"'.format(key), texts)
            self.assertEqual(len(found), 6, key)
            for lang, word in zip(langs, found):
                readme = _read(os.path.join(REPO, "SCModKit", "README{}.txt".format(lang)), "utf-8")
                self.assertIn(word, readme, (lang, key))

    def test_api_names_every_motion_call(self):
        # 0.9.22: every call of the motion, rig, rig scene and new scene parts of the kit (their "## api:" lines) is
        # named in API.md's "New scenes" or "Motion", so none is only in the generated reference
        api = _read(os.path.join(REPO, "docs", "code", "API.md"), "utf-8")
        start = api.index("\n## New scenes\n")
        part = api[start:api.index("\n## ", api.index("\n## Motion\n") + 1)]
        missing = []
        code = os.path.join(REPO, "SCModKit")
        for f in sorted(os.listdir(code)):
            if f.endswith(".rpy") and f[:7] in ("scmk_65", "scmk_66", "scmk_67", "scmk_68", "scmk_69"):
                for line in _read(os.path.join(code, f), "utf-8").splitlines():
                    m = re.match(r"## api: ([\w.]+)\(", line)
                    if m:
                        name = m.group(1).split(".")[-1]
                        if name + "(" not in part:
                            missing.append("{} ({})".format(name, f))
        self.assertEqual(missing, [])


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

    def test_swap_remembers_only_files_served_as_ours(self):
        # minor M10: reads of the game's own file aren't kept (with prefix swaps the record would grow)
        k = load_kit(files={"assets/A/a.png": b"MINE"})
        k["renpy"].flush_cache_file = lambda p: None
        a = k["scmk"].register("A")
        state = {"on": False}
        a.swap_file("images/x_", "assets/A/a.png", when=lambda: state["on"], prefix=True)
        for i in range(50):
            k["config"].file_open_callback("images/x_{}.png".format(i))
        self.assertEqual(k["SCMK_SWAP_STATE"]["served"], {})
        state["on"] = True
        k["config"].file_open_callback("images/x_1.png")
        self.assertEqual(list(k["SCMK_SWAP_STATE"]["served"]), ["images/x_1.png"])

    def test_swap_flushed_when_it_flips_between_checks(self):
        # 1.1.5 (a swap that follows a mod's state): the swap went on and off again between two of the kit's checks while
        # the picture was read in the "on" state: the picture read must still be flushed
        files = {"assets/A/a.png": b"MINE"}
        k = load_kit(files=files)
        flushed = []
        k["renpy"].flush_cache_file = flushed.append
        a = k["scmk"].register("A")
        state = {"on": False}
        a.swap_file("images/a.png", "assets/A/a.png", when=lambda: state["on"])
        watch = k["_scmk_swap_watch"]
        watch()                                                   # seen off
        state["on"] = True
        self.assertEqual(k["config"].file_open_callback("images/a.png").read(), b"MINE")    # read while on
        state["on"] = False                                       # off again before the next check
        watch()
        self.assertEqual(flushed, ["images/a.png"])
        watch()                                                   # once only
        self.assertEqual(flushed, ["images/a.png"])
        self.assertIsNone(k["config"].file_open_callback("images/a.png"))   # the game's file read: off
        watch()
        self.assertEqual(flushed, ["images/a.png"])
        self.assertIn([watch, True], [list(e) for e in k["SCMK_ON_INTERACT"]])   # also when an interaction restarts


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


    # rigs stage 2: a rig's fill pictures (made from the game's art) go only packed; Export the hole's working files
    # (_hole, _start) go nowhere
    # (only the fills a cut names: old.png is left over from a fill no cut names any more)
    RIG = {"rigs/hero/skin.json": json.dumps({"cuts": {"picture": "p.png", "bones": {
               "bone3": {"fill": "fill/bone3.png", "at": [1, 2]}}}}).encode(),
           "rigs/hero/skeleton.json": b"{}", "rigs/hero/fill/bone3.png": b"fill", "rigs/hero/fill/old.png": b"left over",
           "rigs/hero/fill/bone3_hole.png": b"hole", "rigs/hero/fill/bone3_start.png": b"start",
           "img/a.png": b"pic", "notes/fill/x.png": b"not a rig's"}

    def test_pack_takes_fills(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, True)
        src, dst = os.path.join(tmp, "in.zip"), os.path.join(tmp, "out.zip")
        with zipfile.ZipFile(src, "w") as z:
            for n, b in self.RIG.items():
                z.writestr("MyMod/" + n, b)
        scmk_pack.main(["pack", src, dst, "--rpa", "MyMod_img.rpa", "--dir", "img"])
        with zipfile.ZipFile(dst) as z:
            names = sorted(z.namelist())
            z.extract("MyMod/MyMod_img.rpa", tmp)
        self.assertEqual([n for n in names if "/fill/" in n and not n.startswith("MyMod/notes/")], [])
        self.assertIn("MyMod/notes/fill/x.png", names)
        packed = scmk_pack.read_rpa(os.path.join(tmp, "MyMod", "MyMod_img.rpa"))
        self.assertEqual(sorted(packed), ["img/a.png", "rigs/hero/fill/bone3.png"])

    def test_tree_takes_fills(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, True)
        mod = os.path.join(tmp, "MyMod")
        for n, b in self.RIG.items():
            os.makedirs(os.path.dirname(os.path.join(mod, *n.split("/"))), exist_ok=True)
            _write(os.path.join(mod, *n.split("/")), b)
        out = os.path.join(tmp, "t.rpa")
        scmk_pack.main(["tree", mod, out, "--dir", "img"])
        self.assertEqual(sorted(scmk_pack.read_rpa(out)), ["img/a.png", "rigs/hero/fill/bone3.png"])

    # (1.4.5) fills by picture: fill/<picture>/<bone>.png, named in "fills"; their working files go nowhere
    RIG2 = {"rigs/hero/skin.json": json.dumps({"cuts": {"bones": {"bone3": {}}, "fills": {
                "images/scenes/x/legs_1.png": {"bone3": {"fill": "fill/legs_1/bone3.png", "at": [1, 2]}}}}}).encode(),
            "rigs/hero/skeleton.json": b"{}", "rigs/hero/fill/legs_1/bone3.png": b"fill",
            "rigs/hero/fill/legs_1/bone3_hole.png": b"hole", "rigs/hero/fill/body/old.png": b"left over",
            "img/a.png": b"pic"}

    def test_pack_takes_fills_by_picture(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, True)
        src, dst = os.path.join(tmp, "in.zip"), os.path.join(tmp, "out.zip")
        with zipfile.ZipFile(src, "w") as z:
            for n, b in self.RIG2.items():
                z.writestr("MyMod/" + n, b)
        scmk_pack.main(["pack", src, dst, "--rpa", "MyMod_img.rpa", "--dir", "img"])
        with zipfile.ZipFile(dst) as z:
            names = sorted(z.namelist())
            z.extract("MyMod/MyMod_img.rpa", tmp)
        self.assertEqual([n for n in names if "/fill/" in n], [])
        packed = scmk_pack.read_rpa(os.path.join(tmp, "MyMod", "MyMod_img.rpa"))
        self.assertEqual(sorted(packed), ["img/a.png", "rigs/hero/fill/legs_1/bone3.png"])

    # (1.4.5 part 2) a rig's pieces: their art goes only packed (art no piece names, and any PSD, nowhere); shapes
    # ship with the rig, as paintings do
    RIG3 = {"rigs/hero/skin.json": json.dumps({"cuts": {"pieces": [
                {"name": "arm", "bone": "bone3", "art": {"images/x/body.png": {"file": "art/body/arm.png", "at": [1, 2]}}},
                {"name": "torso", "shape": "piece/torso.png",
                 "art": {"images/x/legs.png": {"file": "work/torso.psd", "at": [0, 0]}}}]}}).encode(),
            "rigs/hero/skeleton.json": b"{}", "rigs/hero/art/body/arm.png": b"art", "rigs/hero/art/body/old.png": b"old",
            "rigs/hero/piece/torso.png": b"mask", "rigs/hero/work/torso.psd": b"8BPS", "rigs/hero/arm.psd": b"8BPS",
            "img/a.png": b"pic"}

    def test_pack_walks_piece_art(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, True)
        src, dst = os.path.join(tmp, "in.zip"), os.path.join(tmp, "out.zip")
        with zipfile.ZipFile(src, "w") as z:
            for n, b in self.RIG3.items():
                z.writestr("MyMod/" + n, b)
        scmk_pack.main(["pack", src, dst, "--rpa", "MyMod_img.rpa", "--dir", "img"])
        with zipfile.ZipFile(dst) as z:
            names = sorted(z.namelist())
            z.extract("MyMod/MyMod_img.rpa", tmp)
        self.assertEqual([n for n in names if "/art/" in n or n.lower().endswith(".psd")], [])
        self.assertIn("MyMod/rigs/hero/piece/torso.png", names)
        packed = scmk_pack.read_rpa(os.path.join(tmp, "MyMod", "MyMod_img.rpa"))
        self.assertEqual(sorted(packed), ["img/a.png", "rigs/hero/art/body/arm.png"])
        mod = os.path.join(tmp, "MyMod2")
        for n, b in self.RIG3.items():
            os.makedirs(os.path.dirname(os.path.join(mod, *n.split("/"))), exist_ok=True)
            _write(os.path.join(mod, *n.split("/")), b)
        out = os.path.join(tmp, "t.rpa")
        scmk_pack.main(["tree", mod, out, "--dir", "img"])
        self.assertEqual(sorted(scmk_pack.read_rpa(out)), ["img/a.png", "rigs/hero/art/body/arm.png"])


class UpdateCheck(unittest.TestCase):
    def test_inheritance(self):
        syms = {"function": {"StatusInterface.apply_status"}, "bases": {"Hero": ["EAPInterface", "StatusInterface"]}}
        self.assertTrue(scmk_update_check.has_method(syms, "Hero", "apply_status"))
        self.assertFalse(scmk_update_check.has_method(syms, "Hero", "nope"))

    def test_mods_without_code_and_new_calls(self):
        tmp = tempfile.mkdtemp(prefix="scmk_test_")
        self.addCleanup(shutil.rmtree, tmp, True)
        mod = os.path.join(tmp, "MyPack")
        os.makedirs(os.path.join(mod, "assets", "MyPack", "images", "map"))
        _write(os.path.join(mod, "assets", "MyPack", "images", "map", "bg.png"), b"x")
        _write(os.path.join(mod, "scmk.json"), json.dumps({
            "pictures": {"switch": "on", "link": {"images/a.png": "assets/MyPack/a.png"}},
            "numbers": {"switch": "on", "MAX_STAMINA": 300}}).encode())
        _write(os.path.join(mod, "code.rpy"), b'MY.replace_image("image_some_frame", "x.png")\n'
                                              b'MY.attach_screen("map_screen", "my_btn")\n'
                                              b'MY.gallery_redirect("some_entry", "my_label")\n')
        uses, replaces = scmk_update_check.scan_mod(mod)
        self.assertIn("images/a.png", uses["file"])
        self.assertIn("MAX_STAMINA", uses["store"])
        self.assertNotIn("switch", uses["store"])
        self.assertIn("images/map/bg.png", replaces)
        self.assertEqual(uses["image"], {"image_some_frame"})
        self.assertEqual(uses["screen"], {"map_screen"})
        self.assertIn("some_entry", uses["replay"])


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


def with_images(k):
    """Stand-ins for the game's image table and the displayables replace_image builds."""
    r = k["renpy"]
    r.display.image = types.SimpleNamespace(images={})
    r.easy = types.SimpleNamespace(displayable=lambda d: ("D", d))
    k["ConditionSwitch"] = lambda *a: ("CS",) + a
    return r.display.image.images


class Images(unittest.TestCase):
    def test_replace_reapply_clash_and_off(self):
        k = load_kit()
        images = with_images(k)
        a = k["scmk"].register("A")
        b = k["scmk"].register("B")
        images[("pic",)] = "game1"
        self.assertTrue(a.replace_image("pic", make=lambda cur: ("mine", cur)))
        self.assertEqual(images[("pic",)], ("mine", "game1"))
        self.assertFalse(b.replace_image("pic", "theirs.png"))            # first one keeps it
        self.assertTrue(b.warnings)
        images[("pic",)] = "game2"                                         # the game defines it again
        k["_scmk_images_check"]()
        self.assertEqual(images[("pic",)], ("mine", "game2"))
        a.fail("test")                                                     # switched off: the game's is back
        self.assertEqual(images[("pic",)], "game2")

    def test_layers_of_one_mod_stack(self):
        k = load_kit()
        images = with_images(k)
        a = k["scmk"].register("A")
        images[("pic",)] = "game"
        a.replace_image("pic", make=lambda cur: ("loop", cur))
        a.replace_image("pic", make=lambda cur: ("red", cur))          # on top of the first
        self.assertEqual(images[("pic",)], ("red", ("loop", "game")))
        images[("pic",)] = "game2"
        k["_scmk_images_check"]()
        self.assertEqual(images[("pic",)], ("red", ("loop", "game2")))
        self.assertTrue(a.restore_image("pic"))
        self.assertEqual(images[("pic",)], "game2")

    def test_when_keeps_the_games_image(self):
        k = load_kit()
        images = with_images(k)
        a = k["scmk"].register("A")
        images[("pic",)] = "game"
        state = {"on": False}
        a.replace_image("pic", "mine.png", when=lambda: state["on"])
        cs = images[("pic",)]
        self.assertEqual((cs[0], cs[2], cs[3], cs[4]), ("CS", ("D", "mine.png"), "True", "game"))
        cond = getattr(k["store"], cs[1][:-2])
        self.assertFalse(cond())
        state["on"] = True
        self.assertTrue(cond())
        self.assertTrue(a.restore_image("pic"))
        self.assertEqual(images[("pic",)], "game")


class Replays(unittest.TestCase):
    def test_replay_helpers(self):
        k = load_kit()
        g, store = k["scmk"].game, k["store"]
        store.hero = "her"
        self.assertFalse(g.in_replay())
        self.assertIsNone(g.replay_id())
        self.assertIsNone(g.replay_hero)
        store._in_replay = "gallery_replay"
        store.str_gallery_scene = "some_entry"
        self.assertTrue(g.in_replay())
        self.assertEqual(g.replay_id(), "some_entry")
        self.assertEqual(g.replay_hero, "her")
        self.assertIsNone(g.hero)                                          # a replay is not a playthrough

    def test_pauses_in_replays_stay_whole(self):
        k = load_kit()
        got = []
        k["renpy"].pause = lambda *a, **kw: got.append((a, kw))
        k["persistent"].scmk_g_pauses = 50
        k["_scmk_pause_install"]()
        k["renpy"].pause(2.0, hard=True)
        k["store"]._in_replay = "gallery_replay"
        k["renpy"].pause(2.0, hard=True)
        k["store"]._in_replay = None
        k["scmk"].pause(2.0, hard=True)
        self.assertEqual([a[0] for a, kw in got], [1.0, 2.0, 2.0])

    def test_gallery_redirect_and_entry(self):
        k = load_kit()
        store = k["store"]
        store.REPLAY_MENU_DATA = [{"id": "some_entry", "label": "game_label"}]
        k["renpy"].has_label = lambda l: l in ("game_label", "my_label")
        store.Translate = type("Translate", (object,), {})
        a = k["scmk"].register("A")
        b = k["scmk"].register("B")
        self.assertTrue(a.gallery_redirect("some_entry", "my_label"))
        self.assertFalse(b.gallery_redirect("some_entry", "my_label"))     # first keeps it
        self.assertFalse(a.gallery_redirect("nothing", "my_label"))
        self.assertEqual(store.REPLAY_MENU_DATA[0]["label"], "my_label")
        self.assertTrue(a.gallery_redirect("some_entry", None))
        self.assertEqual(store.REPLAY_MENU_DATA[0]["label"], "game_label")
        self.assertTrue(a.gallery_entry({"id": "A_scene", "label": "my_label"},
                                        texts={"en": {"title": "Mine"}, "ru": {"title": "Моя"}}))
        added = store.REPLAY_MENU_DATA[-1]
        self.assertEqual(added["title_key"], "ui.gallery.A_scene_title")
        self.assertEqual(getattr(store.Translate, "ui.gallery.A_scene_title"), "Mine")
        self.assertIs(store.persistent.A_scene, True)
        a.gallery_redirect("some_entry", "my_label")
        a.fail("test")                                                     # switched off: all back
        self.assertEqual([e["id"] for e in store.REPLAY_MENU_DATA], ["some_entry"])
        self.assertEqual(store.REPLAY_MENU_DATA[0]["label"], "game_label")


class NewInThisVersion(unittest.TestCase):
    def test_order_holds_when_hooks_come_later(self):
        k = load_kit()
        a, b = k["scmk"].register("A"), k["scmk"].register("B")

        class T(object):
            def go(self):
                return ""
        a.wrap(T, "go", lambda o, s: "a" + o(s), before=["B"])        # A must run before B
        b.wrap(T, "go", lambda o, s: "b" + o(s))                       # added later: still after A
        self.assertEqual(T().go(), "ab")

    def test_call_original_and_caller(self):
        k = load_kit()
        a, b = k["scmk"].register("A"), k["scmk"].register("B")
        seen = {}

        class T(object):
            def go(self, x):
                return x
        a.wrap(T, "go", lambda o, s, x: o(s, x) + 1)
        b.wrap(T, "go", lambda o, s, x: o(s, x) * 10)

        def b_check(o, s, x):
            seen["caller"] = k["scmk"].caller().f_code.co_name
            return o(s, x)
        b.wrap(T, "go", b_check)
        self.assertEqual(a.call_original(T, "go", T(), 2), 2)          # under A: the game's
        self.assertEqual(b.call_original(T, "go", T(), 2), 3)          # under B's hooks: A's, then the game's

        def game_code():
            return T().go(1)
        game_code()
        self.assertEqual(seen["caller"], "game_code")                  # the kit's own frames are left out

    def test_keys_when(self):
        k = load_kit()
        a = k["scmk"].register("A")
        ran, state = [], {"here": False}
        a.key("place", "K_F8", lambda: ran.append(1), when=lambda: state["here"])
        k["_scmk_keys_apply"]()
        k["renpy"].map_event = lambda ev, name: name == "scmk_A_place"
        keymap = [u for u in k["config"].underlay if type(u).__name__ == "_SCMKKeymap"][0]
        self.assertIsNone(keymap.event(object(), 0, 0, 0))             # not here: the key does what it did
        state["here"] = True
        with self.assertRaises(Exception):
            keymap.event(object(), 0, 0, 0)                            # ran, and the key is eaten
        self.assertEqual(ran, [1])

    def test_switched_off_undoes_everything(self):
        files = {"assets/A/a.png": b"MINE"}
        k = load_kit(files=files)
        a = k["scmk"].register("A")

        class T(object):
            def go(self):
                return "game"
        a.wrap(T, "go", lambda o, s: "mine")
        a.swap_file("images/a.png", "assets/A/a.png")
        a.key("open", "K_F8", lambda: None)
        ticks = []
        a.every_interaction(lambda: ticks.append(1))
        k["_scmk_every_tick"]()
        a.fail("test")
        k["_scmk_every_tick"]()
        self.assertEqual(T().go(), "game")
        self.assertIsNone(k["config"].file_open_callback("images/a.png"))
        self.assertEqual([x.bound for x in k["SCMK_KEYS"] if x.mod is a], [""])
        self.assertEqual(ticks, [1])
        self.assertFalse(k["scmk"].has_mod("A"))
        self.assertIsNone(k["scmk"].mod_version("A"))

    def test_prefix_swap_and_live_switch(self):
        files = {"assets/SCModKit/blank.png": b"BLANK"}
        k = load_kit(files=files)
        flushed = []
        k["renpy"].flush_cache_file = flushed.append
        k["renpy"].list_files = lambda: ["images/interface/chat_0.png", "images/interface/chat_1.png", "images/x.png"]
        a = k["scmk"].register("A")
        state = {"on": False}
        self.assertTrue(a.swap_file("images/interface/chat_", k["scmk"].BLANK, when=lambda: state["on"], prefix=True))
        cb = k["config"].file_open_callback
        k["_scmk_swap_watch"]()
        self.assertIsNone(cb("images/interface/chat_1.png"))
        state["on"] = True
        self.assertEqual(cb("images/interface/chat_1.png").read(), b"BLANK")
        self.assertIsNone(cb("images/x.png"))
        k["_scmk_swap_watch"]()                                        # it changed: those leave picture memory
        self.assertEqual(flushed, ["images/interface/chat_0.png", "images/interface/chat_1.png"])

    def test_blame_through_hooks_and_archives(self):
        k = load_kit(active={"SCModKit": {"name": "SC Mod Kit"}, "Pics": {"name": "Pics"}})
        blame = k["scmk_blame"]
        hooks = "mods/SCModKit/scmk_15_hooks.rpy"
        # the game called a function Pics hooks; Pics called original; the game's code raised: the game's error
        self.assertIsNone(blame([("game/a.rpy", "x"), (hooks, "hooked"), (hooks, "call"), ("mods/Pics/p.rpy", "my_hook"),
                                 (hooks, "original"), (hooks, "call"), ("game/source/core/battle.rpy", "go")]))
        # Pics's own hook raised past the kit
        self.assertEqual(blame([("game/a.rpy", "x"), (hooks, "hooked"), (hooks, "call"), ("mods/Pics/p.rpy", "my_hook")]), "Pics")
        # a script inside Pics's archive
        k["renpy"].loader.archives = [(os.path.join(k["_tmp"], "Pics", "extra.rpa"), {"pics_extra.rpyc": None})]
        self.assertEqual(blame(["game/a.rpy", "pics_extra.rpy"]), "Pics")

    def test_kit_version_needed(self):
        k = load_kit()
        m = k["scmk"].register("Later", kit=">=9.0")
        self.assertFalse(m.enabled)
        self.assertTrue(any("9.0" in w for w in m.warnings))
        self.assertTrue(k["scmk"].register("Now", kit=">=0.3").enabled)

    def test_optional_file_version(self):
        k = load_kit()
        m = k["scmk"].register("A")
        self.assertEqual(m.check_file_version("addon/version.txt", "1.0", optional=True), "missing")
        self.assertEqual(m.warnings, [])


class KitTick(unittest.TestCase):
    def test_one_callback_of_each_kind(self):
        k = load_kit()
        c = k["config"]
        self.assertEqual(c.periodic_callbacks, [k["_scmk_periodic"]])
        self.assertEqual(c.start_interact_callbacks, [k["_scmk_on_interact"]])
        self.assertEqual(c.interact_callbacks, [k["_scmk_on_restart"]])

    def test_pace_done_and_failure(self):
        k = load_kit()
        k["SCMK_TICKS"][:] = []
        k["SCMK_ON_INTERACT"][:] = []
        seen = []
        k["_scmk_tick_add"](lambda: seen.append("fast"), every=0)
        k["_scmk_tick_add"](lambda: seen.append("slow"), every=3600)

        def once():
            seen.append("once")
            return "done"
        k["_scmk_tick_add"](once, every=0)

        def broken():
            seen.append("broken")
            raise ValueError("bad check")
        k["_scmk_tick_add"](broken, every=0)
        k["_scmk_periodic"]()
        k["_scmk_periodic"]()
        self.assertEqual(seen.count("fast"), 2)
        self.assertEqual(seen.count("slow"), 1)            # once an hour
        self.assertEqual(seen.count("once"), 1)            # it said "done": gone
        self.assertEqual(seen.count("broken"), 2)          # a failing check keeps its place
        log = _read(os.path.join(k["_tmp"], "mod_logs", "SCModKit.txt"), "utf-8")
        self.assertEqual(log.count("ERROR in the kit's check broken: bad check"), 1)     # and is logged once

    def test_restarts(self):
        k = load_kit()
        k["SCMK_ON_INTERACT"][:] = []
        seen = []
        k["_scmk_interact_add"](lambda: seen.append("start"))
        k["_scmk_interact_add"](lambda: seen.append("both"), restarts=True)
        k["_scmk_on_interact"]()
        k["_scmk_on_restart"]()
        self.assertEqual(seen, ["start", "both", "both"])


class _FakeEngine(object):
    # stands in for a model: marks each sentence it was given, leaves the stand-ins as they are
    def __init__(self):
        self.seen = []

    def translate(self, sentences):
        self.seen.extend(sentences)
        return ["T<" + s + ">" for s in sentences]


def _wmk(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    _write(path, data)


class Translate(unittest.TestCase):
    def test_kept_as_they_are(self):
        p = scmk_translate.Protect(["Gallery Motion"] + list(scmk_translate.KEEP_NAMES), {}, "ru")
        text = ("GALLERY MOTION needs SC Mod Kit: press F8 or Shift + F12, see mods\\GalleryMotion\\mod.json, "
                "gm_log.txt and mod_logs, version 1.3.1, {n} members, [hero.name], {b}bold{/b}")
        taken, held = p.take(text)
        for word in ("GALLERY MOTION", "SC Mod Kit", "F8", "Shift + F12", "mod.json", "gm_log.txt", "mod_logs",
                     "1.3.1", "{n}", "[hero.name]", "{b}"):
            self.assertNotIn(word, taken)
        self.assertEqual(scmk_translate.Protect.give(taken, held), text)

    def test_game_words(self):
        game = {"Apply and Restart": "Применить и перезапустить", "Heresy": "Ересь", "Mode": "Режим"}
        p = scmk_translate.Protect([], game, "ru")
        out = lambda t: scmk_translate.Protect.give(*p.take(t))
        self.assertEqual(out("Then press Apply and Restart."), "Then press «Применить и перезапустить».")
        self.assertEqual(out("Your Heresy rises."), "Your Ересь rises.")
        self.assertEqual(out("Heresy rises."), "Heresy rises.")          # a sentence's first word: the model's
        self.assertEqual(out("the heresy of it"), "the heresy of it")    # lowercase: not the game's name
        self.assertEqual(out("Press Mode."), "Press Mode.")              # too common to be sure
        self.assertEqual(out("Press Options."), "Press Настройки.")      # the kit's own words are always used

    def test_lines_and_layout(self):
        eng = _FakeEngine()
        p = scmk_translate.Protect([], {}, "ru")
        text = "TITLE LINE\n\n- First point. Second point.\n1. Step one\nMembers {n}   Loop {loop}\nmods\\MyMod\\mod.json"
        out = scmk_translate.translate_text(text, eng, p, "ru")
        lines = out.split("\n")
        self.assertEqual(lines[0], "T<TITLE LINE>")
        self.assertEqual(lines[1], "")
        self.assertEqual(lines[2], "- T<First point.> T<Second point.>")    # sentence by sentence
        self.assertTrue(lines[3].startswith("1. T<"))
        self.assertEqual(lines[4], "T<Members {n}>   T<Loop {loop}>")     # the gap stays
        self.assertEqual(lines[5], "mods\\MyMod\\mod.json")                # only a path: left alone

    def test_lost_placeholders(self):
        class Sloppy(object):
            # loses stand-ins when they come in pairs, like the Chinese model did with "{n}/{max}"
            def translate(self, sentences):
                return [s.replace("ZZQ1/ZZQ2", "<unk>") if "ZZQ1/ZZQ2" in s else "T<" + s + ">" for s in sentences]

        class Hopeless(object):
            def translate(self, sentences):
                return ["<unk>" for s in sentences]
        p = scmk_translate.Protect([], {}, "ru")
        text = "Members {n}/{max}"
        out = scmk_translate.translate_text(text, Sloppy(), p, "ru")
        self.assertIn("{n}", out)                                       # redone between the kept parts
        self.assertIn("{max}", out)
        self.assertNotIn("<unk>", out)
        self.assertEqual(scmk_translate.translate_text(text, Hopeless(), p, "ru"), text)   # else the English stays

    def test_scmk_json_texts(self):
        tmp = tempfile.mkdtemp(prefix="scmk_test_")
        self.addCleanup(shutil.rmtree, tmp, True)
        mod = os.path.join(tmp, "NoCode")
        data = {"game": ">=0.15", "title": "My Tweak",
                "settings": [{"toggle": "nc_on", "label": "Use it", "tip": "Turns it on"},
                             {"choice": "nc_mode", "label": {"en": "Mode", "ru": "Режим (by hand)"},
                              "options": [["a", "Soft"], ["b", "Hard"]]},
                             {"section": "More"}],
                "rules": [{"on": "battle_end", "add": {"energy": 5}, "notify": "A second breath!"}]}
        _wmk(os.path.join(mod, "mod.json"), b'{"name": "No Code"}')
        _wmk(os.path.join(mod, "scmk.json"), json.dumps(data).encode())
        done = scmk_translate.translate_mod(mod, ["ru"], {"ru": _FakeEngine()}, log=lambda s: None)
        out = json.loads(_read(os.path.join(mod, "scmk.json"), "utf-8"))
        s = out["settings"]
        self.assertEqual(out["title"], {"en": "My Tweak", "ru": "T<My Tweak>"})
        self.assertEqual(s[0]["label"], {"en": "Use it", "ru": "T<Use it>"})
        self.assertEqual(s[0]["tip"]["ru"], "T<Turns it on>")
        self.assertEqual(s[1]["label"]["ru"], "Режим (by hand)")              # by hand: kept
        self.assertEqual(s[1]["options"][1][1], {"en": "Hard", "ru": "T<Hard>"})
        self.assertEqual(s[2]["section"]["ru"], "T<More>")
        self.assertEqual(out["rules"][0]["notify"]["ru"], "T<A second breath!>")
        self.assertEqual(out["rules"][0]["add"], {"energy": 5})               # numbers untouched
        self.assertIn("settings.0.label", json.loads(_read(os.path.join(mod, "translation", "scmk_ml.json"), "utf-8"))["ru"])
        self.assertEqual([w for _p, w in done], ["7 text(s)"])
        _data, errors = load_kit()["scmk_json_check"](json.dumps(out))
        self.assertEqual(errors, [])                                         # the kit still takes it

    def test_scmk_json_skill_and_status_texts(self):
        tmp = tempfile.mkdtemp(prefix="scmk_test_")
        self.addCleanup(shutil.rmtree, tmp, True)
        mod = os.path.join(tmp, "Calm")
        data = {"game": ">=0.15",
                "statuses": [{"key": "calm_calm", "icon": "debuff", "turns": 3, "short": "C",
                              "tooltip": "{size=+3}Calm{/size}\n{i}A quiet mind.{/i}",
                              "every_turn": {"add": {"stamina": 5}, "notify": "Calm breath"}}],
                "skills": [{"key": "calm_word", "name": {"en": "Calming Word", "ru": "Слово (by hand)"},
                            "tooltip": "{size=+3}Calming Word{/size}", "menu": "willpower", "cost": 30,
                            "cost_type": "willpower", "target": "enemy", "message": "A calming word.",
                            "does": [{"sub": {"enemy.arousal": 15}, "notify": "Calmer"}]}]}
        _wmk(os.path.join(mod, "mod.json"), b'{"name": "Calm"}')
        _wmk(os.path.join(mod, "scmk.json"), json.dumps(data).encode())
        scmk_translate.translate_mod(mod, ["ru"], {"ru": _FakeEngine()}, log=lambda s: None)
        out = json.loads(_read(os.path.join(mod, "scmk.json"), "utf-8"))
        st, sk = out["statuses"][0], out["skills"][0]
        self.assertEqual(st["tooltip"]["ru"].count("{size=+3}"), 1)            # the tags are kept
        self.assertIn("T<", st["tooltip"]["ru"])
        self.assertEqual(st["every_turn"]["notify"]["ru"], "T<Calm breath>")
        self.assertEqual(sk["name"]["ru"], "Слово (by hand)")                  # by hand: kept
        self.assertEqual(sk["message"], {"en": "A calming word.", "ru": "T<A calming word.>"})
        self.assertEqual(sk["does"][0]["notify"]["ru"], "T<Calmer>")
        self.assertEqual(sk["key"], "calm_word")                                # keys and numbers untouched
        self.assertEqual(sk["does"][0]["sub"], {"enemy.arousal": 15})
        self.assertEqual(load_kit()["scmk_json_check"](json.dumps(out))[1], [])

    def test_records_follow_the_entry(self):
        # what the tool translated is recorded by the skill's key, not its place: after moving skills, a
        # translation again with --force never touches a text written by hand
        tmp = tempfile.mkdtemp(prefix="scmk_test_")
        self.addCleanup(shutil.rmtree, tmp, True)
        mod = os.path.join(tmp, "Calm")
        sk = lambda key, name: {"key": key, "name": name, "menu": "willpower", "cost": 1, "cost_type": "willpower",
                                "target": "none", "does": [{"add": {"stamina": 1}}]}
        _wmk(os.path.join(mod, "mod.json"), b'{"name": "Calm"}')
        _wmk(os.path.join(mod, "scmk.json"), json.dumps({"skills": [sk("calm_a", "Alpha")]}).encode())
        scmk_translate.translate_mod(mod, ["ru"], {"ru": _FakeEngine()}, log=lambda s: None)
        data = json.loads(_read(os.path.join(mod, "scmk.json"), "utf-8"))
        b = sk("calm_b", {"en": "Beta", "ru": "Бета (by hand)"})
        data["skills"] = [b] + data["skills"]                              # a new one first, written by hand
        _wmk(os.path.join(mod, "scmk.json"), json.dumps(data).encode())
        scmk_translate.translate_mod(mod, ["ru"], {"ru": _FakeEngine()}, force=True, log=lambda s: None)
        out = json.loads(_read(os.path.join(mod, "scmk.json"), "utf-8"))["skills"]
        self.assertEqual(out[0]["name"]["ru"], "Бета (by hand)")
        self.assertEqual(out[1]["name"]["ru"], "T<Alpha>")

    def test_chinese_punctuation(self):
        z = scmk_translate.zh_punctuation
        self.assertEqual(z("打开模组菜单, 勾选 ZZQ1. 更改ZZQ2."), "打开模组菜单，勾选 ZZQ1。更改ZZQ2。")
        self.assertEqual(z("版本 ZZQ3 已就绪"), "版本 ZZQ3 已就绪")          # stand-ins (versions, files) keep their dots

    def test_mod_files(self):
        tmp = tempfile.mkdtemp(prefix="scmk_test_")
        self.addCleanup(shutil.rmtree, tmp, True)
        mod = os.path.join(tmp, "MyMod")
        _wmk(os.path.join(mod, "mod.json"), b'{"name": "My Mod", "version": "0.1.0"}')
        _wmk(os.path.join(mod, "README.txt"), b"My Mod 0.1.0\n\nIt does a thing.")
        _wmk(os.path.join(mod, "translation", "en", "mod_MyMod.json"), b'{"a": "One", "b": "Two"}')
        _wmk(os.path.join(mod, "translation", "ru", "mod_MyMod.json"), '{"a": "Один"}'.encode("utf-8"))
        _wmk(os.path.join(mod, "README.fr.txt"), "Écrit à la main".encode("utf-8"))
        engines = {"ru": _FakeEngine(), "fr": _FakeEngine()}
        done = scmk_translate.translate_mod(mod, ["ru", "fr"], engines, log=lambda s: None)
        ru = _read(os.path.join(mod, "README.ru.txt"), "utf-8")
        self.assertTrue(ru.startswith("(ML) "))
        self.assertIn("My Mod 0.1.0", ru)                                      # the mod's name and version kept
        self.assertEqual(_read(os.path.join(mod, "README.fr.txt"), "utf-8"), "Écrit à la main")   # never replaced
        j = json.loads(_read(os.path.join(mod, "translation", "ru", "mod_MyMod.json"), "utf-8"))
        self.assertEqual(j["a"], "Один")                                       # written by hand: kept
        self.assertEqual(j["b"], "T<Two>")
        self.assertEqual(j["_ml"], ["b"])
        self.assertEqual(sorted(w for _p, w in done), ["1 text(s)", "2 text(s)", "README"])   # ru had one by hand, fr none

    def test_the_games_words_from_its_files(self):
        tmp = tempfile.mkdtemp(prefix="scmk_test_")
        self.addCleanup(shutil.rmtree, tmp, True)
        for lang, d in (("en", {"mods_apply": "Apply and Restart", "long": "A whole sentence, too long to be a name."}),
                        ("ru", {"mods_apply": "Применить и перезапустить", "long": "Целое предложение."})):
            _wmk(os.path.join(tmp, "game", "translation", lang, "ui", "settings.json"),
                   json.dumps(d, ensure_ascii=False).encode("utf-8"))
        words = scmk_translate.game_glossary(scmk_translate.game_texts(tmp), "ru")
        self.assertEqual(words, {"Apply and Restart": "Применить и перезапустить"})


class Screens(unittest.TestCase):
    def kit(self):
        k = load_kit()
        shown = {}
        r = k["renpy"]
        r.show_screen = lambda name, *a, **kw: shown.__setitem__(kw.get("_tag", name), (name, a))
        r.hide_screen = lambda tag, *a, **kw: shown.pop(tag, None)
        r.get_screen = lambda tag: tag in shown or tag == "map_screen"
        r.has_screen = lambda name: True
        return k, shown

    def test_window_class(self):
        k, shown = self.kit()
        m = k["scmk"].register("Journal")
        calls = []

        class JournalWindow(k["scmk"].ui.Window):
            title = "Battle Journal"
            def rows(self):
                return [k["scmk"].ui.line("Won 3"), k["scmk"].ui.line("Day 4: won", "good"), "not a row"]
            def buttons(self):
                return [k["scmk"].ui.button("Reset", lambda: calls.append("reset")), k["scmk"].ui.line("no")]
            def on_open(self):
                calls.append("open")
            def on_close(self):
                calls.append("close")
        m.window("journal", JournalWindow)                       # a class: the kit makes the instance
        self.assertTrue(m.open_window("journal"))
        self.assertEqual(shown["scmk_mw_Journal_journal"], ("scmk_mod_window", ("Journal", "journal")))
        self.assertTrue(m.window_open("journal"))
        e = k["_scmk_ui_entry"]("Journal", "journal", "window")
        rows = k["scmk_ui_rows"](e)
        self.assertEqual([(r.shown(), r.style()) for r in rows], [("Won 3", "scmk_line"), ("Day 4: won", "scmk_good")])
        buttons = k["scmk_ui_buttons"](e)
        self.assertEqual([b.shown() for b in buttons], ["Reset"])
        k["scmk_ui_click"](e, buttons[0])
        m.close_window("journal")
        self.assertFalse(m.window_open("journal"))
        self.assertEqual(calls, ["open", "reset", "close"])

    def test_window_without_class_and_its_errors(self):
        k, shown = self.kit()
        m = k["scmk"].register("Quick")
        m.window("info", title=lambda: "Info", rows=lambda: [k["scmk"].ui.pair("Day", 4)])
        e = k["_scmk_ui_entry"]("Quick", "info", "window")
        self.assertEqual(k["_scmk_ui_text"](e.obj.title), "Info")
        self.assertEqual(k["scmk_ui_rows"](e)[0].kind, "pair")

        class Broken(k["scmk"].ui.Window):
            def rows(self):
                raise ValueError("oops")
        m.window("broken", Broken())
        b = k["_scmk_ui_entry"]("Quick", "broken", "window")
        rows = k["scmk_ui_rows"](b)                             # an error: one line saying so, the game goes on
        self.assertEqual((len(rows), rows[0].tone), (1, "bad"))
        self.assertTrue(b.off)
        self.assertTrue(m.warnings)
        self.assertEqual(len(k["scmk_ui_rows"](e)), 1)          # the other window still works
        with self.assertRaises(TypeError):
            m.window("wrong", object())

    def test_hud_and_widget_on_a_game_screen(self):
        k, shown = self.kit()
        m = k["scmk"].register("Hud")
        on = {"v": True}

        class MapHud(k["scmk"].ui.Hud):
            def when(self):
                return on["v"]
            def rows(self):
                return [k["scmk"].ui.line("Hi")]

        class Dot(k["scmk"].ui.Widget):
            screen = "map_screen"
            pos = (10, 20)
            draggable = True
        m.hud("map", MapHud())
        m.widget("dot", Dot())
        k["_scmk_attach_watch"]()
        self.assertEqual(shown["scmk_mh_Hud_map"], ("scmk_mod_hud", ("Hud", "map")))
        self.assertEqual(shown["scmk_mg_Hud_dot"], ("scmk_mod_widget", ("Hud", "dot")))
        self.assertFalse(k["scmk_hud_clickable"](k["_scmk_ui_entry"]("Hud", "map", "hud")))
        on["v"] = False
        k["_scmk_attach_watch"]()
        self.assertNotIn("scmk_mh_Hud_map", shown)              # when() says no: hidden
        dot = k["_scmk_ui_entry"]("Hud", "dot", "widget")
        self.assertEqual(k["scmk_widget_pos"](dot), (10, 20))
        k["_scmk_widget_keep"](dot, 300, 400)                   # dragged: remembered across starts
        self.assertEqual(k["scmk_widget_pos"](dot), (300, 400))
        self.assertEqual(k["renpy"].store.persistent.scmk_widget_pos, {"Hud.dot": [300, 400]})
        m.fail("test")                                          # switched off: everything of it closes
        self.assertEqual([t for t in shown if t.startswith("scmk_m")], [])
        self.assertIsNone(k["_scmk_ui_entry"]("Hud", "dot", "widget"))


class Descriptions(unittest.TestCase):
    def test_pick(self):
        k = load_kit()
        pick = k["scmk_readme_pick"]
        names = ["README.txt", "README.ru.txt", "readme_zh-Hans.md", "CREDITS.txt", "mod.json"]
        self.assertEqual(pick(names, "ru"), "README.ru.txt")
        self.assertEqual(pick(names, "zh-Hans"), "readme_zh-Hans.md")
        self.assertEqual(pick(names, "en"), "README.txt")
        self.assertEqual(pick(names, "fr"), "README.txt")                     # no French: the usual README
        self.assertEqual(pick(["README.zh.txt", "README.txt"], "zh-Hans"), "README.zh.txt")
        self.assertEqual(pick(["README.en.txt", "README.ru.txt"], "de"), "README.en.txt")
        self.assertEqual(pick(["notes.txt", "README.ru.txt"], "en"), "notes.txt")  # never another language's
        self.assertIsNone(pick(["mod.json"], "en"))

    def test_text_and_the_game_menu(self):
        k = load_kit()
        tmp = tempfile.mkdtemp(prefix="scmk_test_")
        self.addCleanup(shutil.rmtree, tmp, True)
        _write(os.path.join(tmp, "README.txt"), "My Mod 1.0\n\nWhat it does.".encode())
        _write(os.path.join(tmp, "README.ru.txt"), "Мой мод 1.0\n\nЧто он делает.".encode("utf-8"))
        _write(os.path.join(tmp, "README.de.txt"), b"   ")                       # empty: the usual one
        game = lambda folder: "the game's pick"
        k["renpy"].store.persistent.translation = "ru"
        self.assertIn("Что он делает", k["_scmk_mod_description"](game, tmp))
        k["renpy"].store.persistent.translation = "de"
        self.assertEqual(k["scmk_readme_text"](tmp), "My Mod 1.0\n\nWhat it does.")
        k["renpy"].store.persistent.translation = "en"
        self.assertEqual(k["_scmk_mod_description"](game, tmp), "the game's pick")   # no file of its own: the game's


class GameNames(unittest.TestCase):
    def test_missing_names_logged_and_reported(self):
        k = load_kit()
        r = k["renpy"]
        r.has_screen = lambda n: n != "sleep_screen"
        r.has_label = lambda n: True
        r.loadable = lambda p: True

        class Game(object):
            def change_day(self):
                pass
        store = r.store
        for n in ("REPLAY_MENU_DATA", "MOD_MENU_ART", "NOT_FOUND_TRANSLATE", "translation", "mod_support", "FONT_TEXT_ANY",
                  "start_battle_encounter", "star_move", "Translate", "Hero", "EventManager", "Status", "StatusInterface",
                  "PRE_ACTION_CALC", "POST_ACTION_CALC", "Skill", "get_basic_willpower_skills", "get_basic_stamina_skills",
                  "BATTLE_ANIMATION_DURATION", "BATTLE_LABEL", "MAIN_MENU_ID", "SKILL_TARGET_NONE",
                  "SKILL_TARGET_CURRENT_ENEMY", "WILLPOWER_LABEL", "STAMINA_LABEL", "ENERGY_LABEL", "MOMENTUM_LABEL",
                  "SEX_EVENT_PROFILES", "EVENT_SOURCE_DOWN", "choose_enemy_sex_event", "enemy_allows_sex_actions",
                  "SceneManager", "SEX_EVENT_MENU_ID", "jerk_status", "ORGASM_CAUSE_ENEMY_INTERACTION",
                  "ENEMY_SEX_REPLICA", "ENEMY_HARASSMENT_REPLICA", "REPLICA_SEX_REACTION_KEY",
                  "REPLICA_HARASSMENT_REACTION_KEY", "TAGS_SEXUAL",
                  "resolve_hero_attack", "resolve_secondary_damage", "resolve_enemy_lewd_action",
                  "apply_enemy_attack_damage",
                  "prepare_level_room_encounter", "PERK_STAT_DEFENCE_MODIFIER", "Enemy", "get_enemy",
                  "get_fight_generation_values", "AttackSpec", "begin_battle_action", "Perk", "GeneratedPerkTree", "SpriteInterface", "EVENT_SOURCE_BATTLE",
                  "EVENT_SOURCE_DOWN",
                  "make_selected_diamond_image"):
            setattr(store, n, type(n, (object,), {"load": 1, "apply_status": 1, "description": 1,
                                                  "configure_event_scene": 1, "clean_scene_setup": 1,
                                                  "clean_action": 1, "clean": 1, "get_portrait_image": 1, "abbreviation": 1,
                                                  "get_corruption_sprite_stage": 1,
                                                  "check_status": 1, "get_value": 1, "check_available": 1,
                                                  "bind_action": 1, "request_event_scene_transition": 1}))
        store.Game = Game                                   # no is_normal_difficulty
        missing = k["scmk_game_check"]()
        self.assertEqual(sorted((a, b) for a, b, _ in missing),
                         [("function", "Game.is_normal_difficulty"), ("screen", "sleep_screen")])
        k["SCMK_GAME_MISSING"][:] = missing
        facts = k["_scmk_bug_facts"]({})
        lines = k["scmk_bug_check_lines"](facts, "0.15")
        self.assertTrue(any("2 names" in l and "screen sleep_screen" in l for l in lines))

    def test_update_check_reads_the_kit(self):
        uses, _ = scmk_update_check.scan_mod(KIT)
        self.assertIn("Game.change_day", uses["hook"])
        self.assertIn("REPLAY_MENU_DATA", uses["store"])
        self.assertIn("map_screen", uses["screen"])
        self.assertIn("splashscreen", uses["label"])
        self.assertNotIn("some_label", uses["label"])       # examples in comments don't count


# a mod written without the kit, the way mods for the game are usually written
CONVERT_MOD = '''init -2 python:
    TWEAK_COST = 20          # willpower it takes
    TWEAK_RATE = 0.5
    TWEAK_ON = True
    TWEAK_NAME = "tweak"
    TWEAK_FOLDER = "Tweak-1.0"

init 10 python:
    import os
    tweak_pic = os.path.join(config.basedir, "mods", "Tweak-1.0", "pic.png")
    tweak_status.duration = int(TWEAK_RATE * 4)
    config.keymap["tweak"] = ["K_t"]

    def tweak_toggle():
        hero.willpower += 1
    config.keymap["tweak_toggle"] = ["K_F9"]
    config.underlay.append(renpy.Keymap(tweak_toggle=Function(tweak_toggle)))

    def _tweak_tick():
        tweak_status.ticks = getattr(tweak_status, "ticks", 0) + 1
    config.start_interact_callbacks.append(_tweak_tick)

    def _tweak_seen(label, abnormal):
        tweak_status.last = label
    config.label_callbacks.append(_tweak_seen)

    def _tweak_strict(label, abnormal):
        tweak_status.abn = abnormal
    config.label_callbacks.append(_tweak_strict)
    _tweak_keep = Hero.apply_status

    def _tweak_apply(self, status):
        result = _tweak_keep(self, status)
        if TWEAK_ON and self is hero:
            self.willpower -= TWEAK_COST
            renpy.notify("Willpower drained")
        return result

    Hero.apply_status = _tweak_apply

    def _tweak_msgs(amount):
        renpy.notify("Drained [amount]")
        renpy.notify(f"x {TWEAK_COST}")

    if not getattr(count_points, "_tweak", False):
        _tweak_points = count_points

        def count_points(x):
            return _tweak_points(x) + 1

        count_points._tweak = True

init 11 python:
    _tweak_other = Hero.rest

    def _tweak_rest(self):
        return _tweak_other(self)

    Hero.rest = _tweak_rest
    tweak_backup = _tweak_other

label tweak_label:
    $ persistent.tweak_seen = True
    return

default persistent.tweak_fast = False
default persistent.tweak_level = 3
default persistent.tweak_wins = 0

screen tweak_prefs():
    textbutton "Fast" action ToggleField(persistent, "tweak_fast")
    text "Tweak options"
    text "{b}Bold{/b}"

label tweak_won:
    $ persistent.tweak_wins += 1
    return
'''


class Convert(unittest.TestCase):
    def make_mod(self):
        src = os.path.join(tempfile.mkdtemp(), "Tweak-1.0")
        os.makedirs(src)
        _write(os.path.join(src, "mod.json"), b'{"name": "Test Tweak", "version": "1.0", "author": "someone"}')
        _write(os.path.join(src, "tweak.rpy"), CONVERT_MOD.encode("utf-8"))
        _write(os.path.join(src, "tweak.rpyc"), b"old compiled")
        _write(os.path.join(src, "old.rpyc"), b"compiled only")
        return src

    @staticmethod
    def game(ns):
        # the game's parts the mod touches
        class Hero(object):
            willpower = 100

            def apply_status(self, status):
                return status

            def rest(self):
                return "rested"
        ns.update(Hero=Hero, tweak_status=types.SimpleNamespace(duration=1), count_points=lambda x: x * 10)
        ns["store"].count_points = ns["count_points"]
        ns["hero"] = Hero()
        return Hero

    @staticmethod
    def run_mod(folder, ns):
        blocks = []
        for fn in sorted(os.listdir(folder)):
            if fn.endswith(".rpy"):
                blocks += [(prio, fn, code) for prio, code in python_blocks(os.path.join(folder, fn))]
        for prio, fn, code in sorted(blocks):
            exec(compile(code, fn, "exec"), ns)

    def test_hooks_settings_and_report(self):
        src = self.make_mod()
        before = _read(os.path.join(src, "tweak.rpy"))
        c, dst = scmk_convert.convert(src)
        self.assertEqual(_read(os.path.join(src, "tweak.rpy")), before)                 # the mod is never changed
        self.assertEqual(dst, os.path.join(src + "_kit", "TestTweak"))                # 1.0.5: named after the id
        self.assertFalse(os.path.exists(os.path.join(dst, "tweak.rpyc")))              # rebuilt from the new .rpy
        self.assertTrue(os.path.exists(os.path.join(dst, "old.rpyc")))                 # no source: left as it is
        text = _read(os.path.join(dst, "tweak.rpy"), "utf-8")
        self.assertIn('if TESTTWEAK_KIT: TESTTWEAK.wrap(Hero, "apply_status", _tweak_apply)', text)
        self.assertIn("def _tweak_apply(original, self, status):", text)
        self.assertIn("result = original(self, status)", text)
        self.assertIn('TESTTWEAK.wrap(store, "count_points", testtweak_count_points)', text)
        self.assertIn('TWEAK_COST = testtweak_setting("tweak_cost", 20)', text)
        self.assertIn('TWEAK_NAME = "tweak"', text)                                    # text: not a setting
        self.assertIn("    _tweak_other = Hero.rest\n", text)                          # used elsewhere: left alone
        self.assertIn("    Hero.rest = _tweak_rest\n", text)
        report = _read(os.path.join(src + "_kit", "CONVERT_REPORT.txt"), "utf-8")
        for words in ("Hero.rest (not converted: _tweak_other is also used outside _tweak_rest", "a key",
                      "a persistent value", "old.rpyc", "Converted (2)", "Options (3)"):
            self.assertIn(words, report)

        k = load_kit()
        Hero = self.game(k)
        self.run_mod(dst, k)
        mod = k["TESTTWEAK"]
        self.assertTrue(mod.enabled)
        self.assertEqual((mod.id, mod.name, mod.version), ("TestTweak", "Test Tweak", "1.0"))
        k["hero"].apply_status("x")
        self.assertEqual(k["hero"].willpower, 80)
        self.assertEqual(k["store"].count_points(2), 21)
        self.assertEqual(Hero().rest(), "rested")
        self.assertEqual(k["tweak_status"].duration, 2)
        rows = {i.key: i for i in mod.page.items}
        self.assertFalse(rows["testtweak_tweak_rate"].at_once)                          # read when the game starts
        self.assertTrue(rows["testtweak_tweak_cost"].at_once)                           # only read while playing
        self.assertEqual(rows["testtweak_tweak_cost"].tip, "willpower it takes")
        k["scmk_set"](mod.page, rows["testtweak_tweak_cost"], 35)
        k["_scmk_on_change"](mod.page, rows["testtweak_tweak_cost"], 35)
        k["hero"].apply_status("x")
        self.assertEqual(k["hero"].willpower, 45)

    def test_without_the_kit(self):
        src = self.make_mod()
        _, dst = scmk_convert.convert(src)
        config = types.SimpleNamespace(keymap={}, start_interact_callbacks=[], underlay=[], label_callbacks=[],
                                       basedir="/game")
        ns = {"config": config, "renpy": types.SimpleNamespace(Keymap=lambda **kw: ("Keymap", kw)),
              "store": types.SimpleNamespace(), "Function": lambda f: ("Function", f)}
        Hero = self.game(ns)
        game_apply = Hero.apply_status
        self.run_mod(dst, ns)
        self.assertIs(Hero.apply_status, game_apply)                                   # no kit: no hooks
        self.assertEqual(ns["TWEAK_COST"], 20)
        # 1.0.5: keys and callbacks the old way without the kit
        self.assertEqual(config.keymap["tweak_toggle"], ["K_F9"])
        self.assertEqual(config.underlay, [("Keymap", {"tweak_toggle": ("Function", ns["tweak_toggle"])})])
        self.assertIn(ns["_tweak_tick"], config.start_interact_callbacks)
        self.assertEqual(len(config.start_interact_callbacks), 2)                     # its own, and one notice
        self.assertEqual(config.label_callbacks, [ns["_tweak_seen"], ns["_tweak_strict"]])
        # 1.0.5: the folder is the copy's own, texts as they were
        self.assertEqual(ns["TWEAK_FOLDER"], "TestTweak")
        self.assertEqual(ns["tweak_pic"], os.path.join("/game", "mods", "TestTweak", "pic.png"))
        said = []
        ns["renpy"].notify = said.append
        ns["_tweak_apply"](lambda hero, status: status, ns["hero"], "x")      # no kit: no hook, so called here
        self.assertEqual(said, ["Willpower drained"])

    def test_never_writes_over_a_folder(self):
        src = self.make_mod()
        os.makedirs(src + "_kit")
        with self.assertRaises(ValueError):
            scmk_convert.convert(src)
        self.assertEqual(os.listdir(src + "_kit"), [])

    def test_folder_named_unlike_the_id(self):
        # a converted mod keeps its folder ("Tweak-1.0") but registers as TestTweak: the kit still finds its folder
        k = load_kit(active={"Tweak-1.0": {"name": "Test Tweak", "version": "1.0"}})
        k["renpy"].get_filename_line = lambda: ("mods/Tweak-1.0/testtweak_00_kit.rpy", 1)
        mod = k["scmk"].register("TestTweak", version="1.0")
        self.assertEqual(mod.folder, "Tweak-1.0")

    # ---- 1.0.5: the change list, the format 1 mod.json, the copy's folder --------------------------------------
    def test_changes_listed_and_skippable(self):
        src = self.make_mod()
        c1, _ = scmk_convert.convert(src, write=False)
        c2, _ = scmk_convert.convert(src, write=False)
        self.assertEqual([ch["id"] for ch in c1.changes], [ch["id"] for ch in c2.changes])
        ids = [ch["id"] for ch in c1.changes]
        self.assertIn("hook-1", ids)
        self.assertIn("setting-1", ids)
        self.assertIn("mod.json-1", ids)
        hook = next(ch for ch in c1.changes if ch["id"] == "hook-1")
        self.assertTrue(hook["before"] and hook["after"] and hook["plain"] and hook["applied"])
        self.assertNotEqual(hook["before"], hook["after"])
        c3, dst = scmk_convert.convert(src, skip={"hook-1"})
        text = _read(os.path.join(dst, "tweak.rpy"), "utf-8")
        self.assertIn("    Hero.apply_status = _tweak_apply\n", text)                 # left exactly as it was
        self.assertIn("    _tweak_keep = Hero.apply_status\n", text)
        self.assertIn("    def _tweak_apply(self, status):\n", text)
        self.assertFalse(next(ch for ch in c3.changes if ch["id"] == "hook-1")["applied"])
        self.assertIn("Skipped (1)", c3.report())

    def test_mod_json_format_1(self):
        src = self.make_mod()                                   # mod.json: name, version, author; folder Tweak-1.0
        _, dst = scmk_convert.convert(src)
        self.assertEqual(dst, os.path.join(src + "_kit", "TestTweak"))
        mj = json.loads(_read(os.path.join(dst, "mod.json"), "utf-8"))
        self.assertEqual(mj, {"schema_version": 1, "id": "TestTweak", "name": "Test Tweak", "version": "1.0",
                              "author": "someone", "game": ">=0.15", "needs": {"SCModKit": ">=0.9.20"}})
        kit = _read(os.path.join(dst, "testtweak_00_kit.rpy"), "utf-8")
        self.assertIn('kit=">=0.9.20"', kit)                    # the same range for kits that read only register()
        # a version that isn't digits and dots, and needs it had, are handled
        _write(os.path.join(src, "mod.json"),
               b'{"name": "Test Tweak", "version": "v1.2-beta", "author": "a", "needs": {"Other": ">=1"}, "x": 5}')
        c, dst2 = scmk_convert.convert(src, out=os.path.join(tempfile.mkdtemp(), "out"))
        mj2 = json.loads(_read(os.path.join(dst2, "mod.json"), "utf-8"))
        self.assertEqual(mj2["version"], "1.0.0")
        self.assertEqual(mj2["needs"], {"Other": ">=1", "SCModKit": ">=0.9.20"})
        self.assertEqual(mj2["x"], 5)
        self.assertTrue(any("version" in what for _, what, _ in c.manual))

    # ---- 1.0.5: persistent values the player sets become settings ------------------------------------------
    def test_persistent_settings(self):
        src = self.make_mod()
        c, dst = scmk_convert.convert(src)
        kit = _read(os.path.join(dst, "testtweak_00_kit.rpy"), "utf-8")
        self.assertIn('page.toggle("tweak_fast"', kit)
        self.assertIn('page.slider("tweak_level"', kit)
        self.assertEqual([ch["kind"] for ch in c.changes].count("persistent"), 2)
        self.assertIn('page.toggle("tweak_fast"', next(ch["after"] for ch in c.changes if ch["id"] == "persistent-1"))
        k = load_kit()
        self.game(k)
        self.run_mod(dst, k)
        rows = {i.key: i for i in k["TESTTWEAK"].page.items}
        self.assertIs(rows["tweak_fast"].default, False)
        self.assertTrue(rows["tweak_fast"].at_once)              # the mod reads persistent itself, each time
        self.assertEqual(rows["tweak_level"].default, 3)
        k["persistent"].tweak_fast = True                        # the player's value: the same persistent key
        self.assertIs(k["TESTTWEAK"].page.get("tweak_fast"), True)

    def test_persistent_written_in_play_stays(self):
        c, _ = scmk_convert.convert(self.make_mod(), write=False)
        converted = " ".join(ch["after"] for ch in c.changes if ch["kind"] == "persistent")
        self.assertNotIn("tweak_wins", converted)
        self.assertNotIn("tweak_seen", converted)
        self.assertTrue(any("tweak_wins" in what and "while playing" in what for _, what, _ in c.manual))
        self.assertFalse(any("tweak_fast" in what for _, what, _ in c.manual))

    # ---- 1.0.5: keys and callbacks --------------------------------------------------------------------------
    def test_keys_and_callbacks(self):
        c, dst = scmk_convert.convert(self.make_mod())
        kinds = [ch["kind"] for ch in c.changes]
        self.assertEqual(kinds.count("key"), 1)                  # the lone config.keymap["tweak"] stays reported
        self.assertEqual(kinds.count("callback"), 2)             # _tweak_strict uses abnormal: reported
        self.assertTrue(any("_tweak_strict" in what for _, what, _ in c.manual))
        self.assertTrue(any(what.startswith("a key") for _, what, _ in c.manual))
        k = load_kit()
        self.game(k)
        k["Function"] = lambda f: ("Function", f)
        ran = []
        k["renpy"].run = lambda action: ran.append(action)
        self.run_mod(dst, k)
        key = next(x for x in k["SCMK_KEYS"] if x.full == "TestTweak.tweak_toggle")
        self.assertEqual(key.default, "K_F9")
        self.assertEqual(key.label, "Toggle")
        key.action()
        self.assertEqual(ran, [("Function", k["tweak_toggle"])])
        self.assertEqual([type(x).__name__ for x in k["config"].underlay], ["_SCMKKeymap"])    # only the kit's own
        self.assertNotIn("tweak_toggle", k["config"].keymap)
        self.assertEqual(len([e for e in k["SCMK_EVERY"] if e[0].id == "TestTweak"]), 1)
        self.assertNotIn(k["_tweak_tick"], k["config"].start_interact_callbacks)
        self.assertNotIn(k["_tweak_seen"], k["config"].label_callbacks)
        self.assertIn(k["_tweak_strict"], k["config"].label_callbacks)       # left as it was
        k["scmk"].emit("label", label="map")
        self.assertEqual(k["tweak_status"].last, "map")

    # ---- 1.0.5: the mod's folder and its texts --------------------------------------------------------------
    def test_folder_and_texts(self):
        c, dst = scmk_convert.convert(self.make_mod())
        text = _read(os.path.join(dst, "tweak.rpy"), "utf-8")
        self.assertIn('TWEAK_FOLDER = testtweak_folder("TestTweak")', text)       # the copy's folder is the id
        self.assertIn('os.path.join(config.basedir, "mods", testtweak_folder("TestTweak"), "pic.png")', text)
        self.assertIn('renpy.notify(testtweak_t("willpower_drained", "Willpower drained"))', text)
        self.assertIn('text testtweak_t("tweak_options", "Tweak options")', text)
        self.assertIn('textbutton testtweak_t("fast", "Fast") action ToggleField(persistent, "tweak_fast")', text)
        tr = json.loads(_read(os.path.join(dst, "translation", "en", "mod_TestTweak.json"), "utf-8"))
        self.assertEqual(tr, {"fast": "Fast", "tweak_options": "Tweak options", "willpower_drained": "Willpower drained"})
        self.assertEqual([ch["kind"] for ch in c.changes].count("folder"), 2)
        self.assertEqual([ch["kind"] for ch in c.changes].count("text"), 3)
        self.assertFalse(any("a path to the mods folder" in what for _, what, _ in c.manual))
        k = load_kit()
        self.game(k)
        self.run_mod(dst, k)
        k["TESTTWEAK"].folder = "Moved"
        self.assertEqual(k["testtweak_folder"]("TestTweak"), "Moved")
        k["TESTTWEAK"].add_text({"en": {"willpower_drained": "Drained!"}})
        self.assertEqual(k["testtweak_t"]("willpower_drained", "Willpower drained"), "Drained!")

    def test_texts_with_substitution_left(self):
        c, dst = scmk_convert.convert(self.make_mod())
        text = _read(os.path.join(dst, "tweak.rpy"), "utf-8")
        for line in ('renpy.notify("Drained [amount]")', 'renpy.notify(f"x {TWEAK_COST}")', 'text "{b}Bold{/b}"'):
            self.assertIn(line, text)

    # ---- review of 1.0.5: each finding's case -------------------------------------------------------------
    def mini(self, rpy, mod_json='{"name": "Probe", "version": "1.0", "author": "t"}', folder="Probe-1.0", extra=None):
        src = os.path.join(tempfile.mkdtemp(), folder)
        os.makedirs(src)
        _write(os.path.join(src, "mod.json"), mod_json.encode("utf-8"))
        _write(os.path.join(src, "probe.rpy"), rpy.encode("utf-8"))
        for rel, text in (extra or {}).items():
            os.makedirs(os.path.dirname(os.path.join(src, rel)), exist_ok=True)
            _write(os.path.join(src, rel), text.encode("utf-8"))
        return src

    def test_folder_paths_keep_their_meaning(self):
        # Critical 1: "mods/<folder>/..." split into "mods/" + call + "/rest" without brackets changed the meaning of
        # f-strings, .split() and slices; Important 4: a reference it can't rewrite keeps the copy's folder name
        src = self.mini('init python:\n'
                        '    probe_a = f"mods/Probe-1.0/{n}.png"\n'
                        '    probe_b = "mods/Probe-1.0/x/y.png".split("/")\n'
                        '    probe_c = "mods/Probe-1.0/a.png"[5:]\n')
        c, dst = scmk_convert.convert(src)
        text = _read(os.path.join(dst, "probe.rpy"), "utf-8")
        self.assertIn('probe_a = f"mods/Probe-1.0/{n}.png"', text)                     # left: it has a prefix
        self.assertEqual(os.path.basename(dst), "Probe-1.0")                            # so the folder keeps its name
        self.assertIn('probe_b = ("mods/" + probe_folder("Probe-1.0") + "/x/y.png").split("/")', text)
        self.assertIn('probe_c = ("mods/" + probe_folder("Probe-1.0") + "/a.png")[5:]', text)
        self.assertTrue(any("keeps the folder name" in what for _, what, _ in c.manual))
        # an image statement naming the folder keeps it too
        src2 = self.mini('image probe_pic = "mods/Probe-1.0/pic.png"\ninit python:\n    PROBE_DIR = "Probe-1.0"\n')
        c2, dst2 = scmk_convert.convert(src2)
        self.assertEqual(os.path.basename(dst2), "Probe-1.0")
        self.assertIn('PROBE_DIR = probe_folder("Probe-1.0")', _read(os.path.join(dst2, "probe.rpy"), "utf-8"))

    def test_persistent_written_in_play_by_other_means(self):
        # Important 2: writes the line regex missed (after a "#" in a string, //=, tuple targets, SetField from code)
        src = self.mini('default persistent.p_a = 0\ndefault persistent.p_b = 8\ndefault persistent.p_c = 0\n'
                        'default persistent.p_e = 0\ndefault persistent.p_f = False\n'
                        'label probe_play:\n'
                        '    $ renpy.notify("#1 win"); persistent.p_a += 1\n'
                        '    $ persistent.p_b //= 2\n'
                        '    $ renpy.run(SetField(persistent, "p_e", 5))\n'
                        '    return\n'
                        'init python:\n'
                        '    def probe_set():\n'
                        '        persistent.p_c, probe_other = 1, 2\n'
                        'screen probe_prefs():\n'
                        '    textbutton "F" action ToggleField(persistent, "p_f")\n')
        c, _ = scmk_convert.convert(src, write=False)
        rows = " ".join(ch["after"] for ch in c.changes if ch["kind"] == "persistent")
        for name in ("p_a", "p_b", "p_c", "p_e"):
            self.assertNotIn('"{}"'.format(name), rows)
        self.assertIn('"p_f"', rows)

    def test_mod_json_without_author_stays_as_it_was(self):
        # Important 3: format 1 needs an author, else the kit ignores the whole mod.json
        src = self.mini("init python:\n    probe_x = 1\n", mod_json='{"name": "Probe", "version": "1.0"}')
        c, dst = scmk_convert.convert(src)
        self.assertEqual(json.loads(_read(os.path.join(dst, "mod.json"), "utf-8")), {"name": "Probe", "version": "1.0"})
        self.assertFalse(any(ch["kind"] == "mod.json" and ch["applied"] for ch in c.changes))
        self.assertTrue(any("author" in what and "format 1" in what for _, what, _ in c.manual))

    def test_only_lines_with_one_statement(self):
        # Important 5: a key or callback sharing its line with another statement isn't converted (the other
        # statement would be lost with the kit, or the line wouldn't parse)
        src = self.mini('init python:\n'
                        '    def probe_tick():\n        pass\n'
                        '    probe_x = 1; config.start_interact_callbacks.append(probe_tick)\n'
                        '    if True: config.after_load_callbacks.append(probe_tick)\n'
                        '    config.keymap["probe_tog"] = ["K_F9"]; probe_y = 2\n'
                        '    config.underlay.append(renpy.Keymap(probe_tog=Function(probe_tick)))\n')
        c, dst = scmk_convert.convert(src)
        kinds = [ch["kind"] for ch in c.changes]
        self.assertNotIn("callback", kinds)
        self.assertNotIn("key", kinds)
        self.assertIn('    config.keymap["probe_tog"] = ["K_F9"]; probe_y = 2\n', _read(os.path.join(dst, "probe.rpy"), "utf-8"))

    def test_keys_and_callbacks_used_elsewhere_left(self):
        # Important 6: removed later, named by a screen's key statement, or several keys: left as it is, reported
        src = self.mini('init python:\n'
                        '    def probe_tick():\n        pass\n'
                        '    config.start_interact_callbacks.append(probe_tick)\n'
                        '    def probe_stop():\n        config.start_interact_callbacks.remove(probe_tick)\n'
                        '    config.keymap["probe_tog"] = ["K_F9"]\n'
                        '    config.underlay.append(renpy.Keymap(probe_tog=Function(probe_tick)))\n'
                        '    config.keymap["probe_two"] = ["K_F7", "shift_K_F7"]\n'
                        '    config.underlay.append(renpy.Keymap(probe_two=Function(probe_tick)))\n'
                        'screen probe_s():\n    key "probe_tog" action Function(probe_tick)\n')
        c, _ = scmk_convert.convert(src, write=False)
        kinds = [ch["kind"] for ch in c.changes]
        self.assertNotIn("callback", kinds)
        self.assertNotIn("key", kinds)

    def test_blocks_before_the_kit_left(self):
        # Important 7: a block that runs before <prefix>_00_kit.rpy (init -899 and earlier, python early) can't call
        # its helpers
        src = self.mini('init -950 python:\n'
                        '    PROBE_DIR = "Probe-1.0"\n'
                        '    def probe_tick():\n        renpy.notify("Hi there")\n'
                        '    config.start_interact_callbacks.append(probe_tick)\n'
                        'init -899 python:\n    PROBE_COST = 3\n'
                        'python early:\n    PROBE_EARLY = 2\n')
        c, _ = scmk_convert.convert(src, write=False)
        self.assertEqual([ch["kind"] for ch in c.changes if ch["kind"] != "mod.json"], [])
        self.assertTrue(any("before the kit" in what for _, what, _ in c.manual))

    def test_converted_copy_refused_under_another_id(self):
        # Important 8: a copy (or a mod already on the kit) converted again with another id or prefix
        src = self.make_mod()
        _, dst = scmk_convert.convert(src)
        for kw in ({"mod_id": "Other"}, {"prefix": "other"}):
            with self.assertRaises(ValueError) as e:
                scmk_convert.convert(dst, out=os.path.join(tempfile.mkdtemp(), "again"), **kw)
            self.assertIn("already on the kit", str(e.exception))

    def test_text_keys_stay_apart_after_a_skip(self):
        # Minor 9 graded Important: a skipped text's key went to another text
        src = self.mini('screen probe_s():\n    text "Go now"\n    text "Go, now!"\n    text "Go now"\n')
        c, dst = scmk_convert.convert(src, skip={"text-1"})
        tr = json.loads(_read(os.path.join(dst, "translation", "en", "mod_Probe.json"), "utf-8"))
        used = re.findall(r'probe_t\("(\w+)", "([^"]*)"\)', _read(os.path.join(dst, "probe.rpy"), "utf-8"))
        self.assertEqual(len(used), 2)
        for key, text in used:
            self.assertEqual(tr[key], text)                  # each line's key gives that line's text

    def test_mod_translation_file_merged(self):
        # Minor 11 graded Important: the mod's own translation/en/mod_<id>.json was overwritten
        src = self.mini('screen probe_s():\n    text "Hello there"\n',
                        extra={"translation/en/mod_Probe.json": '{"hello_there": "Theirs", "kept": "Kept"}'})
        _, dst = scmk_convert.convert(src)
        tr = json.loads(_read(os.path.join(dst, "translation", "en", "mod_Probe.json"), "utf-8"))
        self.assertEqual(tr["hello_there"], "Theirs")
        self.assertEqual(tr["kept"], "Kept")
        self.assertEqual(tr["hello_there_2"], "Hello there")
        self.assertIn('text probe_t("hello_there_2", "Hello there")', _read(os.path.join(dst, "probe.rpy"), "utf-8"))

    def test_nothing_converted_inside_loops(self):
        # Minor 12 graded Important: a lambda made in a loop calls the loop's last function
        src = self.mini('init python:\n'
                        '    def probe_a():\n        pass\n'
                        '    def probe_b():\n        pass\n'
                        '    for probe_f in (probe_a, probe_b):\n'
                        '        config.after_load_callbacks.append(probe_f)\n')
        c, _ = scmk_convert.convert(src, write=False)
        self.assertNotIn("callback", [ch["kind"] for ch in c.changes])

    def test_copy_never_inside_the_mod(self):
        # review of 1.0.6, Important 2: "Put the copy in" inside the mod's own folder wrote the copy into the original
        src = self.make_mod()
        before = sorted(os.listdir(src))
        for out in (os.path.join(src, "kitcopy"), src):
            with self.assertRaises(ValueError) as e:
                scmk_convert.convert(src, out=out)
            self.assertIn("inside the mod", str(e.exception))
        self.assertEqual(sorted(os.listdir(src)), before)

    def test_manual_items_link_their_docs(self):
        # 1.0.6: each "do by hand" item with the docs page it points at, for SC Mod Studio's How buttons
        c, _ = scmk_convert.convert(self.make_mod(), write=False)
        items = c.manual_items()
        self.assertEqual(len(items), len(c.manual))
        cb = next(i for i in items if "_tweak_strict" in i["what"])
        self.assertEqual(cb["doc"], "docs/code/EVENTS.md")           # the callbacks' how names EVENTS.md
        key = next(i for i in items if i["what"].startswith("a key"))
        self.assertEqual(key["doc"], "docs/code/CONVERT.md")         # names none: the converter's page
        self.assertTrue(all(i["doc"].startswith("docs/") and i["doc"].endswith(".md") for i in items))
        self.assertTrue(all(isinstance(i["where"], str) and i["what"] and i["how"] for i in items))

    def test_summary_counts_every_kind(self):
        # Task 5's game check: the command line said "0 setting(s)" for a mod whose changes were all of the new kinds
        c, _ = scmk_convert.convert(self.make_mod(), write=False)
        s = scmk_convert.summary(c)
        self.assertTrue(s.startswith("{} change(s): ".format(len([ch for ch in c.changes if ch["applied"]]))), s)
        for words in ("2 hook(s)", "3 setting(s)", "2 persistent setting(s)", "1 key(s)", "2 callback(s)",
                      "2 folder name(s)", "3 text(s)", "mod.json", "to do by hand"):
            self.assertIn(words, s)

    def test_already_converted_refused(self):
        src = self.make_mod()
        _, dst = scmk_convert.convert(src)
        with self.assertRaises(ValueError) as e:
            scmk_convert.convert(dst, out=os.path.join(tempfile.mkdtemp(), "again"))
        self.assertIn("already uses the name", str(e.exception))

    def test_leaves_what_it_cannot_read(self):
        src = self.make_mod()
        _write(os.path.join(src, "broken.rpy"), b"init python:\n    if x\n        pass\n")
        c, dst = scmk_convert.convert(src, write=False)
        self.assertIsNone(dst)
        self.assertTrue(any("can't read" in what for _, what, _ in c.manual))
        self.assertIn("Converted (2)", c.report())

    # ---- 1.0.16: the minors ----------------------------------------------------------------------------------------
    def test_convert_notify_with_spaces(self):
        # M12: renpy.notify( "x" ) (spaces inside the brackets) was recorded as converted but the line stayed
        src = self.make_mod()
        p = os.path.join(src, "tweak.rpy")
        _write(p, _read(p, "utf-8").replace('renpy.notify("Willpower drained")',
                                            'renpy.notify( "Willpower drained" )').encode("utf-8"))
        c, dst = scmk_convert.convert(src)
        text = _read(os.path.join(dst, "tweak.rpy"), "utf-8")
        self.assertIn('renpy.notify(testtweak_t("willpower_drained", "Willpower drained"))', text)
        self.assertNotIn('"Willpower drained" )', text)
        self.assertEqual([ch["kind"] for ch in c.changes].count("text"), 3)

    def test_convert_keeps_the_stricter_kit_need(self):
        # M13: the copy needs the kit the converter's calls need (>=0.9.20), or the mod's own stricter range
        for had, want in ((None, ">=0.9.20"), (">=0.5", ">=0.9.20"), (">=0.9.20", ">=0.9.20"),
                          (">=0.9.25", ">=0.9.25"), ("==0.9.24", "==0.9.24"), (">=0.5,<1", ">=0.9.20,<1"),
                          (">=0.9.25,<1", ">=0.9.25,<1"),
                          # review of 1.0.16, Important 2: an upper bound below the converter's minimum is dropped (no
                          # kit could meet the range)
                          (">=0.5,<0.9", ">=0.9.20"), ("<=0.9.19", ">=0.9.20"), ("==0.5", ">=0.9.20"),
                          (">=0.5,<=0.9.20", ">=0.9.20,<=0.9.20")):
            for key in ("SCModKit", "scmodkit"):
                src = self.make_mod()
                mj = {"name": "Test Tweak", "version": "1.0", "author": "someone"}
                if had is not None:
                    mj["needs"] = {key: had, "Other": ">=1"}
                _write(os.path.join(src, "mod.json"), json.dumps(mj).encode("utf-8"))
                c, dst = scmk_convert.convert(src)
                needs = json.loads(_read(os.path.join(dst, "mod.json"), "utf-8"))["needs"]
                self.assertEqual(needs.get("SCModKit"), want, (had, key))
                self.assertEqual([k for k in needs if k.casefold() == "scmodkit"], ["SCModKit"], (had, key))
                kit = _read(os.path.join(dst, "testtweak_00_kit.rpy"), "utf-8")
                self.assertIn('kit="{}"'.format(want), kit, (had, key))      # register()'s kit= is mod.json's
                plain = next(ch["plain"] for ch in c.changes if ch["kind"] == "mod.json")
                self.assertIn(want, plain, (had, key))

    def test_convert_register_matches_mod_json(self):
        # M13: register() in the copy says the version and game the copy's mod.json says
        src = self.make_mod()
        _write(os.path.join(src, "mod.json"),
               b'{"name": "Test Tweak", "version": "v1.2-beta", "author": "a", "game": ">=0.16"}')
        c, dst = scmk_convert.convert(src)
        mj = json.loads(_read(os.path.join(dst, "mod.json"), "utf-8"))
        kit = _read(os.path.join(dst, "testtweak_00_kit.rpy"), "utf-8")
        self.assertIn('version={}'.format(json.dumps(mj["version"])), kit)
        self.assertIn('game={}'.format(json.dumps(mj["game"])), kit)
        self.assertEqual((mj["version"], mj["game"]), ("1.0.0", ">=0.16"))

    def test_convert_keeps_the_mods_own_id(self):
        # final review of 1.0, tools Important 1: a mod.json that already has an id (format 1, shared with SCModStore)
        # keeps it: saves, other mods' needs and mod sets match it
        src = self.make_mod()
        _write(os.path.join(src, "mod.json"),
               b'{"schema_version": 1, "id": "raise_arms", "name": "Raise Arms", "version": "1.0", "author": "a"}')
        c, dst = scmk_convert.convert(src)
        self.assertEqual(c.mod_id, "raise_arms")
        self.assertEqual(os.path.basename(dst), "raise_arms")
        self.assertEqual(json.loads(_read(os.path.join(dst, "mod.json"), "utf-8"))["id"], "raise_arms")
        # an id the kit can't take falls back to the name, as before
        _write(os.path.join(src, "mod.json"), b'{"id": "raise arms!", "name": "Raise Arms", "version": "1.0", "author": "a"}')
        c2, _ = scmk_convert.convert(src, write=False)
        self.assertEqual(c2.mod_id, "RaiseArms")

    def test_convert_unticked_folder_change_keeps_the_folder_name(self):
        # final review of 1.0, tools Important 2: an unticked folder change leaves the old name in code, so the copy
        # keeps the old folder name (and says why) instead of being renamed to the id
        src = self.make_mod()                                    # folder Tweak-1.0, id TestTweak
        c, dst = scmk_convert.convert(src, out=os.path.join(tempfile.mkdtemp(), "out"), skip={"folder-1"})
        self.assertEqual(os.path.basename(dst), "Tweak-1.0")
        self.assertTrue(any("keeps the folder name" in what for _, what, _ in c.manual))
        c2, dst2 = scmk_convert.convert(src, out=os.path.join(tempfile.mkdtemp(), "out"))
        self.assertEqual(os.path.basename(dst2), "TestTweak")       # all ticked: named after the id, as before

    def test_convert_report_next_names_both_folders(self):
        # final review of 1.0, tools Minor 2 (re-graded): "Next 2" names the copy's folder and the old one to take out
        # (both on means the old patch and the kit's hook run together)
        c, _ = scmk_convert.convert(self.make_mod(), write=False)
        nxt = c.report().split("\nNext:\n")[1]
        self.assertIn("TestTweak", nxt)
        self.assertIn("Tweak-1.0", nxt)
        self.assertIn("take the old", nxt)

    def test_convert_report_says_skipped(self):
        # M14: a persistent change the modder unticked is reported as skipped, not "no plain default"; "Next: 1." names
        # how to find every kind of change (keys, callbacks, texts and the folder too)
        c, _ = scmk_convert.convert(self.make_mod(), write=False, skip={"persistent-1"})
        report = c.report()
        line = next(l for l in report.splitlines() if "persistent.tweak_fast" in l and "(" in l and "->" not in l
                    and "persistent-1" not in l)
        self.assertIn("skipped", line)
        self.assertNotIn("no plain default", line)
        nxt = report.split("\nNext:\n")[1].split("\n  2.")[0]
        for word in ("scmk_convert", "TESTTWEAK.wrap", "TESTTWEAK.key", "TESTTWEAK.on", "testtweak_setting",
                     "testtweak_t", "testtweak_folder"):
            self.assertIn(word, nxt, word)


class _StatHero(object):
    # a heroine like the game's: stamina clamped by its setter, max_stamina read-only
    def __init__(self):
        self._stamina = 50
        self.max_stamina = 80
        self.max_momentum = 60          # the game's momentum setter clamps to 100, not to this

    @property
    def stamina(self):
        return self._stamina

    @stamina.setter
    def stamina(self, v):
        self._stamina = max(0, min(self.max_stamina, v))


class Stats(unittest.TestCase):
    def kit(self):
        k = load_kit()
        lines = []
        k["scmk"].me.log = lines.append
        k["store"].hero = _StatHero()
        return k, k["scmk"].stats, lines

    def test_reads_and_writes_through_the_game(self):
        k, stats, _ = self.kit()
        self.assertEqual(stats.get("hero", "stamina"), 50)
        self.assertTrue(stats.set("hero", "stamina", 500))
        self.assertEqual(k["store"].hero.stamina, 80)          # the game's own clamp
        self.assertEqual(stats.max("hero", "stamina"), 80)
        self.assertEqual(stats.max("hero", "momentum"), 100)
        enemy = types.SimpleNamespace(arousal=20, stamina=10)
        self.assertEqual(stats.get(enemy, "arousal"), 20)
        self.assertEqual(stats.max(enemy, "arousal"), 100)      # enemies have no max arousal
        self.assertEqual(stats.get(k["store"].hero, "stamina"), 80)

    def test_missing_name_is_a_default_and_one_log_line(self):
        k, stats, lines = self.kit()
        self.assertEqual(stats.get("hero", "nope", 7), 7)
        self.assertEqual(stats.get("hero", "nope", 7), 7)
        self.assertEqual(len([l for l in lines if "nope" in l]), 1)
        self.assertFalse(stats.set("hero", "nope", 3))
        self.assertIsNone(stats.max("hero", "nope"))

    def test_alias_after_a_rename(self):
        k, stats, _ = self.kit()
        k["SCMK_STAT_ALIASES"]["focus"] = ("focus_new",)
        k["store"].hero.focus_new = 9
        self.assertEqual(stats.get("hero", "focus"), 9)
        self.assertTrue(stats.set("hero", "focus", 4))
        self.assertEqual(k["store"].hero.focus_new, 4)

    def test_no_heroine(self):
        k, stats, _ = self.kit()
        k["store"].hero = None
        self.assertEqual(stats.get("hero", "stamina", 1), 1)
        self.assertFalse(stats.set("hero", "stamina", 3))


class Offers(unittest.TestCase):
    def test_offer_wrap_and_call(self):
        k = load_kit()
        a, b = k["scmk"].register("A"), k["scmk"].register("B")
        a.offer("may_run", lambda part: "gallery")

        def mine(original, part):
            return "game_pace" if part == "x" else original(part)
        self.assertTrue(b.wrap_offered("A", "may_run", mine))
        self.assertEqual(a.offered("may_run")("x"), "game_pace")
        self.assertEqual(a.offered("may_run")("y"), "gallery")
        self.assertEqual(k["scmk"].offers("A"), ["may_run"])
        # bug reports list every active hook: this one shows as A.offer.may_run (B)
        self.assertIn(("A.offer", "may_run", "B"), [(h.owner, h.attr, h.mod) for h in k["SCMK_HOOKS"] if h.active])

    def test_missing_mod_or_offer(self):
        k = load_kit()
        a, b = k["scmk"].register("A"), k["scmk"].register("B")
        self.assertFalse(b.wrap_offered("Nobody", "may_run", lambda o, p: o(p)))
        self.assertFalse(b.wrap_offered("A", "nope", lambda o, p: o(p)))
        self.assertEqual(b.warnings, [])                     # it may still come later in start-up
        k["_scmk_offers_finish"]()                           # start-up is over: it never came
        self.assertEqual(len(b.warnings), 1)                 # one notice for the mod, each name in its log
        with self.assertRaises(KeyError):
            a.offered("nope")

    def test_one_warning_when_needs_already_says_it(self):
        # the mod that would offer isn't installed and B's needs= already warns: no second, vaguer warning
        k = load_kit()
        b = k["scmk"].register("B", needs={"A": ">=1.0"})
        self.assertEqual(len(b.warnings), 1)
        b.wrap_offered("A", "may_run", lambda o, p: o(p))
        k["_scmk_offers_finish"]()
        self.assertEqual(len(b.warnings), 1)

    def test_errors_and_blame(self):
        k = load_kit()
        a, b = k["scmk"].register("A"), k["scmk"].register("B")
        a.offer("may_run", lambda part: "gallery")

        def broken(original, part):
            raise ValueError("boom")
        b.wrap_offered("A", "may_run", broken)
        self.assertEqual(a.offered("may_run")("x"), "gallery")
        self.assertEqual(len(b.warnings), 1)
        self.assertEqual(a.warnings, [])

    def test_switched_off_mod_leaves(self):
        k = load_kit()
        a, b = k["scmk"].register("A"), k["scmk"].register("B")
        a.offer("may_run", lambda part: "gallery")
        b.wrap_offered("A", "may_run", lambda o, part: "hold")
        self.assertEqual(a.offered("may_run")("x"), "hold")
        b.fail("test")
        self.assertEqual(a.offered("may_run")("x"), "gallery")

    def test_wrapper_added_before_the_offer(self):
        k = load_kit()
        b = k["scmk"].register("B")
        self.assertFalse(b.wrap_offered("A", "may_run", lambda o, part: "hold"))
        a = k["scmk"].register("A")                          # later in the load order
        a.offer("may_run", lambda part: "gallery")
        self.assertEqual(a.offered("may_run")("x"), "hold")
        k["_scmk_offers_finish"]()
        self.assertEqual(b.warnings, [])


class _FakeEventManager(object):
    # the parts of the game's EventManager the kit reads
    def __init__(self):
        self.turn = 3
        self.enemies = {}
        self.current_enemy = None
        self.event_scene_positions = []
        self.sex_event_desire_key = None
        self.pending_sex_event_desire_key = None

    def get_current_enemy(self):
        return self.enemies.get(self.current_enemy) or next(iter(self.enemies.values()), None)

    def get_event_scene_position(self, enemy):
        for p in self.event_scene_positions:
            if any(s in enemy.statuses for s in p["statuses"]):
                return p
        return None

    def configure_event_scene(self, enemies, positions, fallback_status, end_label, end_after_all_enemies=False):
        self.event_scene_positions = list(positions)
        enemies[0].statuses.append(positions[0]["statuses"][0])
        return True

    def clean_scene_setup(self):
        self.event_scene_positions = []
        self.sex_event_desire_key = self.pending_sex_event_desire_key


class Battle(unittest.TestCase):
    def kit(self, with_manager=True):
        k = load_kit()
        store = k["store"]
        store.main_menu, store.game = False, types.SimpleNamespace(day=2)
        if with_manager:
            store.EventManager = _FakeEventManager
            store.event_manager = _FakeEventManager()
        k["SCMK_EVENT_STATE"]["ready"] = True
        return k, store

    def enemy(self, store, key="bandit"):
        e = types.SimpleNamespace(name=key, statuses=[], arousal=10)
        store.event_manager.enemies[key] = e
        return e

    def label(self, k, name):
        for cb in list(k["config"].label_callbacks):
            cb(name, False)

    def test_reads_outside_and_inside_a_battle(self):
        k, store = self.kit()
        b = k["scmk"].battle
        self.assertIsNone(b.turn())
        self.assertEqual(b.enemies(), [])
        self.assertIsNone(b.current_enemy())
        self.assertIsNone(b.sex_event())
        e = self.enemy(store)
        self.assertEqual(b.turn(), 3)
        self.assertEqual(b.enemies(), [e])
        self.assertIs(b.current_enemy(), e)
        store.current_scene = types.SimpleNamespace(SCENE_DIRECTORY="sex_event_type_x")
        store.event_manager.sex_event_desire_key = "pussy"
        store.event_manager.configure_event_scene([e], [{"key": "vaginal_sex", "statuses": ["vs"], "is_main": True}],
                                                  None, "end")
        s = b.sex_event()
        self.assertEqual((s.scene, s.desire, s.position, s.enemy), ("sex_event_type_x", "pussy", "vaginal_sex", e))
        store.main_menu = True                           # outside a playthrough: nothing
        self.assertIsNone(b.sex_event())
        self.assertIsNone(b.turn())

    def test_turn_and_lewd_events_from_labels(self):
        k, store = self.kit()
        e = self.enemy(store)
        m = k["scmk"].register("A")
        got = []
        for ev in ("turn_start", "turn_end", "lewd_shown", "cum_shown"):
            m.on(ev, lambda x: got.append((x.name, getattr(x, "turn", None), getattr(x, "label", None),
                                           getattr(x, "image", None), getattr(x, "enemy", None))))
        self.label(k, "main_event.before_hero_action")
        self.label(k, "arousal_event.mouth")
        k["renpy"].show_screen("lewd_animation", "image_arousal_event_mouth_x", animation_transform=None)
        self.label(k, "cum_event.miss")
        k["renpy"].show_screen("lewd_animation", "image_cum_event_mouth_fuck_end")
        k["renpy"].show_screen("battle_animation", "hero_attack")          # not a close-up
        self.label(k, "main_event.end_turn")
        self.assertEqual(got, [("turn_start", 3, None, None, None),
                               ("lewd_shown", None, "arousal_event.mouth", "image_arousal_event_mouth_x", e),
                               ("cum_shown", None, "cum_event.miss", "image_cum_event_mouth_fuck_end", e),
                               ("turn_end", 3, None, None, None)])

    def test_sex_start_and_end_once(self):
        k, store = self.kit()
        e = self.enemy(store)
        store.current_scene = types.SimpleNamespace(SCENE_DIRECTORY="sex_event_type_x")
        store.start_battle_encounter = lambda em: "encounter"
        m = k["scmk"].register("A")
        got = []
        for ev in ("sex_start", "sex_end", "battle_start"):
            m.on(ev, lambda x: got.append((x.name, getattr(x, "scene", None), getattr(x, "enemy", None))))
        store.event_manager.pending_sex_event_desire_key = "pussy"
        store.event_manager.clean_scene_setup()               # no scene on yet: no sex_end
        store.event_manager.configure_event_scene([e], [{"key": "p", "statuses": ["vs"], "is_main": True}], None, "x")
        self.label(k, "prepare_battle_event")                 # Stand Up from Down enters it again
        store.event_manager.clean_scene_setup()
        self.assertEqual(got, [("sex_start", "sex_event_type_x", e), ("sex_end", "sex_event_type_x", None)])

    def test_battle_journal_uses_them(self):
        # examples/BattleJournal 0.3.0: each entry gets its turns, enemies and sex event
        k, store = self.kit()
        store.scmk_save_data = {}
        store.start_battle_encounter = lambda em: "encounter"
        store.current_scene = types.SimpleNamespace(SCENE_DIRECTORY="sex_event_type_x")
        folder = os.path.join(REPO, "examples", "BattleJournal")
        blocks = []
        for fn in sorted(os.listdir(folder)):
            if fn.endswith(".rpy"):
                blocks += [(p, fn, c) for p, c in python_blocks(os.path.join(folder, fn))]
        for _, fn, code in sorted(blocks):
            exec(compile(code, fn, "exec"), k)
        for ev in list(k["SCMK_LISTENERS"]):
            k["_scmk_ev_install"](ev)
        journal = k["JOURNAL"]
        k["scmk"].emit("battle_start", encounter=None)
        e1, e2 = self.enemy(store, "a"), self.enemy(store, "b")
        self.label(k, "main_event.before_hero_action")
        store.event_manager.configure_event_scene([e1], [{"key": "vaginal_sex", "statuses": ["vs"], "is_main": True}],
                                                  None, "end")
        store.event_manager.turn = 4
        self.label(k, "main_event.end_turn")
        store.event_manager.clean_scene_setup()
        store.battle_result = "win"
        store.BATTLE_RESULT_WIN = "win"
        self.label(k, "location_core.battle_result")
        self.assertEqual(journal.save_get("entries")[-1][1:], ["won", 4, 2, "vaginal_sex"])
        rows = k["JournalWindowMore"]().rows()
        self.assertEqual(len(rows), 3)

    # ---- 1.1.5: the fight events (hero_hit, hero_skill, enemy_lewd_attack, enemies_made) ----
    def fight(self):
        k, store = self.kit()
        store.PERK_STAT_DEFENCE_MODIFIER = "_defence_modifier"

        def resolve_hero_attack(hero_state, enemy, attack_values, intent, rng=None, enemies=()):
            if attack_values[2] < 0:
                return types.SimpleNamespace(enemy=enemy, intent=intent, hit=False, critical=False, damage=0)
            dmg = int(attack_values[0] * (1 - enemy.get_status_effect("_defence_modifier")))
            return types.SimpleNamespace(enemy=enemy, intent=intent, hit=True, critical=False, damage=dmg)

        def resolve_secondary_damage(enemy, damage, enemies=(), rng=None):
            return enemy, int(damage * (1 - enemy.get_status_effect("_defence_modifier")))

        store.resolve_hero_attack = resolve_hero_attack
        store.resolve_secondary_damage = resolve_secondary_damage
        store.resolve_enemy_lewd_action = lambda enemy, hero_state, source, difficulty, desired_action_key=None, \
            is_down=False, rng=None, encounter_state=None: store.LEWD_RESULT
        store.LEWD_RESULT = None

        def prepare_level_room_encounter(game_state, room, encounter_config, default_entry_label,
                                         mandatory_prior_combats=0):
            if room.prepared_enemies is not None:
                return room
            if encounter_config is None:                    # a room without a fight (the game's own rule)
                room.prepared_enemies = ()
                return room
            room.prepared_enemies = tuple(types.SimpleNamespace(enemy_type="bandit") for _ in range(2))
            return room

        store.prepare_level_room_encounter = prepare_level_room_encounter
        store.EventManager.clean_action = lambda self: setattr(self, "skill", None)
        store.event_manager.skill = None
        store.event_manager.source = "battle"
        store.EVENT_SOURCE_BATTLE, store.EVENT_SOURCE_DOWN = "battle", "down"
        return k, store

    def fighter(self, store, key="bandit", DEF=0.0):
        e = self.enemy(store, key)
        e.get_status_effect = lambda stat: DEF if stat == "_defence_modifier" else 0
        return e

    def intent(self, kind, skill):
        return types.SimpleNamespace(attack=types.SimpleNamespace(kind=kind),
                                     action=types.SimpleNamespace(skill=types.SimpleNamespace(key=skill)
                                                                  if skill else None))

    def test_hero_hit_event(self):
        k, store = self.fight()
        e = self.fighter(store, DEF=0.5)
        got = []
        k["scmk"].register("A").on("hero_hit", got.append)
        r = store.resolve_hero_attack(store, e, (100, 0, 50, 150), self.intent("heavy", "battle_mighty_blow"))
        self.assertEqual(r.damage, 50)
        x = got[-1]
        self.assertEqual((x.enemy, x.kind, x.skill, x.hit, x.critical, x.damage, x.raw),
                         (e, "heavy", "battle_mighty_blow", True, False, 50, 100))
        store.resolve_hero_attack(store, e, (100, 0, -1, 150), self.intent("light", None))      # a miss
        x = got[-1]
        self.assertEqual((x.kind, x.skill, x.hit, x.damage, x.raw), ("light", None, False, 0, 0))

    def test_enemy_hit_event(self):
        # his hit on her (the game's apply_enemy_attack_damage): what she took, and about what it was before her defence
        k, store = self.fight()
        e = self.fighter(store)
        hero = types.SimpleNamespace(stamina=1000, get_status_effect=lambda s: 0.25 if s == "_defence_modifier" else 0,
                                     get_perk_value=lambda s: 0.25 if s == "_defence_modifier" else 0)

        def apply_enemy_attack_damage(hero_state, enemy, difficulty, stamina_multiplier=1.0):
            damage = int(int(200 * (1 - 0.5)) * stamina_multiplier)
            hero_state.stamina -= damage
            return damage, True

        store.apply_enemy_attack_damage = apply_enemy_attack_damage
        got = []
        k["scmk"].register("A").on("enemy_hit", got.append)
        self.assertEqual(store.apply_enemy_attack_damage(hero, e, 1, 0.5), (50, True))
        x = got[-1]
        self.assertEqual((x.enemy, x.damage, x.raw, x.critical, x.down), (e, 50, 200, True, False))
        self.assertEqual(hero.stamina, 950)                                   # the game's own part ran
        store.event_manager.source = "down"
        store.apply_enemy_attack_damage(hero, e, 1)
        self.assertEqual((got[-1].damage, got[-1].raw, got[-1].down), (100, 200, True))
        self.assertFalse(got[-1].lewd)
        store.LEWD_RESULT = ("mouth", "soft_lewd_attack", "arousal_event.mouth_touch")
        store.resolve_enemy_lewd_action(e, hero, "down", 1)                   # his lewd attack, then its damage
        store.apply_enemy_attack_damage(hero, e, 1)
        self.assertTrue(got[-1].lewd)
        store.apply_enemy_attack_damage(hero, e, 1)                           # a hit of its own after it
        self.assertFalse(got[-1].lewd)
        store.event_manager.source = "black_market"                           # not a fight: none
        store.apply_enemy_attack_damage(hero, e, 1)
        self.assertEqual(len(got), 4)

    def test_secondary_hit_event(self):
        k, store = self.fight()
        e = self.fighter(store, DEF=0.2)
        got = []
        k["scmk"].register("A").on("hero_hit", got.append)
        self.assertEqual(store.resolve_secondary_damage(e, 50), (e, 40))
        x = got[-1]
        self.assertEqual((x.enemy, x.kind, x.skill, x.hit, x.damage, x.raw), (e, "secondary", None, True, 40, 50))

    def test_hero_skill_event(self):
        k, store = self.fight()
        e = self.fighter(store)
        got = []
        k["scmk"].register("A").on("hero_skill", got.append)
        store.event_manager.clean_action()                                  # no skill: nothing
        store.event_manager.skill = types.SimpleNamespace(key="battle_charm")
        store.event_manager.clean_action()
        self.assertEqual([(x.skill, x.target) for x in got], [("battle_charm", e)])
        self.assertIsNone(store.event_manager.skill)                         # the game's own part ran

    def test_hero_skill_target_from_the_skills_start(self):
        # minor M1: the target is the enemy she faced when the skill began, even if the skill took him away
        k, store = self.fight()
        e1 = self.fighter(store, "a")
        e2 = self.fighter(store, "b")
        store.begin_battle_action = lambda em, skill=None, attack=None: types.SimpleNamespace(skill=skill)
        got = []
        k["scmk"].register("A").on("hero_skill", got.append)
        charm = types.SimpleNamespace(key="battle_charm")
        store.event_manager.skill = charm
        store.event_manager.current_enemy = "a"
        store.begin_battle_action(store.event_manager, skill=charm)          # the skill's label begins
        del store.event_manager.enemies["a"]                                 # Charm's climax took him away
        store.event_manager.clean_action()
        self.assertEqual([(x.skill, x.target) for x in got], [("battle_charm", e1)])
        store.event_manager.skill = types.SimpleNamespace(key="battle_denial")    # a skill without begin: the face now
        store.event_manager.clean_action()
        self.assertIs(got[-1].target, e2)

    def test_hero_skill_only_in_fights_and_not_from_clean(self):
        # final review I4: not outside fights (the rite, masturbation), and not late from EventManager.clean()
        k, store = self.fight()
        self.fighter(store)
        got = []
        store.EventManager.clean = lambda self: self.clean_action()        # the game's clean() calls clean_action()
        k["scmk"].register("A").on("hero_skill", got.append)
        store.event_manager.skill = types.SimpleNamespace(key="battle_flee")   # left set by a skill that jumped away
        store.event_manager.clean()                                          # the next fight's start
        self.assertEqual(got, [])
        self.assertIsNone(store.event_manager.skill)
        store.event_manager.source = "underdecks_rite"
        store.event_manager.skill = types.SimpleNamespace(key="rite_pray")
        store.event_manager.clean_action()
        self.assertEqual(got, [])
        store.event_manager.source = "down"
        store.event_manager.skill = types.SimpleNamespace(key="battle_charm")
        store.event_manager.clean_action()
        self.assertEqual([x.skill for x in got], ["battle_charm"])

    def test_lewd_event_only_soft_and_hard(self):
        k, store = self.fight()
        e = self.fighter(store)
        got = []
        k["scmk"].register("A").on("enemy_lewd_attack", got.append)
        for r in (None, ("mouth", "look", None), ("mouth", "speak", None)):
            store.LEWD_RESULT = r
            self.assertEqual(store.resolve_enemy_lewd_action(e, store, "battle", 1), r)
        self.assertEqual(got, [])
        store.LEWD_RESULT = ("mouth", "soft_lewd_attack", "arousal_event.mouth_touch")
        store.resolve_enemy_lewd_action(e, store, "down", 1, is_down=True)
        store.LEWD_RESULT = ("pussy", "hard_lewd_attack", "arousal_event.pussy")
        store.resolve_enemy_lewd_action(e, store, "battle", 1)
        self.assertEqual([(x.enemy, x.action, x.down) for x in got],
                         [(e, "soft_lewd_attack", True), (e, "hard_lewd_attack", False)])

    def test_enemies_made_event_edits_the_room(self):
        k, store = self.fight()
        got = []

        def add_one(x):
            got.append((list(x.enemies), x.location, x.encounter))
            x.enemies.append(types.SimpleNamespace(enemy_type="voidsman"))

        k["scmk"].register("A").on("enemies_made", add_one)
        gs = types.SimpleNamespace(level=types.SimpleNamespace(location=types.SimpleNamespace(key="landingbay")))
        room = types.SimpleNamespace(prepared_enemies=None, event="landingbay_event.enemies_mix")
        store.prepare_level_room_encounter(gs, room, {"enemy_weights": {}}, "x")
        self.assertIsInstance(room.prepared_enemies, tuple)
        self.assertEqual([e.enemy_type for e in room.prepared_enemies], ["bandit", "bandit", "voidsman"])
        self.assertEqual(got[0][1:], ("landingbay", "landingbay_event.enemies_mix"))
        store.prepare_level_room_encounter(gs, room, {"enemy_weights": {}}, "x")      # prepared already: no event
        empty = types.SimpleNamespace(prepared_enemies=None, event="rest_event.event_01")
        store.prepare_level_room_encounter(gs, empty, None, "x")
        self.assertEqual(len(got), 1)

    def test_events_change_nothing_unlistened(self):
        k, store = self.fight()
        e = self.fighter(store, DEF=0.5)
        k["scmk"].register("A").on("battle_start", lambda x: None)
        for ev in ("hero_hit", "hero_skill", "enemy_lewd_attack", "enemies_made"):
            k["_scmk_ev_install"](ev)
        r = store.resolve_hero_attack(store, e, (100, 0, 50, 150), self.intent("heavy", "battle_mighty_blow"))
        self.assertEqual((r.hit, r.damage), (True, 50))
        self.assertEqual(store.resolve_secondary_damage(e, 50), (e, 25))
        store.LEWD_RESULT = ("mouth", "soft_lewd_attack", "x")
        self.assertEqual(store.resolve_enemy_lewd_action(e, store, "battle", 1), ("mouth", "soft_lewd_attack", "x"))
        gs = types.SimpleNamespace(level=types.SimpleNamespace(location=types.SimpleNamespace(key="landingbay")))
        room = types.SimpleNamespace(prepared_enemies=None, event="e")
        store.prepare_level_room_encounter(gs, room, {}, "x")
        before = room.prepared_enemies
        store.prepare_level_room_encounter(gs, room, {}, "x")
        self.assertIs(room.prepared_enemies, before)

    def test_missing_game_names(self):
        k, store = self.kit(with_manager=False)
        m = k["scmk"].register("A")
        m.on("sex_start", lambda e: None)
        self.assertEqual(len(m.warnings), 1)
        names = [n for kind, n, _ in k["scmk_game_check"]() if kind == "function"]
        self.assertIn("EventManager.configure_event_scene", names)


class _GameEnemy(object):
    # the game's Enemy (models/enemy.rpy): made from a config; its card's folder by type
    def __init__(self, **kw):
        self.__dict__.update(kw)
        self.rarity = kw.get("rarity", "regular")
        self.mood, self.enemy_card_image, self.is_key_opponent = "no_mood", "1", False

    def get_portrait_image(self, mood=None):
        directory = self.enemy_type if self.rarity == "boss" else "{}_{}".format(self.enemy_type, self.enemy_card_image)
        return "images/interface/enemy_list/{}/{}.png".format(directory, mood or self.mood)


class EnemyTypes(unittest.TestCase):
    LINES = {"hit": {"en": ["Void take you!"], "ru": ["Пустота заберёт тебя!"]}}
    NAME = {"en": "Voidsman", "ru": "Пустотник"}

    def kit(self):
        k = load_kit()
        store = k["store"]
        store.main_menu = False
        store.ENDURANCE = "endurance"
        store.ENEMY_BANDIT = {"enemy_type": "bandit", "endurance": 400, "experience": 100, "hit_replica": 3,
                              "die_replica": 3, "enemy_card_image": {"1": 1, "2": 1},
                              "sex_event_pool": ["cock", "vaginal"]}
        store.ENEMY_BANDIT_PLOT = dict(store.ENEMY_BANDIT, endurance=60)
        store.ENEMY_CULTIST = {"enemy_type": "cultist", "endurance": 300, "enemy_card_image": {"1": 1}}
        store.ENEMY_FAMILY_PRESSURE = {"bandit": 1.25, "cultist": 1.35}
        store.ENEMY_PASSIVES_BY_TYPE = {"bandit": "passive_bandit"}
        store.LANDINGBAY_LEVEL_ENCOUNTERS = {
            "landingbay_event.enemies_mix": {"wave_rules": {"recipes": (("bandit", "cultist"), ("cultist",))}}}
        store.Enemy = type("Enemy", (_GameEnemy,), {})
        store.get_enemy = lambda location, enemy_config, difficulty_modifier=1, heresy_modifier=1: \
            store.Enemy(**dict(enemy_config, made_with=(difficulty_modifier, heresy_modifier)))
        store.get_fight_generation_values = lambda game_state, location=None, difficulty=None, heresy_score=None: \
            (1.2, 1.5, 3)
        store.game = types.SimpleNamespace(level=types.SimpleNamespace(
            location=types.SimpleNamespace(key="landingbay"), difficulty=3, heresy_score=50, nodes=[]))
        store.Translate = type("Translate", (_GameTranslate,), {})
        store.translation = store.Translate()
        store.translation.d.update({"replicas_bandit.die_replica_1": "Argh", "replicas_bandit.hit_replica_1": "Take that",
                                    "names.bandit": ["Scarred", "Ruthless"], "ui.enemies.type_bandit": "Bandit",
                                    "ui.enemies.bandit_tooltip": "A smuggler."})
        k["renpy"].random = types.SimpleNamespace(random=lambda: 0.5)
        k["SCMK_EVENT_STATE"]["ready"] = True
        return k, store

    def voidsman(self, k, store, **kw):
        m = k["scmk"].register("CV")
        args = dict(stats={"endurance": 600}, config={"experience": 150}, lines=self.LINES)
        args.update(kw)
        return m, m.enemy_type("voidsman", "bandit", self.NAME, **args)

    def test_type_from_like(self):
        k, store = self.kit()
        m, c = self.voidsman(k, store)
        self.assertEqual((c["enemy_type"], c["endurance"], c["experience"]), ("voidsman", 600, 150))
        self.assertEqual(c["sex_event_pool"], store.ENEMY_BANDIT["sex_event_pool"])
        self.assertEqual(c["enemy_card_image"], {"1": 1, "2": 1})
        self.assertEqual(c["hit_replica"], 1)                      # the mod's own lines: as many as it has
        self.assertEqual(c["die_replica"], 3)                      # the bandit's
        self.assertEqual(store.ENEMY_BANDIT["enemy_type"], "bandit")   # the game's own untouched
        self.assertIn("voidsman", k["SCMK_ENEMY_TYPES"])

    def test_like_unknown_is_none(self):
        k, store = self.kit()
        m = k["scmk"].register("CV")
        self.assertIsNone(m.enemy_type("voidsman", "pirate", self.NAME))
        self.assertIsNone(m.enemy_type("bandit", "cultist", self.NAME))      # a game type's own key
        self.assertTrue(m.warnings)
        self.assertNotIn("voidsman", k["SCMK_ENEMY_TYPES"])

    def test_portrait_from_like(self):
        k, store = self.kit()
        m, c = self.voidsman(k, store)
        e = store.get_enemy(None, c)
        self.assertEqual(e.get_portrait_image("horny"), "images/interface/enemy_list/bandit_1/horny.png")
        self.assertEqual(e._scmk_like, "bandit")
        b = store.get_enemy(None, store.ENEMY_BANDIT)
        self.assertEqual(b.get_portrait_image(), "images/interface/enemy_list/bandit_1/no_mood.png")
        self.assertFalse(hasattr(b, "_scmk_like"))

    def test_texts_from_like_and_own(self):
        k, store = self.kit()
        self.voidsman(k, store)
        tr = store.translation
        store.persistent.translation = "ru"
        self.assertEqual(tr.get_value("replicas_voidsman.hit_replica_1"), {"text": "Пустота заберёт тебя!"})  # the game's template
        self.assertEqual(tr.get_value("replicas_voidsman.die_replica_1"), "Argh")
        self.assertEqual(tr.get_value("ui.enemies.type_voidsman"), "Пустотник")
        self.assertEqual(tr.get_value("names.voidsman"), ["Scarred", "Ruthless"])
        self.assertEqual(tr.get_value("ui.enemies.voidsman_tooltip"), "A smuggler.")
        store.persistent.translation = "de"                                # no German: English
        self.assertEqual(tr.get_value("ui.enemies.type_voidsman"), "Voidsman")
        self.assertEqual(tr.get_value("replicas_robber.hit_replica_1"), "Translation not found")
        k["_scmk_game_text_add"]("perks.x_text", {"en": "X", "de": "Ix"})
        self.assertEqual(tr.get_value("perks.x_text"), "Ix")

    def test_pressure_and_recipes(self):
        k, store = self.kit()
        self.voidsman(k, store)
        self.assertEqual(store.ENEMY_FAMILY_PRESSURE["voidsman"], 1.25)
        self.assertEqual(store.ENEMY_PASSIVES_BY_TYPE["voidsman"], "passive_bandit")
        recipes = store.LANDINGBAY_LEVEL_ENCOUNTERS["landingbay_event.enemies_mix"]["wave_rules"]["recipes"]
        self.assertIn("voidsman", recipes[0])
        self.assertNotIn("voidsman", recipes[1])

    def made(self, k, store, location, enemies):
        e = k["scmk"].emit("enemies_made", enemies=enemies, room=None, location=location, encounter="x", config={})
        return e.enemies

    def test_appears_replaces_with_chance(self):
        k, store = self.kit()
        state = {"on": True}
        self.voidsman(k, store, appears={"landingbay": 1.0}, when=lambda: state["on"])
        boss = store.Enemy(enemy_type="boss_1", rarity="boss")
        out = self.made(k, store, "landingbay", [store.Enemy(enemy_type="bandit"), store.Enemy(enemy_type="cultist"),
                                                 boss])
        self.assertEqual([e.enemy_type for e in out], ["voidsman", "voidsman", "boss_1"])
        self.assertEqual(out[0].made_with, (1.2, 1.5))                   # the level's difficulty and heresy
        state["on"] = False
        out = self.made(k, store, "landingbay", [store.Enemy(enemy_type="bandit")])
        self.assertEqual([e.enemy_type for e in out], ["bandit"])
        state["on"] = True
        out = self.made(k, store, "underdecks", [store.Enemy(enemy_type="bandit")])
        self.assertEqual([e.enemy_type for e in out], ["bandit"])
        k2, store2 = self.kit()
        self.voidsman(k2, store2, appears={"landingbay": 0.0})
        out = self.made(k2, store2, "landingbay", [store2.Enemy(enemy_type="bandit")])
        self.assertEqual([e.enemy_type for e in out], ["bandit"])

    def test_unknown_type_loads_with_like_lines(self):
        # final review I1: a type with more lines than its like: back as the like, it counts the like's lines
        k, store = self.kit()
        five = {"hit": {"en": ["a", "b", "c", "d", "e"]}}
        m, c = self.voidsman(k, store, lines=five)
        self.assertEqual(c["hit_replica"], 5)
        v = store.get_enemy(None, c)
        v.hit_replica = 5                                       # the game's Enemy keeps each count as an attribute
        store.event_manager = types.SimpleNamespace(enemies={"a": v}, enemies_list=[])
        del k["SCMK_ENEMY_TYPES"]["voidsman"]
        for cb in k["config"].after_load_callbacks:
            cb()
        self.assertEqual((v.enemy_type, v.hit_replica, v.die_replica), ("bandit", 3, 3))

    def test_unknown_type_loads_as_like(self):
        # Review Focus 1: a save with Voidsmen, loaded with their mod gone: they are bandits
        k, store = self.kit()
        m, c = self.voidsman(k, store)
        v1, v2 = store.get_enemy(None, c), store.get_enemy(None, c)
        room = types.SimpleNamespace(prepared_enemies=(v1, store.Enemy(enemy_type="bandit")))
        store.game.level.nodes = [types.SimpleNamespace(rooms=[room])]
        store.event_manager = types.SimpleNamespace(enemies={"a": v2}, enemies_list=[])
        for cb in k["config"].after_load_callbacks:
            cb()
        self.assertEqual(v1.enemy_type, "voidsman")                       # still registered: stays
        del k["SCMK_ENEMY_TYPES"]["voidsman"]                             # the mod gone
        for cb in k["config"].after_load_callbacks:
            cb()
        self.assertEqual((v1.enemy_type, v2.enemy_type), ("bandit", "bandit"))


class _GameStatus(object):
    # the game's Status (models/status.rpy): equal by key
    def __init__(self, key, icon, stats, duration, is_infinite=False, status_label="", time_for_calc="pre",
                 group=None, tags=None):
        self.key, self.icon, self.stats, self.duration = key, icon, stats, duration
        self.is_infinite, self.status_label, self.time_for_calc = is_infinite, status_label, time_for_calc
        self.group, self.tags = group, tags or []

    def __eq__(self, other):
        return self.key == other.key

    def __hash__(self):
        return hash(self.key)

    def abbreviation(self, translation):
        value = translation.get_value("ui.statuses.{}_abbreviation".format(self.key))
        return "" if value == "Translation not found" else value


class _GameStatusInterface(object):
    def calculate_status_effects(self):
        totals = {}
        for s in self.statuses:
            for stat, value in s.stats.items():
                totals[stat] = totals.get(stat, 0) + value
        self.status_effects = totals

    # the game's StatusInterface: apply keeps a status already on as it is, a tick counts down at its own time
    def remove_status(self, status):
        if status in self.statuses:
            self.statuses.remove(status)

    def get_status(self, key):
        return next((s for s in self.statuses if s.key == key), None)

    def check_status(self, time_for_calc="pre"):
        keep = []
        for s in self.statuses:
            if s.is_infinite or s.time_for_calc != time_for_calc:
                keep.append(s)
            else:
                s.duration -= 1
                if s.duration > 0:
                    keep.append(s)
        self.statuses = keep

    def get_status_label(self):
        for s in self.statuses:
            if s.status_label:
                return s.status_label

    def apply_status(self, status):
        on = self.get_status(status.key)
        if on is not None:
            return on
        for s in list(self.statuses):
            if status.group and status.group == s.group:
                self.remove_status(s)
        on = copy.copy(status)
        on.tags = list(status.tags)
        self.statuses.append(on)
        return on


class _GameTranslate(object):
    def __init__(self):
        self.d = {"ui.statuses.stun": "Stunned"}

    def get_value(self, key, rand=False):
        return self.d.get(key, "Translation not found")


class Statuses(unittest.TestCase):
    def kit(self, files=None, game=True):
        k = load_kit(files=files)
        store = k["store"]
        if game:
            # fresh classes for each test: the kit hooks their methods
            store.Status = _GameStatus
            store.StatusInterface = type("StatusInterface", (_GameStatusInterface,), {})
            store.Translate = type("Translate", (_GameTranslate,), {})
            store.translation = store.Translate()
            store.PRE_ACTION_CALC, store.POST_ACTION_CALC = "pre", "post"
            Hero = type("Hero", (store.StatusInterface,), {})
            store.Hero = Hero
            store.hero = Hero()
            store.hero.statuses = []
        return k, store

    def tick(self, who):
        # one turn of the heroine: the game ticks "post", then "pre" (main_event.before_hero_action)
        who.check_status("post")
        who.check_status("pre")

    def test_give_refreshes_unlike_the_game(self):
        k, store = self.kit()
        m = k["scmk"].register("A")
        calm = m.status("calm", icon="debuff", duration=3)
        status = k["scmk"].status
        on = status.give("hero", calm)
        self.assertEqual(on.duration, 3)
        self.tick(store.hero)
        self.tick(store.hero)
        self.assertEqual(store.hero.get_status("calm").duration, 1)
        status.give("hero", calm)                                    # refresh=True: back to 3
        self.assertEqual(store.hero.get_status("calm").duration, 3)
        self.tick(store.hero)
        self.tick(store.hero)
        status.give("hero", calm, refresh=False)                     # the game's way: stays at 1
        self.assertEqual(store.hero.get_status("calm").duration, 1)
        self.assertEqual(len(store.hero.statuses), 1)

    def test_every_turn_does_not_skip_the_turn(self):
        k, store = self.kit()
        m = k["scmk"].register("A")
        seen = []
        calm = m.status("calm", icon="debuff", duration=3, every_turn=lambda e: seen.append((e.who, e.turns_left, e.hero)))
        k["scmk"].status.give("hero", calm)
        for _ in range(5):
            self.tick(store.hero)
        self.assertEqual(seen, [(store.hero, 3, True), (store.hero, 2, True), (store.hero, 1, True)])
        self.assertFalse(k["scmk"].status.has("hero", "calm"))
        k["scmk"].status.give("hero", calm)
        self.assertIsNone(store.hero.get_status_label())             # her turn goes on
        dazed = m.status("dazed", icon="stun", duration=1, skips_turn=True)
        k["scmk"].status.give("hero", dazed)
        self.assertEqual(store.hero.get_status_label(), k["SCMK_STATUS_SKIP_LABEL"])   # the game's own skip

    def test_take_has_and_group(self):
        k, store = self.kit()
        m = k["scmk"].register("A")
        status = k["scmk"].status
        hot = m.status("hot", icon="buff", duration=2, group="mood")
        cold = m.status("cold", icon="debuff", duration=2, group="mood")
        enemy = store.StatusInterface()
        enemy.statuses = []
        status.give(enemy, hot)
        self.assertTrue(status.has(enemy, "hot"))
        status.give(enemy, cold)                                     # same group: replaces it
        self.assertEqual([s.key for s in enemy.statuses], ["cold"])
        self.assertTrue(status.take(enemy, "cold"))
        self.assertFalse(status.take(enemy, "cold"))
        self.assertFalse(status.has(enemy, "cold"))
        self.assertFalse(status.has("hero", "stun"))                 # works for the game's own keys too

    def test_every_turn_error(self):
        k, store = self.kit()
        m = k["scmk"].register("A")

        def bad(e):
            raise ValueError("oops")
        calm = m.status("calm", icon="debuff", duration=3, every_turn=bad)
        k["scmk"].status.give("hero", calm)
        self.tick(store.hero)
        self.tick(store.hero)
        self.assertEqual(len(m.warnings), 1)
        self.assertTrue(k["scmk"].status.has("hero", "calm"))

    def test_texts_and_icon(self):
        k, store = self.kit(files={"assets/A/calm.png": b"png", "images/interface/status/defence.png": b"png"})
        m = k["scmk"].register("A")
        m.add_text({"en": {"status.calm": "Calm", "status.calm_abbreviation": "CA", "status.warm": "Warm"}})
        calm = m.status("calm", icon=m.asset("calm.png"), duration=3)
        m.status("warm", icon="buff", duration=3)
        self.assertEqual(store.translation.get_value("ui.statuses.calm"), "Calm")
        self.assertEqual(store.translation.get_value("ui.statuses.calm_abbreviation"), "CA")
        self.assertEqual(store.translation.get_value("ui.statuses.warm_abbreviation"), "Translation not found")
        self.assertEqual(store.translation.get_value("ui.statuses.stun"), "Stunned")
        self.assertEqual(calm.icon, "scmk_A_calm")
        game_path = "images/interface/status/scmk_A_calm.png"
        self.assertEqual(k["config"].file_open_callback(game_path).read(), b"png")
        self.assertTrue(k["config"].loadable_callback(game_path))
        self.assertEqual(m.status("cool", icon="defence", duration=3).icon, "defence")    # one of the game's icons
        self.assertEqual(m.status("odd", icon="nope", duration=3).icon, "debuff")       # not one: never a missing file

    def test_duplicate_key_and_missing_game(self):
        k, store = self.kit()
        a, b = k["scmk"].register("A"), k["scmk"].register("B")
        self.assertIsNotNone(a.status("calm", icon="debuff", duration=3))
        self.assertIsNone(b.status("calm", icon="debuff", duration=3))
        self.assertEqual(len(b.warnings), 1)
        k2, store2 = self.kit(game=False)
        c = k2["scmk"].register("C")
        self.assertIsNone(c.status("calm", icon="debuff", duration=3))
        self.assertEqual(len(c.warnings), 1)
        self.assertFalse(k2["scmk"].status.give("hero", "calm"))
        self.assertIn("Status", [n for kind, n, _ in k2["scmk_game_check"]() if kind == "function"])

    def test_a_save_from_a_mod_that_is_gone(self):
        # its statuses come off when the save loads (their icons and texts went with the mod)
        k, store = self.kit()
        m = k["scmk"].register("A")
        k["scmk"].status.give("hero", m.status("calm", icon="debuff", duration=3))
        store.hero.statuses.append(_GameStatus("gone", "scmk_Gone_gone", {}, 2, tags=["scmk:Gone"]))
        store.hero.statuses.append(_GameStatus("stun", "stun", {}, 1))
        for cb in k["config"].after_load_callbacks:
            cb()
        self.assertEqual(sorted(s.key for s in store.hero.statuses), ["calm", "stun"])

    def test_a_save_from_a_mod_that_is_gone_rooms_too(self):
        # 1.1.5: enemies waiting in an expedition's rooms carry statuses too
        k, store = self.kit()
        enemy = store.StatusInterface()
        enemy.statuses = [_GameStatus("gone", "defence", {"_defence_modifier": 0.2}, 1, tags=["scmk:Gone"]),
                          _GameStatus("stun", "stun", {}, 1)]
        room = types.SimpleNamespace(prepared_enemies=(enemy,))
        store.game = types.SimpleNamespace(level=types.SimpleNamespace(nodes=[types.SimpleNamespace(rooms=[room])]))
        for cb in k["config"].after_load_callbacks:
            cb()
        self.assertEqual([s.key for s in enemy.statuses], ["stun"])

    # ---- 1.1.5: a status's stat while it lasts, and a number on its icon ----
    def test_set_stat_and_number(self):
        k, store = self.kit()
        m = k["scmk"].register("A")
        armour = m.status("a_armour", icon="defence", duration=1, stats={"_defence_modifier": 0.2}, infinite=True)
        on = k["scmk"].status.give("hero", armour)
        store.hero.calculate_status_effects()
        self.assertEqual(store.hero.status_effects["_defence_modifier"], 0.2)
        self.assertTrue(k["scmk"].status.set_stat("hero", "a_armour", "_defence_modifier", 0.1, number=12))
        self.assertEqual(store.hero.status_effects["_defence_modifier"], 0.1)
        self.assertEqual(armour.stats["_defence_modifier"], 0.2)                # the status itself untouched
        self.assertEqual(on.abbreviation(store.translation), "12")
        self.assertTrue(k["scmk"].status.set_stat("hero", "a_armour", "_defence_modifier", 0.0, number=None))
        self.assertEqual(on.abbreviation(store.translation), "")                 # no number: its own text (none)

    def test_number_shown_after_a_load(self):
        # minor M5: a saved status with a number shows it after a load, before any set_stat
        k, store = self.kit()
        m = k["scmk"].register("A")
        m.status("a_armour", icon="defence", duration=1, infinite=True)
        loaded = _GameStatus("a_armour", "defence", {}, 1, is_infinite=True)
        loaded._scmk_number = 12
        self.assertEqual(loaded.abbreviation(store.translation), "12")

    def test_set_stat_missing_status(self):
        k, store = self.kit()
        k["scmk"].register("A").status("a_armour", icon="defence", duration=1, infinite=True)
        self.assertFalse(k["scmk"].status.set_stat("hero", "a_armour", "_defence_modifier", 0.1))


class SpriteStage(unittest.TestCase):
    def kit(self):
        k = load_kit()
        store = k["store"]

        class SpriteInterface(object):
            def get_corruption_sprite_stage(self):
                c = self.corruption
                return 25 if c <= 25 else 50 if c <= 50 else 75 if c <= 70 else 100

        store.SpriteInterface = SpriteInterface
        store.hero = type("Hero", (SpriteInterface,), {})()
        store.hero.corruption = 30
        return k, store

    def test_stage_from_mod(self):
        k, store = self.kit()
        self.assertEqual(store.hero.get_corruption_sprite_stage(), 50)
        m = k["scmk"].register("A")
        say = {"stage": None}
        seen = []

        def mine(stage):
            seen.append(stage)
            return say["stage"]

        self.assertTrue(m.sprite_stage(mine))
        self.assertEqual(store.hero.get_corruption_sprite_stage(), 50)          # None: no say
        say["stage"] = 100
        self.assertEqual(store.hero.get_corruption_sprite_stage(), 100)
        self.assertEqual(seen[-1], 50)                                          # it is told the game's stage
        say["stage"] = 33                                                       # not a stage: ignored
        self.assertEqual(store.hero.get_corruption_sprite_stage(), 50)
        say["stage"] = 100
        m.enabled = False
        self.assertEqual(store.hero.get_corruption_sprite_stage(), 50)


class _GameSkill(object):
    # the game's Skill (models/skill.rpy), the parts the kit uses
    def __init__(self, **kw):
        self.action = [None]
        self.key = kw.get("key", "")
        self.label = kw.get("label", "")
        self.return_menu_id = kw.get("return_menu_id", 0)
        self.cost = kw.get("cost", 0)
        self.cost_type = kw.get("cost_type", "stamina")
        self.target_type = kw.get("target_type", "none")
        self.condition = kw.get("condition", None)
        self.contexts = tuple(kw.get("contexts") or ())
        self.attack = kw.get("attack")
        self.include_arousal = kw.get("include_arousal", False)

    def __eq__(self, other):
        return isinstance(other, _GameSkill) and self.key == other.key

    def __hash__(self):
        return hash(self.key)

    def check_available(self, hero_object, event_manager=None):
        return (getattr(hero_object, self.cost_type, 0) >= self.cost
                and (self.condition is None or self.condition(hero_object, event_manager)))

    def bind_action(self, manage_label="main_event.manage_turn", action=None):
        self.action = action or [("SetVariable", "event_manager.skill", self), ("Call", manage_label)]
        return self


class Skills(unittest.TestCase):
    def kit(self, files=None):
        k = load_kit(files=files)
        store = k["store"]
        store.Skill = type("Skill", (_GameSkill,), {})          # fresh for each test: the kit hooks it
        store.Translate = type("Translate", (_GameTranslate,), {})
        store.translation = store.Translate()
        store.STAMINA_LABEL, store.ENERGY_LABEL, store.WILLPOWER_LABEL, store.MOMENTUM_LABEL = \
            "stamina", "energy", "willpower", "momentum"
        store.SKILL_TARGET_NONE, store.SKILL_TARGET_CURRENT_ENEMY = "none", "current_enemy"
        store.MAIN_MENU_ID, store.BATTLE_LABEL, store.DOWN_LABEL = 0, "battle", "down"
        store.BATTLE_ANIMATION_DURATION = 0.8
        store.supress_desire_skill = store.Skill(key="supress_desire", contexts=("battle",), label="x").bind_action()
        store.get_basic_willpower_skills = lambda source: [store.supress_desire_skill] if source == "battle" else []
        store.get_basic_stamina_skills = lambda: []
        store.hero = types.SimpleNamespace(willpower=100, stamina=100)
        enemy = types.SimpleNamespace(arousal=40)
        store.event_manager = types.SimpleNamespace(skill=None, enemies={1: enemy}, get_current_enemy=lambda: enemy)
        store.main_menu, store.game = False, types.SimpleNamespace(day=1)
        store.SCMK_SKILLS = k["SCMK_SKILLS"]                    # in the game the kit's names are in the store
        return k, store

    def test_made_bound_and_in_the_menu(self):
        k, store = self.kit()
        m = k["scmk"].register("A")
        calming = m.skill("a_calming", menu="willpower", cost=30, cost_type="willpower", target="enemy",
                          run=lambda e: None)
        self.assertNotEqual(calming.action, [None])
        self.assertEqual(calming.label, k["SCMK_SKILL_LABEL"])
        self.assertEqual(calming.contexts, ("battle",))
        for _ in range(2):                                       # the game builds the menu again each turn
            keys = [s.key for s in store.get_basic_willpower_skills("battle")]
            self.assertEqual(keys, ["supress_desire", "a_calming"])
        self.assertEqual(store.get_basic_willpower_skills("down"), [])      # battles only in 0.6
        self.assertEqual(store.get_basic_stamina_skills(), [])
        jab = m.skill("a_jab", menu="stamina", cost=10, cost_type="stamina", target="enemy", run=lambda e: None)
        self.assertEqual(store.get_basic_stamina_skills(), [jab])

    # ---- 1.1.5: skills that are attacks ----
    def attack_kit(self):
        k, store = self.kit()
        store.ATTACK_KIND_LIGHT, store.ATTACK_KIND_HEAVY, store.ATTACK_KIND_MASS, store.ATTACK_KIND_COUNTER = \
            "light", "heavy", "mass", "counter"
        store.AttackSpec = lambda kind, message_key, traits=(), cruelty_weight=0.0, charge_momentum=True: \
            types.SimpleNamespace(kind=kind, message_key=message_key, traits=tuple(traits))
        store.asked = []

        def heavy_attack(attack_damage_multiplier=1):
            store.asked.append(attack_damage_multiplier)
            return (100, 5, 50, 150)

        store.hero.heavy_attack = heavy_attack
        return k, store

    def test_attack_skill_builds_spec(self):
        k, store = self.attack_kit()
        m = k["scmk"].register("A")
        s = m.skill("a_sunder", menu="stamina", cost=110, cost_type="stamina", target="enemy", run=lambda e: None,
                    attack={"kind": "heavy", "multiplier": 0.4, "traits": ("punishment",)})
        self.assertEqual(s.label, "scmk_skill_attack")
        self.assertEqual((s.attack.kind, s.attack.traits), ("heavy", ("punishment",)))
        self.assertEqual(s.attack.message_key, "skill.a_sunder_text")
        self.assertIn(s, store.get_basic_stamina_skills())

    def test_attack_skill_values(self):
        k, store = self.attack_kit()
        m = k["scmk"].register("A")
        got = []
        s = m.skill("a_sunder", menu="stamina", cost=110, cost_type="stamina", target="enemy", run=got.append,
                    attack={"kind": "heavy", "multiplier": 0.4, "accuracy": 0.1})
        store.event_manager.skill = s
        self.assertEqual(k["scmk_skill_attack_kind"](), "heavy")
        self.assertEqual(k["scmk_skill_attack_values"](), (100, 5, 55, 150))     # accuracy 10% better
        self.assertEqual(store.asked, [0.4])
        res = types.SimpleNamespace(hit=True, damage=40)
        k["scmk_skill_run_now"](res)
        self.assertIs(got[0].resolution, res)
        store.event_manager.skill = store.supress_desire_skill                  # not a mod's attack: nothing
        self.assertIsNone(k["scmk_skill_attack_kind"]())

    def test_attack_kind_checked(self):
        k, store = self.attack_kit()
        m = k["scmk"].register("A")
        for kind in ("counter", "x"):
            self.assertIsNone(m.skill("a_" + kind, menu="stamina", cost=1, cost_type="stamina", target="enemy",
                                      run=lambda e: None, attack={"kind": kind, "multiplier": 1.0}))
        self.assertEqual(len(m.warnings), 1)                     # the same warning once
        self.assertIsNone(m.skill("a_y", menu="stamina", cost=1, cost_type="stamina", target="none",
                                  run=lambda e: None, attack={"kind": "heavy", "multiplier": 1.0}))

    def test_attack_skill_cost_follows_arousal(self):
        # minor M2: an attack skill's cost follows her arousal as the game's own attacks do (include_arousal)
        k, store = self.attack_kit()
        m = k["scmk"].register("A")
        s = m.skill("a_hit", menu="stamina", cost=110, cost_type="stamina", target="enemy", run=lambda e: None,
                    attack={"kind": "heavy", "multiplier": 0.4})
        self.assertTrue(s.include_arousal)
        p = m.skill("a_word", menu="stamina", cost=10, cost_type="stamina", target="enemy", run=lambda e: None)
        self.assertFalse(p.include_arousal)
        q = m.skill("a_word2", menu="stamina", cost=10, cost_type="stamina", target="enemy", run=lambda e: None,
                    include_arousal=True)
        self.assertTrue(q.include_arousal)

    def test_plain_skill_unchanged(self):
        k, store = self.attack_kit()
        m = k["scmk"].register("A")
        s = m.skill("a_jab", menu="stamina", cost=10, cost_type="stamina", target="enemy", run=lambda e: None)
        self.assertEqual(s.label, "scmk_skill_run")
        self.assertIsNone(s.attack)

    def test_duplicate_key_is_a_warning_not_a_dead_game(self):
        k, store = self.kit()
        a, b = k["scmk"].register("A"), k["scmk"].register("B")
        self.assertIsNotNone(a.skill("calming", menu="willpower", cost=30, cost_type="willpower", target="none", run=lambda e: None))
        self.assertIsNone(b.skill("calming", menu="willpower", cost=30, cost_type="willpower", target="none", run=lambda e: None))
        self.assertIsNone(b.skill("supress_desire", menu="willpower", cost=1, cost_type="willpower", target="none", run=lambda e: None))
        self.assertEqual(len(b.warnings), 2)
        # what the game's init 100 scan would find: one Skill for each key
        found = [v for v in k["_scmk_skill_reachable"]() if v.key == "calming"]
        self.assertEqual(len(found), 1)
        self.assertIsNone(b.skill("x", menu="energy", cost=1, cost_type="willpower", target="none", run=lambda e: None))

    def test_run_error(self):
        k, store = self.kit()
        m = k["scmk"].register("A")

        def bad(e):
            raise ValueError("oops")
        s = m.skill("a_bad", menu="willpower", cost=1, cost_type="willpower", target="none", run=bad)
        store.event_manager.skill = s
        self.assertEqual(k["scmk_skill_run_now"](), [])           # no exception: the turn goes on
        self.assertEqual(len(m.warnings), 1)

    def test_run_message_and_cutin(self):
        k, store = self.kit(files={"assets/A/cutin.png": b"png", "assets/A/icon.png": b"png"})
        m = k["scmk"].register("A")
        seen = []

        def calm(e):
            seen.append((e.hero, e.enemy, e.skill.key))
            e.message("It calms down.")
        s = m.skill("a_calm", menu="willpower", cost=1, cost_type="willpower", target="enemy", run=calm,
                    cutin=m.asset("cutin.png"), icon=m.asset("icon.png"))
        store.event_manager.skill = s
        self.assertEqual(k["scmk_skill_cutin"](), "assets/A/cutin.png")
        self.assertEqual(k["scmk_skill_run_now"](), ["It calms down."])
        self.assertEqual(seen, [(store.hero, store.event_manager.get_current_enemy(), "a_calm")])
        self.assertTrue(k["config"].loadable_callback("images/interface/skills/a_calm.png"))
        store.event_manager.skill = store.supress_desire_skill            # not a mod's: nothing
        self.assertIsNone(k["scmk_skill_cutin"]())

    def test_condition_and_cost_mapping(self):
        k, store = self.kit()
        m = k["scmk"].register("A")
        state = {"ok": True}
        s = m.skill("a_cond", menu="willpower", cost=30, cost_type="momentum", target="none", run=lambda e: None,
                    condition=lambda hero, em: state["ok"])
        self.assertEqual((s.cost_type, s.target_type, s.return_menu_id), ("momentum", "none", 0))
        store.hero.momentum = 50
        self.assertTrue(s.check_available(store.hero, store.event_manager))
        state["ok"] = False
        self.assertFalse(s.check_available(store.hero, store.event_manager))
        self.assertIsNone(s.condition)                    # kept out of the Skill, so saves never hold a mod's function
        self.assertIsNone(m.skill("a_x", menu="willpower", cost=1, cost_type="gold", target="none", run=lambda e: None))

    def test_texts(self):
        k, store = self.kit()
        m = k["scmk"].register("A")
        m.add_text({"en": {"skill.a_calm_text": "Calming Word", "skill.a_calm_tooltip": "Calms the enemy."}})
        m.skill("a_calm", menu="willpower", cost=1, cost_type="willpower", target="none", run=lambda e: None)
        self.assertEqual(store.translation.get_value("skill.a_calm_text"), "Calming Word")
        self.assertEqual(store.translation.get_value("skill.a_calm_tooltip"), "Calms the enemy.")
        self.assertEqual(store.translation.get_value("skill.a_calm_tooltip_alt"), "Calms the enemy.")
        self.assertEqual(store.translation.get_value("skill.other_text"), "Translation not found")


class _GamePerk(object):
    # the game's Perk (models/perk.rpy), the parts the kit uses
    def __init__(self, key, icon, stats, required=None, price=0, **kw):
        self.key, self.icon, self.stats, self.required, self.price = key, icon, stats, list(required or []), price


class _GameTree(object):
    # the game's GeneratedPerkTree (gui/perk_upgrade.rpy)
    def __init__(self, perks, min_size=(1600, 920), layout="vertical", small_perk_keys=None, template=None,
                 rank_labels=None):
        self.perks, self.layout, self.rank_labels = list(perks), layout, dict(rank_labels or {})


class PerkSets(unittest.TestCase):
    TITLE = {"en": "Armour Breaker", "de": "Rüstungsbrecher"}
    HELP = {"en": "Strips more armour.\n\n• +25% armour stripping", "de": "Mehr.\n\n• +25%"}

    def kit(self):
        k = load_kit()
        store = k["store"]
        store.main_menu = False
        store.Perk, store.GeneratedPerkTree = _GamePerk, _GameTree
        store.upgrade_menu_perk_sets = {"ui.perk_upgrade.holy_set": "holy"}
        store.Translate = type("Translate", (_GameTranslate,), {})
        store.translation = store.Translate()
        return k, store

    def ranks(self, m):
        p1 = m.perk("sca_breaker_1", "defence_stance", {"_sca_breaker": 1}, 300, self.TITLE, self.HELP)
        p2 = m.perk("sca_breaker_2", "defence_stance_1", {"_sca_breaker": 1}, 450, self.TITLE, self.HELP,
                    required=[p1])
        return p1, p2

    def test_perk_built(self):
        k, store = self.kit()
        m = k["scmk"].register("SCArmour")
        p1, p2 = self.ranks(m)
        self.assertEqual((p1.key, p1.icon, p1.stats, p1.price, p1.required),
                         ("sca_breaker_1", "defence_stance", {"_sca_breaker": 1}, 300, []))
        self.assertIsNone(m.perk("sca_breaker_1", "x", {}, 1, self.TITLE, self.HELP))      # the key is taken

    def test_perk_texts(self):
        k, store = self.kit()
        m = k["scmk"].register("SCArmour")
        self.ranks(m)
        store.persistent.translation = "de"
        tr = store.translation
        self.assertEqual(tr.get_value("perks.sca_breaker_1_description"), "Rüstungsbrecher")    # its name
        self.assertEqual(tr.get_value("perks.sca_breaker_1_text"), "Mehr.\n\n• +25%")            # its text
        m.perk("sca_mend_1", "breathe", {}, 400, lambda: m.text("mend", "Mending"), lambda: "Help")   # a function:
        self.assertEqual(tr.get_value("perks.sca_mend_1_description"), "Mending")               # asked each time
        m.add_text({"de": {"mend": "Flicken"}})
        self.assertEqual(tr.get_value("perks.sca_mend_1_description"), "Flicken")

    def test_perk_set_tab(self):
        k, store = self.kit()
        m = k["scmk"].register("SCArmour")
        p1, p2 = self.ranks(m)
        tree = m.perk_set("sca_armour", "images/interface/church/perks/holy.png", {"en": "Armour"}, [p1, p2])
        self.assertEqual(tree.perks, [p1, p2])
        self.assertEqual(store.upgrade_menu_perk_sets, {"ui.perk_upgrade.holy_set": "holy"})       # untouched
        a = [x for x in k["SCMK_ATTACH"] if x.game_screen == "perk_upgrade_menu"]
        self.assertEqual(len(a), 1)
        self.assertEqual(store.translation.get_value("ui.perk_upgrade.scmk_sca_armour"), "Armour")
        menu = types.SimpleNamespace(scope={"selected_perk_set": [], "selected_perk_label": ""})
        k["renpy"].get_screen = lambda name: menu if name == "perk_upgrade_menu" else None
        k["scmk_perk_set_open"]("sca_armour")
        self.assertIs(menu.scope["selected_perk_set"], tree)
        self.assertEqual(menu.scope["selected_perk_label"], "ui.perk_upgrade.scmk_sca_armour")
        # the tab screen's loop goes into a save while the skill page is shown: plain values only, no mod (a player's
        # save failed on "Can't get local object '_scmk_game_page.<locals>.<lambda>'", 2026-12-09)
        tabs = k["scmk_perk_sets_on"]()
        self.assertEqual(tabs, [("sca_armour", "images/interface/church/perks/holy.png", "ui.perk_upgrade.scmk_sca_armour")])
        pickle.dumps(tabs)
        m.enabled = False
        self.assertEqual(k["scmk_perk_sets_on"](), [])

    def test_gone_mods_perks_come_off_at_load(self):
        # minor M12: a removed mod's perks leave her perks at a load, and their stats with them
        k, store = self.kit()
        m = k["scmk"].register("SCArmour")
        p1, p2 = self.ranks(m)

        class Hero(object):
            def __init__(self):
                self.perks, self._sca_breaker = [], 0

            def remove_perk(self, perk):
                self.perks.remove(perk)
                for key, value in perk.stats.items():
                    setattr(self, key, getattr(self, key, 0) - value)

        store.hero = Hero()
        game_perk = _GamePerk("breathe_0", "breathe", {})
        store.hero.perks = [game_perk, p1, p2]
        store.hero._sca_breaker = 2
        for cb in k["config"].after_load_callbacks:
            cb()
        self.assertEqual(len(store.hero.perks), 3)                     # its mod still there: kept
        k["SCMK_PERKS"].clear()                                         # the mod gone
        m.enabled = False                                               # only switched off: kept for later
        for cb in k["config"].after_load_callbacks:
            cb()
        self.assertEqual(len(store.hero.perks), 3)
        m.enabled = True
        for cb in k["config"].after_load_callbacks:
            cb()
        self.assertEqual(store.hero.perks, [game_perk])
        self.assertEqual(store.hero._sca_breaker, 0)

    def test_ranks_chain(self):
        k, store = self.kit()
        m = k["scmk"].register("SCArmour")
        p1, p2 = self.ranks(m)
        p3 = m.perk("sca_breaker_3", "defence_stance_2", {"_sca_breaker": 1}, 600, self.TITLE, self.HELP, required=[p2])
        solo = m.perk("sca_mend_1", "breathe", {"_sca_mending": 1}, 300, self.TITLE, self.HELP)
        self.assertEqual(p2.required, ["sca_breaker_1"])              # the game keeps keys
        tree = m.perk_set("sca_armour", "images/interface/church/perks/holy.png", {"en": "Armour"},
                          [p1, p2, p3, solo])
        self.assertEqual(tree.rank_labels, {"sca_breaker_1": "I", "sca_breaker_2": "II", "sca_breaker_3": "III"})


class CalmingWord(unittest.TestCase):
    # examples/CalmingWord: a skill with a cut-in and a condition, a status with every_turn, stats and battle_end
    def test_the_example(self):
        folder = os.path.join(REPO, "examples", "CalmingWord")
        files = {"assets/CalmingWord/cutin.png": b"png", "assets/CalmingWord/status_calm.png": b"png"}
        k, store = Skills().kit(files=files)
        store.Status = _GameStatus
        store.StatusInterface = type("StatusInterface", (_GameStatusInterface,), {})
        store.PRE_ACTION_CALC, store.POST_ACTION_CALC = "pre", "post"
        store.SCMK_STATUSES = k["SCMK_STATUSES"]
        hero = type("Hero", (store.StatusInterface,), {})()
        hero.statuses, hero.willpower, hero.stamina, hero.max_stamina = [], 100, 50, 58
        store.hero = hero
        enemy = store.event_manager.get_current_enemy()
        for p, code in sorted(python_blocks(os.path.join(folder, "calmingword_10.rpy"))):
            exec(compile(code, "calmingword_10.rpy", "exec"), k)
        for ev in list(k["SCMK_LISTENERS"]):
            k["_scmk_ev_install"](ev)
        cw = k["CALMINGWORD"]
        self.assertEqual(cw.warnings, [])
        skill = [s for s in store.get_basic_willpower_skills("battle") if s.key == "calmingword"][0]
        self.assertTrue(skill.check_available(hero, store.event_manager))
        store.event_manager.skill = skill
        self.assertEqual(k["scmk_skill_cutin"](), "assets/CalmingWord/cutin.png")
        lines = k["scmk_skill_run_now"]()
        self.assertEqual(enemy.arousal, 25)                           # 40 - 15
        self.assertTrue(k["scmk"].status.has("hero", "calmingword_calm"))
        self.assertEqual(len(lines), 1)
        self.assertFalse(skill.check_available(hero, store.event_manager))      # not again while Calm
        hero.check_status("post")
        self.assertEqual(hero.stamina, 55)
        hero.check_status("post")
        self.assertEqual(hero.stamina, 58)                            # never over her maximum
        store.battle_result, store.BATTLE_RESULT_WIN = "win", "win"
        k["_scmk_ev_on_label"]("location_core.battle_result", False)
        self.assertFalse(k["scmk"].status.has("hero", "calmingword_calm"))
        self.assertTrue(skill.check_available(hero, store.event_manager))
        # both languages have every text
        texts = [json.loads(_read(os.path.join(folder, "translation", lang, "mod_CalmingWord.json"), "utf-8"))
                 for lang in ("en", "ru")]
        self.assertEqual(sorted(texts[0]), sorted(texts[1]))
        for key in ("skill.calmingword_text", "skill.calmingword_tooltip", "status.calmingword_calm", "spoken"):
            self.assertIn(key, texts[0])


class FakeNoRollback(object):
    """Ren'Py's NoRollback: instances take no part in rollback (nor what only they reach)."""


class FakeRenpyObject(object):
    """renpy.object.Object (every Displayable's base): what a save keeps of it, as Ren'Py 8.5 does it."""
    __version__ = 0
    nosave = []
    after_setstate = None

    def __getstate__(self):
        rv = vars(self).copy()
        for f in self.nosave:
            if f in rv:
                del rv[f]
        rv["__version__"] = self.__version__
        return rv

    def __setstate__(self, new_dict):
        new_dict.pop("__version__", 0)
        self.__dict__.update(new_dict)
        if self.after_setstate:
            self.after_setstate()


class FakeDD(object):
    """Ren'Py's DynamicDisplayable: a function of (st, at, *args) giving (picture, redraw)."""

    def __init__(self, function, *args, **kwargs):
        self.function, self.args, self.kwargs = function, args, kwargs

    def fn(self, st, at):
        return self.function(st, at, *self.args, **self.kwargs)


class FakeTransform(object):
    """Ren'Py's Transform: a child, an optional function, and its properties (kept in .kwargs, as Ren'Py does).
    Duplicatable, as Ren'Py's: a DynamicDisplayable shows a copy of it, unless it was made unique."""
    _duplicatable = True

    def __init__(self, child=None, function=None, **kw):
        self.child, self.function, self.kwargs = child, function, kw
        for name, value in kw.items():
            setattr(self, name, value)

    def set_child(self, child):
        self.child = child

    def _unique(self):
        self._duplicatable = False


class RawFunction(object):
    """An ATL block's "function" statement."""


class RawTime(object):
    """Any other ATL statement."""


class FakeATLTransform(FakeTransform):
    def __init__(self, statements, child=None, **kw):
        super(FakeATLTransform, self).__init__(child, **kw)
        self.atl = types.SimpleNamespace(statements=statements)


class FakePosition(object):
    """Ren'Py's Position: a child and where it's placed (None everywhere: placed as the child is)."""

    def __init__(self, child, **placement):
        self.child, self.placement = child, placement

    def get_placement(self):
        p = self.placement
        return (p.get("xpos"), p.get("ypos"), p.get("xanchor"), p.get("yanchor"), p.get("xoffset", 0),
                p.get("yoffset", 0), False)


class FakeAnimation(object):
    """Ren'Py's Animation (renpy.display.anim.TransitionAnimation): pictures, their times, transitions (None)."""

    def __init__(self, images, delays, transitions=None, timebase=True):
        self.images, self.delays = images, delays
        self.transitions = transitions or [None] * len(images)
        self.anim_timebase = timebase


class FakeImageReference(object):
    def __init__(self, name):
        self.name = name


def fake_condition_switch(*args):
    pairs = list(zip(args[::2], args[1::2]))
    # the conditions here are only "True" and "False"
    return FakeDD(lambda st, at: (next(d for c, d in pairs if c == "True"), None))


def fake_display(k):
    """renpy.display's image table, DynamicDisplayable, Transform and ATLTransform (as Ren'Py names them)."""
    disp = k["renpy"].display
    disp.image = types.SimpleNamespace(images={}, ImageReference=FakeImageReference)
    disp.layout = types.SimpleNamespace(DynamicDisplayable=FakeDD, Position=FakePosition)
    disp.transform = types.SimpleNamespace(Transform=FakeTransform, ATLTransform=FakeATLTransform)
    disp.anim = types.SimpleNamespace(TransitionAnimation=FakeAnimation)
    k["Image"] = disp.im.Image
    k["ImageReference"] = FakeImageReference
    k["ConditionSwitch"] = fake_condition_switch
    k["DynamicDisplayable"] = FakeDD
    k["Transform"] = FakeTransform
    k["Matrix"] = lambda values: ("Matrix", tuple(values))


class Motion(unittest.TestCase):
    # scmk.motion: one clock per scene, frame players, a sliding layer (general, no scene names)
    def kit(self):
        k = load_kit()
        fake_display(k)
        k["Fixed"] = lambda *children, **kw: types.SimpleNamespace(children=children, **kw)
        k["AlphaMask"] = lambda child, mask: types.SimpleNamespace(child=child, mask=mask)
        now = [100.0]
        return k, k["scmk"].motion, now

    def test_tiers_monotonic(self):
        # from Light to Extreme nothing gets coarser: the grid, the bones, the rate (0 = every frame, the most) and
        # the samples (None = the keys themselves, the most)
        k, motion, now = self.kit()
        self.assertEqual(k["SCMK_TIERS"], ("light", "medium", "high", "ultra", "extreme"))
        inf = float("inf")
        rows = [motion.knobs(t) for t in k["SCMK_TIERS"]]
        for key, value in (("grid", lambda r: r["grid"]), ("shaft_grid", lambda r: r["shaft_grid"]),
                           ("max_bones", lambda r: r["max_bones"]), ("rate", lambda r: r["rate"] or inf),
                           ("samples", lambda r: r["samples"] or inf)):
            got = [value(r) for r in rows]
            self.assertEqual(got, sorted(got), key)
        self.assertEqual(motion.knobs("high")["grid"], (65, 37))           # today's look
        self.assertEqual((motion.knobs("light")["rate"], motion.knobs("medium")["rate"]), (20, 30))
        self.assertTrue(motion.knobs("extreme")["springs"])
        self.assertFalse(motion.knobs("light")["cum_skinned"])
        motion.knobs("high")["grid"] = (1, 1)                                # a copy: the table stays
        self.assertEqual(motion.knobs("high")["grid"], (65, 37))
        with self.assertRaises(ValueError):
            motion.knobs("best")

    def test_override_wins(self):
        # the player's choice beats Auto's; Auto's pick counts when the choice is Auto; High until Auto has measured
        k, motion, now = self.kit()
        self.assertEqual(motion.quality(), "high")
        k["SCMK_MOTION_AUTO"]["tier"] = "ultra"
        self.assertEqual(motion.quality(), "ultra")
        k["persistent"].scmk_g_quality = "light"
        self.assertEqual(motion.quality(), "light")
        self.assertEqual(motion.knobs()["grid"], (17, 10))
        k["persistent"].scmk_g_quality = "nonsense"                         # an old or broken value: as Auto
        self.assertEqual(motion.quality(), "ultra")

    # ---- Auto: measures this PC, settles on the best tier that stays smooth ----------------------------------
    @staticmethod
    def feed(auto, dt, seconds):
        for _ in range(int(round(seconds / dt))):
            auto.feed(dt)

    def test_auto_climbs_then_steps_back(self):
        k, motion, now = self.kit()
        auto = k["SCMKAutoQuality"](60)
        self.assertEqual((auto.tier, auto.done), ("light", False))         # 1.0.1: Light first, the game's own pace
        tried = []
        for _ in range(4000):                                   # smooth up to Ultra, Extreme too slow
            if auto.done:
                break
            if not tried or tried[-1] != auto.tier:
                tried.append(auto.tier)
            auto.feed(1 / 50.0 if auto.tier == "extreme" else 1 / 120.0)
        self.assertEqual(tried, ["light", "medium", "high", "ultra", "extreme"])
        self.assertEqual((auto.tier, auto.done), ("ultra", True))
        # too slow from the start: Light
        slow = k["SCMKAutoQuality"](60)
        self.feed(slow, 1 / 30.0, 11)                                      # Medium twice too slow: 1 + 3 + 0.5 + 3 + 3 s
        self.assertEqual((slow.tier, slow.done), ("light", True))
        # smooth everywhere: Extreme
        fast = k["SCMKAutoQuality"](60)
        self.feed(fast, 1 / 200.0, 20)
        self.assertEqual((fast.tier, fast.done), ("extreme", True))

    def test_auto_waits_out_stutters(self):
        # the p95 frame: a window with 1 frame in 10 twice too long fails, a single hitch doesn't
        k, motion, now = self.kit()
        auto = k["SCMKAutoQuality"](60)
        self.feed(auto, 1 / 120.0, 4.6)                        # warm-up, Light, medium's first frames
        for i in range(600):
            auto.feed(1 / 25.0 if i % 10 == 0 else 1 / 120.0)
        self.assertEqual((auto.tier, auto.done), ("light", True))

    def test_auto_one_bad_window_is_measured_again(self):
        # a window spoiled once (pictures loading as the scene starts) is measured again before Auto settles lower;
        # the same tier failing twice settles one below
        k, motion, now = self.kit()
        auto = k["SCMKAutoQuality"](60)
        self.feed(auto, 1 / 120.0, 4.5)                                   # warm-up, Light, the settle
        for i in range(360):                                               # medium's first window: stutters
            auto.feed(1 / 25.0 if i % 10 == 0 else 1 / 120.0)
        self.assertEqual((auto.tier, auto.done), ("medium", False))
        tried = []
        for _ in range(4000):
            if auto.done:
                break
            if not tried or tried[-1] != auto.tier:
                tried.append(auto.tier)
            auto.feed(1 / 50.0 if auto.tier == "extreme" else 1 / 120.0)
        self.assertEqual(tried, ["medium", "high", "ultra", "extreme"])
        self.assertEqual((auto.tier, auto.done), ("ultra", True))

    def auto_kit(self, gpu="GPU A", hz=60, saved=None, rates="screen"):
        # saved: Auto's picks; rates: the pace each was measured at (1.0.1), the screen's for each pick unless given
        k, motion, now = self.kit()
        k["SCMK_PERF"]["gpu"] = gpu
        k["renpy"].get_refresh_rate = lambda: hz
        k["config"].screen_width, k["config"].screen_height = 1920, 1080
        if saved is not None:
            k["persistent"].scmk_g_quality_auto = saved
            if rates == "screen":
                rates = {key: float(key.rsplit("|", 1)[1]) for key in saved}
            if rates is not None:
                k["persistent"].scmk_g_quality_auto_rate = rates
        return k, motion

    def test_auto_keeps_the_games_own_pace(self):
        # 1.0.1 (a player's log: RTX 3060 on a 180 Hz screen got Light, Medium giving 114 fps against a 180 fps
        # target): Auto measures Light first, the game's own pace with the rig at its cheapest, and a tier passes when
        # it keeps 95% of that pace (never asked for more than the screen, nor less than 60 fps)
        k, motion, now = self.kit()
        auto = k["SCMKAutoQuality"](180)
        self.assertEqual((auto.tier, auto.done), ("light", False))
        pace = {"light": 1 / 120.0, "medium": 1 / 114.0, "high": 1 / 100.0}
        tried = []
        for _ in range(4000):
            if auto.done:
                break
            if not tried or tried[-1] != auto.tier:
                tried.append(auto.tier)
            auto.feed(pace.get(auto.tier, 1 / 60.0))
        self.assertEqual(tried, ["light", "medium", "high"])
        self.assertEqual((auto.tier, auto.done), ("medium", True))
        self.assertAlmostEqual(auto.rate, 114.0, places=3)                 # 95% of Light's 120
        # the screen's rate when the game reaches it: as before, on a 60 Hz screen nothing changes
        fast = k["SCMKAutoQuality"](60)
        self.feed(fast, 1 / 120.0, 2 + 4.5 * 5)
        self.assertEqual((fast.tier, fast.done, fast.rate), ("extreme", True, 60.0))
        # a slow PC is still asked for 60 fps: Light, as before
        slow = k["SCMKAutoQuality"](144)
        self.feed(slow, 1 / 40.0, 12)
        self.assertEqual((slow.tier, slow.done, slow.rate), ("light", True, 60.0))

    def test_auto_old_pick_measured_again_once(self):
        # 1.0.1: a pick from 1.0.0 (no pace kept with it) is measured once more; the new one is kept with its pace
        k, motion = self.auto_kit(hz=180, saved={"GPU A|1920x1080|180": "light"}, rates=None)
        self.assertEqual(motion.quality(), "high")                         # not measured at the game's pace yet
        self.frames(k, 1 / 120.0, 0.2)
        self.assertEqual(motion.quality(), "light")                        # measuring: Light first
        self.frames(k, 1 / 120.0, 30)
        self.assertEqual(motion.quality(), "extreme")
        self.assertEqual(k["persistent"].scmk_g_quality_auto, {"GPU A|1920x1080|180": "extreme"})
        self.assertAlmostEqual(k["persistent"].scmk_g_quality_auto_rate["GPU A|1920x1080|180"], 114.0, places=3)

    def test_watchdog_at_the_games_pace(self):
        # 1.0.1: settled at the game's own pace (114 fps on a 180 Hz screen): frames at that pace aren't "slow"
        k, motion = self.auto_kit(hz=180, saved={"GPU A|1920x1080|180": "medium"},
                                  rates={"GPU A|1920x1080|180": 114.0})
        self.assertEqual(motion.quality(), "medium")
        self.frames(k, 1 / 114.0, 10)
        self.assertEqual(motion.quality(), "medium")
        self.frames(k, 1 / 80.0, 6)                                         # under 80% of 114 for 5 s: one lower
        self.assertEqual(motion.quality(), "light")

    @staticmethod
    def frames(k, dt, seconds, start=[1000.0]):
        # Ren'Py's frame times, as the rig's layers see them while drawn
        for _ in range(int(round(seconds / dt))):
            start[0] += dt
            k["scmk_auto_frame"](start[0])

    def test_auto_kept_per_gpu(self):
        k, motion = self.auto_kit()
        self.assertEqual(motion.quality(), "high")                         # not measured yet
        self.frames(k, 1 / 120.0, 0.2)
        self.assertEqual(motion.quality(), "light")                        # measuring: Light first (1.0.1)
        self.frames(k, 1 / 120.0, 25)
        self.assertEqual(motion.quality(), "extreme")
        saved = dict(k["persistent"].scmk_g_quality_auto)
        self.assertEqual(saved, {"GPU A|1920x1080|60": "extreme"})
        k2, motion2 = self.auto_kit(saved=saved)                            # the next start: read back
        self.assertEqual(motion2.quality(), "extreme")
        k3, motion3 = self.auto_kit(gpu="GPU B", saved=saved)               # another graphics card: measured again
        self.assertEqual(motion3.quality(), "high")
        self.frames(k3, 1 / 120.0, 0.2)
        self.assertEqual(motion3.quality(), "light")
        # the player's own choice: Auto doesn't measure
        k4, motion4 = self.auto_kit(gpu="GPU C")
        k4["persistent"].scmk_g_quality = "light"
        self.frames(k4, 1 / 120.0, 5)
        self.assertEqual(getattr(k4["persistent"], "scmk_g_quality_auto", None), None)
        # "Measure again": this PC's pick forgotten, measured from Light
        k2["scmk_auto_measure_again"]()
        self.assertEqual(k2["persistent"].scmk_g_quality_auto, {})
        self.assertEqual(k2["persistent"].scmk_g_quality_auto_rate, {})
        self.frames(k2, 1 / 120.0, 0.2)
        self.assertEqual(motion2.quality(), "light")

    def test_watchdog_session_only(self):
        # settled on High, then 6 s at 40 fps (under 80% of 60): Medium for the rest of the session, High kept
        k, motion = self.auto_kit(saved={"GPU A|1920x1080|60": "high"})
        self.assertEqual(motion.quality(), "high")
        self.frames(k, 1 / 40.0, 3)
        self.assertEqual(motion.quality(), "high")                         # not yet 5 s
        self.frames(k, 1 / 40.0, 3)
        self.assertEqual(motion.quality(), "medium")
        self.assertEqual(k["persistent"].scmk_g_quality_auto, {"GPU A|1920x1080|60": "high"})
        self.frames(k, 1 / 120.0, 1)
        self.frames(k, 1 / 40.0, 2)                                         # the slow time starts again: still Medium
        self.assertEqual(motion.quality(), "medium")

    def test_watchdog_drops_once(self):
        # the game stays slow: one tier lower for the session, not one more every 5 s
        k, motion = self.auto_kit(saved={"GPU A|1920x1080|60": "high"})
        motion.quality()
        self.frames(k, 1 / 40.0, 6)
        self.assertEqual(motion.quality(), "medium")
        self.frames(k, 1 / 40.0, 12)
        self.assertEqual(motion.quality(), "medium")

    def test_cap_change_measures_again(self):
        # the player sets a 30 fps cap while Auto watches at 60: frames at a steady 30 are not "slow"; the new rate is
        # its own key, measured afresh, and the 60 Hz pick is kept
        k, motion = self.auto_kit(saved={"GPU A|1920x1080|60": "ultra"})
        self.assertEqual(motion.quality(), "ultra")
        self.frames(k, 1 / 60.0, 2)
        k["renpy"].game.preferences.gl_framerate = 30
        seen = []
        for _ in range(30):
            self.frames(k, 1 / 30.0, 1)
            seen.append(motion.quality())
        # measured afresh from Light (1.0.1), climbing: never back down to Light once past it
        self.assertNotIn("light", seen[seen.index("medium"):])
        self.assertEqual(motion.quality(), "extreme")
        self.assertEqual(k["persistent"].scmk_g_quality_auto,
                         {"GPU A|1920x1080|60": "ultra", "GPU A|1920x1080|30": "extreme"})

    def test_refresh_rate_odd_values(self):
        # Review Focus 3: a driver giving 0, None or an error: 60; a frame cap set lower than the screen: the cap
        k, motion = self.auto_kit(hz=144)
        self.assertEqual(k["scmk_auto_target"](), 144)
        for odd in (0, None, -5):
            k["renpy"].get_refresh_rate = lambda odd=odd: odd
            self.assertEqual(k["scmk_auto_target"](), 60)

        def broken():
            raise RuntimeError("no display")
        k["renpy"].get_refresh_rate = broken
        self.assertEqual(k["scmk_auto_target"](), 60)
        k["renpy"].get_refresh_rate = lambda: 144
        k["renpy"].game.preferences.gl_framerate = 30
        self.assertEqual(k["scmk_auto_target"](), 30)

    def test_plain_unwraps_switch_and_wrappers(self):
        # a picture for the rig as a plain image (Ren'Py's fast texture path): no off-screen copy of it each frame
        k, motion, now = self.kit()
        img = k["Image"]("a.png")
        k["renpy"].display.image.images[("face",)] = img
        self.assertIs(motion.plain("face"), img)
        self.assertIs(motion.plain(k["ImageReference"](("face",))), img)
        self.assertEqual(motion.plain("b.png").filename, "b.png")
        switch = k["ConditionSwitch"]("False", "b.png", "True", k["Transform"](img, xoffset=3))
        self.assertIs(motion.plain(switch), img)
        dd = k["DynamicDisplayable"](lambda st, at: (img, 0))
        self.assertIs(motion.plain(dd), img)
        pushed = FakeATLTransform([RawFunction()], img)                # an ATL that only runs a function (a push)
        self.assertIs(motion.plain(pushed), img)
        moved = k["Transform"](img, function=lambda t, st, at: None, yoffset=2)
        self.assertIs(motion.plain(moved), img)
        self.assertIs(motion.plain(FakePosition(img)), img)               # a head loop's wrapper, placed nowhere

    def test_plain_picks_an_animations_picture(self):
        # Ren'Py's Animation (a blink: open 3 s, closed 0.1 s, looping on the animation timebase): the picture showing
        # now, so a bent layer blinks too; one with transitions comes back whole
        k, motion, now = self.kit()
        opened, closed = k["Image"]("open.png"), k["Image"]("closed.png")
        blink = FakeAnimation([opened, closed], [3.0, 0.1])
        self.assertIs(motion.plain(blink, 0, 1.0), opened)
        self.assertIs(motion.plain(blink, 0, 3.05), closed)
        self.assertIs(motion.plain(blink, 0, 3.2), opened)                # round again
        self.assertIs(motion.plain(FakeAnimation([opened, closed], [3.0, 0.1], timebase=False), 3.05, 0), closed)
        faded = FakeAnimation([opened, closed], [3.0, 0.1], transitions=[None, "dissolve"])
        self.assertIs(motion.plain(faded, 0, 3.05), faded)

    def test_plain_leaves_what_it_cant_unwrap(self):
        # Review Focus 4: a mod's own displayable, or a wrapper that changes the look, comes back as it was (still
        # drawn, the slower way), never an error
        k, motion, now = self.kit()
        odd = object()
        self.assertIs(motion.plain(odd), odd)
        zoomed = k["Transform"](k["Image"]("a.png"), zoom=2)
        self.assertIs(motion.plain(zoomed), zoomed)
        timed = FakeATLTransform([RawFunction(), RawTime()], k["Image"]("a.png"))
        self.assertIs(motion.plain(timed), timed)
        placed = FakePosition(k["Image"]("a.png"), xpos=100)               # a Position that places: kept
        self.assertIs(motion.plain(placed), placed)
        self.assertEqual(motion.plain("not_an_image"), "not_an_image")    # no such image: as given
        self.assertEqual(motion.plain("#fff"), "#fff")

        def broken(st, at):
            raise RuntimeError("no")
        dd = k["DynamicDisplayable"](broken)
        self.assertIs(motion.plain(dd), dd)
        loop = k["DynamicDisplayable"](lambda st, at: (loop, None))
        self.assertIs(motion.plain(loop), loop)

    def test_clock_phase_and_stroke(self):
        k, motion, now = self.kit()
        c = motion.Clock(1.2, time=lambda: now[0])
        now[0] += 0.3
        self.assertAlmostEqual(c.phase(), 0.25)
        self.assertEqual(c.stroke(), 0)
        now[0] += 1.2
        self.assertAlmostEqual(c.phase(), 0.25)
        self.assertEqual(c.stroke(), 1)
        # depth: Gallery Motion's eased stroke, 0 out at a quarter, 1 deepest at three quarters
        self.assertAlmostEqual(c.depth(0.3), 0.0)
        self.assertAlmostEqual(c.depth(0.9), 1.0)
        self.assertAlmostEqual(c.depth(0.0), 0.5)
        step = motion.Clock(1.2, mode="step", time=lambda: now[0])
        self.assertEqual((step.depth(0.1), step.depth(0.7)), (0.0, 1.0))

    def test_clock_speed_keeps_the_stroke_going(self):
        # a player's speed setting: the clock's time runs faster or slower from now on, without a jump (no frame
        # skipped, every part on the clock still in step)
        k, motion, now = self.kit()
        c = motion.Clock(1.0, time=lambda: now[0])
        self.assertEqual(c.speed, 1.0)
        now[0] += 0.3
        c.set_speed(2.0)
        self.assertAlmostEqual(c.t(), 0.3)                # the same moment of the stroke when it changes
        self.assertAlmostEqual(c.phase(), 0.3)
        now[0] += 0.1
        self.assertAlmostEqual(c.t(), 0.5)                # then twice as fast
        c.set_speed(0.5)
        now[0] += 0.2
        self.assertAlmostEqual(c.t(), 0.6)
        for bad in (0, -1, None):
            with self.assertRaises(ValueError):
                c.set_speed(bad)

    def test_clock_survives_a_rebuild(self):
        # the clock counts from its own start, not from when a screen was shown: a rebuilt screen (its st back
        # at 0) shows the same frame
        k, motion, now = self.kit()
        c = motion.Clock(0.8, time=lambda: now[0])
        d1 = motion.frames(["a", "b"], mode="pingpong", clock=c)
        now[0] += 0.5
        first = d1.fn(0.5, 0.5)[0]
        d2 = motion.frames(["a", "b"], mode="pingpong", clock=c)
        self.assertEqual(d2.fn(0.0, 0.0)[0], first)

    def test_pingpong_index(self):
        k, motion, now = self.kit()
        d = motion.frames(["a", "b", "c"], fps=10, mode="pingpong")      # no clock: from when it's shown
        self.assertEqual([d.fn(t, t)[0] for t in (0.0, 0.1, 0.2, 0.3, 0.4)], ["a", "b", "c", "b", "a"])
        self.assertAlmostEqual(d.fn(0.05, 0.05)[1], 0.05)                 # how long until the next frame

    def test_loop_and_once(self):
        k, motion, now = self.kit()
        loop = motion.frames(["a", "b", "c"], fps=10, mode="loop")
        self.assertEqual([loop.fn(t, t)[0] for t in (0.0, 0.1, 0.2, 0.3)], ["a", "b", "c", "a"])
        once = motion.frames(["a", "b", "c"], fps=10, mode="once", time=lambda: now[0])
        seen = []
        for _ in range(6):
            seen.append(once.fn(0, 0)[0])
            now[0] += 0.1
        self.assertEqual(seen, ["a", "b", "c", "c", "c", "c"])            # holds its last frame
        self.assertTrue(motion.once_done(once))
        # a pause in the game delays a frame, never skips one
        once2 = motion.frames(["a", "b", "c"], fps=10, mode="once", time=lambda: now[0])
        once2.fn(0, 0)
        now[0] += 0.35
        self.assertEqual(once2.fn(0, 0)[0], "b")
        self.assertFalse(motion.once_done(once2))
        with self.assertRaises(ValueError):
            motion.frames([], fps=10)

    def test_slide_is_the_screens_size(self):
        # the slide's layers are the game's screen size (1920 x 1080 in this game), or the size given
        k, motion, now = self.kit()
        k["config"].screen_width, k["config"].screen_height = 1280, 720
        c = motion.Clock(1.0, time=lambda: now[0])
        self.assertEqual(motion.slide("m", "s", dx=10, clock=c).xysize, (1280, 720))
        masked = motion.slide("m", "s", dx=10, clock=c, mask="mask.png", size=(800, 600))
        self.assertEqual(masked.xysize, (800, 600))
        self.assertEqual(masked.children[0].child.xysize, (800, 600))        # the Fixed inside the mask too

    def test_slide_offset_follows_the_clock(self):
        k, motion, now = self.kit()
        c = motion.Clock(1.0, time=lambda: now[0])
        held = [None]
        d = motion.slide("moving", "static", dx=100, clock=c, dy=(10, 4), hold=lambda: held[0])
        mover = d.children[0]
        trans = types.SimpleNamespace(xoffset=0, yoffset=0)
        now[0] += 0.75                                                    # deepest
        mover.function(trans, 0, 0)
        self.assertEqual((round(trans.xoffset), round(trans.yoffset)), (-100, 4))
        now[0] += 0.5                                                     # out
        mover.function(trans, 0, 0)
        self.assertEqual((round(trans.xoffset), round(trans.yoffset)), (0, 10))
        held[0] = 0.5                                                     # held where it stopped
        mover.function(trans, 0, 0)
        self.assertEqual((round(trans.xoffset), round(trans.yoffset)), (-50, 7))
        masked = motion.slide("moving", "static", dx=100, clock=c, mask="mask")
        self.assertEqual(masked.children[0].mask, "mask")


class FakeModel(object):
    """Ren'Py's Model, reduced to recording what is drawn and with which numbers."""

    def __init__(self, size):
        self.size, self.tex, self.shaders, self.u, self.grid = size, None, [], {}, None

    def texture(self, d):
        self.tex = d
        return self

    def grid_mesh(self, w, h):
        self.grid = (w, h)
        return self

    def shader(self, name):
        self.shaders.append(name)
        return self

    def uniform(self, name, value):
        self.u[name] = value
        return self


class FakeRender(object):
    """Ren'Py's Render, reduced to what a model's render sets."""

    def __init__(self, width, height):
        self.size, self.blits, self.shaders, self.uniforms, self.mesh = (width, height), [], [], {}, None

    def blit(self, child, pos, **kw):
        self.blits.append((child, pos))

    def add_shader(self, name):
        self.shaders.append(name)

    def add_uniform(self, name, value):
        self.uniforms[name] = value

    def add_property(self, name, value):
        pass


class FakeAttributeLayout(object):
    """Ren'Py's AttributeLayout (renpy.gl2.gl2mesh), as part 1.3 D uses it: names and sizes in order."""

    def __init__(self):
        self.attributes = []

    def add_attribute(self, name, length):
        self.attributes.append((name, length))


class FakeMesh2(object):
    """Ren'Py's Mesh2: its grid mesh maker, and (1.3 D) a mesh made with an attribute layout, its data kept."""

    def __init__(self, layout=None, points=0, triangles=0):
        self.layout, self.points, self.triangles = layout, points, triangles
        self.geometry = self.attributes = self.triangle_data = None

    @staticmethod
    def texture_grid_mesh(*args):
        return ("grid mesh",) + args

    def set_geometry_data(self, data):
        self.geometry = list(data)

    def set_attribute_data(self, data):
        self.attributes = list(data)

    def set_triangle_data(self, data):
        self.triangle_data = list(data)


def spike_spring(lagged, stroke=0.8, k=180.0, c=11.0):
    """tools/GalleryMotion/interp_test/skel_bandit.py's spring(), as it baked the bandit's breast keys: a value that
    follows lagged(phase) on a damped spring, its steady state over one stroke (240 steps)."""
    n = 240
    dt = stroke / n
    x = v = 0.0
    out = []
    for loop in range(4):
        for i in range(n):
            target = lagged(i / float(n))
            a = k * (target - x) - c * v
            v += a * dt
            x += v * dt
            if loop == 3:
                out.append(x)
    return lambda t: out[int((t % 1.0) * n) % n]


class MotionFollow(unittest.TestCase):
    # 1.2: a clock whose speed and force follow a value (her arousal), with a timed ease (her climax)
    def kit(self):
        k = load_kit()
        fake_display(k)
        k["Fixed"] = lambda *children, **kw: types.SimpleNamespace(children=children, **kw)
        k["AlphaMask"] = lambda child, mask: types.SimpleNamespace(child=child, mask=mask)
        now = [100.0]
        return k, k["scmk"].motion, now

    def glide(self, c, now, n=20):
        # enough updates for the follow to reach its target (an update every 0.25 s of real time)
        for _ in range(n):
            now[0] += 0.3
            c.t()

    def test_follow_maps_value(self):
        k, motion, now = self.kit()
        v = [0.0]
        c = motion.Clock(1.0, time=lambda: now[0])
        c.follow(lambda: v[0])
        self.glide(c, now)
        self.assertAlmostEqual(c.speed, 0.7)
        self.assertAlmostEqual(c.amount(), 0.85)
        v[0] = 1.0
        self.glide(c, now)
        self.assertAlmostEqual(c.speed, 1.6)
        self.assertAlmostEqual(c.amount(), 1.15)
        v[0] = 0.5
        self.glide(c, now)
        self.assertAlmostEqual(c.speed, 0.7 + 0.9 * 0.5 ** 1.5, places=9)
        self.assertAlmostEqual(c.amount(), 0.85 + 0.3 * 0.5 ** 1.5, places=9)
        c.follow(None)                                                   # stops: as made
        c.t()
        self.assertAlmostEqual(c.speed, 1.0)
        self.assertEqual(c.amount(), 1.0)
        v[0] = None                                                      # a value of None follows nothing
        c.follow(lambda: v[0])
        self.glide(c, now)
        self.assertAlmostEqual(c.speed, 1.0)

    def test_follow_glides(self):
        # the value falls from 1 to 0 at once (her climax, a load): the speed comes down step by step, no jump
        k, motion, now = self.kit()
        v = [1.0]
        c = motion.Clock(1.0, time=lambda: now[0])
        c.follow(lambda: v[0])
        self.glide(c, now)
        v[0] = 0.0
        last_speed, last_t = c.speed, c.t()
        for _ in range(20):
            now[0] += 0.3
            t = c.t()
            self.assertLessEqual(abs(c.speed - last_speed), 0.15 + 1e-9)
            self.assertGreaterEqual(t, last_t)
            last_speed, last_t = c.speed, t
        self.assertAlmostEqual(c.speed, 0.7)

    def test_snaps_after_a_rest(self):
        # Task 11's game run: between close-ups nothing reads the clock; when one is drawn again after a rest (over a
        # second), it starts at the speed of now (nothing moved meanwhile, so nothing jumps on screen)
        k, motion, now = self.kit()
        v = [0.0]
        c = motion.Clock(1.0, time=lambda: now[0])
        c.follow(lambda: v[0])
        c.t()
        self.assertAlmostEqual(c.speed, 0.7)                             # the first read: at once
        v[0] = 1.0
        now[0] += 5.0                                                    # a rest: nobody drew
        c.t()
        self.assertAlmostEqual(c.speed, 1.6)
        self.assertAlmostEqual(c.amount(), 1.15)
        v[0] = 0.0
        now[0] += 0.3                                                    # drawn: it glides
        c.t()
        self.assertAlmostEqual(c.speed, 1.45)

    def test_force_glides_every_frame(self):
        # review 5: the force multiplies the stroke now drawn, so it may never step: at most 0.3 a second, every frame
        k, motion, now = self.kit()
        v = [1.0]
        c = motion.Clock(1.0, time=lambda: now[0])
        c.follow(lambda: v[0])
        c.t()
        self.assertAlmostEqual(c.amount(), 1.15)
        v[0] = 0.0
        last = c.amount()
        for _ in range(150):                                             # 3 s at 50 frames a second
            now[0] += 0.02
            a = c.amount()
            self.assertLessEqual(abs(a - last), 0.3 * 0.02 + 1e-9)
            last = a
        self.assertAlmostEqual(c.amount(), 0.85)

    def test_speed_is_the_product(self):
        k, motion, now = self.kit()
        c = motion.Clock(1.0, time=lambda: now[0])
        c.set_speed(2.0)                                                 # the player's speed slider
        c.follow(lambda: 1.0)
        self.glide(c, now)
        c.ease(0.3, 1.0)
        now[0] += 1.5
        c.t()
        self.assertAlmostEqual(c.speed, 2.0 * 1.6 * 0.3)

    def test_ease_returns_to_current_target(self):
        k, motion, now = self.kit()
        v = [1.0]
        c = motion.Clock(1.0, time=lambda: now[0])
        c.follow(lambda: v[0])
        self.glide(c, now)
        c.ease(0.3, 1.0)
        now[0] += 1.5
        c.t()
        v[0] = 0.0                                                       # the game drops her arousal
        c.ease(1.0, 1.0)
        self.glide(c, now)
        self.assertAlmostEqual(c.speed, 0.7)

    def test_ease_is_smooth(self):
        k, motion, now = self.kit()
        c = motion.Clock(1.0, time=lambda: now[0])
        c.ease(0.3, 1.0)
        now[0] += 0.5
        c.t()
        self.assertAlmostEqual(c.speed, 0.65)                            # smoothstep halfway
        now[0] += 0.6
        c.t()
        self.assertAlmostEqual(c.speed, 0.3)

    def test_no_jump(self):
        # every change rebases the clock: its time runs on from where it was, never back, never skipping ahead
        k, motion, now = self.kit()
        v = [0.0]
        c = motion.Clock(1.0, time=lambda: now[0])
        c.follow(lambda: v[0])
        last = c.t()
        for step in range(60):
            if step == 10:
                v[0] = 1.0
            if step == 30:
                c.ease(0.3, 1.0)
            if step == 40:
                c.ease(1.0, 1.0)
            now[0] += 0.05
            t = c.t()
            self.assertGreater(t, last)
            self.assertLessEqual(t - last, 0.05 * 1.6 + 1e-9)
            last = t

    def test_follow_stays_out_of_saves(self):
        k, motion, now = self.kit()
        c = motion.Clock(1.0, time=lambda: now[0])
        c.follow(lambda: 0.5)
        self.assertIsInstance(c, FakeNoRollback)

    def test_slide_scales_by_amount(self):
        k, motion, now = self.kit()
        c = motion.Clock(1.0, time=lambda: now[0])
        c.follow(lambda: 1.0)
        self.glide(c, now)
        d = motion.slide("moving", "static", dx=100, clock=c, dy=(10, 4), hold=lambda: 1.0)
        trans = types.SimpleNamespace(xoffset=0, yoffset=0)
        d.children[0].function(trans, 0, 0)
        self.assertAlmostEqual(trans.xoffset, -115.0)
        self.assertAlmostEqual(trans.yoffset, 10 + (4 - 10) * 1.15)


class Breathing(unittest.TestCase):
    # 1.2: a slight rise and fall for a sprite, the game's own breath made settable (her sprite in fights, the map)
    def kit(self):
        k = load_kit()
        fake_display(k)
        return k, k["scmk"].motion

    def frame(self, t, st, sprite="one"):
        # Ren'Py hands the function the same Transform on every frame of one shown sprite
        sprites = self.__dict__.setdefault("_sprites", {})
        trans = sprites.setdefault((id(t), sprite), types.SimpleNamespace(zoom=1.0, yoffset=0))
        t.function(trans, st, st)
        return trans

    def test_two_sprites_sharing_a_breath_keep_their_own(self):
        # 1.2.1 (a minor from 1.2's review): one breathe() drawn on two sprites at once, the second shown 3 s after
        # the first, so their times differ; each must breathe as if it were alone, never jolting the other
        k, motion = self.kit()
        alone, shared = motion.breathe(amount=0.01), motion.breathe(amount=0.01)
        st, a_alone, a_shared = 0.0, [], []
        for _ in range(60):
            st += 0.05
            a_alone.append(self.frame(alone, st + 3.0).zoom)
            a_shared.append(self.frame(shared, st + 3.0, "a").zoom)
            self.frame(shared, st, "b")
        for x, y in zip(a_alone, a_shared):
            self.assertAlmostEqual(x, y)

    def test_breath_shape(self):
        k, motion = self.kit()
        at = k["scmk_breath_at"]
        z, y = at(2.0, 2.0, 1.5, 0.01, 1000)
        self.assertAlmostEqual(z, 1.01)
        self.assertAlmostEqual(y, -5.0)                                  # the bottom edge stays put
        for t in (0.0, 3.5, 7.0):
            z, y = at(t, 2.0, 1.5, 0.01, 1000)
            self.assertAlmostEqual(z, 1.0)
            self.assertAlmostEqual(y, 0.0)
        z1, _ = at(1.0, 2.0, 1.5, 0.01, 1000)
        self.assertTrue(1.0 < z1 < 1.01)
        self.assertEqual(at(2.0, 2.0, 1.5, 0.01, None)[1], 0.0)          # no height: no correction

    def test_paused_eases_to_rest(self):
        k, motion = self.kit()
        p = [False]
        t = motion.breathe(amount=0.01, paused=lambda: p[0])
        st = 0.0
        while st < 2.0:
            st += 0.05
            tr = self.frame(t, st)
        self.assertGreater(tr.zoom, 1.009)
        p[0] = True
        zooms = []
        for _ in range(12):                                              # 0.6 s
            st += 0.05
            zooms.append(self.frame(t, st).zoom)
        self.assertEqual(zooms, sorted(zooms, reverse=True))             # down, never up
        self.assertAlmostEqual(zooms[-1], 1.0)
        p[0] = False
        st += 0.05
        self.assertAlmostEqual(self.frame(t, st).zoom, 1.0, places=3)    # starts again from rest: no jump

    def test_breath_can_be_saved(self):
        # Task 11's game run: the game keeps its breath transform in hero_sprite's screen variables, which a save
        # takes: the breathing must be an object of a class of the kit's, never a function inside a function
        k, motion = self.kit()
        t = motion.breathe(amount=0.01)
        self.assertNotIn("<locals>", type(t.function).__qualname__)
        self.assertNotIn("<locals>", getattr(t.function, "__qualname__", ""))
        self.assertEqual(type(t.function).__name__, "SCMKBreath")
        self.assertIsInstance(t.function, FakeNoRollback)

    def test_breath_saves_as_nothing(self):
        # review 7: a save holds the game's screen variables; the breathing goes in as None (the screen sets its breath
        # again on its next redraw), so a save loads without the kit or the mod that made it
        k, motion = self.kit()
        t = motion.breathe(rise=lambda: 2.0, amount=lambda: 0.01)
        self.assertIsNone(pickle.loads(pickle.dumps(t.function)))

    def test_breath_pivot(self):
        # review 8: the point that stays still: 1 the bottom edge (as before), 0.2 near her neck (her head is its own
        # layer, so her body mustn't slide against it)
        k, motion = self.kit()
        at = k["scmk_breath_at"]
        self.assertAlmostEqual(at(2.0, 2.0, 1.5, 0.01, 1000, 1.0)[1], -5.0)
        self.assertAlmostEqual(at(2.0, 2.0, 1.5, 0.01, 1000, 0.2)[1], 3.0)
        self.assertAlmostEqual(at(2.0, 2.0, 1.5, 0.01, 1000, 0.5)[1], 0.0)

    def test_placed_as_the_games(self):
        # the game's breath is truecenter: in its place, the picture stays where the game puts it
        k, motion = self.kit()
        tr = types.SimpleNamespace(zoom=1.0, yoffset=0)
        motion.breathe().function(tr, 0.1, 0.1)
        self.assertEqual((tr.xpos, tr.ypos, tr.xanchor, tr.yanchor), (0.5, 0.5, 0.5, 0.5))

    def test_functions_asked_each_frame(self):
        k, motion = self.kit()
        asked = []
        t = motion.breathe(rise=lambda: asked.append("r") or 2.0, amount=lambda: asked.append("a") or 0.01)
        for st in (0.1, 0.2, 0.3):
            self.frame(t, st)
        self.assertEqual(asked.count("r"), 3)
        self.assertEqual(asked.count("a"), 3)


class SoundLoop(unittest.TestCase):
    # 1.2: one sound loop on a clock (the gallery viewer's, made general): strokes, around, breath, moans
    def kit(self):
        k = load_kit()
        now = [100.0]
        clock = k["scmk"].motion.Clock(1.0, time=lambda: now[0])
        files = {"stroke": "s.ogg", "jerk": "j.ogg", "breath": "b.ogg", "moan_low": "m.ogg"}
        return k, clock, now, files

    def go(self, k, now, seconds, step=0.05):
        for _ in range(int(round(seconds / step))):
            now[0] += step
            k["_scmk_sound_ticks"]()

    def plan(self, **kw):
        p = {"stroke": "stroke", "around": None, "breath": None, "breath_gap": 0.0, "breath_volume": 1.0,
             "moan": None, "moan_every": 3}
        p.update(kw)
        return p

    def test_stroke_on_time_alternating(self):
        k, clock, now, files = self.kit()
        music = k["renpy"].music
        loop = k["scmk"].sound.Loop(clock, files.get)
        loop.play(self.plan(around="jerk"))
        self.go(k, now, 0.2)
        self.assertEqual(music.plays, [])                                # not yet a quarter of the stroke
        self.go(k, now, 2.85)
        strokes = [p for p in music.plays if p[1] == "s.ogg"]
        self.assertEqual([p[0] for p in strokes], ["scmk_sfx_a", "scmk_sfx_b", "scmk_sfx_a"])
        self.assertEqual({p[2] for p in strokes}, {0.85})
        self.assertEqual([p for p in music.plays if p[1] == "j.ogg"], [("scmk_sfx_c", "j.ogg", 0.45)] * 3)
        self.assertEqual(set(music.channels), {"scmk_sfx_a", "scmk_sfx_b", "scmk_sfx_c", "scmk_sfx_d", "scmk_sfx_e"})
        self.assertEqual(set(music.channels.values()), {"sfx"})

    def test_moan_every_and_not_over_itself(self):
        k, clock, now, files = self.kit()
        music = k["renpy"].music
        loop = k["scmk"].sound.Loop(clock, files.get)
        loop.play(self.plan(moan=lambda: "moan_low", moan_every=2))
        self.go(k, now, 4.0)                                            # 4 strokes, the moan still playing
        self.assertEqual([p for p in music.plays if p[0] == "scmk_sfx_e"], [("scmk_sfx_e", "m.ogg", 1.0)])
        music.playing.pop("scmk_sfx_e")                                  # it ended
        self.go(k, now, 2.0)
        self.assertEqual(len([p for p in music.plays if p[0] == "scmk_sfx_e"]), 2)

    def test_breath_gap_and_volume(self):
        k, clock, now, files = self.kit()
        music = k["renpy"].music
        loop = k["scmk"].sound.Loop(clock, files.get)
        loop.play(self.plan(stroke=None, breath="breath", breath_gap=1.0, breath_volume=0.6))
        self.go(k, now, 0.1)
        self.assertEqual(music.plays, [("scmk_sfx_d", "b.ogg", 0.6)])   # the first at once
        music.playing.pop("scmk_sfx_d")                                  # it ended
        self.go(k, now, 0.9)
        self.assertEqual(len(music.plays), 1)                            # the gap
        self.go(k, now, 0.2)
        self.assertEqual(len(music.plays), 2)

    def test_play_again_updates_without_restarting(self):
        # a plan sent again (her arousal rising, every tick): the same loop goes on, its screen shown once
        k, clock, now, files = self.kit()
        shown, screens = [], set()
        k["renpy"].show_screen = lambda name, *a, **kw: (shown.append(name), screens.add(name))
        k["renpy"].get_screen = lambda name: name if name in screens else None
        loop = k["scmk"].sound.Loop(clock, files.get)
        loop.play(self.plan())
        self.go(k, now, 1.0)
        cycle = loop._cycle
        loop.play(self.plan(moan_every=1))
        self.assertEqual(shown, ["scmk_sound_tick"])
        self.assertEqual(loop._cycle, cycle)
        self.assertEqual(loop.plan["moan_every"], 1)

    def test_play_again_after_its_screen_went(self):
        # Task 11's game run: a gallery replay ended with the loop playing; its tick screen went with the replay. The
        # next viewer's play must show it again, or the loop stays silent
        k, clock, now, files = self.kit()
        shown, screens = [], set()
        k["renpy"].show_screen = lambda name, *a, **kw: (shown.append(name), screens.add(name))
        k["renpy"].get_screen = lambda name: name if name in screens else None
        loop = k["scmk"].sound.Loop(clock, files.get)
        loop.play(self.plan())
        screens.clear()                                                  # the replay ended
        loop.play(self.plan())
        self.assertEqual(shown, ["scmk_sound_tick", "scmk_sound_tick"])
        self.go(k, now, 1.0)
        self.assertTrue(k["renpy"].music.plays)

    def test_quiet_channels_wait(self):
        # review 2: the game's own one-off sounds on its channels: the loop's parts wait while those play
        k, clock, now, files = self.kit()
        music = k["renpy"].music
        loop = k["scmk"].sound.Loop(clock, files.get)
        music.playing.update({"sfx_action": "x", "sfx_breath": "y", "sfx_reaction": "z"})
        loop.play(self.plan(breath="breath", moan=lambda: "moan_low", moan_every=1,
                            quiet={"stroke": ("sfx_action",), "breath": ("sfx_breath",), "moan": ("sfx_reaction",)}))
        self.go(k, now, 1.5)
        self.assertEqual(music.plays, [])
        for ch in ("sfx_action", "sfx_breath", "sfx_reaction"):
            music.playing.pop(ch)
        self.go(k, now, 3.0)
        self.assertEqual({p[0] for p in music.plays}, {"scmk_sfx_a", "scmk_sfx_b", "scmk_sfx_d", "scmk_sfx_e"})

    def test_one_loop_at_a_time(self):
        k, clock, now, files = self.kit()
        music = k["renpy"].music
        a = k["scmk"].sound.Loop(clock, files.get)
        b = k["scmk"].sound.Loop(clock, files.get)
        a.play(self.plan())
        b.play(self.plan())
        self.assertFalse(a.playing)
        self.assertTrue(b.playing)
        self.go(k, now, 1.0)
        self.assertEqual(len([p for p in music.plays if p[1] == "s.ogg"]), 1)   # one stroke, not two

    def test_stop_fades_all_five(self):
        k, clock, now, files = self.kit()
        music = k["renpy"].music
        loop = k["scmk"].sound.Loop(clock, files.get)
        loop.play(self.plan())
        loop.stop()
        self.assertEqual(sorted(music.stops), [("scmk_sfx_" + c, 0.15) for c in "abcde"])
        self.assertFalse(loop.playing)
        self.go(k, now, 2.0)
        self.assertEqual(music.plays, [])

    def test_unknown_key_logged_once(self):
        k, clock, now, files = self.kit()
        logs = []
        k["scmk"].log = logs.append
        loop = k["scmk"].sound.Loop(clock, files.get)
        loop.play(self.plan(stroke="nothing"))
        self.go(k, now, 3.0)
        self.assertEqual(k["renpy"].music.plays, [])
        self.assertEqual(len([l for l in logs if "nothing" in l]), 1)

    def test_loop_stays_out_of_saves(self):
        k, clock, now, files = self.kit()
        loop = k["scmk"].sound.Loop(clock, files.get)
        self.assertIsInstance(loop, FakeNoRollback)
        self.assertIsInstance(k["SCMK_SOUND"], FakeNoRollback)
        text = _read(os.path.join(KIT, "scmk_69_sound.rpy"), "utf-8")
        screen = text[text.index("screen scmk_sound_tick():"):]
        body = [l.strip() for l in screen.splitlines()[1:] if l.strip() and not l.strip().startswith("#")]
        self.assertEqual(body, ["timer 0.05 repeat True action Function(_scmk_sound_ticks, _update_screens=False)"])   # no variables, no redraw


class Rig(unittest.TestCase):
    # scmk.motion.rig: a Spine-style skeleton and its skin, bent on the graphics card (synthetic rigs only)
    # three bones in a 400 x 200 picture, origin at its centre, y up as in Spine: root at (200, 100) in the
    # picture, arm 100 to its right (300, 100), hand 50 further (350, 100)
    SKELETON = {
        "skeleton": {"spine": "4.1.00"},
        "bones": [{"name": "root"}, {"name": "arm", "parent": "root", "x": 100},
                  {"name": "hand", "parent": "arm", "x": 50}],
        "animations": {"move": {"bones": {
            "root": {"translate": [{"time": 0, "x": 0}, {"time": 1, "x": 10}, {"time": 2, "x": 0}]},
            "arm": {"rotate": [{"time": 0, "value": 0}, {"time": 1, "value": 90}, {"time": 2, "value": 0}]},
            "hand": {"rotate": [{"value": 0, "curve": "stepped"}, {"time": 1, "value": 20}, {"time": 2}]},
        }}},
    }
    SKIN = {"size": [400, 200], "root_floor": 0.001,
            "skin": {"root": [200, 100, 30], "hand": [350, 100, 30]}}

    def kit(self, skeleton=None, skin=None, shaders=True, raw=None, mesh_api=True):
        files = {"rig/skeleton.json": json.dumps(skeleton or self.SKELETON).encode("utf-8"),
                 "rig/skin.json": json.dumps(skin or self.SKIN).encode("utf-8")}
        files.update(raw or {})
        k = load_kit(files=files)
        self.registered = []
        if shaders:
            k["renpy"].register_shader = lambda name, **kw: self.registered.append((name, kw))
        fake_display(k)
        k["Model"] = FakeModel
        renpy = k["renpy"]
        renpy.easy = types.SimpleNamespace(displayable=lambda d: d, displayable_or_none=lambda d: d)
        self.invalidated = []
        renpy.display.render = types.SimpleNamespace(Render=FakeRender, invalidate=self.invalidated.append)
        renpy.display.im.unoptimized_texture = lambda d: d
        renpy.display.im.render_for_texture = lambda d, w, h, st, at: ("texture", d)
        # the mesh Ren'Py's Model makes; mesh_api=False: a Ren'Py whose internals differ
        renpy.gl2 = types.SimpleNamespace(gl2mesh2=types.SimpleNamespace(Mesh2=FakeMesh2 if mesh_api else object),
                                          gl2mesh=types.SimpleNamespace(AttributeLayout=FakeAttributeLayout))
        k["Fixed"] = lambda *children, **kw: types.SimpleNamespace(children=children, **kw)
        # as in the game's store: list and dict are Ren'Py's revertable kinds, and JSON gives the plain ones

        class RevertableList(list):
            pass

        class RevertableDict(dict):
            pass
        k["list"], k["dict"] = RevertableList, RevertableDict
        return k, k["scmk"].motion

    def rig(self, **kw):
        k, motion = self.kit(**kw)
        return k, motion.rig("rig/skeleton.json", "rig/skin.json")

    def test_tutorial_08(self):
        # tutorial 8, "Your first rig": its page, its line in the index, and the finished rig next to it, made in SC
        # Mod Studio on a picture of the kit's own (no game art), which the kit's player loads
        doc = os.path.join(REPO, "docs", "tutorials", "08_FIRST_RIG.md")
        self.assertTrue(_read(doc, "utf-8").startswith("# 8. Your first rig"))
        self.assertIn("(08_FIRST_RIG.md)", _read(os.path.join(REPO, "docs", "tutorials", "README.md"), "utf-8"))
        files = os.path.join(REPO, "docs", "tutorials", "files", "08")
        for fn in ("rig/figure.png", "rig/skeleton.json", "rig/skin.json", "rig/motion.json", "rig/studio.json"):
            self.assertTrue(os.path.isfile(os.path.join(files, *fn.split("/"))), fn)
        skeleton = json.loads(_read(os.path.join(files, "rig", "skeleton.json"), "utf-8"))
        skin = json.loads(_read(os.path.join(files, "rig", "skin.json"), "utf-8"))
        k, rig = self.rig(skeleton=skeleton, skin=skin)
        self.assertIsNotNone(rig)
        self.assertGreaterEqual(len(rig.bones), 4)
        self.assertIn("wave", rig.anims)
        self.assertNotIn("game", json.loads(_read(os.path.join(files, "rig", "studio.json"), "utf-8"))["picture"])

    @staticmethod
    def apply(m, x, y):
        a, b, c, d, tx, ty = m
        return (a * x + b * y + tx, c * x + d * y + ty)

    def assertPoint(self, got, want, delta=0.01):
        self.assertAlmostEqual(got[0], want[0], delta=delta)
        self.assertAlmostEqual(got[1], want[1], delta=delta)

    def test_pose_mix_adds_moves(self):
        # several animations at once (0.9.15): each one's moves from the setup pose added up, then one pose. Two that
        # key different bones give what one animation with both sets of keys gives; two moving one bone add up
        sk = json.loads(json.dumps(self.SKELETON))
        a = {"root": {"translate": [{"time": 0, "x": 0}, {"time": 1, "x": 3}, {"time": 2, "x": 0}]}}
        b = {"arm": {"rotate": [{"time": 0, "value": 0}, {"time": 1, "value": 90}, {"time": 2, "value": 0}]}}
        c = {"root": {"translate": [{"time": 0, "x": 0}, {"time": 1, "x": 4}, {"time": 2, "x": 0}]}}
        sk["animations"] = {"a": {"bones": a}, "b": {"bones": b}, "c": {"bones": c},
                            "ab": {"bones": dict(a, **b)}}
        k, rig = self.rig(skeleton=sk)
        mix, one = rig.pose_mix, rig.pose
        self.assertEqual(mix([("a", 0.5)], samples=None, smooth=False), one(0.5, "a", samples=None, smooth=False))
        both = mix([("a", 1.0), ("b", 1.0)], samples=None, smooth=False)
        whole = one(1.0, "ab", samples=None, smooth=False)
        for bone in ("root", "arm", "hand"):
            for got, want in zip(both[bone], whole[bone]):
                self.assertAlmostEqual(got, want, places=6, msg=bone)
        rest = one(0.0, "a", samples=None, smooth=False)["root"]
        added = mix([("a", 1.0), ("c", 1.0)], samples=None, smooth=False)["root"]
        self.assertPoint(self.apply(added, 0, 0), (self.apply(rest, 0, 0)[0] + 7, self.apply(rest, 0, 0)[1]))
        with self.assertRaises(ValueError):
            mix([("nope", 0.0)])

    def test_setup_pose_at_zero(self):
        k, rig = self.rig()
        self.assertIsNotNone(rig)
        pose = rig.pose(0)
        self.assertEqual(sorted(pose), ["arm", "hand", "root"])
        for m in pose.values():
            for got, want in zip(m, (1, 0, 0, 1, 0, 0)):
                self.assertAlmostEqual(got, want)
        self.assertEqual(rig.duration, 2.0)
        self.assertEqual(rig.anim, "move")               # no name given: the skeleton's first animation

    def test_parent_moves_child(self):
        k, rig = self.rig()
        pose = rig.pose(1)
        # root 10 right; the arm turned 90 degrees (counter-clockwise in Spine, y up): the hand, 50 right of the
        # arm's pivot, is now 50 above it
        self.assertPoint(self.apply(pose["root"], 200, 100), (210, 100))
        self.assertPoint(self.apply(pose["arm"], 300, 100), (310, 100))
        self.assertPoint(self.apply(pose["hand"], 350, 100), (310, 50))
        self.assertPoint(self.apply(pose["arm"], 350, 100), (310, 50))

    def test_interpolation_and_loop(self):
        k, rig = self.rig()
        self.assertPoint(self.apply(rig.pose(0.5)["root"], 200, 100), (205, 100))
        self.assertEqual(rig.pose(2.5), rig.pose(0.5))                     # loops at the end
        # a stepped key holds its value until the next key: the hand hasn't turned yet at 0.9
        arm, hand = rig.pose(0.9)["arm"], rig.pose(0.9)["hand"]
        for got, want in zip(hand, arm):
            self.assertAlmostEqual(got, want)

    def test_pose_table_matches_exact(self):
        # the pose from baked tables (240 samples a stroke, in between drawn straight) is where the keys put it
        k, rig = self.rig()
        for t in (0.0, 0.37, 1.0, 1.61, 1.999):
            for bone in ("root", "arm", "hand"):
                a = self.apply(rig.pose(t, samples=240)[bone], 350, 100)
                b = self.apply(rig.pose(t, samples=None)[bone], 350, 100)
                self.assertPoint(a, b, delta=0.05)

    def test_one_pose_per_frame(self):
        # every layer of one frame asks for the same moment: worked out once
        k, rig = self.rig()
        first = rig.pose(0.5)
        calls = rig.pose_calls
        self.assertIs(rig.pose(0.5), first)
        self.assertEqual(rig.pose_calls, calls)
        self.assertIsNot(rig.pose(0.51), first)
        self.assertEqual(rig.pose_calls, calls + 1)

    def test_one_key_or_no_length(self):
        # an animation with one key (no length): the setup pose plus that key at any time, never a division by 0
        skeleton = json.loads(json.dumps(self.SKELETON))
        skeleton["animations"]["move"]["bones"] = {"arm": {"rotate": [{"time": 0, "value": 90}]}}
        k, rig = self.rig(skeleton=skeleton)
        self.assertEqual(rig.duration, 0.0)
        for samples in (240, None):
            self.assertPoint(self.apply(rig.pose(5.0, samples=samples)["hand"], 350, 100), (300, 50))

    def test_weights_follow_the_nearest_bone(self):
        k, rig = self.rig()
        pose = rig.pose(1)
        # a point at a bone's centre moves with that bone only
        self.assertPoint(rig.at(pose, 350, 100), self.apply(pose["hand"], 350, 100), delta=0.5)
        self.assertPoint(rig.at(pose, 200, 100), self.apply(pose["root"], 200, 100), delta=0.5)
        # far from every bone, the root holds it (the floor)
        self.assertPoint(rig.at(pose, 0, 0), self.apply(pose["root"], 0, 0), delta=0.5)

    def test_shader_matches_the_python_math(self):
        k, rig = self.rig()
        self.assertEqual([n for n, kw in self.registered], ["scmk.rig.rigid", "scmk.rig.slide", "scmk.rig.skin2"])
        code = self.registered[2][1]["vertex_50"]
        self.assertIn("u_floor", code)
        d = rig.displayable("body.png")
        drawn = d.fn(0, 0)[0].children[0]
        self.assertEqual(drawn.picture, "body.png")
        self.assertEqual(drawn.shaders, ["renpy.texture", "scmk.rig.skin2"])
        self.assertEqual(drawn.u["u_c1"], (350.0, 100.0, 30.0, 1.0))       # the skin's bones, in order (strength 1)
        self.assertEqual(drawn.u["u_floor"], 0.001)
        # one shader per bone count, made once
        k["scmk"].motion.rig("rig/skeleton.json", "rig/skin.json")
        self.assertEqual(len(self.registered), 3)

    def test_size_in_whole_pixels(self):
        # Ren'Py reads a float size as a fraction of the space given: (400.0, 200.0) in a Fixed's xysize made it
        # 400 times wider at each level, until the graphics card's texture overflowed
        k, rig = self.rig(skin=dict(self.SKIN, size=[400.0, 200.4]))
        self.assertEqual(rig.size, (400, 200))
        self.assertTrue(all(type(v) is int for v in rig.size))
        shown = rig.displayable("body.png").fn(0, 0)[0]
        self.assertTrue(all(type(v) is int for v in shown.xysize))

    def test_amount_scales_the_motion(self):
        # a player's force setting: the animation's moves scaled, the setup pose untouched
        k, rig = self.rig()
        self.assertEqual(rig.pose(1, amount=1.0), rig.pose(1))
        for m in rig.pose(1, amount=0).values():
            for got, want in zip(m, (1, 0, 0, 1, 0, 0)):
                self.assertAlmostEqual(got, want)                              # no motion at all
        self.assertPoint(self.apply(rig.pose(1, amount=0.5)["root"], 200, 100), (205, 100))
        # the arm's 90 degrees become 45: the hand, 50 right of the arm's pivot, goes up and left by 50 * sin 45
        half = self.apply(rig.pose(1, amount=0.5)["hand"], 350, 100)
        self.assertPoint(half, (305 + 50 * 0.7071, 100 - 50 * 0.7071))
        shown = rig.displayable("body.png", amount=lambda: 0)
        drawn = shown.fn(0.5, 0.5)[0].children[0]
        self.assertEqual(drawn.u["u_t1"], (0.0, 0.0))                          # a function, asked each frame

    def test_pinned_edge_stays(self):
        # a picture cut by the screen's edge: within "pin" pixels of that edge the bending fades out, so the edge
        # itself never moves (no strip of background where the picture was)
        skin = dict(self.SKIN, skin={"root": [200, 100, 30], "hand": [350, 100, 200]}, pin={"right": 100})
        k, rig = self.rig(skin=skin)
        free_k, free = self.rig(skin=dict(skin, pin={}))
        pose = rig.pose(1)
        for y in (0, 100, 200):
            self.assertPoint(rig.at(pose, 400, y), (400, y))                       # the edge: still
        self.assertPoint(rig.at(pose, 300, 100), free.at(pose, 300, 100))           # 100 in: bent in full
        half = rig.at(pose, 350, 100)
        self.assertNotEqual(half, (350.0, 100.0))                                   # between: part of it
        self.assertNotEqual(half, free.at(pose, 350, 100))
        drawn = rig.skinned("body.png", pose)
        self.assertEqual(drawn.u["u_pin"], (0.0, 100.0, 0.0, 0.0))                # left, right, top, bottom
        self.assertEqual(drawn.u["u_size"], (400.0, 200.0))
        code = self.registered[-1][1]["vertex_50"]
        self.assertIn("u_pin", code)
        # left out: nothing pinned; a side the kit doesn't know, or a width below 0: not a rig
        self.assertEqual(free.skinned("body.png", pose).u["u_pin"], (0.0, 0.0, 0.0, 0.0))
        for bad in ({"middle": 10}, {"right": -5}, [100]):
            self.assertIsNone(self.rig(skin=dict(skin, pin=bad))[1])

    def test_parts_and_overlays(self):
        k, rig = self.rig()
        faces = iter(["face_a.png", "face_b.png"])
        d = rig.displayable("body.png", parts={"hand": lambda: next(faces)},
                            overlays=["drops.png", lambda: None])
        first = d.fn(0, 0)[0].children
        self.assertEqual([first[0].picture, first[1].child, first[2].picture], ["body.png", "face_a.png", "drops.png"])
        self.assertEqual(first[1].matrixanchor, (0, 0))                   # rides its bone: a matrix transform
        self.assertEqual(first[2].shaders[-1], "scmk.rig.skin2")         # bent by the same skin
        second = d.fn(0.1, 0.1)[0].children
        self.assertEqual(second[1].child, "face_b.png")                   # re-read each frame

    def test_layer_keeps_its_mesh(self):
        # a bent picture keeps its grid from frame to frame: only the bones' numbers change
        k, rig = self.rig()
        layer = rig.skinned("body.png", rig.pose(0.5))
        first = layer.render(400, 200, 0, 0)
        self.assertEqual(first.mesh, ("grid mesh", 65, 37, 0.0, 0.0, 400, 200, 0.0, 0.0, 1.0, 1.0))
        self.assertEqual(first.shaders, ["renpy.texture", "scmk.rig.skin2"])
        self.assertEqual(first.blits, [(("texture", "body.png"), (0, 0))])
        layer.set_pose(rig.pose(1.0))
        second = layer.render(400, 200, 0.1, 0.1)
        self.assertIs(second.mesh, first.mesh)
        self.assertEqual(layer.meshes_made, 1)
        self.assertEqual(second.uniforms["u_t0"], (10.0, 0.0))            # the root's move at t 1
        self.assertEqual(second.uniforms["u_floor"], 0.001)

    def test_layer_saves_without_its_gpu_state(self):
        # a save pickles a bent layer when Ren'Py's rollback log holds it: its mesh and texture (the graphics card's,
        # which can't be pickled: the save failed) stay out, and are made again when it's next drawn
        k, rig = self.rig()
        layer = rig.skinned("body.png", rig.pose(0.5))
        layer.render(400, 200, 0, 0)
        state = layer.__getstate__()
        self.assertNotIn("_mesh", state)
        self.assertNotIn("_tex", state)
        back = type(layer).__new__(type(layer))
        back.__setstate__(state)
        self.assertIsNone(back._mesh)
        drawn = back.render(400, 200, 0, 0)
        self.assertEqual(drawn.mesh, ("grid mesh", 65, 37, 0.0, 0.0, 400, 200, 0.0, 0.0, 1.0, 1.0))
        self.assertEqual(drawn.blits, [(("texture", "body.png"), (0, 0))])

    def test_new_pose_redraws_the_layer(self):
        # Ren'Py keeps a displayable's render from frame to frame until told otherwise: a kept layer given a new
        # pose (or picture) says so, the same pose doesn't
        k, rig = self.rig()
        layer = rig.skinned("body.png", rig.pose(0.5))
        del self.invalidated[:]
        layer.set_pose(rig.pose(0.5))
        self.assertEqual(self.invalidated, [])
        layer.set_pose(rig.pose(0.6))
        self.assertEqual(self.invalidated, [layer])
        layer.set_picture("body.png")
        self.assertEqual(self.invalidated, [layer])
        layer.set_picture("other.png")
        self.assertEqual(self.invalidated, [layer, layer])

    def test_skin_strength(self):
        # a skin bone's fourth number: how strongly it pulls, near its centre, against the others (a head that
        # must move with its bone, in a skin whose first bone reaches everywhere)
        weak = dict(self.SKIN, skin={"root": [200, 100, 300], "hand": [350, 100, 60]})
        strong = dict(weak, skin={"root": [200, 100, 300], "hand": [350, 100, 60, 40]})
        k, rig_weak = self.rig(skin=weak)
        k2, rig_strong = self.rig(skin=strong)
        pose = rig_weak.pose(1)
        hand = self.apply(pose["hand"], 350, 100)
        far_weak = abs(rig_weak.at(pose, 350, 100)[1] - hand[1])
        far_strong = abs(rig_strong.at(pose, 350, 100)[1] - hand[1])
        self.assertGreater(far_weak, 10)                                   # the root's pull: half way
        self.assertLess(far_strong, 2)                                     # strong: with the hand
        self.assertPoint(rig_strong.at(pose, 0, 0), self.apply(pose["root"], 0, 0), delta=0.5)   # far: the root
        self.assertEqual(rig_strong.skinned("b.png", pose).u["u_c1"], (350.0, 100.0, 60.0, 40.0))
        self.assertIn("u_c0.w", self.registered[-1][1]["vertex_50"])
        for bad in ([350, 100, 60, 0], [350, 100, 60, -1], [350, 100, 60, "x"], [350, 100]):
            self.assertIsNone(self.rig(skin=dict(weak, skin={"root": [200, 100, 300], "hand": bad}))[1])

    def test_detail_bones_dropped_keep_floor(self):
        # Light leaves out the skin's "detail" bones: their points fall to the bones left, the root keeps its floor
        skin = dict(self.SKIN, detail=["hand"])
        k, rig = self.rig(skin=skin)
        self.assertIn("scmk.rig.skin1", [n for n, kw in self.registered])   # made at load, for the light skin
        pose = rig.pose(1)
        self.assertEqual([b[0] for b in rig.drawn_skin()], ["root", "hand"])
        k["persistent"].scmk_g_quality = "light"
        self.assertEqual([b[0] for b in rig.drawn_skin()], ["root"])
        self.assertPoint(rig.at(pose, 350, 100), self.apply(pose["root"], 350, 100))
        layer = rig.skinned("body.png", pose)
        self.assertEqual(layer.shaders[-1], "scmk.rig.skin1")
        self.assertNotIn("u_c1", layer.u)
        # a bone the skin doesn't have, in "detail": not a rig
        self.assertIsNone(self.rig(skin=dict(self.SKIN, detail=["tail"]))[1])

    # ---- dabs (1.3 C): the soft circles a bone's painting became, added to its pull ----------------------------
    def test_dabs_add_to_a_bones_pull(self):
        # (250, 60) is the root's without dabs; a dab of the hand's there (strength 20) makes it the hand's
        k, plain = self.rig()
        k, rig = self.rig(skin=dict(self.SKIN, dabs={"hand": [[250, 60, 20, 20]]}))
        pose = rig.pose(1)
        self.assertPoint(plain.at(pose, 250, 60), self.apply(pose["root"], 250, 60), delta=0.5)
        self.assertPoint(rig.at(pose, 250, 60), self.apply(pose["hand"], 250, 60), delta=0.5)
        self.assertPoint(rig.at(pose, 100, 100), plain.at(pose, 100, 100), delta=1e-6)    # far from it: as before

    def test_dabs_in_the_shader_and_its_numbers(self):
        k, rig = self.rig(skin=dict(self.SKIN, dabs={"hand": [[250, 60, 20, 20], [260, 70, 25, 10]]}))
        made = dict(self.registered)
        self.assertIn("scmk.rig.skin2_d0_2", made)
        self.assertIn("u_d1", made["scmk.rig.skin2_d0_2"]["vertex_50"])
        layer = rig.skinned("body.png", rig.pose(1))
        self.assertEqual(layer.shaders[-1], "scmk.rig.skin2_d0_2")
        self.assertEqual(layer.u["u_d0"], (250.0, 60.0, 20.0, 20.0))
        self.assertEqual(layer.u["u_d1"], (260.0, 70.0, 25.0, 10.0))

    def test_dabs_go_with_a_bone_the_tier_leaves_out(self):
        k, rig = self.rig(skin=dict(self.SKIN, detail=["hand"], dabs={"hand": [[250, 60, 20, 20]]}))
        made = [n for n, kw in self.registered]
        self.assertIn("scmk.rig.skin1", made)                       # light: the hand and its dab left out
        self.assertIn("scmk.rig.skin2_d0_1", made)
        k["persistent"].scmk_g_quality = "light"
        layer = rig.skinned("body.png", rig.pose(1))
        self.assertEqual(layer.shaders[-1], "scmk.rig.skin1")
        self.assertNotIn("u_d0", layer.u)

    def test_dabs_refused(self):
        for dabs in ({"arm": [[1, 1, 5, 1]]},                       # a bone without a circle in "skin"
                     {"tail": [[1, 1, 5, 1]]},                      # not a bone at all
                     {"hand": [[1, 1, 5, 1]] * 9},                   # 9 on one bone
                     {"hand": [[1, 1, 0, 1]]}, {"hand": [[1, 1, 5, -1]]}, {"hand": [[1, 1, 5]]},
                     {"hand": [[1, 1, 5, "x"]]}, {"hand": [1, 1, 5, 1]}, {"hand": "x"}, [["hand", 1]]):
            self.assertIsNone(self.rig(skin=dict(self.SKIN, dabs=dabs))[1], dabs)

    # ---- maps (1.3 D): the exact painting at High and up, sampled at the grid's points into maps.json --------------
    @staticmethod
    def maps(bones, grid=(65, 37), left=True, size=(400, 200)):
        # each bone full (255) on the grid's left half (or everywhere but there), 0 elsewhere
        import base64
        cols, rows = grid
        def one():
            return bytes((255 if (i / float(cols - 1) < 0.5) == left else 0) for j in range(rows) for i in range(cols))
        return {"format": 1, "size": list(size),
                "grids": {"{}x{}".format(*grid): {b: base64.b64encode(one()).decode("ascii") for b in bones}}}

    def mapped_rig(self, data, quality="high", **kw):
        raw = {"rig/maps.json": (data if isinstance(data, bytes) else json.dumps(data).encode("utf-8"))}
        k, motion = self.kit(skin=dict(self.SKIN, maps="maps.json"), raw=raw, **kw)
        k["persistent"].scmk_g_quality = quality
        logged = []
        me = k["scmk"].me
        me.log = logged.append
        return k, motion.rig("rig/skeleton.json", "rig/skin.json"), logged

    def test_maps_pull_at_high(self):
        k, rig, logged = self.mapped_rig(self.maps(["hand"]))
        self.assertEqual(logged, [])
        pose = rig.pose(1)
        self.assertPoint(rig.at(pose, 100, 100), self.apply(pose["hand"], 100, 100), delta=0.5)    # the left half
        self.assertPoint(rig.at(pose, 300, 100), self.apply(pose["root"], 300, 100), delta=0.5)    # not painted
        k["persistent"].scmk_g_quality = "light"                                                     # dabs: as before
        self.assertPoint(rig.at(pose, 100, 100), self.apply(pose["root"], 100, 100), delta=0.5)

    def test_maps_mesh_and_shader(self):
        k, rig, logged = self.mapped_rig(self.maps(["hand"]))
        layer = rig.skinned("body.png", rig.pose(1))
        self.assertEqual(layer.shaders[-1], "scmk.rig.skin2_m1")
        self.assertIn("scmk.rig.skin2_m1", dict(self.registered))
        self.assertNotIn("u_c1", layer.u)
        mesh = layer.render(400, 200, 0, 0).mesh
        self.assertIsInstance(mesh, FakeMesh2)
        self.assertEqual(mesh.layout.attributes, [("a_tex_coord", 2), ("a_m0", 4)])
        self.assertEqual(mesh.points, 65 * 37)
        self.assertEqual(len(mesh.attributes), 65 * 37 * 6)
        self.assertEqual(mesh.attributes[:6], [0.0, 0.0, 1.0, 0.0, 0.0, 0.0])          # point 0: u, v, the hand's 255
        last = mesh.attributes[-6:]
        self.assertEqual(last, [1.0, 1.0, 0.0, 0.0, 0.0, 0.0])
        self.assertEqual(mesh.geometry[-2:], [400.0, 200.0])
        self.assertEqual(len(mesh.triangle_data), 64 * 36 * 6)

    def test_maps_problems_leave_dabs(self):
        import base64
        good = self.maps(["hand"])
        short = json.loads(json.dumps(good))
        short["grids"]["65x37"]["hand"] = base64.b64encode(b"x" * 10).decode("ascii")
        stranger = json.loads(json.dumps(good))
        stranger["grids"]["65x37"]["arm"] = good["grids"]["65x37"]["hand"]        # arm has no circle in "skin"
        many = self.maps(["hand"])
        many["grids"]["65x37"].update({"b{}".format(i): good["grids"]["65x37"]["hand"] for i in range(16)})
        sized = self.maps(["hand"], size=(800, 200))
        for bad in (short, stranger, many, sized, b"not json"):
            k, rig, logged = self.mapped_rig(bad)
            self.assertIsNotNone(rig, bad if isinstance(bad, bytes) else "")
            self.assertEqual(rig.maps, {})
            self.assertEqual(len(logged), 1)
            self.assertIn("maps.json", logged[0])
            self.assertEqual(rig.skinned("body.png", rig.pose(1)).shaders[-1], "scmk.rig.skin2")

    def test_maps_unknown_grid_ignored(self):
        data = self.maps(["hand"])
        data["grids"]["5x5"] = {"hand": "AAAA"}
        k, rig, logged = self.mapped_rig(data)
        self.assertEqual(logged, [])
        self.assertEqual(sorted(rig.maps), ["65x37"])                                # not drawn here: not read
        k["persistent"].scmk_g_quality = "ultra"                                    # 97x55 not in the file: dabs
        self.assertEqual(rig.skinned("body.png", rig.pose(1)).shaders[-1], "scmk.rig.skin2")

    def test_maps_grid_of_its_own(self):
        k, rig, logged = self.mapped_rig(self.maps(["hand"]))
        layer = k["SCMKRigLayer"](rig, "body.png", (33, 9))
        layer.set_pose(rig.pose(1))
        self.assertEqual(layer.shaders[-1], "scmk.rig.skin2")
        self.assertEqual(layer.render(400, 200, 0, 0).mesh[0], "grid mesh")

    def test_maps_follow_the_tier(self):
        k, rig, logged = self.mapped_rig(self.maps(["hand"]))
        layer = rig.skinned("body.png", rig.pose(1))
        kinds = []
        for q in ("high", "light", "high"):
            k["persistent"].scmk_g_quality = q
            layer.set_pose(rig.pose(1))
            mesh = layer.render(400, 200, 0, 0).mesh
            kinds.append((layer.shaders[-1], "maps" if isinstance(mesh, FakeMesh2) else mesh[0]))
        self.assertEqual(kinds, [("scmk.rig.skin2_m1", "maps"), ("scmk.rig.skin2", "grid mesh"),
                                 ("scmk.rig.skin2_m1", "maps")])

    def test_maps_without_the_mesh_api_use_dabs(self):
        k, rig, logged = self.mapped_rig(self.maps(["hand"]), mesh_api=False)
        self.assertEqual(rig.skinned("body.png", rig.pose(1)).shaders[-1], "scmk.rig.skin2")

    def test_maps_any_failure_leaves_dabs(self):
        # review of 1.3 D: anything in maps.json (here a size of Infinity, an OverflowError) costs the maps, not the rig
        bad = self.maps(["hand"])
        bad["size"] = [float("inf"), 200]
        k, rig, logged = self.mapped_rig(bad)
        self.assertIsNotNone(rig)
        self.assertEqual(rig.maps, {})
        self.assertEqual(len(logged), 1)

    # ---- the mesh step: a mesh a tier that follows the painting, from mesh.json beside the skin ----------------
    @staticmethod
    def mesh(bones=("hand",), size=(400, 200), tiers=("light", "medium", "high", "ultra", "extreme")):
        # two squares (left, right) of four triangles each round its centre; each bone full on the left square's points
        import base64, struct
        w, h = size
        pts = [(0, 0), (w / 2.0, 0), (w, 0), (0, h), (w / 2.0, h), (w, h), (w / 4.0, h / 2.0), (3 * w / 4.0, h / 2.0)]
        tris = [(6, 0, 1), (6, 1, 4), (6, 4, 3), (6, 3, 0), (7, 1, 2), (7, 2, 5), (7, 5, 4), (7, 4, 1)]
        vals = bytes([255, 255, 0, 255, 255, 0, 255, 0])
        one = {"points": base64.b64encode(struct.pack("<{}H".format(2 * len(pts)), *[int(round(c * 8)) for p in pts for c in p])).decode(),
               "triangles": base64.b64encode(struct.pack("<{}H".format(3 * len(tris)), *[i for t in tris for i in t])).decode(),
               "index": 16, "bones": list(bones), "values": {b: base64.b64encode(vals).decode() for b in bones}}
        return {"format": 1, "size": list(size), "tiers": {t: dict(one) for t in tiers}}

    def meshed_rig(self, data, quality="high", **kw):
        raw = {"rig/mesh.json": (data if isinstance(data, bytes) else json.dumps(data).encode("utf-8"))}
        k, motion = self.kit(skin=dict(self.SKIN, mesh="mesh.json"), raw=raw, **kw)
        k["persistent"].scmk_g_quality = quality
        logged = []
        k["scmk"].me.log = logged.append
        return k, motion.rig("rig/skeleton.json", "rig/skin.json"), logged

    def test_mesh_pulls_at_every_tier(self):
        k, rig, logged = self.meshed_rig(self.mesh())
        self.assertEqual(logged, [])
        pose = rig.pose(1)
        for q in ("light", "medium", "high", "ultra", "extreme"):
            k["persistent"].scmk_g_quality = q
            self.assertPoint(rig.at(pose, 100, 100), self.apply(pose["hand"], 100, 100), delta=0.5)   # painted, left
            self.assertPoint(rig.at(pose, 398, 100), self.apply(pose["root"], 398, 100), delta=1.0)   # not painted

    def test_mesh_drawn_as_it_is(self):
        k, rig, logged = self.meshed_rig(self.mesh(), quality="light")
        layer = rig.skinned("body.png", rig.pose(1))
        self.assertEqual(layer.shaders[-1], "scmk.rig.skin2_m1")
        mesh = layer.render(400, 200, 0, 0).mesh
        self.assertIsInstance(mesh, FakeMesh2)
        self.assertEqual(mesh.layout.attributes, [("a_tex_coord", 2), ("a_m0", 4)])
        self.assertEqual(mesh.points, 8)
        self.assertEqual(mesh.geometry[:6], [0.0, 0.0, 200.0, 0.0, 400.0, 0.0])
        self.assertEqual(mesh.attributes[:6], [0.0, 0.0, 1.0, 0.0, 0.0, 0.0])          # point 0: u, v, the hand's 255
        self.assertEqual(mesh.triangle_data[:3], [6, 0, 1])
        self.assertEqual(len(mesh.triangle_data), 24)

    def test_mesh_problems_draw_as_before(self):
        import base64
        good = self.mesh()
        sized = self.mesh(size=(800, 200))
        stranger = self.mesh(bones=("hand", "arm"))                                   # arm has no circle in "skin"
        short = json.loads(json.dumps(good))
        short["tiers"]["high"]["values"]["hand"] = base64.b64encode(b"x" * 3).decode()
        outside = json.loads(json.dumps(good))
        import struct
        outside["tiers"]["high"]["triangles"] = base64.b64encode(struct.pack("<3H", 0, 1, 99)).decode()
        cut = json.loads(json.dumps(good))
        cut["tiers"]["high"]["points"] = cut["tiers"]["high"]["points"][:10]
        for bad in (sized, stranger, short, outside, cut, b"not json"):
            k, rig, logged = self.meshed_rig(bad)
            self.assertIsNotNone(rig)
            self.assertEqual(rig.meshes, {})
            self.assertEqual(len(logged), 1)
            self.assertIn("mesh.json", logged[0])
            self.assertEqual(rig.skinned("body.png", rig.pose(1)).shaders[-1], "scmk.rig.skin2")

    def test_mesh_beside_maps(self):
        raw = {"rig/mesh.json": json.dumps(self.mesh()).encode("utf-8"),
               "rig/maps.json": json.dumps(self.maps(["hand"])).encode("utf-8")}
        k, motion = self.kit(skin=dict(self.SKIN, maps="maps.json", mesh="mesh.json"), raw=raw)
        k["persistent"].scmk_g_quality = "high"
        rig = motion.rig("rig/skeleton.json", "rig/skin.json")
        self.assertEqual(rig.skinned("body.png", rig.pose(1)).render(400, 200, 0, 0).mesh.points, 8)   # the mesh's

    def test_mesh_old_save_rig(self):
        # a rig restored from a save made before the mesh step has no meshes: it draws as it did
        k, rig, logged = self.meshed_rig(self.mesh())
        layer = rig.skinned("body.png", rig.pose(1))
        for name in ("meshes", "mesh_file"):
            del rig.__dict__[name]
        layer.after_setstate()
        layer.set_pose(rig.pose(1))
        self.assertEqual(layer.render(400, 200, 0, 0).mesh[0], "grid mesh")

    def test_maps_old_save_layer(self):
        # review of 1.3 D: a layer (and rig) restored from a save made before 1.3 D has no _mapped or maps: it draws
        k, rig, logged = self.mapped_rig(self.maps(["hand"]))
        layer = rig.skinned("body.png", rig.pose(1))
        del layer.__dict__["_mapped"]
        for name in ("maps", "maps_file"):
            del rig.__dict__[name]
        layer.after_setstate()
        layer.set_pose(rig.pose(1))
        self.assertEqual(layer.shaders[-1], "scmk.rig.skin2")
        self.assertEqual(layer.render(400, 200, 0, 0).mesh[0], "grid mesh")

    def test_maps_mesh_calls_that_differ_leave_dabs(self):
        # review of 1.3 D: a Ren'Py whose Mesh2 takes other arguments: the layer draws by dabs, no error screen
        class OtherMesh2(FakeMesh2):
            def __init__(self, *a):
                raise TypeError("Mesh2() takes other arguments here")
        k, rig, logged = self.mapped_rig(self.maps(["hand"]))
        k["renpy"].gl2.gl2mesh2.Mesh2 = OtherMesh2
        layer = rig.skinned("body.png", rig.pose(1))
        mesh = layer.render(400, 200, 0, 0).mesh
        self.assertEqual(mesh[0], "grid mesh")
        self.assertEqual(layer.shaders[-1], "scmk.rig.skin2")

    def test_maps_mesh_time(self):
        # 16 mapped bones at Extreme (129 x 73): the mesh's numbers made in under 50 ms
        import time
        k, rig, logged = self.mapped_rig(self.maps(["hand"], grid=(129, 73)), quality="extreme")
        values = [b"\x80" * (129 * 73)] * 16
        t = time.perf_counter()
        k["_scmk_rig_map_mesh"](400, 200, 129, 73, values)
        self.assertLess(time.perf_counter() - t, 0.05)

    def test_bones_capped_by_the_tier(self):
        # more skin bones than the tier allows: the detail bones go first, then the last ones; the root stays
        skin = dict(self.SKIN, skin={"root": [200, 100, 30], "arm": [300, 100, 30], "hand": [350, 100, 30],
                                     "b4": [10, 10, 5], "b5": [20, 10, 5], "b6": [30, 10, 5], "b7": [40, 10, 5]},
                    detail=["arm"])
        skeleton = json.loads(json.dumps(self.SKELETON))
        skeleton["bones"] += [{"name": n, "parent": "root"} for n in ("b4", "b5", "b6", "b7")]
        k, rig = self.rig(skin=skin, skeleton=skeleton)
        k["persistent"].scmk_g_quality = "light"
        self.assertEqual([b[0] for b in rig.drawn_skin()], ["root", "hand", "b4", "b5", "b6", "b7"])
        k["persistent"].scmk_g_quality = "medium"
        self.assertEqual(len(rig.drawn_skin()), 7)

    def test_detail_bones_go_in_their_listed_order(self):
        # over a tier's bone count, the "detail" bones are left out in the order the skin lists them
        names = ["b{}".format(i) for i in range(1, 10)]
        skeleton = json.loads(json.dumps(self.SKELETON))
        skeleton["bones"] += [{"name": n, "parent": "root"} for n in names]
        sk = {"root": [200, 100, 30]}
        sk.update({n: [10 * i, 10, 5] for i, n in enumerate(names, 1)})
        k, rig = self.rig(skeleton=skeleton, skin=dict(self.SKIN, skin=sk, detail=["b2", "b5"]))
        k["persistent"].scmk_g_quality = "medium"                          # 10 bones, 9 drawn
        self.assertNotIn("b2", [b[0] for b in rig.drawn_skin()])
        self.assertIn("b5", [b[0] for b in rig.drawn_skin()])

    def test_quality_change_rebuilds_mesh(self):
        # Review Focus 2: the tier changed mid-scene: the next frame's mesh is the new tier's grid, no error
        k, rig = self.rig()
        layer = rig.skinned("body.png", rig.pose(0.5))
        self.assertEqual(layer.render(400, 200, 0, 0).mesh[1:3], (65, 37))
        k["persistent"].scmk_g_quality = "light"
        del self.invalidated[:]
        layer.set_pose(rig.pose(0.5))                                        # the same pose: still drawn again
        self.assertEqual(self.invalidated, [layer])
        self.assertEqual(layer.render(400, 200, 0.1, 0.1).mesh[1:3], (17, 10))
        self.assertEqual(layer.meshes_made, 2)
        fixed = rig.skinned("body.png", rig.pose(0.5), grid=(9, 9))          # a grid given: kept at every tier
        self.assertEqual(fixed.render(400, 200, 0, 0).mesh[1:3], (9, 9))

    def test_auto_probe_times_the_screen(self):
        # Auto times the screen's frames (a small probe drawn every frame), not the rig's own redraws (30 a second
        # at Medium): only while a rig has been drawn in the last half second, with a notice once; no rig, no
        # measuring and the probe asks for a redraw only twice a second
        k, rig = self.rig()
        told, redraws = [], []
        k["renpy"].notify = told.append
        k["renpy"].redraw = lambda d, when: redraws.append(when)
        k["renpy"].display.interface = types.SimpleNamespace(frame_time=10.0)
        probe = k["SCMK_AUTO_PROBE"]
        probe.render(1, 1, 0, 0)
        self.assertEqual(redraws, [0.5])
        layers = [rig.skinned("body.png", rig.pose(0.5)), rig.skinned("drops.png", rig.pose(0.5))]
        for i in range(30):
            k["renpy"].display.interface.frame_time = 10.0 + i / 120.0
            if i % 4 == 0:                                                   # the rig redraws 30 times a second
                for layer in layers:
                    layer.render(400, 200, 0, 0)
            probe.render(1, 1, 0, 0)
        self.assertEqual(k["scmk"].motion.quality(), "light")               # measuring: Light first (1.0.1)
        self.assertEqual(len(told), 1)
        self.assertEqual(redraws[-1], 0)
        m = k["SCMK_AUTO"]["m"]
        self.assertAlmostEqual(m.WARM - m._skip, 29 / 120.0)                # every screen frame, once
        k["renpy"].display.interface.frame_time = 20.0                        # the rig gone for long
        probe.render(1, 1, 0, 0)
        self.assertEqual(redraws[-1], 0.5)
        self.assertAlmostEqual(m.WARM - m._skip, 29 / 120.0)

    def test_auto_probe_rests_after_the_drop(self):
        # minors sweep 81: once Auto has settled and dropped its one tier for the session, it has nothing left to
        # measure or watch: the probe looks twice a second again, though a rig is drawn (not every frame)
        k, rig = self.rig()
        redraws = []
        k["renpy"].redraw = lambda d, when: redraws.append(when)
        k["renpy"].display.interface = types.SimpleNamespace(frame_time=10.0)
        key = k["_scmk_auto_key"]()
        k["persistent"].scmk_g_quality_auto = k["dict"]({key: "medium"})          # the store's own dict
        k["persistent"].scmk_g_quality_auto_rate = k["dict"]({key: 60.0})
        k["SCMK_AUTO"].update(target=k["scmk_auto_target"](), dropped=True)
        rig.skinned("body.png", rig.pose(0.5)).render(400, 200, 0, 0)
        probe = k["SCMK_AUTO_PROBE"]
        probe.render(1, 1, 0, 0)
        self.assertEqual(redraws[-1], 0.5)
        k["SCMK_AUTO"]["dropped"] = False                                      # still watching: every frame
        probe.render(1, 1, 0, 0)
        self.assertEqual(redraws[-1], 0)

    def test_held_rig_leaves_the_probe(self):
        # minors sweep 87: a held rig drawn again (its scene's slow poll) isn't a rig moving on screen: only a layer
        # whose pose changed tells Auto, so the probe doesn't keep the screen at its full rate while a pose is held
        k, rig = self.rig()
        face = k["renpy"].display.interface = types.SimpleNamespace(frame_time=10.0)
        layer = rig.skinned("body.png", rig.pose(0.5))
        layer.render(400, 200, 0, 0)
        self.assertEqual(k["SCMK_AUTO"]["seen"], 10.0)
        face.frame_time = 10.1
        layer.set_pose(rig.pose(0.5))                                          # held: the same pose
        layer.render(400, 200, 0, 0)
        self.assertEqual(k["SCMK_AUTO"]["seen"], 10.0)
        face.frame_time = 10.2
        layer.set_pose(rig.pose(0.6))                                          # moving again
        layer.render(400, 200, 0, 0)
        self.assertEqual(k["SCMK_AUTO"]["seen"], 10.2)

    def test_tier_redraw_rate(self):
        # the rig's own displayable draws at the tier's rate (0 = every frame) unless told
        k, rig = self.rig()
        self.assertEqual(rig.displayable("body.png").fn(0, 0)[1], 0)
        k["persistent"].scmk_g_quality = "medium"
        self.assertAlmostEqual(rig.displayable("body.png").fn(0, 0)[1], 1 / 30.0)
        self.assertEqual(rig.displayable("body.png", redraw=0.5).fn(0, 0)[1], 0.5)

    # ---- Extreme: live springs and smooth keys ---------------------------------------------------------------
    SPRING_STROKE = 0.8

    @staticmethod
    def chest_x(phase):
        return -10.0 * (0.5 - 0.5 * math.cos(2 * math.pi * phase))

    def spring_rig(self, scale=(1.6, 1.1), lag=0.0):
        # root, a chest that moves sideways, a breast on it whose keys the spike's spring made (17 keys a stroke,
        # as the bandit's), and the skin's "springs" saying how. lag (of a stroke): the spring chases the chest as
        # it was that much earlier, the breast's offset is from where the chest is now (the spike's lower breast)
        spr = spike_spring(lambda p: self.chest_x(p - lag), self.SPRING_STROKE)
        times = [round(i * 0.05, 4) for i in range(17)]
        skeleton = {"bones": [{"name": "root"}, {"name": "chest", "parent": "root", "x": 100},
                              {"name": "breast", "parent": "chest", "x": 50}],
                    "animations": {"move": {"bones": {
                        "chest": {"translate": [{"time": t, "x": self.chest_x(t / 0.8)} for t in times]},
                        "breast": {"translate": [{"time": t, "x": scale[0] * (spr(t / 0.8) - self.chest_x(t / 0.8)),
                                                  "y": scale[1] * (spr(t / 0.8) - self.chest_x(t / 0.8))}
                                                 for t in times]}}}}}
        skin = dict(self.SKIN, skin={"root": [200, 100, 30], "breast": [350, 100, 30]}, deep=0.4,
                    springs={"breast": {"follow": "chest", "k": 180, "c": 11, "scale": list(scale),
                                        "lag": lag * self.SPRING_STROKE}})
        k, rig = self.rig(skeleton=skeleton, skin=skin)
        now = [100.0]
        rig.spring_time = lambda: now[0]
        return k, rig, now, times

    def test_live_spring_settles_on_baked_keys(self):
        # at Extreme the breast follows the chest on a live spring; at speed 1, after 3 strokes, it's where the keys
        # the spike baked put it (within 0.5 px); a jump of the clock (a load) starts it from the keys again
        k, rig, now, times = self.spring_rig()
        self.assertIsNotNone(rig)
        k["persistent"].scmk_g_quality = "extreme"
        t = 0.0
        for _ in range(3 * 48):                                          # 3 strokes at 60 frames a second
            now[0] += 1 / 60.0
            t += 1 / 60.0
            rig.pose(t, samples=None)
        live_moved = False
        for _ in range(48):
            now[0] += 1 / 60.0
            t += 1 / 60.0
            live = self.apply(rig.pose(t, samples=None)["breast"], 350, 100)
            baked = self.apply(rig.pose(t, samples=None, springs=False, smooth=False)["breast"], 350, 100)
            self.assertPoint(live, baked, delta=0.5)
            live_moved = live_moved or abs(live[0] - 350) > 1
        self.assertTrue(live_moved)
        now[0] += 30.0                                                    # a load: the clock jumped
        live = self.apply(rig.pose(t + 0.3, samples=None)["breast"], 350, 100)
        baked = self.apply(rig.pose(t + 0.3, samples=None, springs=False, smooth=False)["breast"], 350, 100)
        self.assertPoint(live, baked, delta=0.5)

    def test_spring_resets_on_a_clock_jump(self):
        # the animation's clock jumping (a new scene, a restart) while real time runs on: the spring starts again
        # from the keys, as after a real-time gap; the springs' clock is perf_counter (wall-clock changes don't
        # reset them)
        k, rig, now, times = self.spring_rig()
        k["persistent"].scmk_g_quality = "extreme"
        t = 0.0
        for _ in range(3 * 48):
            now[0] += 1 / 60.0
            t += 1 / 60.0
            rig.pose(t, samples=None)
        now[0] += 1 / 60.0
        t += 0.3                                                          # 3/8 of a stroke in one frame
        live = self.apply(rig.pose(t, samples=None)["breast"], 350, 100)
        baked = self.apply(rig.pose(t, samples=None, springs=False, smooth=False)["breast"], 350, 100)
        self.assertPoint(live, baked, delta=0.5)
        import time as _time
        k2, plain = self.rig()
        self.assertIs(plain.spring_time, _time.perf_counter)

    def test_catmull_rom_wraps_a_loop(self):
        # smooth keys of a loop (the last key as the first): the curve's slope is the same on both sides of the
        # seam, no kink where the stroke starts again
        k, rig = self.rig()
        keys = [{"time": 0, "x": 0}, {"time": 0.5, "x": 10}, {"time": 1.5, "x": -4}, {"time": 2, "x": 0}]
        sample, h = k["_scmk_rig_sample"], 1e-4
        left = (sample(keys, 2.0 - 1e-9, ("x",), True)[0] - sample(keys, 2.0 - h, ("x",), True)[0]) / h
        right = (sample(keys, h, ("x",), True)[0] - sample(keys, 0.0, ("x",), True)[0]) / h
        self.assertAlmostEqual(left, right, delta=0.01 * max(abs(left), abs(right), 1.0))
        self.assertNotAlmostEqual(right, 0.0, delta=1.0)                  # a real slope, not a flat end
        open_keys = keys[:3]                                              # not a loop: the end keys as before
        self.assertAlmostEqual(sample(open_keys, 0.25, ("x",), True)[0],
                               0.5 * (2 * 0 + (10 - 0) * 0.5 + (2 * 0 - 5 * 0 + 4 * 10 - (-4)) * 0.25 +
                                      (3 * 0 - 0 - 3 * 10 + (-4)) * 0.125))

    def test_spring_lag_follows_later(self):
        # a spring with a lag chases the chest as it was a moment ago; its offset is from where the chest is now
        k, rig, now, times = self.spring_rig(lag=0.05)
        k["persistent"].scmk_g_quality = "extreme"
        t = 0.0
        for i in range(4 * 48):
            now[0] += 1 / 60.0
            t += 1 / 60.0
            live = self.apply(rig.pose(t, samples=None)["breast"], 350, 100)
            if i >= 3 * 48:
                baked = self.apply(rig.pose(t, samples=None, springs=False, smooth=False)["breast"], 350, 100)
                self.assertPoint(live, baked, delta=0.5)

    def test_spring_reacts_to_speed(self):
        # the spring runs on real time: the stroke twice as fast, the breast lags further behind than its keys
        k, rig, now, times = self.spring_rig()
        k["persistent"].scmk_g_quality = "extreme"
        t, worst = 0.0, 0.0
        for i in range(6 * 48):
            now[0] += 1 / 60.0
            t += 2 / 60.0                                                 # speed 200%
            live = self.apply(rig.pose(t, samples=None)["breast"], 350, 100)
            if i > 3 * 48:
                baked = self.apply(rig.pose(t, samples=None, springs=False, smooth=False)["breast"], 350, 100)
                worst = max(worst, abs(live[0] - baked[0]))
        self.assertGreater(worst, 1.0)

    def test_springs_off_below_extreme(self):
        k, rig, now, times = self.spring_rig()
        k["persistent"].scmk_g_quality = "high"
        for i in range(30):
            now[0] += 1 / 60.0
            got = rig.pose(i / 60.0, samples=None)["breast"]
            want = rig.pose(i / 60.0, samples=None, springs=False, smooth=False)["breast"]
            for a, b in zip(got, want):
                self.assertAlmostEqual(a, b, places=9)

    def test_bad_springs_give_none(self):
        k, rig, now, times = self.spring_rig()
        skin = json.loads(json.dumps(dict(self.SKIN, skin={"root": [200, 100, 30], "hand": [350, 100, 30]})))
        for bad in ({"hand": {"follow": "tail", "k": 180, "c": 11, "scale": [1, 1]}},
                    {"tail": {"follow": "arm", "k": 180, "c": 11, "scale": [1, 1]}},
                    {"hand": {"follow": "arm", "k": -1, "c": 11, "scale": [1, 1]}},
                    {"hand": {"follow": "arm", "k": 180, "c": 11, "scale": [1]}},
                    ["hand"]):
            with self.subTest(bad=bad):
                self.assertIsNone(self.rig(skin=dict(skin, springs=bad))[1])

    def test_catmull_rom_passes_keys(self):
        # Extreme's smooth keys: a curve through every key (the key itself at its time), not straight between
        k, rig = self.rig()
        exact = {t: rig.pose(t, samples=None, smooth=False) for t in (0.0, 1.0, 1.999)}
        k["persistent"].scmk_g_quality = "extreme"
        for t in (0.0, 1.0):
            for bone in ("root", "arm", "hand"):
                for got, want in zip(rig.pose(t, samples=None)[bone], exact[t][bone]):
                    self.assertAlmostEqual(got, want, places=6)
        # (at 0.25: the root's keys are a symmetric loop, whose wrapped curve meets the straight line half way)
        linear = self.apply(rig.pose(0.25, samples=None, smooth=False)["root"], 200, 100)
        curved = self.apply(rig.pose(0.25, samples=None)["root"], 200, 100)
        self.assertPoint(linear, (202.5, 100))
        self.assertGreater(abs(curved[0] - linear[0]), 0.3)
        # a stepped key stays stepped
        for got, want in zip(rig.pose(0.9, samples=None)["hand"], rig.pose(0.9, samples=None)["arm"]):
            self.assertAlmostEqual(got, want, places=9)

    def test_layer_falls_back_without_mesh_api(self):
        # a Ren'Py whose mesh internals differ: the layer draws through a Model, as 0.8 did, with the same numbers
        k, rig = self.rig(mesh_api=False)
        layer = rig.skinned("body.png", rig.pose(0.5))
        self.assertEqual(layer.fallback_model.u["u_floor"], 0.001)
        self.assertEqual(layer.fallback_model.grid, (65, 37))
        del self.invalidated[:]
        layer.set_pose(rig.pose(1.0))
        self.assertEqual(layer.fallback_model.u["u_t0"], (10.0, 0.0))
        self.assertEqual(layer.u, layer.fallback_model.u)
        self.assertIn(layer.fallback_model, self.invalidated)              # Ren'Py would keep its old render

    def test_held_pose_never_redraws(self):
        # Review Focus 1: while the pose is held, the rig asks for no redraws; let go, it moves again at its rate
        k, rig = self.rig()
        held = [True]
        d = rig.displayable("body.png", hold=lambda: held[0], redraw=1 / 30.0)
        self.assertIsNone(d.fn(0, 0)[1])
        held[0] = False
        self.assertAlmostEqual(d.fn(0.1, 0.1)[1], 1 / 30.0)
        self.assertEqual(rig.displayable("body.png").fn(0, 0)[1], 0)      # not given: every frame

    def test_rigid_is_a_matrix_transform(self):
        # a part riding one bone: a Transform with the bone's matrix (Ren'Py's own, no mesh), row-major 4x4
        k, rig = self.rig()
        m = rig.pose(1)["hand"]
        t = rig.rigid("face.png", m)
        self.assertEqual(t.child, "face.png")
        self.assertEqual(t.matrixanchor, (0, 0))
        self.assertEqual(t.xysize, (400, 200))
        a, b, c, d, tx, ty = m
        self.assertEqual(t.matrixtransform, ("Matrix", (a, b, 0, tx, c, d, 0, ty, 0, 0, 1, 0, 0, 0, 0, 1)))
        self.assertEqual(rig.matrix(m), t.matrixtransform)        # for a Transform you keep and move yourself

    def test_hold_keeps_the_deepest_pose(self):
        k, rig = self.rig()
        self.assertEqual(rig.deep, 1.0)                                   # where the bones are furthest out
        now = [50.0]
        c = k["scmk"].motion.Clock(2.0, time=lambda: now[0])
        held = [False]
        d = rig.displayable("body.png", clock=c, hold=lambda: held[0])
        now[0] += 0.5                                                     # a quarter of the stroke: t 0.5
        self.assertEqual(d.fn(0, 0)[0].children[0].u["u_t0"], (5.0, 0.0))
        held[0] = True
        self.assertEqual(d.fn(0, 0)[0].children[0].u["u_t0"], (10.0, 0.0))
        now[0] += 0.7
        self.assertEqual(d.fn(0, 0)[0].children[0].u["u_t0"], (10.0, 0.0))
        held[0] = False
        self.assertNotEqual(d.fn(0, 0)[0].children[0].u["u_t0"], (10.0, 0.0))

    def test_rig_scales_by_the_clocks_amount(self):
        # 1.2: a following clock's force scales the rig's moves (its amount), the setup pose untouched
        k, rig = self.rig()
        now = [50.0]
        c = k["scmk"].motion.Clock(2.0, time=lambda: now[0])
        c.follow(lambda: 1.0)
        for _ in range(20):
            now[0] += 0.3
            c.t()
        seen = []
        orig = rig.pose
        rig.pose = lambda t, anim=None, amount=1.0, **kw: (seen.append(amount), orig(t, anim, amount, **kw))[1]
        d = rig.displayable("body.png", clock=c, amount=0.5)
        d.fn(0, 0)
        self.assertAlmostEqual(seen[-1], 0.5 * 1.15)

    def test_bad_files_give_none(self):
        bad_skin = dict(self.SKIN, skin={"root": [200, 100, 30], "tail": [10, 10, 5]})
        cases = [
            ("missing", dict(raw=None), "rig/none.json"),
            ("bad json", dict(raw={"rig/broken.json": b"{not json"}), "rig/broken.json"),
            ("unknown bone", dict(skin=bad_skin), "rig/skeleton.json"),
        ]
        # keys whose numbers aren't numbers: found when the rig loads, not on every frame it's drawn
        for what, kind, key in (("a word for x", "translate", {"time": 0, "x": "far"}),
                                ("a list for an angle", "rotate", {"time": 0, "value": [1]}),
                                ("a word for y", "translate", {"time": 1, "y": "up"})):
            skeleton = json.loads(json.dumps(self.SKELETON))
            skeleton["animations"]["move"]["bones"]["arm"][kind] = [key]
            # with "deep" set, as a real skin has it, nothing samples the keys while loading
            cases.append((what, dict(skeleton=skeleton, skin=dict(self.SKIN, deep=0.5)), "rig/skeleton.json"))
        for what, kw, path in cases:
            with self.subTest(what):
                k, motion = self.kit(**kw)
                m = k["scmk"].register("RigTest")
                self.assertIsNone(motion.rig(path, "rig/skin.json", mod=m))
                log = _read(os.path.join(k["_tmp"], "mod_logs", "RigTest.txt"), "utf-8")
                self.assertIn("rig", log)
                self.assertEqual(log.count("rig not used"), 1)
        k, motion = self.kit(skin=bad_skin)
        m = k["scmk"].register("RigTest")
        motion.rig("rig/skeleton.json", "rig/skin.json", mod=m)
        self.assertIn("tail", _read(os.path.join(k["_tmp"], "mod_logs", "RigTest.txt"), "utf-8"))

    def test_no_shaders_gives_none(self):
        k, motion = self.kit(shaders=False)                               # a Ren'Py without register_shader
        self.assertIsNone(motion.rig("rig/skeleton.json", "rig/skin.json"))
        k, motion = self.kit()
        k["config"].gl2 = False
        self.assertIsNone(motion.rig("rig/skeleton.json", "rig/skin.json"))

        def refuse(name, **kw):
            raise RuntimeError("no")
        k, motion = self.kit()
        k["renpy"].register_shader = refuse
        self.assertIsNone(motion.rig("rig/skeleton.json", "rig/skin.json"))
        # a renderer without models (found when drawn): the fallback is shown
        k, rig = self.rig()
        k["renpy"].get_renderer_info = lambda: {"renderer": "sw", "models": False}
        self.assertEqual(rig.displayable("body.png", fallback="baked").fn(0, 0)[0], "baked")


class RigScene(unittest.TestCase):
    # scmk.motion.rig_scene: a scene on a rig as data (rigs/<scene>/scene.json), on the synthetic rig of class Rig
    SKELETON, SKIN = Rig.SKELETON, dict(Rig.SKIN, lips=[350, 100])
    kit, apply, assertPoint = Rig.kit, Rig.apply, Rig.assertPoint
    SCENE = {
        "format": 1, "skeleton": "skeleton.json", "skin": "skin.json", "anim": "move",
        "images": "image_x_", "files": "images/scenes/x/",
        "when": {"store": "current_scene.mode", "is": "in"},
        "clock": {"offset": 0.25},
        "hold": {"run": "X_RUN", "freeze": "X_FREEZE"},
        "needs": {"bones": ["root", "arm"], "points": ["lips"], "files": ["img/x/his.webp"]},
        "pictures": {"body": {"file": "images/scenes/x/body.png"}, "his": {"file": "img/x/his.webp"},
                     "clip": {"file": "img/x/clip.webp", "crop": "rig"}, "fold": {"file": "fold.png"},
                     "pink": {"file": "img/x/static.webp", "cut": [300, 80, 40, 40]}},
        "layers": [
            {"for": {"file": "body.png"}, "draw": {"skin": "body"}},
            {"for": {"file_prefix": "cum_"}, "draw": {"skin": "self", "tier": "cum_skinned", "else": {"ride": "arm"}}},
            {"for": {"image_prefix": "head_"}, "draw": {"ride": "hand", "bend": True}},
            {"for": {"image_prefix": "hand_"}, "draw": {"ride": "arm"}},
            {"for": {"image": "penis_in"}, "draw": {"group": [
                {"mask": {"ride": "arm", "picture": "his", "move": "translate", "follow": "lips", "edge": [380, 400],
                          "grid": "shaft_grid"}, "shape": {"skin": "clip"}},
                {"mask": {"skin": "body"}, "shape": {"skin": "fold"}},
                {"mask": {"skin": "fold"}, "shape": {"ref": 0}, "tier": "outline"},
                {"skin": "pink"}]}},
        ],
    }
    PICTURES = ("img/x/f00.webp", "img/x/f01.webp", "img/x/f02.webp",
                "images/scenes/x/body.png", "img/x/his.webp", "img/x/clip.webp", "rig/fold.png",
                "img/x/static.webp")

    def test_rig_scene_skips_a_still_first_animation(self):
        # 0.9.23 (a 0.9.22 minor): SC Mod Studio's New rig puts a zero-length "still" first in the skeleton; a scene
        # without "anim", loaded without a clock (a new scene's "rig"), plays the first animation that has a length
        # instead of being refused for a clock of 0 s
        sk = json.loads(json.dumps(self.SKELETON))
        sk["animations"] = dict([("still", {"bones": {}})] + list(sk["animations"].items()))
        scene = dict(self.SCENE)
        del scene["anim"]
        k, m, s = self.load_scene(scene=scene, skeleton=sk)
        self.assertIsNotNone(s, self.log(k))
        self.assertEqual(s.anim, "move")
        self.assertGreater(s.duration, 0)
        # 0.9.23's review: with a clock given (SC Motion's, a mod's own) nothing changes: the skeleton's first, as
        # before, so a scene whose base is a still first animation under "mix" entries keeps it
        k, m, s = self.load_scene(scene=scene, skeleton=sk, clock=types.SimpleNamespace(period=0.8))
        self.assertIsNotNone(s, self.log(k))
        self.assertEqual(s.anim, "still")

    def test_tutorial_10(self):
        # tutorial 10, "Rigging a game scene for SC Motion" (0.9.22): its page, its line in the index, and the finished
        # mod next to it: a rig of the fight's down picture, made in SC Mod Studio on the game's body_1.png by its path,
        # its scene.json, and the code that hands it to SC Motion (scm_rig_add), harmless without SC Motion
        tut = os.path.join(REPO, "docs", "tutorials")
        page = _read(os.path.join(tut, "10_RIG_A_GAME_SCENE.md"), "utf-8")
        self.assertTrue(page.startswith("# 10. Rigging a game scene for SC Motion"))
        self.assertIn("(10_RIG_A_GAME_SCENE.md)", _read(os.path.join(tut, "README.md"), "utf-8"))
        folder = os.path.join(tut, "files", "10", "MyDownRig")
        base = "assets/MyDownRig/rigs/down/"
        raw = {base + fn: open(os.path.join(folder, *(base + fn).split("/")), "rb").read()
               for fn in ("scene.json", "skeleton.json", "skin.json")}
        scene = json.loads(raw[base + "scene.json"].decode("utf-8"))
        self.assertEqual(scene["images"], "down_")
        self.assertEqual(scene["when"], {"store": "current_scene.body", "is": "down_body"})
        k, motion = Rig("test_tutorial_08").kit(raw=raw)
        s = motion.rig_scene(base + "scene.json", mod=k["scmk"].register("MyDownRig"), apply=False)
        self.assertIsNotNone(s)
        for bone in ("root", "chest", "neck", "leg_l", "leg_r"):
            self.assertIn(bone, s.rig.parent)
        self.assertIn("breathe", s.rig.anims)
        for name in ("body", "strip_0", "strip_4", "legs", "head"):
            self.assertIsNotNone(s.layer_for("image", name), name)
        for name in ("body_hit", "legs_hit", "head_hit", "hit", "background"):
            self.assertIsNone(s.layer_for("image", name), name)     # while she's hit: the game's own pictures
        studio = json.loads(_read(os.path.join(folder, *(base + "studio.json").split("/")), "utf-8"))
        self.assertEqual(studio["picture"], {"game": "images/scenes/down/body_1.png"})
        # the code: one call to SC Motion's scm_rig_add, nothing without SC Motion
        code = python_blocks(os.path.join(folder, "mydownrig_10.rpy"))
        self.assertEqual([p for p, c in code], [9997])
        calls = []
        ns = {"scm_rig_add": lambda key, path, texts, part=None: calls.append((key, path, texts)) or True}
        exec(compile(code[0][1], "mydownrig_10.rpy", "exec"), ns)
        self.assertEqual(len(calls), 1)
        key, path, texts = calls[0]
        self.assertEqual((key, path), ("mydownrig_down", base + "scene.json"))
        for lang in ("en", "ru"):
            self.assertTrue(texts[lang]["name"] and texts[lang]["tip"], lang)
        exec(compile(code[0][1], "mydownrig_10.rpy", "exec"), {})

    def scene_kit(self, scene=None, drop=(), raw_scene=None, extra=None, **kw):
        raw = {p: b"" for p in self.PICTURES if p not in drop}
        raw.update(extra or {})
        raw["rig/scene.json"] = raw_scene if raw_scene is not None else json.dumps(scene or self.SCENE).encode("utf-8")
        k, motion = self.kit(raw=raw, skin=kw.pop("skin", self.SKIN), **kw)
        return k, motion, k["scmk"].register("SceneTest")

    def load_scene(self, scene=None, drop=(), raw_scene=None, skin=None, skeleton=None, extra=None, **kw):
        k, motion, m = self.scene_kit(scene, drop, raw_scene, extra=extra, skin=skin or self.SKIN, skeleton=skeleton)
        return k, m, motion.rig_scene("rig/scene.json", mod=m, apply=False, **kw)

    def ready(self, quality="high", **kw):
        # a loaded scene in its rigged phase, drawn at a quality tier, with Ren'Py's frame time
        k, m, s = self.load_scene(**kw)
        k["AlphaMask"] = lambda child, mask, **kw: types.SimpleNamespace(kind="mask", child=child, mask=mask)
        k["renpy"].display.interface = types.SimpleNamespace(frame_time=1.0)
        k["store"].current_scene = types.SimpleNamespace(mode="in")
        k["persistent"].scmk_g_quality = quality
        return k, m, s

    @staticmethod
    def next_frame(k):
        k["renpy"].display.interface.frame_time += 1.0 / 60

    @staticmethod
    def log(k):
        path = os.path.join(k["_tmp"], "mod_logs", "SceneTest.txt")
        return _read(path, "utf-8") if os.path.exists(path) else ""

    def scene(self, change):
        s = json.loads(json.dumps(self.SCENE))
        change(s)
        return s

    # ---- reading and checking the descriptor (Task 11) --------------------------------------------------------
    def test_scene_self_picture_is_cut(self):
        # stage 2: a skin draw of "self" whose game picture is the one named in "cuts" draws as base + part
        skin = dict(self.SKIN, cuts={"picture": "images/x.png", "bones": {"hand": {}}})
        k, m, s = self.ready(skin=skin, extra={"rig/paint/hand.png": b"png"})
        k["_scmk_rig_read_rgba"] = lambda path: ((RigCut.painting(), 100, 50) if path.endswith("hand.png") else
                                                (bytearray(b"\x10\x20\x30\xff") * (400 * 200), 400, 200))

        class Surface(object):
            def __init__(self, size, alpha):
                self.size = size

            def from_data(self, data):
                pass
        k["renpy"].display.pgrender = types.SimpleNamespace(surface=Surface)
        k["_SCMK_RIG_CUTS"].clear()
        self.assertIsNotNone(s.rig.cut_pictures())
        cut = s.wrap(1, "images/x.png").fn(0, 0)[0]
        base, part = cut.children
        self.assertEqual([b[0] for b in base._skin], ["root"])
        self.assertEqual([b[0] for b in part._skin], ["root", "hand"])
        plain = s.wrap(1, "images/other.png").fn(0, 0)[0]
        self.assertEqual([b[0] for b in plain._skin], ["root", "hand"])

    def test_scene_loads(self):
        k, m, s = self.load_scene()
        self.assertIsNotNone(s)
        self.assertIsNone(s.why)
        self.assertEqual(s.folder, "rig/")
        self.assertEqual(s.rig.size, (400, 200))
        self.assertEqual([l["draw"]["type"] for l in s.layers], ["skin", "skin", "ride", "ride", "group"])
        self.assertEqual([d["type"] for d in s.layers[4]["draw"]["items"]], ["mask", "mask", "mask", "skin"])
        self.assertEqual(s.layers[1]["draw"]["else"]["type"], "ride")
        self.assertEqual(s.layers[2]["for"], {"image_prefix": "head_"})
        self.assertEqual(self.log(k).count("rig scene not used"), 0)

    def test_broken_scene_says_why(self):
        # Review Focus 1: whatever is wrong, the scene isn't used, and the log says what, once
        def layer3(draw):
            return lambda s: s["layers"][3].__setitem__("draw", draw)
        cases = [
            ("bad json", dict(raw_scene=b"{nope"), "JSON"),
            ("format", dict(scene=self.scene(lambda s: s.__setitem__("format", 2))), "format"),
            ("unknown type", dict(scene=self.scene(layer3({"spin": "arm"}))), "spin"),
            ("offset 1", dict(scene=self.frames_scene({"frames": "fr", "offset": 1.0})), "offset"),
            ("offset a word", dict(scene=self.frames_scene({"frames": "fr", "offset": "half"})), "offset"),
            ("pace 0", dict(scene=self.scene(lambda sc: sc.__setitem__("anims", [{"anim": "move", "pace": 0}]))),
             "pace"),
            ("pace 1.5", dict(scene=self.scene(lambda sc: sc.__setitem__("anims", [{"anim": "move", "pace": 1.5}]))),
             "pace"),
            ("shows nothing", dict(scene=self.scene(lambda sc: sc.__setitem__(
                "anims", [{"when": {"shows": "nothing.png"}, "anim": "move"}, {"anim": "move"}]))), "nothing.png"),
            ("shows a number", dict(scene=self.scene(lambda sc: sc.__setitem__(
                "anims", [{"when": {"shows": 3}, "anim": "move"}, {"anim": "move"}]))), "shows"),
            ("mix a word", dict(scene=self.scene(lambda sc: sc.__setitem__(
                "anims", [{"anim": "move", "mix": "yes"}, {"anim": "move"}]))), "mix"),
            # 0.9.18: "strokes" and "loop"
            ("strokes 0", dict(scene=self.scene(lambda sc: sc.__setitem__("anims", [{"anim": "move", "strokes": 0}]))),
             "strokes"),
            ("strokes 1.5", dict(scene=self.scene(lambda sc: sc.__setitem__(
                "anims", [{"anim": "move", "strokes": 1.5}]))), "strokes"),
            ("strokes with pace", dict(scene=self.scene(lambda sc: sc.__setitem__(
                "anims", [{"anim": "move", "strokes": 2, "pace": 2}]))), '"strokes" or "pace"'),
            ("frames strokes 0", dict(scene=self.frames_scene({"frames": "fr", "strokes": 0})), "strokes"),
            ("loop a word", dict(scene=self.frames_scene({"frames": "fr", "loop": "yes"})), "loop"),
            ("loop on a ride", dict(scene=self.scene(layer3({"ride": "arm", "loop": True}))), "loop"),
            ("amount_max -1", dict(scene=self.scene(lambda sc: sc.__setitem__("amount_max", -1))), "amount_max"),
            ("amount_max a word", dict(scene=self.scene(lambda sc: sc.__setitem__("amount_max", "full"))),
             "amount_max"),
            ("no such bone", dict(scene=self.scene(layer3({"ride": "tail"}))), "tail"),
            ("no such picture", dict(scene=self.scene(layer3({"skin": "nope"}))), "nope"),
            ("no such knob", dict(scene=self.scene(layer3({"ride": "arm", "tier": "sparkle"}))), "sparkle"),
            ("needs a file", dict(drop=("img/x/his.webp",)), "his.webp"),
            ("needs a point", dict(scene=self.scene(lambda s: s["needs"].__setitem__("points", ["nose"]))), "nose"),
            ("ref ahead", dict(scene=self.scene(lambda s: s["layers"][4]["draw"]["group"][2].__setitem__(
                "shape", {"ref": 3}))), "ref"),
            ("for what", dict(scene=self.scene(lambda s: s["layers"][3].__setitem__("for", {"who": "x"}))), "for"),
            ("no skeleton", dict(scene=self.scene(lambda s: s.__setitem__("skeleton", "none.json"))), "none.json"),
            ("no animation", dict(scene=self.scene(lambda s: s.__setitem__("anim", "dance"))), "dance"),
            ("anims: no such animation", dict(scene=self.scene(lambda s: s.__setitem__(
                "anims", [{"anim": "waltz"}]))), "waltz"),
            ("when: is and in", dict(scene=self.scene(lambda s: s.__setitem__(
                "when", {"store": "current_scene.mode", "is": "in", "in": ["in"]}))), "when"),
            ("layer when: no store", dict(scene=self.scene(lambda s: s["layers"][3].__setitem__(
                "when", {"is": 1}))), "layer 3"),
            ("freeze a name", dict(scene=self.scene(lambda s: s["hold"].__setitem__("freeze", 5))), "freeze"),
            ("a misspelt key", dict(scene=self.scene(layer3({"ride": "arm", "pciture": "pink"}))), "pciture"),
            ("edge backwards", dict(scene=self.scene(lambda s: s["layers"][4]["draw"]["group"][0]["mask"].__setitem__(
                "edge", [400, 380]))), "edge"),
        ]
        for what, kw, word in cases:
            with self.subTest(what):
                k, m, s = self.load_scene(**kw)
                self.assertIsNone(s)
                log = self.log(k)
                self.assertEqual(log.count("rig scene not used"), 1, log)
                self.assertEqual(log.count("rig not used"), 0, log)
                line = [l for l in log.splitlines() if "rig scene not used" in l][0]
                self.assertIn(word, line)
                self.assertIn("rig/scene.json", line)

    # ---- layers, frames and holds (Task 12) --------------------------------------------------------------------
    def test_layer_types_draw(self):
        k, m, s = self.ready()
        layer = k["SCMKRigLayer"]
        d, delay = s.wrap(0, "game body").fn(0, 0)
        self.assertIsInstance(d, layer)                                      # skin
        self.assertEqual(delay, 0)                                           # high: every frame the screen draws
        hand = s.wrap(3, "the hand").fn(0, 0)[0]                             # ride
        self.assertIsInstance(hand, FakeTransform)
        self.assertEqual((hand.child, hand.matrixanchor, hand.xysize), ("the hand", (0, 0), (400, 200)))
        self.assertEqual(hand.function(hand, 0, 0), 0)                       # its matrix set each time it's drawn
        self.assertEqual(hand.matrixtransform[0], "Matrix")
        shaft = s.wrap(4, "game shaft")
        g = shaft.fn(0, 0)[0]                                                # group
        self.assertEqual(len(g.children), 4)
        self.assertEqual(g.xysize, (400, 200))
        first = g.children[0]                                                # mask: a sliding ride through a skin
        self.assertEqual(first.kind, "mask")
        self.assertIsInstance(first.child, FakeModel)
        self.assertEqual(first.child.shaders, ["renpy.texture", "scmk.rig.slide"])
        self.assertEqual(first.child.grid, (33, 9))                         # the "shaft_grid" knob at high
        self.assertEqual(first.child.u["u_edge"], (380.0, 400.0))
        self.assertIsInstance(first.mask, layer)
        self.assertEqual(first.mask.picture.kwargs["crop"], (0, 0, 400, 200))   # "crop": "rig"
        self.assertIs(g.children[2].mask, first)                             # {"ref": 0}
        pink = g.children[3]
        self.assertIsInstance(pink, layer)
        cut = pink.picture.children[0]                                       # a cut picture, where it was
        self.assertEqual((cut.kwargs["crop"], cut.kwargs["xpos"], cut.kwargs["ypos"]), ((300, 80, 40, 40), 300, 80))
        self.assertIn("scmk.rig.slide", [n for n, kw in self.registered])
        self.next_frame(k)
        self.assertIs(shaft.fn(0, 0)[0], g)                                  # kept from frame to frame

    def test_cut_draw(self):
        k, m, s = self.ready(scene=self.scene(lambda s: s["layers"][3].__setitem__("draw", {"cut": "pink"})))
        d = s.wrap(3, "the hand").fn(0, 0)[0]
        self.assertEqual(d.children[0].kwargs["crop"], (300, 80, 40, 40))

    def test_shared_picture_bent_once(self):
        k, m, s = self.ready()
        body = s.wrap(0, "game body").fn(0, 0)[0]
        g = s.wrap(4, "game shaft").fn(0, 0)[0]
        self.assertIs(g.children[1].child, body)                             # "body": one layer for both

    def test_one_pose_per_frame_across_layers(self):
        k, m, s = self.ready()
        calls, pose = [], s.rig.pose
        s.rig.pose = lambda *a, **kw: calls.append(1) or pose(*a, **kw)
        wraps = [s.wrap(i, "pic {}".format(i)) for i in range(5)]
        for w in wraps:
            w.fn(0, 0)
        self.assertEqual(len(calls), 1)
        self.next_frame(k)
        for w in wraps:
            w.fn(0, 0)
        self.assertEqual(len(calls), 2)

    def test_held_pose_redraws_slowly(self):
        # Review Focus 4: held, the frames come 10 a second, the pose at rest or (frozen) at the deepest moment
        k, m, s = self.ready()
        k["store"].X_RUN, k["store"].X_FREEZE = False, None
        hand = s.wrap(3, "the hand")
        for i in range(5):
            self.assertEqual(s.wrap(i, "p").fn(0, 0)[1], 0.1)
        rider = hand.fn(0, 0)[0]
        self.assertEqual(rider.function(rider, 0, 0), 0.1)
        self.assertEqual(s.pose_now(), s.rig.pose(0.0, "move", 1.0, samples=240))
        k["store"].X_FREEZE = 0.7
        self.next_frame(k)
        hand.fn(0, 0)
        self.assertEqual(s.pose_now(), s.rig.pose(s.deep, "move", 1.0, samples=240))

    def test_release_resumes(self):
        k, m, s = self.ready(quality="medium")
        k["store"].X_RUN = False
        body = s.wrap(0, "game body")
        self.assertEqual(body.fn(0, 0)[1], 0.1)
        k["store"].X_RUN = True
        self.next_frame(k)
        self.assertAlmostEqual(body.fn(0, 0)[1], 1.0 / 30)                   # medium's rate, at once

    def test_scene_tier_change(self):
        # Review Focus 5: high, light, high in one scene: the cum bent, riding, bent; the outline gone and back;
        # the sliding picture's grid from the knob; nothing fails
        k, m, s = self.ready()
        cum, shaft = s.wrap(1, "cum pic"), s.wrap(4, "s")
        bent = cum.fn(0, 0)[0]
        self.assertIsInstance(bent, k["SCMKRigLayer"])
        self.assertEqual(len(shaft.fn(0, 0)[0].children), 4)
        k["persistent"].scmk_g_quality = "light"
        self.next_frame(k)
        rides = cum.fn(0, 0)[0]
        self.assertIsInstance(rides, FakeTransform)
        self.assertEqual(rides.child, "cum pic")
        g = shaft.fn(0, 0)[0]
        self.assertEqual(len(g.children), 3)
        self.assertEqual(g.children[0].child.grid, (9, 3))
        k["persistent"].scmk_g_quality = "high"
        self.next_frame(k)
        self.assertIs(cum.fn(0, 0)[0], bent)
        self.assertEqual(len(shaft.fn(0, 0)[0].children), 4)
        self.assertEqual(self.log(k).count("rig frame failed"), 0)

    def test_bend_when_skinned(self):
        k, m, s = self.ready(skin=dict(self.SKIN, detail=["hand"]))
        head = s.wrap(2, "the head")
        self.assertIsInstance(head.fn(0, 0)[0], k["SCMKRigLayer"])           # the hand bone in the skin: bent
        k["persistent"].scmk_g_quality = "light"                             # light leaves "detail" bones out
        self.next_frame(k)
        self.assertIsInstance(head.fn(0, 0)[0], FakeTransform)               # rides it

    def test_off_draws_the_picture_from_before(self):
        flag = [True]
        k, m, s = self.ready(active=lambda: flag[0])
        body = s.wrap(0, "game body")
        self.assertIsInstance(body.fn(0, 0)[0], k["SCMKRigLayer"])
        flag[0] = False                                                      # the mod says no
        self.assertEqual(body.fn(0, 0), ("game body", None))
        flag[0] = True
        k["store"].current_scene.mode = "out"                                # not the rigged phase (a store value)
        self.assertEqual(body.fn(0, 0), ("game body", None))
        k["store"].current_scene.mode = "in"
        k["renpy"].get_renderer_info = lambda: {"renderer": "sw", "models": False}
        self.assertEqual(body.fn(0, 0), ("game body", None))

    def test_ready_is_on_without_the_phase(self):
        # ready(): the rig may draw here whatever the scene's phase (a viewer asks before it picks the picture the
        # phase reads): the mod's gate and the renderer; on() adds the phase. A gate that fails: no, logged once.
        flag = [True]
        k, m, s = self.ready(active=lambda: flag[0])
        self.assertTrue(s.ready())
        k["store"].current_scene.mode = "out"                                # not the rigged phase
        self.assertTrue(s.ready())
        self.assertFalse(s.on())
        k["store"].current_scene.mode = "in"
        self.assertTrue(s.on())
        flag[0] = False
        self.assertFalse(s.ready())
        flag[0] = True
        k["renpy"].get_renderer_info = lambda: {"renderer": "sw", "models": False}
        self.assertFalse(s.ready())
        self.assertFalse(s.on())

        def broken():
            raise RuntimeError("gate")
        s.active = broken
        self.assertFalse(s.ready())
        self.assertFalse(s.ready())
        self.assertEqual(self.log(k).count("gate"), 1)

    def test_scene_stays_out_of_rollback(self):
        # Ren'Py's rollback log copied a scene's bent layer (and its mesh, the graphics card's) into a save, which
        # failed: the scene and its layers are drawing state, they take no part in rollback (Ren'Py's NoRollback)
        k, m, s = self.ready()
        layer = s.wrap(0, "game body").fn(0, 0)[0]
        self.assertIsInstance(layer, k["SCMKRigLayer"])
        self.assertIsInstance(layer, FakeNoRollback)
        self.assertIsInstance(s, FakeNoRollback)

    def test_frame_error_once_in_the_log(self):
        k, m, s = self.ready()

        def broken(*a, **kw):
            raise RuntimeError("no pose")
        s.rig.pose = broken
        body = s.wrap(0, "game body")
        for i in range(3):
            self.next_frame(k)
            self.assertEqual(body.fn(0, 0), ("game body", k["SCMK_RIG_HOLD_POLL"]))
        log = self.log(k)
        self.assertEqual(log.count("rig frame failed"), 1)
        self.assertIn("no pose", log)

    def test_gate_errors_show_the_picture_from_before(self):
        # Review Focus 1: a mod's own gate or phase function that raises (current_scene gone...) never reaches the
        # player: the game's picture, the reason once in the log; a "when_fn" that names no function is logged once
        def change(s):
            del s["when"]
            s["when_fn"] = "x_phase"
        k, m, s = self.ready(scene=self.scene(change))
        body = s.wrap(0, "game body")

        def broken():
            raise AttributeError("'NoneType' object has no attribute 'penis'")
        k["store"].x_phase = broken
        for i in range(3):
            self.assertEqual(body.fn(0, 0), ("game body", k["SCMK_RIG_HOLD_POLL"]))
            self.assertFalse(s.on())
        self.assertEqual(self.log(k).count("'penis'"), 1)
        del k["store"].x_phase
        for i in range(3):
            self.assertEqual(body.fn(0, 0), ("game body", k["SCMK_RIG_HOLD_POLL"]))
        self.assertEqual(self.log(k).count("x_phase"), 1)
        k2, m2, s2 = self.ready(active=broken)
        self.assertEqual(s2.wrap(0, "game body").fn(0, 0), ("game body", None))

    def test_slide_default_edge(self):
        # without "edge" the slide never fades: an edge the graphics card keeps apart in float32
        def change(s):
            del s["layers"][4]["draw"]["group"][0]["mask"]["edge"]
        k, m, s = self.ready(scene=self.scene(change))
        edge = s.wrap(4, "s").fn(0, 0)[0].children[0].child.u["u_edge"]
        self.assertLess(edge[0] * 1.001, edge[1])

    def test_when_fn(self):
        def change(s):
            del s["when"]
            s["when_fn"] = "x_phase"
        k, m, s = self.ready(scene=self.scene(change))
        body = s.wrap(0, "game body")
        k["store"].x_phase = lambda: False
        self.assertEqual(body.fn(0, 0), ("game body", k["SCMK_RIG_HOLD_POLL"]))
        k["store"].x_phase = lambda: True
        self.assertIsInstance(body.fn(0, 0)[0], k["SCMKRigLayer"])

    # ---- hooking a scene into the game (Task 13) ---------------------------------------------------------------
    def hooked(self):
        k, m, s = self.ready()
        images = k["renpy"].display.image.images
        images.update({("image_x_head_a",): "game head", ("image_x_hand_1",): "game hand",
                       ("image_x_penis_in",): "game shaft", ("image_y_head_a",): "other", ("image_x_feet",): "feet"})
        s.apply()
        return k, m, s, images

    def test_scene_wraps_images_and_files(self):
        k, m, s, images = self.hooked()
        layer = k["SCMKRigLayer"]
        head, hand, shaft = (images[(n,)] for n in ("image_x_head_a", "image_x_hand_1", "image_x_penis_in"))
        self.assertIsInstance(head.fn(0, 0)[0], layer)                       # layer 2: bent (its bone is skinned)
        self.assertEqual(hand.fn(0, 0)[0].child, "game hand")                # layer 3: riding
        self.assertEqual(len(shaft.fn(0, 0)[0].children), 4)                 # layer 4: the group
        k["store"].current_scene.mode = "out"
        self.assertEqual(hand.fn(0, 0), ("game hand", None))
        k["store"].current_scene.mode = "in"
        self.assertEqual(images[("image_y_head_a",)], "other")               # another scene's
        self.assertEqual(images[("image_x_feet",)], "feet")                  # no layer for it
        easy = k["renpy"].easy.displayable
        self.assertIsInstance(easy("images/scenes/x/body.png").fn(0, 0)[0], layer)
        self.assertIsInstance(easy("images\\scenes\\x\\cum_face.png"), FakeDD)
        self.assertEqual(easy("images/scenes/y/body.png"), "images/scenes/y/body.png")
        self.assertEqual(easy("images/scenes/x/bg.png"), "images/scenes/x/bg.png")

    def test_files_hook_catches_transform_paths(self):
        # 0.9.18: Ren'Py's Transform turns a path into a picture with renpy.easy.displayable_or_none, which skips
        # renpy.easy.displayable (an explore panel's Transform(path, fit="contain")): caught by the same rule
        k, m, s, images = self.hooked()
        orn = k["renpy"].easy.displayable_or_none
        self.assertIsInstance(orn("images/scenes/x/body.png").fn(0, 0)[0], k["SCMKRigLayer"])
        self.assertEqual(orn("images/scenes/x/bg.png"), "images/scenes/x/bg.png")       # no layer for it
        self.assertEqual(orn("images/scenes/y/body.png"), "images/scenes/y/body.png")   # another folder
        thing = object()
        self.assertIs(orn(thing), thing)                                    # a displayable passes through
        self.assertIsNone(orn(None))
        wrapped = k["renpy"].easy.displayable("images/scenes/x/body.png")
        self.assertIs(orn(wrapped), wrapped)                                # never a wrapper inside a wrapper

    def test_images_added_later_are_wrapped(self):
        k, m, s, images = self.hooked()
        images[("image_x_hand_2",)] = "new hand"
        s.apply()                                                            # the game's next interaction
        first = images[("image_x_hand_2",)]
        self.assertEqual(first.fn(0, 0)[0].child, "new hand")
        s.apply()
        self.assertIs(images[("image_x_hand_2",)], first)                    # once
        self.assertEqual(len([e for e in k["SCMK_EVERY"] if e[0] is m]), 1)

    def test_two_scenes_one_hook(self):
        k, motion, m = self.scene_kit()
        for i in range(2):
            self.assertIsNotNone(motion.rig_scene("rig/scene.json", mod=m))
        hooks = [h for h in k["SCMK_HOOKS"] if h.mod_obj is m and h.attr == "displayable"]
        self.assertEqual(len(hooks), 1)

    # ---- conditions and animations by the scene's state (Task 22) ------------------------------------------------
    TWO_ANIMS = dict(Rig.SKELETON, animations=dict(Rig.SKELETON["animations"], other={"bones": {
        "root": {"translate": [{"time": 0, "x": 20}, {"time": 1, "x": 30}, {"time": 2, "x": 20}]}}}))

    def test_frames_on_a_still_base(self):
        # 0.9.17: the parts moving are mixed in over a base of no length ("still"): a set of frames still follows the
        # clock's stroke (at rest, half way at the deepest moment); held, the deepest moment or at rest as before
        skeleton = dict(Rig.SKELETON, animations=dict(Rig.SKELETON["animations"], still={"bones": {}}))

        def change(sc):
            sc["pictures"]["fr"] = {"frames": "img/x/f{:02d}.webp", "count": 3, "at": [10, 20]}
            sc["layers"][3]["draw"] = {"frames": "fr"}
            sc["anims"] = [{"when": {"store": "current_scene.mode", "is": "in"}, "anim": "move", "mix": True},
                           {"anim": "still"}]
        k, m, s = self.ready(scene=self.scene(change), skeleton=skeleton)
        self.assertIsNotNone(s, self.log(k))
        self.assertEqual(s.rig.durations["still"], 0)
        k["store"].X_RUN = True
        s.offset = 0.0
        hand = s.wrap(3, "the hand")
        shown = lambda: hand.fn(0, 0)[0].children[0].child.filename
        for phase, frame in ((0.0, "f00"), (0.5, "f02"), (0.25, "f01")):
            s.clock = types.SimpleNamespace(phase=lambda p=phase: p)
            self.next_frame(k)
            self.assertIn(frame, shown(), phase)
        k["store"].X_RUN, k["store"].X_FREEZE = False, 1.0
        self.next_frame(k)
        self.assertIn("f02", shown())
        k["store"].X_FREEZE = None
        self.next_frame(k)
        self.assertIn("f00", shown())

    def test_anim_strokes(self):
        # 0.9.18: an animation slower than the clock ("strokes": 4 clock strokes for one of its own), seamless;
        # "deep" a share of its own stroke; held at its deepest moment
        k, m, s = self.ready(scene=self.scene(lambda sc: sc.__setitem__(
            "anims", [{"anim": "move", "strokes": 4, "deep": 0.5}])))
        self.assertIsNotNone(s, self.log(k))
        d = s.rig.durations["move"]
        k["store"].X_RUN = True
        s.offset = 0.0
        for phase, share in ((1.0, 0.25), (4.0, 0.0), (2.0, 0.5)):
            s.clock = types.SimpleNamespace(phase=lambda p=phase: p)
            self.next_frame(k)
            self.assertAlmostEqual(s._now()["t"], share * d, msg=phase)
        self.assertAlmostEqual(s.depth_now(), 1.0)                          # its deepest moment at phase 2
        k["store"].X_RUN, k["store"].X_FREEZE = False, 1.0
        self.next_frame(k)
        self.assertAlmostEqual(s._now()["t"], 0.5 * d)

    def test_frames_loop(self):
        # 0.9.18: frames that loop (a leak, a drip): first to last, then the first again, not there and back; with
        # "strokes" on their own slower clock; held at rest, the first
        def shown_at(draw, phase):
            k, m, s = self.ready(scene=self.frames_scene(draw))
            self.assertIsNotNone(s, self.log(k))
            k["store"].X_RUN = True
            s.offset = 0.0
            s.clock = types.SimpleNamespace(phase=lambda: phase)
            self.next_frame(k)
            return s.wrap(3, "the hand").fn(0, 0)[0].children[0].child.filename, k, s
        for phase, frame in ((0.0, "f00"), (0.4, "f01"), (0.7, "f02"), (1.0, "f00")):
            self.assertIn(frame, shown_at({"frames": "fr", "loop": True}, phase)[0], phase)
        self.assertIn("f01", shown_at({"frames": "fr", "loop": True, "strokes": 2}, 0.8)[0])
        self.assertIn("f01", shown_at({"frames": "fr", "strokes": 2}, 0.5)[0])     # there and back, slower
        name, k, s = shown_at({"frames": "fr", "loop": True}, 0.7)
        k["store"].X_RUN, k["store"].X_FREEZE = False, None
        self.next_frame(k)
        self.assertIn("f00", s.wrap(3, "the hand").fn(0, 0)[0].children[0].child.filename)

    def test_strokes_on_the_real_clock(self):
        # 0.9.18, found in the hideout's gallery check: the kit's Clock.phase() wraps at every stroke, so "strokes"
        # must read how many strokes have gone too (Clock.t() / period), or a slow loop never gets past its first part
        now = [100.0]
        k, m, s = self.ready(scene=self.scene(lambda sc: sc.__setitem__("anims", [{"anim": "move", "strokes": 4}])))
        self.assertIsNotNone(s, self.log(k))
        clock = k["SCMKClock"](1.0, time=lambda: now[0])
        s.clock, s.offset = clock, 0.0
        k["store"].X_RUN = True
        now[0] += 2.25                                                      # two strokes and a quarter gone
        self.next_frame(k)
        self.assertAlmostEqual(clock.phase(), 0.25)
        self.assertAlmostEqual(s._now()["t"], (2.25 / 4) * s.rig.durations["move"])
        self.assertAlmostEqual(s.share_now(0.0, 2), (2.25 / 2) % 1.0)

    def test_subrig_strokes(self):
        # 0.9.18: a scene's own rig slower than the clock ("strokes": 3)
        rigs = {"tongue": {"skeleton": "tongue/skeleton.json", "skin": "tongue/skin.json", "anim": "lick",
                           "strokes": 3}}
        k, m, s = self.ready(scene=self.tongue_scene(rigs=rigs), extra=self.tongue_files())
        self.assertIsNotNone(s, self.log(k))
        sub = s.subrigs["tongue"]
        s.clock, s.offset = types.SimpleNamespace(phase=lambda: 1.0), 0.0
        k["store"].X_RUN = True
        self.next_frame(k)
        d = sub.durations["lick"]
        self.assertEqual(s.subpose_now("tongue"), sub.pose(d / 3.0, "lick", 1.0, samples=240))

    def test_shows(self):
        # 0.9.17: {"shows": name} holds while that picture of the game is on screen: one of the scene's layers drew it
        # within the last SCMK_RIG_SHOWS_FOR seconds (a cinematic's pose, a picture in one of several slots)
        def change(sc):
            sc["anims"] = [{"when": {"shows": ["cum_a.png", "body.png"]}, "anim": "other"}, {"anim": "move"}]
        k, m, s = self.ready(scene=self.scene(change), skeleton=self.TWO_ANIMS)
        self.assertIsNotNone(s, self.log(k))
        self.assertEqual(k["SCMK_RIG_SHOWS_FOR"], 0.25)
        frame = k["renpy"].display.interface
        self.assertFalse(s.shows("body.png"))
        self.assertEqual(s.anim_now(), "move")
        s.wrap(0, "game body", "body.png").render(100, 100, 0, 0)        # drawn (0.9.18: its render, not prediction)
        self.assertTrue(s.shows("body.png"))
        self.assertEqual(s.anim_now(), "other")
        frame.frame_time += 0.2
        self.assertTrue(s.cond({"shows": "body.png"}))
        frame.frame_time += 0.11
        self.assertFalse(s.shows("body.png"))
        s.wrap(2, "a head", "head_main").render(100, 100, 0, 0)   # an image layer: the image name drawn, not its prefix
        self.assertTrue(s.shows("head_main"))
        self.assertFalse(s.shows("head_"))

    def test_shows_only_when_drawn(self):
        # 0.9.17's review, minor: Ren'Py calls a DynamicDisplayable's function to predict and to visit too: only a
        # picture really drawn (its render) is on screen
        k, m, s = self.ready()
        w = s.wrap(0, "game body", "body.png")
        w.fn(0, 0)                                                         # predicted or visited
        self.assertFalse(s.shows("body.png"))
        w.render(100, 100, 0, 0)
        self.assertTrue(s.shows("body.png"))

    def test_wrapped_picture_saves(self):
        # 1.0.1 (a player's bug): a game picture made from its file path comes back wrapped by the scene; kept in
        # anything a save writes, the save failed with "Can't get local object '_scmk_rs_frame_class.<locals>.
        # SCMKRigFrame'" (a class made inside a function, and its drawing function a closure). It saves as the game's
        # picture with what finds its scene again: no closure, no local class in it
        import pickle
        k, m, s = self.ready()
        w = s.wrap(0, "game body", "body.png")
        fn, args = w.__reduce__()
        self.assertIs(fn, k["_scmk_rs_restore"])
        self.assertEqual(args, (m.id, s.path, 0, "body.png", "game body"))
        pickle.dumps(args)                                       # all plain: the game's picture, names and a number
        back = fn(*args)                                         # loaded: drawn by the same scene's layer again
        back.render(100, 100, 0, 0)
        self.assertTrue(s.shows("body.png"))
        self.assertIsInstance(back.fn(0, 0)[0], k["SCMKRigLayer"])
        # the scene gone (its mod off, or not loaded): the game's own picture
        self.assertEqual(fn("NoSuchMod", s.path, 0, "body.png", "game body"), "game body")
        self.assertEqual(fn(m.id, s.path, 99, "body.png", "game body"), "game body")

    # ---- reloaded in place (1.1, the live link) ---------------------------------------------------------------------
    def test_reload_swaps_in_place(self):
        k, m, s = self.ready()
        w = s.wrap(0, "game body", "body.png")
        before, old_rig = w.fn(0, 0)[0], s.rig
        self.assertIsInstance(before, k["SCMKRigLayer"])
        self.assertEqual(s._gen, 0)
        moved = dict(self.SKIN, skin={"root": [200, 100, 40], "hand": [350, 100, 30]})      # a circle changed
        k["renpy"]._files["rig/skin.json"] = json.dumps(moved).encode("utf-8")
        self.assertIsNone(s.reload())
        self.assertEqual(s._gen, 1)
        self.assertIsNot(s.rig, old_rig)
        self.assertNotEqual(s.rig.skin, old_rig.skin)
        self.assertIs(s, k["_SCMK_RS_SCENES"][(m.id, s.path)])            # the same object: what holds it keeps it
        after = w.fn(0, 0)[0]
        self.assertIsInstance(after, k["SCMKRigLayer"])
        self.assertIsNot(after, before)                                    # the frame's kept layer made again
        self.assertIs(w.fn(0, 0)[0], after)                                # and kept from then on

    def test_reload_broken_keeps_the_last_good(self):
        k, m, s = self.ready()
        w = s.wrap(0, "game body", "body.png")
        before = w.fn(0, 0)[0]
        rig, layers = s.rig, s.layers
        k["renpy"]._files["rig/skin.json"] = b"{not json"
        why = s.reload()
        self.assertIn("rig/skin.json", why)
        self.assertIn("not valid JSON", why)
        self.assertIs(s.rig, rig)
        self.assertIs(s.layers, layers)
        self.assertEqual(s._gen, 0)
        self.assertIs(w.fn(0, 0)[0], before)                               # still drawn as before
        self.assertIn("not reloaded", self.log(k))

    def test_reload_with_other_layers_asks_for_the_scripts(self):
        # review of 1.1, Important 7: the game's pictures are bound to the scene's layers by place: layers added,
        # taken out or moved (or other "images"/"files") aren't swapped in, the scene says the scripts must reload
        k, m, s = self.ready()
        w = s.wrap(0, "game body", "body.png")
        before = w.fn(0, 0)[0]
        fewer = self.scene(lambda d: d["layers"].pop(1))
        k["renpy"]._files["rig/scene.json"] = json.dumps(fewer).encode("utf-8")
        self.assertEqual(s.reload(), k["SCMK_RS_LAYERS_CHANGED"])
        self.assertEqual(s._gen, 0)
        self.assertIs(w.fn(0, 0)[0], before)

    def test_read_files_lists_what_the_scene_reads(self):
        sc = self.scene(lambda d: d["pictures"].update({"f": {"frames": "img/x/f{:02d}.webp", "count": 3, "at": [0, 0]},
                                                        "big": {"file": "img/X/Big.webp"}}))
        k, m, s = self.load_scene(scene=sc, extra={"img/X/Big.webp": b""})
        self.assertLessEqual({"rig/scene.json", "rig/skeleton.json", "rig/skin.json", "images/scenes/x/body.png",
                              "img/x/his.webp", "img/x/clip.webp", "rig/fold.png", "img/x/static.webp",
                              "img/x/f00.webp", "img/x/f02.webp", "img/x/big.webp"}, s.read_files())
        self.assertTrue(all(p == p.lower() for p in s.read_files()))

    def test_read_files_lists_the_maps(self):
        # 1.3 D: a skin naming a maps.json: the scene reads it too (a mod's packing and checks must carry it)
        k, m, s = self.load_scene(skin=dict(self.SKIN, maps="maps.json"),
                                  extra={"rig/maps.json": b'{"format": 1, "size": [400, 200], "grids": {}}'})
        self.assertIn("rig/maps.json", s.read_files())

    def test_layer_polls_while_ready(self):
        # 0.9.17's review, minor: a layer drawn while the scene's phase is off asked for no redraw and stayed the game's
        # picture for the whole interaction even when "shows" turned true a frame later; while the rig may draw here
        # (ready), it polls
        k, m, s = self.ready(scene=self.scene(lambda sc: sc.__setitem__("when", {"shows": "body.png"})))
        hand = s.wrap(3, "the hand")
        self.assertEqual(hand.fn(0, 0), ("the hand", k["SCMK_RIG_HOLD_POLL"]))
        k["store"].X_RIG_ON = False
        s.active = lambda: False                                           # not ready: no poll, as before
        self.assertEqual(hand.fn(0, 0), ("the hand", None))

    def test_shows_prefers_the_newest(self):
        # 0.9.17's review, minor: during a dissolve both pictures are drawn; the animation of the one that came on screen
        # last wins (the first entry in the list did, so the leg's motion stayed until the old hand had faded)
        def change(sc):
            sc["anims"] = [{"when": {"shows": "body.png"}, "anim": "move"}, {"when": {"shows": "cum_a.png"}, "anim": "other"},
                           {"anim": "move"}]
        k, m, s = self.ready(scene=self.scene(change), skeleton=self.TWO_ANIMS)
        frame = k["renpy"].display.interface
        body, cum = s.wrap(0, "game body", "body.png"), s.wrap(1, "game cum", "cum_a.png")
        body.render(100, 100, 0, 0)
        self.assertEqual(s.anim_now(), "move")
        frame.frame_time += 0.1
        body.render(100, 100, 0, 0)
        cum.render(100, 100, 0, 0)                                        # both on screen, the cum newer
        self.next_frame(k)
        self.assertEqual(s.anim_now(), "other")

    def test_shows_after_a_long_frame(self):
        # 0.9.17's review, minor: a frame longer than SCMK_RIG_SHOWS_FOR (a hitch, a restored window) dropped the motion
        # for that frame: drawn in the frame before counts too
        k, m, s = self.ready()
        frame = k["renpy"].display.interface
        s.wrap(0, "game body", "body.png").render(100, 100, 0, 0)
        frame.frame_time += 0.6
        self.assertTrue(s.shows("body.png"))
        frame.frame_time += 0.02                                           # the next frame, not drawn again
        self.assertFalse(s.shows("body.png"))

    def test_shows_forgets_a_visit_long_ago(self):
        # minors sweep 96: the frame before is Ren'Py's frame before this one, not the last frame the scene was asked
        # about: back after minutes away, the last visit's pictures aren't on screen in the first frame back
        k, m, s = self.ready()
        frame, config = k["renpy"].display.interface, k["renpy"].config
        config.frames = 100
        body = s.wrap(0, "game body", "body.png")
        body.render(100, 100, 0, 0)
        frame.frame_time += 300.0
        config.frames += 9000                                              # other screens drawn meanwhile
        self.assertFalse(s.shows("body.png"))
        body.render(100, 100, 0, 0)
        frame.frame_time += 0.6                                            # a long frame right after: still counts
        config.frames += 1
        self.assertTrue(s.shows("body.png"))

    def test_layer_polls_only_for_shows_or_a_function(self):
        # minors sweep 97: off by a store value only (it changes with the game's next interaction, which draws the
        # picture again anyway), a layer asks for no redraw; with "shows" anywhere in the scene (or a "when_fn") it
        # polls, since another picture drawn can turn it on
        k, m, s = self.ready()
        k["store"].current_scene.mode = "out"
        self.assertEqual(s.wrap(0, "game body").fn(0, 0), ("game body", None))
        k, m, s = self.ready(scene=self.scene(lambda sc: sc["layers"][3].__setitem__("when", {"shows": "body.png"})))
        k["store"].current_scene.mode = "out"
        self.assertEqual(s.wrap(0, "game body").fn(0, 0), ("game body", k["SCMK_RIG_HOLD_POLL"]))

    def test_anims_a_later_check_failing_keeps_the_first(self):
        # minors sweep 98: the first plain entry of "anims" that holds plays, though a later entry's check throws
        class Scene(object):
            mode = "in"

            @property
            def broken(self):
                raise RuntimeError("no such part now")

        def change(sc):
            sc["anims"] = [{"when": {"store": "current_scene.mode", "is": "in"}, "anim": "other"},
                           {"when": {"store": "current_scene.broken", "is": 1}, "anim": "move"}]
        k, m, s = self.ready(scene=self.scene(change), skeleton=self.TWO_ANIMS)
        k["store"].current_scene = Scene()
        self.assertEqual(s.anim_now(), "other")
        Scene.mode = "out"                                                 # the first doesn't hold: the check fails
        self.assertEqual(s.anim_now(), "move")                             # the scene's "anim", said once
        self.assertEqual(self.log(k).count("no such part now"), 1)

    def test_files_hook_picks_the_scene_that_is_on(self):
        # minors sweep 85: two scenes of one mod share a folder and a file name, told apart by "when": the file is
        # wrapped for the scene that is on, not the first one loaded
        other = self.scene(lambda sc: sc.__setitem__("when", {"store": "current_scene.mode", "is": "out"}))
        k, motion, m = self.scene_kit(extra={"rig/other.json": json.dumps(other).encode("utf-8")})
        first = motion.rig_scene("rig/other.json", mod=m, apply=False)
        second = motion.rig_scene("rig/scene.json", mod=m, apply=False)
        k["AlphaMask"] = lambda child, mask, **kw: types.SimpleNamespace(kind="mask", child=child, mask=mask)
        k["renpy"].display.interface = types.SimpleNamespace(frame_time=1.0)
        k["store"].current_scene = types.SimpleNamespace(mode="in")
        k["persistent"].scmk_g_quality = "high"
        first.apply()
        second.apply()
        easy = k["renpy"].easy.displayable
        self.assertIsInstance(easy("images/scenes/x/body.png").fn(0, 0)[0], k["SCMKRigLayer"])
        k["store"].current_scene.mode = "out"                              # the first is on now
        self.assertIsInstance(easy("images/scenes/x/body.png").fn(0, 0)[0], k["SCMKRigLayer"])
        k["store"].current_scene.mode = "neither"                          # none on: the first, as before
        self.assertEqual(easy("images/scenes/x/body.png").fn(0, 0)[0], "images/scenes/x/body.png")

    def test_when_in(self):
        # the scene's phase as one of several values (a picture and its cum version)
        k, m, s = self.ready(scene=self.scene(lambda s: s.__setitem__(
            "when", {"store": "current_scene.mode", "in": ["in", "deep"]})))
        body = s.wrap(0, "game body")
        for mode, drawn in (("in", True), ("deep", True), ("out", False)):
            k["store"].current_scene.mode = mode
            self.assertEqual(isinstance(body.fn(0, 0)[0], k["SCMKRigLayer"]), drawn, mode)

    def test_layer_when(self):
        # a layer of its own condition: the rig draws it only while that holds too, the rest of the scene as before
        k, m, s = self.ready(scene=self.scene(lambda s: s["layers"][3].__setitem__(
            "when", {"store": "current_scene.hand", "is": "up"})))
        hand, body = s.wrap(3, "the hand"), s.wrap(0, "game body")
        k["store"].current_scene.hand = "down"
        self.assertEqual(hand.fn(0, 0), ("the hand", None))
        self.assertIsInstance(body.fn(0, 0)[0], k["SCMKRigLayer"])
        k["store"].current_scene.hand = "up"
        self.assertIsInstance(hand.fn(0, 0)[0], FakeTransform)

    def test_anims_pick_by_condition(self):
        # the animation each frame: the first entry whose condition holds, the last (no condition) otherwise; held
        # at rest, the two animations' rest poses differ
        def change(s):
            s["anims"] = [{"when": {"store": "current_scene.hole", "is": "b"}, "anim": "other"}, {"anim": "move"}]
        k, m, s = self.ready(scene=self.scene(change), skeleton=self.TWO_ANIMS)
        k["store"].X_RUN = False
        k["store"].current_scene.hole = "a"
        s.wrap(0, "game body").fn(0, 0)
        self.assertEqual(s.anim_now(), "move")
        self.assertEqual(s.pose_now(), s.rig.pose(0.0, "move", 1.0, samples=240))
        k["store"].current_scene.hole = "b"
        self.next_frame(k)
        self.assertEqual(s.anim_now(), "other")
        self.assertEqual(s.pose_now(), s.rig.pose(0.0, "other", 1.0, samples=240))
        self.assertNotEqual(s.pose_now()["root"], s.rig.pose(0.0, "move", 1.0, samples=240)["root"])

    def test_one_failing_mix_keeps_the_others(self):
        # 0.9.16 (0.9.15's review): a mixed animation whose check fails is left out alone (once in the log); the mixes
        # after it still play
        class Broken(object):
            def __getattr__(self, name):
                raise RuntimeError("no " + name)

        def change(sc):
            sc["anims"] = [{"when": {"store": "broken.x", "is": 1}, "anim": "move", "mix": True},
                           {"anim": "move", "mix": True}, {"anim": "move"}]
        k, m, s = self.ready(scene=self.scene(change))
        k["store"].broken = Broken()
        self.assertEqual(s.anims_now(), [("move", 1), ("move", 1)])
        s.anims_now()
        self.assertEqual(self.log(k).count("mixed animation's check failed"), 1)

    def test_anims_mix(self):
        # 0.9.15: "mix" entries whose condition holds are added on top of the first plain entry that holds, each at
        # its own pace; held, each part at its own deepest moment (frozen) or at rest
        def change(s):
            s["anims"] = [{"when": {"store": "current_scene.hole", "is": "b"}, "anim": "other", "mix": True},
                          {"when": {"store": "current_scene.mix2", "is": True}, "anim": "other", "mix": True,
                           "pace": 2},
                          {"anim": "move"}]
        k, m, s = self.ready(scene=self.scene(change), skeleton=self.TWO_ANIMS)
        s.clock, s.offset = types.SimpleNamespace(phase=lambda: 0.25), 0.0
        cs = k["store"].current_scene
        cs.hole, cs.mix2 = "a", False
        self.assertEqual(s.anims_now(), [("move", 1)])
        self.assertEqual(s.pose_now(), s.rig.pose(0.25 * s.rig.durations["move"], "move", 1.0, samples=240))
        cs.hole = "b"
        self.next_frame(k)
        self.assertEqual(s.anims_now(), [("move", 1), ("other", 1)])
        d = s.rig.durations
        self.assertEqual(s.pose_now(), s.rig.pose_mix([("move", 0.25 * d["move"]), ("other", 0.25 * d["other"])],
                                                      1.0, samples=240))
        self.assertEqual(s.anim_now(), "move")                           # the frames follow the base
        k["store"].X_RUN, k["store"].X_FREEZE = False, 1.0
        self.next_frame(k)
        self.assertEqual(s.pose_now(), s.rig.pose_mix([("move", s.deep_of("move")), ("other", s.deep_of("other"))],
                                                      1.0, samples=240))

    # ---- rigs inside a scene (0.9.15): a tongue on a skin of its own ------------------------------------------------
    TONGUE_SKELETON = {
        "skeleton": {"spine": "4.1.00"},
        "bones": [{"name": "root"}, {"name": "tip", "parent": "root", "x": 40}],
        "animations": {"lick": {"bones": {
            "tip": {"translate": [{"time": 0, "y": 0}, {"time": 1, "y": 10}, {"time": 2, "y": 0}]}}}},
    }
    TONGUE_SKIN = {"size": [400, 200], "root_floor": 0.001, "skin": {"root": [200, 100, 30], "tip": [240, 100, 30]}}

    def tongue_scene(self, draw=None, needs=None, rigs=None):
        def change(s):
            s["rigs"] = rigs if rigs is not None else {
                "tongue": {"skeleton": "tongue/skeleton.json", "skin": "tongue/skin.json", "anim": "lick"}}
            s["pictures"]["t"] = {"file": "img/x/his.webp"}
            s["layers"][3]["draw"] = draw or {"rig": "tongue", "picture": "t", "ride": "arm"}
            if needs is not None:
                s["needs"]["rigs"] = needs
        return self.scene(change)

    def tongue_files(self, drop=()):
        files = {"rig/tongue/skeleton.json": json.dumps(self.TONGUE_SKELETON).encode("utf-8"),
                 "rig/tongue/skin.json": json.dumps(self.TONGUE_SKIN).encode("utf-8")}
        return {p: v for p, v in files.items() if p not in drop}

    def test_read_files_lists_a_small_rig_s_maps_beside_its_skin(self):
        # review of 1.3 D (minor): a small rig whose skin sits in a subfolder: its maps file is listed there too
        files = self.tongue_files()
        files["rig/tongue/skin.json"] = json.dumps(dict(self.TONGUE_SKIN, maps="maps.json")).encode("utf-8")
        files["rig/tongue/maps.json"] = b'{"format": 1, "size": [400, 200], "grids": {}}'
        k, m, s = self.load_scene(scene=self.tongue_scene(), extra=files)
        self.assertIn("rig/tongue/maps.json", s.read_files())
        self.assertNotIn("rig/maps.json", s.read_files())

    def test_subrig_bends_its_picture(self):
        # a draw {"rig": name, "picture": ..., "ride": bone}: the picture bent by that rig's own skin, posed by its own
        # animation at the scene's clock ("offset" strokes on), riding the main rig's bone; held, held too
        k, m, s = self.ready(scene=self.tongue_scene(), extra=self.tongue_files())
        self.assertIsNotNone(s, self.log(k))
        sub = s.subrigs["tongue"]
        s.clock, s.offset = types.SimpleNamespace(phase=lambda: 0.25), 0.0
        k["store"].current_scene.hand = "x"
        shown = s.wrap(3, "game hand").fn(0, 0)[0]
        self.assertIsInstance(shown, FakeTransform)                     # riding the main rig's "arm"
        self.assertIsInstance(shown.child, k["SCMKRigLayer"])           # bent by the tongue's own skin
        shown.function(shown, 0.0, 0.0)
        self.assertEqual(shown.matrixtransform, s.rig.matrix(s.pose_now()["arm"]))
        d = sub.durations["lick"]
        self.assertEqual(s.subpose_now("tongue"), sub.pose(0.25 * d, "lick", 1.0, samples=240))
        self.assertEqual(s.subpose_now("tongue", 0.35), sub.pose(0.6 * d, "lick", 1.0, samples=240))
        k["store"].X_RUN, k["store"].X_FREEZE = False, 1.0
        self.next_frame(k)
        self.assertEqual(s.subpose_now("tongue"), sub.pose(sub.deep, "lick", 1.0, samples=240))

    def test_picture_at(self):
        # 0.9.15: a picture smaller than the rig's, placed at "at" (a man's head, a tongue); a wrong "at" refuses
        k, m, s = self.ready(scene=self.scene(lambda sc: sc["pictures"].__setitem__(
            "small", {"file": "img/x/his.webp", "at": [30, 40]})))
        d = s._picture("small", lambda: None)
        self.assertEqual((d.xysize, d.children[0].pos), ((400, 200), (30, 40)))
        k, m, s = self.load_scene(scene=self.scene(lambda sc: sc["pictures"].__setitem__(
            "small", {"file": "img/x/his.webp", "at": [30]})))
        self.assertIsNone(s)
        self.assertIn('"at" is [x, y]', self.log(k))

    def test_picture_matrix(self):
        # 0.9.16: a picture laid out by one fixed affine: a man's whole shaft mapped onto the part of it the game draws
        # outside her (its own length and width)
        k, m, s = self.ready(scene=self.scene(lambda sc: sc["pictures"].__setitem__(
            "turned", {"file": "img/x/his.webp", "matrix": [0, -2, 2, 0, 53, 4]})))
        self.assertIsNotNone(s, self.log(k))
        d = s._picture("turned", lambda: None)
        self.assertIsInstance(d, FakeTransform)
        self.assertEqual((d.matrixanchor, d.xysize), ((0, 0), (400, 200)))
        got = d.matrixtransform[1]
        want = s.rig.matrix((0.0, -2.0, 2.0, 0.0, 53.0, 4.0))[1]      # (x, y) -> (-2y + 53, 2x + 4): (10, 20) to (13, 24)
        for a, b in zip(got, want):
            self.assertAlmostEqual(a, b, places=9)
        self.assertIs(s._picture("turned", lambda: None), d)                # made once
        for bad, word in (({"matrix": [1, 0, 0, 1, 0]}, "matrix"), ({"matrix": "x"}, "matrix"),
                          ({"matrix": [1, 2, 2, 4, 0, 0]}, "flat")):
            k, m, s = self.load_scene(scene=self.scene(lambda sc: sc["pictures"].__setitem__(
                "turned", dict({"file": "img/x/his.webp"}, **bad))))
            self.assertIsNone(s, bad)
            self.assertIn(word, self.log(k))
        # 0.9.16's review: a set of frames was read without its "matrix", silently; now refused
        k, m, s = self.load_scene(scene=self.scene(lambda sc: sc["pictures"].__setitem__(
            "fr", {"frames": "img/x/f{:02d}.webp", "count": 3, "at": [10, 20], "matrix": [1, 0, 0, 1, 0, 0]})))
        self.assertIsNone(s)
        self.assertIn('a set of frames takes no "matrix"', self.log(k))

    def test_subrig_checked(self):
        # a scene's own rig is checked when it loads: its files, a draw naming one it hasn't, "needs" "rigs"
        cases = [
            ("no skeleton", dict(scene=self.tongue_scene(), extra=self.tongue_files(drop=("rig/tongue/skeleton.json",))),
             "tongue/skeleton.json"),
            ("unknown rig", dict(scene=self.tongue_scene(draw={"rig": "nope", "picture": "t"}), extra=self.tongue_files()),
             "nope"),
            ("needs a rig", dict(scene=self.tongue_scene(needs=["tongue", "lips_rig"]), extra=self.tongue_files()),
             "lips_rig"),
            ("no such animation", dict(scene=self.tongue_scene(rigs={"tongue": {
                "skeleton": "tongue/skeleton.json", "skin": "tongue/skin.json", "anim": "kiss"}}),
                extra=self.tongue_files()), "kiss"),
            # 0.9.15's review: a scene's own rig made on a smaller picture would be drawn at the screen's top left
            ("another size", dict(scene=self.tongue_scene(), extra=dict(self.tongue_files(), **{
                "rig/tongue/skin.json": json.dumps(dict(self.TONGUE_SKIN, size=[100, 50])).encode("utf-8")})),
             "its picture is 100x50, the scene's is 400x200"),
        ]
        for name, kw, said in cases:
            k, m, s = self.load_scene(**kw)
            self.assertIsNone(s, name)
            self.assertIn(said, self.log(k), name)

    # ---- baked frames on a rig, and a draw's own condition (Task 26) -----------------------------------------------
    def frames_scene(self, draw):
        def change(s):
            s["pictures"]["fr"] = {"frames": "img/x/f{:02d}.webp", "count": 3, "at": [10, 20]}
            s["layers"][3]["draw"] = draw
        return self.scene(change)

    def test_frames_draw(self):
        # a set of pictures (a hole's baked frames, the first at rest, the last all the way in) picked by how deep the
        # stroke is now, riding a bone as she bends; at rest the first, held at the deepest moment the last
        k, m, s = self.ready(scene=self.frames_scene({"frames": "fr", "ride": "arm"}))
        k["store"].X_RUN, k["store"].X_FREEZE = False, None
        predicted = []
        k["renpy"].start_predict = lambda *d: predicted.extend(d)
        hand = s.wrap(3, "the hand")
        shown = hand.fn(0, 0)[0]
        self.assertIsInstance(shown, FakeTransform)
        self.assertEqual([d.filename for d in predicted],                   # all loaded before the strokes need them
                         ["img/x/f00.webp", "img/x/f01.webp", "img/x/f02.webp"])
        self.assertEqual(shown.function(shown, 0, 0), 0.1)                  # its matrix from the bone, held: polls
        first = shown.child
        self.assertEqual(first.children[0].child.filename, "img/x/f00.webp")
        self.assertEqual(first.children[0].kwargs["pos"], (10, 20))
        k["store"].X_FREEZE = 1.0
        self.next_frame(k)
        del self.invalidated[:]
        self.assertIs(hand.fn(0, 0)[0], shown)                              # the same rider, its picture changed
        self.assertEqual(shown.child.children[0].child.filename, "img/x/f02.webp")
        self.assertIn(shown, self.invalidated)                              # and Ren'Py is told: it keeps renders
        self.assertFalse(shown._duplicatable)                               # shown itself, never a copy of it
        k2, m2, s2 = self.ready(scene=self.frames_scene({"frames": "fr"}))   # without "ride": where they were drawn
        k2["store"].X_RUN, k2["store"].X_FREEZE = False, None
        self.assertEqual(s2.wrap(3, "x").fn(0, 0)[0].children[0].child.filename, "img/x/f00.webp")

    def test_riders_are_shown_not_copied(self):
        # Ren'Py's DynamicDisplayable shows a copy of a duplicatable Transform, made once: a picture changed on the
        # kept rider would never show (a riding picture of the game's that changes, a set of frames)
        k, m, s = self.ready()
        hand = s.wrap(3, "the hand").fn(0, 0)[0]
        self.assertIsInstance(hand, FakeTransform)
        self.assertFalse(hand._duplicatable)

    def test_frames_offset(self):
        # a set of frames half a stroke apart while the stroke runs (one hand going down while the other goes up);
        # a held pose holds them all at the held moment (at rest, or the deepest), as the baked frames did
        k, m, s = self.ready(scene=self.frames_scene({"group": [{"frames": "fr", "ride": "arm"},
                                                                 {"frames": "fr", "ride": "arm", "offset": 0.5}]}))
        hands = s.wrap(3, "the hands")
        s.clock, s.offset = types.SimpleNamespace(phase=lambda: 0.0), 0.0

        def shown():
            return [d.child.children[0].child.filename for d in hands.fn(0, 0)[0].children]
        k["store"].X_RUN = True                                             # running, at the stroke's start
        self.assertEqual(shown(), ["img/x/f00.webp", "img/x/f02.webp"])
        k["store"].X_RUN, k["store"].X_FREEZE = False, None                 # held at rest
        self.next_frame(k)
        self.assertEqual(shown(), ["img/x/f00.webp", "img/x/f00.webp"])
        k["store"].X_FREEZE = 1.0                                           # held at the deepest moment
        self.next_frame(k)
        self.assertEqual(shown(), ["img/x/f02.webp", "img/x/f02.webp"])
        self.assertAlmostEqual(s.depth_now(0.5), 1.0)

    ELEVEN = {"img/x/f{:02d}.webp".format(i): b"" for i in range(11)}

    def eleven(self, draw, amount, **scene):
        # 11 frames ("fr"), drawn by layer 3, with the force `amount` (a function's answer, as SC Motion's slider)
        def change(s):
            s["pictures"]["fr"] = {"frames": "img/x/f{:02d}.webp", "count": 11, "at": [0, 0]}
            s["layers"][3]["draw"] = draw
            s.update(scene)
        k, m, s = self.ready(scene=self.scene(change), extra=self.ELEVEN, amount=lambda: amount)
        self.assertIsNotNone(s, self.log(k))
        k["store"].X_RUN = True
        s.offset = 0.0
        layer = s.wrap(3, "the frames")

        def shown(phase):
            s.clock = types.SimpleNamespace(phase=lambda: phase)
            self.next_frame(k)
            return int(layer.fn(0, 0)[0].children[0].child.filename[-7:-5])
        return k, s, shown

    def test_amount_max(self):
        # a scene whose frames hold only the motion as made caps the force: above it, drawn as at the cap
        k1, s1, shown1 = self.eleven({"frames": "fr"}, 1.0)
        k2, s2, shown2 = self.eleven({"frames": "fr"}, 1.5, amount_max=1.0)
        k3, s3, shown3 = self.eleven({"frames": "fr"}, 1.5)
        for phase in (0.0, 0.2, 0.5):
            self.assertEqual(shown2(phase), shown1(phase))
            self.assertEqual(s2.pose_now(), s1.pose_now())
            shown3(phase)
        self.assertNotEqual(s3.pose_now(), s1.pose_now())            # no "amount_max": 1.5 as before
        self.assertEqual(s3.pose_now(), s3.rig.pose(s3._now()["t"], s3.anim, 1.5, samples=s3.knobs_now()["samples"]))

    def test_anim_deep(self):
        # an animation whose furthest move is not its deepest moment (a body lifted most at rest, the game's picture
        # all the way in): "deep" says where in the stroke it is deepest, and a frozen hold stays there
        anims = lambda deep: [dict({"anim": "move"}, **({"deep": deep} if deep is not None else {}))]
        k, m, s = self.ready(scene=self.scene(lambda sc: sc.__setitem__("anims", anims(0.25))))
        k["store"].X_RUN, k["store"].X_FREEZE = False, 1.0
        self.assertAlmostEqual(s._now()["t"], 0.25 * s.rig.durations["move"])   # not its furthest move (half way)
        self.assertAlmostEqual(s.depth_now(), 0.5)
        k2, m2, s2 = self.ready(scene=self.scene(lambda sc: sc.__setitem__("anims", anims(None))))
        k2["store"].X_RUN, k2["store"].X_FREEZE = False, 1.0
        self.assertAlmostEqual(s2._now()["t"], s2.rig._furthest("move"))        # as before
        for bad in (1.0, -0.1, "half"):
            k3, m3, s3 = self.load_scene(scene=self.scene(lambda sc: sc.__setitem__("anims", anims(bad))))
            self.assertIsNone(s3, bad)
            self.assertIn('"deep"', self.log(k3))
        # 0.9.16's review: two entries for one animation with different "deep": the first won, silently; now refused
        # (the same "deep" twice, or one entry without it, stays fine)
        two = lambda a, b: [dict({"when": {"store": "current_scene.hole", "is": "b"}, "anim": "move"}, **a),
                            dict({"anim": "move"}, **b)]
        k4, m4, s4 = self.load_scene(scene=self.scene(lambda sc: sc.__setitem__("anims", two({"deep": 0.25},
                                                                                           {"deep": 0.5}))))
        self.assertIsNone(s4)
        self.assertIn('"anims" 1: "move" is deepest at 0.25 in "anims" 0', self.log(k4))
        for a, b in (({"deep": 0.25}, {"deep": 0.25}), ({"deep": 0.25}, {})):
            k5, m5, s5 = self.load_scene(scene=self.scene(lambda sc: sc.__setitem__("anims", two(a, b))))
            self.assertIsNotNone(s5, self.log(k5))

    def test_anim_pace(self):
        # an animation may run a whole number of strokes per clock stroke (a scene's fast phase): at a quarter of the
        # clock's stroke, pace 1 is a quarter into its animation, pace 2 half way (the deepest moment)
        def change(sc):
            sc["anims"] = [{"when": {"store": "current_scene.hole", "is": "b"}, "anim": "other", "pace": 2},
                           {"anim": "move"}]
        k, m, s = self.ready(scene=self.scene(change), skeleton=self.TWO_ANIMS)
        s.clock, s.offset = types.SimpleNamespace(phase=lambda: 0.25), 0.0
        k["store"].current_scene.hole = "a"
        self.assertAlmostEqual(s._now()["t"], 0.25 * s.rig.durations["move"])
        self.assertAlmostEqual(s.depth_now(), 0.5)
        k["store"].current_scene.hole = "b"
        self.next_frame(k)
        self.assertAlmostEqual(s._now()["t"], 0.5 * s.rig.durations["other"])
        self.assertAlmostEqual(s.depth_now(), 1.0)

    def test_frames_need_their_files(self):
        def change(s):
            s["pictures"]["fr"] = {"frames": "img/x/f{:02d}.webp", "count": 4, "at": [0, 0]}
        k, m, s = self.load_scene(scene=self.scene(change))
        self.assertIsNone(s)
        self.assertIn("f03.webp", self.log(k))

    def test_draw_when(self):
        # a draw's own condition (which body: the one with the holes in use cut out), "else" otherwise
        k, m, s = self.ready(scene=self.scene(lambda s: s["layers"][0].__setitem__("draw", {
            "skin": "pink", "when": {"store": "current_scene.hole", "is": "a"}, "else": {"skin": "self"}})))
        body = s.wrap(0, "game body")
        k["store"].current_scene.hole = "b"
        self.assertEqual(body.fn(0, 0)[0].picture, "game body")
        k["store"].current_scene.hole = "a"
        self.next_frame(k)
        self.assertIs(body.fn(0, 0)[0].picture, s._picture("pink", None))

    def test_kit_names_no_scene(self):
        # the kit stays generic: its motion, rig and rig scene files name no scene of the game
        for fn in ("scmk_66_motion.rpy", "scmk_67_rig.rpy", "scmk_68_rigscene.rpy"):
            text = _read(os.path.join(KIT, fn), "utf-8").lower()
            for word in ("bandit", "sex_event", "penis", "robber", "beggar", "cultist", "lose_event"):
                self.assertNotIn(word, text, fn)


class Scenes(unittest.TestCase):
    # the game's sex events (core/sex_event.rpy): a profile key -> its prepare label, desire and desire limit
    PROFILES = {
        "vaginal": {"label": "prepare_sex_event_type_bandit_event", "desire_key": "pussy", "desire_limit": 80},
        "mouth": {"label": "prepare_sex_event_type_robber_event", "desire_key": "mouth", "desire_limit": 75},
        "ass_1": {"label": "prepare_sex_event_ass_1_event", "desire_key": "ass", "desire_limit": 90},
    }

    def kit(self):
        k = load_kit()
        store = k["store"]
        store.SEX_EVENT_PROFILES = dict(self.PROFILES)
        store.EVENT_SOURCE_DOWN, store.main_menu, store.game = "down", False, types.SimpleNamespace(day=1)
        asked = []
        enemy = types.SimpleNamespace(enemy_type="bandit", sex_event_pool=["vaginal"])
        em = types.SimpleNamespace(source="battle", is_sex_event=False, enemies={1: enemy},
                                   get_current_enemy=lambda: enemy,
                                   request_event_scene_transition=lambda label, e, desire=None: asked.append((label, e, desire)))
        store.event_manager = em

        def choose_enemy_sex_event(enemy, hero_state, difficulty, is_down=False, rng=None):
            # the game's choice without its desire limits
            choices = [(store.SEX_EVENT_PROFILES[p]["label"], store.SEX_EVENT_PROFILES[p]["desire_key"])
                       for p in enemy.sex_event_pool]
            if not choices:
                return None
            return (rng or types.SimpleNamespace(choice=lambda c: c[0])).choice(choices)
        store.choose_enemy_sex_event = choose_enemy_sex_event
        k["SCMK_SCENE_STATE"]["finished"] = False                     # as at the mods' init, before the game's images
        return k, store, enemy, asked

    def test_profiles(self):
        k, store, enemy, asked = self.kit()
        p = {x["key"]: x for x in k["scmk"].scene.profiles()}
        self.assertEqual(p["vaginal"], {"key": "vaginal", "label": "prepare_sex_event_type_bandit_event",
                                        "scene": "sex_event_type_bandit", "desire": "pussy", "limit": 80})
        self.assertEqual(p["ass_1"]["scene"], "sex_event_ass_1")

    def test_start_only_when_down(self):
        k, store, enemy, asked = self.kit()
        scene = k["scmk"].scene
        self.assertFalse(scene.can_start())
        self.assertFalse(scene.start("vaginal"))
        self.assertEqual(asked, [])
        store.event_manager.source = "down"
        self.assertTrue(scene.can_start())
        self.assertTrue(scene.start("vaginal"))
        self.assertEqual(asked, [("prepare_sex_event_type_bandit_event", enemy, "pussy")])
        store.event_manager.is_sex_event = True                      # one is on already
        self.assertFalse(scene.start("mouth"))
        store.event_manager.is_sex_event = False
        lines = []
        k["scmk"].me.log = lines.append
        self.assertFalse(scene.start("nope"))
        self.assertEqual(len([l for l in lines if "nope" in l]), 1)
        self.assertEqual(len(asked), 1)

    def test_start_keeps_the_games_rules(self):
        # only events the enemy has (its own, or added by a mod's scene_pool), and only an enemy the game lets in
        k, store, enemy, asked = self.kit()
        store.enemy_allows_sex_actions = lambda e: not getattr(e, "no_sex", False)
        store.event_manager.source = "down"
        scene = k["scmk"].scene
        self.assertFalse(scene.start("ass_1"))               # a bandit doesn't have it: no other enemy's event
        a = k["scmk"].register("A")
        a.scene_pool("bandit", add=["ass_1"])
        self.assertTrue(scene.start("ass_1"))
        enemy.no_sex = True
        self.assertFalse(scene.start("vaginal"))             # the game's no_sex_actions status
        self.assertEqual(len(asked), 1)

    def test_pool_add_remove_weight(self):
        k, store, enemy, asked = self.kit()
        a, b = k["scmk"].register("A"), k["scmk"].register("B")
        self.assertTrue(a.scene_pool("bandit", add=["mouth"], remove=["vaginal"]))
        pick = lambda e: store.choose_enemy_sex_event(e, None, 1, is_down=True)
        self.assertEqual(pick(enemy), ("prepare_sex_event_type_robber_event", "mouth"))
        self.assertEqual(enemy.sex_event_pool, ["vaginal"])            # the enemy's own list is left as it was
        other = types.SimpleNamespace(enemy_type="cultist", sex_event_pool=["vaginal"])
        self.assertEqual(pick(other), ("prepare_sex_event_type_bandit_event", "pussy"))
        self.assertTrue(b.scene_pool("bandit", weight={"mouth": 0}))
        self.assertIsNone(pick(enemy))                                 # every choice weighed out
        b.fail("test")                                                 # switched off: its weight goes
        self.assertEqual(pick(enemy), ("prepare_sex_event_type_robber_event", "mouth"))

    def test_pool_weights_pick_more_often(self):
        k, store, enemy, asked = self.kit()
        a = k["scmk"].register("A")
        a.scene_pool("bandit", add=["mouth"], weight={"mouth": 3})
        k["renpy"].random = types.SimpleNamespace(random=lambda: 0.5)  # 0.5 of (1 + 3): past vaginal's 1
        pick = store.choose_enemy_sex_event(enemy, None, 1, is_down=True)
        self.assertEqual(pick, ("prepare_sex_event_type_robber_event", "mouth"))
        k["renpy"].random = types.SimpleNamespace(random=lambda: 0.1)  # 0.4 of 4: vaginal
        pick = store.choose_enemy_sex_event(enemy, None, 1, is_down=True)
        self.assertEqual(pick[1], "pussy")

    def test_pool_unknown_key(self):
        k, store, enemy, asked = self.kit()
        a = k["scmk"].register("A")
        a.scene_pool("bandit", add=["nope", "mouth"], remove=["vaginal"])
        self.assertEqual(len(a.warnings), 1)
        self.assertEqual(store.choose_enemy_sex_event(enemy, None, 1)[1], "mouth")

    def test_picture_by_role_and_file(self):
        k, store, enemy, asked = self.kit()
        images = with_images(k)
        images[("sex_event_ass_1_head",)] = "game head"
        files = {"images/scenes/sex_event_ass_1/body_25.png", "assets/A/head.png"}
        k["renpy"].loadable = lambda p: p in files
        k["renpy"].list_files = lambda: sorted(files)
        a = k["scmk"].register("A")
        self.assertTrue(a.scene_picture("sex_event_ass_1", "head", "assets/A/head.png"))
        self.assertTrue(a.scene_picture("sex_event_ass_1", "body_25.png", "assets/A/head.png"))
        self.assertFalse(a.scene_picture("sex_event_ass_1", "tail", "assets/A/head.png"))
        k["_scmk_scene_pictures_finish"]()                            # after the game's images are defined
        self.assertEqual(images[("sex_event_ass_1_head",)], ("D", "assets/A/head.png"))
        self.assertIn("images/scenes/sex_event_ass_1/body_25.png", k["SCMK_SWAPS"])
        self.assertEqual(sorted(k["scmk"].scene.parts("sex_event_ass_1")), ["body_25.png", "head"])

    def test_picture_role_defined_later(self):
        # the game defines its images after the mods' init code: the role is settled at the end of start-up
        k, store, enemy, asked = self.kit()
        images = with_images(k)
        k["renpy"].loadable = lambda p: p == "assets/A/head.png"
        k["renpy"].list_files = lambda: []
        a = k["scmk"].register("A")
        self.assertTrue(a.scene_picture("sex_event_type_bandit", "head_sex", "assets/A/head.png"))
        images[("image_sex_event_type_bandit_head_sex",)] = "game head"
        k["_scmk_scene_pictures_finish"]()
        self.assertEqual(images[("image_sex_event_type_bandit_head_sex",)], ("D", "assets/A/head.png"))

    def test_scene_tweaks_example(self):
        # examples/SceneTweaks: a weight for bandits and the anal event's head behind a switch
        k, store, enemy, asked = self.kit()
        images = with_images(k)
        k["renpy"].list_files = lambda: []
        folder = os.path.join(REPO, "examples", "SceneTweaks")
        for p, code in sorted(python_blocks(os.path.join(folder, "scenetweaks_10.rpy"))):
            exec(compile(code, "scenetweaks_10.rpy", "exec"), k)
        m = k["SCENETWEAKS"]
        self.assertEqual(m.warnings, [])
        images[("sex_event_ass_1_head",)] = "game blink"                # the game defines its images later
        k["_scmk_scene_pictures_finish"]()
        self.assertEqual(images[("sex_event_ass_1_head",)][0], "CS")     # behind the switch
        enemy.sex_event_pool = ["vaginal", "ass_1"]
        k["renpy"].random = types.SimpleNamespace(random=lambda: 0.5)   # 1.5 of 3: past vaginal's 1
        self.assertEqual(store.choose_enemy_sex_event(enemy, None, 1)[1], "ass")

    def test_start_scene_rule(self):
        k, store, enemy, asked = self.kit()
        _, errors = k["scmk_json_check"](json.dumps({"rules": [{"on": "battle_start", "start_scene": "vaginal"}]}))
        self.assertEqual(errors, [])
        _, errors = k["scmk_json_check"](json.dumps({"rules": [{"on": "battle_start", "start_scene": 3}]}))
        self.assertTrue(any("start_scene" in e for e in errors))
        m = k["scmk"].register("Data")
        store.event_manager.source = "down"
        k["_scmk_data_rule"](m, 1, {"on": "battle_start", "start_scene": "vaginal"})(types.SimpleNamespace())
        self.assertEqual(asked, [("prepare_sex_event_type_bandit_event", enemy, "pussy")])


class DataSkills(unittest.TestCase):
    # skills and statuses in scmk.json: the same game objects as MOD.skill / MOD.status
    def game(self, files=None):
        k, store = Skills().kit(files=files)
        store.Status = _GameStatus
        store.StatusInterface = type("StatusInterface", (_GameStatusInterface,), {})
        store.PRE_ACTION_CALC, store.POST_ACTION_CALC, store.STATUS_TAG_BATTLE = "pre", "post", "battle"
        store.SCMK_STATUSES = k["SCMK_STATUSES"]

        class Hero(store.StatusInterface):
            max_stamina = 58

            def __init__(self):
                self.statuses, self.willpower, self._stamina = [], 100, 50

            @property
            def stamina(self):
                return self._stamina

            @stamina.setter
            def stamina(self, v):                        # the game's setter keeps it within her maximum
                self._stamina = max(0, min(self.max_stamina, v))
        store.hero = Hero()
        return k, store

    def load(self, k, folder, data):
        tmp = tempfile.mkdtemp()
        os.makedirs(os.path.join(tmp, folder))
        _write(os.path.join(tmp, folder, "scmk.json"), json.dumps(data).encode("utf-8"))
        m = k["_scmk_data_load"](folder, {"path": os.path.join(tmp, folder), "version": "1.0", "name": folder})
        k["_scmk_data_make_battle"]()                  # the kit's step after the game has made its classes
        return m

    def run_skill(self, k, store, key):
        store.event_manager.skill = k["SCMK_SKILLS"][key]["skill"]
        return k["scmk_skill_run_now"]()

    def test_checker(self):
        k = load_kit()
        check = k["scmk_json_check"]
        good = {"statuses": [{"key": "m_calm", "icon": "calm.png", "turns": 3, "every_turn": {"add": {"stamina": 5}}}],
                "skills": [{"key": "m_word", "menu": "willpower", "cost": 30, "cost_type": "willpower",
                            "target": "enemy", "does": [{"sub": {"enemy.arousal": 15}, "give_status": "m_calm"}]}]}
        self.assertEqual(check(json.dumps(good))[1], [])
        bad = {"statuses": [{"key": "m_calm", "icon": "calm.png"}],
               "skills": [{"menu": "energy", "cost": 30, "cost_type": "gold", "target": "all", "does": {"add": 1},
                           "colour": "red"}]}
        text = " | ".join(check(json.dumps(bad, indent=1))[1])
        for words in ('"turns"', '"key"', '"menu"', '"cost_type"', '"target"', '"does"', 'unknown part "colour"'):
            self.assertIn(words, text)
        self.assertRegex(text, r"line \d+")

    def test_a_newer_kit_is_asked_for_first(self):
        # a mod made for a later kit, with a part this kit doesn't know: "needs SC Mod Kit", not "has a mistake"
        k, store = self.game()
        m = self.load(k, "Future", {"kit": ">=9.0", "scenes": [{"key": "x"}]})
        self.assertFalse(m.enabled)
        self.assertEqual(len(m.warnings), 1)
        self.assertIn("9.0", m.warnings[0])
        # the same mistake without a kit it can't meet is a mistake
        m = self.load(k, "Typo", {"kit": ">=0.3", "scenes": [{"key": "x"}]})
        self.assertFalse(m.enabled)
        self.assertNotIn("0.3", m.warnings[0])

    def test_a_skill_naming_a_missing_status_is_left_out(self):
        # at start-up the game's statuses are known: a skill giving (or waiting on) one that isn't there is left out
        # with a notice, instead of failing when it's used, after its cost is paid
        k, store = self.game()
        store.orgasm_status = _GameStatus("orgasm", "debuff", {}, 1)
        m = self.load(k, "Gone", {"skills": [
            {"key": "gone_a", "menu": "willpower", "cost": 0, "cost_type": "willpower", "target": "none",
             "does": [{"add": {"stamina": 1}, "give_status": "gone_lost"}]},
            {"key": "gone_b", "menu": "willpower", "cost": 0, "cost_type": "willpower", "target": "none",
             "does": [{"add": {"stamina": 1}, "give_status": "orgasm"}]}]})
        self.assertNotIn("gone_a", k["SCMK_SKILLS"])
        self.assertIn("gone_b", k["SCMK_SKILLS"])
        self.assertEqual(len(m.warnings), 1)
        self.assertTrue(m.enabled)

    def test_a_bad_entry_doesnt_stop_the_others(self):
        # an error while making one status or skill at start-up: logged, a notice, the rest made, the game goes on
        k, store = self.game()
        tmp = tempfile.mkdtemp()
        os.makedirs(os.path.join(tmp, "Mixed"))
        data = {"statuses": [{"key": "mixed_bad", "icon": "debuff", "turns": 1},
                             {"key": "mixed_good", "icon": "debuff", "turns": 1}],
                "skills": [{"key": "mixed_word", "menu": "willpower", "cost": 0, "cost_type": "willpower",
                            "target": "none", "does": [{"add": {"stamina": 1}}]}]}
        _write(os.path.join(tmp, "Mixed", "scmk.json"), json.dumps(data).encode("utf-8"))
        m = k["_scmk_data_load"]("Mixed", {"path": os.path.join(tmp, "Mixed"), "version": "1.0", "name": "Mixed"})
        real = m.status

        def status(key, *a, **kw):
            if key == "mixed_bad":
                raise RuntimeError("boom")
            return real(key, *a, **kw)
        m.status = status
        k["_scmk_data_make_battle"]()                                     # no exception out of it
        self.assertIn("mixed_good", k["SCMK_STATUSES"])
        self.assertIn("mixed_word", k["SCMK_SKILLS"])
        self.assertEqual(len(m.warnings), 1)

    def test_two_data_mods_each_use_their_own(self):
        # each skill and status runs with its own mod (its settings, its log), whichever data mod loaded last
        k, store = self.game()
        tmp = tempfile.mkdtemp()
        mods = {}
        for folder, power in (("AMod", 15), ("BMod", 3)):
            data = {"settings": [{"slider": folder.lower() + "_power", "label": "P", "min": 0, "max": 50, "default": power}],
                    "statuses": [{"key": folder.lower() + "_calm", "icon": "debuff", "turns": 2,
                                  "every_turn": {"add": {"stamina": "$" + folder.lower() + "_power"}}}],
                    "skills": [{"key": folder.lower() + "_word", "menu": "willpower", "cost": 0, "cost_type": "willpower",
                                "target": "enemy", "does": [{"sub": {"enemy.arousal": "$" + folder.lower() + "_power"},
                                                             "give_status": folder.lower() + "_calm"}]}]}
            os.makedirs(os.path.join(tmp, folder))
            _write(os.path.join(tmp, folder, "scmk.json"), json.dumps(data).encode("utf-8"))
            mods[folder] = k["_scmk_data_load"](folder, {"path": os.path.join(tmp, folder), "version": "1.0", "name": folder})
        k["_scmk_data_make_battle"]()
        enemy = store.event_manager.get_current_enemy()
        before = enemy.arousal
        self.run_skill(k, store, "amod_word")
        self.assertEqual(enemy.arousal, before - 15)
        self.assertEqual(mods["AMod"].warnings, [])
        store.hero._stamina = 10
        store.hero.check_status("post")
        self.assertEqual(store.hero.stamina, 25)

    def test_calming_word_without_code(self):
        folder = os.path.join(REPO, "examples", "CalmingWordNoCode")
        files = {"assets/CalmingWordNoCode/cutin.png": b"png", "assets/CalmingWordNoCode/status_calm.png": b"png"}
        k, store = self.game(files)
        m = self.load(k, "CalmingWordNoCode", json.loads(_read(os.path.join(folder, "scmk.json"), "utf-8")))
        self.assertEqual(m.warnings, [])
        enemy = store.event_manager.get_current_enemy()
        skill = [s for s in store.get_basic_willpower_skills("battle") if s.key == "calmingwordnocode"][0]
        self.assertTrue(skill.check_available(store.hero, store.event_manager))
        lines = self.run_skill(k, store, "calmingwordnocode")
        self.assertEqual(enemy.arousal, 25)
        self.assertTrue(k["scmk"].status.has("hero", "calmingwordnocode_calm"))
        self.assertEqual(len(lines), 1)
        self.assertFalse(skill.check_available(store.hero, store.event_manager))      # not again while Calm
        store.hero.check_status("post")
        self.assertEqual(store.hero.stamina, 55)
        store.hero.check_status("post")
        self.assertEqual(store.hero.stamina, 58)
        self.assertEqual(store.translation.get_value("skill.calmingwordnocode_text"), "Calming Word")

    def test_effect_on_missing_name(self):
        k, store = self.game()
        m = self.load(k, "Data", {"skills": [
            {"key": "d_bad", "menu": "willpower", "cost": 1, "cost_type": "willpower", "target": "enemy",
             "does": [{"sub": {"enemy.lust": 5}}]},
            {"key": "d_good", "menu": "willpower", "cost": 1, "cost_type": "willpower", "target": "enemy",
             "does": [{"sub": {"enemy.arousal": 5}}]}]})
        self.assertEqual(self.run_skill(k, store, "d_bad"), [])            # no exception: the turn goes on
        self.assertEqual(len(m.warnings), 1)
        self.run_skill(k, store, "d_good")
        self.assertEqual(store.event_manager.get_current_enemy().arousal, 35)

    def test_no_enemy_skips_the_enemy_changes(self):
        # the game greys an enemy skill out with no enemy; run anyway, it changes what it can and stays on
        k, store = self.game()
        m = self.load(k, "Data", {
            "statuses": [{"key": "d_calm", "icon": "debuff", "turns": 3}],
            "skills": [{"key": "d_word", "menu": "willpower", "cost": 1, "cost_type": "willpower", "target": "enemy",
                        "does": [{"sub": {"enemy.arousal": 15}, "give_status": "d_calm"}], "message": "ok"}]})
        store.event_manager.enemies = {}
        store.event_manager.get_current_enemy = lambda: None
        self.assertEqual(self.run_skill(k, store, "d_word"), ["ok"])
        self.assertEqual(m.warnings, [])
        self.assertTrue(k["scmk"].status.has("hero", "d_calm"))

    def test_key_taken(self):
        k, store = self.game()
        k["scmk"].register("Coded").status("calm", icon="debuff", duration=2)
        m = self.load(k, "Data", {
            "statuses": [{"key": "calm", "icon": "debuff", "turns": 3}],
            "skills": [{"key": "d_word", "menu": "willpower", "cost": 1, "cost_type": "willpower", "target": "none",
                        "does": [{"add": {"stamina": 1}}]}]})
        self.assertEqual(len(m.warnings), 1)
        self.assertEqual(k["SCMK_STATUSES"]["calm"]["mod"].id, "Coded")
        self.assertIn("d_word", k["SCMK_SKILLS"])

    def test_status_tag_for_saves(self):
        k, store = self.game()
        self.load(k, "Data", {"statuses": [{"key": "d_calm", "icon": "debuff", "turns": 3, "battle_only": True}]})
        on = k["scmk"].status.give("hero", "d_calm")
        self.assertIn("scmk:Data", on.tags)
        self.assertIn("battle", on.tags)
        del k["SCMK_STATUSES"]["d_calm"]                                 # the data mod is gone
        for cb in k["config"].after_load_callbacks:
            cb()
        self.assertFalse(k["scmk"].status.has("hero", "d_calm"))


class NewScene(unittest.TestCase):
    # MOD.scene (scmk_69_newscene.rpy): a whole new sex event made of the game's pictures by reference
    KEY = "examplenewscene_grind"
    B = "images/scenes/sex_event_type_bandit/"
    IMAGES = ("image_sex_event_type_bandit_head_default", "image_sex_event_type_bandit_head_sex",
              "image_sex_event_type_bandit_head_sex_cum", "image_sex_event_type_bandit_penis_out",
              "image_sex_event_type_bandit_penis_in")

    def spec(self, **over):
        b = self.B
        s = {
            "title": {"en": "Grind", "ru": "Трение"}, "hint": "A test scene",
            "desire": "pussy", "limit": 70, "enemies": ["bandit"],
            "layers": ["body", "head", "penis"],
            "pictures": {"body": b + "body.png", "head": "image_sex_event_type_bandit_head_default",
                         "penis": "image_sex_event_type_bandit_penis_out"},
            "positions": [
                {"key": "main", "main": True, "cum": ["pussy_in", "pussy_on"], "steps": [
                    {"status": "vaginal_petting", "act": "pussy_touch"},
                    {"status": "vaginal_sex", "act": "pussy_fuck",
                     "pictures": {"penis": "image_sex_event_type_bandit_penis_in",
                                  "head": "image_sex_event_type_bandit_head_sex"}}]},
                {"key": "hand", "cum": ["hand"], "steps": [{"status": "left_hand_handjob", "act": "handjob"}]},
            ],
            "orgasm": {"head": "image_sex_event_type_bandit_head_sex_cum"},
            "cum_pictures": {"pussy_in": b + "cum_pussy_in.png"},
            "gallery": {"location": "landingbay", "enemies": ["bandit"],
                        "preview": "images/scenes/gallery/sex_event_type_bandit.png"},
        }
        s.update(over)
        return s

    def kit(self):
        k, store, enemy, asked = Scenes("test_profiles").kit()
        for p in store.SEX_EVENT_PROFILES.values():
            p["scene_name_key"] = "ui.statuses.game_scene"
        images = with_images(k)
        for n in self.IMAGES:
            images[(n,)] = n
        files = {self.B + "body.png", self.B + "cum_pussy_in.png", "images/scenes/gallery/sex_event_type_bandit.png"}
        k["renpy"].loadable = lambda p: p in files
        for s in ("vaginal_petting", "vaginal_sex", "left_hand_handjob", "jerk"):
            setattr(store, s + "_status", types.SimpleNamespace(key=s))
        store.ENEMY_BANDIT = {"enemy_type": "bandit"}
        store.ENEMY_CULTIST = {"enemy_type": "cultist"}
        store.REPLAY_MENU_DATA = []
        store.Translate = type("Translate", (), {})
        screens = []
        k["renpy"].define_screen = lambda name, fn, **kw: screens.append((name, kw.get("tag"), kw.get("zorder")))
        k["config"].missing_label_callback = None
        k["SCMK_NEWSCENE_STATE"].update(finished=False, route=False, prev=None)   # as at the mods' init
        return k, store, enemy, screens

    def mod(self, k, mid="ExampleNewScene"):
        m = k["scmk"].register(mid)
        m.lines = []
        m.log = m.lines.append
        return m

    def test_scene_title_without_english(self):
        # 0.9.23 (a 0.9.19 minor, M-5): a title and hint given only in other languages stand in for English too, so
        # English players don't see the missing-text placeholder
        k, store, enemy, screens = self.kit()
        a = self.mod(k)
        self.assertTrue(a.scene(self.KEY, self.spec(title={"ru": "Трение"}, hint={"ru": "Сцена"})))
        k["_scmk_newscene_finish"]()
        title_key = store.SEX_EVENT_PROFILES[self.KEY]["scene_name_key"]
        self.assertEqual(getattr(store.Translate, title_key, None), "Трение")
        self.assertEqual(getattr(store.Translate, title_key[:-len("_title")] + "_hint", None), "Сцена")

    def test_scene_registers(self):
        k, store, enemy, screens = self.kit()
        a = self.mod(k)
        self.assertTrue(a.scene(self.KEY, self.spec()))
        k["_scmk_newscene_finish"]()
        p = store.SEX_EVENT_PROFILES[self.KEY]
        self.assertEqual(p["label"], "prepare_examplenewscene_grind_event")
        self.assertEqual((p["desire_key"], p["desire_limit"]), ("pussy", 70))
        self.assertTrue(p["scene_name_key"])
        prof = {x["key"]: x for x in k["scmk"].scene.profiles()}
        self.assertEqual(prof[self.KEY]["scene"], self.KEY)
        # picked at choice time: also by an enemy built before the mod was on (its own list stays as it was)
        b = self.mod(k, "B")
        b.scene_pool("bandit", remove=["vaginal"])
        self.assertEqual(store.choose_enemy_sex_event(enemy, None, 1, is_down=True),
                         ("prepare_examplenewscene_grind_event", "pussy"))
        self.assertEqual(enemy.sex_event_pool, ["vaginal"])
        self.assertTrue(a.enabled)
        self.assertEqual(a.warnings, [])

    def test_scene_refused(self):
        main = lambda **o: dict({"key": "main", "main": True, "steps": [{"status": "vaginal_sex", "act": "pussy_fuck"}]}, **o)
        bad_now = [
            ("key", "grind", {}),                                            # not the mod's id
            ("desire", self.KEY, {"desire": "feet"}),
            ("limit", self.KEY, {"limit": 120}),
            ("positions", self.KEY, {"positions": [dict(main(), main=False)]}),            # no main
            ("positions", self.KEY, {"positions": [main(), main(key="b", steps=[
                {"status": "left_hand_handjob", "act": "handjob"}])]}),                         # two
            ("status", self.KEY, {"positions": [main(), {"key": "b", "steps": [{"status": "vaginal_sex", "act": "handjob"}]}]}),
            ("act", self.KEY, {"positions": [main(steps=[{"status": "vaginal_sex", "act": "pussy_fukc"}])]}),
            ("cum", self.KEY, {"positions": [main(cum=["knee"])]}),
            ("location", self.KEY, {"gallery": {"location": "moon", "enemies": ["bandit"]}}),
            ("pictures", self.KEY, {"pictures": {"tail": self.B + "body.png"}}),     # a layer not in "layers"
        ]
        for field, key, over in bad_now:
            k, store, enemy, screens = self.kit()
            a = self.mod(k)
            self.assertFalse(a.scene(key, self.spec(**over)), field)
            k["_scmk_newscene_finish"]()
            self.assertNotIn(key, store.SEX_EVENT_PROFILES, field)
            self.assertEqual(len([l for l in a.lines if field in l]), 1, (field, a.lines))
            self.assertTrue(a.enabled, field)
        # the game's names are known only once the game has started: checked then, the scene off, the mod on
        bad_later = [
            ("status", {"positions": [main(steps=[{"status": "vaginal_seks", "act": "pussy_fuck"}])]}),
            ("enemies", {"enemies": ["dragon"]}),
            ("pictures", {"pictures": {"body": self.B + "bodyy.png"}}),
        ]
        for field, over in bad_later:
            k, store, enemy, screens = self.kit()
            a = self.mod(k)
            self.assertTrue(a.scene(self.KEY, self.spec(**over)), field)
            k["_scmk_newscene_finish"]()
            self.assertNotIn(self.KEY, store.SEX_EVENT_PROFILES, field)
            self.assertEqual(len([l for l in a.lines if field in l]), 1, (field, a.lines))
            self.assertEqual(len(a.warnings), 1, field)
            self.assertTrue(a.enabled, field)
        # a key taken: by the game, or by a scene already registered
        k, store, enemy, screens = self.kit()
        a = self.mod(k, "Vaginal")
        self.assertFalse(a.scene("vaginal", self.spec()))
        a = self.mod(k)
        self.assertTrue(a.scene(self.KEY, self.spec()))
        self.assertFalse(a.scene(self.KEY, self.spec()))

    def test_missing_label_routes(self):
        k, store, enemy, screens = self.kit()
        k["config"].missing_label_callback = lambda name: "x" if name == "other" else None    # another mod's
        a = self.mod(k)
        a.scene(self.KEY, self.spec())
        k["_scmk_newscene_finish"]()
        cb = k["config"].missing_label_callback
        self.assertEqual(cb("prepare_examplenewscene_grind_event"), "scmk_scene_prepare")
        self.assertEqual(cb("other"), "x")
        self.assertIsNone(cb("prepare_nope_event"))
        self.assertIsNone(cb("examplenewscene_grind"))

    def test_route_answers_its_own_first(self):
        # final review I-3: a catch-all callback set earlier doesn't take the kit's scenes
        k, store, enemy, screens = self.kit()
        k["config"].missing_label_callback = lambda name: "somewhere_safe"
        a = self.mod(k)
        a.scene(self.KEY, self.spec())
        k["_scmk_newscene_finish"]()
        cb = k["config"].missing_label_callback
        self.assertEqual(cb("prepare_examplenewscene_grind_event"), "scmk_scene_prepare")
        self.assertEqual(cb("other"), "somewhere_safe")

    def test_route_kept_after_another_mod(self):
        # final review I-3: a mod that sets the callback later without chaining: the kit puts its own back at the
        # game's start (and after a load), keeping that mod's behind it
        k, store, enemy, screens = self.kit()
        a = self.mod(k)
        a.scene(self.KEY, self.spec())
        k["_scmk_newscene_finish"]()
        k["config"].missing_label_callback = lambda name: "theirs" if name == "x" else None
        keep = k["_scmk_ns_keep_route"]
        self.assertIn(keep, k["config"].start_callbacks)
        self.assertIn(keep, k["config"].after_load_callbacks)
        keep()
        cb = k["config"].missing_label_callback
        self.assertEqual(cb("prepare_examplenewscene_grind_event"), "scmk_scene_prepare")
        self.assertEqual(cb("x"), "theirs")
        keep()                                                   # already the kit's: no chain of itself
        self.assertIs(k["config"].missing_label_callback, cb)

    def test_rig_only_in_its_scene(self):
        # final review I-1: a scene's rig draws only while that scene is on, not on the game's own scene
        k, store, enemy, screens = self.kit()
        asked = []
        k["scmk"].motion.rig_scene = lambda path, mod=None, active=None, **kw: asked.append(active) or object()
        a = self.mod(k)
        a.scene(self.KEY, self.spec(rig="rigs/grind"))
        k["_scmk_newscene_finish"]()
        active = asked[0]
        self.assertIsNotNone(active)
        store.current_scene = types.SimpleNamespace()                 # the game's own scene
        self.assertFalse(active())
        store.current_scene = k["SCMKNewScene"](self.KEY)
        self.assertTrue(active())
        a.fail("test")
        self.assertFalse(active())

    def test_key_from_a_folder_name(self):
        # final review I-4: a data mod's id is its folder name; the key's prefix is the kit's own rule for ids
        # (scmk_form_prefix: lower case, other characters as _), so "Example-Mod" takes "example_mod_..."
        check = self.kit()[0]["scmk_scene_check"]
        self.assertEqual([f for f, m in check("example_mod_grind", self.spec(), "Example-Mod")], [])
        self.assertEqual([f for f, m in check("grind", self.spec(), "Example-Mod")], ["key"])

    def test_new_scene_pickles(self):
        import pickle
        k, store, enemy, screens = self.kit()
        a = self.mod(k)
        a.scene(self.KEY, self.spec())
        k["_scmk_newscene_finish"]()
        cls = k["SCMKNewScene"]
        home = types.ModuleType("scmk_test_store")           # Ren'Py's classes live in the "store" module
        home.SCMKNewScene = cls
        sys.modules["scmk_test_store"] = home
        cls.__module__ = "scmk_test_store"
        # a round trip of the kit's own object, as Ren'Py's saves pickle it (test only, nothing loaded from outside)
        s = pickle.loads(pickle.dumps(cls(self.KEY)))
        self.assertEqual((s.SCENE_DIRECTORY, s.SPRITE_SCREEN, s.scmk_key),
                         (self.KEY, self.KEY + "_sprite", self.KEY))
        self.assertEqual(s.pics, {"body": self.B + "body.png", "head": "image_sex_event_type_bandit_head_default",
                                  "penis": "image_sex_event_type_bandit_penis_out"})
        s.update({"head": "image_sex_event_type_bandit_head_sex"})
        self.assertEqual(s.pics["head"], "image_sex_event_type_bandit_head_sex")
        with self.assertRaises(ValueError):
            s.update({"tail": "x"})
        self.assertTrue(s.check_directory())
        del k["SCMK_NEWSCENES"][self.KEY]
        self.assertFalse(s.check_directory())

    def test_screens_and_gallery(self):
        k, store, enemy, screens = self.kit()
        a = self.mod(k)
        a.scene(self.KEY, self.spec())
        k["_scmk_newscene_finish"]()
        self.assertIn((self.KEY + "_sprite", "event_sprite", "-1"), screens)
        self.assertIn((self.KEY + "_screen", "event_ui", "10"), screens)
        e = [x for x in store.REPLAY_MENU_DATA if x.get("id") == self.KEY]
        self.assertEqual(len(e), 1)
        self.assertEqual(e[0]["label"], "scmk_scene_replay")
        self.assertEqual(e[0]["location"], "landingbay")
        self.assertEqual(tuple(e[0]["enemies"]), (store.ENEMY_BANDIT,))
        self.assertEqual(e[0]["preview"], "images/scenes/gallery/sex_event_type_bandit.png")
        self.assertIsNot(getattr(store.persistent, self.KEY), True)        # unlocked once seen, as the game's
        # no "gallery": no entry
        k, store, enemy, screens = self.kit()
        a = self.mod(k)
        a.scene(self.KEY, self.spec(gallery=None))
        k["_scmk_newscene_finish"]()
        self.assertEqual(store.REPLAY_MENU_DATA, [])

    def test_tooltip_scene_name(self):
        # the game's tooltip (gui/tooltip.rpy:165-185): the first profile with the desire, its scene_name_key
        k, store, enemy, screens = self.kit()
        a = self.mod(k)
        a.scene(self.KEY, self.spec())
        a.scene("examplenewscene_cock", self.spec(desire="cock", gallery=None, title="Cock grind"))
        k["_scmk_newscene_finish"]()
        first = lambda d: next(p for key, p in store.SEX_EVENT_PROFILES.items()
                               if key != "boss_1" and p["desire_key"] == d)
        self.assertEqual(first("pussy")["label"], "prepare_sex_event_type_bandit_event")
        mine = first("cock")
        self.assertEqual(mine["label"], "prepare_examplenewscene_cock_event")
        self.assertEqual(getattr(store.Translate, mine["scene_name_key"]), "Cock grind")

    def test_json_scenes_checked(self):
        k, store, enemy, screens = self.kit()
        check = k["scmk_json_check"]
        data, errors = check(json.dumps({"scenes": {self.KEY: self.spec()}}, indent=2), own_prefix="examplenewscene_")
        self.assertEqual(errors, [])
        bad = self.spec()
        bad["positions"][0]["steps"][1]["act"] = "pussy_fukc"
        data, errors = check(json.dumps({"scenes": {self.KEY: bad}}, indent=2), own_prefix="examplenewscene_")
        self.assertEqual(len(errors), 1, errors)
        self.assertTrue(errors[0].startswith("line 3, scenes, examplenewscene_grind: act: position 1, step 2"), errors)
        self.assertIn("pussy_fukc", errors[0])
        data, errors = check(json.dumps({"scenes": {"other_grind": self.spec()}}), own_prefix="examplenewscene_")
        self.assertEqual(len(errors), 1, errors)                        # not this mod's key
        self.assertIn("key", errors[0])
        data, errors = check(json.dumps({"scenes": [self.spec()]}))
        self.assertEqual(len(errors), 1, errors)                        # a dict of key -> scene

    def test_json_scenes_registered(self):
        k, store, enemy, screens = self.kit()
        tmp = tempfile.mkdtemp()
        os.makedirs(os.path.join(tmp, "ExampleNewScene"))
        _write(os.path.join(tmp, "ExampleNewScene", "scmk.json"),
               json.dumps({"scenes": {self.KEY: self.spec()}}).encode("utf-8"))
        m = k["_scmk_data_load"]("ExampleNewScene", {"path": os.path.join(tmp, "ExampleNewScene"), "version": "1.0",
                                                     "name": "ExampleNewScene"})
        self.assertNotIn(self.KEY, k["SCMK_NEWSCENES"])                  # read at init -898, before MOD.scene
        k["_scmk_ns_data_register"]()                                    # the kit's step once MOD.scene exists
        k["_scmk_newscene_finish"]()
        self.assertIs(k["SCMK_NEWSCENES"][self.KEY]["mod"], m)
        self.assertEqual(store.SEX_EVENT_PROFILES[self.KEY]["label"], "prepare_examplenewscene_grind_event")

    def test_json_scenes_in_renpys_store(self):
        # found by tutorial 9's game check (0.9.22): in the game's store dict and list are Ren'Py's revertable kinds,
        # and a scene read from scmk.json is plain JSON: the checker said "a scene is a dict" and switched the mod off
        k, store, enemy, screens = self.kit()

        class RevertableList(list):
            pass

        class RevertableDict(dict):
            pass
        k["list"], k["dict"] = RevertableList, RevertableDict
        data, errors = k["scmk_json_check"](json.dumps({"scenes": {self.KEY: self.spec()}}),
                                            own_prefix="examplenewscene_")
        self.assertEqual(errors, [])
        self.assertEqual(k["scmk_scene_check"](self.KEY, json.loads(json.dumps(self.spec())), "ExampleNewScene"), [])
        tmp = tempfile.mkdtemp()
        os.makedirs(os.path.join(tmp, "ExampleNewScene"))
        _write(os.path.join(tmp, "ExampleNewScene", "scmk.json"),
               json.dumps({"scenes": {self.KEY: self.spec()}}).encode("utf-8"))
        m = k["_scmk_data_load"]("ExampleNewScene", {"path": os.path.join(tmp, "ExampleNewScene"), "version": "1.0",
                                                     "name": "ExampleNewScene"})
        self.assertTrue(m.enabled)
        k["_scmk_ns_data_register"]()
        k["_scmk_newscene_finish"]()
        self.assertIn(self.KEY, k["SCMK_NEWSCENES"])
        self.assertEqual(store.SEX_EVENT_PROFILES[self.KEY]["label"], "prepare_examplenewscene_grind_event")

    def test_tutorial_09(self):
        # tutorial 9, "A new scene by reference" (0.9.22): its page, its line in the index, and the finished mod next to
        # it. The scmk.json the page prints is the one in files/09 and passes the kit's checker; the rig copied from
        # ExampleNewScene loads, keyed to the tutorial's scene; the scene registers from scmk.json
        tut = os.path.join(REPO, "docs", "tutorials")
        page = _read(os.path.join(tut, "09_NEW_SCENE.md"), "utf-8")
        self.assertTrue(page.startswith("# 9. A new scene by reference"))
        self.assertIn("(09_NEW_SCENE.md)", _read(os.path.join(tut, "README.md"), "utf-8"))
        blocks = [b for b in re.findall(r"```json\n(.*?)```", page.replace("\r\n", "\n"), re.S) if '"scenes"' in b]
        self.assertTrue(blocks)
        folder = os.path.join(tut, "files", "09", "MyNewScene")
        text = _read(os.path.join(folder, "scmk.json"), "utf-8")
        self.assertEqual(json.loads(blocks[-1]), json.loads(text))      # the page's last one is the finished file
        k, store, enemy, screens = self.kit()
        for t in blocks + [text]:
            data, errors = k["scmk_json_check"](t, own_prefix="mynewscene_")
            self.assertEqual(errors, [])
        key = "mynewscene_grind"
        spec = json.loads(text)["scenes"][key]
        path = "assets/MyNewScene/rigs/grind/scene.json"
        self.assertEqual(spec["rig"], path)
        raw = {}
        for fn in ("scene.json", "skeleton.json", "skin.json"):
            raw["assets/MyNewScene/rigs/grind/" + fn] = open(os.path.join(folder, *(path.rsplit("/", 1)[0] + "/" + fn)
                                                                         .split("/")), "rb").read()
        scene = json.loads(raw[path].decode("utf-8"))
        self.assertEqual(scene["when"], {"store": "current_scene.scmk_key", "is": key})
        rk, motion = Rig("test_tutorial_08").kit(raw=raw)
        self.assertIsNotNone(motion.rig_scene(path, mod=rk["scmk"].register("MyNewScene"), apply=False))
        tmp = tempfile.mkdtemp()
        os.makedirs(os.path.join(tmp, "MyNewScene"))
        _write(os.path.join(tmp, "MyNewScene", "scmk.json"), text.encode("utf-8"))
        m = k["_scmk_data_load"]("MyNewScene", {"path": os.path.join(tmp, "MyNewScene"), "version": "1.0",
                                                "name": "MyNewScene"})
        k["_scmk_ns_data_register"]()
        names, paths = set(), set()
        for d in [spec["pictures"], spec["orgasm"], spec["cum_pictures"], {"p": spec["gallery"]["preview"]}] + [
                s.get("pictures") or {} for p in spec["positions"] for s in p["steps"]]:
            for v in d.values():
                (paths if "/" in v else names).add(v)
        images = k["renpy"].display.image.images
        for n in names:
            images[(n,)] = n                                               # the game's image names, by reference
        k["renpy"].loadable = lambda p: p in paths
        k["scmk"].motion.rig_scene = lambda path, mod=None, active=None, **kw: object()
        k["_scmk_newscene_finish"]()
        self.assertEqual(m.warnings, [])
        self.assertTrue(k["scmk_scene_ok"](key))
        self.assertEqual(store.SEX_EVENT_PROFILES[key]["label"], "prepare_mynewscene_grind_event")

    def test_example_new_scene(self):
        # examples/ExampleNewScene: a new scene of the bandit's pictures, its own grind rig (step 0.9.20)
        k, store, enemy, screens = self.kit()
        rigs = []
        k["scmk"].motion.rig_scene = lambda path, mod=None, active=None, **kw: rigs.append(path) or object()
        folder = os.path.join(REPO, "examples", "ExampleNewScene")
        for p, code in sorted(python_blocks(os.path.join(folder, "examplenewscene_10.rpy"))):
            exec(compile(code, "examplenewscene_10.rpy", "exec"), k)
        m = k["EXAMPLENEWSCENE"]
        spec = k["SCMK_NEWSCENES"]["examplenewscene_grind"]["spec"]
        names = set()
        for d in [spec["pictures"], spec.get("orgasm") or {}] + [s.get("pictures") or {} for p in spec["positions"]
                                                                   for s in p["steps"]]:
            names.update(v for v in d.values() if "/" not in v)
        images = k["renpy"].display.image.images
        for n in names:
            images[(n,)] = n                                               # the game's image names, by reference
        k["renpy"].loadable = lambda p: p.startswith(("images/scenes/sex_event_type_bandit/", "images/scenes/gallery/"))
        k["_scmk_newscene_finish"]()
        self.assertEqual(m.warnings, [])
        self.assertTrue(k["scmk_scene_ok"]("examplenewscene_grind"))
        self.assertEqual(store.SEX_EVENT_PROFILES["examplenewscene_grind"]["label"], "prepare_examplenewscene_grind_event")
        self.assertEqual([e["id"] for e in store.REPLAY_MENU_DATA], ["examplenewscene_grind"])
        self.assertEqual(rigs, ["assets/ExampleNewScene/rigs/grind/scene.json"])
        b = self.mod(k, "B")
        b.scene_pool("bandit", remove=["vaginal"])
        self.assertEqual(store.choose_enemy_sex_event(enemy, None, 1, is_down=True)[0],
                         "prepare_examplenewscene_grind_event")
        # nothing of its own but the rig: no picture files in the example
        own = [f for r, ds, fs in os.walk(folder) for f in fs if f.lower().endswith((".png", ".webp", ".jpg"))]
        self.assertEqual(own, [])

    def ready(self):
        # a registered, settled scene and a fight in it: the main man, the hand man, and one without a place
        k, store, enemy, screens = self.kit()
        a = self.mod(k)
        a.scene(self.KEY, self.spec())
        k["_scmk_newscene_finish"]()
        main, hand, extra = (types.SimpleNamespace(name=n) for n in ("main", "hand", "extra"))
        where = {"main": {"key": "main"}, "hand": {"key": "hand"}}
        requested = []
        store.event_manager.is_sex_event = True
        store.event_manager.get_event_scene_position = lambda e: where.get(e.name)
        store.event_manager.request_transition = requested.append
        store.event_manager.clean_configured_event_scene_enemies = lambda enemies: None
        for n in ("PUSSY_SEX", "PETTING", "HANDJOB", "COCK_WATCH"):
            setattr(store, "STATISTIC_KEY_ORGASM_BY_" + n, "orgasm_by_" + n.lower())
        store.current_scene = k["SCMKNewScene"](self.KEY)
        return k, store, a, (main, hand, extra), requested

    def test_turn_steps(self):
        k, store, a, (main, hand, extra), requested = self.ready()
        step = k["_scmk_scene_step"]
        t = step(main)
        self.assertEqual((t["status"].key, t["act"], t["orgasm_by"]),
                         ("vaginal_petting", "arousal_event.pussy_touch", "orgasm_by_petting"))
        self.assertEqual(t["pictures"]["penis"], "image_sex_event_type_bandit_penis_out")
        self.assertEqual(t["cum"], ["cum_event.in_pussy", "cum_event.on_pussy"])
        self.assertEqual([s.key for s in t["drop"]], ["vaginal_sex"])
        t = step(main)                                                 # the next step
        self.assertEqual((t["status"].key, t["act"], t["orgasm_by"]),
                         ("vaginal_sex", "arousal_event.pussy_fuck", "orgasm_by_pussy_sex"))
        self.assertEqual([s.key for s in t["drop"]], ["vaginal_petting"])    # his step before goes, as the game's
        self.assertEqual((t["pictures"]["penis"], t["pictures"]["head"]),
                         ("image_sex_event_type_bandit_penis_in", "image_sex_event_type_bandit_head_sex"))
        self.assertEqual(step(main)["status"].key, "vaginal_sex")      # the last repeats
        t = step(hand)                                                 # his own steps; the main man's pictures stay
        self.assertEqual((t["status"].key, t["act"], t["cum"]), ("left_hand_handjob", "arousal_event.handjob",
                                                                  ["cum_event.hand"]))
        self.assertEqual(t["pictures"]["penis"], "image_sex_event_type_bandit_penis_in")
        t = step(extra)                                                # no place: he watches, as the game's jerk
        self.assertEqual((t["status"].key, t["act"], t["orgasm_by"]), ("jerk", "arousal_event.cock",
                                                                        "orgasm_by_cock_watch"))
        self.assertEqual(sorted(t["cum"]), ["cum_event.breast", "cum_event.face", "cum_event.hair", "cum_event.miss"])
        # her orgasm: base, then the steps played, then the orgasm's pictures
        pics = k["_scmk_scene_pics"](store.current_scene, orgasm=True)
        self.assertEqual((pics["head"], pics["penis"], pics["body"]),
                         ("image_sex_event_type_bandit_head_sex_cum", "image_sex_event_type_bandit_penis_in",
                          self.B + "body.png"))
        # the drawing order: the layers, then each place she's cummed at with a picture
        store.hero = types.SimpleNamespace(is_cummed=lambda p: p == "pussy_in")
        store.current_scene.update(k["_scmk_scene_pics"](store.current_scene))     # as the turn label does
        self.assertEqual(k["_scmk_ns_draw"](store.current_scene),
                         [self.B + "body.png", "image_sex_event_type_bandit_head_sex",
                          "image_sex_event_type_bandit_penis_in", self.B + "cum_pussy_in.png"])
        a.fail("test")                                                 # its mod went off mid-scene
        self.assertIsNone(step(main))

    def test_load_unknown_scene_explained(self):
        k, store, a, men, requested = self.ready()
        notices = []
        k["scmk"]._notice = notices.append
        store.event_manager.monitoring_label = "scmk_scene_monitor"     # the kit's scene in play
        after = k["_scmk_ns_after_load"]
        self.assertIn(after, k["config"].after_load_callbacks)
        after()                                                        # its mod is on: nothing
        self.assertEqual((notices, requested), ([], []))
        del k["SCMK_NEWSCENES"][self.KEY]                              # the mod gone (or off)
        after()
        self.assertEqual(requested, ["prepare_down_event"])
        self.assertEqual(len(notices), 1)
        self.assertIn("scene", notices[0])
        store.current_scene = types.SimpleNamespace()                  # a game scene: nothing
        after()
        self.assertEqual(len(requested), 1)

    def test_load_after_a_custom_end_leaves_the_map_alone(self):
        # minors sweep 99: a save made on the map after a scene with its own "end" still has the scene in
        # current_scene; loaded without the mod, no scene is in play: no notice, no transition. Only a sex event the
        # kit's monitor label watches goes back to the fight
        k, store, a, men, requested = self.ready()
        notices = []
        k["scmk"]._notice = notices.append
        del k["SCMK_NEWSCENES"][self.KEY]
        store.event_manager.is_sex_event = False                       # the map
        store.event_manager.monitoring_label = "scmk_scene_monitor"
        k["_scmk_ns_after_load"]()
        store.event_manager.is_sex_event = True
        store.event_manager.monitoring_label = "event_core.monitor"    # a scene of the game's
        k["_scmk_ns_after_load"]()
        self.assertEqual((notices, requested), ([], []))
        store.event_manager.monitoring_label = "scmk_scene_monitor"
        k["_scmk_ns_after_load"]()
        self.assertEqual(requested, ["prepare_down_event"])
        self.assertEqual(len(notices), 1)

    def test_mod_gone_cleans_the_mens_positions(self):
        # minors sweep 100: the "mod gone" ways out (a load, a man's turn) take the men's position statuses off before
        # going back to the fight, as the game's own ends do
        k, store, a, men, requested = self.ready()
        k["scmk"]._notice = lambda msg: None
        done = []
        em = store.event_manager
        em.enemies = {"a": men[0], "b": men[1]}
        em.clean_configured_event_scene_enemies = lambda enemies: done.append(("clean", list(enemies)))
        em.request_transition = lambda label: done.append(("go", label))
        em.monitoring_label = "scmk_scene_monitor"                     # the kit's scene in play
        del k["SCMK_NEWSCENES"][self.KEY]
        k["_scmk_ns_after_load"]()
        self.assertEqual(done, [("clean", [men[0], men[1]]), ("go", "prepare_down_event")])
        # the turn label's way out goes the same way
        turn = _read(os.path.join(KIT, "scmk_69_newscene.rpy"), "utf-8").split("label scmk_scene_turn", 1)[1]
        turn = turn.split("python:", 1)[0]
        self.assertIn("_scmk_ns_leave(", turn)
        self.assertNotIn("request_transition", turn)


class Live(unittest.TestCase):
    """1.1: SC Mod Studio's live link. The game's folder is the test's temp folder (config.basedir)."""

    def link(self, k, age, token="t1", mod="MyMod"):
        d = os.path.join(k["_tmp"], "scmk_live")
        os.makedirs(d, exist_ok=True)
        _write(os.path.join(d, "link.json"), json.dumps(
            {"token": token, "mod": mod, "written": time.time() - age, "studio_pid": 1}).encode("utf-8"))
        return d

    def note(self, d, n, token="t1", files=(), removed=(), mod="MyMod"):
        _write(os.path.join(d, "push-{}.json".format(n)), json.dumps(
            {"token": token, "n": n, "mod": mod, "files": list(files), "removed": list(removed)}).encode("utf-8"))

    def answer(self, d, n):
        p = os.path.join(d, "done-{}.json".format(n))
        return json.loads(_read(p, "utf-8")) if os.path.isfile(p) else None

    class Scene(object):
        # a loaded rig scene, as the live link sees one
        def __init__(self, calls, mod_folder="MyMod", folder="rigs/x/", files=(), why=None):
            self.mod = types.SimpleNamespace(folder=mod_folder, id=mod_folder)
            self.folder, self._files, self.why, self.calls = folder, set(files), why, calls

        def read_files(self):
            return set(self._files)

        def reload(self):
            self.calls.append("scene " + self.folder)
            return self.why

    def linked(self, scenes=()):
        # a game linked to the Studio, Ren'Py's reload and image cache stood in
        k = load_kit()
        d = self.link(k, 5)
        k["_scmk_live_start"]()
        calls, renpy = [], k["renpy"]
        renpy.reload_script = lambda: calls.append("reload")
        renpy.flush_cache_file = lambda fn: calls.append("flush " + fn)
        renpy.restart_interaction = lambda: calls.append("restart")
        for s in scenes:
            k["_SCMK_RS_SCENES"][(s.mod.id, s.folder + "scene.json")] = s
        return k, d, calls

    def reboot(self, k):
        # what Ren'Py's reload does to the link: the kit starts again, renpy.session kept
        k["SCMK_LIVE"]["on"] = False
        k["SCMK_TICKS"][:] = [t for t in k["SCMK_TICKS"] if t[0] not in (k["_scmk_live_heartbeat"], k["_scmk_live_tick"])]
        self.assertTrue(k["_scmk_live_start"]())

    def test_live_rig_file_reloads_its_scene(self):
        calls = []
        k, d, calls = self.linked()
        k["_SCMK_RS_SCENES"][("MyMod", "rigs/x/scene.json")] = self.Scene(calls)
        self.assertIn(k["_scmk_live_tick"], [t[0] for t in k["SCMK_TICKS"]])
        self.assertEqual([t[1] for t in k["SCMK_TICKS"] if t[0] is k["_scmk_live_tick"]], [0.5])
        self.note(d, 1, files=["rigs/x/skin.json"])
        k["_scmk_live_tick"]()
        self.assertEqual(calls.count("scene rigs/x/"), 1)
        self.assertNotIn("reload", calls)
        a = self.answer(d, 1)
        self.assertEqual((a["token"], a["n"], a["state"]), ("t1", 1, "applied"))
        self.assertEqual(a["files"], {"rigs/x/skin.json": "rig"})
        self.assertIn(k["scmk_t"]("live_applied_rig", file="rigs/x/skin.json"), a["said"])
        self.assertEqual((k["SCMK_LIVE"]["seq"], k["renpy"].session["_scmk_live_seq"]), (1, 1))
        k["_scmk_live_tick"]()                                             # read once
        self.assertEqual(calls.count("scene rigs/x/"), 1)

    def test_live_picture_is_flushed(self):
        k, d, calls = self.linked()
        k["_SCMK_RS_SCENES"][("MyMod", "rigs/x/scene.json")] = self.Scene(calls)
        self.note(d, 1, files=["img/y/a.webp"])
        k["_scmk_live_tick"]()
        self.assertIn("flush img/y/a.webp", calls)
        self.assertIn("restart", calls)
        self.assertEqual(self.answer(d, 1)["files"], {"img/y/a.webp": "picture"})
        self.assertEqual(self.answer(d, 1)["state"], "applied")
        self.assertNotIn("scene rigs/x/", calls)

    def test_live_picture_a_scene_reads_reloads_it(self):
        k, d, calls = self.linked()
        k["_SCMK_RS_SCENES"][("MyMod", "rigs/x/scene.json")] = self.Scene(calls, files=["img/x/his.webp"])
        self.note(d, 1, files=["img/x/his.webp"])
        k["_scmk_live_tick"]()
        self.assertEqual(calls.count("scene rigs/x/"), 1)
        self.assertIn("flush img/x/his.webp", calls)                       # its old picture not kept either
        self.assertEqual(self.answer(d, 1)["files"], {"img/x/his.webp": "rig"})

    def test_live_other_file_reloads_the_scripts(self):
        k, d, calls = self.linked()
        k["_SCMK_RS_SCENES"][("MyMod", "rigs/x/scene.json")] = self.Scene(calls)
        self.note(d, 1, files=["scmk.json", "rigs/x/skin.json"])
        k["store"].main_menu = False
        k["_scmk_live_tick"]()
        self.assertEqual(calls.count("reload"), 1)
        self.assertLess(calls.index("scene rigs/x/"), calls.index("reload"))   # the rig first, then the reload
        self.assertIsNone(self.answer(d, 1))                               # answered after the reload
        self.assertIn("_scmk_live_pending", k["renpy"].session)
        self.assertEqual(self.state(d)["where"], "reloading")              # the Studio waits longer meanwhile
        self.assertEqual(self.state(d)["seq"], 1)
        k["_scmk_live_tick"]()            # no reload happened: still owed, asked again; no answer before it
        self.assertEqual(calls.count("reload"), 2)
        self.assertIsNone(self.answer(d, 1))
        self.reboot(k)
        k["_scmk_live_tick"]()
        a = self.answer(d, 1)
        self.assertEqual(a["state"], "applied")
        self.assertEqual(a["files"], {"scmk.json": "reload", "rigs/x/skin.json": "rig"})
        self.assertIn(k["scmk_t"]("live_reloaded"), a["said"])
        self.assertNotIn("_scmk_live_pending", k["renpy"].session)
        self.assertEqual(calls.count("reload"), 2)                         # none after it

    def test_live_reload_waits_in_a_replay(self):
        k, d, calls = self.linked()
        store = k["store"]
        store.main_menu, store._in_replay = False, "gallery_replay"
        self.note(d, 1, files=["scmk.json"])
        k["_scmk_live_tick"]()
        self.assertNotIn("reload", calls)
        a = self.answer(d, 1)
        self.assertEqual(a["state"], "waiting")
        self.assertIn(k["scmk_t"]("live_waiting_gallery"), a["said"])
        k["_scmk_live_tick"]()                                             # still in the gallery
        self.assertNotIn("reload", calls)
        store._in_replay = None                                            # left it
        k["_scmk_live_tick"]()
        self.assertEqual(calls.count("reload"), 1)
        self.reboot(k)
        k["_scmk_live_tick"]()
        a = self.answer(d, 1)
        self.assertEqual(a["state"], "applied")
        self.assertIn(k["scmk_t"]("live_reloaded"), a["said"])
        self.assertNotIn(k["scmk_t"]("live_waiting_gallery"), a["said"])

    def test_live_new_rig_folder_reloads(self):
        k, d, calls = self.linked()
        k["_SCMK_RS_SCENES"][("MyMod", "rigs/x/scene.json")] = self.Scene(calls)
        self.note(d, 1, files=["rigs/new/scene.json"])
        k["_scmk_live_tick"]()
        self.assertEqual(calls.count("reload"), 1)
        self.assertNotIn("scene rigs/x/", calls)

    def test_live_broken_rig_says_why(self):
        k, d, calls = self.linked()
        why = "rigs/x/skin.json is not valid JSON: Expecting value"
        k["_SCMK_RS_SCENES"][("MyMod", "rigs/x/scene.json")] = self.Scene(calls, why=why)
        self.note(d, 1, files=["rigs/x/skin.json"])
        k["_scmk_live_tick"]()
        a = self.answer(d, 1)
        self.assertEqual(a["state"], "failed")
        self.assertEqual(a["files"], {"rigs/x/skin.json": "failed"})
        self.assertTrue(any(why in line for line in a["said"]))
        self.assertNotIn("reload", calls)

    def test_live_match_ignores_case(self):
        # Review Focus 3: the Studio's folder and the kit's names in another case, on Windows
        k, d, calls = self.linked()
        k["_SCMK_RS_SCENES"][("MyMod", "rigs/x/scene.json")] = self.Scene(calls, files=["img/x/his.webp"])
        self.note(d, 1, files=["Rigs/X/Skin.json", "IMG/x/His.WEBP"], mod="mymod")
        k["_scmk_live_tick"]()
        self.assertEqual(calls.count("scene rigs/x/"), 1)
        self.assertEqual(self.answer(d, 1)["files"], {"Rigs/X/Skin.json": "rig", "IMG/x/His.WEBP": "rig"})

    def test_live_only_the_linked_mods_scenes(self):
        k, d, calls = self.linked()
        k["_SCMK_RS_SCENES"][("Other", "rigs/x/scene.json")] = self.Scene(calls, mod_folder="Other")
        self.note(d, 1, files=["rigs/x/skin.json"])
        k["_scmk_live_tick"]()
        self.assertNotIn("scene rigs/x/", calls)
        self.assertEqual(calls.count("reload"), 1)                         # not a scene of the linked mod
        self.assertEqual(k["renpy"].session["_scmk_live_pending"]["answers"][0]["files"],
                         {"rigs/x/skin.json": "reload"})

    def test_live_scene_at_the_mod_root_takes_only_its_files(self):
        # minors sweep 120: a scene.json at the mod's root (its folder ""): only the files it reads are its own, not
        # every changed file of the mod
        k, d, calls = self.linked()
        k["_SCMK_RS_SCENES"][("MyMod", "scene.json")] = self.Scene(calls, folder="", files=["scene.json", "skin.json"])
        self.note(d, 1, files=["skin.json", "mymod_10.rpy"])
        k["_scmk_live_tick"]()
        self.assertEqual(calls.count("scene "), 1)
        self.assertEqual(calls.count("reload"), 1)                         # the script: Ren'Py's reload
        self.assertEqual(k["renpy"].session["_scmk_live_pending"]["answers"][0]["files"],
                         {"skin.json": "rig", "mymod_10.rpy": "reload"})

    def test_live_a_rig_another_mod_loads_from_the_linked_mods_files(self):
        # tutorial 10: SC Motion loads the rig scene a mod adds (scm_rig_add), from that mod's own files (under
        # assets/<its id>/): a file of it reloads that scene, though the scene is SC Motion's
        k, d, calls = self.linked()
        k["_SCMK_RS_SCENES"][("SCMotion", "assets/MyMod/rigs/down/scene.json")] = self.Scene(
            calls, mod_folder="SCMotion", folder="assets/MyMod/rigs/down/")
        self.note(d, 1, files=["assets/MyMod/rigs/down/skin.json"])
        k["_scmk_live_tick"]()
        self.assertEqual(calls.count("scene assets/MyMod/rigs/down/"), 1)
        self.assertEqual(self.answer(d, 1)["files"], {"assets/MyMod/rigs/down/skin.json": "rig"})

    def test_live_notes_wait_for_the_reload(self):
        # Review Focus 4: a note saved while a reload is on its way is applied after it, never skipped
        k, d, calls = self.linked()
        k["SCMK_LIVE"]["seq"] = k["renpy"].session["_scmk_live_seq"] = 2
        k["store"].main_menu = False
        self.note(d, 3, files=["scmk.json"])
        self.note(d, 4, files=["img/y/a.webp"])
        k["_scmk_live_tick"]()
        self.assertEqual(calls.count("reload"), 1)
        self.assertEqual(k["SCMK_LIVE"]["seq"], 3)
        self.assertNotIn("flush img/y/a.webp", calls)
        self.reboot(k)
        self.assertEqual(k["SCMK_LIVE"]["seq"], 3)
        k["_scmk_live_tick"]()
        self.assertEqual(self.answer(d, 3)["state"], "applied")
        self.assertEqual(self.answer(d, 4)["files"], {"img/y/a.webp": "picture"})
        self.assertEqual(k["SCMK_LIVE"]["seq"], 4)
        self.assertEqual(calls.count("reload"), 1)

    # ---- a reload of the scripts, safe (Task 1's findings) --------------------------------------------------------
    def test_reload_takes_off_the_hooks_of_the_boot_before(self):
        # Ren'Py's reload keeps its own modules: the kit's hooks there would stack, the old ones on an emptied store
        k = load_kit()
        target = types.SimpleNamespace(f=lambda: "game")
        mod = k["scmk"].register("HookMod")
        mod.wrap(target, "f", lambda original: "hooked " + original())
        self.assertEqual(target.f(), "hooked game")
        self.assertTrue(k["renpy"].session["_scmk_installed"])
        k["_scmk_reload_safe"]()                                           # the next boot, before any hook
        self.assertEqual(target.f(), "game")
        self.assertNotIn("_scmk_installed", k["renpy"].session)
        other = types.SimpleNamespace(f=lambda: "theirs")                  # replaced by someone else since: left
        mod.wrap(other, "f", lambda original: "hooked " + original())
        mine = other.f
        other.f = lambda: "replaced"
        k["_scmk_reload_safe"]()
        self.assertEqual(other.f(), "replaced")
        self.assertIsNot(other.f, mine)

    def test_reload_puts_back_the_rollback_control(self):
        # the game's save patch (0.15 on Ren'Py 8.5.3) wraps itself after a reload: Ren'Py's own one goes back first
        k = load_kit()

        def native(self):
            return "native"

        class Rollback(object):
            rollback_control = native
        k["renpy"].rollback = types.SimpleNamespace(Rollback=Rollback)
        k["renpy"].session.pop("_scmk_rollback_control", None)
        k["_scmk_reload_safe"]()                                           # the first boot: kept
        self.assertIs(k["renpy"].session["_scmk_rollback_control"], native)
        Rollback.rollback_control = lambda self: "the game's patch"
        k["_scmk_reload_safe"]()                                           # a reload's boot: put back
        self.assertIs(Rollback.rollback_control, native)

    def test_tick_lets_renpys_restart_through(self):
        k = load_kit()

        def restart():
            raise k["renpy"].game.CONTROL_EXCEPTIONS[0]("restart")
        k["_scmk_tick_add"](restart, every=0)
        with self.assertRaises(k["renpy"].game.CONTROL_EXCEPTIONS[0]):
            k["_scmk_periodic"]()

    def state(self, d):
        return json.loads(_read(os.path.join(d, "state.json"), "utf-8"))

    def log(self, k):
        p = os.path.join(k["_tmp"], "mod_logs", "SCModKit.txt")
        return _read(p, "utf-8") if os.path.isfile(p) else ""

    def test_live_off_without_link(self):
        k = load_kit()
        ticks = list(k["SCMK_TICKS"])
        self.assertFalse(k["_scmk_live_start"]())
        self.assertFalse(k["SCMK_LIVE"]["on"])
        self.assertEqual(k["SCMK_TICKS"], ticks)                     # nothing listens
        self.assertEqual(k["config"].python_exit_callbacks, [])
        self.assertFalse(os.path.exists(os.path.join(k["_tmp"], "scmk_live")))
        self.assertNotIn("_scmk_live_token", k["renpy"].session)

    def test_live_on_with_fresh_link(self):
        k = load_kit()
        d = self.link(k, 5)
        self.assertTrue(k["_scmk_live_start"]())
        self.assertEqual(k["SCMK_LIVE"]["token"], "t1")
        self.assertEqual(k["SCMK_LIVE"]["folder"], "MyMod")
        self.assertEqual(k["renpy"].session["_scmk_live_token"], "t1")
        self.assertIn(k["_scmk_live_heartbeat"], [t[0] for t in k["SCMK_TICKS"]])
        # review of 1.1, Important 4: no heartbeat during the game's init on a first start (the rest of the start
        # could outlast the Studio's 5 s), the first comes with the kit's ticks
        self.assertFalse(os.path.exists(os.path.join(d, "state.json")))
        k["_scmk_live_heartbeat"]()
        st = self.state(d)
        self.assertEqual((st["token"], st["mod"], st["where"], st["seq"]), ("t1", "MyMod", "menu", 0))
        self.assertLess(abs(st["time"] - time.time()), 5)
        store = k["store"]
        store.main_menu, store._in_replay = False, "gallery_replay"
        k["_scmk_live_heartbeat"]()
        self.assertEqual(self.state(d)["where"], "replay")
        store._in_replay = None
        k["_scmk_live_heartbeat"]()
        self.assertEqual(self.state(d)["where"], "play")
        self.assertTrue(k["_scmk_live_start"]())                     # asked again: no second heartbeat
        self.assertEqual([t[0] for t in k["SCMK_TICKS"]].count(k["_scmk_live_heartbeat"]), 1)

    def test_live_old_link_is_ignored(self):
        # Review Focus 1: a scmk_live folder left by a crash, the game later started from its exe
        k = load_kit()
        d = self.link(k, 300)
        self.assertFalse(k["_scmk_live_start"]())
        self.assertFalse(os.path.exists(os.path.join(d, "state.json")))
        self.assertNotIn(k["_scmk_live_heartbeat"], [t[0] for t in k["SCMK_TICKS"]])

    def test_live_after_reload_keeps_listening(self):
        # Ren'Py's reload of the scripts keeps renpy.session: the same link goes on, however old its file
        k = load_kit()
        d = self.link(k, 300)
        k["renpy"].session.update({"_scmk_live_token": "t1", "_scmk_live_seq": 4})
        self.assertTrue(k["_scmk_live_start"]())
        self.assertEqual(k["SCMK_LIVE"]["seq"], 4)
        self.assertEqual(self.state(d)["seq"], 4)
        self.assertEqual(self.state(d)["where"], "reloading")              # its save isn't loaded yet

    def test_live_reloading_holds_until_the_game_is_back(self):
        # review of 1.1, Important 4: "reloading" stays while Ren'Py saves, restarts and loads (its heartbeats in
        # between said "play", and the Studio gave up after 5 s); the tick waits meanwhile
        k, d, calls = self.linked()
        k["store"].main_menu = False

        def restart():
            calls.append("reload")
            raise k["renpy"].game.CONTROL_EXCEPTIONS[0]("restart")          # Ren'Py's restart, as in the game
        k["renpy"].reload_script = restart
        self.note(d, 1, files=["scmk.json"])
        with self.assertRaises(k["renpy"].game.CONTROL_EXCEPTIONS[0]):
            k["_scmk_live_tick"]()
        k["_scmk_live_heartbeat"]()                                        # a heartbeat while Ren'Py saves
        self.assertEqual(self.state(d)["where"], "reloading")
        k["_scmk_live_tick"]()                                             # no second reload meanwhile
        self.assertEqual(calls.count("reload"), 1)
        session = k["renpy"].session
        session["_reload_slot"] = "_reload-1"                              # the new boot, its save not loaded yet
        self.reboot(k)
        self.assertEqual(self.state(d)["where"], "reloading")
        k["_scmk_live_tick"]()
        k["_scmk_live_heartbeat"]()
        self.assertIsNone(self.answer(d, 1))
        self.assertEqual(self.state(d)["where"], "reloading")
        del session["_reload_slot"]                                        # loaded (Ren'Py removes it)
        k["_scmk_live_tick"]()
        k["_scmk_live_heartbeat"]()
        self.assertEqual(self.answer(d, 1)["state"], "applied")
        self.assertEqual(self.state(d)["where"], "play")

    def test_live_another_link_ends_this_one(self):
        # review of 1.1, Important 3: a newer link.json (another Try it) isn't this game's: it stops listening, and
        # closing it leaves the other game's link
        k, d, calls = self.linked()
        self.link(k, 1, token="t2")
        self.assertEqual(k["_scmk_live_heartbeat"](), "done")
        self.assertFalse(k["SCMK_LIVE"]["on"])
        k["_scmk_live_quit"]()
        self.assertTrue(os.path.isfile(os.path.join(d, "link.json")))

    def test_live_flush_ignores_case(self):
        # review of 1.1, Important 6: Ren'Py's cache keeps a picture by the name it was loaded by, which may differ in
        # case from the Studio's on Windows
        k, d, calls = self.linked()
        ce = types.SimpleNamespace(what=types.SimpleNamespace(predict_files=lambda: ["img/x/his.webp"]))
        k["renpy"].display.im.cache = types.SimpleNamespace(cache={1: ce})
        self.note(d, 1, files=["IMG/X/His.WEBP"])
        k["_scmk_live_tick"]()
        self.assertIn("flush img/x/his.webp", calls)

    def test_live_rig_layers_changed_reloads_the_scripts(self):
        # review of 1.1, Important 7: a scene whose layers changed isn't swapped (the game's pictures are bound to
        # its layers): Ren'Py's reload reads it
        k, d, calls = self.linked()
        k["_SCMK_RS_SCENES"][("MyMod", "rigs/x/scene.json")] = self.Scene(calls, why=k["SCMK_RS_LAYERS_CHANGED"])
        k["store"].main_menu = False
        self.note(d, 1, files=["rigs/x/scene.json"])
        k["_scmk_live_tick"]()
        self.assertEqual(calls.count("reload"), 1)
        a = k["renpy"].session["_scmk_live_pending"]["answers"][0]
        self.assertEqual((a["state"], a["files"]), ("applied", {"rigs/x/scene.json": "reload"}))

    def test_live_other_token_is_ignored(self):
        k = load_kit()
        d = self.link(k, 5)
        k["_scmk_live_start"]()
        self.note(d, 1, token="old")
        self.note(d, 2, files=["scmk.json"])
        self.assertEqual([n for n, _ in k["_scmk_live_read_notes"]()], [2])
        self.assertEqual([n for n, _ in k["_scmk_live_read_notes"]()], [2])
        self.assertEqual(k["SCMK_LIVE"]["seq"], 0)
        self.assertEqual(self.log(k).count("push-1.json"), 1)          # logged once

    def test_live_notes_read_in_the_games_store(self):
        # Task 9's game run: in the game's store, dict is Ren'Py's revertable kind, which a note read from JSON isn't;
        # every note was skipped as another link's
        k = load_kit()
        d = self.link(k, 5)
        k["_scmk_live_start"]()

        class RevertableDict(dict):
            pass
        k["dict"] = RevertableDict
        self.note(d, 1, files=["scmk.json"])
        self.assertEqual([n for n, _ in k["_scmk_live_read_notes"]()], [1])
        self.assertNotIn("another link", self.log(k))

    def test_live_notes_come_in_order(self):
        k = load_kit()
        d = self.link(k, 5)
        k["_scmk_live_start"]()
        for n in (10, 2, 3):
            self.note(d, n)
        _write(os.path.join(d, "push-4.json.tmp"), b"{")                 # the Studio's half-written note
        k["SCMK_LIVE"]["seq"] = 2
        self.assertEqual([n for n, _ in k["_scmk_live_read_notes"]()], [3, 10])

    def test_live_quit_removes_the_folder(self):
        k = load_kit()
        d = self.link(k, 5)
        k["_scmk_live_start"]()
        self.assertEqual(k["config"].python_exit_callbacks, [k["_scmk_live_quit"]])
        k["_scmk_live_quit"]()
        self.assertFalse(os.path.exists(d))

    def test_live_stops_when_the_link_is_removed(self):
        # the Studio closed (it removes link.json): the game stops listening
        k = load_kit()
        d = self.link(k, 5)
        k["_scmk_live_start"]()
        os.remove(os.path.join(d, "link.json"))
        self.assertEqual(k["_scmk_live_heartbeat"](), "done")
        self.assertFalse(k["SCMK_LIVE"]["on"])


class RigCut(unittest.TestCase):
    # rigs stage 2: a painted part cut out of the picture, its hole filled (work/SCModKit/cuts/DESIGN.md)
    @classmethod
    def setUpClass(cls):
        cls.k = load_kit()

    def f(self, name):
        return self.k[name]

    @staticmethod
    def picture(w, h, px):
        return bytearray(b"".join(bytes(px(x, y)) for y in range(h) for x in range(w)))

    @staticmethod
    def square(pw, ph, x0, y0, x1, y1, v=255):
        return bytearray(v if x0 <= x < x1 and y0 <= y < y1 else 0 for y in range(ph) for x in range(pw))

    def test_cut_alpha_samples_the_painting_bilinearly(self):
        # a 2 x 2 painting, one corner 255: picture pixel (0, 0) samples u = v = -0.375 -> clamped to 0 -> 255
        a = self.f("_scmk_rig_cut_alpha")(bytearray([255, 0, 0, 0]), 2, 2, (0, 0, 8, 8))
        self.assertEqual(len(a), 64)
        self.assertEqual(a[0 * 8 + 0], 255)
        # pixel (3, 0): u = 0.375 -> 255 * 0.625 = 159 painted: over half, so cut, 2 * 159 - 255 = 63 (a part's cut is
        # where its painting is strong: a bone's soft reach, its circle turned into paint, isn't cut out with it)
        self.assertEqual(a[0 * 8 + 3], 2 * int(255 * 0.625 + 0.5) - 255)
        self.assertEqual(a[0 * 8 + 4], 0)                       # pixel (4, 0): 96 painted, under half: not cut
        self.assertEqual(a[7 * 8 + 7], 0)                       # u = v = 1.375 -> clamped to 1 -> the 0 corner
        part = self.f("_scmk_rig_cut_alpha")(bytearray([255, 0, 0, 0]), 2, 2, (3, 0, 5, 1))
        self.assertEqual(list(part), [a[3], a[4]])

    def test_soft_reach_is_not_cut(self):
        # a bone's painting: a soft disk (its reach circle, 60) with a hard stroke (255) in it: only the stroke is cut
        paint = bytearray(60 for _ in range(20 * 20))
        for y in range(8, 12):
            for x in range(8, 12):
                paint[y * 20 + x] = 255
        box = self.f("_scmk_rig_cut_box")(paint, 20, 20, 80, 80)
        self.assertTrue(28 <= box[0] and box[2] <= 52 and 28 <= box[1] and box[3] <= 52, box)

    def test_cut_box_holds_every_cut_pixel(self):
        paint = bytearray(25 * 25)
        paint[12 * 25 + 12] = 200                                # one painted pixel of a 100 x 100 picture
        box = self.f("_scmk_rig_cut_box")(paint, 25, 25, 100, 100)
        whole = self.f("_scmk_rig_cut_alpha")(paint, 25, 25, (0, 0, 100, 100))
        inside = [(x, y) for y in range(100) for x in range(100) if whole[y * 100 + x]]
        self.assertEqual(box, (min(x for x, _ in inside), min(y for _, y in inside),
                               max(x for x, _ in inside) + 1, max(y for _, y in inside) + 1))
        self.assertEqual(self.f("_scmk_rig_cut_box")(paint, 25, 25, 100, 100, 10),
                         (box[0] - 10, box[1] - 10, box[2] + 10, box[3] + 10))
        self.assertEqual(self.f("_scmk_rig_cut_box")(paint, 25, 25, 100, 100, 90), (0, 0, 100, 100))
        self.assertIsNone(self.f("_scmk_rig_cut_box")(bytearray(625), 25, 25, 100, 100))

    def test_fill_keeps_known_and_see_through(self):
        # 8 x 8: left half opaque red, right half see-through, a hole across rows 3 and 4
        rgba = self.picture(8, 8, lambda x, y: [255, 0, 0, 255] if x < 4 else [0, 0, 0, 0])
        hole = bytearray(1 if 3 <= y <= 4 else 0 for y in range(8) for x in range(8))
        out = self.f("_scmk_rig_fill")(rgba, 8, 8, hole)
        self.assertEqual(len(out), len(rgba))
        for y in range(8):
            for x in range(8):
                i = (y * 8 + x) * 4
                if not hole[y * 8 + x]:
                    self.assertEqual(out[i:i + 4], rgba[i:i + 4])
                elif x <= 1:
                    self.assertEqual(out[i:i + 3], bytearray([255, 0, 0]))
                    self.assertGreaterEqual(out[i + 3], 250)
                elif x >= 6:
                    self.assertLessEqual(out[i + 3], 5)

    def test_fill_is_premultiplied(self):
        # a hole between opaque white and see-through black: no grey in any pixel that shows
        rgba = self.picture(8, 4, lambda x, y: [255, 255, 255, 255] if x < 3 else [0, 0, 0, 0])
        hole = bytearray(1 if 3 <= x <= 4 else 0 for y in range(4) for x in range(8))
        out = self.f("_scmk_rig_fill")(rgba, 8, 4, hole)
        for i in range(0, len(out), 4):
            if out[i + 3]:
                self.assertEqual(out[i:i + 3], bytearray([255, 255, 255]))

    def test_fill_leaves_no_haze(self):
        # a wide hole between opaque skin (left) and see-through background (the rest): the fill settles each pixel
        # to see-through or solid (a soft step between), never a half-clear haze across the hole
        w, h = 64, 32
        rgba = self.picture(w, h, lambda x, y: [230, 180, 150, 255] if x < 8 else [0, 0, 0, 0])
        hole = bytearray(1 if 8 <= x < 56 and 4 <= y < 28 else 0 for y in range(h) for x in range(w))
        out = self.f("_scmk_rig_fill")(rgba, w, h, hole)
        alphas = [out[(y * w + x) * 4 + 3] for y in range(h) for x in range(w) if hole[y * w + x]]
        between = [a for a in alphas if 25 < a < 230]
        self.assertLess(len(between), len(alphas) * 0.15, sorted(set(between))[:20])
        self.assertEqual(out[(16 * w + 50) * 4 + 3], 0)                 # far from the skin: see-through
        self.assertEqual(out[(16 * w + 9) * 4 + 3], 255)                 # beside it: solid

    def test_fill_keeps_a_soft_surround(self):
        # (the review's small items) a hole in a uniform half-clear shadow fills half-clear, not settled to see-through
        rgba = self.picture(16, 16, lambda x, y: [10, 10, 10, 102])
        hole = bytearray(1 if 5 <= x < 11 and 5 <= y < 11 else 0 for y in range(16) for x in range(16))
        out = self.f("_scmk_rig_fill")(rgba, 16, 16, hole)
        self.assertEqual(out[(8 * 16 + 8) * 4 + 3], 102)
        self.assertEqual(out[(8 * 16 + 8) * 4:(8 * 16 + 8) * 4 + 3], bytearray([10, 10, 10]))

    def test_fill_all_hole_is_see_through(self):
        out = self.f("_scmk_rig_fill")(bytearray(4 * 4 * 4), 4, 4, bytearray([1] * 16))
        self.assertEqual(out, bytearray(64))

    def cut_case(self):
        # 40 x 40 picture: a gradient, opaque; a painted 4 x 4 square (painting pixels 4..7) in a 10 x 10 painting
        rgba = self.picture(40, 40, lambda x, y: [x * 6, y * 6, 100, 255])
        return rgba, self.square(10, 10, 4, 4, 8, 8)

    def test_cut_pictures_base_and_part(self):
        rgba, paint = self.cut_case()
        base, parts = self.f("_scmk_rig_cut_pictures")(rgba, 40, 40, [("arm", paint, 10, 10, None)])
        box = self.f("_scmk_rig_cut_box")(paint, 10, 10, 40, 40)
        alpha = self.f("_scmk_rig_cut_alpha")(paint, 10, 10, (0, 0, 40, 40))
        self.assertEqual([(b, bx) for b, _, bx in parts], [("arm", box)])
        part = parts[0][1]
        self.assertEqual(len(base), 40 * 40 * 4)
        self.assertEqual(len(part), 40 * 40 * 4)
        for y in range(40):
            for x in range(40):
                i, c = (y * 40 + x) * 4, alpha[y * 40 + x]
                if c:
                    self.assertEqual(part[i:i + 3], rgba[i:i + 3])
                    self.assertEqual(part[i + 3], int(rgba[i + 3] * c / 255.0 + 0.5))
                    self.assertTrue(box[0] <= x < box[2] and box[1] <= y < box[3])
                else:
                    self.assertEqual(part[i + 3], 0)              # nothing of the part drawn there
                    self.assertEqual(base[i:i + 4], rgba[i:i + 4])
        # the hole filled from its edge: no pixel of the hole keeps its own colour where it differs from the fill's
        # source (the middle of the hole is an average of what's around it, opaque)
        mid = (20 * 40 + 20) * 4
        self.assertEqual(base[mid + 3], 255)
        self.assertNotEqual(base[mid:mid + 4], rgba[mid:mid + 4])

    def test_see_through_under_the_cut_stays_see_through(self):
        # 1.4.5's game check: where the picture is see-through under a cut, nothing was in front, so nothing is
        # filled there (a fill there showed at rest, the part see-through over it)
        def px(x, y):
            return (0, 0, 0, 0) if 18 <= x < 22 and 14 <= y < 26 else (200, 30, 30, 255)
        rgba = self.picture(40, 40, px)
        paint = self.square(10, 10, 3, 3, 7, 7)
        fill = (bytearray(b"\x09\x08\x07\xff") * 400, 20, 20, 10, 10)
        for prepared in (None, fill):
            base, parts = self.f("_scmk_rig_cut_pictures")(rgba, 40, 40, [("arm", paint, 10, 10, prepared)])
            for y in range(40):
                for x in range(40):
                    i = (y * 40 + x) * 4
                    if 18 <= x < 22 and 14 <= y < 26:
                        self.assertEqual(bytes(base[i:i + 4]), b"\0\0\0\0", (x, y, prepared is None))
            # at rest the part over the base is the picture: no fill shows through a see-through part
            self.assertEqual(parts[0][1][(20 * 40 + 20) * 4 + 3], 0)

    def test_cut_pictures_prepared_fill(self):
        rgba, paint = self.cut_case()
        box = self.f("_scmk_rig_cut_box")(paint, 10, 10, 40, 40)
        fx, fy = box[0], box[1]
        fw, fh = (box[2] - box[0]) // 2, box[3] - box[1]        # covers the left half of the box only
        fill = bytearray([9, 8, 7, 255] * (fw * fh))
        base, _ = self.f("_scmk_rig_cut_pictures")(rgba, 40, 40, [("arm", paint, 10, 10, (fill, fw, fh, fx, fy))])
        built, _ = self.f("_scmk_rig_cut_pictures")(rgba, 40, 40, [("arm", paint, 10, 10, None)])
        alpha = self.f("_scmk_rig_cut_alpha")(paint, 10, 10, (0, 0, 40, 40))
        for y in range(40):
            for x in range(40):
                i = (y * 40 + x) * 4
                if not alpha[y * 40 + x]:
                    continue
                if fx <= x < fx + fw and fy <= y < fy + fh:
                    self.assertEqual(base[i:i + 4], bytearray([9, 8, 7, 255]))
                else:
                    self.assertEqual(base[i:i + 4], built[i:i + 4])

    def test_overlapping_cuts_fill_from_neither(self):
        # a red picture; two cuts side by side whose holes overlap, the second painted on blue
        def px(x, y):
            return [0, 0, 255, 255] if 20 <= x < 28 and 12 <= y < 28 else [255, 0, 0, 255]
        rgba = self.picture(40, 40, px)
        a, b = self.square(10, 10, 3, 3, 6, 7), self.square(10, 10, 5, 3, 8, 7)
        base, parts = self.f("_scmk_rig_cut_pictures")(rgba, 40, 40, [("a", a, 10, 10, None), ("b", b, 10, 10, None)])
        self.assertEqual([p[0] for p in parts], ["a", "b"])
        ua = self.f("_scmk_rig_cut_alpha")(a, 10, 10, (0, 0, 40, 40))
        ub = self.f("_scmk_rig_cut_alpha")(b, 10, 10, (0, 0, 40, 40))
        for y in range(40):
            for x in range(40):
                if ua[y * 40 + x] or ub[y * 40 + x]:
                    i = (y * 40 + x) * 4
                    self.assertLess(base[i + 2], 128, (x, y))      # filled from the red around, never the blue cut

    # ---- loading (Task 2): a rig's "cuts" read beside its skin, made in memory ----------------------------------
    SKELETON = Rig.SKELETON
    SKIN = Rig.SKIN

    def loaded(self, cuts, files=None, pics=None, quality="high"):
        raw = {"rig/paint/hand.png": b"png"}
        raw.update(files or {})
        raw = {n: v for n, v in raw.items() if v is not None}
        k, motion = Rig.kit(self, skin=dict(self.SKIN, cuts=cuts), raw=raw)
        k["persistent"].scmk_g_quality = quality
        reads = []
        pics = dict(pics or {})
        pics.setdefault("images/x.png", (bytearray(b"\x10\x20\x30\xff") * (400 * 200), 400, 200))
        pics.setdefault("rig/paint/hand.png", (self.painting(), 100, 50))

        def read(path):
            reads.append(path)
            if path not in pics:
                raise IOError("no " + path)
            return pics[path]
        k["_scmk_rig_read_rgba"] = read
        made = []

        class Surface(object):
            # Ren'Py's surface (pgrender.surface): from_data takes the pixels, R G B A a pixel, rows packed
            def __init__(self, size, alpha):
                self.size, self.alpha = size, alpha

            def from_data(self, data):
                made.append((bytes(data), self.size, "RGBA" if self.alpha else "RGB"))
        k["renpy"].display.pgrender = types.SimpleNamespace(surface=Surface)
        logged = []
        k["scmk"].me.log = logged.append
        rig = motion.rig("rig/skeleton.json", "rig/skin.json")
        return k, rig, logged, reads, made

    @staticmethod
    def painting(x0=80, y0=15, x1=95, y1=35):
        # the hand's painting (100 x 50, a quarter of 400 x 200): a block around the hand at (350, 100)
        p = bytearray(100 * 50)
        for y in range(y0, y1):
            p[y * 100 + x0:y * 100 + x1] = b"\xff" * (x1 - x0)
        return bytearray(b"".join(bytes([255, 255, 255, v]) for v in p))

    def test_cut_loads_and_draws_from_memory(self):
        k, rig, logged, reads, made = self.loaded({"picture": "images/x.png", "bones": {"hand": {}}})
        self.assertEqual([l for l in logged if "made in" not in l], [])
        self.assertEqual(rig.cut_bones, ("hand",))
        self.assertEqual(rig.cut_name, "images/x.png")
        cut = rig.cut_pictures()
        self.assertEqual(cut["leave_out"], ("hand",))
        self.assertIsInstance(cut["base"], k["_SCMKSurface"])
        self.assertEqual([p[0] for p in cut["parts"]], ["hand"])
        self.assertIsInstance(cut["parts"][0][1], k["_SCMK_IM"].Composite)      # (1.4.5) its box, placed
        self.assertIsInstance(cut["parts"][0][1].parts[1], k["_SCMKSurface"])
        self.assertEqual([(m[1], m[2]) for m in made][0], ((400, 200), "RGBA"))
        self.assertEqual(made[1][2], "RGBA")
        self.assertIs(rig.cut_pictures(), cut)                   # made once
        self.assertEqual(reads.count("images/x.png"), 1)
        # the picture named as a string, as an Image, or as an Image a displayable shows: the cut one; others not
        self.assertTrue(rig.is_cut("images/x.png"))
        self.assertTrue(rig.is_cut(k["Image"]("images/x.png")))
        self.assertTrue(rig.is_cut(k["renpy"].display.layout.DynamicDisplayable(lambda st, at: (k["Image"]("images/x.png"), None))))
        self.assertFalse(rig.is_cut(k["Image"]("images/y.png")))
        self.assertFalse(rig.is_cut("images/y.png"))

    def test_cut_beside_the_skin(self):
        k, rig, logged, reads, made = self.loaded({"picture": "pic.png", "bones": {"hand": {}}},
                                                  files={"rig/pic.png": b"png"},
                                                  pics={"rig/pic.png": (bytearray(400 * 200 * 4), 400, 200)})
        self.assertEqual(rig.cut_name, "rig/pic.png")
        self.assertIsNotNone(rig.cut_pictures())

    def test_cut_problems_leave_that_bone_uncut(self):
        # (cuts, the picture reader's answers, the bone named, words in the line, still cut?)
        cases = [
            ({"picture": "images/x.png", "bones": {"arm": {}}}, {}, "arm", "the skin has no bone arm", False),
            ({"picture": "images/x.png", "bones": {"root": {}}}, {}, "root", "the first bone", False),
            ({"picture": "images/x.png", "bones": {"hand": {}}}, {"images/x.png": (bytearray(16), 2, 2)}, "hand",
             "is 2 x 2, not the rig's 400 x 200", False),
            ({"picture": "images/none.png", "bones": {"hand": {}}}, {}, "hand", "couldn't be read", False),
            ({"picture": "images/x.png", "bones": {"hand": {}}}, {"rig/paint/hand.png": (bytearray(16), 2, 2)},
             "hand", "the painting is 2 x 2, not 100 x 50", False),
            ({"picture": "images/x.png", "bones": {"hand": {"fill": "fill/hand.png"}}}, {}, "hand",
             '"fill" and "at" go together', True),
            ("nope", {}, None, '"cuts" is not', False),
            ({"picture": 5, "bones": {"hand": {}}}, {}, None, '"picture"', False),
        ]
        for cuts, pics, bone, why, still in cases:
            k, rig, logged, reads, made = self.loaded(cuts, pics=pics)
            self.assertIsNotNone(rig, why)
            said = [l for l in logged if "cut" in l and "made in" not in l]
            self.assertEqual(len(said), 1, (why, logged))
            self.assertIn(why, said[0])
            if bone:
                self.assertIn(bone, said[0])
            self.assertEqual(rig.cut_pictures() is not None, still, why)
            rig.cut_pictures()
            self.assertEqual(len([l for l in logged if "cut" in l and "made in" not in l]), 1, why)   # said once

    def test_missing_painting_file_uncut(self):
        k, rig, logged, reads, made = self.loaded({"picture": "images/x.png", "bones": {"hand": {}}},
                                                  files={"rig/paint/hand.png": None})
        self.assertEqual(rig.cut_bones, ())
        self.assertTrue(any("no painting" in l for l in logged), logged)

    def test_missing_fill_falls_back_to_built_in(self):
        k, rig, logged, reads, made = self.loaded(
            {"picture": "images/x.png", "bones": {"hand": {"fill": "fill/hand.png", "at": [300, 50]}}})
        self.assertEqual(rig.cut_bones, ("hand",))
        self.assertIsNotNone(rig.cut_pictures())
        said = [l for l in logged if "cut" in l and "made in" not in l]
        self.assertEqual(len(said), 1, logged)
        self.assertIn("its built-in fill is used", said[0])

    def test_prepared_fill_used(self):
        fill = (bytearray(b"\x09\x08\x07\xff") * (120 * 120), 120, 120)
        k, rig, logged, reads, made = self.loaded(
            {"picture": "images/x.png", "bones": {"hand": {"fill": "fill/hand.png", "at": [300, 40]}}},
            files={"rig/fill/hand.png": b"png"}, pics={"rig/fill/hand.png": fill})
        self.assertEqual([l for l in logged if "cut" in l and "made in" not in l], [])
        rig.cut_pictures()
        base = made[0][0]
        i = (100 * 400 + 350) * 4                                  # the hand's middle: in the hole, under the fill
        self.assertEqual(base[i:i + 4], b"\x09\x08\x07\xff")
        j = (5 * 400 + 5) * 4                                      # far from the hole: the picture
        self.assertEqual(base[j:j + 4], b"\x10\x20\x30\xff")

    def test_cut_rig_from_a_save(self):
        import copy
        k, rig, logged, reads, made = self.loaded({"picture": "images/x.png", "bones": {"hand": {}}})
        first = rig.cut_pictures()

        def plain(v):
            if isinstance(v, (str, int, float, bool, type(None))):
                return True
            if isinstance(v, (list, tuple)):
                return all(plain(x) for x in v)
            if isinstance(v, dict):
                return all(plain(x) for x in v.keys()) and all(plain(x) for x in v.values())
            return False
        for name in ("cuts_spec", "cut_bones", "cut_name", "cut_paths"):
            self.assertTrue(plain(getattr(rig, name)), name)
        self.assertFalse(any(isinstance(v, k["_SCMKSurface"]) for v in vars(rig).values()))
        restored = copy.copy(rig)                                 # another object with the same state, as a load gives
        # (the review's small items) while the rig the game loaded is there, the restored one uses its pictures: no
        # second copy, nothing made while it plays
        self.assertIs(restored.cut_pictures(), first)
        self.assertEqual(reads.count("images/x.png"), 1)
        import gc
        del rig, first
        gc.collect()
        lone = copy.copy(restored)                                # its twin gone too: made again, once
        del restored
        gc.collect()
        again = lone.cut_pictures()
        self.assertIsNotNone(again)
        self.assertIs(lone.cut_pictures(), again)
        self.assertEqual(reads.count("images/x.png"), 2)

    def test_prepared_fill_covering_the_hole_skips_the_built_in(self):
        # (the review's small items) a prepared fill over the whole hole: no built-in fill made for nothing
        calls = []
        cover = (bytearray(b"\x09\x08\x07\xff") * (120 * 120), 120, 120)
        for at, want in (([290, 40], 0), ([330, 40], 1)):
            k, rig, logged, reads, made = self.loaded(
                {"picture": "images/x.png", "bones": {"hand": {"fill": "fill/hand.png", "at": at}}},
                files={"rig/fill/hand.png": b"png"}, pics={"rig/fill/hand.png": cover})
            fill = k["_scmk_rig_fill"]
            k["_SCMK_RIG_CUTS"].clear()
            k["_SCMK_RIG_CUT_PLANS"].clear()                     # (1.4.5) its fills are shared through the plan
            k["_scmk_rig_fill"] = lambda *a, f=fill: calls.append(1) or f(*a)
            calls.clear()
            self.assertIsNotNone(rig.cut_pictures())
            self.assertEqual(len(calls), want, at)

    def test_fill_place_rounds_half_up(self):
        # (the review's small items) "at": [x.5, y.5] places a fill as the Studio does (half up, not to even)
        cover = (bytearray(b"\x09\x08\x07\xff") * (120 * 120), 120, 120)
        k, rig, logged, reads, made = self.loaded(
            {"picture": "images/x.png", "bones": {"hand": {"fill": "fill/hand.png", "at": [330.5, 40.5]}}},
            files={"rig/fill/hand.png": b"png"}, pics={"rig/fill/hand.png": cover})
        base = made[0][0]
        cut = k["_scmk_rig_cut_alpha"](bytearray(self.painting()[3::4]), 100, 50, (0, 0, 400, 200))
        self.assertTrue(cut[100 * 400 + 330] and cut[100 * 400 + 331])           # both in the hole
        self.assertEqual(base[(100 * 400 + 331) * 4:(100 * 400 + 331) * 4 + 4], b"\x09\x08\x07\xff")
        self.assertNotEqual(base[(100 * 400 + 330) * 4:(100 * 400 + 330) * 4 + 4], b"\x09\x08\x07\xff")

    def test_old_save_rig_has_no_cuts(self):
        k, rig, logged, reads, made = self.loaded({"picture": "images/x.png", "bones": {"hand": {}}})
        for name in ("cuts_spec", "cut_bones", "cut_name", "cut_paths"):
            del rig.__dict__[name]
        self.assertIsNone(rig.cut_pictures())
        self.assertEqual(rig.cut_bones, ())
        self.assertIsNone(rig.cut_name)

    # ---- drawing (Task 3): the base without the cut bones, each part with the whole skin -------------------------
    def shown(self, k, rig, picture="images/x.png", t=0):
        # one frame of rig.displayable(picture): the group drawn for the picture
        k["renpy"].get_renderer_info = lambda: {"models": True}
        frame = rig.displayable(picture).fn(t, t)[0]
        return frame.children[0]

    def test_base_leaves_out_the_cut_bones(self):
        k, rig, logged, reads, made = self.loaded({"picture": "images/x.png", "bones": {"hand": {}}})
        group = self.shown(k, rig)
        base, part = group.children
        self.assertEqual(group.xysize, (400, 200))
        self.assertEqual([b[0] for b in base._skin], ["root"])
        self.assertEqual([b[0] for b in part._skin], ["root", "hand"])
        self.assertEqual(base.shaders[-1], "scmk.rig.skin1")
        self.assertEqual(part.shaders[-1], "scmk.rig.skin2")
        cut = rig.cut_pictures()
        self.assertIs(base.picture, cut["base"])
        self.assertIs(part.picture, cut["parts"][0][1])

    def test_at_rest_the_part_covers_the_hole(self):
        k, rig, logged, reads, made = self.loaded({"picture": "images/x.png", "bones": {"hand": {}}})
        rest = rig.pose(0)
        for x, y in ((350, 100), (330, 80), (200, 100), (10, 10)):
            a, b = rig.at(rest, x, y), rig.at(rest, x, y, leave_out=("hand",))
            self.assertAlmostEqual(a[0], b[0], places=6)
            self.assertAlmostEqual(a[1], b[1], places=6)

    def test_cut_bone_left_out_moves_with_the_bones_under_it(self):
        k, rig, logged, reads, made = self.loaded({"picture": "images/x.png", "bones": {"hand": {}}})
        pose = rig.pose(1)
        got = rig.at(pose, 350, 100, leave_out=("hand",))
        want = k["_scmk_rig_apply"](pose["root"], 350, 100)
        self.assertAlmostEqual(got[0], want[0], places=6)
        self.assertAlmostEqual(got[1], want[1], places=6)
        whole = rig.at(pose, 350, 100)
        self.assertGreater(abs(whole[0] - got[0]) + abs(whole[1] - got[1]), 5)   # the part itself moves off

    def test_cut_follows_the_tier(self):
        k, rig, logged, reads, made = self.loaded({"picture": "images/x.png", "bones": {"hand": {}}}, quality="light")
        group = self.shown(k, rig)
        registered = {n for n, _ in self.registered}
        for q in ("light", "extreme", "medium", "light"):
            k["persistent"].scmk_g_quality = q
            group = self.shown(k, rig)
            base, part = group.children
            base.render(400, 200, 0, 0)
            part.render(400, 200, 0, 0)
            self.assertNotIn("hand", [b[0] for b in base._skin], q)
            self.assertIn(base.shaders[-1], registered, q)
            self.assertIn(part.shaders[-1], registered, q)

    def test_cut_on_a_mesh(self):
        # with a mesh painted for hand and root: the base draws its mesh with root's values only, the part with both
        mesh = json.dumps(Rig.mesh(bones=("root", "hand"))).encode("utf-8")
        raw = {"rig/paint/hand.png": b"png", "rig/mesh.json": mesh}
        k, motion = Rig.kit(self, skin=dict(self.SKIN, mesh="mesh.json",
                                            cuts={"picture": "images/x.png", "bones": {"hand": {}}}), raw=raw)
        k["_scmk_rig_read_rgba"] = lambda path: ((self.painting(), 100, 50) if path.endswith("hand.png") else
                                                (bytearray(b"\x10\x20\x30\xff") * (400 * 200), 400, 200))
        k["renpy"].display.pgrender = types.SimpleNamespace(
            surface=lambda size, alpha: types.SimpleNamespace(from_data=lambda data: None))
        k["persistent"].scmk_g_quality = "light"
        rig = motion.rig("rig/skeleton.json", "rig/skin.json")
        registered = {n for n, _ in self.registered}
        base, part = self.shown(k, rig).children
        self.assertEqual(base.shaders[-1], "scmk.rig.skin1_m0")
        self.assertEqual(part.shaders[-1], "scmk.rig.skin2_m0_1")
        self.assertIn(base.shaders[-1], registered)
        self.assertIn(part.shaders[-1], registered)
        self.assertEqual(base.render(400, 200, 0, 0).mesh.layout.attributes, [("a_tex_coord", 2), ("a_m0", 4)])

    def test_cut_layer_saves_without_its_picture(self):
        # the final review: a save that holds a cut layer can't hold its in-memory picture (a surface): the layer
        # leaves it out and finds it again from its rig after loading; an uncut layer keeps its picture as before
        k, rig, logged, reads, made = self.loaded({"picture": "images/x.png", "bones": {"hand": {}}})
        base, part = self.shown(k, rig).children
        cut = rig.cut_pictures()
        for layer, want in ((base, cut["base"]), (part, cut["parts"][0][1])):
            state = layer.__getstate__()
            self.assertNotIn("picture", state)
            again = object.__new__(type(layer))
            again.__dict__.update(state)
            again.after_setstate()
            self.assertIs(again.picture, want)
        plain = rig.skinned("images/y.png", rig.pose(0))
        self.assertEqual(plain.__getstate__()["picture"], "images/y.png")

    def test_a_bone_named_base_cuts(self):
        # the final review: the base's kept layer and a part's never share a key, whatever the part's bone is called
        skeleton = json.loads(json.dumps(Rig.SKELETON).replace('"hand"', '"base"'))
        skin = {"size": [400, 200], "root_floor": 0.001, "skin": {"root": [200, 100, 30], "base": [350, 100, 30]},
                "cuts": {"picture": "images/x.png", "bones": {"base": {}}}}
        k, motion = Rig.kit(self, skeleton=skeleton, skin=skin, raw={"rig/paint/base.png": b"png"})
        k["_scmk_rig_read_rgba"] = lambda path: ((self.painting(), 100, 50) if path.endswith("base.png") else
                                                (bytearray(b"\x10\x20\x30\xff") * (400 * 200), 400, 200))
        k["renpy"].display.pgrender = types.SimpleNamespace(
            surface=lambda size, alpha: types.SimpleNamespace(from_data=lambda data: None))
        rig = motion.rig("rig/skeleton.json", "rig/skin.json")
        first, second = self.shown(k, rig).children
        self.assertIsNot(first, second)
        self.assertEqual([b[0] for b in first._skin], ["root"])
        self.assertEqual([b[0] for b in second._skin], ["root", "base"])

    def test_uncut_rigs_draw_as_before(self):
        k, rig, logged, reads, made = self.loaded({"picture": "images/x.png", "bones": {"arm": {}}})
        self.assertIsNone(rig.cut_pictures())
        layer = self.shown(k, rig)
        self.assertEqual([b[0] for b in layer._skin], ["root", "hand"])
        self.assertEqual(layer.picture, "images/x.png")
        k2, rig2, logged2, reads2, made2 = self.loaded({"picture": "images/x.png", "bones": {"hand": {}}})
        other = self.shown(k2, rig2, picture="images/y.png")          # another picture of a cut rig: uncut
        self.assertEqual(other.picture, "images/y.png")
        self.assertEqual([b[0] for b in other._skin], ["root", "hand"])

    def test_the_group_and_its_layers_are_kept(self):
        k, rig, logged, reads, made = self.loaded({"picture": "images/x.png", "bones": {"hand": {}}})
        k["renpy"].get_renderer_info = lambda: {"models": True}
        d = rig.displayable("images/x.png")
        first = d.fn(0, 0)[0].children[0]
        second = d.fn(0.5, 0.5)[0].children[0]
        self.assertIs(first, second)

    def test_fill_time_for_the_hero_sleeve(self):
        import time
        w, h = 1920, 1080
        rgba = bytearray(b"\x80\x60\x40\xff") * (w * h)
        pw, ph = 480, 270
        paint = self.square(pw, ph, 100, 100, 190, 235)          # a box of about 360 x 540 picture pixels
        took = 99.0
        for _ in range(3):                                       # the best of three: a busy PC isn't the code
            t = time.perf_counter()
            base, parts = self.f("_scmk_rig_cut_pictures")(rgba, w, h, [("sleeve", paint, pw, ph, None)])
            took = min(took, time.perf_counter() - t)
        box = parts[0][2]
        self.assertGreaterEqual((box[2] - box[0]) * (box[3] - box[1]), 360 * 540)
        self.assertLess(took, 0.5, "the hero sleeve's cut took {:.2f} s".format(took))


class RigCutEvery(unittest.TestCase):
    # kit 1.4.5: cuts on every picture the rig bends, the stack (work/SCModKit/1.4.5/DESIGN.md)
    @classmethod
    def setUpClass(cls):
        cls.k = load_kit()

    def f(self, name):
        return self.k[name]

    SKELETON = Rig.SKELETON
    SKIN = Rig.SKIN
    loaded = RigCut.loaded
    painting = staticmethod(RigCut.painting)
    square = staticmethod(RigCut.square)

    LEGS = "images/scenes/underdecks_rite/legs_1.png"
    RED = "images/scenes/underdecks_rite/red.png"

    # ---- Task 2: the new "cuts" form ------------------------------------------------------------------------
    def test_new_form_reads_bones_fills_skip(self):
        k, rig, logged, reads, made = self.loaded(
            {"bones": {"hand": {}},
             "fills": {self.LEGS: {"hand": {"fill": "fill/legs_1/hand.png", "at": [10, 20]}}},
             "skip": [self.RED]},
            files={"rig/fill/legs_1/hand.png": b"png"})
        self.assertEqual([l for l in logged if "cut" in l], [])
        self.assertTrue(rig.cut_every)
        self.assertIsNone(rig.cut_name)
        self.assertEqual(rig.cut_bones, ("hand",))
        self.assertEqual(rig.cut_fills, {self.LEGS: {"hand": ("rig/fill/legs_1/hand.png", (10.0, 20.0))}})
        self.assertEqual(rig.cut_skip, frozenset([self.RED]))

    def test_new_form_bad_fill_uses_built_in(self):
        for fills, why in [({self.LEGS: {"hand": {"fill": "fill/legs_1/hand.png", "at": [1, 2]}}}, "is not there"),
                           ({self.LEGS: {"hand": {"fill": "fill/legs_1/hand.png"}}}, '"fill" and "at" go together')]:
            k, rig, logged, reads, made = self.loaded({"bones": {"hand": {}}, "fills": fills})
            said = [l for l in logged if "cut" in l]
            self.assertEqual(len(said), 1, (why, logged))
            self.assertIn(why, said[0])
            self.assertIn("hand", said[0])
            self.assertIn(self.LEGS, said[0])
            self.assertEqual(rig.cut_fills, {})
            self.assertEqual(rig.cut_bones, ("hand",))

    def test_new_form_bad_shapes(self):
        for cuts, why in [({"bones": {"hand": {}}, "fills": [1]}, '"fills"'),
                          ({"bones": {"hand": {}}, "skip": "red.png"}, '"skip"'),
                          ({"bones": {"hand": {}}, "skip": [1]}, '"skip"')]:
            k, rig, logged, reads, made = self.loaded(cuts)
            said = [l for l in logged if "cut" in l]
            self.assertEqual(len(said), 1, (why, logged))
            self.assertIn(why, said[0])
            self.assertEqual((rig.cut_fills, rig.cut_skip), ({}, frozenset()))
            self.assertEqual(rig.cut_bones, ("hand",))

    def test_old_form_unchanged(self):
        k, rig, logged, reads, made = self.loaded({"picture": "images/x.png", "bones": {"hand": {}}})
        self.assertFalse(rig.cut_every)
        self.assertEqual(rig.cut_name, "images/x.png")
        self.assertEqual((rig.cut_fills, rig.cut_skip), ({}, frozenset()))
        self.assertIsNotNone(rig.cut_pictures())

    # ---- Task 3: a cut on every picture, each with its own fill --------------------------------------------------
    shown = RigCut.shown
    picture = staticmethod(RigCut.picture)
    A, B, C = "images/a.png", "images/b.png", "images/c.png"

    def every(self, fills=None, skip=None, files=None, pics=None):
        cuts = {"bones": {"hand": {}}}
        if fills is not None:
            cuts["fills"] = fills
        if skip is not None:
            cuts["skip"] = skip
        allpics = {self.A: (bytearray(b"\x10\x20\x30\xff") * (400 * 200), 400, 200),
                   self.B: (bytearray(b"\x50\x60\x70\xff") * (400 * 200), 400, 200)}
        allpics.update(pics or {})
        return self.loaded(cuts, files=files, pics=allpics)

    @staticmethod
    def px(base, x, y):
        i = (y * 400 + x) * 4
        return bytes(base[i:i + 4])

    def test_every_picture_is_cut_with_its_own_fill(self):
        fill = (bytearray(b"\x09\x08\x07\xff") * (120 * 120), 120, 120)
        k, rig, logged, reads, made = self.every(
            fills={self.B: {"hand": {"fill": "fill/b/hand.png", "at": [300, 40]}}},
            files={"rig/fill/b/hand.png": b"png"}, pics={"rig/fill/b/hand.png": fill})
        self.assertEqual(made, [])                                 # nothing made at load
        self.assertTrue(rig.is_cut(self.A))
        self.assertTrue(rig.is_cut(k["Image"](self.B)))
        ca, cb = rig.cut_pictures(self.A), rig.cut_pictures(self.B)
        self.assertIsNot(ca, cb)
        self.assertEqual((ca["leave_out"], cb["leave_out"]), (("hand",), ("hand",)))
        self.assertEqual(len(made), 4)                             # a's base and part, then b's
        self.assertEqual(self.px(made[0][0], 350, 100), b"\x10\x20\x30\xff")   # a: filled from a's own pixels
        self.assertEqual(self.px(made[2][0], 350, 100), b"\x09\x08\x07\xff")   # b: its prepared fill
        self.assertEqual([l for l in logged if "cut" in l and "made in" not in l], [])
        self.assertIsNone(rig.cut_pictures())                      # no one picture in this form

    def test_nothing_under_the_cut_is_not_cut(self):
        clear = self.picture(400, 200, lambda x, y: (1, 2, 3, 255) if x < 250 else (0, 0, 0, 0))
        k, rig, logged, reads, made = self.every(pics={self.C: (clear, 400, 200)})
        self.assertFalse(rig.is_cut(self.C))
        self.assertIsNone(rig.cut_pictures(self.C))
        self.assertEqual([l for l in logged if "cut" in l and "made in" not in l], [])
        self.assertTrue(rig.is_cut(self.A))

    def test_skipped_picture_is_not_cut(self):
        k, rig, logged, reads, made = self.every(skip=[self.A])
        self.assertFalse(rig.is_cut(self.A))
        self.assertIsNone(rig.cut_pictures(self.A))
        self.assertNotIn(self.A, reads)
        self.assertTrue(rig.is_cut(self.B))

    def test_make_cuts_makes_each_once(self):
        k, rig, logged, reads, made = self.every()
        took = rig.make_cuts([self.A, self.B, self.A])
        self.assertIsInstance(took, float)
        self.assertEqual((reads.count(self.A), reads.count(self.B)), (1, 1))
        rig.cut_pictures(self.A)
        rig.is_cut(self.B)
        rig.make_cuts([self.A, self.B])
        self.assertEqual((reads.count(self.A), reads.count(self.B)), (1, 1))

    def test_sixteen_pictures_fill_in_time(self):
        # a scene like Rite: sixteen pictures, three with their own art under the cut, four more the same there as
        # one of them (outfit stages that differ elsewhere), nine see-through there (outfit layers away from the arm)
        import time
        w, h, pw, ph = 1920, 1080, 480, 270
        skin = dict(self.SKIN, size=[w, h], cuts={"bones": {"hand": {}}})
        k, motion = Rig.kit(self, skin=skin, raw={"rig/paint/hand.png": b"png"})
        paint = self.square(pw, ph, 100, 100, 190, 235)          # a box of about 360 x 540 picture pixels
        paint = bytearray(b"".join(bytes([255, 255, 255, v]) for v in paint))
        art = [bytearray(bytes([40 * i, 60, 80, 255])) * (w * h) for i in range(3)]
        stage = bytearray(art[0])
        stage[:w * 100 * 4] = b"\x01\x02\x03\xff" * (w * 100)      # differs only far from the cut
        clear = bytearray(b"\x01\x02\x03\xff") * (w * 300) + bytearray(w * (h - 300) * 4)
        pics = art + [stage] * 4 + [clear] * 9
        names = ["images/p{}.png".format(i) for i in range(16)]
        by = dict(zip(names, pics))
        k["_scmk_rig_read_rgba"] = lambda path: (paint, pw, ph) if path.endswith("hand.png") else (by[path], w, h)
        k["renpy"].display.pgrender = types.SimpleNamespace(
            surface=lambda size, alpha: types.SimpleNamespace(from_data=lambda data: None))
        rig = motion.rig("rig/skeleton.json", "rig/skin.json")
        took = one = 99.0
        for _ in range(3):                                       # the best of three: a busy PC isn't the code
            k["_SCMK_RIG_CUTS"].clear()
            k["_SCMK_RIG_CUT_PLANS"].clear()
            t = time.perf_counter()
            rig.make_cuts(names)
            took = min(took, time.perf_counter() - t)
            k["_SCMK_RIG_CUTS"].clear()
            k["_SCMK_RIG_CUT_PLANS"].clear()
            t = time.perf_counter()
            rig.make_cuts(names[:1])
            one = min(one, time.perf_counter() - t)
        self.assertEqual([rig.is_cut(n) for n in names], [True] * 7 + [False] * 9)
        self.assertLess(one, 0.5, "one picture's cut took {:.2f} s".format(one))
        self.assertLess(took, 1.5, "sixteen pictures' cuts took {:.2f} s".format(took))

    def test_a_cut_bone_without_a_cut_leaves_no_unknown_shader(self):
        # the final review: of two cut bones, one painted nowhere over half: it is dropped at load (said once), and
        # every cut picture's base leaves out exactly the bones whose shaders were made at load (an unknown shader
        # is Ren'Py's crash screen)
        skin = dict(self.SKIN, skin=dict(self.SKIN["skin"], arm=[300, 100, 30]), cuts={"bones": {"arm": {}, "hand": {}}})
        k, motion = Rig.kit(self, skin=skin, raw={"rig/paint/hand.png": b"png", "rig/paint/arm.png": b"png"})
        empty = bytearray(b"".join(bytes([255, 255, 255, 100]) for _ in range(100 * 50)))     # under half everywhere
        pic = (bytearray(b"\x10\x20\x30\xff") * (400 * 200), 400, 200)
        k["_scmk_rig_read_rgba"] = lambda path: ((RigCut.painting(), 100, 50) if path.endswith("hand.png") else
                                                (empty, 100, 50) if path.endswith("arm.png") else pic)
        k["renpy"].display.pgrender = types.SimpleNamespace(
            surface=lambda size, alpha: types.SimpleNamespace(from_data=lambda data: None))
        logged = []
        k["scmk"].me.log = logged.append
        rig = motion.rig("rig/skeleton.json", "rig/skin.json")
        self.assertEqual(rig.cut_bones, ("hand",))
        said = [l for l in logged if "cut arm" in l]
        self.assertEqual(len(said), 1, logged)
        self.assertIn("nothing painted over half", said[0])
        registered = {n for n, _ in self.registered}
        base, part = self.shown(k, rig, picture=self.A).children
        self.assertEqual(base.leave_out, ("hand",))
        base.render(400, 200, 0, 0)
        self.assertIn(base.shaders[-1], registered)

    def test_a_reloaded_rig_with_a_new_fill_makes_its_own_cut(self):
        # the final review: the live link's reload loads the rig again while the old one lives on; a fill made since
        # (Use a picture, AI fill) must be drawn, not the old rig's cut taken as its twin
        fill = (bytearray(b"\x09\x08\x07\xff") * (120 * 120), 120, 120)
        k, rig, logged, reads, made = self.every(files={"rig/fill/a/hand.png": b"png"}, pics={"rig/fill/a/hand.png": fill})
        first = rig.cut_pictures(self.A)
        skin = dict(self.SKIN, cuts={"bones": {"hand": {}}, "fills": {self.A: {"hand": {"fill": "fill/a/hand.png", "at": [300, 40]}}}})
        k["renpy"]._files["rig/skin.json"] = json.dumps(skin).encode("utf-8")
        again = k["scmk"].motion.rig("rig/skeleton.json", "rig/skin.json")
        cut = again.cut_pictures(self.A)
        self.assertIsNot(cut, first)
        self.assertEqual(self.px(made[-2][0], 350, 100), b"\x09\x08\x07\xff")     # its base: the new fill

    def test_parts_are_kept_box_sized(self):
        # the final review: a cut part is kept as its box (not a whole picture of see-through around it), placed at
        # the box when its texture is made; the base stays the picture's size
        k, rig, logged, reads, made = self.every()
        cut = rig.cut_pictures(self.A)
        box = k["_SCMK_RIG_CUT_PLANS"][rig][1][0][1]
        self.assertEqual([m[1] for m in made], [(400, 200), (box[2] - box[0], box[3] - box[1])])
        part = cut["parts"][0][1]
        self.assertIsInstance(part, k["_SCMK_IM"].Composite)
        self.assertEqual(part.size, (400, 200))
        self.assertEqual(part.parts[0], (box[0], box[1]))
        self.assertIsInstance(part.parts[1], k["_SCMKSurface"])

    def test_every_picture_layer_from_a_save(self):
        k, rig, logged, reads, made = self.every()
        rig.cut_pictures(self.A)
        group = self.shown(k, rig, picture=self.B)
        base, part = group.children
        cb = rig.cut_pictures(self.B)
        self.assertIs(part.picture, cb["parts"][0][1])
        for layer, want in ((base, cb["base"]), (part, cb["parts"][0][1])):
            state = layer.__getstate__()
            self.assertNotIn("picture", state)
            self.assertEqual(state.get("cut_picture"), self.B)
            again = object.__new__(type(layer))
            again.__dict__.update(state)
            again.after_setstate()
            self.assertIs(again.picture, want)

    def test_old_form_layer_from_a_save(self):
        k, rig, logged, reads, made = self.loaded({"picture": "images/x.png", "bones": {"hand": {}}})
        base, part = self.shown(k, rig).children
        cut = rig.cut_pictures()
        state = part.__getstate__()
        state.pop("cut_picture", None)                          # a layer saved by kit 1.4.0
        again = object.__new__(type(part))
        again.__dict__.update(state)
        again.after_setstate()
        self.assertIs(again.picture, cut["parts"][0][1])


class RigPieces(unittest.TestCase):
    # kit 1.4.5 part 2: a rig's cuts as an ordered list of named pieces, each with a shape, art of its own per picture
    # and optionally a bone (work/SCModKit/1.4.5/DESIGN_part2.md)
    @classmethod
    def setUpClass(cls):
        cls.k = load_kit()

    SKELETON = Rig.SKELETON
    SKIN = dict(Rig.SKIN, skin={"root": [200, 100, 30], "arm": [300, 100, 30], "hand": [350, 100, 30]})
    loaded = RigCut.loaded
    painting = staticmethod(RigCut.painting)
    picture = staticmethod(RigCut.picture)
    shown = RigCut.shown
    A, B = "images/a.png", "images/b.png"

    @staticmethod
    def mask(x0, y0, x1, y1, w=400, h=200, a=255):
        # a shape file: the picture's size, white where the piece is
        return bytearray(b"".join(bytes([255, 255, 255, a if x0 <= x < x1 and y0 <= y < y1 else 0])
                                  for y in range(h) for x in range(w)))

    def pieces(self, pieces, fills=None, files=None, pics=None, extra=None):
        cuts = {"pieces": pieces}
        if fills is not None:
            cuts["fills"] = fills
        cuts.update(extra or {})
        raw = {"rig/paint/arm.png": b"png", "rig/piece/torso.png": self.png_head(400, 200), "rig/art/a/arm.png": b"png"}
        raw.update(files or {})
        allpics = {"rig/paint/arm.png": (self.painting(65, 15, 80, 35), 100, 50),
                   "rig/piece/torso.png": (self.mask(220, 60, 300, 140), 400, 200),
                   "rig/art/a/arm.png": (bytearray(b"\x90\x10\x10\xff") * (90 * 60), 90, 60),
                   self.A: (bytearray(b"\x10\x20\x30\xff") * (400 * 200), 400, 200),
                   self.B: (bytearray(b"\x50\x60\x70\xff") * (400 * 200), 400, 200)}
        allpics.update(pics or {})
        return self.loaded(cuts, files=raw, pics=allpics)

    ARM = {"name": "arm", "bone": "arm", "art": {"images/a.png": {"file": "art/a/arm.png", "at": [250, 50]}}}
    TORSO = {"name": "torso", "shape": "piece/torso.png"}
    HAND = {"name": "hand", "bone": "hand"}

    @staticmethod
    def said(logged):
        return [l for l in logged if "made in" not in l]

    # ---- Task 2: the pieces form loads ---------------------------------------------------------------------------
    def test_pieces_in_order(self):
        k, rig, logged, reads, made = self.pieces([self.TORSO, self.HAND, self.ARM])
        self.assertEqual(self.said(logged), [])
        self.assertEqual([p["name"] for p in rig.cut_pieces], ["torso", "hand", "arm"])
        self.assertEqual(rig.cut_pieces[0], {"name": "torso", "bone": None, "shape": "rig/piece/torso.png", "art": {}})
        self.assertEqual(rig.cut_pieces[1], {"name": "hand", "bone": "hand", "shape": None, "art": {}})
        self.assertEqual(rig.cut_pieces[2], {"name": "arm", "bone": "arm", "shape": None,
                                             "art": {self.A: ("rig/art/a/arm.png", (250.0, 50.0))}})
        self.assertEqual(rig.cut_bones, ("arm", "hand"))               # skin order
        self.assertEqual(rig.cut_paths, {"arm": ("rig/paint/arm.png", None, None),
                                         "hand": ("rig/paint/hand.png", None, None)})
        self.assertTrue(rig.cut_every)
        self.assertIsNone(rig.cut_name)
        self.assertEqual(made, [])                                     # nothing cut at load

    def test_pieces_sharing_a_bone(self):
        k, rig, logged, reads, made = self.pieces([{"name": "arm", "bone": "arm"}, {"name": "sleeve", "bone": "arm",
                                                                                   "shape": "piece/torso.png"}])
        self.assertEqual(self.said(logged), [])
        self.assertEqual([p["name"] for p in rig.cut_pieces], ["arm", "sleeve"])
        self.assertEqual(rig.cut_bones, ("arm",))

    def test_old_forms_are_pieces_of_their_bones(self):
        for cuts in ({"bones": {"hand": {}}}, {"picture": "images/x.png", "bones": {"hand": {}}}):
            k, rig, logged, reads, made = RigCut.loaded(self, cuts)
            self.assertEqual(rig.cut_pieces, ({"name": "hand", "bone": "hand", "shape": None, "art": {}},))
            self.assertEqual(rig.cut_bones, ("hand",))
            self.assertEqual(rig.cut_every, "picture" not in cuts)
            # part 1's key, as it made it
            self.assertEqual(rig.cut_key(), (rig.cut_where, rig.cut_name, json.dumps(rig.cut_paths, sort_keys=True),
                                             tuple(rig.size), json.dumps(rig.cut_fills, sort_keys=True),
                                             tuple(sorted(rig.cut_skip))))

    def test_both_pieces_and_bones(self):
        k, rig, logged, reads, made = self.pieces([self.TORSO], extra={"bones": {"hand": {}}})
        said = self.said(logged)
        self.assertEqual(len(said), 1, said)
        self.assertIn('"bones" is left out', said[0])
        self.assertEqual([p["name"] for p in rig.cut_pieces], ["torso"])
        self.assertEqual(rig.cut_bones, ())

    def test_pieces_not_a_list(self):
        k, rig, logged, reads, made = self.pieces({"arm": {}})
        said = self.said(logged)
        self.assertEqual(len(said), 1, said)
        self.assertIn('"pieces"', said[0])
        self.assertEqual((rig.cut_pieces, rig.cut_bones), ((), ()))

    def test_piece_needs_a_bone_or_a_shape(self):
        k, rig, logged, reads, made = self.pieces([{"name": "loose"}, self.TORSO])
        said = self.said(logged)
        self.assertEqual(len(said), 1, said)
        self.assertIn("piece loose", said[0])
        self.assertIn('"bone" or a "shape"', said[0])
        self.assertEqual([p["name"] for p in rig.cut_pieces], ["torso"])

    def test_bad_name_or_twice(self):
        bad = [{"name": "Arm", "bone": "arm"}, {"name": "1x", "bone": "arm"}, {"name": "a-b", "bone": "arm"},
               {"name": 5, "bone": "arm"}, "arm", {"bone": "arm"}]
        k, rig, logged, reads, made = self.pieces(bad + [self.TORSO, dict(self.TORSO, shape=None, bone="arm")])
        said = self.said(logged)
        self.assertEqual(len(said), len(bad) + 1, said)
        self.assertTrue(all("left out" in l for l in said), said)
        self.assertIn("twice", said[-1])
        self.assertIn("piece torso", said[-1])
        self.assertEqual([p["name"] for p in rig.cut_pieces], ["torso"])
        self.assertEqual(rig.cut_pieces[0]["shape"], "rig/piece/torso.png")      # the first one kept

    def test_first_bone_or_missing_bone(self):
        k, rig, logged, reads, made = self.pieces([{"name": "body", "bone": "root"}, {"name": "leg", "bone": "leg"},
                                                   self.HAND])
        said = self.said(logged)
        self.assertEqual(len(said), 2, said)
        self.assertIn("first bone", said[0])
        self.assertIn("no bone leg", said[1])
        self.assertEqual([p["name"] for p in rig.cut_pieces], ["hand"])

    def test_missing_art_or_shape_file(self):
        k, rig, logged, reads, made = self.pieces(
            [{"name": "torso", "shape": "piece/none.png"},
             {"name": "arm", "bone": "arm", "art": {self.A: {"file": "art/a/none.png", "at": [1, 2]}}},
             {"name": "sleeve", "bone": "arm", "art": {self.A: {"file": "art/a/arm.png"}}},
             {"name": "glove", "bone": "arm", "art": [1]},
             {"name": "leg", "bone": "hand", "shape": 3},
             self.HAND])
        said = self.said(logged)
        self.assertEqual(len(said), 5, said)
        for l, piece, why in zip(said, ["torso", "arm", "sleeve", "glove", "leg"],
                                 ["rig/piece/none.png is not there", "rig/art/a/none.png is not there",
                                  '"file" and "at" go together', '"art" is not', '"shape" is not a file']):
            self.assertIn("piece " + piece, l)
            self.assertIn(why, l)
            self.assertIn("left out", l)
        self.assertEqual([p["name"] for p in rig.cut_pieces], ["hand"])
        self.assertEqual(rig.cut_bones, ("hand",))

    def test_missing_painting_of_a_bound_piece(self):
        k, rig, logged, reads, made = self.pieces([self.ARM, self.TORSO], files={"rig/paint/arm.png": None})
        said = self.said(logged)
        self.assertEqual(len(said), 1, said)
        self.assertIn("piece arm", said[0])
        self.assertIn("rig/paint/arm.png", said[0])
        self.assertEqual([p["name"] for p in rig.cut_pieces], ["torso"])

    @staticmethod
    def png_head(w, h):
        # a PNG file's start: its signature and IHDR (all the kit reads of a shape at load)
        import struct
        return b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR" + struct.pack(">II", w, h) + b"\x08\x06\x00\x00\x00"

    def test_shape_of_another_size_dropped_at_load(self):
        # the final review (I6): at load a shape's size is read from its file's header, never its pixels (nothing
        # decoded at game start); one with nothing in it is left out when a picture is first cut
        k, rig, logged, reads, made = self.pieces([self.TORSO, self.HAND], files={"rig/piece/torso.png": self.png_head(100, 100)},
                                                  pics={"rig/piece/torso.png": (self.mask(0, 0, 50, 50, 100, 100), 100, 100)})
        said = self.said(logged)
        self.assertEqual(len(said), 1, said)
        self.assertIn("piece torso", said[0])
        self.assertIn("100 x 100, not 400 x 200", said[0])
        self.assertEqual([p["name"] for p in rig.cut_pieces], ["hand"])
        self.assertNotIn("rig/piece/torso.png", reads)
        k, rig, logged, reads, made = self.pieces([self.TORSO, self.HAND], pics={"rig/piece/torso.png": (self.mask(0, 0, 0, 0), 400, 200)})
        self.assertEqual(self.said(logged), [])
        self.assertNotIn("rig/piece/torso.png", reads)
        cut = rig.cut_pictures(self.A)
        said = self.said(logged)
        self.assertEqual(len(said), 1, said)
        self.assertIn("piece torso", said[0])
        self.assertIn("nothing in it", said[0])
        self.assertEqual([p[0] for p in cut["parts"]], ["hand"])

    def test_a_painting_with_nothing_over_half(self):
        # a bound piece shaped by its painting alone is dropped, as part 1 drops such a bone; one with a shape or art
        # keeps it (its painting only gives the weights' reach)
        empty = (bytearray(b"".join(bytes([255, 255, 255, 100]) for _ in range(100 * 50))), 100, 50)
        k, rig, logged, reads, made = self.pieces([{"name": "arm", "bone": "arm"}, dict(self.ARM, name="sleeve"),
                                                   self.HAND], pics={"rig/paint/arm.png": empty})
        said = self.said(logged)
        self.assertEqual(len(said), 1, said)
        self.assertIn("piece arm", said[0])
        self.assertIn("nothing painted over half", said[0])
        self.assertEqual([p["name"] for p in rig.cut_pieces], ["sleeve", "hand"])
        self.assertEqual(rig.cut_bones, ("arm", "hand"))

    def test_fills_keyed_by_piece(self):
        fills = {self.A: {"torso": {"fill": "fill/a/torso.png", "at": [200, 40]},
                          "nope": {"fill": "fill/a/torso.png", "at": [200, 40]}}}
        k, rig, logged, reads, made = self.pieces([self.TORSO, self.HAND], fills=fills,
                                                  files={"rig/fill/a/torso.png": b"png"},
                                                  extra={"skip": [self.B]})
        self.assertEqual(self.said(logged), [])
        self.assertEqual(rig.cut_fills, {self.A: {"torso": ("rig/fill/a/torso.png", (200.0, 40.0))}})
        self.assertEqual(rig.cut_skip, frozenset([self.B]))

    def test_cut_key_has_the_pieces(self):
        k, one, logged, reads, made = self.pieces([self.ARM, self.TORSO])
        k, two, logged, reads, made = self.pieces([self.TORSO, self.ARM])
        moved = dict(self.ARM, art={self.A: {"file": "art/a/arm.png", "at": [251, 50]}})
        k, three, logged, reads, made = self.pieces([moved, self.TORSO])
        keys = [one.cut_key(), two.cut_key(), three.cut_key()]
        self.assertEqual(len(set(keys)), 3)
        self.assertIn(json.dumps(one.cut_pieces, sort_keys=True), one.cut_key())

    # ---- Task 3: pieces cut: shapes, art, the hole, and how each part bends ---------------------------------------
    GRAD = staticmethod(lambda x, y: (x % 256, y, (x * y) % 256, 255))
    MAGENTA = (bytearray(b"\xff\x00\xff\xff") * (200 * 160), 200, 160)

    def cut_rig(self, pieces, art=None, fills=True, files=None, pics=None):
        # pictures A and B (a gradient each), a magenta fill for every piece on both covering (150, 20)-(350, 180)
        grad = (self.picture(400, 200, self.GRAD), 400, 200)
        allpics = {self.A: grad, self.B: grad}
        if art is not None:
            allpics["rig/art/a/arm.png"] = art
        allpics.update(pics or {})
        raw = {"rig/fill/magenta.png": b"png"}
        raw.update(files or {})
        allpics["rig/fill/magenta.png"] = self.MAGENTA
        fill = {"fill": "fill/magenta.png", "at": [150, 20]}
        given = dict((p, dict((piece["name"], fill) for piece in pieces)) for p in (self.A, self.B)) if fills else None
        return self.pieces(pieces, fills=given, files=raw, pics=allpics)

    @staticmethod
    def surfaces(made):
        # what a cut made, in order: its base (the picture's size), then each part (its box)
        return [(bytes(m[0]), m[1]) for m in made]

    @staticmethod
    def at(data, w, x, y):
        i = (y * w + x) * 4
        return tuple(data[i:i + 4])

    def red_art(self, w=90, h=60):
        return (bytearray(b"\x90\x10\x10\xff") * (w * h), w, h)

    def test_art_piece_draws_its_art(self):
        k, rig, logged, reads, made = self.cut_rig([self.ARM], art=self.red_art())
        cut = rig.cut_pictures(self.A)
        self.assertEqual(self.said(logged), [])
        self.assertEqual([(n, how) for n, d, how in cut["parts"]], [("arm", "spread")])
        (base, size), (part, psize) = self.surfaces(made)
        self.assertEqual(psize, (90, 60))                              # the art's box, placed at "at"
        self.assertEqual(part, bytes(b"\x90\x10\x10\xff" * (90 * 60)))
        self.assertEqual(cut["parts"][0][1].parts[0], (250, 50))

    def test_art_alpha_is_the_hole_on_its_picture_only(self):
        # the arm's art (250, 50)-(340, 110) reaches past its bone's painting (about (260, 60)-(320, 140)): on A
        # its hole is the art's coverage; on B (no art there) the bone's painting, so (255, 55) is untouched there
        k, rig, logged, reads, made = self.cut_rig([self.ARM], art=self.red_art())
        rig.cut_pictures(self.A)
        base_a = self.surfaces(made)[0][0]
        del made[:]
        rig.cut_pictures(self.B)
        base_b = self.surfaces(made)[0][0]
        self.assertEqual(self.at(base_a, 400, 255, 55), (255, 0, 255, 255))     # filled
        self.assertEqual(self.at(base_b, 400, 255, 55), self.GRAD(255, 55))      # left as the picture
        self.assertEqual(self.at(base_b, 400, 290, 100), (255, 0, 255, 255))     # the painting's cut, filled
        self.assertEqual(self.at(base_a, 400, 290, 130), self.GRAD(290, 130))    # below the art: not cut on A ...
        self.assertEqual(self.at(base_b, 400, 290, 130), (255, 0, 255, 255))     # ... (the painting reaches 140)
        self.assertEqual([(n, how) for n, d, how in rig.cut_pictures(self.B)["parts"]], [("arm", "whole")])

    def test_shape_piece_cuts_the_game_pixels(self):
        k, rig, logged, reads, made = self.cut_rig([self.TORSO])
        cut = rig.cut_pictures(self.A)
        self.assertEqual([(n, how) for n, d, how in cut["parts"]], [("torso", "base")])
        (base, size), (part, psize) = self.surfaces(made)
        self.assertEqual(psize, (80, 80))                              # the mask's box (220, 60)-(300, 140)
        self.assertEqual(self.at(part, 80, 0, 0), self.GRAD(220, 60))
        self.assertEqual(self.at(part, 80, 79, 79), self.GRAD(299, 139))
        self.assertEqual(self.at(base, 400, 250, 100), (255, 0, 255, 255))
        self.assertEqual(self.at(base, 400, 219, 100), self.GRAD(219, 100))
        self.assertEqual(cut["leave_out"], ())                         # no bound piece: the base bends with all bones

    def test_a_soft_shape_cuts_by_its_alpha(self):
        k, rig, logged, reads, made = self.cut_rig([self.TORSO], pics={"rig/piece/torso.png": (
            self.mask(220, 60, 300, 140, a=128), 400, 200)})
        rig.cut_pictures(self.A)
        part = self.surfaces(made)[1][0]
        self.assertEqual(self.at(part, 80, 10, 10), self.GRAD(230, 70)[:3] + (128,))

    def test_torso_piece_cut_from_the_picture_not_the_base(self):
        # the arm's art reaches under the torso; the torso piece above it is cut from the picture as it was, so at
        # rest the picture shows as the game's there, though the arm's hole under it was filled
        k, rig, logged, reads, made = self.cut_rig([self.ARM, self.TORSO], art=self.red_art())
        cut = rig.cut_pictures(self.A)
        self.assertEqual([n for n, d, how in cut["parts"]], ["arm", "torso"])
        (base, size), (arm, asize), (torso, tsize) = self.surfaces(made)
        self.assertEqual(self.at(base, 400, 260, 70), (255, 0, 255, 255))         # under both: filled
        self.assertEqual(self.at(torso, 80, 40, 10), self.GRAD(260, 70))           # the torso: the picture's own
        self.assertEqual(self.at(base, 400, 230, 120), (255, 0, 255, 255))        # the torso's own hole

    def test_parts_in_piece_order(self):
        k, rig, logged, reads, made = self.cut_rig([self.TORSO, self.HAND, self.ARM], art=self.red_art())
        self.assertEqual([n for n, d, how in rig.cut_pictures(self.A)["parts"]], ["torso", "hand", "arm"])
        self.assertEqual([n for n, d, how in rig.cut_pictures(self.B)["parts"]], ["torso", "hand", "arm"])
        group = self.shown(k, rig, picture=self.A)
        base, torso, hand, arm = group.children
        self.assertEqual([l.cut_role for l in group.children], ["base", "torso", "hand", "arm"])
        self.assertEqual(base.leave_out, ("arm", "hand"))
        self.assertEqual(torso.leave_out, ("arm", "hand"))             # bone-less: bends as the base
        self.assertEqual((hand.leave_out, arm.leave_out), ((), ()))

    def test_how_each_part_bends(self):
        sleeve = {"name": "sleeve", "bone": "arm", "shape": "piece/torso.png"}
        k, rig, logged, reads, made = self.cut_rig([self.ARM, self.TORSO, self.HAND, sleeve], art=self.red_art())
        self.assertEqual([(n, how) for n, d, how in rig.cut_pictures(self.A)["parts"]],
                         [("arm", "spread"), ("torso", "base"), ("hand", "whole"), ("sleeve", "spread")])
        self.assertEqual([(n, how) for n, d, how in rig.cut_pictures(self.B)["parts"]],
                         [("arm", "whole"), ("torso", "base"), ("hand", "whole"), ("sleeve", "spread")])

    def test_art_out_of_the_picture_leaves_that_piece_out_there(self):
        k, rig, logged, reads, made = self.cut_rig([self.ARM, self.TORSO], art=self.red_art(200, 60))
        cut = rig.cut_pictures(self.A)
        said = self.said(logged)
        self.assertEqual(len(said), 1, said)
        self.assertIn("piece arm", said[0])
        self.assertIn("past the picture", said[0])
        self.assertEqual([n for n, d, how in cut["parts"]], ["torso"])
        self.assertEqual([n for n, d, how in rig.cut_pictures(self.B)["parts"]], ["arm", "torso"])

    # part 1's cut of the same inputs, its base and part bytes (made by kit 0d8f474's own code)
    PART1_DIGESTS = {"every": "81a65aa6dd0451605ac75f9cb723bef54d629344f29f12240a87e2faf21eb57f",
                     "picture": "81a65aa6dd0451605ac75f9cb723bef54d629344f29f12240a87e2faf21eb57f"}

    def part1_inputs(self, cuts):
        grad = (self.picture(400, 200, self.GRAD), 400, 200)
        return RigCut.loaded(self, cuts, pics={self.A: grad, "images/x.png": grad,
                                               "rig/paint/hand.png": (self.painting(), 100, 50)})

    def test_old_form_parts_byte_identical(self):
        import hashlib
        for form, cuts in (("every", {"bones": {"hand": {}}}), ("picture", {"picture": "images/x.png", "bones": {"hand": {}}})):
            k, rig, logged, reads, made = self.part1_inputs(cuts)
            if form == "every":
                rig.cut_pictures(self.A)
            else:
                rig.cut_pictures()
            digest = hashlib.sha256(b"".join(bytes(m[0]) + repr(m[1:]).encode() for m in made)).hexdigest()
            self.assertEqual(digest, self.PART1_DIGESTS[form], form)

    def test_new_art_same_name_makes_its_own_cut(self):
        # Review Focus 5: the live link loads the rig again after Use a picture wrote new art under the same file name;
        # the new art is drawn, not the old rig's cut taken as its twin
        k, rig, logged, reads, made = self.cut_rig([self.ARM], art=self.red_art(), files={"rig/art/a/arm.png": b"png1"})
        first = rig.cut_pictures(self.A)
        k["renpy"]._files["rig/art/a/arm.png"] = b"png2!"
        blue = (bytearray(b"\x10\x10\x90\xff") * (90 * 60), 90, 60)
        old = k["_scmk_rig_read_rgba"]
        k["_scmk_rig_read_rgba"] = lambda path: blue if path == "rig/art/a/arm.png" else old(path)
        again = k["scmk"].motion.rig("rig/skeleton.json", "rig/skin.json")
        cut = again.cut_pictures(self.A)
        self.assertIsNot(cut, first)
        self.assertEqual(self.surfaces(made)[-1][0], bytes(b"\x10\x10\x90\xff" * (90 * 60)))
        self.assertNotEqual(rig.cut_key(), again.cut_key())


class RigSpread(unittest.TestCase):
    # kit 1.4.5 part 2: a bound piece's art past its bone's painting bends with that bone, its weights read at the
    # nearest painted point (work/SCModKit/1.4.5/DESIGN_part2.md, Weights)
    @classmethod
    def setUpClass(cls):
        cls.k = load_kit()

    def f(self, name):
        return self.k[name]

    SKELETON, SKIN = RigPieces.SKELETON, RigPieces.SKIN
    loaded, pieces, png_head = RigCut.loaded, RigPieces.pieces, staticmethod(RigPieces.png_head)
    mask, painting, picture = staticmethod(RigPieces.mask), staticmethod(RigPieces.painting), staticmethod(RigPieces.picture)
    shown, ARM, TORSO, A, B = RigCut.shown, RigPieces.ARM, RigPieces.TORSO, RigPieces.A, RigPieces.B
    said = staticmethod(RigPieces.said)

    @staticmethod
    def cells(rows):
        return bytearray(v for row in rows for v in row)

    def test_spread_point_inside_is_itself(self):
        paint = self.cells([[0] * 6, [0, 0, 200, 0, 0, 0], [0] * 6, [0] * 6, [0] * 6])
        sp = self.f("_scmk_rig_spread_point")
        self.assertEqual(sp(paint, 6, 5, 9.3, 5.0), (9.3, 5.0))
        self.assertEqual(sp(paint, 6, 5, 8.0, 7.99), (8.0, 7.99))

    def test_spread_point_nearest_cell_and_ties(self):
        sp = self.f("_scmk_rig_spread_point")
        one = self.cells([[0] * 6, [0, 200, 0, 127, 0, 0], [0] * 6, [0, 0, 0, 200, 0, 0], [0] * 6])
        self.assertEqual(sp(one, 6, 5, 9, 9), (5.5, 5.5))            # cell (2, 2): (1, 1) and (3, 3) tie: lowest j'
        self.assertEqual(sp(one, 6, 5, 13, 5), (5.5, 5.5))           # (3, 1) at 127 isn't painted: a tie again
        self.assertEqual(sp(one, 6, 5, 13.5, 13.25), (13.5, 13.25))  # (3, 3) itself
        self.assertEqual(sp(one, 6, 5, 22, 2), (13.5, 13.5))         # (5, 0): (1, 1) at 17, (3, 3) at 13
        two = self.cells([[0] * 6, [0] * 6, [128, 0, 0, 0, 255, 0], [0] * 6, [0] * 6])
        self.assertEqual(sp(two, 6, 5, 9, 9), (1.5, 9.5))            # (2, 2): (0, 2) and (4, 2) tie: lowest i'
        self.assertEqual(sp(two, 6, 5, 22, 18), (17.5, 9.5))         # (5, 4): (4, 2) at 5 beats (0, 2) at 29
        self.assertEqual(sp(two, 6, 5, -3, 100), (1.5, 9.5))         # clamped to (0, 4)
        cross = self.cells([[0] * 6, [0, 0, 0, 200, 0, 0], [0] * 6, [0, 200, 0, 0, 0, 0], [0] * 6])
        self.assertEqual(sp(cross, 6, 5, 9, 9), (13.5, 5.5))         # (2, 2): (3, 1) and (1, 3) tie: lowest row

    def test_spread_from_runs_is_the_same(self):
        # the kit's fast way (rows of painted runs) gives the rule's own answer, ties and all
        import random
        rnd = random.Random(7)
        sp, runs, near = self.f("_scmk_rig_spread_point"), self.f("_scmk_rig_spread_runs"), self.f("_scmk_rig_spread_near")
        for n in range(40):
            pw, ph = rnd.randint(1, 30), rnd.randint(1, 30)
            fill = rnd.choice([0.02, 0.1, 0.4])
            paint = bytearray(rnd.choice([127, 128, 255]) if rnd.random() < fill else rnd.randint(0, 127)
                              for _ in range(pw * ph))
            r = runs(paint, pw, ph)
            for _ in range(30):
                x, y = rnd.uniform(-10, 4 * pw + 10), rnd.uniform(-10, 4 * ph + 10)
                self.assertEqual(near(r, pw, ph, x, y), sp(paint, pw, ph, x, y), (n, x, y))

    def test_spread_point_no_painting(self):
        self.assertEqual(self.f("_scmk_rig_spread_point")(bytearray(30), 6, 5, 7.5, 3.0), (7.5, 3.0))

    def test_spread_shader_reads_weights_at_wpos(self):
        shader, name = self.f("_scmk_rig_skin_shader"), self.f("_scmk_rig_shader_name")
        var, code = shader(3, (0, 1, 0), (2,), spread=True)
        self.assertIn("attribute vec2 a_wpos;\n", var)
        self.assertIn("vec2 q = a_wpos;", code)
        self.assertIn("d = q - u_c0.xy;", code)
        self.assertIn("d = q - u_d0.xy;", code)
        self.assertNotIn("d = p - ", code)
        self.assertIn("acc += w * (mat2(u_m0.xy, u_m0.zw) * p + u_t0);", code)
        self.assertIn("smoothstep(0.0, u_pin.x, p.x)", code)
        self.assertIn("w = a_m0.x * 20.0;", code)                       # a mapped bone: its value given there
        self.assertEqual(shader(3, (0, 1, 0), (2,)), shader(3, (0, 1, 0), (2,), spread=False))
        self.assertNotIn("a_wpos", shader(3, (0, 1, 0), (2,))[0])
        self.assertEqual(name((0, 1, 0), (2,), spread=True), name((0, 1, 0), (2,)) + "_w")
        self.assertEqual(name(3, spread=True), "scmk.rig.skin3_w")

    def arm_rig(self, quality="high"):
        red = (bytearray(b"\x90\x10\x10\xff") * (90 * 60), 90, 60)
        k, rig, logged, reads, made = self.pieces([self.ARM, self.TORSO], pics={"rig/art/a/arm.png": red})
        k["persistent"].scmk_g_quality = quality
        return k, rig, logged

    @staticmethod
    def shader_at(layer, p, q):
        # the skin shader's sums in Python, from the layer's own uniforms: weights at q, the point p moved
        import math
        u, ax, ay, tot, j = layer.u, 0.0, 0.0, 0.0, 0
        for i, (bone, cx, cy, r) in enumerate(layer._skin):
            c = u["u_c{}".format(i)]
            w = math.exp(-((q[0] - c[0]) ** 2 + (q[1] - c[1]) ** 2) / (c[2] * c[2])) * c[3]
            for _ in layer.rig.dabs.get(bone, ()):
                d = u["u_d{}".format(j)]
                w += math.exp(-((q[0] - d[0]) ** 2 + (q[1] - d[1]) ** 2) / (d[2] * d[2])) * d[3]
                j += 1
            if i == 0:
                w = max(w, u["u_floor"])
            m, t = u["u_m{}".format(i)], u["u_t{}".format(i)]
            ax += w * (m[0] * p[0] + m[2] * p[1] + t[0])
            ay += w * (m[1] * p[0] + m[3] * p[1] + t[1])
            tot += w
        return ax / tot, ay / tot

    def test_overlap_moves_with_the_arm(self):
        k, rig, logged = self.arm_rig()
        group = self.shown(k, rig, picture=self.A, t=40 / 90.0)       # the arm turned 40 degrees
        base, arm, torso = group.children
        self.assertEqual((arm.cut_role, arm.spread, torso.spread), ("arm", "arm", None))
        arm.render(400, 200, 0, 0)
        mesh = arm._mesh
        names = [n for n, size in mesh.layout.attributes]
        self.assertEqual(names, ["a_tex_coord", "a_wpos"])
        self.assertEqual(arm.shaders[-1], "scmk.rig.skin3_w")
        pose = rig.pose(40 / 90.0)
        stride, moved = 4, 0
        for v in range(mesh.points):
            p = (mesh.geometry[2 * v], mesh.geometry[2 * v + 1])
            q = (mesh.attributes[stride * v + 2], mesh.attributes[stride * v + 3])
            self.assertEqual(q, self.f("_scmk_rig_spread_point")(*(rig.spread_paint("arm")[:3] + p))
                             if 245 <= p[0] <= 345 and 45 <= p[1] <= 115 else q)
            if q == p:
                continue
            moved += 1
            got = self.shader_at(arm, p, q)
            self.assertAlmostEqual(got[0], rig.at(pose, p[0], p[1], spread="arm")[0], delta=0.01)
            self.assertAlmostEqual(got[1], rig.at(pose, p[0], p[1], spread="arm")[1], delta=0.01)
            # it moves as the painted point q does: q's own bending carries p along
            qp = self.shader_at(arm, q, q)
            self.assertPoint(qp, rig.at(pose, q[0], q[1]))
            # and not as the torso would carry it (its own weights, the arm's pull weak there)
            if p[0] < 256:
                self.assertGreater(abs(got[1] - rig.at(pose, p[0], p[1])[1]), 1.0, p)
        self.assertGreater(moved, 10)

    assertPoint = Rig.assertPoint

    def test_spread_shaders_registered_at_load(self):
        for quality in ("light", "medium", "high", "ultra", "extreme"):
            k, rig, logged = self.arm_rig(quality)
            registered = set(n for n, kw in self.registered)
            self.assertTrue(any(n.endswith("_w") for n in registered), registered)
            for layer in self.shown(k, rig, picture=self.A, t=0.2).children:
                layer.render(400, 200, 0, 0)
                self.assertIn(layer.shaders[-1], registered, (quality, layer.cut_role))
                if layer.cut_role == "arm" and quality not in ("light",):
                    self.assertTrue(layer.shaders[-1].endswith("_w"), quality)
            self.assertEqual(self.said(logged), [])

    def test_spread_on_a_mesh(self):
        # a rig drawn by its mesh (the arm's painting given at the mesh's points): a spread point's value is the
        # mesh's value read there, at every tier
        mesh = json.dumps(Rig.mesh(bones=("arm",))).encode("utf-8")
        red = (bytearray(b"\x90\x10\x10\xff") * (90 * 60), 90, 60)
        skin = dict(self.SKIN, mesh="mesh.json", cuts={"pieces": [self.ARM]})
        k, motion = Rig.kit(self, skin=skin, raw={"rig/mesh.json": mesh, "rig/paint/arm.png": b"png",
                                                  "rig/art/a/arm.png": b"png"})
        pics = {"rig/paint/arm.png": (self.painting(65, 15, 80, 35), 100, 50), "rig/art/a/arm.png": red,
                self.A: (bytearray(b"\x10\x20\x30\xff") * (400 * 200), 400, 200)}
        k["_scmk_rig_read_rgba"] = lambda path: pics[path]
        k["renpy"].display.pgrender = types.SimpleNamespace(
            surface=lambda size, alpha: types.SimpleNamespace(from_data=lambda data: None))
        rig = motion.rig("rig/skeleton.json", "rig/skin.json")
        registered = {n for n, _ in self.registered}
        for q in ("light", "medium", "high", "ultra", "extreme"):
            k["persistent"].scmk_g_quality = q
            arm = self.shown(k, rig, picture=self.A).children[1]
            m = arm.render(400, 200, 0, 0).mesh
            self.assertIn(arm.shaders[-1], registered, q)
            self.assertTrue(arm.shaders[-1].endswith("_m1_w"), (q, arm.shaders[-1]))
            self.assertEqual(m.layout.attributes, [("a_tex_coord", 2), ("a_m0", 4), ("a_wpos", 2)])
            spread = 0
            for v in range(m.points):
                p = (m.geometry[2 * v], m.geometry[2 * v + 1])
                at = m.attributes[8 * v:8 * v + 8]
                wq = (at[6], at[7])
                if wq != p:
                    spread += 1
                    self.assertAlmostEqual(at[2], rig.mesh_value(q, "arm", wq[0], wq[1]) / 20.0, places=6)
            self.assertGreater(spread, 0, q)

    def test_spread_kept_across_picture_swaps(self):
        # the final review (I5): a spread part whose picture swaps back and forth (outfit stages) works its spread
        # points out once for each box, not again on every swap during play
        k, rig, logged = self.arm_rig()
        calls = []
        spread_points = k["_scmk_rig_spread_points"]
        k["_scmk_rig_spread_points"] = lambda *a: calls.append(a[-1]) or spread_points(*a)
        cut = rig.cut_pictures(self.A)
        part = cut["parts"][0][1]
        other = k["_scmk_rig_part"](bytearray(400 * 200 * 4), 400, (250, 50, 300, 90), "other")
        layer = rig.skinned(part, rig.pose(0.2), spread="arm")
        for picture in (part, other, part, other, part):
            layer.set_picture(picture)
            layer.render(400, 200, 0, 0)
        self.assertEqual(len(calls), 2)

    def test_no_spread_without_art_or_shape(self):
        k, rig, logged, reads, made = self.pieces([{"name": "arm", "bone": "arm"}])
        registered = set(n for n, kw in self.registered)
        self.assertFalse(any(n.endswith("_w") for n in registered), registered)
        layer = self.shown(k, rig, picture=self.A).children[1]
        self.assertIsNone(layer.spread)

    def test_spread_mesh_in_time(self):
        # a 1920 x 1080 rig at Extreme (129 x 73 points), an arm's art 400 x 300 past its painting's edge
        import time
        w, h = 1920, 1080
        skin = {"size": [w, h], "root_floor": 0.001, "skin": {"root": [960, 540, 150], "arm": [1400, 500, 150],
                                                               "hand": [1600, 500, 100]},
                "cuts": {"pieces": [{"name": "arm", "bone": "arm", "art": {self.A: {"file": "art/a/arm.png",
                                                                                     "at": [1250, 350]}}}]}}
        k, motion = Rig.kit(self, skin=skin, raw={"rig/paint/arm.png": b"png", "rig/art/a/arm.png": b"png"})
        pw, ph = 480, 270
        paint = bytearray(b"".join(bytes([255, 255, 255, 255 if 340 <= x < 420 and 100 <= y < 160 else 0])
                                   for y in range(ph) for x in range(pw)))
        pics = {"rig/paint/arm.png": (paint, pw, ph), "rig/art/a/arm.png": (bytearray(b"\x90\x10\x10\xff") * (400 * 300), 400, 300),
                self.A: (bytearray(b"\x10\x20\x30\xff") * (w * h), w, h)}
        k["_scmk_rig_read_rgba"] = lambda path: pics[path]
        k["renpy"].display.pgrender = types.SimpleNamespace(
            surface=lambda size, alpha: types.SimpleNamespace(from_data=lambda data: None))
        k["persistent"].scmk_g_quality = "extreme"
        rig = motion.rig("rig/skeleton.json", "rig/skin.json")
        layer = self.shown(k, rig, picture=self.A).children[1]
        self.assertEqual(layer.spread, "arm")
        best = 99.0
        for _ in range(3):
            layer._mesh_key = None
            t = time.perf_counter()
            layer.render(w, h, 0, 0)
            best = min(best, time.perf_counter() - t)
        self.assertLess(best, 0.05, "the spread mesh took {:.3f} s".format(best))


class RigSceneStack(unittest.TestCase):
    # kit 1.4.5: a scene whose rig cuts every picture: the lowest caught picture draws the scene's stack (every caught
    # picture's base in the game's order, then every part), the others nothing (work/SCModKit/1.4.5/DESIGN.md)
    SKELETON, SKIN = Rig.SKELETON, dict(Rig.SKIN, cuts={"bones": {"hand": {}}})
    kit, apply, assertPoint = Rig.kit, Rig.apply, Rig.assertPoint
    scene_kit, load_scene, ready = RigScene.scene_kit, RigScene.load_scene, RigScene.ready
    next_frame, log = staticmethod(RigScene.next_frame), staticmethod(RigScene.log)
    PICTURES = ()
    BODY, LEGS1, LEGS2 = "images/scenes/x/body.png", "images/scenes/x/legs_1.png", "images/scenes/x/legs_2.png"
    SCENE = {
        "format": 1, "skeleton": "skeleton.json", "skin": "skin.json", "anim": "move", "files": "images/scenes/x/",
        "when": {"store": "current_scene.mode", "is": "in"},
        "layers": [
            {"for": {"file": "body.png"}, "draw": {"skin": "self"}},
            {"for": {"file_prefix": "legs_"}, "draw": {"skin": "self"}, "place": {"zoom": 1.02, "align": [0.5, 1.0]}},
            {"for": {"file_prefix": "eyes_"}, "draw": {"ride": "hand"}},
        ],
    }

    def stack(self, scene=None, skin=None, pics=None, extra=None):
        opaque = (bytearray(b"\x10\x20\x30\xff") * (400 * 200), 400, 200)
        allpics = {self.BODY: opaque, self.LEGS1: opaque, self.LEGS2: opaque}
        allpics.update(pics or {})
        self.reads = []

        def read(path):
            self.reads.append(path)
            if path.endswith("hand.png"):
                return RigCut.painting(), 100, 50
            return allpics[path]
        # the pictures read as the rig loads (the paintings, checked at load since the final review)
        k, motion, m = self.scene_kit(scene or self.SCENE, extra=dict({"rig/paint/hand.png": b"png"}, **(extra or {})),
                                      skin=skin or self.SKIN)
        k["_scmk_rig_read_rgba"] = read
        k["renpy"].display.pgrender = types.SimpleNamespace(
            surface=lambda size, alpha: types.SimpleNamespace(from_data=lambda data: None))
        s = motion.rig_scene("rig/scene.json", mod=m, apply=False)
        k["AlphaMask"] = lambda child, mask, **kw: types.SimpleNamespace(kind="mask", child=child, mask=mask)
        k["renpy"].display.interface = types.SimpleNamespace(frame_time=1.0)
        k["store"].current_scene = types.SimpleNamespace(mode="in")
        k["persistent"].scmk_g_quality = "high"
        k["renpy"].display.interface.instantiated_transition = {}
        k["renpy"].display.interface.get_ongoing_transition = lambda layer=None: None
        k["renpy"].display.interface.transition_time = {}
        del self.reads[:]
        k["renpy"].list_files = lambda: sorted(allpics) + ["images/scenes/x/eyes_1.png", "images/other.png"]
        k["_SCMK_RIG_CUTS"].clear()
        k["_SCMK_RIG_CUT_PLANS"].clear()
        return k, m, s

    def wraps(self, s, legs=None):
        return (s.wrap(0, self.BODY, "body.png"), s.wrap(1, legs or self.LEGS1, (legs or self.LEGS1).rsplit("/", 1)[1]),
                s.wrap(2, "images/scenes/x/eyes_1.png", "eyes_1.png"))

    @staticmethod
    def draw(w):
        w.render(400, 200, 0, 0)                                 # Ren'Py draws it: the scene notes it (its order)
        return w.fn(0, 0)[0]

    def frame(self, k, ws):
        self.next_frame(k)
        return [self.draw(w) for w in ws]

    # ---- part 2: the stack in drawing order, the scene's draws placed among the pieces -----------------------------
    PIECES_SKIN = dict(Rig.SKIN, cuts={"pieces": [{"name": "hand", "bone": "hand"},
                                                  {"name": "torso", "shape": "piece/torso.png"}]})

    def pieces_stack(self, after=None, skin=None):
        scene = json.loads(json.dumps(self.SCENE))
        if after is not None:
            scene["layers"][2]["after"] = after
        return self.stack(scene=scene, skin=skin or self.PIECES_SKIN, extra={"rig/piece/torso.png": b"png"},
                          pics={"rig/piece/torso.png": (RigPieces.mask(220, 60, 300, 140), 400, 200)})

    def said(self, k):
        # the mod's log lines, its header left out
        return [l for l in self.log(k).splitlines() if l.strip() and not l.startswith("====") and "registered," not in l]

    @staticmethod
    def roles(kids):
        # each drawn thing as (its piece or "base", its picture), placed ones by their child; a ride: "ride"
        out = []
        for c in kids:
            c = getattr(c, "child", None) if getattr(c, "cut_role", None) is None and \
                getattr(getattr(c, "child", None), "cut_role", None) is not None else c
            out.append((c.cut_role, c.cut_picture) if getattr(c, "cut_role", None) is not None else "ride")
        return out

    def test_parts_by_piece_then_picture(self):
        k, m, s = self.pieces_stack()
        self.assertEqual(self.said(k), [])
        ws = self.wraps(s)
        self.frame(k, ws)
        body, legs, eyes = self.frame(k, ws)
        self.assertEqual(self.roles(body.children), [
            ("base", self.BODY), ("base", self.LEGS1), "ride",
            ("hand", self.BODY), ("hand", self.LEGS1), ("torso", self.BODY), ("torso", self.LEGS1)])

    def test_scene_draw_after_a_piece(self):
        k, m, s = self.pieces_stack(after="hand")
        self.assertEqual(self.said(k), [])
        self.assertEqual(s.layers[2]["after"], "hand")
        ws = self.wraps(s)
        self.frame(k, ws)
        body, legs, eyes = self.frame(k, ws)
        self.assertEqual(self.roles(body.children), [
            ("base", self.BODY), ("base", self.LEGS1),
            ("hand", self.BODY), ("hand", self.LEGS1), "ride", ("torso", self.BODY), ("torso", self.LEGS1)])

    def test_after_an_unknown_piece(self):
        for after, why in (("leg", "no piece leg"), (3, '"after" is')):
            k, m, s = self.pieces_stack(after=after)
            log = self.said(k)
            self.assertEqual(len(log), 1, log)
            self.assertIn(why, log[0])
            self.assertIn("layer 2", log[0])
            self.assertNotIn("after", s.layers[2])
            ws = self.wraps(s)
            self.frame(k, ws)
            body, legs, eyes = self.frame(k, ws)
            self.assertEqual(self.roles(body.children)[2], "ride")    # among the bases

    def test_after_without_cuts_is_ignored_quietly(self):
        k, m, s = self.pieces_stack(after="hand", skin=Rig.SKIN)
        self.assertEqual(self.said(k), [])
        self.assertNotIn("after", s.layers[2])
        self.assertFalse(s.stacked())

    def test_old_form_keeps_its_order(self):
        # part 1's form, two cut bones: every part of each picture in turn, as part 1 drew them
        skin = dict(Rig.SKIN, skin=dict(Rig.SKIN["skin"], arm=[300, 100, 30]), cuts={"bones": {"hand": {}, "arm": {}}})
        k, m, s = self.stack(skin=skin, extra={"rig/paint/arm.png": b"png"},
                             pics={"rig/paint/arm.png": (RigCut.painting(65, 15, 80, 35), 100, 50)})
        ws = self.wraps(s)
        self.frame(k, ws)
        body, legs, eyes = self.frame(k, ws)
        self.assertEqual(self.roles(body.children)[3:], [("hand", self.BODY), ("arm", self.BODY),
                                                         ("hand", self.LEGS1), ("arm", self.LEGS1)])

    def test_pieces_layer_from_a_save(self):
        # Review Focus 4: a save made while a pieces scene plays: each restored layer finds its piece by the name it
        # kept, and the stack draws them in order again
        k, m, s = self.pieces_stack(after="hand")
        ws = self.wraps(s)
        self.frame(k, ws)
        body = self.frame(k, ws)[0]
        parts = [c for c in body.children if self.roles([c])[0] != "ride" and self.roles([c])[0][0] != "base"]
        for c in parts:
            layer = c.child if getattr(c, "cut_role", None) is None else c
            want = dict((p[0], p[1]) for p in s.rig.cut_pictures(layer.cut_picture)["parts"])[layer.cut_role]
            state = layer.__getstate__()
            self.assertNotIn("picture", state)
            again = object.__new__(type(layer))
            again.__dict__.update(state)
            again.after_setstate()
            self.assertIs(again.picture, want)
            self.assertEqual(again.cut_role, layer.cut_role)
        self.assertEqual([r[0] for r in self.roles(parts)], ["hand", "hand", "torso", "torso"])

    def test_fallback_draws_each_picture_with_its_parts_in_order(self):
        k, m, s = self.pieces_stack(after="hand")
        body, legs, eyes = self.frame(k, self.wraps(s))                # the first frame: each picture itself
        self.assertEqual([c.cut_role for c in body.children], ["base", "hand", "torso"])
        self.assertEqual([c.cut_role for c in legs.children], ["base", "hand", "torso"])

    def test_own_fade_keeps_the_order(self):
        k, m, s = self.pieces_stack(after="hand")
        body, legs1, eyes = self.wraps(s)
        legs2 = s.wrap(1, self.LEGS2, "legs_2.png")
        self.frame(k, [body, legs1, eyes])
        self.frame(k, [body, legs1, eyes])

        class Dissolve(object):
            def __init__(self, time, old_widget=None, new_widget=None, alpha=False, time_warp=None):
                self.time, self.old_widget, self.new_widget, self.time_warp = time, old_widget, new_widget, time_warp

        class Tree(object):
            def __init__(self, *items):
                self.items = items

            def visit_all(self, see):
                for x in self.items:
                    see(x)
        k["renpy"].display.transition = types.SimpleNamespace(Dissolve=Dissolve)
        t = Dissolve(1.0, old_widget=Tree(body, legs1, eyes), new_widget=Tree(body, legs2, eyes))
        face = k["renpy"].display.interface
        face.instantiated_transition = {None: t}
        face.get_ongoing_transition = lambda layer=None: t
        face.transition_time = {None: face.frame_time + 1.0 / 60}
        self.next_frame(k)
        self.next_frame(k)
        body.render(400, 200, 0.5, 0.5)
        dis = body.fn(0.5, 0.5)[0]
        for widget, legs in ((dis.old_widget, self.LEGS1), (dis.new_widget, self.LEGS2)):
            self.assertEqual(self.roles(widget.children), [
                ("base", self.BODY), ("base", legs), ("hand", self.BODY), ("hand", legs), "ride",
                ("torso", self.BODY), ("torso", legs)])

    def test_fills_or_skip_for_no_picture_said_once(self):
        # a part 1 minor fixed before the release: a "fills" or "skip" entry naming no picture the scene bends is said
        # once, when the scene's pictures are first cut (a picture renamed or gone: the entry is never used)
        skin = dict(Rig.SKIN, cuts={"bones": {"hand": {}}, "skip": ["images/scenes/x/nope.png", self.LEGS2],
                                    "fills": {"images/scenes/x/bdy.png": {"hand": {"fill": "fill/bdy/hand.png", "at": [1, 2]}},
                                              self.BODY: {"hand": {"fill": "fill/body/hand.png", "at": [1, 2]}}}})
        fill = (bytearray(b"\x09\x08\x07\xff") * (40 * 40), 40, 40)
        k, m, s = self.stack(skin=skin, extra={"rig/fill/bdy/hand.png": b"png", "rig/fill/body/hand.png": b"png"},
                             pics={"rig/fill/body/hand.png": fill, "rig/fill/bdy/hand.png": fill})
        self.assertEqual([l for l in self.said(k) if "never used" in l], [])
        ws = self.wraps(s)
        self.frame(k, ws)
        self.frame(k, ws)
        said = [l for l in self.said(k) if "never used" in l]
        self.assertEqual(len(said), 2, self.said(k))
        self.assertIn('"fills" names images/scenes/x/bdy.png', said[0])
        self.assertIn('"skip" names images/scenes/x/nope.png', said[1])

    def test_place_checked(self):
        for place, ok in (({"zoom": 1.02, "align": [0.5, 1.0]}, True), ({"matrix": [1, 0, 0, 1, 5, 5]}, True),
                          ({"zoom": "big"}, False), ([1, 2], False), ({"zoom": 1.0, "matrix": [1, 0, 0, 1, 0, 0]}, False)):
            scene = json.loads(json.dumps(self.SCENE))
            scene["layers"][1]["place"] = place
            k, m, s = self.stack(scene=scene)
            self.assertIsNotNone(s, self.log(k))
            self.assertEqual("place" in s.layers[1], ok, place)
            self.assertEqual(self.log(k).count('"place"'), 0 if ok else 1, (place, self.log(k)))

    def test_scene_without_cuts_is_untouched(self):
        k, m, s = self.stack(skin=Rig.SKIN)
        ws = self.wraps(s)
        first = self.frame(k, ws)
        again = self.frame(k, ws)
        self.assertFalse(s.stacked())
        self.assertIsInstance(again[0], k["SCMKRigLayer"])
        self.assertIsInstance(again[1], k["SCMKRigLayer"])           # drew itself: no stack, no Null
        self.assertEqual(s.rig.picture_name(again[1].picture), self.LEGS1)

    def test_first_frame_draws_itself_then_the_stack(self):
        k, m, s = self.stack()
        ws = self.wraps(s)
        body, legs, eyes = self.frame(k, ws)
        self.assertEqual(len(body.children), 2)                       # 1.4.0's way: its base, its part
        self.assertEqual(len(legs.children), 2)
        body, legs, eyes = self.frame(k, ws)
        self.assertEqual(legs, ("Null",))
        self.assertEqual(eyes, ("Null",))
        kids = body.children
        self.assertEqual(len(kids), 5)                                # 3 bases (eyes rides), then 2 parts
        self.assertEqual([getattr(c, "cut_role", None) for c in kids[:1]], ["base"])
        self.assertEqual(kids[1].kwargs, {"zoom": 1.02, "xalign": 0.5, "yalign": 1.0, "subpixel": True})
        self.assertEqual(kids[1].child.cut_role, "base")
        self.assertEqual(kids[1].child.cut_picture, self.LEGS1)
        self.assertIsInstance(kids[2], k["FakeTransform"] if "FakeTransform" in k else type(kids[2]))
        self.assertEqual(kids[3].cut_role, "hand")                    # body's part, then legs' (placed)
        self.assertEqual(kids[3].cut_picture, self.BODY)
        self.assertEqual(kids[4].child.cut_role, "hand")
        self.assertEqual(kids[4].child.cut_picture, self.LEGS1)
        self.assertIs(self.frame(k, ws)[0], body)                     # kept from frame to frame

    def test_new_picture_joins_next_frame(self):
        k, m, s = self.stack()
        body, legs, eyes = self.wraps(s)
        self.frame(k, [body, eyes])
        self.frame(k, [body, eyes])
        got = self.frame(k, [body, legs, eyes])
        self.assertEqual(len(got[1].children), 2)                     # new: drew itself
        got = self.frame(k, [body, legs, eyes])
        self.assertEqual(got[1], ("Null",))
        self.assertEqual(len(got[0].children), 5)

    def test_lowest_gone_next_takes_over(self):
        k, m, s = self.stack()
        body, legs, eyes = self.wraps(s)
        self.frame(k, [body, legs, eyes])
        self.frame(k, [body, legs, eyes])
        got = self.frame(k, [legs, eyes])                             # the body's stage gone: legs was second
        self.assertNotEqual(got[0], ("Null",))
        got = self.frame(k, [legs, eyes])
        self.assertEqual(got[1], ("Null",))
        self.assertEqual(got[0].children[0].kwargs["zoom"], 1.02)     # legs draws the stack, placed in it

    def test_a_frame_drawing_only_the_lowest_keeps_the_stack(self):
        # the final review, then seen in the game at Light: Ren'Py draws the lowest picture more often than the others
        # (a quarter of the frames had only it); such a frame says nothing about the others, which stay in the stack
        k, m, s = self.stack()
        k["persistent"].scmk_g_quality = "light"                     # 20 frames a second: as seen in the game
        body, legs, eyes = self.wraps(s)
        self.frame(k, [body, legs, eyes])
        self.frame(k, [body, legs, eyes])
        for _ in range(3):
            got = self.frame(k, [body])
            self.assertEqual(len(got[0].children), 5)
        self.assertEqual(self.frame(k, [body, legs, eyes])[1], ("Null",))

    def test_a_picture_gone_leaves_the_stack(self):
        # a caught picture that stops being drawn (taken off the screen) leaves the stack once its own redraw time
        # has passed (a frame at High), never kept for good
        k, m, s = self.stack()
        body, legs, eyes = self.wraps(s)
        self.frame(k, [body, legs, eyes])
        self.frame(k, [body, legs, eyes])
        for _ in range(4):
            got = self.frame(k, [body, eyes])
        self.assertEqual(len(got[0].children), 3)                      # body's base, eyes, body's part: legs gone
        self.assertNotIn("legs_1.png", s._stack["prev"])

    def test_after_the_own_fade_the_new_stack_goes_on(self):
        # the final review: the first frame after the kit's own fade draws the new stack (the others' last drawing
        # is the fade's nothing), never the lowest alone
        k, m, s = self.stack()
        body, legs1, eyes = self.wraps(s)
        legs2 = s.wrap(1, self.LEGS2, "legs_2.png")
        self.frame(k, [body, legs1, eyes])
        self.frame(k, [body, legs1, eyes])

        class Dissolve(object):
            def __init__(self, time, old_widget=None, new_widget=None, alpha=False, time_warp=None):
                self.time, self.old_widget, self.new_widget, self.time_warp = time, old_widget, new_widget, time_warp

        class Tree(object):
            def __init__(self, *items):
                self.items = items

            def visit_all(self, see):
                for x in self.items:
                    see(x)
        k["renpy"].display.transition = types.SimpleNamespace(Dissolve=Dissolve)
        t = Dissolve(1.0, old_widget=Tree(body, legs1, eyes), new_widget=Tree(body, legs2, eyes))
        face = k["renpy"].display.interface
        face.instantiated_transition = {None: t}
        face.get_ongoing_transition = lambda layer=None: t
        face.transition_time = {None: face.frame_time}
        self.frame(k, [body, legs1, eyes, legs2])
        face.get_ongoing_transition = lambda layer=None: None
        got = self.frame(k, [body])
        self.assertEqual(len(got[0].children), 5)
        self.assertEqual(got[0].children[1].child.cut_picture, self.LEGS2)

    def test_repeated_name_starts_a_frame(self):
        k, m, s = self.stack()
        ws = self.wraps(s)
        self.next_frame(k)
        for w in ws + ws:                                             # two draws in one frame time: two frames
            self.draw(w)
        self.assertEqual(len(self.draw(ws[0]).children), 5)

    def test_known_by_name_not_wrap(self):
        k, m, s = self.stack()
        body, legs, eyes = self.wraps(s)
        self.frame(k, [body, legs, eyes])
        for _ in range(3):
            legs = s.wrap(1, self.LEGS1, "legs_1.png")                # a viewer's new wrap each time
            got = self.frame(k, [body, legs, eyes])
            self.assertEqual(got[1], ("Null",))

    def test_dissolve_draws_its_own_fade(self):
        k, m, s = self.stack()
        body, legs1, eyes = self.wraps(s)
        legs2 = s.wrap(1, self.LEGS2, "legs_2.png")
        self.frame(k, [body, legs1, eyes])
        self.frame(k, [body, legs1, eyes])

        class Dissolve(object):
            def __init__(self, time, old_widget=None, new_widget=None, alpha=False, time_warp=None):
                self.time, self.old_widget, self.new_widget, self.time_warp = time, old_widget, new_widget, time_warp

        class Tree(object):
            def __init__(self, *items):
                self.items, self.walked = items, 0

            def visit_all(self, see):
                self.walked += 1
                for x in self.items:
                    see(x)
        k["renpy"].display.transition = types.SimpleNamespace(Dissolve=Dissolve)
        warp = lambda x: x
        t = Dissolve(1.0, old_widget=Tree(body, legs1, eyes), new_widget=Tree(body, legs2, eyes), time_warp=warp)
        face = k["renpy"].display.interface
        face.instantiated_transition = {None: t}
        face.get_ongoing_transition = lambda layer=None: t if layer is None else None
        face.transition_time = {None: face.frame_time + 1.0 / 60}
        self.next_frame(k)
        self.next_frame(k)
        got = []
        for w in (body, legs1, eyes, legs2):
            w.render(400, 200, 0.5, 0.5)
            got.append(w.fn(0.5, 0.5)[0])
        self.assertEqual(got[1:], [("Null",)] * 3)
        dis = got[0]
        self.assertIsInstance(dis, Dissolve)
        # Ren'Py's own Dissolve, its time set so that at this st it is as far as the transition: 1/60 s of 1 s
        self.assertAlmostEqual(0.5 / dis.time, (1.0 / 60) / 1.0, places=6)
        self.assertIs(dis.time_warp, warp)
        self.assertEqual(len(dis.old_widget.children), 5)
        self.assertEqual(len(dis.new_widget.children), 5)
        self.assertEqual(dis.old_widget.children[1].child.cut_picture, self.LEGS1)
        self.assertEqual(dis.new_widget.children[1].child.cut_picture, self.LEGS2)
        self.assertEqual((t.old_widget.walked, t.new_widget.walked), (1, 1))
        self.draw(body)
        self.assertEqual((t.old_widget.walked, t.new_widget.walked), (1, 1))   # once per transition object

    def test_other_transition_falls_back(self):
        k, m, s = self.stack()
        ws = self.wraps(s)
        self.frame(k, ws)
        self.frame(k, ws)
        t = types.SimpleNamespace(old_widget=None, new_widget=None)
        face = k["renpy"].display.interface
        face.instantiated_transition = {None: t}
        face.get_ongoing_transition = lambda layer=None: t
        got = self.frame(k, ws)
        self.assertEqual(len(got[1].children), 2)                     # each picture draws itself
        face.get_ongoing_transition = lambda layer=None: None
        got = self.frame(k, ws)
        self.assertEqual(len(got[1].children), 2)                     # the first clean frame: itself again
        got = self.frame(k, ws)
        self.assertEqual(got[1], ("Null",))

    def test_transition_on_another_layer_leaves_the_stack(self):
        # minors sweep 183: a transition on a layer the scene isn't on (a menu fading on "screens") isn't the scene's:
        # the stack goes on drawing; one on the scene's own layer, or the whole screen's, still counts
        k, m, s = self.stack()
        ws = self.wraps(s)
        self.frame(k, ws)
        self.frame(k, ws)

        class Tree(object):
            def __init__(self, *items):
                self.items = items

            def visit_all(self, see):
                for x in self.items:
                    see(x)
        t = types.SimpleNamespace(old_widget=Tree(), new_widget=Tree())
        face = k["renpy"].display.interface
        face.instantiated_transition = {"screens": t}
        face.get_ongoing_transition = lambda layer=None: t if layer == "screens" else None
        got = self.frame(k, ws)
        self.assertEqual(got[1], ("Null",))                           # the stack, as with no transition
        t2 =types.SimpleNamespace(old_widget=Tree(*ws), new_widget=Tree(*ws))
        face.instantiated_transition = {"screens": t, "master": t2}
        face.get_ongoing_transition = lambda layer=None: {"screens": t, "master": t2}.get(layer)
        got = self.frame(k, ws)
        self.assertEqual(len(got[1].children), 2)                     # on the scene's layer: each picture itself

    def test_reload_resets_the_stack(self):
        k, m, s = self.stack()
        ws = self.wraps(s)
        self.frame(k, ws)
        self.frame(k, ws)
        self.assertIsNone(s.reload())
        got = self.frame(k, ws)
        self.assertTrue(all(g != ("Null",) for g in got[:2]))        # learnt again, nothing missing
        got = self.frame(k, ws)
        self.assertEqual(got[1], ("Null",))

    def test_held_frame_keeps_the_stack(self):
        k, m, s = self.stack()
        body, legs, eyes = self.wraps(s)
        self.frame(k, [body, legs, eyes])
        self.frame(k, [body, legs, eyes])
        self.next_frame(k)                                            # held: nothing asked to draw this frame
        self.next_frame(k)
        got = self.frame(k, [body, legs, eyes])
        self.assertEqual(len(got[0].children), 5)
        self.assertEqual(got[1], ("Null",))

    def test_skipped_picture_in_the_stack(self):
        skin = dict(self.SKIN, cuts={"bones": {"hand": {}}, "skip": [self.LEGS1]})
        k, m, s = self.stack(skin=skin)
        ws = self.wraps(s)
        self.frame(k, ws)
        body, legs, eyes = self.frame(k, ws)
        self.assertEqual(legs, ("Null",))
        kids = body.children
        self.assertEqual(len(kids), 4)                                # 3 bases, body's part only
        self.assertEqual(s.rig.picture_name(kids[1].child.picture), self.LEGS1)   # legs in its place, uncut
        self.assertIsNone(kids[1].child.cut_role)

    def test_stack_failure_falls_back(self):
        k, m, s = self.stack()
        ws = self.wraps(s)
        self.frame(k, ws)
        s._stack_compose = None                                       # anything at all going wrong in it
        got = self.frame(k, ws)
        self.assertTrue(all(g != ("Null",) for g in got[:2]))
        self.assertEqual(self.log(k).count("stack"), 1, self.log(k))
        got = self.frame(k, ws)
        self.assertEqual(len(got[1].children), 2)
        self.assertEqual(self.log(k).count("stack"), 1)

    def test_scene_comes_on_without_drawing_the_games_images(self):
        # the final check in the game: a caught image is known by the game's own picture its wrap holds, never by
        # drawing the wrap (that made its cut there, a picture at a time, outside the one wait)
        scene = json.loads(json.dumps(self.SCENE))
        scene["images"] = "image_x_"
        scene["layers"].append({"for": {"image_prefix": "stage_"}, "draw": {"skin": "self"}})
        k, m, s = self.stack(scene=scene)
        wrapped = s.wrap(3, k["Image"](self.LEGS2), "stage_2")
        k["renpy"].display.image.images = {("image_x_stage_2",): wrapped}
        drawn = []
        fn = wrapped.function
        wrapped.function = lambda st, at, *a, **kw: drawn.append(1) or fn(st, at, *a, **kw)
        self.frame(k, self.wraps(s)[:1])
        self.assertEqual(drawn, [])
        self.assertNotIn("stage_2", s._stack["kids"])
        self.assertIn(self.LEGS2, self.reads)                         # its cut made all the same, in the one wait

    def test_fills_made_when_the_scene_comes_on(self):
        k, m, s = self.stack()
        ws = self.wraps(s)
        self.assertEqual([p for p in self.reads if p.startswith("images/")], [])
        self.frame(k, ws[:1])
        made = sorted(p for p in self.reads if p.startswith("images/"))
        self.assertEqual(made, [self.BODY, self.LEGS1, self.LEGS2])     # every skinned picture of its files, once
        self.frame(k, ws)
        self.assertEqual(sorted(p for p in self.reads if p.startswith("images/")), made)


if __name__ == "__main__":
    unittest.main(verbosity=2)
