#=============================================================================
# scmk_64_bugreport.rpy  (SC Mod Kit)
#=============================================================================
#
# Bug reports for the game's creator, made by the kit: the player writes nothing,
# and the kit takes no screenshot.
#
# While the game runs, the kit keeps the last steps in memory, as text only: the
# places in the story (labels) and the buttons the player clicks, with their words
# and what they do. Nothing is written to disk.
#
# A report is made only with the player's yes: when the game itself has an error,
# crash help asks first (or, if the player chose so on the Game page, makes it by
# itself, or never); or the player presses the report key (Shift + F12 by default). It is
# one text file in the game folder's bug_reports, written for the developer to fix it:
#   at the top, only what's needed: the problem (or the error in one line), the script
#   position and screens, day and difficulty, any picture the game can't find, short
#   steps to make it happen again (from the new game or loaded save, each click with
#   what it sets and what it opens), and the other mods that are on.
#   Below a line, the details, only if needed: versions, every label the story passed,
#   click by click, what was on screen as text (texts and picture file names: no image
#   is copied), the error in full, and only the errors and warnings of the mods' logs.
# Against false reports: a "Check first" list names what may cause it instead of the game (mods that change
#   pictures on screen, numbers, rules or functions, a mod's own screen open, a save from an older version, the
#   console used); the same error is one report a session; the report key needs the player's own words.
# The player's folder and user names are taken out. Nothing is sent: the player
# sends the file.

