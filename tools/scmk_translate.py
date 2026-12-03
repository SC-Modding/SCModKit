"""SC Mod Kit translate: machine-translates a mod's description and texts into the game's languages, offline.

    python scmk_translate.py --mod <mod folder> --to ru,fr,es,de,zh-Hans [--game <game folder>] [--force]
    python scmk_translate.py --text "Autosaves on the map." --to ru         (try a line)
    python scmk_translate.py --setup ru,fr                                   (download those models once)

What it writes, next to your English:
- README.<lang>.txt from README.txt. Its first line says it is machine translated, like the game's own "(ML)" languages.
- translation/<lang>/mod_<id>.json from translation/en/mod_<id>.json: only the keys the language doesn't have yet,
  so a translation someone wrote by hand is never replaced. The machine-made keys are listed under "_ml".
It never overwrites a README.<lang>.txt that someone wrote: only one it made itself (with --force, or when the English
changed). Read the result, and ask a player who knows the language to correct it.

The game's own words: with --game (or when the mod sits in a game's mods folder), the game's translation files give
the words players already see (menus, buttons, stats): "Apply and Restart" becomes the game's "Применить и
перезапустить", "Heresy" the game's "Ересь". Your own words: translation/glossary.json in your mod,
{"viewer": {"ru": "просмотрщик", "fr": "visionneuse"}}. Names (the mod's, SC Mod Kit, Saintly Corruption), {placeholders},
[interpolations], Ren'Py tags, file names and keys like F5 are kept as they are.

The engine: Argos Translate's free models, run offline with ctranslate2 and sentencepiece
(python -m pip install ctranslate2 sentencepiece). Models: --setup downloads them from the Argos index into the models
folder (--models, or the SCMK_MODELS environment variable, or %LOCALAPPDATA%/SCModKit/translate_models), 65 to 200 MB
a language. Nothing is sent anywhere when it translates.
"""
import argparse
import json
import os
import re
import shutil
import sys
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

LANGS = ("ru", "fr", "es", "de", "zh-Hans")
ARGOS_CODE = {"ru": "ru", "fr": "fr", "es": "es", "de": "de", "zh-Hans": "zh"}
ARGOS_INDEX = "https://raw.githubusercontent.com/argosopentech/argospm-index/main/index.json"
KEEP_NAMES = ("SC Mod Kit", "Saintly Corruption", "SCModStore", "Mod Maker")

# the first line of a README it makes (so it knows the file is its own), in the language itself
ML_LINE = {
    "ru": "(ML) Машинный перевод README.txt. Исправления приветствуются.",
    "fr": "(ML) Traduction automatique de README.txt. Les corrections sont les bienvenues.",
    "es": "(ML) Traducción automática de README.txt. Se agradecen las correcciones.",
    "de": "(ML) Maschinelle Übersetzung von README.txt. Korrekturen sind willkommen.",
    "zh-Hans": "(ML) README.txt 的机器翻译，欢迎指正。",
}
ML_MARK = "(ML) "
QUOTES = {"ru": ("«", "»"), "fr": ("« ", " »"), "es": ("«", "»"), "de": ("„", "“"), "zh-Hans": ("“", "”")}
# the kit's own names, as its window shows them in each language (scmk_05_texts.rpy): always used
KIT_WORDS = {
    "ru": {"Keys": "Клавиши", "Options": "Настройки", "Game page": "страница «Игра»", "Mods tab": "вкладка «Моды»"},
    "fr": {"Keys": "Touches", "Options": "Options", "Game page": "page « Jeu »", "Mods tab": "onglet « Mods »"},
    "es": {"Keys": "Teclas", "Options": "Opciones", "Game page": "página «Juego»", "Mods tab": "pestaña «Mods»"},
    "de": {"Keys": "Tasten", "Options": "Optionen", "Game page": "Seite „Spiel“", "Mods tab": "Reiter „Mods“"},
    "zh-Hans": {"Keys": "按键", "Options": "选项", "Game page": "“游戏”页面", "Mods tab": "“模组”页面"},
}
# game words too common to replace inside a sentence (they stay to the model)
COMMON = {"yes", "no", "on", "off", "back", "return", "close", "ok", "next", "level", "mode", "size", "day", "time",
          "name", "all", "none", "new", "open", "save", "load", "start", "end", "more", "less", "up", "down", "left",
          "right", "help", "info", "default", "quit", "continue", "skip", "auto", "enabled", "disabled", "description",
          "version", "author", "options", "settings", "speed", "lock", "loop", "add", "remove", "clear"}


