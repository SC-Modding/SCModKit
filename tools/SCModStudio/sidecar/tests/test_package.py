"""SC Mod Studio's package (tools/SCModStudio/package.ps1 -> tools/SCModStudio/dist/SCModStudio): its licences, that it
runs its own sidecar from any folder on a PC without Python, and that it holds no picture.

    python -I -m unittest discover -s tools/SCModStudio/sidecar/tests

The package tests need the package built first (powershell -File tools/SCModStudio/package.ps1); without it they're
skipped, and the licence check still runs.
"""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
STUDIO = os.path.normpath(os.path.join(HERE, "..", ".."))
PACKAGE = os.path.join(STUDIO, "dist", "SCModStudio")
APP = os.path.join(PACKAGE, "sc-mod-studio.exe")
PICTURES = (".png", ".webp", ".jpg", ".jpeg", ".gif", ".bmp", ".avif")


class Licences(unittest.TestCase):
    def licenses(self):
        if STUDIO not in sys.path:
            sys.path.insert(0, STUDIO)
        import licenses
        return licenses

    def test_object_license_is_text(self):
        # 0.9.23 (a 0.9.13 minor): an npm package.json with "license": {"type": ..., "url": ...} gives its type, not
        # the whole object (an operator precedence slip wrote the dict)
        lic = self.licenses()._npm_licence
        self.assertEqual(lic({"license": {"type": "MIT", "url": "https://example.org"}}), "MIT")
        self.assertEqual(lic({"license": "Apache-2.0"}), "Apache-2.0")
        self.assertEqual(lic({}), "?")

    def test_licenses_use_each_package_s_own_authors(self):
        # 0.9.23 (a 0.9.13 minor): a package with no licence file of its own borrows another's text of the same
        # licence; the lender's copyright line is replaced by the package's own authors, and a template's placeholder
        # line (Apache's appendix) stays as it is
        text = ("MIT License\n\nCopyright (c) 2019 Carl Lerche\nCopyright 2020 Someone Else\n\n"
                "Permission is hereby granted, free of charge,\n"
                "      Copyright [yyyy] [name of copyright owner]\n")
        out = self.licenses()._borrowed_text(text, "Jane Doe", "somecrate")
        self.assertIn("Copyright (c) Jane Doe", out)
        self.assertNotIn("Carl Lerche", out)
        self.assertNotIn("Someone Else", out)
        self.assertIn("Permission is hereby granted", out)
        self.assertIn("Copyright [yyyy] [name of copyright owner]", out)
        self.assertIn("the authors of somecrate", self.licenses()._borrowed_text(text, "", "somecrate"))

    def test_webview2_com_licence_names_its_holder(self):
        # 1.0.16 (a 0.9.23 minor): webview2-com's crates list no authors, so their borrowed MIT text said "the authors
        # of webview2-com"; Microsoft holds them
        text = "MIT License\n\nCopyright (c) 2019 Carl Lerche\n\nPermission is hereby granted, free of charge,\n"
        for name in ("webview2-com", "webview2-com-sys", "webview2-com-macros"):
            out = self.licenses()._borrowed_text(text, "", name)
            self.assertIn("Copyright (c) Microsoft Corporation", out, name)
            self.assertNotIn("the authors of", out, name)

    def test_licenses_cover_every_package(self):
        r = subprocess.run([sys.executable, "-I", os.path.join(STUDIO, "licenses.py"), "--check"], capture_output=True,
                           text=True, timeout=300)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn(", 0 missing", r.stdout)

    def test_licenses_cover_what_the_build_bundles(self):
        # every Python package PyInstaller put in the sidecar (its build's record, not a list kept by hand), and the
        # WebView2 loader the app links in, are in LICENSES
        import ast
        import importlib.metadata as md
        import site
        toc = os.path.join(STUDIO, "sidecar", "build", "scmk-sidecar")
        if not os.path.isfile(os.path.join(toc, "PKG-00.toc")):
            self.skipTest("the sidecar isn't built")
        if site.getusersitepackages() not in sys.path:
            sys.path.append(site.getusersitepackages())
        roots = set()
        for name in ("PKG-00.toc", "PYZ-00.toc"):
            with open(os.path.join(toc, name), encoding="utf-8") as f:
                data = ast.literal_eval(f.read())
            entries = data[1] if name == "PYZ-00.toc" else data[2]
            for e in entries:
                p = str(e[1]).replace("\\", "/").lower()
                if "/site-packages/" in p:
                    roots.add(p.split("/site-packages/")[1].split("/")[0].split(".")[0])
        dists = {d for r in roots for d in md.packages_distributions().get(r, [])}
        self.assertIn("charset_normalizer", " ".join(sorted(dists)).replace("-", "_").lower())
        sys.path.insert(0, STUDIO)
        import licenses
        have = {c["name"].lower().replace("_", "-") for c in licenses.gather()}
        for d in dists:
            if d.lower() in ("pyinstaller", "pyinstaller-hooks-contrib"):
                continue
            self.assertIn(d.lower().replace("_", "-"), have, d)
        self.assertTrue(any("WebView2" in n for n in have | {c["name"] for c in licenses.gather()}))


