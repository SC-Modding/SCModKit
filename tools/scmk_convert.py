"""SC Mod Kit converter: makes a copy of a mod written without the kit that runs on the kit.

    python -I scmk_convert.py <mod folder> [--id <ModId>] [--prefix <prefix>] [--out <folder>] [--report-only]

It never changes your mod. It writes a converted copy to <mod folder>_kit\\<mod id> (or --out), and
CONVERT_REPORT.txt next to it with every change and what is left to do by hand. --report-only writes nothing and
prints the report. The copy's folder is named after the mod's id, so its mod.json id is its folder.

What it converts (each change has an id in the report; convert(..., skip={ids}) leaves those as they were)
- Game functions you patched by hand become kit hooks (MOD.wrap). They then chain with other mods' hooks, an error
  in one switches off only that hook, and the kit lists them for bug reports and update checks. Both usual ways:
    keep = Hero.apply_status          def new(self, status): ... keep(self, status) ...     Hero.apply_status = new
    keep = some_function              def some_function(...): ... keep(...) ...
- Numbers and switches at the top of an init python block (UPPER_CASE = 2, = 0.5, = True) become settings on the
  mod's options page (Modifications > the mod > Options), with your value as the default.
- A persistent value the player sets (a plain default, then only your screens' actions write it) becomes a row on that
  page with the same key, so the player's value and your code stay as they are.
- A key made of config.keymap["name"] = [...] and config.underlay.append(renpy.Keymap(name=action)) becomes a kit
  key (MOD.key) on the kit's Keys page.
- config.start_interact_callbacks, after_load_callbacks and label_callbacks (when the second argument is unused)
  become MOD.every_interaction, MOD.on("game_load"), MOD.on("label").
- The mod's own folder name in code (a constant, os.path.join(..., "mods", "<folder>", ...)) becomes
  <prefix>_folder(...), which works under any folder name.
- Plain texts (renpy.notify("..."), text "..." and textbutton "..." in your screens) become <prefix>_t(key, text);
  the copy gets translation/en/mod_<id>.json, so other languages are a file away.
- mod.json becomes format 1: schema_version, id, name, version, author, game, needs {"SCModKit": ">=0.9.20"} (or the
  mod's own range for the kit when it is stricter); the new file's register() says the same version, game and kit.
- A new file, <prefix>_00_kit.rpy, registers the mod with the kit and makes that options page. Without the kit the
  mod still loads with its own values, keys, callbacks and texts, without the hooks and the page, and the player gets
  one notice.

What it only reports (the report says how to do each with the kit)
- persistent values your code writes while playing (data), keys and callbacks of other shapes, other paths to the
  mods folder, texts patched through Translate.get_value, texts with [ ] { } % or f-strings, and patches it can't
  convert safely.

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

KIT_NEED = ">=0.9.20"          # every kit call the converter writes exists there, and mod.json needs are read since
VERSION_RE = re.compile(r"^\d+(\.\d+)*$")


def _vt(v):
    nums = [int(x) for x in re.findall(r"\d+", str(v))]
    while len(nums) > 1 and nums[-1] == 0:
        nums.pop()
    return tuple(nums)


def kit_need(had):
    # the copy's SCModKit need: the mod's own range when it already asks for KIT_NEED's version or newer, else that
    # range with its lower bound raised to KIT_NEED (an upper bound it had is kept)
    parts = [x.strip() for x in str(had or "").split(",") if x.strip()]
    low = _vt(KIT_NEED[2:])
    lows = [_vt(re.sub(r"^(>=|==|>)\s*", "", x)) for x in parts if re.match(r"^(>=|==|>|\d)", x)]
    if lows and max(lows) >= low:
        return ",".join(parts)
    rest = [x for x in parts if not re.match(r"^(>=|==|>|\d)", x)]
    # an upper bound KIT_NEED's version already breaks is dropped: no kit could meet the range
    rest = [x for x in rest if not ((x.startswith("<=") and _vt(x[2:].strip()) < low)
                                    or (x.startswith("<") and not x.startswith("<=") and _vt(x[1:].strip()) <= low))]
    return ",".join([KIT_NEED] + rest)
KINDS = ("hook", "setting", "persistent", "key", "callback", "folder", "text", "mod.json")
HEADER_RE = re.compile(r"^(\s*)init(?:\s+(-?\d+))?\s+python(\s+early)?(?:\s+(in)\s+\w+)?\s*:\s*(?:#.*)?$")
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
        self.early = False

    def file_index(self, lineno):
        # ast line (1-based in the block's code) -> index in the file's lines
        return self.start + lineno - 1


def python_blocks(path, lines):
    """The 'init [N] python:' blocks of a file (not 'in namespace' ones), parsed."""
    out, i = [], 0
    while i < len(lines):
        m = HEADER_RE.match(lines[i].rstrip("\r\n"))
        if not m or m.group(4):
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
        b.early = bool(m.group(3))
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


def _strip_comment(line):
    """The line without its # comment (a # inside a string is kept)."""
    quote = None
    i = 0
    while i < len(line):
        ch = line[i]
        if quote:
            if ch == "\\":
                i += 1
            elif ch == quote:
                quote = None
        elif ch in "\"'":
            quote = ch
        elif ch == "#":
            return line[:i]
        i += 1
    return line


def _blank_strings(code):
    """The code with every string literal's text taken out (so a pattern can't match inside a string)."""
    return re.sub(r'"(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\'', '""', code)


def _persist_name(node):
    """X for the expression persistent.X, else None."""
    if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id == "persistent":
        return node.attr
    return None


