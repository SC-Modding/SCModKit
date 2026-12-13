"""SC Mod Studio's sidecar: the Mod Maker's core (scmk_maker_core.py) and forms (scmk_maker_forms.py), here, behind a
small JSON-over-stdio server.

The Studio's Rust core starts it and sends one request per line on stdin; it answers each with one line on stdout:

    {"id": 1, "method": "mod.open", "params": {"folder": "C:/mods/MyMod"}}
    {"id": 1, "result": {"id": "MyMod", "info": {...}, "data": {...}, "errors": []}}
    {"id": 1, "error": {"message": "...", "kind": "bad_request" | "failed"}}

A long job (a model download, a translation) sends progress lines first, with the same id:

    {"id": 2, "progress": {"step": "download", "lang": "ru", "done": 12.5, "total": 196.0}}

A line that isn't a request gets an error with "id": null; nothing a request does stops the server. Lines are UTF-8
whatever the console's code page. Run it by hand: python -I scmk_sidecar.py

The Studio keeps the mod being edited (info and data) and sends it with each request: the sidecar keeps nothing.
"""
import io
import json
import os
import re
import sys
import time
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import scmk_maker_core as core  # noqa: E402
import scmk_maker_forms as forms  # noqa: E402

VERSION = "0.11.0"
TEMPLATES = [("NoCodeRules", "Rules: when something happens, change the heroine's numbers"),
             ("NoCodeBalance", "Numbers: give some of the game's numbers new values"),
             ("NoCodePictures", "Pictures: a picture pack with an on/off switch")]
LANG_NAMES = [("ru", "Russian"), ("fr", "French"), ("es", "Spanish"), ("de", "German"), ("zh-Hans", "Chinese")]
TESTING = os.environ.get("SCMK_SIDECAR_TEST") == "1"


class Failed(Exception):
    """A request that was understood but couldn't be done: its message goes to the Studio as it is."""


def _kit_version():
    text = open(os.path.join(core.KIT_DIR, "scmk_00_core.rpy"), encoding="utf-8").read()
    return re.search(r'SCMK_VERSION = "([^"]+)"', text).group(1)


def _not_json(word):
    # Python's json reads NaN and Infinity; JSON (and the Studio's core) doesn't
    raise ValueError("{} is not a number JSON allows".format(word))


def _mod(folder):
    # a mod on disk: a folder with mod.json or scmk.json, each valid JSON (which one is broken, by name)
    folder = os.path.abspath(folder)
    if not os.path.isdir(folder):
        raise Failed("{} is not a folder".format(folder))
    files = [f for f in ("mod.json", "scmk.json") if os.path.isfile(os.path.join(folder, f))]
    if not files:
        raise Failed("{} is not a mod: it has no mod.json or scmk.json".format(folder))
    for f in files:
        try:
            json.loads(core._read(os.path.join(folder, f)), parse_constant=_not_json)
        except ValueError as e:
            raise Failed("{} in {} is not valid JSON: {}".format(f, os.path.basename(folder), e))
    return core.Mod(folder)


def _edited(params):
    # the mod as the Studio has it: the folder on disk, with the info and data being edited
    m = _mod(_str(params, "folder"))
    info, data = params.get("info"), params.get("data")
    if not isinstance(info, dict) or not isinstance(data, dict):
        raise KeyError("info, data")
    m.info, m.data = info, data
    return m


def _str(params, key):
    v = params.get(key)
    if not isinstance(v, str):
        raise KeyError(key)
    return v


def _lang(params):
    lang = params.get("lang") or "en"
    if lang not in core.LANGS:
        raise KeyError("lang")
    return lang


def _tools():
    # the kit's tools (bundled in the built sidecar, in tools/ of the kit otherwise)
    if core.TOOLS_DIR not in sys.path:
        sys.path.insert(0, core.TOOLS_DIR)


def _changed(m, lang, **more):
    out = {"data": m.data, "rows": forms.rows(m, lang), "errors": m.check()}
    out.update(more)
    return out


# ---- the mod ------------------------------------------------------------------------------------------------
def m_ping(params, emit):
    return {"studio_sidecar": VERSION, "kit": _kit_version()}


def m_templates(params, emit):
    return [{"id": t, "name": n} for t, n in TEMPLATES]


