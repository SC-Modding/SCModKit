"""The Mod Maker's forms without a window: what each form asks, what it starts with, and what its answer does to
the mod. SC Mod Studio's sidecar uses it (the desktop Mod Maker did too, until the Studio replaced it in kit 0.9.13),
so both wrote the same scmk.json. Golden cases recorded from the Mod Maker pin it (tests/golden_forms.json,
tests/test_forms.py).

A form is a kind and, when it edits something, where that is ("at"):
    toggle, slider, choice, section, note   a setting; at: its row
    rule, status, skill                     at: its row
    number                                  at: its name
    text                                    at: its key (in the language being shown)
    link, edit                              at: the game's picture
    pictures                                the on/off switch of the picture part (no at)

spec() says what the form asks ({"title", "fields", "values"}; a field is {"key", "label", "kind", "choices"},
kinds text, int, num, check, combo, pic and change as the Mod Maker's ask_form); parse() reads what was typed as
ask_form does; apply() does what the Mod Maker does with the answer. A refused answer raises ValueError with the
Mod Maker's own words.
"""
import os

import scmk_maker_core as core

SETTING_KINDS = ("toggle", "slider", "choice", "section", "note")
FORMS = SETTING_KINDS + ("rule", "status", "skill", "number", "text", "link", "edit", "pictures")
NOT_A_DICT = "This one isn't { ... }: change it on the scmk.json tab."
TINTS = ["", "#ffd9a8", "#a8c8ff", "#ff9a9a", "#a8ffa8", "#8a9cff", "#ffe27a", "#d6a8ff"]


def _en(text):
    return text if isinstance(text, str) else text.get("en", "")


def _toggle_choices(mod):
    return [""] + mod.toggles() + ["!" + t for t in mod.toggles()]


def setting_kind(s):
    return next((k for k in SETTING_KINDS if k in s), None)


def touch(mod, lang):
    """The parts the Mod Maker's list refresh adds, in its order (their place in scmk.json comes from it)."""
    mod.settings()
    mod.rules()
    mod.statuses()
    mod.skills()
    mod.numbers()
    mod.texts(lang)


def _pics_dict(mod):
    pd = mod.data.get("pictures")
    pd = dict(pd) if isinstance(pd, dict) else {}
    mod.data["pictures"] = pd
    return pd


def _f(key, label, kind, choices=None):
    return (key, label, kind, choices)


# ---- what each field does, shown when the mouse is over its name (1.2.1) ---------------------------------------
_SETTING_HINTS = {
    "name": "The setting's own name, in the code and in saves. Start it with your mod's name so it never clashes "
            "with another mod's. Can't change after players have it.",
    "label": "What the player reads on your mod's options page.",
    "default": "What it is before the player ever changes it.",
    "tip": "One line shown when the player points at the setting on the options page.",
    "show_if": "Shown on the page only while this switch is on (empty: always shown).",
    "at_once": "Ticked: a change takes effect at once. Not ticked: only after the game restarts.",
    "min": "The smallest number the slider goes to.",
    "max": "The biggest number the slider goes to.",
    "step": "How much one move of the slider changes the number.",
    "format": "How the number is written beside the slider: {} is the number, so {}% shows 50%.",
    "options": "The choices: a value the code reads, = and the text the player sees, ; between choices.",
}
_CHANGE_HINT = ("One change: how (add, sub, set or mult), what (one of her numbers or the enemy's) and by how much "
                "(a number, or $setting for one of your sliders).")
