"""The licences of what SC Mod Studio's package bundles, gathered from this PC (nothing is downloaded): the Rust crates
in the release build (cargo metadata, their files from cargo's registry), the npm packages the window bundles (from
ui/node_modules), and Python, PyInstaller's bootloader and the Python packages the sidecar bundles (their dist-info).

    python -I tools/SCModStudio/licenses.py --out <folder>     writes <folder>/INDEX.txt and each licence's files
    python -I tools/SCModStudio/licenses.py --check            says what has no licence text; exit 1 if anything

A package whose own files hold no licence text gets the same licence's text from another bundled package (said so in
its file and in INDEX.txt). Libraries under a vendor's own licence (cuDNN and Intel OpenMP in ctranslate2, the WebView2
loader, OpenSSL and the C runtime) are named with their licence and where its full text is. The Python packages are
read from the sidecar build's record (PyInstaller's TOC). A package with none of these is a failure (--check, --out).
"""
import importlib.metadata as md
import json
import os
import re
import shutil
import site
import subprocess
import sys

# the packages the sidecar's build bundles may be in the user's site-packages, which -I leaves out
if site.getusersitepackages() not in sys.path:
    sys.path.append(site.getusersitepackages())

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.normpath(os.path.join(HERE, "..", ".."))
TARGET = "x86_64-pc-windows-msvc"
NAMES = ("LICENSE", "LICENCE", "COPYING", "UNLICENSE", "NOTICE", "COPYRIGHT")
BUILD = os.path.join(HERE, "sidecar", "build", "scmk-sidecar")     # PyInstaller's record of what it bundled
# what the sidecar bundles when it isn't built yet (package.ps1 builds it first, and then its record is read)
PYTHON_PACKAGES = ["ctranslate2", "sentencepiece", "numpy", "PyYAML", "charset-normalizer", "typing_extensions"]
NOT_BUNDLED = ("pyinstaller", "pyinstaller-hooks-contrib")              # the bootloader is listed on its own
# libraries bundled under their vendors' own licences (not on this PC as text): (name, where, licence, its full text)
VENDOR = [
    ("cudnn64_9.dll", "in ctranslate2", "NVIDIA cuDNN Software License Agreement (redistribution allowed with an application)",
     "https://docs.nvidia.com/deeplearning/cudnn/sla/index.html"),
    ("libiomp5md.dll", "in ctranslate2", "Intel Simplified Software License (Intel OpenMP runtime)",
     "https://www.intel.com/content/www/us/en/developer/articles/license/onemkl-license-faq.html"),
    ("WebView2Loader", "linked into sc-mod-studio.exe", "Microsoft WebView2 SDK licence (BSD-style)",
     "https://www.nuget.org/packages/Microsoft.Web.WebView2"),
    ("OpenSSL (libssl-3.dll, libcrypto-3.dll)", "with Python", "Apache-2.0",
     "https://www.openssl.org/source/license.html"),
    ("Microsoft C runtime (vcruntime140.dll, msvcp140.dll, ucrtbase.dll)", "with Python",
     "Microsoft Visual C++ Redistributable terms (Python's LICENSE.txt, its Windows build conditions)",
     "https://learn.microsoft.com/en-us/visualstudio/releases/2022/redistribution"),
]


def python_packages():
    # the distributions PyInstaller put in the sidecar, from its build's record (TOC); the list above without one
    import ast
    roots = set()
    for name in ("PKG-00.toc", "PYZ-00.toc"):
        p = os.path.join(BUILD, name)
        if not os.path.isfile(p):
            return PYTHON_PACKAGES
        with open(p, encoding="utf-8") as f:
            data = ast.literal_eval(f.read())
        for e in data[1] if name == "PYZ-00.toc" else data[2]:
            src = str(e[1]).replace("\\", "/").lower()
            if "/site-packages/" in src:
                roots.add(src.split("/site-packages/")[1].split("/")[0].split(".")[0])
    pd = md.packages_distributions()
    dists = {d for r in roots for d in pd.get(r, [])}
    return sorted((d for d in dists if d.lower() not in NOT_BUNDLED), key=str.lower)


