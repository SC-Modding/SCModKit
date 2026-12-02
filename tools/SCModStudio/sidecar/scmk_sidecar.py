"""SC Mod Studio's sidecar: the Mod Maker's core (scmk_maker_core.py, here) behind a small JSON-over-stdio server.

The Studio's Rust core starts it and sends one request per line on stdin; it answers each with one line on stdout:

    {"id": 1, "method": "mod.open", "params": {"folder": "C:/mods/MyMod"}}
    {"id": 1, "result": {"id": "MyMod", "info": {...}, "data": {...}, "errors": []}}
    {"id": 1, "error": {"message": "...", "kind": "bad_request" | "failed"}}

A line that isn't a request gets an error with "id": null; nothing a request does stops the server. Lines are UTF-8
whatever the console's code page. Run it by hand: python -I scmk_sidecar.py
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

VERSION = "0.1.0"
TEMPLATES = [("NoCodeRules", "Rules: when something happens, change the heroine's numbers"),
             ("NoCodeBalance", "Numbers: give some of the game's numbers new values"),
             ("NoCodePictures", "Pictures: a picture pack with an on/off switch")]


class Failed(Exception):
    """A request that was understood but couldn't be done: its message goes to the Studio as it is."""


def _kit_version():
    text = open(os.path.join(core.KIT_DIR, "scmk_00_core.rpy"), encoding="utf-8").read()
    return re.search(r'SCMK_VERSION = "([^"]+)"', text).group(1)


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
            json.loads(core._read(os.path.join(folder, f)))
        except ValueError as e:
            raise Failed("{} in {} is not valid JSON: {}".format(f, os.path.basename(folder), e))
    return core.Mod(folder)


def _str(params, key):
    v = params.get(key)
    if not isinstance(v, str):
        raise KeyError(key)
    return v


def m_ping(params):
    return {"studio_sidecar": VERSION, "kit": _kit_version()}


def m_templates(params):
    return [{"id": t, "name": n} for t, n in TEMPLATES]


def m_mod_new(params):
    template = _str(params, "template")
    if template not in dict(TEMPLATES):
        raise Failed("no template {}".format(template))
    try:
        folder = core.new_mod(template, _str(params, "mod_id"), params.get("name") or "", params.get("author") or "",
                              _str(params, "out"))
    except ValueError as e:
        raise Failed(str(e))
    return {"folder": os.path.abspath(folder)}


def m_mod_open(params):
    m = _mod(_str(params, "folder"))
    return {"id": m.id, "folder": m.folder, "info": m.info, "data": m.data, "errors": m.check()}


def m_mod_check(params):
    # the mod on disk, or (with info and data) the mod as it is being edited, without saving it
    m = _mod(_str(params, "folder"))
    if isinstance(params.get("info"), dict) and isinstance(params.get("data"), dict):
        m.info, m.data = params["info"], params["data"]
    return {"errors": m.check()}


def m_mod_save(params):
    folder = os.path.abspath(_str(params, "folder"))
    info, data = params.get("info"), params.get("data")
    if not isinstance(info, dict) or not isinstance(data, dict):
        raise KeyError("info, data")
    m = core.Mod(folder)
    m.info, m.data = info, data
    errors = m.check()
    if not errors:
        m.save()
    return {"errors": errors}


def m_debug_sleep(params):
    time.sleep(float(params.get("seconds", 30)))
    return {}


def m_debug_crash(params):
    os._exit(3)


def m_debug_stderr(params):
    # bytes that aren't UTF-8 on stderr, as a traceback in the console's code page can be, then a failure
    sys.stderr.buffer.write(b"caf\xe9 \xff\n")
    sys.stderr.flush()
    raise RuntimeError("café failed")


METHODS = {"ping": m_ping, "templates": m_templates, "mod.new": m_mod_new, "mod.open": m_mod_open,
           "mod.check": m_mod_check, "mod.save": m_mod_save}
if os.environ.get("SCMK_SIDECAR_TEST") == "1":           # the Rust core's tests: a hang, a crash, odd stderr
    METHODS.update({"debug.sleep": m_debug_sleep, "debug.crash": m_debug_crash, "debug.stderr": m_debug_stderr})


def _error(rid, kind, message):
    return {"id": rid, "error": {"message": message, "kind": kind}}


def handle(line):
    """One request line in, one answer line out."""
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
    try:
        if not isinstance(params, dict):
            raise KeyError("params")
        out = {"id": rid, "result": fn(params)}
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
    return json.dumps(out, ensure_ascii=False)


def main():
    stdin = io.TextIOWrapper(sys.stdin.buffer, encoding="utf-8", newline="\n")
    stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", newline="\n", write_through=True)
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace", line_buffering=True)
    for line in stdin:
        line = line.strip()
        if line:
            stdout.write(handle(line) + "\n")
            stdout.flush()


if __name__ == "__main__":
    main()