def _read(path, encoding="utf-8-sig"):
    with open(path, encoding=encoding) as f:
        return f.read()


def _write(path, text):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


# ---- the engine --------------------------------------------------------------------------------------------------
def models_dir(arg=None):
    return arg or os.environ.get("SCMK_MODELS") or os.path.join(
        os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), "SCModKit", "translate_models")


def _imports():
    try:
        import ctranslate2
        import sentencepiece
    except ImportError:
        # run with python -I: the packages may sit in the user's own site-packages
        import site
        p = site.getusersitepackages()
        if p not in sys.path:
            sys.path.append(p)
        try:
            import ctranslate2
            import sentencepiece
        except ImportError:
            raise SystemExit("needs ctranslate2 and sentencepiece: python -m pip install ctranslate2 sentencepiece")
    return ctranslate2, sentencepiece


def find_model(models, lang):
    # by each model's metadata.json (the folder names differ between models), the newest version first
    code = ARGOS_CODE[lang]
    found = []
    if os.path.isdir(models):
        for d in os.listdir(models):
            folder = os.path.join(models, d)
            try:
                meta = json.loads(_read(os.path.join(folder, "metadata.json")))
            except (OSError, ValueError):
                continue
            if meta.get("from_code") == "en" and meta.get("to_code") == code and \
                    os.path.isfile(os.path.join(folder, "model", "model.bin")):
                ver = tuple(int(x) for x in re.findall(r"\d+", str(meta.get("package_version", "0"))))
                found.append((ver, folder))
    return max(found)[1] if found else None


class Engine(object):
    """English to one language with an Argos model (ctranslate2 + sentencepiece)."""

    def __init__(self, folder):
        ct2, spm = _imports()
        self.sp = spm.SentencePieceProcessor(model_file=os.path.join(folder, "sentencepiece.model"))
        self.tr = ct2.Translator(os.path.join(folder, "model"), device="cpu", compute_type="int8")

    def translate(self, sentences):
        if not sentences:
            return []
        res = self.tr.translate_batch([self.sp.encode(s, out_type=str) for s in sentences], beam_size=4,
                                      max_decoding_length=512)
        # joined by hand: some models give pieces their sentencepiece file doesn't know, which decode() leaves as "▁"
        return ["".join(r.hypotheses[0]).replace("▁", " ").strip() for r in res]


# the download size of each model (MB), to say before downloading
MODEL_MB = {"ru": 196, "de": 151, "es": 88, "zh-Hans": 71, "fr": 65}


def engine_ready():
    """None if ctranslate2 and sentencepiece can be loaded, else what to do."""
    try:
        _imports()
        return None
    except SystemExit as e:
        return str(e)