HINTS = {
    "default_choice": {"default": "The value (left of = in Options) chosen before the player changes it."},
    "section": {"label": "A heading that groups the settings under it on the options page."},
    "note": {"label": "A line of text on the options page, between the settings."},
    "rule": {
        "on": "The moment in the game the rule is checked: her orgasm, a battle's end, a status she gets...",
        "if": "The rule works only while this switch of yours is on (empty: always).",
        "chance": "How likely it is each time, 1 to 100 (empty: every time).",
        "status": "For 'status_gained' only: the key of the status that starts the rule.",
        "won": "For 'battle_end' only: whether she must have won, lost, or either.",
        "op1": "Change 1: add, sub (take away), set (make it exactly) or mult (multiply).",
        "t1": "Change 1: which number changes (her stats, or the game's).",
        "v1": "Change 1: by how much, or to what. A number, or $setting for one of your sliders.",
        "op2": "Change 2: add, sub (take away), set (make it exactly) or mult (multiply).",
        "t2": "Change 2: which number changes (her stats, or the game's).",
        "v2": "Change 2: by how much, or to what. A number, or $setting for one of your sliders.",
        "op3": "Change 3: add, sub (take away), set (make it exactly) or mult (multiply).",
        "t3": "Change 3: which number changes (her stats, or the game's).",
        "v3": "Change 3: by how much, or to what. A number, or $setting for one of your sliders.",
        "give": "Statuses she gets when the rule works: their keys, with a comma between.",
        "notify": "A message shown to the player when the rule works (empty: none).",
    },
    "status": {
        "key": "The status's own name in the code and in saves. Empty: made from its name.",
        "name": "Its name, shown when the player points at its icon.",
        "text": "What it does, in a sentence, shown under its name.",
        "icon": "The picture on her status bar: one of the game's icons by name, or a 50 x 50 picture of yours.",
        "turns": "How many turns it lasts.",
        "infinite": "Ticked: it lasts until a rule or a skill takes it off, whatever Turns says.",
        "battle_only": "Ticked: it goes when the battle ends. Not ticked: it stays on her after the battle.",
        "1": "Every turn it's on: " + _CHANGE_HINT[0].lower() + _CHANGE_HINT[1:],
        "2": "Every turn it's on: " + _CHANGE_HINT[0].lower() + _CHANGE_HINT[1:],
        "stats": "The game's own stats changed while it's on, by the game's names: name=value, ; between, like "
                 "PERK_STAT_EVADE_MODIFIER=0.1.",
        "group": "Statuses with the same group replace each other: a new one takes the old one's place.",
        "short": "A few letters drawn on the icon, so two statuses with the same icon can be told apart.",
    },
    "skill": {
        "key": "The skill's own name in the code and in saves. Empty: made from its name.",
        "name": "Its name on the button in the battle menu.",
        "text": "What it does, in a sentence, shown when the player points at it.",
        "menu": "Which battle menu it's in: Willpower, or Stamina (the Attack menu).",
        "cost": "How much it costs to use, in what Paid with says.",
        "cost_type": "What it's paid with: willpower, stamina, energy or momentum.",
        "target": "Whom it's used on: enemy (the player picks one), none, or empty to tell from its changes.",
        "1": _CHANGE_HINT,
        "2": _CHANGE_HINT,
        "3": _CHANGE_HINT,
        "give": "A status of yours she gets when she uses it (empty: none).",
        "not_while": "The skill can't be used while she has this status (empty: always usable).",
        "cutin": "The big picture shown when she uses it: 1920 x 1080, see-through around the drawing.",
        "icon": "The small picture beside its name in the menu.",
        "message": "A line written in the battle chat after it works (empty: the game's own).",
    },
    "number": {
        "name": "One of the game's numbers, by its name in capitals (the list has them all).",
        "value": "The number it becomes while your mod is on.",
        "switch": "It changes only while this switch of yours is on (empty: always). Needs a restart to apply.",
    },
    "text": {
        "key": "Which of the game's texts: its key, as the text finder shows it.",
        "text": "What the game shows instead, in this language.",
    },
    "link": {
        "game": "The game's picture to show yours in place of, by its path in the game.",
        "mine": "Your picture, in your mod's assets folder; shown in place of the game's.",
    },
    "edit": {
        "game": "The game's picture to change, by its path in the game.",
        "brightness": "Darker below 0, brighter above, from -1 to 1.",
        "saturation": "Less colour below 1 (0 is grey), more above, up to 3.",
        "contrast": "Flatter below 1, stronger above, up to 3.",
        "tint": "A colour laid over the picture, like #a8c8ff (empty: none).",
        "flip": "Mirror the picture: left to right, top to bottom, or both.",
        "crop": "Keep only part of it: x, y, width, height in pixels (empty: all of it).",
        "layer": "A picture of yours drawn on top of the game's, from your assets folder (empty: none).",
        "layer_opacity": "How solid your top picture is: 0 not at all, 1 fully.",
        "opacity": "How solid the whole picture is: 0 not at all, 1 fully.",
    },
    "pictures": {
        "on": "Ticked: your mod shows its pictures (Link and Edit) in place of the game's.",
        "switch": "Your pictures show only while this switch is on (empty: always while the mod is on).",
    },
}