def m_mod_new(params, emit):
    template = _str(params, "template")
    if template not in dict(TEMPLATES):
        raise Failed("no template {}".format(template))
    try:
        folder = core.new_mod(template, _str(params, "mod_id"), params.get("name") or "", params.get("author") or "",
                              _str(params, "out"))
    except ValueError as e:
        raise Failed(str(e))
    return {"folder": os.path.abspath(folder)}


def m_mod_open(params, emit):
    m = _mod(_str(params, "folder"))
    forms.touch(m, "en")          # the parts the Mod Maker's lists add when it opens a mod, in its order
    return {"id": m.id, "folder": m.folder, "info": m.info, "data": m.data, "errors": m.check()}


def m_mod_check(params, emit):
    # the mod on disk, or (with info and data) the mod as it is being edited, without saving it
    m = _mod(_str(params, "folder"))
    if isinstance(params.get("info"), dict) and isinstance(params.get("data"), dict):
        m.info, m.data = params["info"], params["data"]
    return {"errors": m.check()}


def m_mod_save(params, emit):
    # saved even with mistakes, as the Mod Maker does (the game keeps the mod off until they are fixed)
    folder = os.path.abspath(_str(params, "folder"))
    info, data = params.get("info"), params.get("data")
    if not isinstance(info, dict) or not isinstance(data, dict):
        raise KeyError("info, data")
    m = core.Mod(folder)
    m.info, m.data = info, data
    m.save()
    return {"errors": m.check()}


def m_mod_rows(params, emit):
    m = _edited(params)
    lang = _lang(params)
    return {"data": m.data, "rows": forms.rows(m, lang)}


def m_json_text(params, emit):
    return {"text": _edited(params).json_text()}


def m_json_use(params, emit):
    m = _edited(params)
    lang = _lang(params)
    try:
        forms.use_text(m, _str(params, "text"), lang)
    except ValueError as e:
        raise Failed(str(e))
    return _changed(m, lang)


# ---- the forms and the lists ----------------------------------------------------------------------------------
def _form_args(params):
    kind = _str(params, "kind")
    if kind not in forms.FORMS:
        raise KeyError("kind")
    index = params.get("index")
    return kind, params.get("at"), (index if isinstance(index, dict) else None)


def m_form_spec(params, emit):
    m = _edited(params)
    kind, at, index = _form_args(params)
    try:
        return forms.spec(kind, m, at, index, _lang(params))
    except ValueError as e:
        raise Failed(str(e))


def m_form_apply(params, emit):
    # values: what was typed, as the form's fields have them; read and done as the Mod Maker's OK does
    m = _edited(params)
    kind, at, index = _form_args(params)
    lang = _lang(params)
    values = params.get("values")
    if not isinstance(values, dict):
        raise KeyError("values")
    try:
        fields = forms.spec(kind, m, at, index, lang)["fields"]
        note = forms.apply(kind, m, forms.parse(fields, values), at, lang, index)
    except ValueError as e:
        raise Failed(str(e))
    return _changed(m, lang, note=note or None, changed=note is not None)


def m_list_remove(params, emit):
    m = _edited(params)
    lang = _lang(params)
    forms.remove(m, _str(params, "part"), params.get("at"), lang)
    return _changed(m, lang)


def m_list_move(params, emit):
    m = _edited(params)
    lang = _lang(params)
    by = params.get("by")
    if by not in (-1, 1) or not isinstance(params.get("at"), int):
        raise KeyError("at, by")
    moved = forms.move(m, _str(params, "part"), params["at"], by, lang)
    return _changed(m, lang, moved=moved)


def m_picture_take(params, emit):
    m = _mod(_str(params, "folder"))
    try:
        return {"name": core.take_picture(m, _str(params, "src"))}
    except (ValueError, OSError) as e:
        raise Failed(str(e))


# ---- the game and the zip ---------------------------------------------------------------------------------------
def m_mod_install(params, emit):
    folder, game = _str(params, "folder"), _str(params, "game")
    try:
        said = core.install(folder, game)
    except Exception as e:
        raise Failed(str(e))
    return {"said": said, "exe": core.game_exe(game)}