def setup(langs, models, log=print, progress=None):
    """Download the models for these languages from the Argos index (only the model files, not its extras).
    progress(lang, done_mb, total_mb) while a model downloads."""
    import urllib.request
    os.makedirs(models, exist_ok=True)
    req = lambda url: urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req(ARGOS_INDEX), timeout=60) as r:
        index = json.loads(r.read().decode("utf-8"))
    for lang in langs:
        if find_model(models, lang):
            log("{}: already there".format(lang))
            continue
        pk = [p for p in index if p.get("from_code") == "en" and p.get("to_code") == ARGOS_CODE[lang]]
        if not pk:
            log("{}: no model in the Argos index".format(lang))
            continue
        url = pk[0]["links"][0]
        tmp = os.path.join(models, "download.tmp")
        unpack = os.path.join(models, "unpack.tmp")
        log("{}: downloading {}".format(lang, url))
        try:
            # a download that stops leaves nothing: the model is unpacked aside and moved in only when whole
            with urllib.request.urlopen(req(url), timeout=600) as r, open(tmp, "wb") as f:
                total = int(r.headers.get("Content-Length") or 0) / 1048576.0
                got = 0
                while True:
                    chunk = r.read(1 << 20)
                    if not chunk:
                        break
                    f.write(chunk)
                    got += len(chunk)
                    if progress:
                        progress(lang, got / 1048576.0, total)
            with zipfile.ZipFile(tmp) as z:
                for n in z.namelist():
                    parts = n.replace("\\", "/").split("/")
                    if n.endswith("/") or "stanza" in parts or ".." in parts or n.startswith("/"):
                        continue            # the sentence splitter is a pickle file: never unpacked
                    if parts[-1] in ("model.bin", "config.json", "shared_vocabulary.json", "sentencepiece.model",
                                     "metadata.json", "README.md", "shared_vocabulary.txt"):
                        z.extract(n, unpack)
            for d in os.listdir(unpack):
                dst = os.path.join(models, d)
                if os.path.isdir(dst):
                    shutil.rmtree(dst)          # a model left half there by an older version of this tool
                os.replace(os.path.join(unpack, d), dst)
        finally:
            if os.path.exists(tmp):
                os.remove(tmp)
            shutil.rmtree(unpack, ignore_errors=True)
        log("{}: ready".format(lang))


# ---- the game's own words ----------------------------------------------------------------------------------------
def _flat(d, pre=""):
    out = {}
    if isinstance(d, dict):
        for k, v in d.items():
            out.update(_flat(v, pre + str(k) + "."))
    elif isinstance(d, str):
        out[pre[:-1]] = d
    return out


def game_texts(game):
    """{lang: {key: text}} of the game's translation files, loose or in its .rpa archives."""
    g = os.path.join(game, "game") if os.path.isdir(os.path.join(game, "game")) else game
    files = {}
    tdir = os.path.join(g, "translation")
    if os.path.isdir(tdir):
        for r, _ds, fs in os.walk(tdir):
            for fn in fs:
                if fn.endswith(".json"):
                    full = os.path.join(r, fn)
                    files[os.path.relpath(full, g).replace("\\", "/")] = lambda p=full: open(p, "rb").read()
    if not files:
        from scmk_pack import rpa_index, rpa_read
        for fn in sorted(os.listdir(g)):
            if fn.endswith(".rpa"):
                path = os.path.join(g, fn)
                for name, e in rpa_index(path).items():
                    if name.startswith("translation/") and name.endswith(".json"):
                        files[name] = lambda p=path, e=e: rpa_read(p, e)
    out = {}
    for name, get in files.items():
        parts = name.split("/")
        lang, key = parts[1], "/".join(parts[2:])[:-5]
        try:
            data = json.loads(get().decode("utf-8-sig"))
        except Exception:
            continue
        out.setdefault(lang, {}).update({key + "." + k: v for k, v in _flat(data).items()})
    return out


def game_glossary(texts, lang):
    """{English: the game's word in lang} for its short names (menus, buttons, stats), the most used one."""
    en, tr = texts.get("en", {}), texts.get(lang, {})
    votes = {}
    for k, v in en.items():
        t = tr.get(k)
        if not t or not isinstance(t, str) or t == v:
            continue
        v = v.strip()
        if not (1 <= len(v.split()) <= 4 and len(v) <= 40) or re.search(r"[{}\[\]<>%:!?.\d]", v):
            continue
        votes.setdefault(v, {}).setdefault(t.strip(), 0)
        votes[v][t.strip()] += 1
    return {v: max(c.items(), key=lambda x: x[1])[0] for v, c in votes.items()}