def hint(kind, key):
    """What a form's field does, in one line: shown when the mouse is over its name in SC Mod Studio."""
    if kind == "choice" and key == "default":
        return HINTS["default_choice"]["default"]
    h = HINTS.get(kind, {}).get(key)
    if h is None and kind in SETTING_KINDS:
        h = _SETTING_HINTS.get(key)
    return h or ""


# ---- what each form asks --------------------------------------------------------------------------------
def _setting_form(kind, mod, s):
    s = s or {}
    toggles = _toggle_choices(mod)
    label = s.get("label", s.get(kind, "")) if kind in ("toggle", "slider", "choice") else s.get(kind, "")
    vals = {"name": s.get(kind, "") if kind in ("toggle", "slider", "choice") else "", "label": _en(label),
            "tip": s.get("tip", "") if isinstance(s.get("tip", ""), str) else s["tip"].get("en", ""),
            "show_if": s.get("show_if", ""), "default": s.get("default", ""), "min": s.get("min", 0),
            "max": s.get("max", 100), "step": s.get("step", 1), "format": s.get("format", ""),
            "at_once": s.get("at_once", True),
            "options": "; ".join("{}={}".format(o[0], _en(o[1])) for o in s.get("options", []))}
    name_help = "Name (like {}power)".format(mod.id.lower() + "_")
    if kind == "toggle":
        vals["default"] = s.get("default", True)
        fields = [_f("name", name_help, "text"), _f("label", "Text", "text"), _f("default", "On at first", "check"),
                  _f("tip", "Tip (one line)", "text"), _f("show_if", "Shown while", "combo", toggles),
                  _f("at_once", "Applies at once (else after a restart)", "check")]
    elif kind == "slider":
        fields = [_f("name", name_help, "text"), _f("label", "Text", "text"), _f("min", "Lowest", "num"),
                  _f("max", "Highest", "num"), _f("step", "Step", "num"), _f("default", "At first", "num"),
                  _f("format", "Shown as (like {}%)", "text"), _f("tip", "Tip (one line)", "text"),
                  _f("show_if", "Shown while", "combo", toggles), _f("at_once", "Applies at once", "check")]
    elif kind == "choice":
        fields = [_f("name", name_help, "text"), _f("label", "Text", "text"),
                  _f("options", "Options: value=Text; value=Text", "text"),
                  _f("default", "At first (a value)", "text"),
                  _f("tip", "Tip (one line)", "text"), _f("show_if", "Shown while", "combo", toggles),
                  _f("at_once", "Applies at once", "check")]
    else:
        fields = [_f("label", "Text", "text"), _f("show_if", "Shown while", "combo", toggles)]
    return {"toggle": "Switch", "section": "Heading"}.get(kind, kind.capitalize()), fields, vals


