"""SC Mod Kit converter: makes a copy of a mod written without the kit that runs on the kit.

    python -I scmk_convert.py <mod folder> [--id <ModId>] [--prefix <prefix>] [--out <folder>] [--report-only]

It never changes your mod. It writes a converted copy to <mod folder>_kit\\<mod folder name> (or --out), and
CONVERT_REPORT.txt next to it with every change and what is left to do by hand. --report-only writes nothing and
prints the report.

What it converts
- Game functions you patched by hand become kit hooks (MOD.wrap). They then chain with other mods' hooks, an error
  in one switches off only that hook, and the kit lists them for bug reports and update checks. Both usual ways:
    keep = Hero.apply_status          def new(self, status): ... keep(self, status) ...     Hero.apply_status = new
    keep = some_function              def some_function(...): ... keep(...) ...
- Numbers and switches at the top of an init python block (UPPER_CASE = 2, = 0.5, = True) become settings on the
  mod's options page (Modifications > the mod > Options), with your value as the default.
- A new file, <prefix>_00_kit.rpy, registers the mod with the kit and makes that options page. Without the kit the
  mod still loads, without the hooks and the settings, and the player gets one notice.

What it only reports (the report says how to do each with the kit)
- persistent.* values, keys (config.keymap, renpy.Keymap), Ren'Py callbacks (config.*_callbacks), paths to the mods
  folder, texts patched through Translate.get_value, and patches it can't convert safely.

Then: read the report, put the copy in the game's mods folder, tick SC Mod Kit and the mod, and test it. It reads
the init python blocks with Python's own parser (Python 3.8+), and checks the converted ones still parse.
"""
import argparse
import ast
import io
import json
import os
import re
import shutil
import sys

KIT_NEED = ">=0.5.4"
HEADER_RE = re.compile(r"^(\s*)init(?:\s+(-?\d+))?\s+python(?:\s+early)?(?:\s+(in)\s+\w+)?\s*:\s*(?:#.*)?$")
CONST_RE = re.compile(r"^[A-Z][A-Z0-9_]*$")
ID_RE = re.compile(r"^[A-Za-z0-9_\-]+$")

# what the converter only reports: (pattern, what it is, how to do it with the kit)
REPORTS = [
    (re.compile(r"\bpersistent\.(?!_)\w+"), "a persistent value",
     "Settings the player changes: a row on the options page (page.toggle/slider/choice) and MOD.get(key). Data that "
     "belongs to one save: MOD.save_get / MOD.save_set (never breaks a save when the mod is removed)."),
    (re.compile(r"config\.keymap|renpy\.Keymap|config\.underlay"), "a key",
     "MOD.key(name, default, action, label): the player sees it on the kit's Keys page, can change it, and two mods "
     "never take the same key."),
    (re.compile(r"config\.\w*callbacks\b"), "a Ren'Py callback",
     "MOD.every_interaction(fn) for interact callbacks, MOD.on(event, fn) for game events (docs/code/EVENTS.md). The "
     "kit guards them: an error switches off only that one."),
    (re.compile(r"config\.basedir|[\"']mods[/\\\\]"), "a path to the mods folder",
     "MOD.asset(rel), MOD.folder, MOD.loadable(path), MOD.image(path): they find your files wherever the player put "
     "the mod."),
    (re.compile(r"\bTranslate\.get_value\b"), "texts through Translate.get_value",
     "MOD.add_text({lang: {key: text}}) / MOD.text(key) for your own texts, MOD.game_texts(...) for texts the game "
     "looks up, translation/<lang>/mod_<id>.json for files (docs/code/API.md)."),
]


def _read(path):
    with io.open(path, encoding="utf-8-sig", newline="") as f:
        return f.read()


def _write(path, text):
    with io.open(path, "w", encoding="utf-8", newline="") as f:
        f.write(text)


def _eol(text):
    return "\r\n" if "\r\n" in text else "\n"


class Block(object):
    """One 'init python' block of an .rpy file."""

    def __init__(self, path, header, start, end, base, code, priority):
        self.path, self.header, self.start, self.end = path, header, start, end
        self.base, self.code, self.priority = base, code, priority
        self.tree = None
        self.error = None

    def file_index(self, lineno):
        # ast line (1-based in the block's code) -> index in the file's lines
        return self.start + lineno - 1


