"""SC Mod Kit reference builder: writes docs/reference/API_REFERENCE.md from the kit's own files.

    python -I tools/scmk_docs.py            write the reference
    python -I tools/scmk_docs.py --check    only check: exit 1 if the reference is out of date or
                                            a public method has no note

Every public part of the kit has a note next to its code in SCModKit/*.rpy:

    ## api-section: Hooks                   (once per file: the heading its notes go under)
    ## api: MOD.wrap(owner, attr, fn, before=None, after=None) -> bool
    ## Hooks a game function. ...           (Markdown, as many lines as needed)
    ## api-skip: page.visible               (parts only the kit's window uses: no note needed)

So the reference always matches the code. The check also finds public methods (on the mod handle,
the kit, a settings page, a lock, scmk.game, scmk.ui) that have no note.
"""
import argparse
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.normpath(os.path.join(HERE, ".."))
KIT = os.path.join(REPO, "SCModKit")
OUT = os.path.join(REPO, "docs", "reference", "API_REFERENCE.md")

# the kit's classes and the name modders use for them
PREFIX = {"SCMKMod": "MOD", "SCMKKit": "scmk", "SCMKPage": "page", "SCMKLock": "lock",
          "SCMKGame": "scmk.game", "SCMKUI": "scmk.ui", "SCMKEvent": "e"}

HEAD = """# SC Mod Kit reference

Generated from the kit's files by `tools/scmk_docs.py`. Don't edit it by hand: change the `## api:` notes in
`SCModKit/*.rpy` and run the tool again.

Names used below:
- `scmk`: the kit, ready from `init -899`. Check `"scmk" in globals()` first, so your mod still loads without it.
- `MOD`: what `scmk.register(...)` gave you, for example `MYMOD`.
- `page`: what `MOD.settings(...)` gave you.
- `lock`: what `MOD.lock(...)` gave you.
- `e`: the event your function gets from `MOD.on(...)`.

For how to use these together, see the guides in `docs/code/`.
"""


def _read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def kit_files():
    return sorted(os.path.join(KIT, f) for f in os.listdir(KIT) if f.startswith("scmk_") and f.endswith(".rpy"))


def notes(path):
    """(section, [(signature, text)]) of one file."""
    section, out, cur = None, [], None
    for line in _read(path).splitlines():
        s = line.strip()
        m = re.match(r"^## api-section:\s*(.+)$", s)
        if m:
            section = m.group(1).strip()
            continue
        m = re.match(r"^## api:\s*(.+)$", s)
        if m:
            cur = [m.group(1).strip(), []]
            out.append(cur)
            continue
        if s.startswith("## api-skip:"):
            cur = None
            continue
        if cur is not None and s.startswith("##") and not s.startswith("###"):
            cur[1].append(s[2:].strip())
            continue
        cur = None
    return section, [(sig, "\n".join(text).strip()) for sig, text in out]


def public_names(path):
    """{"MOD.wrap", "page.toggle", ...}: public methods and attributes the file adds to the kit's classes."""
    names = set()
    cls = None
    for line in _read(path).splitlines():
        m = re.match(r"^(\s*)class (SCMK\w+)\(", line)
        if m:
            cls = (len(m.group(1)), m.group(2))
            continue
        m = re.match(r"^\s*(SCMK\w+)\.([a-z]\w*)\s*=", line)
        if m and m.group(1) in PREFIX:
            names.add("{}.{}".format(PREFIX[m.group(1)], m.group(2)))
            continue
        if cls is not None:
            ind = len(line) - len(line.lstrip())
            if line.strip() and ind <= cls[0] and not line.lstrip().startswith("#"):
                cls = None
                continue
            m = re.match(r"^\s*def ([a-z]\w*)\(", line)
            if m and cls[1] in PREFIX and ind == cls[0] + 4:
                names.add("{}.{}".format(PREFIX[cls[1]], m.group(1)))
            m = re.match(r"^\s*([a-z]\w*)\s*=\s*staticmethod", line)
            if m and cls[1] in PREFIX:
                names.add("{}.{}".format(PREFIX[cls[1]], m.group(1)))
    return names


def skipped(path):
    """Names marked as the window's own (## api-skip: page.visible, MOD.tab_screen)."""
    out = set()
    for line in _read(path).splitlines():
        m = re.match(r"^\s*## api-skip:\s*(.+)$", line)
        if m:
            out.update(n.strip() for n in m.group(1).split(","))
    return out


def documented(sig):
    m = re.match(r"^([\w.]+?)(?:\(|\s|$)", sig)
    return m.group(1) if m else sig


def build():
    parts, seen, missing = [HEAD], set(), []
    sections = []
    for path in kit_files():
        section, ns = notes(path)
        if ns:
            sections.append((section or os.path.basename(path), os.path.basename(path), ns))
        for sig, _ in ns:
            seen.add(documented(sig))
        seen |= skipped(path)
    for path in kit_files():
        for name in sorted(public_names(path)):
            if name not in seen:
                missing.append("{}: {}".format(os.path.basename(path), name))
    # one part per name, in the order they first come: a part several files share (Motion) is listed once
    merged = []
    for section, fn, ns in sections:
        have = next((m for m in merged if m[0] == section), None)
        if have:
            have[1].append(fn)
            have[2].extend(ns)
        else:
            merged.append((section, [fn], list(ns)))
    parts.append("## Contents\n")
    for section, _, _ in merged:
        anchor = re.sub(r"[^a-z0-9 -]", "", section.lower()).replace(" ", "-")
        parts.append("- [{}](#{})".format(section, anchor))
    parts.append("")
    for section, fns, ns in merged:
        parts.append("## {}\n".format(section))
        parts.append("_From {}._\n".format(", ".join("`SCModKit/{}`".format(fn) for fn in fns)))
        for sig, text in ns:
            parts.append("### `{}`\n".format(sig))
            if text:
                parts.append(text + "\n")
    return "\n".join(parts).rstrip() + "\n", missing


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    text, missing = build()
    for m in missing:
        print("no ## api: note for " + m)
    if a.check:
        cur = _read(OUT) if os.path.isfile(OUT) else ""
        if cur != text:
            print("docs/reference/API_REFERENCE.md is out of date: run python -I tools/scmk_docs.py")
            return 1
        return 1 if missing else 0
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    print("wrote {} ({} lines)".format(os.path.relpath(OUT, REPO), text.count("\n")))
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