def m_mod_zip(params, emit):
    try:
        return {"path": core.release_zip(_str(params, "folder"), _str(params, "out"))}
    except ValueError as e:
        raise Failed(str(e))


# ---- moving a mod made without the kit onto it ------------------------------------------------------------------
def m_convert_run(params, emit):
    # the Mod Maker's Convert window: its text box ("shown") and its message line ("said") with the numbers
    _tools()
    import scmk_convert
    src = _str(params, "src").strip()
    out, mod_id, write = (params.get("out") or "").strip(), (params.get("mod_id") or "").strip(), bool(params.get("write"))
    skip = params.get("skip") or []
    if not isinstance(skip, list) or not all(isinstance(x, str) for x in skip):
        raise KeyError("skip")
    if not src or not os.path.isdir(src):
        raise Failed("Choose the mod's folder first.")
    try:
        c, dst = scmk_convert.convert(src, out=out or None, mod_id=mod_id or None, write=write, skip=set(skip))
    except ValueError as e:
        # the converter speaks of --out; here the field is "Put the copy in"
        raise Failed("Not converted: {}".format(str(e).replace(
            "(give another --out)", "(choose another place in Put the copy in, or remove the old copy)")))
    except Exception as e:
        raise Failed("The converter stopped on this mod: {}: {}".format(type(e).__name__, e))
    changes = c.public_changes()
    for ch in changes:
        ch["where"] = c._where(ch["where"])           # the copy's file:line, as the report shows it
    manual = c.manual_items()
    res = {"report": c.report(), "mod_id": c.mod_id, "converted": len(c.converted), "settings": len(c.settings),
           "manual": manual, "manual_count": len(manual), "changes": changes, "dst": dst}
    if not write:
        res.update(shown="PREVIEW: nothing written yet. Convert makes the copy.\n\n" + c.report(), said=None)
    else:
        res.update(shown="Made the copy: {}\nThe report is next to it: {}\n\n{}".format(
            dst, os.path.join(os.path.dirname(dst), "CONVERT_REPORT.txt"), c.report()),
            said="Converted {}: {}. The copy is in {}. Try it in the game, or put it in the game's mods folder "
                 "instead of the old one, with SC Mod Kit.".format(c.mod_id, scmk_convert.summary(c), dst))
    return res


def _mod_json_meta(folder):
    # a folder's mod.json as a dict ({} when there's none or it can't be read)
    try:
        with open(os.path.join(folder, "mod.json"), encoding="utf-8-sig") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _same_path(a, b):
    return os.path.normcase(os.path.realpath(a)) == os.path.normcase(os.path.realpath(b))


def _converter_copy(folder):
    # a folder the converter made: its <prefix>_00_kit.rpy carries the converter's header
    try:
        for n in os.listdir(folder):
            if n.endswith("_00_kit.rpy"):
                with open(os.path.join(folder, n), encoding="utf-8", errors="replace") as f:
                    if "made by SC Mod Kit's scmk_convert.py" in f.read(600):
                        return True
    except OSError:
        pass
    return False