def _rule_form(mod, r):
    r = r or {}
    conds = r.get("if", "")
    conds = conds[0] if isinstance(conds, list) and conds else conds
    changes = [(op, t, v) for op in core.OPS for t, v in r.get(op, {}).items()]
    changes += [("", "", "")] * (3 - len(changes))
    vals = {"on": r.get("on", "orgasm"), "if": conds or "", "chance": r.get("chance", ""),
            "status": r.get("status", ""), "won": {True: "won", False: "lost"}.get(r.get("won"), "either"),
            "give": ", ".join(r["give_status"]) if isinstance(r.get("give_status"), list) else r.get("give_status", ""),
            "notify": r.get("notify", "") if isinstance(r.get("notify", ""), str) else r["notify"].get("en", "")}
    values = [""] + ["$" + n for n in mod.setting_names()]
    fields = [_f("on", "When", "combo", core.checker()["events"]),
              _f("if", "Only while (a switch)", "combo", _toggle_choices(mod)),
              _f("chance", "Chance in % (empty: always)", "num"),
              _f("status", "Status key (for status_gained)", "text"),
              _f("won", "Battle result (for battle_end)", "combo", ["either", "won", "lost"])]
    for i, (op, t, v) in enumerate(changes[:3], 1):
        vals["op%d" % i], vals["t%d" % i], vals["v%d" % i] = op, t, v
        fields += [_f("op%d" % i, "Change %d: how" % i, "combo", [""] + core.OPS),
                   _f("t%d" % i, "Change %d: what" % i, "combo", core.TARGETS),
                   _f("v%d" % i, "Change %d: by / to (number or $setting)" % i, "combo", values)]
    fields += [_f("give", "Give status (keys, comma between)", "text"), _f("notify", "Notice to show", "text")]
    return "Rule", fields, vals


def _status_form(mod, st):
    her, enemy, icons = core.form_lists()
    vals = core.status_form_values(st) if st else {"icon": "debuff", "turns": 3, "battle_only": True}
    changes = [list(core.OPS), list(core.TARGETS)]
    return "Status", [
        _f("key", "Key (empty: from the name)", "text"),
        _f("name", "Name (shown when the player points at it)", "text"),
        _f("text", "What it does, in words", "text"),
        _f("icon", "Icon: one of the game's, or yours (50 x 50)", "pic", list(icons)),
        _f("turns", "Turns", "int"),
        _f("infinite", "Until something takes it off", "check"),
        _f("battle_only", "Comes off when the battle ends", "check"),
        _f("1", "Every turn: how, what, by", "change", changes),
        _f("2", "Every turn: how, what, by", "change", changes),
        _f("stats", "The game's stats while on (name=value; ...)", "text"),
        _f("group", "Group (a new one replaces the old)", "text"),
        _f("short", "Letters on the icon", "text")], vals


def _skill_form(mod, sk):
    her, enemy, icons = core.form_lists()
    vals = core.skill_form_values(sk) if sk else dict(core.SKILL_FORM_DEFAULTS)
    changes = [list(core.OPS), list(enemy) + list(core.TARGETS)]
    statuses = [""] + [e["key"] for e in mod.statuses() if isinstance(e, dict) and "key" in e]
    return "Skill", [
        _f("key", "Key (empty: from the name)", "text"),
        _f("name", "Name in the menu", "text"),
        _f("text", "What it does, in words", "text"),
        _f("menu", "Menu (willpower, or stamina: the Attack menu)", "combo", ["willpower", "stamina"]),
        _f("cost", "Cost", "num"),
        _f("cost_type", "Paid with", "combo", ["willpower", "stamina", "energy", "momentum"]),
        _f("target", "Target (empty: from the changes; enemy needs one to face)", "combo", ["", "enemy", "none"]),
        _f("1", "Change 1: how, what, by", "change", changes),
        _f("2", "Change 2: how, what, by", "change", changes),
        _f("3", "Change 3: how, what, by", "change", changes),
        _f("give", "Gives her a status", "combo", statuses),
        _f("not_while", "Greyed out while she has", "combo", statuses),
        _f("cutin", "Cut-in picture (1920 x 1080, see-through around it)", "pic", []),
        _f("icon", "Small icon in the menu", "pic", []),
        _f("message", "Line in the battle chat after it works", "text")], vals


def _entry(mod, part, at):
    items = getattr(mod, part)()
    if at is None:
        return None
    if not isinstance(items[at], dict):
        raise ValueError(NOT_A_DICT)
    return items[at]


