"""Copies the no-code templates (template/NoCode*) into the kit, for the in-game Mod Maker.

    python -I tools/scmk_maker_sync.py           write them into SCModKit/scmk_80_maker.rpy
    python -I tools/scmk_maker_sync.py --check   exit 1 if the kit's copy is out of date

Run it after changing a NoCode template. The self-tests check that the Mod Maker and tools/scmk_new.py
make the same files.
"""
import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.normpath(os.path.join(HERE, ".."))
MAKER = os.path.join(REPO, "SCModKit", "scmk_80_maker.rpy")
TEMPLATES = ("NoCodeRules", "NoCodeBalance", "NoCodePictures")
BEGIN, END = "# SCMK_MAKER_TEMPLATES-BEGIN", "# SCMK_MAKER_TEMPLATES-END"


def templates():
    out = {}
    for tpl in TEMPLATES:
        root = os.path.join(REPO, "template", tpl)
        files = {}
        for r, ds, fs in os.walk(root):
            ds.sort()
            for f in sorted(fs):
                rel = os.path.relpath(os.path.join(r, f), root).replace("\\", "/")
                with open(os.path.join(r, f), encoding="utf-8") as fh:
                    files[rel] = fh.read()
        out[tpl] = files
    return out


def block():
    lines = ["    " + BEGIN, "    SCMK_MAKER_TEMPLATES = {"]
    for tpl, files in templates().items():
        lines.append("        {!r}: {{".format(tpl))
        for rel, text in files.items():
            lines.append("            {!r}: {!r},".format(rel, text))
        lines.append("        },")
    lines += ["    }", "    " + END]
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    with open(MAKER, encoding="utf-8") as f:
        text = f.read()
    i, j = text.index("    " + BEGIN), text.index(END) + len(END)
    new = text[:i] + block() + text[j:]
    if a.check:
        if new != text:
            print("SCModKit/scmk_80_maker.rpy has an old copy of the templates: run python -I tools/scmk_maker_sync.py")
            return 1
        return 0
    with open(MAKER, "w", encoding="utf-8", newline="\n") as f:
        f.write(new)
    print("templates copied into SCModKit/scmk_80_maker.rpy")
    return 0


if __name__ == "__main__":
    sys.exit(main())
