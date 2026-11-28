"""SC Mod Kit update check: what changed between two builds of the game, and which of it your mods use.

    python -I scmk_update_check.py --old <old game folder> --new <new game folder> [--mod <mod folder> ...]
                                   [--out report.txt] [--no-hash]

Each game folder is the one with game/ inside. Its scripts must be readable as .rpy (an extracted game); the
pictures can be loose or in the game's .rpa archives.

The report lists:
- labels, screens, classes, functions and methods, defines, defaults, images and transforms that were added or
  removed (from the .rpy sources)
- game files (pictures, sounds, ...) that were added, removed or changed (by content, unless --no-hash)
- for each --mod: what it uses that the new game no longer has (hooked functions, labels it calls or checks,
  gallery entries it checks, files it names), and the game files it replaces that changed in the new game
  (a picture swap made for the old picture may not fit the new one)
- --mod on the kit's own folder (mods/SCModKit) checks every game name the kit relies on (scmk_10_gamemap.rpy)

It only reads. It cannot see changes in behaviour, only in names and files: still test your mod in the new game.
"""
import argparse
import hashlib
import io
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from scmk_pack import rpa_index, rpa_read  # noqa: E402

SKIP_DIRS = {"cache", "saves", "__pycache__", "tl"}
DATA_EXT = (".png", ".jpg", ".jpeg", ".webp", ".avif", ".gif", ".ogg", ".mp3", ".wav", ".opus", ".webm", ".mp4",
            ".ttf", ".otf", ".json", ".txt")

PATTERNS = {
    "label": re.compile(r"^\s*label\s+([A-Za-z_][\w.]*)"),
    "screen": re.compile(r"^\s*screen\s+([A-Za-z_]\w*)"),
    "define": re.compile(r"^\s*define\s+(?:-?\d+\s+)?([A-Za-z_][\w.]*)\s*="),
    "default": re.compile(r"^\s*default\s+([A-Za-z_][\w.]*)\s*="),
    "image": re.compile(r"^\s*image\s+([\w .-]+?)\s*[=:]"),
    "transform": re.compile(r"^\s*transform\s+([A-Za-z_]\w*)"),
}
CLASS_RE = re.compile(r"^(\s*)class\s+([A-Za-z_]\w*)\s*(?:\(([^)]*)\))?")
DEF_RE = re.compile(r"^(\s*)def\s+([A-Za-z_]\w*)")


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


def game_dir(folder):
    g = os.path.join(folder, "game")
    return g if os.path.isdir(g) else folder


def scan_sources(folder):
    """{kind: set(names)} from every .rpy under the folder. Functions inside a class are Class.method."""
    syms = {k: set() for k in list(PATTERNS) + ["class", "function"]}
    bases = {}            # class -> its base class names
    texts = []
    n = 0
    for r, ds, fs in os.walk(folder):
        ds[:] = [d for d in ds if d not in SKIP_DIRS]
        for fn in fs:
            if not fn.endswith(".rpy"):
                continue
            n += 1
            text = _read(os.path.join(r, fn), "utf-8-sig")
            texts.append(text)
            classes = []          # (indent, name)
            for line in text.splitlines():
                if not line.strip():
                    continue
                indent = len(line) - len(line.lstrip())
                while classes and indent <= classes[-1][0]:
                    classes.pop()
                for kind, pat in PATTERNS.items():
                    m = pat.match(line)
                    if m:
                        syms[kind].add(m.group(1).strip())
                m = CLASS_RE.match(line)
                if m:
                    syms["class"].add(m.group(2))
                    bases[m.group(2)] = [b.strip().split(".")[-1] for b in (m.group(3) or "").split(",") if b.strip()]
                    classes.append((len(m.group(1)), m.group(2)))
                    continue
                m = DEF_RE.match(line)
                if m:
                    owner = [c for i, c in classes if i < len(m.group(1))]
                    syms["function"].add((owner[-1] + "." if owner else "") + m.group(2))
    syms["bases"] = bases
    return syms, "\n".join(texts), n


def has_method(syms, owner, attr, seen=None):
    """True if owner.attr is defined in the class owner or in one of its base classes."""
    seen = seen if seen is not None else set()
    if owner in seen:
        return False
    seen.add(owner)
    if owner + "." + attr in syms["function"]:
        return True
    return any(has_method(syms, b, attr, seen) for b in syms["bases"].get(owner, []))


def scan_files(folder, hashes=True):
    """{game path: digest or size} of the game's data files, loose and in its .rpa archives."""
    out = {}
    for r, ds, fs in os.walk(folder):
        ds[:] = [d for d in ds if d not in SKIP_DIRS]
        for fn in fs:
            full = os.path.join(r, fn)
            rel = os.path.relpath(full, folder).replace("\\", "/")
            if fn.lower().endswith(".rpa"):
                try:
                    idx = rpa_index(full)
                except Exception as e:
                    print("could not read", full, e)
                    continue
                for name, ent in idx.items():
                    if name.lower().endswith(DATA_EXT):
                        out[name] = hashlib.sha1(rpa_read(full, ent)).hexdigest() if hashes else ent[1]
            elif fn.lower().endswith(DATA_EXT):
                out[rel] = hashlib.sha1(_read(full)).hexdigest() if hashes else os.path.getsize(full)
    return out