init -900 python:
    import os as _scmk_bos
    import time as _scmk_btime

    # ---- plain Python, so the self-tests can check it --------------------------------
    def scmk_bug_clean(text, basedir="", home=""):
        # the player's folders out of paths: the game folder becomes <game>, the user folder ~
        text = text or ""
        for path, short in ((basedir, "<game>"), (home, "~")):
            if not path:
                continue
            for p in {path, path.replace("\\", "/"), path.replace("/", "\\")}:
                if len(p) > 3:
                    text = text.replace(p, short)
        return text

    def scmk_bug_what(error):
        # an error's traceback in one line: "NameError: name 'x' is not defined (game/a.rpy, line 24)"
        import re as _re
        lines = [l.rstrip() for l in (error or "").splitlines() if l.strip()]
        lines = [l for l in lines if not l.startswith("-- Full")]
        cut = next((i for i, l in enumerate(lines) if l.startswith("Traceback (most recent")), len(lines))
        head = lines[:cut]                       # the short traceback, before the full one
        if not head:
            return ""
        last = head[-1].strip()
        where = None
        for l in reversed(head):
            m = _re.match(r'\s*File "([^"]+)", line (\d+)', l)
            if m:
                where = "{}, line {}".format(m.group(1), m.group(2))
                break
        return "{} ({})".format(last, where) if where else last

    def _scmk_short(v, n=40):
        s = v if isinstance(v, str) else repr(v)
        s = " ".join(s.split())
        return s if len(s) <= n else s[:n - 3] + "..."

    def _scmk_thing(v):
        # a value in a few words: numbers and texts as they are, the game's objects by their key or name
        if v is None or isinstance(v, (bool, int, float, str)):
            return _scmk_short(v, 30)
        for attr in ("key", "name", "id"):
            x = getattr(v, attr, None)
            if isinstance(x, str):
                return x
        return type(v).__name__

    def scmk_bug_action_text(a):
        # what a button does, in a few words: Jump(x), SetVariable(game.location = church), Function go_to(church)
        if a is None:
            return ""
        if isinstance(a, (list, tuple)):
            return ", ".join(t for t in (scmk_bug_action_text(x) for x in a) if t)
        cls = type(a).__name__
        for attr in ("label", "screen", "screen_name", "variable", "name", "field"):
            v = getattr(a, attr, None)
            if isinstance(v, str):
                if hasattr(a, "value") and attr in ("variable", "field", "name"):
                    return "{}({} = {})".format(cls, _scmk_short(v), _scmk_thing(getattr(a, "value")))
                return "{}({})".format(cls, _scmk_short(v))
        f = getattr(a, "callable", None)
        if f is not None:
            args = [_scmk_short(x, 20) for x in (getattr(a, "args", ()) or ())]
            args += ["{}={}".format(k, _scmk_short(v, 20)) for k, v in (getattr(a, "kwargs", {}) or {}).items()]
            return "{} {}({})".format(cls, getattr(f, "__name__", "?"), ", ".join(args))
        if cls == "Return":
            return "Return({})".format(_scmk_short(getattr(a, "value", None)))
        return cls

    # ---- the steps, in the words a developer would use to make it happen again ------------
    def _scmk_bug_parts(s):
        # a click's words and action (steps made from text alone keep them only in "text")
        if "words" in s or "act" in s:
            return s.get("words") or "", s.get("act") or ""
        text = s.get("text", "")
        head, _, act = text.partition("  -> ")
        words = head[len('clicked "'):-1] if head.startswith('clicked "') and head.endswith('"') else ""
        return words, act

    def _scmk_bug_place(s):
        return s.get("label") or s.get("text", "").replace("the story went to ", "")

    def _scmk_bug_plain_act(act):
        # what a button sets, in plain words ("game.location = church"); its jumps are said by where it leads
        import re as _re
        out = []
        for p in [p.strip() for p in _re.split(r",\s*(?![^()]*\))", act or "") if p.strip()]:
            if p.startswith(("Jump(", "Call(", "Return(")):
                continue
            m = _re.match(r"\w+\((.*)\)$", p)
            out.append(m.group(1) if m and "=" in m.group(1) else p)
        return _scmk_short(", ".join(out), 60)

    def _scmk_bug_click_line(s, after, last=False):
        # "On map_screen, click "Chapel" (sets x = 1). Then church_screen opens, at game/church.rpy:5."
        words, act = _scmk_bug_parts(s)
        if words:
            line = 'click "{}"'.format(words)
        elif s.get("pic"):
            line = "click the button showing {}".format(s["pic"])
        else:
            line = "click a button"
        on = s.get("on") or []
        on = [on] if isinstance(on, str) else list(on)
        if len(on) > 1:                         # in a screen that another one uses: the one the click closed
            closed = [x for x in on if after and x not in set(after.get("screens") or ())]
            on = closed or on
        line = "On {}, {}".format(on[0], line) if on else line[0].upper() + line[1:]
        plain = _scmk_bug_plain_act(act)
        if plain:
            line += " (sets {})".format(plain) if "=" in plain else " ({})".format(plain)
        line += "."
        if after:
            now = s.get("now") or {}
            opened = [x for x in after.get("screens") or () if x not in set(now.get("screens") or ())]
            where = after.get("where") if not last and after.get("where") != now.get("where") else ""
            if opened:
                line += " Then {} {}".format(" and ".join([", ".join(opened[:-1]), opened[-1]] if len(opened) > 1 else opened),
                                             "opens" if len(opened) == 1 else "open")
                line += ", at {}.".format(where) if where else "."
            elif where:
                line += " Then the script is at {}.".format(where)
        return line

    SCMK_BUG_REPRO_CLICKS = 10

    def scmk_bug_repro(steps, begin=None, now=None):
        # how to make it happen again: from the new game or the loaded save, each click and what it opened
        lines = []
        if begin:
            day = begin.get("day")
            if day is None:
                day = next((s.get("day") for s in steps if s.get("day") is not None), None)
            lines.append("Start a new game." if begin.get("kind") == "new" else
                         "Load the player's save{} (ask them for it if needed).".format(
                             " from day {}".format(day) if day is not None else ""))
        clicks = [s for s in steps if s.get("kind") == "click"]
        if len(clicks) > SCMK_BUG_REPRO_CLICKS:
            lines.append("Play on ({} more clicks, listed in the details)".format(len(clicks) - SCMK_BUG_REPRO_CLICKS))
        for i, s in enumerate(clicks):
            if i < len(clicks) - SCMK_BUG_REPRO_CLICKS:
                continue
            after = clicks[i + 1].get("now") if i + 1 < len(clicks) else now
            lines.append(_scmk_bug_click_line(s, after, last=i + 1 == len(clicks)))
        return lines

    def _scmk_bug_trace(steps, begin):
        # the details: every label the story passed, grouped by the click that led there
        rows = [[(begin or {}).get("kind") == "new" and "New game" or (begin and "Loaded a save") or "Before the first click", []]]
        for s in steps:
            if s.get("kind") == "click":
                words, act = _scmk_bug_parts(s)
                rows.append(['{} day {}  click {}{}'.format(s.get("t", "?"), s.get("day", "?"),
                                                           '"{}"'.format(words) if words else "a button",
                                                           "  -> " + act if act else ""), []])
            elif s.get("kind") == "place":
                rows[-1][1].append(_scmk_bug_place(s))
        out = []
        for head, labels in rows:
            if len(labels) > 14:
                labels = labels[:6] + ["..."] + labels[-7:]
            if labels or head != rows[0][0]:
                out.append("  {}: {}".format(head, " > ".join(labels) if labels else "(no label)"))
        return out

    SCMK_BUG_LOG_WORDS = ("error", "fail", "warn", "can't", "cannot", "couldn't", "not found", "missing",
                          "traceback", "exception", "clash", "problem")
    SCMK_BUG_LOG_SKIP = ("player chose", "bug report made")       # the kit noting the report itself

    def _scmk_bug_tb(err):
        # Python's ~~~^^^ markers under a traceback's lines are left out: they point at code, not at the bug
        return "\n".join(l for l in err.rstrip().splitlines() if l.strip(" ~^") or not l.strip())

    def scmk_bug_report_text(info):
        # info: a dict (see _scmk_bug_info). In English, for the game's creator: what they need to fix it
        # first, and below a line, the details, only if they need them.
        L = []
        add = L.append
        about = info.get("about")                    # None: the game; else (folder, name, version, author)
        err = info.get("error") or ""
        if about:
            add("Bug report for the mod {} {} (by {}), in Saintly Corruption {}".format(
                about[1], about[2] or "?", about[3] or "?", info.get("game", "?")))
        else:
            add("Saintly Corruption {}: bug report".format(info.get("game", "?")))
        add("Made by SC Mod Kit {} (a fan-made mod, not part of the game) {}.".format(
            info.get("kit", "?"), "after an error in the game" if err else "when the player pressed the report key"))
        add("")

        rows = []
        if err:
            rows.append(("Error", scmk_bug_what(err) or "see the error in full, in the details"))
        else:
            wrong = (info.get("wrong") or "").strip()
            rows.append(("Problem", wrong or "the player saw something wrong here (ask them what it was)"))
            if (info.get("expect") or "").strip():
                rows.append(("Expected", info["expect"].strip()))
        if info.get("where"):
            rows.append(("Where", info["where"]))
        if info.get("screens"):
            rows.append(("Screens", ", ".join(info["screens"])))
        if info.get("said"):
            rows.append(("Last line", info["said"]))
        game = ["day {}".format(info["day"]) if info.get("day") not in (None, "?") else "",
                "{} difficulty".format(info["difficulty"]) if info.get("difficulty") not in (None, "?") else "",
                "language {}".format(info["lang"]) if info.get("lang") else ""]
        if any(game):
            rows.append(("Game", ", ".join(x for x in game if x)))
        onscreen = info.get("onscreen") or []
        missing = [l.split("   MISSING")[0][len("picture "):] for _, ls in onscreen for l in ls if "MISSING" in l]
        if missing:
            rows.append(("Missing", "the game can't find " + ", ".join(missing)))
        for k, v in rows:
            add("{:<10} {}".format(k + ":", str(v).replace("\n", "\n" + " " * 11)))

        checks = scmk_bug_check_lines(info.get("facts") or {}, info.get("game"), about[1] if about else None)
        if checks:
            add("")
            add("Check first (these, not the game, may cause it):")
            for c in checks:
                add("  - " + c)

        add("")
        add("Steps to make it happen again:")
        steps = info.get("steps") or []
        repro = scmk_bug_repro(steps, info.get("begin"), {"screens": info.get("screens"), "where": info.get("where")})
        repro.append("The error happens." if err else "Here the player sees the problem.")
        for i, line in enumerate(repro, 1):
            add("  {}. {}".format(i, line))
        how = (info.get("how") or "").strip()
        if how and how != (info.get("how_auto") or "").strip():
            add("")
            add("The player's own words on how they got there:")
            for line in how.splitlines():
                add("  " + line)
        if info.get("crash_save"):
            add("")
            add("A save from that moment is in the player's Load list (\"Crash save\"): ask them for it if it helps.")

        mods = info.get("mods") or []
        others = [m for m in mods if m[0] != "SCModKit" and not (about and m[0] == about[0])]
        add("")
        if others:
            add("Other mods on: {}. If it might come from one, try it with only SC Mod Kit on.".format(
                ", ".join("{} {}".format(n or f, v or "?") for f, v, n in others)))
        elif not about:
            add("No other mods on, only SC Mod Kit.")
        hooks = info.get("hooks") or []
        for target, who in hooks:
            if err and target.rsplit(".", 1)[-1] in err:
                add("The error passes through {}, which {} change{} while running.".format(
                    target, ", ".join(who), "s" if len(who) == 1 else ""))

        add("")
        add("-------- Details (only if you need them) --------")
        add("Versions: game {}, SC Mod Kit {}, Ren'Py {}, {}. Made {}.".format(
            info.get("game", "?"), info.get("kit", "?"), info.get("renpy", "?"), info.get("system", "?"), info.get("date", "?")))
        if info.get("perf"):
            add("Performance: " + info["perf"])
        if mods:
            add("Mods on: " + ", ".join("{} {}".format(f, v or "?") for f, v, n in mods))
        if hooks:
            add("Game functions mods change while running (the game's files are untouched): " +
                "; ".join("{} ({})".format(t, ", ".join(w)) for t, w in hooks))
        trace = _scmk_bug_trace(steps, info.get("begin"))
        if trace:
            add("")
            add("Labels the story passed, click by click (oldest first):")
            L.extend(trace)
        if "onscreen" in info:
            add("")
            if not onscreen:
                add("On screen: nothing readable (no text or picture names).")
            else:
                add("On screen at that moment (texts, and the file names of the pictures; no image is included):")
                for group, lines in onscreen:
                    texts = [l[1:-1] for l in lines if l.startswith('"')]
                    pics = [l for l in lines if not l.startswith('"')]
                    add("  [{}]".format(group))
                    if texts:
                        add("    texts: " + " | ".join(texts))
                    for p in pics:
                        add("    " + p)
        if err:
            add("")
            add("The error in full:")
            add(_scmk_bug_tb(err))
        for name, text in info.get("logs") or []:
            bad = [l for l in text.splitlines() if any(w in l.lower() for w in SCMK_BUG_LOG_WORDS)
                   and not any(w in l.lower() for w in SCMK_BUG_LOG_SKIP)]
            add("")
            if bad:
                add("Log of {}: its errors and warnings".format(name))
                L.extend("  " + l for l in bad[-10:])
            else:
                add("Log of {}: no errors or warnings in its last lines.".format(name))
        return "\n".join(L) + "\n"

    def scmk_bug_check_lines(facts, game=None, about=None):
        # the usual causes of a report that isn't the game's bug, from what the kit knows (see _scmk_bug_facts);
        # a report about a mod leaves out that mod's own lines
        out = []
        by_mod = {}
        for pic, mod in facts.get("pics") or ():
            if mod != about:
                by_mod.setdefault(mod, []).append(pic)
        for mod, pics in sorted(by_mod.items()):
            out.append("{} changes pictures on screen ({}). If the problem is in a picture, it is likely that "
                       "mod's: send the report to its author.".format(mod, ", ".join(pics[:4]) + (", ..." if len(pics) > 4 else "")))
        for screen, mod in facts.get("screens") or ():
            if mod != about:
                out.append("A screen of the mod {} is open ({}). If the problem is in it, send the report to that "
                           "mod's author.".format(mod, screen))
        for mod, what in facts.get("changers") or ():
            if mod != about:
                out.append("{} changes {} while the game runs. Does it happen with that mod off?".format(mod, what))
        old = facts.get("save_version")
        if old and game and str(old) != str(game):
            out.append("This game was loaded from a save made in version {} (the game is now {}). An old save can hold "
                       "values this version doesn't expect: does it happen in a new game?".format(old, game))
        missing = facts.get("game_missing") or ()
        if missing:
            out.append("This game version doesn't have {} the kit relies on ({}). The game may have changed: an "
                       "SC Mod Kit update may be needed.".format(
                           "a name" if len(missing) == 1 else "{} names".format(len(missing)),
                           ", ".join("{} {}".format(k, n) for k, n in missing[:4]) + (", ..." if len(missing) > 4 else "")))
        if facts.get("console"):
            out.append("Ren'Py's console was opened this session, so values may have been changed by hand.")
        return out

    def scmk_bug_sig(error="", wrong="", where=""):
        # the same error, or the same words at the same place, is one report a session
        if error:
            return "error: " + (scmk_bug_what(error) or error.strip()[-200:])
        return "said: {} @ {}".format(" ".join((wrong or "").lower().split()), where or "")

    # ---- the last steps, kept in memory as text -----------------------------------------------
    SCMK_BUG = {"steps": [], "hooked": False, "begin": None, "loaded": None, "loading": None, "console": False, "made": {},
                "dup": False}
    SCMK_BUG_KEEP = 80

    def scmk_bug_mode():
        return scmk_get("scmk_g_bug_mode", "ask")

    def _scmk_bug_day():
        try:
            return scmk.game.day
        except Exception:
            return None

    def _scmk_bug_add(kind, text, **more):
        if scmk_bug_mode() == "off":
            return
        steps = SCMK_BUG["steps"]
        if steps and steps[-1]["kind"] == kind and steps[-1]["text"] == text:
            return
        s = {"t": _scmk_btime.strftime("%H:%M:%S"), "day": _scmk_bug_day(), "kind": kind, "text": text}
        s.update(more)
        steps.append(s)
        del steps[:-SCMK_BUG_KEEP]

    def _scmk_bug_begin(kind):
        # a new game or a loaded save: what came before it can't matter to the steps, so they start again here
        SCMK_BUG["steps"] = []
        SCMK_BUG["begin"] = {"kind": kind, "day": _scmk_bug_day(), "t": _scmk_btime.strftime("%H:%M:%S")}
        if kind == "new":
            SCMK_BUG["loaded"] = None
            renpy.store.scmk_bug_began = renpy.config.version     # kept in the saves of this playthrough

    def _scmk_bug_label(name, abnormal):
        if name == "_console":
            SCMK_BUG["console"] = True
        if name.startswith("_") or name.startswith("scmk"):
            return
        top = name.split(".")[0]
        steps = SCMK_BUG["steps"]
        if top == "start" and not (steps and _scmk_bug_place(steps[-1]).split(".")[0] == "start"):
            _scmk_bug_begin("new")
        _scmk_bug_add("place", "the story went to " + name, label=name)

    config.label_callbacks.append(_scmk_bug_label)
    def _scmk_bug_after_load():
        # the load happened: the save noted when it was asked for is the one loaded (a load the save's-mods
        # warning stopped, then cancelled, never gets here, so the note of the save loaded before stays)
        if SCMK_BUG.get("loading") is not None:
            SCMK_BUG["loaded"] = SCMK_BUG["loading"]
            SCMK_BUG["loading"] = None
        _scmk_bug_begin("load")

    config.after_load_callbacks.append(_scmk_bug_after_load)

    def _scmk_bug_hook_load():
        # which save is loaded, and the game version it was made in (from the save's own record)
        if SCMK_BUG.get("load_hooked"):
            return

        def scmk_note_load(original, filename, *args, **kwargs):
            try:
                j = renpy.slot_json(filename) or {}
                SCMK_BUG["loading"] = {"slot": filename, "version": j.get("_version")}
            except Exception:
                pass
            return original(filename, *args, **kwargs)

        SCMK_BUG["load_hooked"] = scmk.me.wrap(renpy, "load", scmk_note_load)

    def _scmk_bug_mod_screens_open(showing):
        # [(screen, folder, name)]: mods' own screens that are open. A small screen a mod only attaches to a
        # game screen (a button on the map) doesn't count: the player is still looking at the game's screen.
        out = []
        try:
            attached = set(a.tag for a in SCMK_ATTACH)
            showing = set(showing)
            mods = scmk.active_mods()
            for folder in sorted(mods):
                if folder == scmk.me.folder:
                    continue
                for s in scmk_mod_screens(folder):
                    if s in showing and s not in attached:
                        out.append((s, folder, mods[folder].get("name") or folder))
            # a mod's window the kit draws for it (MOD.window)
            for tag in sorted(showing):
                e = SCMK_UI_TAGS.get(tag)
                if e is not None and e.kind == "window" and tag not in attached:
                    out.append(("window " + e.name, e.mod.folder or e.mod.id, e.mod.name))
        except Exception:
            pass
        return out

    def _scmk_bug_facts(info):
        # what the kit knows that could cause the problem instead of the game: for scmk_bug_check_lines
        names = {}
        for m in getattr(scmk, "mods", {}).values():
            names[m.id] = m.name
        kit = scmk.me.id
        facts = {"pics": [], "screens": [], "changers": [], "console": SCMK_BUG["console"]}
        pics = [l[len("picture "):].split("   MISSING")[0] for _, ls in info.get("onscreen") or [] for l in ls
                if l.startswith("picture ")]
        for p in pics:
            for find in (_scmk_swap_find, SCMK_PIC_EDITS.get):
                e = find(p)
                if not e:
                    continue
                mod, when = e[0], e[2]
                try:
                    on = mod.enabled and (when is None or when())
                except Exception:
                    on = False
                if on and mod.id != kit:
                    facts["pics"].append((p, mod.name))
                    break
        facts["screens"] = [(s, name) for s, folder, name in _scmk_bug_mod_screens_open(info.get("screens") or ())]
        what = {}
        for h in SCMK_HOOKS:
            if h.active and h.mod != kit:
                what.setdefault(names.get(h.mod, h.mod), set()).add("game functions")
        for e in SCMK_IMAGES.values():
            if e.active and e.mod.enabled and e.installed is not None and e.mod.id != kit:
                what.setdefault(names.get(e.mod.id, e.mod.id), set()).add("game pictures")
        for m, _n in SCMK_DATA.get("numbers", []):
            if m.enabled:
                what.setdefault(m.name, set()).add("game numbers")
        for m in getattr(scmk, "mods", {}).values():
            if m.enabled and m.id != kit and (getattr(m, "_data", None) or {}).get("rules"):
                what.setdefault(m.name, set()).add("game values (its rules)")
        facts["changers"] = [(k, " and ".join(sorted(v))) for k, v in sorted(what.items())]
        began = getattr(renpy.store, "scmk_bug_began", None)
        loaded = (SCMK_BUG["loaded"] or {}).get("version") if (SCMK_BUG["begin"] or {}).get("kind") == "load" else None
        facts["save_version"] = loaded or (began if (SCMK_BUG["begin"] or {}).get("kind") == "load" else None)
        facts["game_missing"] = [(k, n) for k, n, _w in SCMK_GAME_MISSING]
        return facts

    def _scmk_bug_now():
        # the screens shown and the script position, now: what a click changed is told from two of these
        try:
            screens = sorted(t for t in renpy.get_showing_tags("screens") if not str(t).startswith("scmk"))
        except Exception:
            screens = []
        where = ""
        try:
            fn, line = renpy.get_filename_line()
            if fn and fn != "unknown":
                where = "{}:{}".format(fn, line)
        except Exception:
            pass
        return {"screens": screens, "where": where}

    def _scmk_bug_texts(d, out, depth=0):
        if d is None or depth > 8:
            return
        if isinstance(d, renpy.text.text.Text):
            try:
                out.append("".join(s for s in d.text if isinstance(s, str)))
            except Exception:
                pass
        try:
            kids = d.visit()
        except Exception:
            kids = []
        for c in kids or []:
            _scmk_bug_texts(c, out, depth + 1)

    def _scmk_bug_click(button):
        if scmk_bug_mode() == "off":
            return
        try:
            if set(renpy.get_showing_tags("screens")) & set(SCMK_KIT_WINDOWS):
                return                              # the kit's own windows are not the player's steps
        except Exception:
            pass
        act = scmk_bug_action_text(button.clicked)
        words = []
        _scmk_bug_texts(button, words)
        words = " ".join(w.strip() for w in words if w.strip())
        words = _scmk_short(renpy.filter_text_tags(words, allow=[]), 60) if words else ""
        text = 'clicked "{}"'.format(words) if words else "clicked a button"
        if act:
            text += "  -> " + act
        _scmk_bug_add("click", text, words=words, act=act, now=_scmk_bug_now(),
                      on=_scmk_bug_owner(button), pic="" if words else _scmk_bug_pic(button))

    def _scmk_bug_find(d, target, depth=0, seen=None):
        seen = set() if seen is None else seen
        if d is None or depth > 40 or id(d) in seen or len(seen) > 4000:
            return False
        if d is target:
            return True
        seen.add(id(d))
        try:
            kids = d.visit()
        except Exception:
            kids = []
        return any(_scmk_bug_find(k, target, depth + 1, seen) for k in kids or [])

    def _scmk_bug_owner(button):
        # the screens the button is on (more than one when a screen uses another)
        on = []
        try:
            for tag in sorted(renpy.get_showing_tags("screens")):
                sd = renpy.display.screen.get_screen(tag)
                if sd is not None and _scmk_bug_find(getattr(sd, "child", None), button):
                    on.append(str(tag))
        except Exception:
            pass
        return on

    def _scmk_bug_pic(button):
        # a button with no words: the file name of its picture
        found = []

        def walk(d, depth):
            if d is None or depth > 12 or found:
                return
            fn = getattr(d, "filename", None)
            if isinstance(fn, str) and "." in fn[-6:]:
                found.append(fn)
                return
            try:
                kids = d.visit()
            except Exception:
                kids = []
            for k in kids or []:
                walk(k, depth + 1)
        try:
            walk(button, 0)
        except Exception:
            pass
        return found[0] if found else ""

    def _scmk_bug_hook_clicks():
        # a click on a button is noted just before its action runs; the game's behaviour is unchanged
        B = renpy.display.behavior.Button
        if SCMK_BUG["hooked"] or getattr(B.event, "_scmk_bug", False):
            return
        orig = B.event

        def event(self, ev, x, y, st):
            try:
                if (self.clicked is not None and not self.locked and self.is_focused()
                        and renpy.display.behavior.map_event(ev, "button_select")
                        and renpy.display.behavior.is_sensitive(self.clicked)):
                    _scmk_bug_click(self)
            except Exception:
                pass
            return orig(self, ev, x, y, st)

        event._scmk_bug = True
        B.event = event
        SCMK_BUG["hooked"] = True

    # ---- what's on screen, as text --------------------------------------------------------------
    SCMK_BUG_SCREEN_LINES = 150

    def scmk_bug_onscreen():
        # [(group, [lines])]: the texts each screen shows and the pictures' file names, now
        out = []
        seen_pics = set()
        total = [0]
        skip = set(SCMK_KIT_WINDOWS)

        def walk(d, texts, pics, depth, ids):
            if d is None or depth > 40 or id(d) in ids:
                return
            ids.add(id(d))
            if isinstance(d, renpy.text.text.Text):
                try:
                    s = "".join(x for x in d.text if isinstance(x, str))
                    s = " ".join(renpy.filter_text_tags(s, allow=[]).split())
                    if s and (not texts or texts[-1] != s):     # repeats kept: they're the screen's structure
                        texts.append(s)
                except Exception:
                    pass
            fn = getattr(d, "filename", None)
            if isinstance(fn, str) and fn not in seen_pics and "." in fn[-6:]:
                seen_pics.add(fn)
                pics.append(fn)
            try:
                kids = d.visit()
            except Exception:
                kids = []
            for k in kids or []:
                walk(k, texts, pics, depth + 1, ids)

        try:
            # the pictures on the scene, by their image names (what the game's script shows)
            scene = []
            for layer in ("master",):
                for tag in renpy.get_showing_tags(layer):
                    if str(tag).startswith("_"):
                        continue                        # a picture shown without a name: listed by its file below
                    attrs = " ".join(renpy.get_attributes(tag, layer) or ())
                    scene.append("image {}{}".format(tag, " " + attrs if attrs else ""))
            if scene:
                out.append(("scene", scene))
                total[0] += len(scene)
        except Exception:
            pass
        try:
            sl = renpy.game.context().scene_lists
            for layer in renpy.config.layers:
                for e in sl.layers.get(layer, []):
                    tag = str(getattr(e, "tag", None) or getattr(e, "name", None) or "")
                    if tag in skip or tag.startswith("scmk"):
                        continue
                    texts, pics = [], []
                    walk(getattr(e, "displayable", None), texts, pics, 0, set())
                    lines = ['"{}"'.format(_scmk_short(s, 120)) for s in texts]
                    for fn in pics:
                        lines.append("picture " + fn + ("" if renpy.loadable(fn) else "   MISSING: the game can't find this file"))
                    if not lines:
                        continue
                    room = SCMK_BUG_SCREEN_LINES - total[0]
                    if room <= 0:
                        break
                    if len(lines) > room:
                        lines = lines[:room] + ["(more not listed)"]
                    total[0] += len(lines)
                    kind = {"screens": "screen", "master": "scene"}.get(layer, layer)
                    if tag.startswith("_"):
                        tag = ""                        # Ren'Py's own name for a picture shown without one
                    out.append(("{} {}".format(kind, tag).strip() if tag else kind, lines))
        except Exception as e:
            scmk.log("bug report: what's on screen not read: {}".format(e))
        return out

    # ---- making a report ---------------------------------------------------------------------
    def scmk_bug_root():
        return _scmk_bos.path.join(renpy.config.basedir, "bug_reports")

    def _scmk_bug_info(error):
        import platform
        home = _scmk_bos.path.expanduser("~")
        clean = lambda s: scmk_bug_clean(s, renpy.config.basedir, home)
        try:
            diff = "normal" if renpy.store.game.is_normal_difficulty() else "hard"
        except Exception:
            diff = "?"
        now = _scmk_bug_now()
        where, screens = clean(now["where"]), now["screens"]
        said = getattr(renpy.store, "_last_say_what", "") or ""
        try:
            said = renpy.substitute(said)               # the line as shown, not the game's template
        except Exception:
            pass
        mods = [(f, m.get("version", ""), m.get("name", "")) for f, m in sorted(scmk.active_mods().items())]
        hooks = {}
        for h in SCMK_HOOKS:
            if h.active:
                hooks.setdefault("{}.{}".format(h.owner, h.attr), []).append(h.mod)
        logs = []
        folder = _scmk_bos.path.join(renpy.config.basedir, "mod_logs")
        if _scmk_bos.path.isdir(folder):
            for fn in sorted(_scmk_bos.listdir(folder)):
                if fn.endswith(".txt"):
                    try:
                        with open(_scmk_bos.path.join(folder, fn), encoding="utf-8", errors="replace") as f:
                            tail = f.read().splitlines()[-40:]
                        logs.append((fn[:-4], clean("\n".join(tail))))
                    except Exception:
                        pass
        day = _scmk_bug_day()
        try:
            perf = scmk_perf_report_line()
        except Exception:
            perf = ""
        return {"perf": perf, "kit": scmk.version, "game": renpy.config.version, "renpy": renpy.version().replace("Ren'Py ", ""),
                "system": "{} {}".format(platform.system(), platform.release()),
                "date": _scmk_btime.strftime("%Y-%m-%d %H:%M"), "lang": _scmk_lang(), "difficulty": diff,
                "day": day if day is not None else "?", "where": where, "screens": screens,
                "said": _scmk_short(clean(renpy.filter_text_tags(said, allow=[])), 120) if said else "",
                "steps": [dict(s) for s in SCMK_BUG["steps"]], "begin": SCMK_BUG["begin"], "error": clean(error or ""),
                "mods": mods, "hooks": sorted(hooks.items()), "logs": logs}

    def scmk_bug_make(error=None, crash_save=False, onscreen=None, steps=None, about=None, wrong="", expect="", how="",
                      how_auto="", now=None):
        # the report, one text file in bug_reports; its path from the game folder, or None
        try:
            info = _scmk_bug_info(error)
            info["crash_save"] = crash_save
            info["onscreen"] = scmk_bug_onscreen() if onscreen is None else onscreen
            if steps is not None:
                info["steps"] = steps
            info.update(about=about, wrong=wrong, expect=expect, how=how, how_auto=how_auto)
            if now:                                 # the form was opened then: the screens and position of that moment
                info["screens"], info["where"] = now["screens"], now["where"]
            sig = scmk_bug_sig(info["error"], wrong, info.get("where"))
            old = SCMK_BUG["made"].get(sig)
            SCMK_BUG["dup"] = bool(old and _scmk_bos.path.exists(_scmk_bos.path.join(renpy.config.basedir, old)))
            if SCMK_BUG["dup"]:
                scmk.log("bug report: already made this session ({}), no new one".format(old))
                return old
            try:
                info["facts"] = _scmk_bug_facts(info)
            except Exception as e:
                scmk.log("bug report: checks not made: {}".format(e))
            root = scmk_bug_root()
            _scmk_bos.makedirs(root, exist_ok=True)
            path = _scmk_bos.path.join(root, "bug-report-{}.txt".format(_scmk_btime.strftime("%Y-%m-%d_%H%M%S")))
            with open(path, "w", encoding="utf-8") as f:
                f.write(scmk_bug_report_text(info))
            rel = "bug_reports/" + _scmk_bos.path.basename(path)
            SCMK_BUG["made"][sig] = rel
            scmk.log("bug report made: {}".format(rel))
            return rel
        except Exception as e:
            scmk.log("bug report failed: {}".format(e))
            scmk.log(_scmk_traceback.format_exc())
            return None

    def scmk_bug_open_folder():
        d = scmk_bug_root()
        _scmk_bos.makedirs(d, exist_ok=True)
        try:
            if renpy.windows:
                _scmk_bos.startfile(d)
            elif renpy.macintosh:
                import subprocess
                subprocess.Popen(["open", d])
            else:
                import subprocess
                subprocess.Popen(["xdg-open", d])
        except Exception as e:
            scmk.log("bug reports: can't open the folder: {}".format(e))

    # ---- the report key: a form, mostly filled in ----------------------------------------------
    SCMK_BUG_FORM = {"about": 0, "choices": [], "wrong": "", "expect": "", "how": "", "how_auto": "", "onscreen": None,
                     "steps": None, "now": None, "msg": ""}

    def scmk_bug_prefill(steps, begin=None, now=None):
        # the steps, as the report will give them, for the player to read and change
        return "\n".join("{}. {}".format(i, l) for i, l in enumerate(scmk_bug_repro(steps, begin, now), 1))

    def _scmk_bug_about_choices():
        # the game first, then every mod that is on: (folder or None, name, version, author)
        out = [(None, None, None, None)]
        for folder, meta in sorted(scmk.active_mods().items(), key=lambda kv: (kv[1].get("name") or kv[0]).lower()):
            out.append((folder, meta.get("name") or folder, meta.get("version", ""), meta.get("author", "")))
        return out

    def scmk_bug_about_label():
        c = SCMK_BUG_FORM["choices"][SCMK_BUG_FORM["about"]] if SCMK_BUG_FORM["choices"] else (None,)
        return scmk_t("bug_about_game") if c[0] is None else c[1]

    def scmk_bug_about_next():
        n = len(SCMK_BUG_FORM["choices"]) or 1
        SCMK_BUG_FORM["about"] = (SCMK_BUG_FORM["about"] + 1) % n
        renpy.restart_interaction()

    def scmk_bug_key():
        # the report key: the form, filled in from what the kit knows; what's on screen is read now, before it shows
        if renpy.get_screen("scmk_bug_form"):
            return
        choices = _scmk_bug_about_choices()
        about = 0
        try:
            open_mods = [folder for _s, folder, _n in _scmk_bug_mod_screens_open(renpy.get_showing_tags("screens"))]
            for i, c in enumerate(choices):
                if c[0] and c[0] in open_mods:
                    about = i                           # a mod's own screen is up: most likely about that mod
                    break
        except Exception:
            pass
        steps = [dict(s) for s in SCMK_BUG["steps"]]
        now = _scmk_bug_now()
        how = scmk_bug_prefill(steps, SCMK_BUG["begin"], now)
        SCMK_BUG_FORM.update(about=about, choices=choices, wrong="", expect="", how=how, how_auto=how,
                             onscreen=scmk_bug_onscreen(), steps=steps, now=now, msg="")
        renpy.show_screen("scmk_bug_form")
        renpy.restart_interaction()

    SCMK_BUG_MIN_CHARS = 8

    def scmk_bug_form_ready():
        # a report from the key needs the player's own words on what's wrong: an empty one helps no one
        return len(" ".join((SCMK_BUG_FORM["wrong"] or "").split())) >= SCMK_BUG_MIN_CHARS

    def scmk_bug_form_make():
        F = SCMK_BUG_FORM
        if not scmk_bug_form_ready():
            return
        about = F["choices"][F["about"]] if F["choices"] else (None,)
        path = scmk_bug_make(onscreen=F["onscreen"], steps=F["steps"], about=about if about[0] else None,
                             wrong=F["wrong"], expect=F["expect"], how=F["how"], how_auto=F["how_auto"], now=F["now"])
        renpy.hide_screen("scmk_bug_form")
        if not path:
            renpy.notify(scmk_t("bug_failed"))
        elif SCMK_BUG["dup"]:
            renpy.notify(scmk_t("n_bug_dup", path=path))
        elif about[0]:
            renpy.notify(scmk_t("n_bug_made_mod", path=path, mod=about[1], author=about[3] or "?"))
        else:
            renpy.notify(scmk_t("n_bug_made", path=path))
        renpy.restart_interaction()

    def scmk_bug_form_cancel():
        renpy.hide_screen("scmk_bug_form")
        renpy.restart_interaction()