def _second_unused(fn):
    """True when a function or lambda takes two or more positional arguments and never uses the second (abnormal)."""
    args = list(getattr(fn.args, "posonlyargs", [])) + list(fn.args.args)
    if len(args) < 2:
        return False
    second = args[1].arg
    body = fn.body if isinstance(fn.body, list) else [fn.body]
    return not any(isinstance(n, ast.Name) and n.id == second for st in body for n in ast.walk(st))


def _outside_functions(tree):
    """Every node of a block's tree that isn't inside a function, lambda or class (what runs at init)."""
    todo = [tree]
    while todo:
        node = todo.pop()
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef)):
                continue
            yield child
            todo.append(child)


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
    def __init__(self, folder, mod_id=None, prefix=None, skip=None):
        self.skip = set(skip or ())   # change ids not to apply (SC Mod Studio's ticks)
        self.changes = []             # every conversion: id, kind, where, plain, before, after, applied
        self._counts = {}
        self.folder = os.path.abspath(folder)
        self.folder_name = os.path.basename(self.folder.rstrip("\\/"))
        self.meta = {}
        mj = os.path.join(self.folder, "mod.json")
        if os.path.isfile(mj):
            try:
                self.meta = json.loads(_read(mj))
            except ValueError:
                self.meta = {}
        # the id: given, or the id the mod's mod.json already has (saves, needs and mod sets match it), or the mod's
        # name without spaces ("Raise Arms" -> RaiseArms), or the folder's name (the kit finds the folder by the
        # script's path, so they don't have to match)
        own = self.meta.get("id") if isinstance(self.meta, dict) else None
        own = own.strip() if isinstance(own, str) and ID_RE.match(own.strip()) else None
        guess = re.sub(r"[^A-Za-z0-9_\-]", "", str(self.meta.get("name") or ""))
        self.mod_id = mod_id or own or guess or re.sub(r"[^A-Za-z0-9_\-]", "_", self.folder_name)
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
        self.psettings = []       # persistent values that became rows (same key)
        self.persist_reasons = {}  # persistent name -> why it stays a report line
        self.persist_writes = {}   # persistent name -> [(rel, index)] written in code
        self.done_lines = set()    # (rel, index) a conversion took care of: not reported
        self.uses = set()          # helpers the copy's code calls: "folder", "text"
        self.copy_folder = None    # the copy's folder name (the id, or the old name when lines can't be rewritten)
        self.texts = {}            # key -> English text, for translation/en/mod_<id>.json
        self.text_keys = {}        # text -> key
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
                     self.prefix + "_00_kit", self.prefix + "_t", self.prefix + "_folder"):
            if re.search(r"\b{}\b".format(re.escape(name)), all_text):
                raise ValueError("the mod already uses the name {} (give another prefix with --prefix)".format(name))
        if "made by SC Mod Kit's scmk_convert.py" in all_text or re.search(r"\bscmk\.register\s*\(", all_text):
            raise ValueError("the mod is already on the kit (it registers with scmk.register): there's nothing to "
                             "convert")
        for rel, f in self.files.items():
            for b in f["blocks"]:
                if b.error:
                    self.manual.append(((rel, [b.header]), "an init python block Python can't read "
                                        "({})".format(b.error), "Left as it is. Fix it, then run the converter again."))
                elif self._before_kit(b):
                    self.manual.append(((rel, [b.header]), "an init python block that runs before the kit's file "
                                        "({}, the converter's helpers come at init -899): left as it is".format(
                                            "python early" if b.early else "init {}".format(b.priority)),
                                        "Give the block a later priority (init 0, or anything above -899) and run the "
                                        "converter again, or do it by hand (docs/code/CONVERT.md)."))
        # the mod's own texts file (the copy's new texts are added to it, never in place of it)
        own = os.path.join(self.folder, "translation", "en", "mod_{}.json".format(self.mod_id))
        if os.path.isfile(own):
            try:
                data = json.loads(_read(own))
            except ValueError:
                raise ValueError("translation/en/mod_{}.json can't be read: fix it first".format(self.mod_id))
            if isinstance(data, dict):
                self.texts.update((str(k), v) for k, v in data.items())

    @staticmethod
    def _before_kit(b):
        # runs before <prefix>_00_kit.rpy (init -899, which sorts after the mod's own files at the same priority)
        return b.early or b.priority <= -899

    def _blocks(self):
        for rel, f in sorted(self.files.items()):
            for b in f["blocks"]:
                if b.tree is not None and not self._before_kit(b):
                    yield rel, b

    # ---------------------------------------------------------------- the change list
    def change(self, kind, where, plain, lines=None, before=None):
        # records one conversion with a stable id ("hook-1": kinds counted in file, then line order) and says
        # whether to make it (its id isn't in skip). lines: (rel, [indexes]) whose text before and after it shows.
        n = self._counts.get(kind, 0) + 1
        self._counts[kind] = n
        cid = "{}-{}".format(kind, n)
        if before is None and lines is not None:
            rel, idx = lines
            before = "".join(self._line(rel, i) for i in sorted(set(idx)))
        rec = {"id": cid, "kind": kind, "where": where, "plain": plain, "before": before or "", "after": None,
               "applied": cid not in self.skip, "_lines": lines}
        self.changes.append(rec)
        return rec["applied"]

    def _fill_after(self):
        for rec in self.changes:
            if rec["after"] is not None:
                continue
            if not rec["applied"]:
                rec["after"] = rec["before"]
                continue
            if rec["_lines"] is None:
                continue
            rel, idx = rec["_lines"]
            edits, inserts = self.edits.get(rel, {}), self.inserts.get(rel, {})
            out = []
            for i in sorted(set(idx)):
                out.extend(edits.get(i, [self._line(rel, i)]))
                out.extend(inserts.get(i, []))
            rec["after"] = "".join(out)

    def manual_items(self):
        # each "do by hand" item with the docs page its advice names (else the converter's page), for SC Mod Studio
        out = []
        for where, what, how in self.manual:
            m = re.search(r"docs/[\w/\-]+\.md", how)
            out.append({"where": self._where(where), "what": what, "how": how,
                        "doc": m.group(0) if m else "docs/code/CONVERT.md"})
        return out

    def public_changes(self):
        # the list without the converter's own bookkeeping, for tools
        return [dict((k, v) for k, v in rec.items() if not k.startswith("_")) for rec in self.changes]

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
                fn_lines = list(range(b.file_index(fn.lineno), b.file_index(fn.end_lineno) + 1))
                plain = "{}: a kit hook now, {}({}, ...) gets the original first".format(target, fn.name, orig)
                if not self.change("hook", where, plain,
                                   (rel, fn_lines + [b.file_index(save.lineno), b.file_index(st.lineno)])):
                    done.add(fn.name)
                    continue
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
                    fn_lines = list(range(b.file_index(fn.lineno), b.file_index(fn.end_lineno) + 1))
                    plain = "{}: a kit hook now, as {}({}, ...)".format(src, new_name, orig)
                    if not self.change("hook", where, plain, (rel, fn_lines + [b.file_index(save.lineno)])):
                        done.add(src)
                        continue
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
                if not self.change("setting", (rel, [i]), "{}: a setting on the options page, default {}".format(
                        name, value), (rel, [i])):
                    continue
                self._set_line(rel, i, '{}{}_setting("{}", {}){}'.format(m.group(1), self.prefix, key, m.group(2),
                                                                       m.group(3) or ""))
                self.settings.append({"name": name, "key": key, "value": value, "at_start": at_start,
                                      "label": _humanize(name, prefix_words), "tip": tip,
                                      "where": (rel, [i])})

    def _screen_lines(self, rel):
        # the indexes of the lines inside "screen" blocks of a file
        out, in_screen = set(), None
        for i, line in enumerate(self.files[rel]["lines"]):
            s = line.rstrip("\r\n")
            m = re.match(r"^(\s*)screen\s+\w+", s)
            if m:
                in_screen = len(m.group(1))
                continue
            if in_screen is not None and s.strip() and len(s) - len(s.lstrip()) <= in_screen:
                in_screen = None
            if in_screen is not None:
                out.add(i)
        return out

    # ---------------------------------------------------------------- persistent values
    PERSIST_DEFAULT_RE = re.compile(r"^\s*default\s+persistent\.([A-Za-z]\w*)\s*=\s*(.+?)\s*(#.*)?$")

    def convert_persistent(self):
        # a persistent value the player sets (a plain default, then only screen actions or nothing write it) becomes
        # a row on the options page with the same key: the player's value and the mod's own code stay as they are
        defaults = {}           # name -> (value, rel, index)
        for rel, f in sorted(self.files.items()):
            for i, line in enumerate(f["lines"]):
                m = self.PERSIST_DEFAULT_RE.match(line.rstrip("\r\n"))
                if m:
                    try:
                        v = _literal(ast.parse(m.group(2), mode="eval").body)
                    except SyntaxError:
                        v = None
                    defaults.setdefault(m.group(1), []).append((v, rel, i))
        init_reads, if_defaults = set(), {}
        for rel, b in self._blocks():
            for st, _ in flat_statements(b.tree.body):
                # if persistent.X is None: persistent.X = <literal>
                if (isinstance(st, ast.If) and not st.orelse and len(st.body) == 1 and isinstance(st.test, ast.Compare)
                        and isinstance(st.test.ops[0], ast.Is) and isinstance(st.test.comparators[0], ast.Constant)
                        and st.test.comparators[0].value is None and _persist_name(st.test.left)
                        and isinstance(st.body[0], ast.Assign) and len(st.body[0].targets) == 1
                        and _persist_name(st.body[0].targets[0]) == _persist_name(st.test.left)):
                    name = _persist_name(st.test.left)
                    if_defaults.setdefault(name, []).append((_literal(st.body[0].value), rel, b.file_index(st.lineno),
                                                             b.file_index(st.body[0].lineno)))
            for node in _outside_functions(b.tree):
                if isinstance(node, ast.Attribute) and isinstance(node.ctx, ast.Load) and _persist_name(node):
                    init_reads.add(node.attr)
        # every write in code: an assignment of any kind (=, +=, //=, ...), a tuple target, setattr, and a screen action
        # (SetField, ToggleField, SetVariable, ToggleVariable) run from code rather than from a screen
        writes = {}
        assign_re = re.compile(r"\bpersistent\.([A-Za-z]\w*)\s*(?:\*\*|//|>>|<<|[-+*/%&|^@])?=(?!=)")
        tuple_re = re.compile(r"(?:^|;)\s*\$?\s*persistent\.([A-Za-z]\w*)\s*,")
        setattr_re = re.compile(r"\bsetattr\s*\(\s*persistent\s*,\s*[\"'](\w+)")
        action_re = re.compile(r"\b(?:SetField|ToggleField)\s*\(\s*persistent\s*,\s*[\"'](\w+)"
                               r"|\b(?:SetVariable|ToggleVariable)\s*\(\s*[\"']persistent\.(\w+)")
        for rel, f in sorted(self.files.items()):
            screens = self._screen_lines(rel)
            for i, line in enumerate(f["lines"]):
                if self.PERSIST_DEFAULT_RE.match(line.rstrip("\r\n")):
                    continue
                code = _strip_comment(line)
                blank = _blank_strings(code)
                names = [m.group(1) for m in assign_re.finditer(blank)] + [m.group(1) for m in tuple_re.finditer(blank)]
                names += [m.group(1) for m in setattr_re.finditer(code)]
                if i not in screens:
                    names += [m.group(1) or m.group(2) for m in action_re.finditer(code)]
                for name in names:
                    writes.setdefault(name, []).append((rel, i))
            for b in f["blocks"]:
                if b.tree is None:
                    continue
                for node in ast.walk(b.tree):
                    targets = (node.targets if isinstance(node, ast.Assign)
                               else [node.target] if isinstance(node, (ast.AugAssign, ast.AnnAssign)) else [])
                    todo = list(targets)
                    while todo:
                        t = todo.pop()
                        if isinstance(t, (ast.Tuple, ast.List)):
                            todo.extend(t.elts)
                        elif isinstance(t, ast.Starred):
                            todo.append(t.value)
                        elif _persist_name(t):
                            writes.setdefault(t.attr, []).append((rel, b.file_index(t.lineno)))
        self.persist_writes = writes
        prefix_words = set(self.prefix.split("_")) | {w.lower() for w in re.findall(r"[A-Z][a-z]+", self.mod_id)}
        self.persist_reasons = {}
        for name in sorted(set(defaults) | set(if_defaults)):
            found = defaults.get(name, []) + [(v, rel, i) for v, rel, i, _ in if_defaults.get(name, [])]
            own = set((rel, j) for _, rel, _, j in if_defaults.get(name, []))
            other = [w for w in writes.get(name, []) if w not in own]
            if len(found) != 1 or found[0][0] is None:
                self.persist_reasons[name] = "no single plain default (a number or True/False)"
                continue
            if other:
                self.persist_reasons[name] = "written while playing: data, not a setting"
                continue
            value, rel, i = found[0]
            label = _humanize(name, prefix_words)
            common = "at_once={}".format(name not in init_reads)
            if isinstance(value, bool):
                row = 'page.toggle("{}", {}, default={}, {})'.format(name, json.dumps(label), value, common)
            else:
                lo, hi, step = _slider_range(value)
                fmt = ', fmt="{:.2f}"' if isinstance(value, float) else ""
                row = 'page.slider("{}", {}, {}, {}, step={}, default={}{}, {})'.format(
                    name, json.dumps(label), lo, hi, step, value, fmt, common)
            if not self.change("persistent", (rel, [i]), "persistent.{}: a setting on the options page (same key, the "
                               "player's value kept), default {}".format(name, value), (rel, [i])):
                self.persist_reasons[name] = "skipped: left as it was"
                continue
            self.changes[-1]["after"] = row
            self.psettings.append({"name": name, "row": row, "where": (rel, [i])})

    # ---------------------------------------------------------------- keys and callbacks
    def _one_line_statements(self):
        # (rel, block, statement) of init python, outside functions and loops (a lambda made in a loop would call
        # the loop's last value), alone on its own line (anything else on the line would be lost or not parse)
        def walk(body):
            for st in body:
                yield st
                if isinstance(st, (ast.If, ast.With, ast.Try)):
                    for field in ("body", "orelse", "finalbody"):
                        for x in walk(getattr(st, field, None) or []):
                            yield x
                    for h in getattr(st, "handlers", []) or []:
                        for x in walk(h.body):
                            yield x
        for rel, b in self._blocks():
            for st in walk(b.tree.body):
                if st.lineno != st.end_lineno:
                    continue
                line = self._line(rel, b.file_index(st.lineno)).rstrip("\r\n")
                start, end = b.base + st.col_offset, b.base + st.end_col_offset
                if line[:start].strip() or _strip_comment(line[end:]).strip():
                    continue
                yield rel, b, st

    def _named_elsewhere(self, pattern, skip):
        # is the pattern found in the code (not comments) of any line of the mod but those in skip?
        for rel, f in self.files.items():
            for i, line in enumerate(f["lines"]):
                if (rel, i) not in skip and re.search(pattern, _strip_comment(line)):
                    return True
        return False

    def _prefix_words(self):
        return set(self.prefix.split("_")) | {w.lower() for w in re.findall(r"[A-Z][a-z]+", self.mod_id)}

    def _guarded_line(self, rel, i, kit_code=None):
        # "<kit code> if <M>_KIT else <the line>", or "if not <M>_KIT: <the line>" without kit code
        line = self._line(rel, i)
        ind = line[:len(line) - len(line.lstrip())]
        old = line.strip()
        new = "{}{} if {} else {}".format(ind, kit_code, self.K, old) if kit_code else "{}if not {}: {}".format(ind, self.K, old)
        self._set_line(rel, i, new)
        self.done_lines.add((rel, i))

    def convert_keys(self):
        # config.keymap["N"] = ["K_x", ...] and config.underlay.append(renpy.Keymap(N=<action>)): a kit key
        entries, keymaps = {}, {}
        for rel, b, st in self._one_line_statements():
            if (isinstance(st, ast.Assign) and len(st.targets) == 1 and isinstance(st.targets[0], ast.Subscript)
                    and _src(b, st.targets[0].value) == "config.keymap" and isinstance(st.value, ast.List)
                    and st.value.elts and all(isinstance(e, ast.Constant) and isinstance(e.value, str) for e in st.value.elts)):
                sl = st.targets[0].slice
                sl = getattr(sl, "value", sl) if not isinstance(sl, ast.Constant) else sl
                if isinstance(sl, ast.Constant) and isinstance(sl.value, str):
                    entries.setdefault(sl.value, []).append((rel, b.file_index(st.lineno), st.value.elts[0].value,
                                                             len(st.value.elts)))
            if (isinstance(st, ast.Expr) and isinstance(st.value, ast.Call) and _src(b, st.value.func) == "config.underlay.append"
                    and len(st.value.args) == 1 and isinstance(st.value.args[0], ast.Call)
                    and _src(b, st.value.args[0].func) == "renpy.Keymap" and len(st.value.args[0].keywords) == 1
                    and not st.value.args[0].args and st.value.args[0].keywords[0].arg):
                kw = st.value.args[0].keywords[0]
                keymaps.setdefault(kw.arg, []).append((rel, b.file_index(st.lineno), _src(b, kw.value)))
        for name in sorted(set(entries) & set(keymaps)):
            if len(entries[name]) != 1 or len(keymaps[name]) != 1:
                continue
            (erel, ei, default, count), (krel, ki, action) = entries[name][0], keymaps[name][0]
            # one key only (a kit key has one), and the name used nowhere else (a screen's key statement needs the
            # keymap entry the kit path no longer sets)
            if count != 1 or self._named_elsewhere(r'["\']{}["\']'.format(re.escape(name)), {(erel, ei), (krel, ki)}):
                continue
            label = _humanize(name, self._prefix_words())
            before = self._line(erel, ei) + self._line(krel, ki)
            if not self.change("key", (krel, [ki]), '{}: a kit key "{}" on the Keys page, {} by default'.format(
                    name, label, default), before=before):
                continue
            self._guarded_line(erel, ei)
            self._guarded_line(krel, ki, '{}.key({}, {}, lambda: renpy.run({}), label={})'.format(
                self.M, json.dumps(name), json.dumps(default), action, json.dumps(label)))
            self.changes[-1]["after"] = self._current(erel, ei) + self._current(krel, ki)

    CALLBACKS = {
        "start_interact_callbacks": ("{M}.every_interaction({f})", "MOD.every_interaction"),
        "after_load_callbacks": ('{M}.on("game_load", lambda e: ({f})())', 'MOD.on("game_load")'),
        "label_callbacks": ('{M}.on("label", lambda e: ({f})(e.label, False))', 'MOD.on("label")'),
    }

    def convert_callbacks(self):
        # config.<list>.append(f) where the kit runs its own event from that same list
        defs = {}
        for rel, b in self._blocks():
            for st, _ in flat_statements(b.tree.body):
                if isinstance(st, ast.FunctionDef):
                    defs.setdefault(st.name, []).append(st)
        for rel, b, st in self._one_line_statements():
            if not (isinstance(st, ast.Expr) and isinstance(st.value, ast.Call) and len(st.value.args) == 1
                    and not st.value.keywords and isinstance(st.value.func, ast.Attribute) and st.value.func.attr == "append"):
                continue
            m = re.match(r"^config\.(\w+)$", _src(b, st.value.func.value))
            if not m or m.group(1) not in self.CALLBACKS:
                continue
            arg = st.value.args[0]
            if not isinstance(arg, (ast.Name, ast.Lambda)):
                continue
            if m.group(1) == "label_callbacks":
                fn = arg if isinstance(arg, ast.Lambda) else (defs.get(arg.id) or [None])[0]
                if fn is None or (isinstance(arg, ast.Name) and len(defs.get(arg.id, [])) != 1) or not _second_unused(fn):
                    continue
            code, kit_name = self.CALLBACKS[m.group(1)]
            i = b.file_index(st.lineno)
            f = _src(b, arg)
            # the function handled through that list elsewhere too (removed, looked up): left as it is
            if isinstance(arg, ast.Name) and self._named_elsewhere(
                    r"config\.{0}\b.*\b{1}\b|\b{1}\b.*config\.{0}\b".format(m.group(1), re.escape(arg.id)), {(rel, i)}):
                continue
            if not self.change("callback", (rel, [i]), "config.{}: {} ({}), guarded by the kit".format(
                    m.group(1), kit_name, f if isinstance(arg, ast.Name) else "a lambda"), (rel, [i])):
                continue
            self._guarded_line(rel, i, code.format(M=self.M, f=f))

    # ---------------------------------------------------------------- the mod's folder
    def _python_line_indexes(self):
        # (rel, index) of every line inside an init python block Python could read
        for rel, b in self._blocks():
            for i in range(b.start, b.end):
                yield rel, i

    def _folder_subs(self, line, call):
        # the line with the mod's folder name replaced by call where that keeps its meaning: an UPPER_CASE constant,
        # the argument after "mods" in os.path.join, a plain "mods/<folder>/..." literal (in brackets, so a method call
        # or a slice after it still applies to the whole path); literals with a prefix (f, r, b, u) are left
        q = re.escape(self.folder_name)
        const_re = r'^(\s*[A-Z][A-Z0-9_]*\s*=\s*)(["\']){}\2(\s*(#.*)?)$'.format(q)
        new = re.sub(const_re, lambda m: m.group(1) + call + m.group(3), line)
        if new != line:
            return new
        new = re.sub(r'(["\']mods["\']\s*,\s*)(?<![A-Za-z0-9_])(["\']){}\2'.format(q), lambda m: m.group(1) + call, line)
        return re.sub(r'(?<![A-Za-z0-9_])(["\'])mods/{}/([^"\'\\]*)\1'.format(q),
                      lambda m: '("mods/" + {} + "/{}")'.format(call, m.group(2)), new)

    def _folder_refs(self, line):
        # does the line (its code, not its comment) still name the folder in a string?
        return re.search(r'["\']([^"\'\n]*[/\\])?{}([/\\][^"\'\n]*)?["\']'.format(re.escape(self.folder_name)),
                         _strip_comment(line)) is not None

    def decide_copy_folder(self):
        # the copy's folder is named after the id, unless a place the converter can't rewrite names the old folder
        # (an image statement, a screen, an f-string): then it keeps its name, so those still work
        self.copy_folder = self.mod_id
        if self.folder_name == self.mod_id:
            return
        if any(str(cid).startswith("folder-") for cid in self.skip):
            # an unticked folder change leaves the old name in code: the copy keeps that name, so it still finds
            # its files
            self.copy_folder = self.folder_name
            self.manual.append(("mod.json", "the copy keeps the folder name {} (a folder change was unticked, so the "
                                "code still names it); its id is {}".format(json.dumps(self.folder_name), self.mod_id),
                                "Tick the folder changes to name the copy after its id, or rename the folder to {} "
                                "yourself once the code uses {}_folder(...) (SC Mod Kit and SCModStore expect the folder "
                                "to be the id).".format(self.mod_id, self.prefix)))
            return
        python = set(self._python_line_indexes())
        left = {}
        for rel, f in sorted(self.files.items()):
            for i, line in enumerate(f["lines"]):
                if not self._folder_refs(line):
                    continue
                if (rel, i) in python and not self._folder_refs(self._folder_subs(line.rstrip("\r\n"), "x()")):
                    continue
                left.setdefault(rel, []).append(i)
        if left:
            self.copy_folder = self.folder_name
            for rel, at in sorted(left.items()):
                self.manual.append(((rel, at), "the copy keeps the folder name {} (these lines name it, and the "
                                    "converter can't rewrite them); its id is {}".format(
                                        json.dumps(self.folder_name), self.mod_id),
                                    "Make them use {}_folder(...) or MOD.folder, then rename the folder to {} (SC Mod "
                                    "Kit and SCModStore expect the folder to be the id).".format(self.prefix, self.mod_id)))

    def convert_folder(self):
        # the mod's own folder name in code becomes <prefix>_folder("<copy's folder>"): wherever the player put it
        # when the kit is there, the copy's own folder without it
        self.decide_copy_folder()
        call = '{}_folder({})'.format(self.prefix, json.dumps(self.copy_folder))
        for rel, i in self._python_line_indexes():
            cur = self._current(rel, i).rstrip("\r\n")
            new = self._folder_subs(cur, call)
            if new == cur:
                continue
            if not self.change("folder", (rel, [i]), "the folder name {} becomes {} (works under any folder name)".format(
                    json.dumps(self.folder_name), call), (rel, [i])):
                continue
            self._set_line(rel, i, new)
            self.done_lines.add((rel, i))
            self.uses.add("folder")

    # ---------------------------------------------------------------- texts
    TEXT_LINE_RE = re.compile(r'^(\s*)(text|textbutton)(\s+)(["\'])([^"\'\[\]{}%\\]*)\4(?=\s|$)')

    @staticmethod
    def _plain_text(s):
        return bool(s.strip()) and not re.search(r'[\[\]{}%\\"\']', s)

    def _text_key(self, text):
        if text in self.text_keys:
            return self.text_keys[text]
        words = re.findall(r"[a-z0-9]+", text.lower())[:4]
        base = ("_".join(words)[:30].rstrip("_")) or "text"
        key, n = base, 1
        while key in self.texts or key in self.text_keys.values():
            n += 1
            key = "{}_{}".format(base, n)
        self.text_keys[text] = key
        return key

    def convert_texts(self):
        # plain texts the player reads (renpy.notify in init python, text/textbutton in the mod's screens) go
        # through the kit's texts: the copy's translation/en/mod_<id>.json holds them, other languages are a file away
        found = []           # (rel, index, text, how to replace)
        for rel, b in self._blocks():
            for node in ast.walk(b.tree):
                if (isinstance(node, ast.Call) and _src(b, node.func) == "renpy.notify" and len(node.args) == 1
                        and not node.keywords and isinstance(node.args[0], ast.Constant)
                        and isinstance(node.args[0].value, str) and self._plain_text(node.args[0].value)
                        and node.lineno == node.end_lineno):
                    lit = _src(b, node.args[0])
                    if lit[:1] in ("'", '"'):
                        found.append((rel, b.file_index(node.lineno), node.args[0].value, ("notify", lit)))
        for rel, f in sorted(self.files.items()):
            in_screen = None
            for i, line in enumerate(f["lines"]):
                s = line.rstrip("\r\n")
                m = re.match(r"^(\s*)screen\s+\w+", s)
                if m:
                    in_screen = len(m.group(1))
                    continue
                if in_screen is not None and s.strip() and len(s) - len(s.lstrip()) <= in_screen:
                    in_screen = None
                if in_screen is None:
                    continue
                m = self.TEXT_LINE_RE.match(s)
                if m and self._plain_text(m.group(5)):
                    found.append((rel, i, m.group(5), ("screen", None)))
        for rel, i, text, (how, lit) in sorted(found, key=lambda x: (x[0], x[1])):
            notify = re.compile(r"renpy\.notify\(\s*" + re.escape(lit) + r"\s*\)") if how == "notify" else None
            if notify is not None and not notify.search(self._current(rel, i)):
                continue           # written in a way the line can't be matched: left, not listed as converted
            key = self._text_key(text)
            call = "{}_t({}, {})".format(self.prefix, json.dumps(key), json.dumps(text, ensure_ascii=False))
            if not self.change("text", (rel, [i]), "{}: a text the kit translates (key {})".format(
                    json.dumps(text, ensure_ascii=False), key), (rel, [i])):
                continue
            cur = self._current(rel, i).rstrip("\r\n")
            if how == "notify":
                new = notify.sub(lambda m: "renpy.notify({})".format(call), cur, count=1)
            else:
                m = self.TEXT_LINE_RE.match(cur)
                new = cur[:m.start(4)] + call + cur[m.end(4) + len(m.group(5)) + 1:]
            self._set_line(rel, i, new)
            self.texts[key] = text
            self.uses.add("text")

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
        persist_how = REPORTS[0][2]
        done_persist = set(s["name"] for s in self.psettings)
        for rel, f in sorted(self.files.items()):
            found, persist = {}, {}
            for i, line in enumerate(f["lines"]):
                code = line.split("#", 1)[0] if not line.lstrip().startswith("#") else ""
                if not code.strip() or (rel, i) in self.done_lines:
                    continue
                for pat, what, how in kinds:
                    if pat is REPORTS[0][0]:
                        # persistent values: one entry per name, with why it stayed (the converted ones left out)
                        for name in re.findall(r"\bpersistent\.(?!_)(\w+)", code):
                            if name not in done_persist:
                                persist.setdefault(name, []).append(i)
                    elif pat.search(code):
                        found.setdefault(what, (how, code.strip()[:90], []))[2].append(i)
            for name, at in sorted(persist.items(), key=lambda kv: kv[1][0]):
                why = self.persist_reasons.get(name) or ("written while playing: data, not a setting"
                                                         if name in self.persist_writes else "no plain default")
                self.manual.append(((rel, sorted(set(at))), "a persistent value: persistent.{} ({})".format(name, why),
                                    persist_how))
            for pat, what, how in kinds:
                if what in found:
                    how, first, at = found[what]
                    self.manual.append(((rel, at), "{}: {}".format(what, first), how))

    # ---------------------------------------------------------------- output
    def kit_file(self):
        name = self.meta.get("name") or self.mod_id
        mj = self.new_mod_json or {}
        # the version, game and kit the copy's mod.json says (without a new mod.json: the old one's, the defaults)
        ver = str(mj.get("version") or self.meta.get("version") or "0")
        game = str(mj.get("game") or self.meta.get("game") or ">=0.15")
        kit = str((mj.get("needs") or {}).get("SCModKit") or KIT_NEED)
        author = self.meta.get("author")
        eol = "\n"
        reg = 'scmk.register({}, version={}, name={}{}, game={}, kit={})'.format(
            json.dumps(self.mod_id), json.dumps(ver), json.dumps(name),
            ", author={}".format(json.dumps(author)) if author else "", json.dumps(game), json.dumps(kit))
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
        if "folder" in self.uses:
            out += [
                "    def {}_folder(default):".format(self.prefix),
                "        # the mod's folder in mods/, wherever the player put it, or the copy's own name without the kit",
                "        return ({}.folder or default) if {} else default".format(self.M, self.K),
                "",
            ]
        if "text" in self.uses:
            out += [
                "    def {}_t(key, default):".format(self.prefix),
                "        # a text in the player's language (translation/<lang>/mod_{}.json), or the English one".format(
                    self.mod_id),
                "        return {}.text(key, default) if {} else default".format(self.M, self.K),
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
        if self.settings or self.psettings:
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
            for s in self.psettings:
                out.append("            " + s["row"])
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

    def mod_json(self):
        # the copy's mod.json, format 1 (SC-Modding/SCModKit issue #1): every need by id, the kit's included
        old = self.meta if isinstance(self.meta, dict) else {}
        version = str(old.get("version") or "").strip()
        if not VERSION_RE.match(version):
            self.manual.append(("mod.json", "version {!r} isn't digits and dots: the copy says 1.0.0".format(version),
                                "Set your mod's version (like 1.2.0): the kit and SCModStore compare versions by "
                                "their numbers only."))
            version = "1.0.0"
        needs = dict(old.get("needs")) if isinstance(old.get("needs"), dict) else {}
        had = None
        for k in list(needs):
            if re.sub(r"[\s_\-]", "", str(k)).casefold() == "scmodkit":
                had = needs.pop(k)
        needs["SCModKit"] = kit_need(had)
        out = {"schema_version": 1, "id": self.mod_id, "name": str(old.get("name") or self.mod_id), "version": version}
        if old.get("author"):
            out["author"] = old["author"]
        out["game"] = old.get("game") or ">=0.15"
        out["needs"] = needs
        for k, v in old.items():
            if k not in out:
                out[k] = v
        return out

    def run(self):
        self.load()
        self.convert_hooks()
        self.convert_settings()
        self.convert_persistent()
        self.convert_keys()
        self.convert_callbacks()
        self.convert_folder()
        self.convert_texts()
        self.find_reports()
        missing = [k for k in ("name", "version", "author") if not self.meta.get(k)]
        if missing:
            self.manual.append(("mod.json", "no " + ", ".join(missing),
                                "Add it: the kit shows the name, version and author on the mod's options page "
                                "and in bug reports."))
        mj_path = os.path.join(self.folder, "mod.json")
        if not (isinstance(self.meta, dict) and str(self.meta.get("author") or "").strip()):
            # format 1 needs an author: without one the kit and SCModStore would ignore the whole file
            self.new_mod_json = None
            self.manual.append(("mod.json", "mod.json stays as it was: format 1 needs an author",
                                "Add \"author\" to mod.json and run the converter again: the copy then gets a format 1 "
                                "mod.json with its needs (docs/code/CONVERT.md)."))
        else:
            self.new_mod_json = self.mod_json()
            if self.change("mod.json", "mod.json", "mod.json format 1: id {}, needs SCModKit {}".format(
                    self.mod_id, self.new_mod_json["needs"]["SCModKit"]), before=_read(mj_path) if os.path.isfile(mj_path) else "(no mod.json)"):
                self.changes[-1]["after"] = json.dumps(self.new_mod_json, ensure_ascii=False, indent=2) + "\n"
            else:
                self.new_mod_json = None
        bad = self.check_parses()
        self._fill_after()
        return bad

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
        others = [ch for ch in self.changes if ch["applied"] and ch["kind"] not in ("hook", "setting")]
        if others:
            r.append("Also converted ({}):".format(len(others)))
            r += ["  {}  {}  ({})".format(self._where(ch["where"]), ch["plain"], ch["id"]) for ch in others]
            r.append("")
        skipped = [ch for ch in self.changes if not ch["applied"]]
        if skipped:
            r.append("Skipped ({}), left as they were:".format(len(skipped)))
            r += ["  {}  {}  ({})".format(self._where(ch["where"]), ch["plain"], ch["id"]) for ch in skipped]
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
            "  1. Read the changes above in the copy (search for scmk_convert, {M}.wrap, {M}.key, {M}.on,".format(M=self.M),
            "     {M}.every_interaction, {p}_setting, {p}_t and {p}_folder).".format(M=self.M, p=self.prefix),
            "  2. Put the copy ({}) in the game's mods folder and take the old one ({}) out: with both on, the".format(
                getattr(self, "copy_folder", self.mod_id), self.folder_name),
            "     old patch and the kit's hook would both run. Tick SC Mod Kit and the mod, Apply and Restart, open",
            "     Options, and test what the mod does.",
            "  3. Raise the version in mod.json, and say in your post that it needs SC Mod Kit.",
            "  Docs: docs/code/HOOKS.md, docs/code/API.md (the modder download).",
        ]
        return "\n".join(r) + "\n"

    def write(self, out_root):
        # the copy's folder is named after the id, so its mod.json id is its folder (issue #1's rule)
        dst = os.path.join(out_root, self.copy_folder or self.mod_id)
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
        if self.new_mod_json is not None:
            _write(os.path.join(dst, "mod.json"), json.dumps(self.new_mod_json, ensure_ascii=False, indent=2) + "\n")
        if "text" in self.uses:
            # the game loads translation/<lang>/mod_<id>.json only when translation/en has the same file; the mod's
            # own texts in it (read in load) stay, the new keys never take theirs
            tr = os.path.join(dst, "translation", "en")
            os.makedirs(tr, exist_ok=True)
            _write(os.path.join(tr, "mod_{}.json".format(self.mod_id)),
                   json.dumps(self.texts, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
        _write(os.path.join(out_root, "CONVERT_REPORT.txt"), self.report())
        return dst


def convert(folder, out=None, mod_id=None, prefix=None, write=True, skip=None):
    """Converts; returns (converter, the copy's folder or None). Raises ValueError with a plain message.
    skip: ids of changes (c.changes) not to make; ids are the same between a preview and a write."""
    if not os.path.isdir(folder):
        raise ValueError("no folder {}".format(folder))
    c = Converter(folder, mod_id, prefix, skip)
    bad = c.run()
    if bad:
        raise ValueError("the converted code would not parse, nothing written:\n  " + "\n  ".join(bad))
    if not write:
        return c, None
    out_root = out or os.path.abspath(folder).rstrip("\\/") + "_kit"
    mod_dir = os.path.normcase(os.path.realpath(folder))
    out_dir = os.path.normcase(os.path.realpath(out_root))
    try:
        inside = os.path.commonpath([mod_dir, out_dir]) == mod_dir
    except ValueError:
        inside = False                                  # other drives
    if inside:
        raise ValueError("{} is inside the mod's own folder: the copy goes somewhere else, so the mod is never "
                         "changed (give another --out)".format(out_root))
    return c, c.write(out_root)


SUMMARY_WORDS = (("hook", "hook(s)"), ("setting", "setting(s)"), ("persistent", "persistent setting(s)"),
                 ("key", "key(s)"), ("callback", "callback(s)"), ("folder", "folder name(s)"), ("text", "text(s)"),
                 ("mod.json", "mod.json"))


def summary(c):
    """One line: how many changes of each kind were made, and how many things are left to do by hand."""
    made = [ch for ch in c.changes if ch["applied"]]
    parts = []
    for kind, words in SUMMARY_WORDS:
        n = sum(1 for ch in made if ch["kind"] == kind)
        if n:
            parts.append(words if kind == "mod.json" else "{} {}".format(n, words))
    return "{} change(s): {}; {} thing(s) to do by hand".format(len(made), ", ".join(parts) or "none", len(c.manual))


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
    print(summary(c))


if __name__ == "__main__":
    main()