def _scan_scmk_json(full, folder, uses, replaces):
    # a mod without code: the game's numbers it sets, the pictures it links or edits, its picture pack
    import json
    try:
        data = json.loads(_read(full, "utf-8-sig"))
    except Exception:
        return
    if not isinstance(data, dict):
        return
    nums = data.get("numbers")
    if isinstance(nums, dict):
        uses["store"].update(k for k in nums if k != "switch" and not k.startswith("_"))
    pics = data.get("pictures")
    if pics is True:
        pics = {}
    if isinstance(pics, dict):
        for part in ("link", "edit"):
            if isinstance(pics.get(part), dict):
                uses["file"].update(k for k in pics[part] if not k.startswith("_"))
        sub = str(pics.get("folder", "images")).strip("/")
        pack = os.path.join(folder, "assets", os.path.basename(os.path.normpath(folder)), sub)
        for r, _ds, fs in os.walk(pack):
            for fn in fs:
                if fn.lower().endswith(DATA_EXT):
                    rel = os.path.relpath(os.path.join(r, fn), pack).replace("\\", "/")
                    replaces.add(sub + "/" + rel)


def scan_game_map(text, uses):
    """The kit's own list of game names (SCMK_GAME_MAP in scmk_10_gamemap.rpy), added to uses."""
    import ast
    m = re.search(r"^\s*SCMK_GAME_MAP\s*=\s*(\{.*?^\s*\})\s*$", text, re.M | re.S)
    if not m:
        return False
    names = ast.literal_eval(m.group(1))
    for name in names.get("function", {}):
        if "." in name:
            uses["hook"].add(name)
        else:
            uses["store"].add(name)
    uses["store"].update(names.get("store", {}))
    uses["label"].update(names.get("label", {}))
    uses["screen"].update(names.get("screen", {}))
    uses["file"].update(names.get("file", {}))
    return True


def scan_mod(folder):
    """What a mod uses: hooks, labels, replay ids, file names, images and screens by name; and the game files it
    replaces. Reads its .rpy files and its scmk.json. For the kit itself, its list of game names too."""
    uses = {"hook": set(), "label": set(), "replay": set(), "file": set(), "store": set(), "image": set(),
            "screen": set()}
    replaces = set()
    for r, ds, fs in os.walk(folder):
        ds[:] = [d for d in ds if d not in SKIP_DIRS and d != ".git"]
        for fn in fs:
            full = os.path.join(r, fn)
            rel = os.path.relpath(full, folder).replace("\\", "/")
            if fn.endswith(".rpy"):
                t = _read(full, "utf-8-sig")
                if fn == "scmk_10_gamemap.rpy" and scan_game_map(t, uses):
                    continue
                # comments hold examples, and code switched off: only what runs counts
                t = "\n".join(l for l in t.splitlines() if not l.lstrip().startswith("#"))
                for owner, attr in re.findall(r"\.wrap\(\s*([A-Za-z_][\w.]*)\s*,\s*[\"'](\w+)[\"']", t):
                    if owner.startswith("renpy.store."):
                        owner = owner[len("renpy.store."):]
                    if owner in ("store", "renpy.store"):
                        uses["store"].add(attr)
                    else:
                        uses["hook"].add(owner + "." + attr)
                uses["label"].update(re.findall(r"^\s*(?:call|jump)\s+([A-Za-z_][\w.]*)", t, re.M))
                uses["label"].update(re.findall(r"has_label\(\s*[\"']([\w.]+)[\"']", t))
                uses["replay"].update(re.findall(r"has_replay\(\s*[\"'](\w+)[\"']", t))
                uses["replay"].update(re.findall(r"gallery_redirect\(\s*[\"'](\w+)[\"']", t))
                uses["image"].update(re.findall(r"(?:replace|restore)_image\(\s*[\"']([\w .-]+)[\"']", t))
                uses["screen"].update(re.findall(r"(?:attach|replace)_screen\(\s*[\"'](\w+)[\"']", t))
                uses["file"].update(f for f in re.findall(r"(?:swap_file|edit_picture)\(\s*[\"']([^\"']+)[\"']", t)
                                    if "{" not in f)
                uses["file"].update(f for f in re.findall(r"[\"']((?:images|audio|sound|music|gui)/[^\"']+\.\w+)[\"']", t)
                                    if "{" not in f)
            elif fn == "scmk.json":
                _scan_scmk_json(full, folder, uses, replaces)
            elif fn.lower().endswith(DATA_EXT) and rel.split("/")[0] in ("images", "audio", "sound", "music", "gui"):
                replaces.add(rel)
    return uses, replaces