# ---- one text --------------------------------------------------------------------------------------------------
_KEEP = re.compile(
    r"\{[^{}]*\}"                                    # {placeholder}, {b} tags
    r"|\[[^\[\]]*\]"                                 # [interpolation]
    r"|https?://\S+"                                 # links
    r"|\b(?:shift|ctrl|alt)\s*\+\s*(?:F\d{1,2}\b|[A-Z]\b)?"     # keys (Shift + F12; "arrows" is translated)
    r"|\bF\d{1,2}\b"
    r"|[\w.-]+\\[\w.\\-]+"                            # Windows paths (mods\MyMod\mod.json)
    r"|\b[\w.-]+/[\w./-]*\.\w+"                       # paths with a file (translation/en/mod_X.json)
    r"|\b\w+/(?=\s|$)"                                # folders (mods/)
    r"|\b\w+\.(?:txt|json|rpy|rpa|png|webp|md|zip|exe|ogg)\b"   # file names
    r"|\b[a-z]+_[a-z0-9_]+\b"                        # code names (mod_logs, bug_reports)
    r"|\b\d+(?:\.\d+)+\b",                           # versions
    re.I)


class Protect(object):
    """Takes out what the model must not touch, gives it back after: "ZZQ<n>" stand-ins survive the models."""

    def __init__(self, names=(), glossary=None, lang=None, trusted=None):
        # glossary: the game's words (only with their capitals, never common words or a sentence's first word);
        # trusted: the kit's and the mod's own words (always)
        self.names = sorted(set(n for n in names if n), key=len, reverse=True)
        self.glossary = dict(glossary or {})
        self.trusted = dict(KIT_WORDS.get(lang, {}))
        self.trusted.update(trusted or {})
        self.glossary.update(self.trusted)
        self.terms = sorted(self.glossary, key=len, reverse=True)
        self.lang = lang

    def take(self, text):
        held = []

        def stash(value):
            held.append(value)
            return "ZZQ{}".format(len(held))

        for n in self.names:
            text = re.sub(r"(?<!\w)" + re.escape(n) + r"(?!\w)", lambda m: stash(m.group(0)), text, flags=re.I)
        text = _KEEP.sub(lambda m: stash(m.group(0)), text)
        for term in self.terms:
            word = self.glossary[term]
            trusted = term in self.trusted
            single = len(term.split()) == 1 and not trusted
            if single and term.lower() in COMMON:
                continue

            def sub(m, word=word, single=single, term=term):
                start = m.start() == 0 or text[:m.start()].rstrip().endswith((".", "!", "?", ":")) or not text[:m.start()].strip()
                if single and start:
                    return m.group(0)               # a capital at the start of a sentence is no name
                quoted = len(term.split()) > 1 and term[0].isupper() and self.lang in QUOTES and not trusted
                before = text[:m.start()].rstrip()[-1:] in ('"', "'", "«", "“")
                q = QUOTES.get(self.lang, ("", "")) if quoted and not before else ("", "")
                return stash(q[0] + word + q[1])
            # the game's names with their capitals (Heresy, Apply and Restart); lowercase words stay the model's
            pat = r"(?<![\w])" + re.escape(term) + r"(?![\w])"
            text = re.sub(pat, sub, text) if term[0].isupper() else re.sub(pat, sub, text, flags=re.I)
        return text, held

    @staticmethod
    def give(text, held):
        for i in range(len(held), 0, -1):
            text = re.sub(r"ZZQ\s?{}(?!\d)".format(i), lambda m, v=held[i - 1]: v, text)
        return text


_SENT = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"(«ZZQ])")


_ZH_PUNCT = {",": "，", ".": "。", ";": "；", ":": "：", "!": "！", "?": "？", "(": "（", ")": "）"}


def zh_punctuation(text):
    """Chinese punctuation next to Chinese characters, and no spaces between them (not in versions, paths or names)."""
    cjk = "㐀-鿿＀-￯　-〿"
    text = re.sub(r"(?<=[{0}])\s*([,.;:!?])(?=\s|$|[{0}])\s*".format(cjk), lambda m: _ZH_PUNCT[m.group(1)], text)
    text = re.sub(r"(?<=[{0}])([,;:!?])\s*(?=[A-Za-z0-9])".format(cjk), lambda m: _ZH_PUNCT[m.group(1)], text)
    text = re.sub(r"(?<=[A-Za-z0-9])([,;!?])(?=[{0}])".format(cjk), lambda m: _ZH_PUNCT[m.group(1)], text)
    text = re.sub(r"(?<=[A-Za-z0-9\"'”])\.\s*(?=[{0}])".format(cjk), "。", text)
    text = re.sub(r"(?<=[{0}])\s+(?=[{0}])".format(cjk), "", text)
    if re.search("[{}]".format(cjk), text):
        text = re.sub(r"(ZZQ\d+)\.$", "\\1。", text)          # the last full stop after a name or file
    return text


