# Numbers, rules and settings (scmk.json)

A mod without code is a folder with three files:

```
mods/QuickFights/
  mod.json       who it is and what it needs (below)
  README.txt     what your mod does, for players (the Modifications menu shows it)
  scmk.json      what your mod changes: read by SC Mod Kit
```

`mod.json` is the file SC Mod Kit and SCModStore both read:

```json
{
  "schema_version": 1,
  "id": "QuickFights",
  "name": "Quick Fights",
  "version": "0.1.0",
  "author": "you",
  "game": ">=0.15",
  "needs": {"SCModKit": ">=0.3"}
}
```

`"id"` is your folder's name; `"game"` the game versions it's made for (`">=0.15"`: 0.15 and later, `"==0.15"`: only 0.15); `"needs"` every mod yours needs by its id, SC Mod Kit included. Players on another game version, or without a mod it needs, get a warning. SC Mod Studio writes it for you.

This page explains every part of `scmk.json` but two: skills and statuses have [their own page](SKILLS_AND_STATUSES.md). You can write it by hand in Notepad, or let [SC Mod Studio or the in-game Mod Maker](MOD_STUDIO.md) do it. The templates `NoCodeRules`, `NoCodeBalance` and `NoCodePictures` are ready-made starts.

## A whole example

The heroine gets some stamina back after an orgasm in battle, with a switch and a slider for players. This is `examples/SecondWindNoCode`:

```json
{
  "game": ">=0.15",
  "title": "Second Wind",
  "settings": [
    {"toggle": "secondwind_on", "label": "Second wind after an orgasm", "default": true,
     "tip": "After an orgasm in battle she gets some stamina back."},
    {"section": "How much", "show_if": "secondwind_on"},
    {"slider": "secondwind_stamina", "label": "Stamina back", "min": 0, "max": 300, "step": 25,
     "default": 100, "show_if": "secondwind_on"}
  ],
  "rules": [
    {"on": "orgasm", "if": "secondwind_on", "add": {"stamina": "$secondwind_stamina"}}
  ]
}
```

Read the rule as: **on** an orgasm, **if** the switch `secondwind_on` is on, **add** the slider's value (`$secondwind_stamina`) to her **stamina**.