def diff(a, b):
    return sorted(set(b) - set(a)), sorted(set(a) - set(b))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--old", required=True)
    p.add_argument("--new", required=True)
    p.add_argument("--mod", action="append", default=[])
    p.add_argument("--out")
    p.add_argument("--no-hash", action="store_true", help="compare files by size only (faster)")
    a = p.parse_args()

    lines = []
    w = lines.append
    old_g, new_g = game_dir(a.old), game_dir(a.new)
    print("reading scripts ...")
    old_s, _, n_old = scan_sources(old_g)
    new_s, new_text, n_new = scan_sources(new_g)
    if not n_old or not n_new:
        raise SystemExit("no .rpy scripts in {} or {}: use extracted game folders".format(old_g, new_g))
    print("reading game files ...")
    old_f = scan_files(old_g, not a.no_hash)
    new_f = scan_files(new_g, not a.no_hash)

    w("SC Mod Kit update check")
    w("old: {} ({} scripts, {} files)".format(a.old, n_old, len(old_f)))
    w("new: {} ({} scripts, {} files)".format(a.new, n_new, len(new_f)))
    for kind in ("label", "screen", "class", "function", "define", "default", "image", "transform"):
        added, removed = diff(old_s[kind], new_s[kind])
        w("")
        w("== {}: {} added, {} removed".format("classes" if kind == "class" else kind + "s", len(added), len(removed)))
        for x in removed:
            w("  - " + x)
        for x in added:
            w("  + " + x)
    added, removed = diff(old_f, new_f)
    changed = sorted(n for n in set(old_f) & set(new_f) if old_f[n] != new_f[n])
    w("")
    w("== game files: {} added, {} removed, {} changed".format(len(added), len(removed), len(changed)))
    for x in removed:
        w("  - " + x)
    for x in changed:
        w("  ~ " + x)
    for x in added:
        w("  + " + x)

    known_fn = new_s["function"] | new_s["class"] | new_s["define"] | new_s["default"] | new_s["transform"]

    def in_store(name):
        # a define, default, function, class or transform; a value set in init python; or a module of the game's
        if name in known_fn:
            return True
        if re.search(r"^[ \t]*\$?[ \t]*" + re.escape(name) + r"[ \t]*=[^=]", new_text, re.M):
            return True
        return any(os.path.isfile(os.path.join(new_g, name + ext)) for ext in (".rpe.py", ".py", ".rpe"))
    for m in a.mod:
        uses, replaces = scan_mod(m)
        w("")
        w("==== mod {}".format(m))
        problems = 0
        for h in sorted(uses["hook"]):
            owner, attr = h.rsplit(".", 1)
            if owner.split(".")[0] in ("renpy", "_SCMK_IM"):
                continue                    # Ren'Py's own functions, not the game's
            if not has_method(new_s, owner.split(".")[-1], attr):
                w("  hooked function not in the new game: " + h)
                problems += 1
        for s in sorted(uses["store"]):
            if not in_store(s):
                w("  hooked store name not in the new game: " + s)
                problems += 1
        for l in sorted(uses["label"]):
            if l not in new_s["label"] and not l.startswith(".") and l in old_s["label"]:
                w("  label not in the new game: " + l)
                problems += 1
        for name in sorted(uses["image"]):
            if name in old_s["image"] and name not in new_s["image"]:
                w("  image it replaces is not in the new game: " + name)
                problems += 1
        for name in sorted(uses["screen"]):
            if name in old_s["screen"] and name not in new_s["screen"]:
                w("  screen it attaches to or replaces is not in the new game: " + name)
                problems += 1
        for rid in sorted(uses["replay"]):
            if not re.search(r"[\"']id[\"']\s*:\s*[\"']{}[\"']".format(re.escape(rid)), new_text):
                w("  gallery entry not found in the new game's scripts: " + rid
                  + " (fine if it only exists in another build)")
        for f in sorted(uses["file"]):
            if f in old_f and f not in new_f:
                w("  file it names is gone: " + f)
                problems += 1
            elif f in old_f and f in changed:
                w("  file it names changed: " + f)
        for f in sorted(replaces):
            if f in changed:
                w("  replaced picture changed in the new game, check your version still fits: " + f)
                problems += 1
            elif f in old_f and f not in new_f:
                w("  replaced file no longer used by the new game: " + f)
                problems += 1
        w("  {} thing(s) to fix or check".format(problems) if problems else "  nothing it uses was removed")

    text = "\n".join(lines) + "\n"
    if a.out:
        with open(a.out, "w", encoding="utf-8") as f:
            f.write(text)
        print("wrote", a.out)
    else:
        sys.stdout.write(text)


if __name__ == "__main__":
    main()