def _part_ok(t, held):
    # every name or placeholder came back, nothing unknown or half-replaced is left
    return "ZZQ" not in t and "<unk>" not in t and all(h in t for h in held)


def _piecewise(taken, held, engine, lang):
    """A translation that lost a placeholder: translate only the words between the kept parts, one piece at a time.
    None if that fails too (the caller then keeps the English)."""
    bits = re.split(r"(ZZQ\d+)", taken)
    jobs = [(i, b) for i, b in enumerate(bits) if not b.startswith("ZZQ") and re.search(r"[A-Za-z]{2}", b)]
    done = engine.translate([b.strip() for _, b in jobs])
    for (i, b), t in zip(jobs, done):
        lead, tail = b[:len(b) - len(b.lstrip())], b[len(b.rstrip()):]
        bits[i] = lead + (zh_punctuation(t.strip()) if lang == "zh-Hans" else t.strip()) + tail
    out = Protect.give("".join(bits), held)
    return out if _part_ok(out, held) else None


def translate_text(text, engine, protect, lang=None):
    """Translates a text line by line, sentence by sentence, keeping bullets, numbering, gaps of 2+ spaces and the
    lines that are only names, paths or code. A part that loses a placeholder is translated again between the kept
    parts, and kept in English if that fails too."""
    jobs, plan = [], []
    taken_of, source_of = {}, {}
    for line in text.split("\n"):
        m = re.match(r"^(\s*(?:[-*•]|\d+[.)])?\s*)(.*?)(\s*)$", line)
        lead, body, tail = m.group(1), m.group(2), m.group(3)
        if not re.search(r"[A-Za-z]{2}", body):
            plan.append(("raw", line))
            continue
        parts = re.split(r"( {2,}|\t)", body)
        out_parts = []
        for p in parts:
            if not p or re.fullmatch(r" {2,}|\t", p) or not re.search(r"[A-Za-z]{2}", p):
                out_parts.append(("raw", p))
                continue
            taken, held = protect.take(p)
            if re.fullmatch(r"(?:\s*ZZQ\d+\s*)+", taken):
                out_parts.append(("raw", Protect.give(taken, held)))
                continue
            sents = [s for s in _SENT.split(taken) if s.strip()]
            idx = list(range(len(jobs), len(jobs) + len(sents)))
            jobs.extend(sents)
            part = (idx, held, p.isupper())
            taken_of[id(part)], source_of[id(part)] = taken, p
            out_parts.append(("tr", part))
        plan.append(("line", (lead, out_parts, tail)))
    done = engine.translate(jobs)
    lines = []
    for kind, v in plan:
        if kind == "raw":
            lines.append(v)
            continue
        lead, out_parts, tail = v
        s = ""
        for k, x in out_parts:
            if k == "raw":
                s += x
            else:
                idx, held, upper = x
                sep = "" if lang == "zh-Hans" else " "
                t = sep.join(done[i].strip() for i in idx)
                if lang == "zh-Hans":
                    t = zh_punctuation(t)            # before the stand-ins come back: paths keep their dots
                t = Protect.give(t, held)
                if not _part_ok(t, held):
                    t = _piecewise(taken_of[id(x)], held, engine, lang) or source_of[id(x)]
                s += t.upper() if upper else t
        lines.append(lead + s + tail)
    return "\n".join(lines)


# ---- a mod -----------------------------------------------------------------------------------------------------
def mod_info(mod):
    meta = {}
    try:
        meta = json.loads(_read(os.path.join(mod, "mod.json")))
    except Exception:
        pass
    return os.path.basename(os.path.normpath(mod)), meta.get("name", "")


def mod_glossary(mod, lang):
    p = os.path.join(mod, "translation", "glossary.json")
    if not os.path.isfile(p):
        return {}
    out = {}
    for en, by_lang in json.loads(_read(p)).items():
        if isinstance(by_lang, dict) and by_lang.get(lang):
            out[en] = by_lang[lang]
    return out