def _form(kind, mod, at, index, lang):
    if kind in SETTING_KINDS:
        s = mod.settings()[at] if at is not None else None
        return _setting_form(setting_kind(s) if s is not None else kind, mod, s)
    if kind == "rule":
        return _rule_form(mod, mod.rules()[at] if at is not None else None)
    if kind == "status":
        return _status_form(mod, _entry(mod, "statuses", at))
    if kind == "skill":
        return _skill_form(mod, _entry(mod, "skills", at))
    if kind == "number":
        names = sorted(index["numbers"]) if index else []
        name = at or ""
        return "Number", [_f("name", "Name (CAPITALS)", "combo", names), _f("value", "New value", "text"),
                          _f("switch", "Only while (a switch, needs a restart)", "combo", [""] + mod.toggles())], \
            {"name": name, "value": str(mod.numbers()[name]) if name else "",
             "switch": mod.numbers().get("switch", "")}
    if kind == "text":
        key = at or ""
        return "Text ({})".format(lang), [_f("key", "Key (from the text finder)", "text"),
                                          _f("text", "New text", "text")], \
            {"key": key, "text": mod.texts(lang)[key] if key else ""}
    if kind == "link":
        names = sorted(index.get("pictures", [])) if index else []
        game = at or ""
        mine = _pics_dict(mod).get("link", {}).get(game, "") if game else ""
        return "Link a picture of yours", [
            _f("game", "The game's picture (like images/scenes/map/map_bg.png)", "combo", names),
            _f("mine", "Yours, in assets/{}/ (any name)".format(mod.id), "text")], {"game": game, "mine": mine}
    if kind == "edit":
        game = at or ""
        e = dict(_pics_dict(mod).get("edit", {}).get(game, {})) if game else {}
        return "Edit one of the game's pictures", [
            _f("game", "The game's picture (like images/scenes/map/map_bg.png)", "text"),
            _f("brightness", "Brightness, -1 to 1 (0: as it is)", "num"),
            _f("saturation", "Colour, 0 grey to 3 (1: as it is)", "num"),
            _f("contrast", "Contrast, 0 to 3 (1: as it is)", "num"),
            _f("tint", "Tint (a colour like #a8c8ff, empty: none)", "combo", TINTS),
            _f("flip", "Flip", "combo", ["", "horizontal", "vertical", "both"]),
            _f("crop", "Crop: x, y, width, height (empty: none)", "text"),
            _f("layer", "A picture of yours on top, in assets/{}/ (empty: none)".format(mod.id), "text"),
            _f("layer_opacity", "Its opacity, 0 to 1", "num"),
            _f("opacity", "Opacity of the whole picture, 0 to 1", "num")], \
            {"game": game, "brightness": e.get("brightness", 0), "saturation": e.get("saturation", 1),
             "contrast": e.get("contrast", 1), "tint": e.get("tint", ""), "flip": e.get("flip", ""),
             "crop": ", ".join(str(n) for n in e.get("crop", [])), "layer": e.get("layer", ""),
             "layer_opacity": e.get("layer_opacity", 1), "opacity": e.get("opacity", 1)}
    if kind == "pictures":
        pics = mod.data.get("pictures")
        return "Pictures", [_f("on", "This mod replaces some of the game's pictures", "check"),
                            _f("switch", "Switched on and off by", "combo", [""] + mod.toggles())], \
            {"on": bool(pics), "switch": pics.get("switch", "") if isinstance(pics, dict) else ""}
    raise KeyError("form " + str(kind))


def spec(kind, mod, at=None, index=None, lang="en"):
    """What the form asks: {"title", "fields": [{"key", "label", "kind", "choices", "hint"}], "values"}."""
    title, fields, values = _form(kind, mod, at, index, lang)
    if kind in SETTING_KINDS and at is not None:
        kind = setting_kind(mod.settings()[at])
    fields = [{"key": k, "label": label, "kind": fk, "choices": ch, "hint": hint(kind, k)} for k, label, fk, ch in fields]
    for f in fields:
        if (kind, f["key"]) in BROWSE:
            f["browse"] = BROWSE[(kind, f["key"])]
    return {"title": title, "values": values, "fields": fields}


# the fields that name one of the game's pictures: SC Mod Studio gives them a Browse button (1.2.1)
BROWSE = {("link", "game"): "game", ("edit", "game"): "game", ("status", "icon"): "status_icon"}


