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
- Docs: GETTING_STARTED.md, RECIPES.md.