def is_ours(path):
    try:
        return _read(path).lstrip().startswith(ML_MARK)
    except OSError:
        return False


def translate_mod(mod, langs, engines, game_words=None, force=False, log=print):
    """Writes README.<lang>.txt and translation/<lang>/mod_<id>.json; returns [(path, what)]."""
    folder, name = mod_info(mod)
    names = list(KEEP_NAMES) + [name, folder]
    done = []
    readme = os.path.join(mod, "README.txt")
    en_json = os.path.join(mod, "translation", "en", "mod_{}.json".format(folder))
    for lang in langs:
        protect = Protect(names, (game_words or {}).get(lang, {}), lang, mod_glossary(mod, lang))
        if os.path.isfile(readme):
            out = os.path.join(mod, "README.{}.txt".format(lang))
            if os.path.exists(out) and not is_ours(out):
                log("{}: README.{}.txt was written by someone, left as it is".format(lang, lang))
            elif os.path.exists(out) and not force and os.path.getmtime(out) >= os.path.getmtime(readme):
                log("{}: README.{}.txt is up to date (--force to make it again)".format(lang, lang))
            else:
                text = translate_text(_read(readme).strip(), engines[lang], protect, lang)
                _write(out, ML_LINE[lang] + "\n\n" + text + "\n")
                done.append((out, "README"))
        if os.path.isfile(en_json):
            out = os.path.join(mod, "translation", lang, "mod_{}.json".format(folder))
            src = json.loads(_read(en_json))
            have = json.loads(_read(out)) if os.path.isfile(out) else {}
            ml = list(have.get("_ml", []))
            todo = [k for k, v in src.items() if isinstance(v, str) and k != "_ml"
                    and (k not in have or (force and k in ml))]
            if todo:
                texts = [translate_text(src[k], engines[lang], protect, lang) for k in todo]
                for k, t in zip(todo, texts):
                    have[k] = t
                    if k not in ml:
                        ml.append(k)
                have["_ml"] = ml
                _write(out, json.dumps(have, ensure_ascii=False, indent=2) + "\n")
                done.append((out, "{} text(s)".format(len(todo))))
            else:
                log("{}: every text of mod_{}.json is there".format(lang, folder))
    done += translate_scmk_json(mod, langs, engines, game_words, force, log, names)
    return done


# ---- the texts in scmk.json (mods without code) ----------------------------------------------------------------
# Every text players see there (title, label, tip, section, note, notify, a choice's text, a status's or a skill's
# name, tooltip, short name and chat line) can be one text or
# {"en": ..., "ru": ...}. A text that is one text becomes {"en": it, "<lang>": its translation}. What the tool made
# is listed in translation/scmk_ml.json (scmk.json itself takes no extra parts), so --force only redoes its own.
SCMK_TEXT_KEYS = ("title", "label", "tip", "section", "note", "notify")


def scmk_texts(data):
    """[(path, holder, key)] of every player text in an scmk.json: holder[key] is the text (or the dict)."""
    out = []
    if "title" in data:
        out.append(("title", data, "title"))
    for i, s in enumerate(data.get("settings") or []):
        if not isinstance(s, dict):
            continue
        for k in SCMK_TEXT_KEYS:
            if k in s:
                out.append(("settings.{}.{}".format(i, k), s, k))
        for j, opt in enumerate(s.get("options") or []):
            if isinstance(opt, list) and len(opt) > 1:
                out.append(("settings.{}.options.{}".format(i, j), opt, 1))
    for i, r in enumerate(data.get("rules") or []):
        if isinstance(r, dict) and "notify" in r:
            out.append(("rules.{}.notify".format(i), r, "notify"))
    # statuses and skills: their names, tooltips, short names, chat lines, and the notices of what they do
    for part, keys, changes in (("statuses", ("tooltip", "short"), "every_turn"),
                                ("skills", ("name", "tooltip", "message"), "does")):
        for i, e in enumerate(data.get(part) or []):
            if not isinstance(e, dict):
                continue
            # recorded by the entry's key, so moving entries never makes a hand translation look like ours
            ref = e["key"] if isinstance(e.get("key"), str) else i
            for k in keys:
                if k in e:
                    out.append(("{}.{}.{}".format(part, ref, k), e, k))
            blocks = e.get(changes)
            blocks = [blocks] if isinstance(blocks, dict) else (blocks if isinstance(blocks, list) else [])
            for j, b in enumerate(blocks):
                if isinstance(b, dict) and "notify" in b:
                    out.append(("{}.{}.{}.{}.notify".format(part, ref, changes, j), b, "notify"))
    return out


