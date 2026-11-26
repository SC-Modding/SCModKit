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