@unittest.skipUnless(os.path.isfile(APP), "the package isn't built (package.ps1)")
class Package(unittest.TestCase):
    def test_package_is_complete(self):
        names = sorted(os.listdir(PACKAGE))
        self.assertEqual(names, ["LICENSES", "README.txt", "VERSION.txt", "sc-mod-studio.exe", "scmk-sidecar.exe"])
        with open(os.path.join(STUDIO, "src-tauri", "tauri.conf.json"), encoding="utf-8") as f:
            version = __import__("json").load(f)["version"]
        with open(os.path.join(PACKAGE, "VERSION.txt"), encoding="utf-8") as f:
            self.assertEqual(f.read().strip(), "SC Mod Studio {}".format(version))
        self.assertTrue(os.path.isfile(os.path.join(PACKAGE, "LICENSES", "INDEX.txt")))

    def test_app_holds_no_build_paths(self):
        # 0.9.23 (a 0.9.13 minor): the release exe's panic texts named the build's folders (the cargo registry under the
        # builder's user folder, the repo's path); package.ps1 maps them to short names. (Tauri's generated context keeps
        # src-tauri's folder as a compile-time string: no user folder in it, so it isn't checked here)
        if not os.path.isfile(APP):
            self.skipTest("the package isn't built")
        with open(APP, "rb") as f:
            data = f.read().lower()
        for bad in (b"\\.cargo\\registry", b"/.cargo/registry", b"\\users\\", b"/users/"):
            self.assertNotIn(bad, data, bad)
        self.assertIn(b"cargo\\registry\\src", data.replace(b"cargo/", b"cargo\\"))    # mapped, not dropped

    def test_readme_says_where_it_writes(self):
        # 0.9.23 (a 0.9.13 minor): --selftest shows no console output (a windowed exe): the README sends you to its
        # file; and the window's own data folder (WebView2's) is listed with the others
        with open(os.path.join(PACKAGE if os.path.isdir(PACKAGE) else STUDIO, "README.txt" if os.path.isdir(PACKAGE)
                               else "package.ps1"), encoding="utf-8") as f:
            text = f.read()
        self.assertIn(r"%LOCALAPPDATA%\dev.scmodkit.studio", text)
        self.assertNotIn("one line per check, also in", text)

    def test_package_has_no_game_art(self):
        for root, dirs, files in os.walk(PACKAGE):
            for f in files:
                self.assertFalse(f.lower().endswith(PICTURES), os.path.join(root, f))

    def test_package_runs_its_own_sidecar(self):
        # copied to a folder with a space and a non-ASCII letter, started with no Python on the PATH
        tmp = tempfile.mkdtemp(prefix="scmk package \u00e9 ")
        self.addCleanup(shutil.rmtree, tmp, True)
        dst = os.path.join(tmp, "SC Mod Studio")
        shutil.copytree(PACKAGE, dst)
        windows = os.environ.get("SystemRoot", r"C:\Windows")
        env = {k: v for k, v in os.environ.items() if k.upper() not in ("PATH", "PYTHONPATH", "PYTHONHOME")}
        env["PATH"] = os.pathsep.join([os.path.join(windows, "System32"), windows])
        r = subprocess.run([os.path.join(dst, "sc-mod-studio.exe"), "--selftest"], capture_output=True, text=True,
                           env=env, timeout=600)
        lines = [l for l in r.stdout.splitlines() if l.strip()]
        self.assertGreaterEqual(len(lines), 11, r.stdout + r.stderr)
        self.assertTrue(all(l.endswith(": ok") for l in lines), r.stdout)
        self.assertEqual(r.returncode, 0)

    def test_the_sidecar_leaves_nothing_in_temp(self):
        # the sidecar is one PyInstaller program that unpacks itself into %TEMP%\_MEI*: stopped, it must clean up after
        # itself (about 115 MB each time otherwise)
        temp = tempfile.gettempdir()
        mei = lambda: {d for d in os.listdir(temp) if d.startswith("_MEI")}
        before = mei()
        r = subprocess.run([APP, "--selftest"], capture_output=True, text=True, timeout=600)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        left = mei() - before
        for d in left:
            shutil.rmtree(os.path.join(temp, d), True)            # not left for the next run
        self.assertEqual(left, set())


if __name__ == "__main__":
    unittest.main()
