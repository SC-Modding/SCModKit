# SC Mod Studio

A desktop app for making Saintly Corruption mods, and later scenes on a rig. It will replace the Mod Maker
(`tools/SCModMaker`) when it can do all it does; until then both are here.

**0.1.0 (a preview):** the frame and its layers. The Mod section works: make a mod from a template, open one, edit its
name, version, author and game, check it (without saving too), save it; recent mods; game folders the Studio
never writes into. The other sections say which step brings them (0.9.9: the Mod Maker's forms, pictures,
translation and conversion; 0.9.10 on: rigs).

## Its parts

| Folder | What | Tests |
|---|---|---|
| `sidecar/` | Python: `scmk_sidecar.py`, a JSON-over-stdio server around `scmk_maker_core.py` (the Mod Maker's core, moved here unchanged). `build_sidecar.ps1` makes `dist/scmk-sidecar.exe` (PyInstaller). | `python -I tools/SCModStudio/sidecar/tests/test_sidecar.py` |
| `core/` | Rust (`studio_core`): the game's `.rpa` archives read in memory (never written), game profiles, the sidecar process (restarted after a crash or a hang), the mod being worked on. | `cargo test` in `core/` |
| `src-tauri/` | Rust: the Tauri 2 app, its commands, `--selftest`. | `cargo test` in `src-tauri/` (runs `--selftest`) |
| `ui/` | Svelte 5 + TypeScript + Vite: the window. | `npm test` and `npm run check` in `ui/` |

The sidecar protocol: one request per line, `{"id": 1, "method": "mod.open", "params": {"folder": "..."}}`, one answer
per line, `{"id": 1, "result": ...}` or `{"id": 1, "error": {"message": "...", "kind": "bad_request" | "failed"}}`.
Methods: `ping`, `templates`, `mod.new`, `mod.open`, `mod.check` (the files, or `info` and `data` as edited),
`mod.save` (only without mistakes).

## Build and run

Needs Rust (1.92 or newer), Node.js (24) and Python 3 with PyInstaller.

```
cd tools/SCModStudio/ui
npm install
cd ..
node ui/node_modules/@tauri-apps/cli/tauri.js build --debug
src-tauri/target/debug/sc-mod-studio.exe --selftest
```

A build made in this repo runs the sidecar's script with the PC's Python; next to `scmk-sidecar.exe` it runs that
instead. `--selftest` checks the sidecar, the three templates, opening a mod and that a game folder is refused,
without a window; its lines also go to `%TEMP%\scmk_studio_selftest.txt`.

Version pins: `tauri` 2.12 and `tauri-plugin-dialog` 2.8 build on Rust 1.92 (newer ones need 1.94); the npm
`@tauri-apps/api` and `@tauri-apps/plugin-dialog` match them (the Tauri CLI refuses a mismatch).