def python_blocks(path, lines):
    """The 'init [N] python:' blocks of a file (not 'in namespace' ones), parsed."""
    out, i = [], 0
    while i < len(lines):
        m = HEADER_RE.match(lines[i].rstrip("\r\n"))
        if not m or m.group(3):
            i += 1
            continue
        ind = len(m.group(1))
        j = i + 1
        while j < len(lines):
            s = lines[j].rstrip("\r\n")
            if s.strip() and not s.lstrip().startswith("#") and len(s) - len(s.lstrip()) <= ind:
                break
            j += 1
        k = j
        while k > i + 1 and (not lines[k - 1].strip() or lines[k - 1].lstrip().startswith("#")):
            k -= 1
        body = [l.rstrip("\r\n") for l in lines[i + 1:k]]
        code_lines = [l for l in body if l.strip() and not l.lstrip().startswith("#")]
        base = min((len(l) - len(l.lstrip()) for l in code_lines), default=0)
        code = "\n".join("" if (not l.strip() or l.lstrip().startswith("#")) else l[base:] for l in body)
        b = Block(path, i, i + 1, k, base, code, int(m.group(2) or 0))
        try:
            b.tree = ast.parse(code)
        except SyntaxError as e:
            b.error = "line {}: {}".format(b.file_index(e.lineno or 1) + 1, e.msg)
        out.append(b)
        i = j
    return out


def flat_statements(body):
    """Statements of a block, also inside if/try/with/for (not inside functions or classes)."""
    for st in body:
        yield st, body
        for field in ("body", "orelse", "finalbody"):
            if isinstance(st, (ast.If, ast.For, ast.While, ast.With, ast.Try)) and getattr(st, field, None):
                for x in flat_statements(getattr(st, field)):
                    yield x
        for h in getattr(st, "handlers", []) or []:
            for x in flat_statements(h.body):
                yield x


def name_uses(tree):
    """[(name, lineno, inside a function, is a store)] of every Name in the tree."""
    out = []

    def walk(node, in_fn):
        for child in ast.iter_child_nodes(node):
            fn = in_fn or isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda))
            if isinstance(child, ast.Name):
                out.append((child.id, child.lineno, in_fn, isinstance(child.ctx, ast.Store)))
            walk(child, fn)
    walk(tree, False)
    return out


def _src(block, node):
    return ast.get_source_segment(block.code, node) or ""


def _humanize(name, prefix_words):
    words = name.lower().split("_")
    while len(words) > 1 and words[0] in prefix_words:
        words = words[1:]
    return " ".join(words).capitalize()


def _literal(node):
    """The value of a number or True/False literal, or None."""
    if isinstance(node, ast.Constant) and isinstance(node.value, (bool, int, float)):
        return node.value
    if (isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub) and isinstance(node.operand, ast.Constant)
            and isinstance(node.operand.value, (int, float)) and not isinstance(node.operand.value, bool)):
        return -node.operand.value
    return None


def _slider_range(v):
    """(lo, hi, step) around a default: a guess, the report says to check it."""
    if isinstance(v, float):
        lo, hi = min(0.0, 2 * v), max(1.0, 2 * v, -v)
        want = (hi - lo) / 40.0
        step = next((x for x in (0.01, 0.02, 0.05, 0.1, 0.2, 0.5, 1.0) if x >= want), 1.0)
        return round(lo, 2), round(hi, 2), step
    if v >= 0:
        return 0, max(10, 4 * v), 1
    return 4 * v, max(0, -v), 1