init -899 python:
    scmk.me.key("bugreport", "shift_K_F12", lambda: scmk_bug_key(), lambda: scmk_t("key_bugreport"))
    SCMK_IN_BUG_WRONG = DictInputValue(SCMK_BUG_FORM, "wrong", default=True, returnable=False)
    SCMK_IN_BUG_EXPECT = DictInputValue(SCMK_BUG_FORM, "expect", default=False, returnable=False)
    SCMK_IN_BUG_HOW = DictInputValue(SCMK_BUG_FORM, "how", default=False, returnable=False)

init 1000 python:
    try:
        if scmk_bug_mode() != "off":             # with reports off, the game's buttons are left alone
            _scmk_bug_hook_clicks()
    except Exception as _e:
        scmk.log("bug reports: clicks not recorded: {}".format(_e))
    try:
        _scmk_bug_hook_load()
    except Exception as _e:
        scmk.log("bug reports: loaded saves not noted: {}".format(_e))

default scmk_bug_began = None

screen scmk_bug_form_field(label, value, h):
    style_prefix "scmk"
    vbox:
        spacing 4
        text label size 19 color "#e2d6c4" xsize 1000
        button:
            xsize 1000
            ysize h
            padding (12, 8)
            background Solid("#1a1512")
            hover_background Solid("#241d18")
            action value.Toggle()
            input value value size 18 color "#ffc866" multiline True xsize 976 copypaste True