def translate_scmk_json(mod, langs, engines, game_words=None, force=False, log=print, names=()):
    path = os.path.join(mod, "scmk.json")
    if not os.path.isfile(path):
        return []
    data = json.loads(_read(path))
    ml_path = os.path.join(mod, "translation", "scmk_ml.json")
    ml = json.loads(_read(ml_path)) if os.path.isfile(ml_path) else {}
    changed = 0
    for lang in langs:
        protect = Protect(names, (game_words or {}).get(lang, {}), lang, mod_glossary(mod, lang))
        mine = set(ml.get(lang, []))
        jobs = []
        for where, holder, key in scmk_texts(data):
            v = holder[key]
            en = v if isinstance(v, str) else (v.get("en") if isinstance(v, dict) else None)
            if not isinstance(en, str) or not en.strip():
                continue
            if isinstance(v, dict) and v.get(lang) and not (force and where in mine):
                continue                # there already (by hand, or ours without --force)
            jobs.append((where, holder, key, en))
        for where, holder, key, en in jobs:
            t = translate_text(en, engines[lang], protect, lang)
            if t.strip() == en.strip():
                continue                # only a name: the English shows anyway
            v = holder[key]
            holder[key] = dict(v) if isinstance(v, dict) else {"en": v}
            holder[key][lang] = t
            mine.add(where)
            changed += 1
        if jobs:
            ml[lang] = sorted(mine)
        else:
            log("{}: every text of scmk.json is there".format(lang))
    if not changed:
        return []
    _write(path, json.dumps(data, ensure_ascii=False, indent=2) + "\n")
    _write(ml_path, json.dumps(ml, ensure_ascii=False, indent=2) + "\n")
    return [(path, "{} text(s)".format(changed))]


def guess_game(mod):
    up = os.path.dirname(os.path.dirname(os.path.abspath(mod)))
    return up if os.path.isdir(os.path.join(up, "game")) else None


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--mod")
    p.add_argument("--text")
    p.add_argument("--to", default=",".join(LANGS))
    p.add_argument("--game", help="the game folder, for the game's own words")
    p.add_argument("--models")
    p.add_argument("--setup", help="download the models of these languages, e.g. ru,fr")
    p.add_argument("--force", action="store_true", help="make its own translations again")
    a = p.parse_args()
    models = models_dir(a.models)
    if a.setup:
        setup([l.strip() for l in a.setup.split(",")], models)
        return
    langs = [l.strip() for l in a.to.split(",") if l.strip()]
    for l in langs:
        if l not in ML_LINE:
            raise SystemExit("unknown language {} (the game's: {})".format(l, ", ".join(LANGS)))
    engines = {}
    for l in langs:
        f = find_model(models, l)
        if not f:
            raise SystemExit("no {} model in {}: run --setup {}".format(l, models, l))
        engines[l] = Engine(f)
    game = a.game or (guess_game(a.mod) if a.mod else None)
    words = {}
    if game:
        texts = game_texts(game)
        words = {l: game_glossary(texts, l) for l in langs}
        print("the game's words: " + ", ".join("{} {}".format(l, len(w)) for l, w in words.items()))
    else:
        print("no game folder (--game): the game's own words are not used")
    if a.text:
        for l in langs:
            sys.stdout.buffer.write("{}: {}\n".format(l, translate_text(a.text, engines[l], Protect(KEEP_NAMES, words.get(l), l), l)).encode("utf-8"))
        return
    if not a.mod:
        raise SystemExit("give --mod <folder> or --text")
    for path, what in translate_mod(a.mod, langs, engines, words, a.force):
        print("wrote {} ({})".format(path, what))


if __name__ == "__main__":
    main()