class Converter(object):
    def __init__(self, folder, mod_id=None, prefix=None):
        self.folder = os.path.abspath(folder)
        self.folder_name = os.path.basename(self.folder.rstrip("\\/"))
        self.meta = {}
        mj = os.path.join(self.folder, "mod.json")
        if os.path.isfile(mj):
            try:
                self.meta = json.loads(_read(mj))
            except ValueError:
                self.meta = {}
        # the id: given, or the mod's name without spaces ("Raise Arms" -> RaiseArms), or the folder's name
        # (the kit finds the folder by the script's path, so they don't have to match)
        guess = re.sub(r"[^A-Za-z0-9_\-]", "", str(self.meta.get("name") or ""))
        self.mod_id = mod_id or guess or re.sub(r"[^A-Za-z0-9_\-]", "_", self.folder_name)
        if not ID_RE.match(self.mod_id):
            raise ValueError("the mod id {!r} may only use letters, digits, _ and - (give one with --id)".format(self.mod_id))
        self.prefix = prefix or re.sub(r"[^a-z0-9_]", "_", self.mod_id.lower())
        if not re.match(r"^[a-z_][a-z0-9_]*$", self.prefix):
            raise ValueError("the prefix {!r} must be lowercase letters, digits and _ (give one with --prefix)".format(self.prefix))
        self.M = self.prefix.upper()
        self.K = self.M + "_KIT"
        self.files = {}           # rel path -> {"text", "lines", "blocks"}
        self.edits = {}           # rel path -> {index: [new lines]} (replaces that line)
        self.inserts = {}         # rel path -> {index: [lines]} (after that line)
        self.converted = []       # report lines
        self.manual = []          # (where, what, how)
        self.settings = []        # dicts for the options page
        self.notes = []

    # ---------------------------------------------------------------- reading
    def load(self):
        for r, ds, fs in os.walk(self.folder):
            ds[:] = sorted(d for d in ds if not d.startswith("."))
            for fn in sorted(fs):
                if not fn.endswith(".rpy"):
                    continue
                full = os.path.join(r, fn)
                rel = os.path.relpath(full, self.folder)
                text = _read(full)
                lines = text.splitlines(True)
                self.files[rel] = {"text": text, "lines": lines, "blocks": python_blocks(rel, lines)}
        compiled = []
        for r, ds, fs in os.walk(self.folder):
            for fn in fs:
                if fn.endswith(".rpyc") and not os.path.isfile(os.path.join(r, fn[:-1])):
                    compiled.append(os.path.relpath(os.path.join(r, fn), self.folder))
        for rel in sorted(compiled):
            self.manual.append((rel, "a compiled script without its .rpy", "Only .rpy files can be converted: ask its "
                                "author for the source, or leave it as it is."))
        all_text = "\n".join(f["text"] for f in self.files.values())
        for name in (self.M, self.K, self.prefix + "_setting", self.prefix + "_apply", self.prefix + "_options",
                     self.prefix + "_00_kit"):
            if re.search(r"\b{}\b".format(re.escape(name)), all_text):
                raise ValueError("the mod already uses the name {} (give another prefix with --prefix)".format(name))
        for rel, f in self.files.items():
            for b in f["blocks"]:
                if b.error:
                    self.manual.append(((rel, [b.header]), "an init python block Python can't read "
                                        "({})".format(b.error), "Left as it is. Fix it, then run the converter again."))

    def _blocks(self):
        for rel, f in sorted(self.files.items()):
            for b in f["blocks"]:
                if b.tree is not None:
                    yield rel, b

    # ---------------------------------------------------------------- edits
    def _replace(self, rel, index, new_lines):
        self.edits.setdefault(rel, {})[index] = new_lines

    def _insert_after(self, rel, index, new_lines):
        self.inserts.setdefault(rel, {}).setdefault(index, []).extend(new_lines)

    def _line(self, rel, index):
        return self.files[rel]["lines"][index]

    def _set_line(self, rel, index, text):
        # change a line that may already have been changed
        eol = _eol(self._line(rel, index)) if self._line(rel, index).endswith(("\n", "\r")) else ""
        self._replace(rel, index, [text.rstrip("\r\n") + eol])

    def _current(self, rel, index):
        e = self.edits.get(rel, {}).get(index)
        return e[0] if e else self._line(rel, index)

    def _remove_statement(self, rel, block, node, parent_body, why):
        # a one-line statement goes; an otherwise empty if/else gets a pass
        i = block.file_index(node.lineno)
        line = self._line(rel, i)
        ind = line[:len(line) - len(line.lstrip())]
        keep = "pass  # " + why if len(parent_body) == 1 else "# " + why
        self._set_line(rel, i, ind + keep)

    # ---------------------------------------------------------------- hooks
    def convert_hooks(self):
        uses = {}            # name -> [(rel, lineno in file, in_fn, store)]
        defs_by_name = {}
        for rel, b in self._blocks():
            for name, ln, in_fn, store in name_uses(b.tree):
                uses.setdefault(name, []).append((rel, b.file_index(ln), in_fn, store))
            for st, _ in flat_statements(b.tree.body):
                if isinstance(st, ast.FunctionDef):
                    defs_by_name.setdefault(st.name, []).append((rel, b, st))
        for rel, b in self._blocks():
            stmts = list(flat_statements(b.tree.body))
            saves = {}
            for st, parent in stmts:
                if (isinstance(st, ast.Assign) and len(st.targets) == 1 and isinstance(st.targets[0], ast.Name)
                        and isinstance(st.value, (ast.Attribute, ast.Name))):
                    saves.setdefault(st.targets[0].id, []).append((st, parent, _src(b, st.value)))
            defs = {st.name: st for st, _ in stmts if isinstance(st, ast.FunctionDef)}
            done = set()
            # 1. methods: keep = Owner.attr / def new(...) / Owner.attr = new
            for st, parent in stmts:
                if not (isinstance(st, ast.Assign) and len(st.targets) == 1 and isinstance(st.targets[0], ast.Attribute)
                        and isinstance(st.value, ast.Name) and st.value.id in defs):
                    continue
                target = _src(b, st.targets[0])
                fn = defs[st.value.id]
                where = (rel, [b.file_index(st.lineno)])
                keep = [(s, sp) for name, lst in saves.items() for s, sp, src in lst if src == target]
                if not keep:
                    if not isinstance(st.targets[0].value, (ast.Name, ast.Attribute)):
                        continue
                    self.manual.append((where, "{} is replaced by {} without keeping the original".format(target, fn.name),
                                        "If it should still run the game's version, make it a hook: "
                                        "MOD.wrap(Owner, \"attr\", fn) with fn(original, ...). If it replaces it on "
                                        "purpose, it can stay."))
                    continue
                save, save_parent = keep[0]
                reason = self._hook_problem(save.targets[0].id, fn, save, st, rel, b, uses)
                if reason:
                    self.manual.append((where, "patch of {} (not converted: {})".format(target, reason),
                                        "Make it a hook by hand: MOD.wrap(Owner, \"attr\", fn), fn(original, ...) "
                                        "calls original(...) where it called the saved function (docs/code/HOOKS.md)."))
                    continue
                owner, attr = target.rsplit(".", 1)
                orig = self._original_name(fn)
                self._hook_body(rel, b, fn, save.targets[0].id, orig, fn.name)
                self._remove_statement(rel, b, save, save_parent, "the kit keeps the original {} (scmk_convert)".format(target))
                i = b.file_index(st.lineno)
                line = self._line(rel, i)
                ind = line[:len(line) - len(line.lstrip())]
                self._set_line(rel, i, '{}if {}: {}.wrap({}, "{}", {})'.format(ind, self.K, self.M, owner, attr, fn.name))
                self.converted.append((where, "{}: a kit hook now, {}({}, ...) gets the original first".format(
                    target, fn.name, orig)))
                done.add(fn.name)
            # 2. the game's functions: keep = some_function / def some_function(...)
            for name, lst in saves.items():
                for save, save_parent, src in lst:
                    if not re.match(r"^[A-Za-z_]\w*$", src) or src not in defs or src in done:
                        continue
                    fn = defs[src]
                    if fn.lineno < save.lineno or len(defs_by_name.get(src, [])) != 1:
                        continue
                    where = (rel, [b.file_index(fn.lineno)])
                    reason = self._hook_problem(name, fn, save, None, rel, b, uses)
                    if reason:
                        self.manual.append((where, "patch of the game's {} (not converted: {})".format(src, reason),
                                            "Make it a hook by hand: MOD.wrap(store, \"{}\", fn), fn(original, ...) "
                                            "(docs/code/HOOKS.md).".format(src)))
                        continue
                    new_name = "{}_{}".format(self.prefix, src.lstrip("_"))
                    if new_name in defs_by_name:
                        new_name += "_hook"
                    orig = self._original_name(fn)
                    self._hook_body(rel, b, fn, name, orig, new_name)
                    self._remove_statement(rel, b, save, save_parent, "the kit keeps the original {} (scmk_convert)".format(src))
                    last = b.file_index(fn.end_lineno)
                    dl = self._line(rel, b.file_index(fn.lineno))
                    ind = dl[:len(dl) - len(dl.lstrip())]
                    eol = _eol(dl)
                    self._insert_after(rel, last, ['{}if {}: {}.wrap(store, "{}", {}){}'.format(
                        ind, self.K, self.M, src, new_name, eol)])
                    self.converted.append((where, "{}: a kit hook now, as {}({}, ...)".format(src, new_name, orig)))
                    done.add(src)

    def _hook_problem(self, saved, fn, save, patch, rel, b, uses):
        lo, hi = b.file_index(fn.lineno), b.file_index(fn.end_lineno)
        save_i = b.file_index(save.lineno)
        if save.lineno != save.end_lineno or (patch is not None and patch.lineno != patch.end_lineno):
            return "it spans several lines"
        for r, i, _, store in uses.get(saved, []):
            if r != rel or (not lo <= i <= hi and i != save_i):
                return "{} is also used outside {} ({}:{})".format(saved, fn.name, r, i + 1)
            if store and i != save_i:
                return "{} is set again".format(saved)
        if patch is not None:
            patch_i = b.file_index(patch.lineno)
            for r, i, in_fn, store in uses.get(fn.name, []):
                if store or (r == rel and (lo <= i <= hi or i == patch_i)):
                    continue
                text = self._line(r, i)
                if re.search(r"\b{}\s*\.\s*\w+\s*=(?!=)".format(re.escape(fn.name)), text):
                    continue          # fn._marker = True
                return "{} is also called directly ({}:{})".format(fn.name, r, i + 1)
        if fn.args.vararg is None and not fn.args.args and not fn.args.posonlyargs and fn.args.kwonlyargs:
            return "its arguments are keyword-only"
        return None

    def _original_name(self, fn):
        names = {n.id for n in ast.walk(fn) if isinstance(n, ast.Name)} | {a.arg for a in ast.walk(fn) if isinstance(a, ast.arg)}
        for cand in ("original", "kit_original", "scmk_original"):
            if cand not in names:
                return cand
        return "scmk_original_fn"

    def _hook_body(self, rel, b, fn, saved, orig, new_name):
        lo, hi = b.file_index(fn.lineno), b.file_index(fn.end_lineno)
        pat = re.compile(r"(?<![\w.]){}\b".format(re.escape(saved)))
        for i in range(lo, hi + 1):
            cur = self._current(rel, i)
            new = pat.sub(orig, cur)
            if i == lo:
                m = re.match(r"^(\s*def\s+){}\s*\(\s*(\)?)".format(re.escape(fn.name)), new)
                if m:
                    first = orig if m.group(2) else orig + ", "
                    new = "{}{}({}{}".format(m.group(1), new_name, first, new[m.end() - len(m.group(2)):])
            if new != cur:
                self._set_line(rel, i, new)

    # ---------------------------------------------------------------- settings
    def convert_settings(self):
        stores, loads = {}, {}
        for rel, b in self._blocks():
            for name, ln, in_fn, store in name_uses(b.tree):
                (stores if store else loads).setdefault(name, []).append((rel, ln, in_fn, b))
        all_text = "\n".join(f["text"] for f in self.files.values())
        prefix_words = set(self.prefix.split("_")) | {w.lower() for w in re.findall(r"[A-Z][a-z]+", self.mod_id)}
        for rel, b in self._blocks():
            lines = self.files[rel]["lines"]
            for st in b.tree.body:
                if not (isinstance(st, ast.Assign) and len(st.targets) == 1 and isinstance(st.targets[0], ast.Name)):
                    continue
                name = st.targets[0].id
                value = _literal(st.value)
                if not CONST_RE.match(name) or value is None or st.lineno != st.end_lineno:
                    continue
                if len(stores.get(name, [])) != 1 or len(re.findall(r"\b{}\s*=(?!=)".format(re.escape(name)), all_text)) != 1:
                    continue
                i = b.file_index(st.lineno)
                line = self._current(rel, i)
                m = re.match(r"^(\s*{}\s*=\s*)(.*?)(\s*#.*)?$".format(re.escape(name)), line.rstrip("\r\n"))
                if not m:
                    continue
                # read when the game starts (outside a function), or only while playing?
                at_start = any(not in_fn for (_, ln, in_fn, _) in loads.get(name, []))
                key = name.lower()
                tip = (m.group(3) or "").strip().lstrip("#").strip() or self._comment_above(lines, i)
                self._set_line(rel, i, '{}{}_setting("{}", {}){}'.format(m.group(1), self.prefix, key, m.group(2),
                                                                       m.group(3) or ""))
                self.settings.append({"name": name, "key": key, "value": value, "at_start": at_start,
                                      "label": _humanize(name, prefix_words), "tip": tip,
                                      "where": (rel, [i])})

    @staticmethod
    def _comment_above(lines, i):
        out = []
        j = i - 1
        while j >= 0 and lines[j].strip().startswith("#"):
            out.insert(0, lines[j].strip().lstrip("#").strip())
            j -= 1
        return " ".join(x for x in out if x)

    # ---------------------------------------------------------------- reports
    def find_reports(self):
        # one entry per file and kind, with every line it is on
        setattr_how = "If it puts your function in place of the game's, make it a hook (MOD.wrap, docs/code/HOOKS.md)."
        kinds = REPORTS + [(re.compile(r"\bsetattr\s*\("), "setattr", setattr_how)]
        for rel, f in sorted(self.files.items()):
            found = {}
            for i, line in enumerate(f["lines"]):
                code = line.split("#", 1)[0] if not line.lstrip().startswith("#") else ""
                if not code.strip():
                    continue
                for pat, what, how in kinds:
                    if pat.search(code):
                        found.setdefault(what, (how, code.strip()[:90], []))[2].append(i)
            for pat, what, how in kinds:
                if what in found:
                    how, first, at = found[what]
                    self.manual.append(((rel, at), "{}: {}".format(what, first), how))

    # ---------------------------------------------------------------- output
    def kit_file(self):
        name = self.meta.get("name") or self.mod_id
        ver = str(self.meta.get("version") or "0")
        author = self.meta.get("author")
        eol = "\n"
        reg = 'scmk.register({}, version={}, name={}{}, game=">=0.15", kit="{}")'.format(
            json.dumps(self.mod_id), json.dumps(ver), json.dumps(name),
            ", author={}".format(json.dumps(author)) if author else "", KIT_NEED)
        out = [
            "#" + "=" * 77,
            "# {}_00_kit.rpy  ({}, made by SC Mod Kit's scmk_convert.py)".format(self.prefix, name),
            "#" + "=" * 77,
            "# Registers the mod with SC Mod Kit and makes its options page (Modifications > {} > Options).".format(name),
            "# Without the kit the mod still loads, without its hooks and settings, and the player gets one notice.",
            "",
            "init -899 python:",
            "    {} = \"scmk\" in globals()".format(self.K),
            "    {} = {} if {} else None".format(self.M, reg, self.K),
            "",
            "    def {}_setting(key, default):".format(self.prefix),
            "        # the player's value from the options page, or the mod's own default without the kit",
            "        return {}.get(\"{}_\" + key, default) if {} else default".format(self.M, self.prefix, self.K),
            "",
        ]
        if any(not s["at_start"] for s in self.settings):
            out += [
                "    def {}_apply(name):".format(self.prefix),
                "        # a setting that applies at once: a change goes straight into the mod's own variable",
                "        def apply(value):",
                "            globals()[name] = value",
                "        return apply",
                "",
            ]
        if self.settings:
            out += [
                "    if {}:".format(self.K),
                "        @{}.init".format(self.M),
                "        def {}_options():".format(self.prefix),
                "            page = {}.settings({})".format(self.M, json.dumps(name)),
            ]
            for s in self.settings:
                key = "{}_{}".format(self.prefix, s["key"])
                v = s["value"]
                common = []
                if s["at_start"]:
                    common.append("at_once=False")
                else:
                    common.append("at_once=True")
                    common.append('on_change={}_apply("{}")'.format(self.prefix, s["name"]))
                if s["tip"]:
                    common.append("tip={}".format(json.dumps(s["tip"])))
                if isinstance(v, bool):
                    row = 'page.toggle("{}", {}, default={}, {})'.format(key, json.dumps(s["label"]), v, ", ".join(common))
                else:
                    lo, hi, step = _slider_range(v)
                    fmt = ', fmt="{:.2f}"' if isinstance(v, float) else ""
                    row = 'page.slider("{}", {}, {}, {}, step={}, default={}{}, {})'.format(
                        key, json.dumps(s["label"]), lo, hi, step, v, fmt, ", ".join(common))
                out.append("            " + row)
                s["row"] = row
            out.append("")
        out += [
            "    # without the kit: one notice once the main menu (or a game) is up",
            "    _{}_NOTICE = {{\"shown\": False}}".format(self.M),
            "",
            "    def _{}_no_kit_notice(*args, **kwargs):".format(self.prefix),
            "        if not renpy.get_screen(\"main_menu\") and \"hero\" not in renpy.store.__dict__:",
            "            return",
            "        if not _{}_NOTICE[\"shown\"]:".format(self.M),
            "            _{}_NOTICE[\"shown\"] = True".format(self.M),
            "            renpy.notify({})".format(json.dumps("{} needs SC Mod Kit: install it and tick it in Modifications.".format(name))),
            "",
            "    if not {}:".format(self.K),
            "        config.start_interact_callbacks.append(_{}_no_kit_notice)".format(self.prefix),
            "",
        ]
        return eol.join(out)

    def new_text(self, rel):
        f = self.files[rel]
        edits, inserts = self.edits.get(rel, {}), self.inserts.get(rel, {})
        out = []
        for i, line in enumerate(f["lines"]):
            out.extend(edits.get(i, [line]))
            out.extend(inserts.get(i, []))
        return "".join(out)

    def check_parses(self):
        bad = []
        for rel in self.files:
            if rel not in self.edits and rel not in self.inserts:
                continue
            text = self.new_text(rel)
            before = sum(1 for b in self.files[rel]["blocks"] if b.error)      # broken already: reported, left alone
            errors = [b.error for b in python_blocks(rel, text.splitlines(True)) if b.error]
            if len(errors) > before:
                bad += ["{}: {}".format(rel, e) for e in errors]
        kit = self.kit_file()
        for b in python_blocks("kit", kit.splitlines(True)):
            if b.error:
                bad.append("{}_00_kit.rpy: {}".format(self.prefix, b.error))
        return bad

    def run(self):
        self.load()
        self.convert_hooks()
        self.convert_settings()
        self.find_reports()
        missing = [k for k in ("name", "version", "author") if not self.meta.get(k)]
        if missing:
            self.manual.append(("mod.json", "no " + ", ".join(missing),
                                "Add it: the kit shows the name, version and author on the mod's options page "
                                "and in bug reports."))
        return self.check_parses()

    def _new_index(self, rel, i):
        # a line of the original file -> its line in the converted copy (inserted lines move the ones below)
        return i + sum(len(v) for k, v in self.inserts.get(rel, {}).items() if k < i)

    def _where(self, loc):
        if isinstance(loc, str):
            return loc
        rel, idx = loc
        nums = [str(self._new_index(rel, i) + 1) for i in idx]
        return "{}:{}".format(rel, ",".join(nums[:12]) + (",..." if len(nums) > 12 else ""))

    def report(self):
        name = self.meta.get("name") or self.mod_id
        r = ["SC Mod Kit converter: {} ({})".format(name, self.folder),
             "Line numbers are the converted copy's.", ""]
        r.append("Converted ({}), check each one:".format(len(self.converted)))
        r += ["  {}  {}".format(self._where(w), c) for w, c in self.converted] or ["  (no patched game functions found)"]
        r.append("")
        r.append("Settings on the options page, Modifications > {} > Options ({}):".format(name, len(self.settings)))
        for s in self.settings:
            kind = "switch" if isinstance(s["value"], bool) else "slider {}..{}".format(*_slider_range(s["value"])[:2])
            when = "after a restart (read when the game starts)" if s["at_start"] else "at once"
            r.append("  {}  {}: {}, default {}, applies {}".format(self._where(s["where"]), s["name"], kind, s["value"], when))
        if not self.settings:
            r.append("  (no numbers or switches at the top of an init python block)")
        else:
            r.append("  Check the labels and the ranges in {}_00_kit.rpy: the converter guessed them.".format(self.prefix))
        r.append("")
        r.append("To do by hand ({}):".format(len(self.manual)))
        for where, what, how in self.manual:
            r.append("  {}  {}".format(self._where(where), what))
            r.append("      -> " + how)
        if not self.manual:
            r.append("  (nothing)")
        r += [
            "",
            "Next:",
            "  1. Read the changes above in the copy (search for scmk_convert, {}.wrap and {}_setting).".format(self.M, self.prefix),
            "  2. Put the copy in the game's mods folder instead of the old one, tick SC Mod Kit and the mod, Apply and",
            "     Restart, open Options, and test what the mod does.",
            "  3. Raise the version in mod.json, and say in your post that it needs SC Mod Kit.",
            "  Docs: docs/code/HOOKS.md, docs/code/API.md (the modder download).",
        ]
        return "\n".join(r) + "\n"

    def write(self, out_root):
        dst = os.path.join(out_root, self.folder_name)
        if os.path.exists(out_root):
            raise ValueError("{} already exists: the converter never writes over a folder (give another --out)".format(out_root))
        changed = set(self.edits) | set(self.inserts)

        def ignore(d, names):
            skip = [n for n in names if n.endswith(".rpyc") and os.path.isfile(os.path.join(d, n[:-1]))]
            return skip + [n for n in names if n in ("__pycache__",)]
        shutil.copytree(self.folder, dst, ignore=ignore)
        for rel in changed:
            _write(os.path.join(dst, rel), self.new_text(rel))
        _write(os.path.join(dst, "{}_00_kit.rpy".format(self.prefix)), self.kit_file())
        _write(os.path.join(out_root, "CONVERT_REPORT.txt"), self.report())
        return dst