screen scmk_bug_form():
    style_prefix "scmk"
    zorder 5100
    modal True
    key "game_menu" action Function(scmk_bug_form_cancel)
    add Solid("#000b")
    frame:
        align (0.5, 0.5)
        xsize 1120
        background scmk_panel()
        padding (60, 40)
        vbox:
            spacing 12
            text scmk_t("bug_form_title") size 32 color "#ffc866"
            button:
                xysize (1000, 42)
                padding (0, 0)
                background scmk_art("row_normal", (1000, 42))
                hover_background scmk_art("row_normal", (1000, 42), True)
                action Function(scmk_bug_about_next)
                text scmk_t("bug_about") size 20 color "#e2d6c4" xpos 14 yalign 0.5
                text scmk_bug_about_label() size 20 color "#ffc866" xalign 1.0 xoffset -16 yalign 0.5 substitute False
            use scmk_bug_form_field(scmk_t("bug_wrong"), SCMK_IN_BUG_WRONG, 76)
            use scmk_bug_form_field(scmk_t("bug_expect"), SCMK_IN_BUG_EXPECT, 50)
            use scmk_bug_form_field(scmk_t("bug_how"), SCMK_IN_BUG_HOW, 150)
            text scmk_t("bug_auto") size 15 color "#8a7f70" xsize 1000
            if not scmk_bug_form_ready():
                text scmk_t("bug_need_words") size 17 color "#e0a46a" xsize 1000
            null height 4
            hbox:
                spacing 24
                xalign 0.5
                if scmk_bug_form_ready():
                    use scmk_crash_button(scmk_t("bug_make"), Function(scmk_bug_form_make), True, 300)
                else:
                    fixed:
                        xysize (300, 64)
                        at Transform(alpha=0.4)
                        use scmk_crash_button(scmk_t("bug_make"), None, True, 300)
                use scmk_crash_button(scmk_t("bug_cancel"), Function(scmk_bug_form_cancel), False, 260)