# ---- reading what was typed (the Mod Maker's ask_form, OK pressed) -------------------------------------------
def parse(fields, raw):
    """raw: {key: what was typed} (a change row: howN, whatN, byN; a check: true or false). Text is stripped,
    numbers read; a bad number raises ValueError('"<label>" must be a number.')."""
    out = {}
    for fd in fields:
        key, kind = fd["key"], fd["kind"]
        if kind == "check":
            out[key] = bool(raw.get(key, False))
            continue
        if kind == "change":
            for part in ("how", "what", "by"):
                v = raw.get(part + key)
                out[part + key] = ("" if v is None else str(v)).strip()
            continue
        val = ("" if raw.get(key) is None else str(raw.get(key))).strip()
        if kind in ("int", "num") and val != "":
            try:
                val = float(val)
                if val != val or val in (float("inf"), float("-inf")):
                    raise ValueError(val)       # not a number scmk.json can hold
                if kind == "int" or val.is_integer():
                    val = int(val)
            except ValueError:
                raise ValueError("\"{}\" must be a number.".format(fd["label"]))
        out[key] = val
    return out


# ---- what an answer does ------------------------------------------------------------------------------------
def _keep(old, new):
    # a text in several languages keeps them while its English stays the same (a new English: translate again)
    return old if isinstance(old, dict) and old.get("en") == new else new


def _setting_from(kind, f, s):
    s = s or {}
    out = {}
    if kind in ("toggle", "slider", "choice"):
        out[kind] = f["name"]
        out["label"] = f["label"]
    else:
        out[kind] = f["label"]
    if kind == "toggle":
        out["default"] = f["default"]
    if kind == "slider":
        for k in ("min", "max", "step", "default"):
            if f.get(k) != "":
                out[k] = f[k]
        if f.get("format"):
            out["format"] = f["format"]
    if kind == "choice":
        out["options"] = [[p.split("=", 1)[0].strip(), p.split("=", 1)[1].strip()]
                          for p in f["options"].split(";") if "=" in p]
        if f.get("default"):
            out["default"] = f["default"]
    if f.get("tip"):
        out["tip"] = f["tip"]
    if f.get("show_if"):
        out["show_if"] = f["show_if"]
    if kind in ("toggle", "slider", "choice") and not f.get("at_once", True):
        out["at_once"] = False
    text_key = "label" if kind in ("toggle", "slider", "choice") else kind
    old_text = s.get("label", s.get(kind)) if kind in ("toggle", "slider", "choice") else s.get(kind)
    out[text_key] = _keep(old_text, out[text_key])
    if "tip" in out:
        out["tip"] = _keep(s.get("tip"), out["tip"])
    old_opts = dict((o[0], o[1]) for o in s.get("options", []) if isinstance(o, list) and len(o) > 1)
    for o in out.get("options", []):
        o[1] = _keep(old_opts.get(o[0]), o[1])
    return out


def _rule_from(f):
    out = {"on": f["on"]}
    if f.get("if"):
        out["if"] = f["if"]
    if f.get("chance") not in ("", None):
        out["chance"] = f["chance"]
    if f.get("status"):
        out["status"] = f["status"]
    if f.get("won") in ("won", "lost"):
        out["won"] = f["won"] == "won"
    for i in (1, 2, 3):
        op, t, v = f.get("op%d" % i), f.get("t%d" % i), f.get("v%d" % i)
        if op and t and v != "":
            if not v.startswith("$"):
                try:
                    v = float(v)
                    v = int(v) if v.is_integer() else v
                except ValueError:
                    pass
            out.setdefault(op, {})[t] = v
    if f.get("give"):
        g = [x.strip() for x in f["give"].split(",") if x.strip()]
        out["give_status"] = g[0] if len(g) == 1 else g
    if f.get("notify"):
        out["notify"] = f["notify"]
    return out


def _put(items, at, new):
    if at is None:
        items.append(new)
    else:
        items[at] = new