def m_convert_install(params, emit):
    # Try it on a converted copy: the copy into the game (as Try it), and the old mod switched off there, never
    # deleted (the original's folder name, or a mod whose mod.json id or name is the copy's). Never replaces a folder
    # that isn't an earlier copy: the user's original may sit there under the copy's name (any case).
    folder, original, game = _str(params, "folder"), _str(params, "original"), _str(params, "game")
    if not os.path.isfile(os.path.join(folder, "mod.json")):
        raise Failed("There's no converted copy at {} (no mod.json): make the copy first.".format(folder))
    g, f = os.path.normcase(os.path.realpath(game)), os.path.normcase(os.path.realpath(folder))
    try:
        if os.path.commonpath([f, g]) == g:
            raise Failed("The copy is inside the game's folder: make it somewhere else.")
    except ValueError:
        pass                                            # other drives: not inside
    copy_name = os.path.basename(os.path.abspath(folder).rstrip("\\/"))
    mods = os.path.join(game, "mods")
    names = sorted(os.listdir(mods)) if os.path.isdir(mods) else []
    for name in names:
        path = os.path.join(mods, name)
        if os.path.normcase(name) == os.path.normcase(copy_name) and os.path.isdir(path):
            if _same_path(path, original) or not _converter_copy(path):
                raise Failed("{} is already in the game's mods folder and isn't a copy the converter made (it may be "
                             "your original mod): nothing was changed. Rename that folder there, or make the copy "
                             "with another id.".format(path))
    try:
        said = core.install(folder, game)
    except Exception as e:
        raise Failed(str(e))
    meta = _mod_json_meta(folder)
    old_name = os.path.normcase(os.path.basename(os.path.abspath(original).rstrip("\\/")))
    off, why = [], {}
    for name in sorted(os.listdir(mods)):
        path = os.path.join(mods, name)
        if os.path.normcase(name) == os.path.normcase(copy_name) or not os.path.isdir(path):
            continue
        other = _mod_json_meta(path)
        if os.path.normcase(name) == old_name:
            off.append(name)
            why[name] = "the old mod's folder"
        elif ((other.get("id") and other.get("id") == meta.get("id", copy_name))
              or (other.get("name") and other.get("name") == meta.get("name"))):
            off.append(name)
            why[name] = "the same mod name or id as the copy"
    enabled_path = os.path.join(mods, "enabled.json")
    try:
        enabled = json.loads(core._read(enabled_path))
        if not isinstance(enabled, list):
            enabled = []
    except Exception:
        enabled = []
    # what stays on: not the old mod, and the copy once (a name differing only in case is the same folder)
    now = [n for n in enabled if n not in off
           and (n == copy_name or os.path.normcase(n) != os.path.normcase(copy_name))]
    off = [n for n in off if n in enabled]
    if now != enabled:
        core._write(enabled_path, json.dumps(sorted(now), ensure_ascii=False, indent=2))
    said += ["switched {} off ({}; still in the mods folder)".format(n, why[n]) for n in off]
    return {"said": said, "off": off, "exe": core.game_exe(game)}


# ---- machine translation (tools/scmk_translate.py, offline) -----------------------------------------------------
def _translator():
    _tools()
    import scmk_translate
    if TESTING and os.environ.get("SCMK_TRANSLATE_INDEX"):
        scmk_translate.ARGOS_INDEX = os.environ["SCMK_TRANSLATE_INDEX"]
    return scmk_translate


def _langs(params):
    langs = params.get("langs")
    if not isinstance(langs, list) or not langs or any(l not in dict(LANG_NAMES) for l in langs):
        raise KeyError("langs")
    return langs


def m_translate_status(params, emit):
    tr = _translator()
    models = tr.models_dir()
    return {"engine": tr.engine_ready(), "models": models,
            "langs": {c: {"name": n, "ready": bool(tr.find_model(models, c)), "mb": tr.MODEL_MB[c]}
                      for c, n in LANG_NAMES}}


def m_translate_download(params, emit):
    tr = _translator()
    langs, said = _langs(params), []
    models = tr.models_dir()
    missing = [c for c in langs if not tr.find_model(models, c)]
    try:
        tr.setup(missing, models, log=said.append,
                 progress=lambda lang, done, total: emit({"step": "download", "lang": lang, "done": done,
                                                          "total": total}))
    except BaseException as e:           # a SystemExit from the tool too
        raise Failed("It stopped: {}".format(e))
    return {"said": said}


class Heard(object):
    """An engine that says it is still working before each text it translates (a progress line), so a long
    language never looks like a hang to the Studio."""

    def __init__(self, engine, emit, line):
        self.engine, self.emit, self.line = engine, emit, line

    def translate(self, sentences):
        self.emit(dict(self.line))
        return self.engine.translate(sentences)