def convert(folder, out=None, mod_id=None, prefix=None, write=True):
    """Converts; returns (converter, the copy's folder or None). Raises ValueError with a plain message."""
    if not os.path.isdir(folder):
        raise ValueError("no folder {}".format(folder))
    c = Converter(folder, mod_id, prefix)
    bad = c.run()
    if bad:
        raise ValueError("the converted code would not parse, nothing written:\n  " + "\n  ".join(bad))
    if not write:
        return c, None
    out_root = out or os.path.abspath(folder).rstrip("\\/") + "_kit"
    return c, c.write(out_root)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("folder", help="the mod's folder (the one with mod.json)")
    p.add_argument("--id", help="the mod's id for the kit (default: the folder name)")
    p.add_argument("--prefix", help="the code prefix for new names (default: the id in lowercase)")
    p.add_argument("--out", help="where to write the copy (default: <folder>_kit); never an existing folder")
    p.add_argument("--report-only", action="store_true", help="write nothing, print the report")
    a = p.parse_args()
    try:
        c, dst = convert(a.folder, a.out, a.id, a.prefix, write=not a.report_only)
    except ValueError as e:
        raise SystemExit(str(e))
    if dst is None:
        sys.stdout.write(c.report())
        return
    print("converted copy: {}".format(dst))
    print("report:         {}".format(os.path.join(os.path.dirname(dst), "CONVERT_REPORT.txt")))
    print("{} hook(s), {} setting(s), {} thing(s) to do by hand".format(len(c.converted), len(c.settings), len(c.manual)))


if __name__ == "__main__":
    main()