def _texts(folder):
    if not os.path.isdir(folder):
        return []
    return [os.path.join(folder, f) for f in sorted(os.listdir(folder))
            if f.upper().startswith(NAMES) and os.path.isfile(os.path.join(folder, f))]


def rust():
    # every crate the release app is built from (normal dependencies, Windows), with its registry folder's licence files
    out = subprocess.run(["cargo", "metadata", "--format-version", "1", "--filter-platform", TARGET, "--manifest-path",
                          os.path.join(HERE, "src-tauri", "Cargo.toml")], capture_output=True, check=True).stdout
    m = json.loads(out.decode("utf-8"))
    pk = {p["id"]: p for p in m["packages"]}
    nodes = {n["id"]: n for n in m["resolve"]["nodes"]}
    seen, stack = set(), [m["resolve"]["root"]]
    while stack:
        i = stack.pop()
        if i in seen:
            continue
        seen.add(i)
        stack.extend(d["pkg"] for d in nodes[i]["deps"] if any(k["kind"] is None for k in d["dep_kinds"]))
    comps = []
    for i in sorted(seen, key=lambda x: (pk[x]["name"], pk[x]["version"])):
        p = pk[i]
        if p["source"] is None:
            continue                                        # the Studio's own crates: its LICENSE (below)
        folder = os.path.dirname(p["manifest_path"])
        files = _texts(folder)
        if p.get("license_file"):
            files.append(os.path.join(folder, p["license_file"]))
        comps.append({"kind": "rust", "name": p["name"], "version": p["version"], "licence": p.get("license") or "?",
                      "authors": ", ".join(p.get("authors") or []), "files": files})
    return comps


def _npm_licence(pj):
    # package.json's "license": a text, or (old style) {"type": ..., "url": ...}
    lic = pj.get("license")
    if isinstance(lic, dict):
        lic = lic.get("type")
    return lic or "?"


_COPYRIGHT = re.compile(r"^\s*copyright\b.*\b\d{4}\b", re.I)       # a real copyright line, with its year
# packages whose manifests list no authors, by who holds them (their own repository says so)
_HOLDERS = {"webview2-com": "Microsoft Corporation", "webview2-com-sys": "Microsoft Corporation",
            "webview2-com-macros": "Microsoft Corporation"}


def _borrowed_text(text, authors, name):
    # another package's text of the same licence, with its copyright line(s) replaced by this package's own authors;
    # a template's placeholder line ("Copyright [yyyy] [name of copyright owner]") has no year and stays
    out, done = [], False
    for line in text.splitlines():
        if _COPYRIGHT.match(line):
            if not done:
                out.append("Copyright (c) " + (authors or _HOLDERS.get(name) or "the authors of " + name))
                done = True
            continue
        out.append(line)
    return "\n".join(out) + "\n"


def npm():
    # the window's bundle: its dependencies and the Svelte runtime, and theirs
    nm = os.path.join(HERE, "ui", "node_modules")
    with open(os.path.join(HERE, "ui", "package.json"), encoding="utf-8") as f:
        todo = list(json.load(f).get("dependencies", {})) + ["svelte"]
    comps, seen = [], set()
    while todo:
        n = todo.pop()
        if n in seen:
            continue
        seen.add(n)
        folder = os.path.join(nm, *n.split("/"))
        with open(os.path.join(folder, "package.json"), encoding="utf-8") as f:
            pj = json.load(f)
        todo.extend(pj.get("dependencies", {}))
        comps.append({"kind": "npm", "name": n, "version": pj.get("version", "?"), "licence": _npm_licence(pj),
                      "authors": str(pj.get("author") or ""), "files": _texts(folder)})
    return sorted(comps, key=lambda c: c["name"])