def m_translate_run(params, emit):
    # the Mod Maker's Translate window: the game's own words, the models, then each language; files written
    tr = _translator()
    langs, folder, game, force = _langs(params), _str(params, "folder"), (params.get("game") or "").strip(), \
        bool(params.get("force"))
    names = dict(LANG_NAMES)
    if tr.engine_ready():
        raise Failed("Machine translation can't run here: {}.".format(tr.engine_ready()))
    models = tr.models_dir()
    missing = [c for c in langs if not tr.find_model(models, c)]
    if missing:
        raise Failed("Download the models first: {}.".format(", ".join(names[c] for c in missing)))
    try:
        words = {}
        if game:
            emit({"step": "say", "text": "Reading the game's own words...", "done": 0, "total": len(langs)})
            texts = tr.game_texts(game)
            words = {l: tr.game_glossary(texts, l) for l in langs}
        engines = {}
        for l in langs:
            emit({"step": "say", "text": "Loading the {} model...".format(names[l]), "done": 0, "total": len(langs)})
            engines[l] = tr.Engine(tr.find_model(models, l))
        done = []
        for i, l in enumerate(langs):
            line = {"step": "translate", "lang": l, "text": "Translating into {}...".format(names[l]), "done": i,
                    "total": len(langs)}
            emit(line)
            heard = dict(engines, **{l: Heard(engines[l], emit, line)})
            done += tr.translate_mod(folder, [l], heard, words, force, log=lambda s: None)
    except BaseException as e:
        raise Failed("It stopped: {}".format(e))
    return {"written": sorted(set(os.path.relpath(p, folder).replace(os.sep, "/") for p, _ in done))}


# ---- rigs (scmk_rig_project.py: the rig's files as a model, and back) -------------------------------------------
def _rigs():
    import scmk_rig_project
    return scmk_rig_project


def _rig_model(params):
    m = params.get("model")
    if not isinstance(m, dict):
        raise KeyError("model")
    return m


def m_rig_open(params, emit):
    try:
        return _rigs().open_rig(_str(params, "folder"))
    except ValueError as e:
        raise Failed(str(e))


def m_rig_new(params, emit):
    rp = _rigs()
    try:
        rp.new_rig(_str(params, "folder"), params.get("picture"), params.get("size"))
        return rp.open_rig(params["folder"])
    except ValueError as e:
        raise Failed(str(e))


def m_rig_save(params, emit):
    try:
        return _rigs().save_rig(_str(params, "folder"), _rig_model(params), params.get("picture"))
    except ValueError as e:
        raise Failed(str(e))


def m_rig_preview(params, emit):
    try:
        return _rigs().preview_rig(_str(params, "folder"), _rig_model(params))
    except ValueError as e:
        raise Failed(str(e))


def m_rig_import(params, emit):
    try:
        return _rigs().import_rig(_str(params, "source"), _str(params, "folder"), params.get("picture"),
                                  params.get("size"))
    except ValueError as e:
        raise Failed(str(e))


def m_rig_export(params, emit):
    try:
        return _rigs().export_rig(_str(params, "folder"), _str(params, "to"))
    except ValueError as e:
        raise Failed(str(e))


def m_rig_check(params, emit):
    try:
        return {"errors": _rigs().check_rig(_str(params, "folder"), _rig_model(params))}
    except ValueError as e:
        raise Failed(str(e))


# ---- test only ----------------------------------------------------------------------------------------------------
# ---- AI fill (rigs stage 2): the person's own ComfyUI ------------------------------------------------------------
def m_rig_ai_models(params, emit):
    import scmk_ai_fill as ai
    try:
        return {"checkpoints": ai.models(_str(params, "address"))}
    except ai.Failed as e:
        raise Failed(str(e))


def m_rig_ai_fill(params, emit):
    # a long job, run in the Studio's second sidecar so the first stays free; a stop file ends it
    import base64
    import scmk_ai_fill as ai
    seed = params.get("seed")
    if not isinstance(seed, int) or isinstance(seed, bool):
        raise KeyError("seed")
    try:
        crop = base64.b64decode(_str(params, "crop_png_b64"), validate=True)
        mask = base64.b64decode(_str(params, "mask_png_b64"), validate=True)
    except ValueError:
        raise KeyError("crop_png_b64")
    try:
        out = ai.fill(_str(params, "address"), _str(params, "checkpoint"), _str(params, "words"), seed, crop, mask,
                      _str(params, "cancel_file"), emit)
    except ai.Failed as e:
        raise Failed(str(e))
    return {"png_b64": base64.b64encode(out).decode("ascii"), "seed": seed}


def m_debug_sleep(params, emit):
    time.sleep(float(params.get("seconds", 30)))
    return {}


def m_debug_crash(params, emit):
    os._exit(3)


