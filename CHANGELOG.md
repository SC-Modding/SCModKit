# Changelog

## 0.1.0 (not released yet)
First version, the core.

**Mods**
- Register a mod (`scmk.register`) with game and needs version checks.
- Find other mods by kit id, folder or name (`scmk.has_mod`), with versions.

**Errors and logs**
- Per-mod logs in `mod_logs/`.
- Warnings that show once as a notice.
- The error guard: a failing setup switches only that mod off.

**Hooks and keys**
- Hooks that chain (`wrap`). A broken hook falls back to the original.
- A key registry: clashes are reported, the second mod waits, and the player rebinds on the Keys page.

**Settings and window**
- Settings pages: toggle, half-width toggles, slider, choice, note, button, show_if.
- One window with a tab per mod, plus Keys and Mods tabs, in the game's own look.
- An Options button in the game's Modifications menu, placed next to SCModStore's arrows when it is installed.

**Files, texts and content**
- File helpers under `assets/<id>/`, and an art version check.
- Texts from the game's own translation files (`translation/<lang>/mod_<id>.json`) or from code.
- Gating (`has_replay`, `has_label`) and the lock for files tied to paid content.

**For modders**
- `template/MyMod`: a starter mod with the needs-kit check, a settings page, a key, texts in JSON and a commented
  hook.
- `examples/BalanceTweak` (sliders, a chained hook on `Hero.apply_status`) and `examples/PictureSwap` (no code).
- Tools:
  - `scmk_pack.py`: pack folders into an `.rpa`, and lock files to game content. It reads the key files loose or
    straight from the game's own archives, with a reader that refuses any code in an archive index.
  - `scmk_release.ps1`: tag and zip a mod from git.
  - `scmk_test/`: runs the real game with your mods in a throwaway copy, with scripted steps and a report.
  - `scmk_update_check.py`: compares two game builds, including class inheritance for hooks, and lists what your
    mods use that changed.
- Docs: GETTING_STARTED.md, RECIPES.md, GAME_REFERENCE.md (the game's code for modders), TROUBLESHOOTING.md,
  VERSIONING.md (versions and the compatibility promise), PLAYERS.md.
- Templates `MyPictures` (picture pack with a switch), `MyTweak`, `MyTranslation` (fix the game's texts, translate
  mods) and `MyAddon` (add-on for another mod), next to `MyMod`.

**Refinements**
- The kit window and its notes in the game's languages (en, ru, fr, es, de, zh-Hans), with the game's fonts, so
  Chinese shows. Better translations can come as `translation/<lang>/mod_SCModKit.json`.
- Plain words for players: warnings say what happened and point to the log; code names and errors go to the log
  only. Technical details on the Mods page sit behind "Details for mod authors".
- Every settings page has Reset to defaults.
- Keys page: Clashes only, and a filter by mod.
- `MYMOD.swap_file`: swap a game file for yours while a setting is on, shared between mods.
- Fixed: a key clash crashed the Keys page (a text with a {key} placeholder).
- Test runner prints reports in any language.
- Settings: `page.section(...)` headings, and `tip=` lines shown while the mouse is on a row.
- Every mod on the kit gets a tab that starts with its version, author and description (from its README).
- Notices at start come as one list on the main menu, with a button to the mods window.
- The kit's key label follows the language.
- `MYMOD.save_get` / `save_set`: per-playthrough data saved with the game, plain values only, so saves never break
  when a mod is removed.
- `tools/scmk_new.py`: make a mod from any template with every name renamed.
- `tests/test_kit.py`: 21 self-tests without the game (versions, warnings, hooks, keys, texts in every language,
  the lock against the pack tool, swaps, save data, archives and refusing code in them, the update check, the
  generator).
- Docs: TUTORIAL.md (Second Wind, step by step, with screenshots), and `examples/SecondWind`.
