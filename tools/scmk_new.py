"""SC Mod Kit new-mod generator: makes your mod from a template, with every name already renamed.

    python -I scmk_new.py <YourModId> [--from MyMod|MyPictures|MyTweak|MyTranslation|MyAddon|
                                             NoCodePictures|NoCodeBalance|NoCodeRules]
                          [--name "Your Mod Name"] [--author "you"] [--out <folder>]

- <YourModId>: letters, digits, _ and -, no spaces. It becomes the folder name and the id in scmk.register.
- --from: which template (default MyMod). The NoCode ones need no code at all. See docs/START_HERE.md.
- --name: the name players see (default: the id with spaces, "LewdBell" -> "Lewd Bell").
- --out: where to make the mod folder (default: the current folder).

What it renames: the folder, the id, the shown name, the author, the code prefix (mymod_ -> yourmodid_,
MYMOD -> YOURMODID), file names, assets/<id>/ and translation/<lang>/mod_<id>.json. It never overwrites a
folder that exists. Then: put it in the game's mods folder, tick it with SC Mod Kit, and press Options.
"""
import argparse
import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TEMPLATES = os.path.normpath(os.path.join(HERE, "..", "template"))

# template id -> (shown name, code prefix, handle)
KNOWN = {
    "MyMod": ("My Mod", "mymod", "MYMOD"),
    "MyPictures": ("My Pictures", "mypictures", "MYPICS"),
    "MyTweak": ("My Tweak", "mytweak", "MYTWEAK"),
    "MyTranslation": ("My Translation", "mytranslation", "MYTRANS"),
    "MyAddon": ("My Add-on", "myaddon", "MYADDON"),
    # no code: only scmk.json (docs/nocode/)
    "NoCodePictures": ("No Code Pictures", "nocodepictures", "NOCODEPICTURES"),
    "NoCodeBalance": ("No Code Balance", "nocodebalance", "NOCODEBALANCE"),
    "NoCodeRules": ("No Code Rules", "nocoderules", "NOCODERULES"),
}
TEXT_EXT = (".rpy", ".json", ".txt", ".md")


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


def spaced(mod_id):
    return re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", mod_id).replace("_", " ").replace("-", " ").strip()


def make_mod(template, mod_id, name=None, author="you", out="."):
    """Makes the mod folder. Returns (folder, [files made], [files where an old name is left]).
    A wrong id or an existing folder raises ValueError (its text is for people)."""
    if not re.match(r"^[A-Za-z][A-Za-z0-9_\-]*$", mod_id or ""):
        raise ValueError("the id must start with a letter and use only letters, digits, _ and - (no spaces): " + str(mod_id))
    if mod_id in KNOWN:
        raise ValueError("pick your own id, not a template's")
    if template not in KNOWN:
        raise ValueError("no template named " + str(template))
    old_name, old_prefix, old_handle = KNOWN[template]
    new_name = name or spaced(mod_id)
    new_prefix = re.sub(r"[^a-z0-9_]", "_", mod_id.lower())
    new_handle = new_prefix.upper()
    src = os.path.join(TEMPLATES, template)
    dst = os.path.join(os.path.abspath(out), mod_id)
    if not os.path.isdir(src):
        raise ValueError("template not found: " + src)
    if os.path.exists(dst):
        raise ValueError("already exists, not overwritten: " + dst)

    def rename(text):
        # longest and most specific first
        text = text.replace(template, mod_id)
        text = text.replace(old_handle, new_handle)
        text = text.replace(old_prefix, new_prefix)
        text = text.replace(old_name, new_name)
        return text

    made = []
    for root, dirs, files in os.walk(src):
        dirs[:] = sorted(d for d in dirs if d not in ("__pycache__", ".git"))
        rel_root = os.path.relpath(root, src)
        out_root = os.path.join(dst, *[rename(part) for part in rel_root.split(os.sep) if part != "."])
        os.makedirs(out_root, exist_ok=True)
        for fn in sorted(files):
            if fn.endswith(".rpyc"):
                continue
            src_f = os.path.join(root, fn)
            dst_f = os.path.join(out_root, rename(fn))
            if fn.lower().endswith(TEXT_EXT):
                text = _read(src_f, "utf-8")
                text = rename(text)
                if fn == "mod.json":
                    text = re.sub(r'("author"\s*:\s*")[^"]*(")', r"\g<1>{}\g<2>".format(author.replace('"', "'")), text)
                elif fn == "README.txt":
                    text = re.sub(r"\bby you\b", "by " + author, text, count=1)
                with open(dst_f, "w", encoding="utf-8", newline="\n") as f:
                    f.write(text)
            else:
                shutil.copy2(src_f, dst_f)
            made.append(os.path.relpath(dst_f, dst))

    left = []
    for rel in made:
        full = os.path.join(dst, rel)
        if rel.lower().endswith(TEXT_EXT):
            t = _read(full, "utf-8")
            for old in (template, old_handle, old_prefix + "_"):
                if old in t:
                    left.append("{}: {}".format(rel, old))
    return dst, made, left


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("mod_id")
    p.add_argument("--from", dest="template", default="MyMod", choices=sorted(KNOWN))
    p.add_argument("--name")
    p.add_argument("--author", default="you")
    p.add_argument("--out", default=".")
    a = p.parse_args()
    try:
        dst, made, left = make_mod(a.template, a.mod_id, a.name, a.author, a.out)
    except ValueError as e:
        raise SystemExit(str(e))
    new_prefix = re.sub(r"[^a-z0-9_]", "_", a.mod_id.lower())
    print("made {} from template {}:".format(dst, a.template))
    for rel in sorted(made):
        print("  " + rel)
    print("id {}, name \"{}\", code prefix {}_ / {}, author {}".format(a.mod_id, a.name or spaced(a.mod_id), new_prefix,
                                                                 new_prefix.upper(), a.author))
    if left:
        print("check these, an old name is still in them:")
        for x in left:
            print("  " + x)
    print("next: write what it does in README.txt, put the folder in the game's mods folder, tick it with SC Mod Kit,")
    print("      and test it: python -I tools/scmk_test/scmk_test.py --game <game> --work <temp> --mod \"{}\"".format(dst))


if __name__ == "__main__":
    main()