def m_debug_stderr(params, emit):
    # bytes that aren't UTF-8 on stderr, as a traceback in the console's code page can be, then a failure
    sys.stderr.buffer.write(b"caf\xe9 \xff\n")
    sys.stderr.flush()
    raise RuntimeError("café failed")


def m_debug_progress(params, emit):
    n, every = int(params.get("n", 3)), float(params.get("every", 1))
    for i in range(1, n + 1):
        time.sleep(every)
        emit({"step": "test", "done": i, "total": n})
    return {"sent": n}


METHODS = {"ping": m_ping, "templates": m_templates, "mod.new": m_mod_new, "mod.open": m_mod_open,
           "mod.check": m_mod_check, "mod.save": m_mod_save, "mod.rows": m_mod_rows, "json.text": m_json_text,
           "json.use": m_json_use, "form.spec": m_form_spec, "form.apply": m_form_apply,
           "list.remove": m_list_remove, "list.move": m_list_move, "picture.take": m_picture_take,
           "mod.install": m_mod_install, "mod.zip": m_mod_zip, "convert.run": m_convert_run,
           "convert.install": m_convert_install,
           "translate.status": m_translate_status, "translate.download": m_translate_download,
           "translate.run": m_translate_run, "rig.open": m_rig_open, "rig.new": m_rig_new, "rig.save": m_rig_save,
           "rig.check": m_rig_check, "rig.preview": m_rig_preview,
           "rig.import": m_rig_import, "rig.export": m_rig_export,
           "rig.ai_models": m_rig_ai_models, "rig.ai_fill": m_rig_ai_fill}
if TESTING:                    # the tests: a hang, a crash, odd stderr, progress lines, the libraries hidden
    METHODS.update({"debug.sleep": m_debug_sleep, "debug.crash": m_debug_crash, "debug.stderr": m_debug_stderr,
                    "debug.progress": m_debug_progress})
    if os.environ.get("SCMK_TRANSLATE_HIDE") == "1":
        sys.modules["ctranslate2"] = None
        sys.modules["sentencepiece"] = None


def _error(rid, kind, message):
    return {"id": rid, "error": {"message": message, "kind": kind}}


def handle(line, write=None):
    """One request line in, one answer line out (returned); progress lines before it go to write(line)."""
    try:
        req = json.loads(line)
    except ValueError as e:
        return json.dumps(_error(None, "bad_request", "not JSON: {}".format(e)), ensure_ascii=False)
    if not isinstance(req, dict):
        return json.dumps(_error(None, "bad_request", "a request is a JSON object"), ensure_ascii=False)
    rid = req.get("id")
    fn = METHODS.get(req.get("method"))
    if fn is None:
        return json.dumps(_error(rid, "bad_request", "no method {!r}".format(req.get("method"))), ensure_ascii=False)
    params = req.get("params") or {}

    def emit(progress):
        if write is not None:
            write(json.dumps({"id": rid, "progress": progress}, ensure_ascii=False))

    try:
        if not isinstance(params, dict):
            raise KeyError("params")
        out = {"id": rid, "result": fn(params, emit)}
    except KeyError as e:
        out = _error(rid, "bad_request", "missing or wrong parameter: {}".format(e.args[0] if e.args else e))
    except Failed as e:
        out = _error(rid, "failed", str(e))
    except Exception as e:
        out = _error(rid, "failed", "{}: {}".format(type(e).__name__, e))
        try:
            traceback.print_exc(file=sys.stderr)          # for the Studio's "it stopped" message; never fatal
        except Exception:
            pass
    try:
        return json.dumps(out, ensure_ascii=False, allow_nan=False)
    except ValueError:
        # a NaN or Infinity got in (a text that Python's json reads): the core can't read such a line
        return json.dumps(_error(rid, "failed", "a number in it is NaN or Infinity, which is not valid JSON"),
                          ensure_ascii=False)


def main():
    stdin = io.TextIOWrapper(sys.stdin.buffer, encoding="utf-8", newline="\n")
    stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", newline="\n", write_through=True)
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace", line_buffering=True)
    sys.stdout = sys.stderr          # a print() in a tool must never land among the answers

    def write(text):
        stdout.write(text + "\n")
        stdout.flush()

    for line in stdin:
        line = line.strip()
        if line:
            write(handle(line, write))


if __name__ == "__main__":
    main()