def _status_or_skill(kind, mod, f, at):
    part = "statuses" if kind == "status" else "skills"
    old = _entry(mod, part, at)
    others = [e.get("key") for i, e in enumerate(getattr(mod, part)()) if isinstance(e, dict) and i != at]
    make = core.status_from_form if kind == "status" else core.skill_from_form
    new = make(f, mod.id, old=old, taken=others)
    if new["key"] in others:
        raise ValueError("This mod already has {} \"{}\". Give it another name or key.".format(
            {"statuses": "a status", "skills": "a skill"}[part], new["key"]))
    _put(getattr(mod, part)(), at, new)


def apply(kind, mod, f, at=None, lang="en", index=None):
    """Does what the Mod Maker does with the form's answer f (as parse() gives it). Returns None when the answer
    changes nothing, else the note the Mod Maker shows with it ("" for none). Raises ValueError when refused."""
    note = ""
    if kind in SETTING_KINDS:
        s = mod.settings()[at] if at is not None else None
        _put(mod.settings(), at, _setting_from(setting_kind(s) if s is not None else kind, f, s))
    elif kind == "rule":
        _put(mod.rules(), at, _rule_from(f))
    elif kind in ("status", "skill"):
        _status_or_skill(kind, mod, f, at)
    elif kind == "number":
        name = at or ""
        v = f["value"]
        try:
            v = float(v)
            v = int(v) if v.is_integer() else v
        except ValueError:
            v = {"true": True, "false": False}.get(v.lower(), v)
        nums = mod.numbers()
        if name and name != f["name"]:
            nums.pop(name, None)
        nums[f["name"]] = v
        if f.get("switch"):
            nums["switch"] = f["switch"]
        else:
            nums.pop("switch", None)
        if index and f["name"] in index["numbers"]:
            note = "{}: the game's value is {!r}.".format(f["name"], index["numbers"][f["name"]])
    elif kind == "text":
        if not f or not f["key"]:
            return None
        key = at or ""
        texts = mod.texts(lang)
        if key and key != f["key"]:
            texts.pop(key, None)
        texts[f["key"]] = f["text"]
    elif kind == "pictures":
        if f.get("on"):
            pd = _pics_dict(mod)
            sw = f.get("switch") or ""
            if sw:
                pd["switch"] = sw
            else:
                pd.pop("switch", None)
            mod.data["pictures"] = pd or True
        else:
            mod.data.pop("pictures", None)
    elif kind == "link":
        if not f or not f["game"] or not f["mine"]:
            return None
        game = at or ""
        links = _pics_dict(mod).setdefault("link", {})
        if game and game != f["game"]:
            links.pop(game, None)
        links[f["game"]] = f["mine"].replace("\\", "/").lstrip("/")
        note = "Linked. Put your picture at {}\\assets\\{}\\{}, the same size as the game's.".format(
            mod.folder, mod.id, links[f["game"]].replace("/", "\\"))
    elif kind == "edit":
        if not f or not f["game"]:
            return None
        _edit(mod, f, at or "")
    else:
        raise KeyError("form " + str(kind))
    touch(mod, lang)
    return note


def _edit(mod, f, game):
    out = {}
    for k, neutral in (("brightness", 0), ("saturation", 1), ("contrast", 1), ("layer_opacity", 1), ("opacity", 1)):
        if f.get(k) not in ("", None) and f[k] != neutral:
            out[k] = f[k]
    for k in ("tint", "flip", "layer"):
        if f.get(k):
            out[k] = f[k]
    if f.get("crop"):
        try:
            out["crop"] = [int(n) for n in f["crop"].replace(" ", "").split(",")]
        except ValueError:
            raise ValueError("Crop is four whole numbers: x, y, width, height.")
    if "layer" not in out:
        out.pop("layer_opacity", None)
    pd = _pics_dict(mod)
    allx = pd.setdefault("edit", {})
    if game and game != f["game"]:
        allx.pop(game, None)
    if out:
        allx[f["game"]] = out
    else:
        allx.pop(f["game"], None)
    if not allx:
        pd.pop("edit")