## Writing JSON without mistakes
- Names and texts go in "double quotes". Numbers don't: `100`, `0.5`.
- Yes and no are `true` and `false`, without quotes.
- A comma goes **between** two entries, and never after the last one before a `}` or `]`.
- Notes for yourself: any name starting with `_` is ignored, like `"_note": "remember to test this"`.
- Save the file as UTF-8 (Notepad's default). Russian, Chinese and other letters are fine.

A mistake doesn't crash the game. The kit turns your mod off, tells the player in one line, and writes the mistake with its line number in your log, `mod_logs/<your id>.txt`:

```
scmk.json, line 6: a comma is missing (between two entries, after a value)
```

The **Check** of SC Mod Studio or the in-game Mod Maker shows the same, before you even start the game.

## The parts

| Part | What it is |
|---|---|
| `"kit"` | the same SC Mod Kit range as `"SCModKit"` in mod.json, for kits before 0.9.20 (they can't read mod.json). SC Mod Studio keeps the two equal. |
| `"title"` | the title of your page in the kit window. Default: the name in mod.json. |
| `"settings"` | switches, sliders and choices on that page. |
| `"rules"` | when something happens, change something. |
| `"numbers"` | new values for the game's numbers. |
| `"texts"` | changes to the game's own texts. See [Texts](TEXTS.md). |
| `"pictures"` | a picture pack: your pictures in place of the game's (`"link"`), or the game's pictures changed in memory (`"edit"`). See [Pictures](PICTURES.md). |
| `"scenes"` | whole new sex events made of the game's pictures. See [Scenes](#scenes) below. |

`"name"`, `"author"`, `"version"`, `"game"` and the mods yours needs go in `mod.json`, not here. (Older mods have `"game"` and `"needs"` here: the kit still reads them when mod.json doesn't say.)

Any text players see (`"title"`, `"label"`, `"tip"`, `"section"`, `"note"`, `"notify"`, a choice's text) can be one text, or one per language:

```json
"label": {"en": "Stamina back", "ru": "Выносливость", "de": "Ausdauer zurück"}
```

Languages: `en`, `ru`, `de`, `fr`, `es`, `zh-Hans`. A missing language shows the English one.

## Settings

A list of rows, shown in this order on your page:

```json
"settings": [
  {"toggle": "mymod_on", "label": "Use my mod", "default": true},
  {"section": "Details"},
  {"slider": "mymod_power", "label": "Power", "min": 0, "max": 100, "step": 5, "default": 20, "format": "{}%"},
  {"choice": "mymod_mode", "label": "Mode", "options": [["soft", "Soft"], ["hard", "Hard"]], "default": "soft"},
  {"note": "Changes apply at once."}
]
```

| Row | Needs | Can have |
|---|---|---|
| `"toggle": "name"` (a switch) | `"label"` | `"default"`: `true`/`false` (default `true`) |
| `"slider": "name"` | `"label"`, `"min"`, `"max"` | `"step"` (default 1), `"default"` (default `min`), `"format"`: how the number shows, `"{}%"` |
| `"choice": "name"` | `"label"`, `"options"`: `[["value", "Text"], ...]` | `"default"`: one of the values (default the first) |
| `"section": "Heading"` | | |
| `"note": "A line of text"` | | |

Every row can also have:
- `"tip"`: one line shown at the bottom of the window while the mouse is on the row. Use it to say what the setting does.
- `"show_if": "mymod_on"`: the row shows only while that switch is on (`"!mymod_on"`: while it's off).
- `"at_once": false`: for settings that only work after a restart. The page then marks them "after restart". Default `true`, except the `"switch"` of `"numbers"` or `"pictures"`, which is `false` by itself.

**Names**: letters, digits and `_`. Start them with your mod's id (`quickfights_power`), because players' settings for every mod are kept together and two mods using `power` would share it.

## Rules

```json
"rules": [
  {"on": "orgasm", "if": "mymod_on", "add": {"stamina": 50}},
  {"on": "battle_end", "won": true, "chance": 25, "add": {"energy": "$mymod_reward"}, "notify": "A second breath!"},
  {"on": "new_day", "set": {"fatigue": 0}}
]
```

### When: "on"

| `"on"` | Happens |
|---|---|
| `orgasm` | the heroine has an orgasm |
| `status_gained` | someone gets a status. Add `"status": "key"` for one status. Only the heroine's count, unless `"who": "anyone"`. |
| `battle_start` | a battle starts |
| `battle_end` | a battle ends. Add `"won": true` or `"won": false` for one result. |
| `new_day` | a new day begins |
| `map` | she's back on the map, between events and battles |
| `game_start` | a new game starts (before the difficulty choice) |
| `game_load` | a save was loaded |

### Only if

| | |
|---|---|
| `"if": "mymod_on"` | the switch is on. `"!mymod_on"`: it's off. A list `["a_on", "b_on"]`: all of them. |
| `"chance": 25` | only 25% of the time |
| `"difficulty": "normal"` | only on normal (or `"hard"`) |

### Changes

| | Does | Example |
|---|---|---|
| `"add"` | adds | `"add": {"stamina": 50}` |
| `"sub"` | takes away | `"sub": {"willpower": 10}` |
| `"set"` | sets to a value | `"set": {"fatigue": 0}` |
| `"mult"` | multiplies | `"mult": {"energy": 0.5}` (halves it) |
| `"give_status"` | gives her a status, by its key | `"give_status": "orgasm"` |
| `"notify"` | shows a short notice | `"notify": "Second wind!"` |
| `"start_scene"` | starts one of the game's sex events with the enemy she faces; only while she is down, only one that enemy has, and only if none is on (otherwise nothing happens). The events: `cock`, `mouth`, `titjob`, `vaginal`, `ass_1`, `breast_suck` | `"start_scene": "mouth"` |

A value can be a number, or `"$name"` for the value of one of your settings: `"add": {"stamina": "$mymod_power"}`.

**What can change**: the heroine's numbers. The common ones:
- resources: `stamina`, `energy`, `willpower`, `momentum`, `corruption` (0 to 100), `fatigue`, `arousal`;
- their maximums: `max_stamina`, `max_energy`, `max_willpower`, `max_momentum`, `max_arousal`.

The game keeps resources between 0 and their maximum, so adding too much is safe. `game.day` and other numbers of the game itself are written with `game.` in front. Your game index lists every number the heroine has.

If a rule can't do its change (a name the game doesn't have, a status key that doesn't exist), that rule is switched off, the player gets one notice, and your log says why. The other rules go on.

## Numbers

The game has hundreds of numbers, written in CAPITALS: pause lengths, costs, chances. A mod can give them new values:

```json
"numbers": {
  "switch": "mymod_on",
  "LEWD_ANIMATION_PAUSE": 0.5,
  "ANIMATION_PAUSE": 0.4
}
```

- `"switch"` (optional): the numbers only change while that switch is on.
- The values are set when the game starts, so changes need a restart. The switch is marked "after restart" on the page by itself.
- Some numbers are only read once when the game starts, and others are copied into other values early; changing those may do nothing. Try it, and check your log: it lists every number it changed, with the old value.

**Where to find the names**: your game index. Run once, with your game's folder:

```
python -I tools/scmk_game_index.py --game "C:\Games\SaintlyCorruption" --out C:\mods\index
```

`C:\mods\index\game_index.md` lists every number with the game's value, every status with its key, and more. SC Mod Studio can load it and offer the names in a list. The index describes your own copy of the game: keep it for yourself.

## Scenes

A whole new sex event, made of the game's pictures (or yours) by reference: nothing of the game's is copied. Its key starts with your mod id:

```json
"scenes": {
  "mymod_grind": {
    "title": "Grind",
    "desire": "pussy",
    "enemies": ["bandit"],
    "layers": ["body", "head", "penis"],
    "pictures": {"body": "images/scenes/sex_event_type_bandit/body.png",
                 "head": "image_sex_event_type_bandit_head_default",
                 "penis": "image_sex_event_type_bandit_penis_out"},
    "positions": [
      {"key": "main", "main": true, "cum": ["pussy_in", "pussy_on"],
       "steps": [{"status": "vaginal_sex", "act": "pussy_fuck",
                  "pictures": {"penis": "image_sex_event_type_bandit_penis_in"}}]}
    ],
    "gallery": {"location": "landingbay", "enemies": ["bandit"]}
  }
}
```

Every part of a scene, and what each can be, is in [API.md, "New scenes"](../code/API.md#new-scenes). Step by step: [A new scene by reference](../tutorials/09_NEW_SCENE.md). Scenes in `scmk.json` need SC Mod Kit 0.9.21: `"SCModKit": ">=0.9.21"` in mod.json (which wins) and `"kit": ">=0.9.21"` here (0.9.19 and 0.9.20 turned such a mod off in the game); SC Mod Studio 0.6.3 writes both when it saves. A scene's `"rig"` is the path the game finds the file by: for your own, `assets/<your mod's id>/rigs/<name>/scene.json`. Mistakes in a scene's shape are shown like any other; a name the game doesn't have (a status, an enemy type, a picture) switches that scene off when the game starts, with a notice, and your log says which.

## Testing
1. Put your folder in the game's `mods` folder (or use SC Mod Studio's **Try it in the game**).
2. Modifications: tick SC Mod Kit and your mod, Apply and Restart.
3. Your mod has a tab in the kit window (Modifications > your mod > **Options**). Its log is `mod_logs/<id>.txt`: it lists what your mod set up, every number it changed, and any mistake.

A rule whose event is rare (a lost battle) is easiest to test by making the event happen in the game. Coders can use the test runner (`tools/scmk_test`, in [Getting started](../code/GETTING_STARTED.md)).