def python():
    comps = [{"kind": "python", "name": "Python", "version": sys.version.split()[0], "licence": "PSF-2.0",
              "authors": "Python Software Foundation", "files": _texts(sys.base_prefix)}]
    for n in ["pyinstaller"] + python_packages():
        d = md.distribution(n)
        files = [str(d.locate_file(f)) for f in d.files or []
                 if os.path.basename(str(f)).upper().startswith(NAMES) and ".dist-info" in str(f)]
        lic = d.metadata.get("License-Expression") or (d.metadata.get("License") or "?").splitlines()[0]
        name = "PyInstaller (its bootloader)" if n == "pyinstaller" else d.metadata["Name"]
        comps.append({"kind": "python", "name": name, "version": d.version, "licence": lic,
                      "authors": d.metadata.get("Author") or d.metadata.get("Author-email") or "", "files": files})
    return comps


def gather():
    comps = rust() + npm() + python()
    # a package without its own licence text: the same licence's text from another bundled package
    by = {}
    for c in comps:
        if c["files"]:
            by.setdefault(c["licence"], c)
    for c in comps:
        if not c["files"] and c["licence"] in by:
            c["borrowed"] = by[c["licence"]]
    for name, where, lic, url in VENDOR:
        if where == "in ctranslate2":
            where += " " + md.version("ctranslate2")
        comps.append({"kind": "vendor", "name": name, "version": "({})".format(where),
                      "licence": lic, "authors": "", "files": [], "url": url})
    return comps


def missing(comps):
    return [c for c in comps if not c["files"] and not c.get("borrowed") and not c.get("url")]


def write(comps, out):
    os.makedirs(out, exist_ok=True)
    lines = ["The licences of what SC Mod Studio's package bundles: its own (LICENSE, below), then each Rust crate,",
             "npm package and Python package, and the vendors' libraries. A folder per package holds its licence files.",
             "", "SC Mod Studio (SC Mod Kit): MIT, LICENSE.txt", ""]
    shutil.copyfile(os.path.join(REPO, "LICENSE"), os.path.join(out, "LICENSE.txt"))
    for c in comps:
        folder = os.path.join(out, c["kind"], "{}-{}".format(c["name"].replace("/", "_").split(" ")[0], c["version"].strip("()").replace(" ", "_")))
        os.makedirs(folder, exist_ok=True)
        note = ""
        if c["files"]:
            for f in c["files"]:
                shutil.copyfile(f, os.path.join(folder, os.path.basename(f)))
        elif c.get("borrowed"):
            b = c["borrowed"]
            with open(os.path.join(folder, "LICENSE.txt"), "w", encoding="utf-8", newline="\n") as f:
                f.write("{} {} has no licence file of its own; its licence is {} (its authors: {}).\n"
                        "The text of that licence, as {} {} has it, with its copyright line made this package's:\n\n".format(c["name"], c["version"], c["licence"],
                                                                                c["authors"] or "?", b["name"], b["version"]))
                for t in b["files"]:
                    with open(t, encoding="utf-8", errors="replace") as g:
                        f.write(_borrowed_text(g.read(), c["authors"], c["name"]) + "\n")
            note = " (its licence's text as {} has it)".format(b["name"])
        elif c.get("url"):
            with open(os.path.join(folder, "LICENSE.txt"), "w", encoding="utf-8", newline="\n") as f:
                f.write("{} {}: {}.\nIts full text: {}\n".format(c["name"], c["version"], c["licence"], c["url"]))
            note = " (its full text: {})".format(c["url"])
        lines.append("{} {} {}: {}{}".format(c["kind"], c["name"], c["version"], c["licence"], note))
    with open(os.path.join(out, "INDEX.txt"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")


def main():
    comps = gather()
    gone = missing(comps)
    for c in gone:
        print("no licence text: {} {} {} ({})".format(c["kind"], c["name"], c["version"], c["licence"]))
    if "--out" in sys.argv:
        if gone:
            sys.exit(1)
        write(comps, sys.argv[sys.argv.index("--out") + 1])
    print("{} packages, {} without a text of their own (borrowed or a vendor's), {} missing".format(
        len(comps), sum(1 for c in comps if not c["files"]), len(gone)))
    sys.exit(1 if gone else 0)


if __name__ == "__main__":
    main()