# ---- the lists ----------------------------------------------------------------------------------------------
def remove(mod, part, at, lang="en"):
    """Deletes a row: at is its row (settings, rules, statuses, skills), its name (numbers), its key (texts in
    lang) or [link or edit, the game's picture] (pictures)."""
    if part in ("settings", "rules", "statuses", "skills"):
        del getattr(mod, part)()[at]
    elif part == "numbers":
        del mod.numbers()[at]
    elif part == "texts":
        del mod.texts(lang)[at]
    elif part == "pictures":
        kind, game = at
        pd = _pics_dict(mod)
        rows_ = pd.get(kind, {})
        rows_.pop(game, None)
        if not rows_:
            pd.pop(kind, None)
    else:
        raise KeyError("part " + str(part))
    touch(mod, lang)


def move(mod, part, at, by, lang="en"):
    """Moves a row of settings, rules, statuses or skills up (by -1) or down (by 1). False when it can't."""
    if part not in ("settings", "rules", "statuses", "skills"):
        return False
    items = getattr(mod, part)()
    j = at + by
    if not 0 <= j < len(items):
        return False
    items[at], items[j] = items[j], items[at]
    touch(mod, lang)
    return True


def rows(mod, lang="en"):
    """Every list's rows as the Mod Maker shows them: {part: [{"cells": [...], "form": kind or None, "at": ...}]},
    and "pictures_state" (on, switch, the switches to choose from, the pictures folder and its files)."""
    touch(mod, lang)
    m = mod
    out = {"settings": [], "rules": [], "statuses": [], "skills": [], "numbers": [], "texts": [], "pictures": []}
    for i, s in enumerate(m.settings()):
        kind = setting_kind(s) or "?"
        name = s.get(kind, "") if kind in ("toggle", "slider", "choice") else ""
        label = s.get("label", s.get(kind, "")) if kind in ("toggle", "slider", "choice") else s.get(kind, "")
        out["settings"].append({"cells": [{"toggle": "switch", "section": "heading"}.get(kind, kind), name,
                                          _en(label), s.get("default", "")],
                                "form": None if kind == "?" else kind, "at": i})
    for i, r in enumerate(m.rules()):
        out["rules"].append({"cells": [core.rule_words(r)], "form": "rule", "at": i})
    statuses = [x for x in m.statuses() if isinstance(x, dict)]
    for part, kind, words in (("statuses", "status", core.status_words),
                              ("skills", "skill", lambda e: core.skill_words(e, statuses))):
        for i, e in enumerate(getattr(m, part)()):
            ok = isinstance(e, dict)
            out[part].append({"cells": [words(e) if ok else str(e)], "form": kind if ok else None, "at": i})
    for k, v in m.numbers().items():
        if k != "switch":
            out["numbers"].append({"cells": [k, v], "form": "number", "at": k})
    for k, v in m.texts(lang).items():
        out["texts"].append({"cells": [k, v], "form": "text", "at": k})
    pics = m.data.get("pictures")
    pd = pics if isinstance(pics, dict) else {}
    for game, mine in pd.get("link", {}).items():
        out["pictures"].append({"cells": ["link", game, mine], "form": "link", "at": game})
    for game, edits in pd.get("edit", {}).items():
        out["pictures"].append({"cells": ["edit", game, ", ".join("{} {}".format(k, v) for k, v in edits.items())],
                                "form": "edit", "at": game})
    root, files = m.picture_files()
    out["pictures_state"] = {"on": bool(pics), "switch": pics.get("switch", "") if isinstance(pics, dict) else "",
                             "switches": [""] + m.toggles(),
                             "folder": os.path.relpath(root, m.folder).replace(os.sep, "/"), "files": files}
    return out


def use_text(mod, text, lang="en"):
    """The scmk.json tab's "Use this text": any text that parses is used, mistakes or not; their list is returned.
    Text that can't be read raises ValueError with the Mod Maker's words."""
    data, errors = core.check_text(text + "\n")          # the Mod Maker's text box always ends with a newline
    if data is None:
        raise ValueError("The text can't be used:\n" + "\n".join(errors))
    mod.data = data
    touch(mod, lang)
    return errors
