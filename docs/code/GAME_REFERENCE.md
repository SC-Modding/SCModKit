# Game reference (Saintly Corruption 0.15)

A map of the game's code for modders: where things live and what they're called. Everything here was read from game 0.15 (Ren'Py 8.5). After a game update, run `tools/scmk_update_check.py` to see what moved.

The game's scripts are in `game/source/` once the game is extracted. A file path below is relative to `game/source/`.

For the full lists (every class with its methods, every status and skill with its key, every number, label and screen), make your own game index: `python -I tools/scmk_game_index.py --game <your game> --out <folder>`. It's read from your copy of the game while it runs, so it needs no extracting. Keep it for yourself.

Many common moments already have a kit event, so you don't need the game's code for them: see [Events](EVENTS.md).

## How mods load
- `game/mod_support.rpe.py` reads `mods/enabled.json` and adds each enabled mod folder to Ren'Py's search path, before scripts load. Desktop only: the game loads no mods on Android.
- Every enabled mod folder is one big shared file space with the game. A file at the game's own path replaces it, and two mods with the same path collide.
- `mod.json` is read for `name`, `author`, `version` only. The Modifications menu shows the first `.md` or `.txt` (README first) as the description. With the kit on, `README.<lang>.txt` in the player's language comes first (`scmk_readme_pick`).
- Ren'Py runs `.rpy` from a mod folder and `.rpyc` from inside a mod's `.rpa`. It does not run `.rpy` from inside an archive.
- Mods load only for the `run` and `test` commands. Ren'Py's `lint` and `compile` ignore them.

## The big objects
They're made in `label start.init_variables` (`game/script.rpy`) when a game starts, not at init, so **they don't exist on the main menu**. Check `"hero" in globals()` before using them outside a running game.

| Name | Class (file) | What |
|---|---|---|
| `hero` | `Hero` (`models/hero.rpy`) | the heroine |
| `game` | `Game` (`models/game.rpy`) | the run: location, breadcrumbs (skill menus), perk values like difficulty |
| `event_manager` | `EventManager` (`models/event_manager.rpy`) | the battle or event in progress: enemies, labels, turns, transitions |
| `statistic` | `Statistic` (`models/statistic.rpy`) | counters (`statistic.set_value(key, 1)`) |
| `story` | `Story` (`models/quest.rpy`) | quest stages |
| `translation` | `Translate` (`translation.rpy`) | texts in the player's language (exists from init) |
| `current_scene` | a `SceneManager` subclass | the picture side of a sex event or scene |

They're saved in save files, so changes to them persist. **Never put objects of your own classes on them**: a save holding them won't load once your mod is removed. Store plain values (numbers, strings, lists, dicts), or keep your data in `persistent`.

## The heroine (`Hero`)
- **Resources** (properties, clamped by their setters): `stamina`, `energy`, `willpower`, `momentum`, `corruption` (0 to 100), `fatigue`, `arousal`.
- **Maximums:** `max_stamina`, `max_energy`, `max_willpower` (they shrink with fatigue), `max_momentum`, `max_arousal`.
- **Stats:** `endurance`, `agility`, `perception`, and `desires` (a `Desire` per `DESIRE_*_KEY`: cock, mouth, breast, pussy, ass).
- **Statuses** (`StatusInterface`, `models/status.rpy`):
  - `apply_status(status)`: copies a `Status` onto her and returns the applied copy. Hook this to react to any status.
  - `get_status(key)`, `remove_status(status)`; `statuses` is the list.
- **Perks:** `apply_perk`, `has_perk(key)`, `get_perk_value(stat)` (`models/perk.rpy`).
- **Cum** (`CumInterface`): `hero.cum` is a dict by `CUM_*` place, plus `is_cummed(place)` and `clear_cum()`.
- **Lose condition:** `is_lose_condition` (stamina and energy both under 10%).

## Statuses (`Status`, `models/status.rpy`; the game's own are in `statuses/`)

```python
Status(key, icon, stats, duration, is_infinite=False, status_label="", time_for_calc=PRE_ACTION_CALC, group=None, tags=None)
```

- `key` identifies it, and two statuses are equal when their keys are.
- `stats` holds `PERK_STAT_*` modifiers.
- `status_label` is a label the game calls while the status is on (OrgasmDebuffMod uses that to skip turns).
- `StackableStatus` stacks.
- Texts come from `ui.statuses.<key>` in the translation files.
- Example of a game status: `orgasm_status` (`statuses/arousal/orgasm.rpy`). It's applied in `label arousal_core.orgasm` (`core/arousal.rpy`), which the game reaches through `label arousal_event.orgasm` (`events/arousal.rpy`).

## Skills (`Skill`, `models/skill.rpy`; the game's own are in `skills/`)

```python
Skill(key=..., label="your_label", cost=30, cost_type=WILLPOWER_LABEL, include_arousal=False,
      target_type=SKILL_TARGET_CURRENT_ENEMY, condition=fn, contexts=(BATTLE_LABEL,), return_menu_id=MAIN_MENU_ID)
```

- `label` is the Ren'Py label that runs the skill. The cost is already paid when it's called.
- `cost_type` is `STAMINA_LABEL`, `ENERGY_LABEL` or `WILLPOWER_LABEL`.
- **Menus:**
  - The battle willpower menu comes from `get_basic_willpower_skills(source)` (`skills/main.rpy`), with `source` one of `BATTLE_LABEL`, `SEX_EVENT_LABEL`, `DOWN_LABEL`. Hook it to add a skill (Raise Arms does this).
  - Stamina: `get_basic_stamina_skills()`, plus perk skills from `get_skill_list(hero.perks_with_skill_info, ...)`.
  - Menu buttons are in `game.breadcrumbs` (set in `label start.populate_breadcrumbs`).
- Texts: `skill.<key>_text` and `skill.<key>_tooltip`.

## Battles (`core/battle.rpy` and friends)
- The heroine's actions are in `label battle_hero_core.*` (`hit`, `miss`, `check_counter_attack`).
- The enemies' actions are in `label battle_enemy_core.*` (`look`, `speak`, `hit`, `miss`, `defence`, `lewd_attack`, `finishing_attack`).
- **The enemy's next action:**
  - `event_manager.set_enemy_intent(enemy, label)`, `get_enemy_intent(enemy)`.
  - The current target is `event_manager.get_current_enemy()`.
- **Moving to another event:**
  - `event_manager.request_transition(label)`.
  - Into a sex event: `request_event_scene_transition(label, main_enemy, desire_key)`. The main loop jumps after your skill label returns.
- **Battle pictures:** `images/scenes/battle/` holds the heroine's poses (`attack_`, `counter_`, `evade_`, `hit_` … `_<0-2>_<25|50|75|100>`). The arousal close-ups are in `images/scenes/battle_arousal/`.
- **Screens:**
  - `battle_screen`;
  - `battle_animation` (cut-ins: `show screen battle_animation(image, animation_transform=...)`);
  - `lewd_animation` (the arousal close-up);
  - `arousal_bar`, `enemy_list`, `action_menu`.

## Sex events and scenes
A sex event is a `SceneManager` subclass (`models/scene_manager.rpy`) plus labels. The game's own are in `core/sex_event.rpy` and `scenes/`. Raise Arms' Kneel Down follows `sex_event_breast_suck`. The pattern:

1. A class with `SCENE_DIRECTORY` (your pictures folder under `SCENE_ROOT`, default `images/scenes`) and `SPRITE_SCREEN` (the screen that draws the layers).
   - `check_directory()` must find files there.
   - `update(dict)` only accepts attributes set in `__init__`.
2. A prepare label:
   - `hide_scenes()`, `event_manager.clean_scene_setup()`, `event_manager.is_sex_event = True`;
   - `current_scene = YourScene()`;
   - `call location_core.check_scene_availability(current_scene)`;
   - `event_manager.update(labels_dict)`;
   - `call event_core.scene(bool_unlock_scene=True)`;
   - `event_manager.configure_event_scene(enemies, positions, fallback_status, end_label)`;
   - `renpy.jump(event_manager.main_label)`.
3. `labels_dict` names your enemy-turn, monitoring and end labels (see `RAISE_ARMS_SCENE_EVENT_LABELS` in Raise Arms for every key).
4. Two screens, named `<SCENE_DIRECTORY>_sprite` and `<SCENE_DIRECTORY>_screen`: `event_core.scene` shows them by that name.

## The gallery (`core/gallery.rpy`)
- `REPLAY_MENU_DATA` is a list of dicts: `id`, `title_key`, `preview`, `tooltip_key`, `label` (what a replay runs), `location`, `enemies`.
  - Builds with extra content have more entries. That's what `scmk.has_replay(id)` checks.
  - It's `define 3`: change it at init 4 or later.
- A replay runs its `label` with `_in_replay` set. Gallery Motion uses that to act only in replays.
- **Unlocking:**
  - Scenes unlock through the game's own scene unlocks (`core/scene_unlocks.rpy`).
  - Ren'Py's `config.no_replay_seen = True` is set.
  - Don't unlock what the player hasn't earned, and never content they haven't paid for (see [WHY.md](../WHY.md)).

## Texts (`translation.rpy`)
- `translation.get_value("file.key")` reads `translation/<lang>/<file>.json`, with English as the base and the player's language merged over it. The result is `NOT_FOUND_TRANSLATE` when missing.
- `persistent.translation` is the player's language: `en`, `ru`, `fr`, `es`, `de`, `zh-Hans`.
- The game loads every `translation/<lang>/*.json` on the search path, so a mod's own `translation/en/mod_<id>.json` works with no code (`MYMOD.text`).

## Sound
`sfx_manager` (`models/sfx_manager.rpy`) plays the game's action sounds:
- `sfx_manager.play_scene_action(action="sex.orgasm")`;
- `play_arousal_action_sfx("cock", hero)`.

## Handy screens and settings
- `main_menu`, `modifications` (the mods menu: its picked mod is the screen variable `str_preview`), `scene_gallery`, `hero_menu`.
- `MOD_MENU_ART` (`gui/modifications.rpy`) has the mods menu's art: `row_normal`, `row_selected`, `checkbox_on`, `checkbox_off`, `button_primary`, `button_secondary`. The kit window uses it.
- `config.version` is the game version (`"0.15"`).

## Before you rely on something here
Names change between game versions. Use the kit's hooks (`MYMOD.wrap`) and checks (`has_label`, `has_replay`), so a missing name gives a warning instead of a crash. Run the update check on each new game version.
