# SC Mod Studio

A desktop app for making Saintly Corruption mods, and later scenes on a rig. It will replace the Mod Maker
(`tools/SCModMaker`); until its packaged download comes (kit 0.9.13) both are here.

**0.2.0:** everything the Mod Maker does, and the files it makes are the Mod Maker's, byte for byte (the forms are
one Python module both apps use, `sidecar/scmk_maker_forms.py`):
- Mod: make a mod from a template, open one, its name, version, author, game and page title, check, save (with
  mistakes too, as the Mod Maker: the game keeps such a mod off), recent mods.
- Settings, Rules, Statuses, Skills, Numbers, Texts (a tab per language): the Mod Maker's lists and forms; a status
  icon or a skill's cut-in picked from your own pictures (never from a game folder). Numbers and pictures take the
  game's names from a game index (`tools/scmk_game_index.py`).
- Pictures: the switch, links and edits, and a preview with the game's picture read from the chosen game by
  reference (its archives and loose files, in memory, never copied); an edit is laid on it with CSS, close to the
  game's result, not exact.
- scmk.json: the file as it will be saved, Use this text.
- Try it in the game (saves, copies the mod into the game's mods folder, switches it on, starts the game: the only
  thing the Studio puts in a game folder), Make the zip; both off while the mod has mistakes.
- Translate (the models downloaded once, shared with the Mod Maker) and Convert.

Next: rigs (0.9.10 on).

## Its parts

| Folder | What | Tests |
|---|---|---|
| `sidecar/` | Python: `scmk_sidecar.py`, a JSON-over-stdio server around `scmk_maker_core.py` (the Mod Maker's core, moved here unchanged) and `scmk_maker_forms.py` (its forms; `tests/golden_forms.json` holds cases recorded from the Mod Maker's window). `build_sidecar.ps1` makes `dist/scmk-sidecar.exe` (PyInstaller, with the translation libraries and the translate and convert tools). | `python -I -m unittest discover -s tools/SCModStudio/sidecar/tests` |
| `core/` | Rust (`studio_core`): the game's `.rpa` archives read in memory (never written), the game's pictures for previews, game profiles, the sidecar process (restarted after a crash or a hang; long jobs wait from their last progress line), the mod being worked on. | `cargo test` in `core/` |
| `src-tauri/` | Rust: the Tauri 2 app, its commands, `--selftest`. | `cargo test` in `src-tauri/` (runs `--selftest`) |
| `ui/` | Svelte 5 + TypeScript + Vite: the window. | `npm test` and `npm run check` in `ui/` |

The sidecar protocol: one request per line, `{"id": 1, "method": "mod.open", "params": {"folder": "..."}}`, one answer
per line, `{"id": 1, "result": ...}` or `{"id": 1, "error": {"message": "...", "kind": "bad_request" | "failed"}}`.
A long job sends progress lines first, `{"id": 2, "progress": {"step": "download", "lang": "ru", "done": 12.5,
"total": 196}}`. The Studio keeps the mod being edited and sends its `info` and `data` with each step; the sidecar
keeps nothing. Methods:
- the mod: `ping`, `templates`, `mod.new`, `mod.open` (its data with the parts the Mod Maker's lists add, in their
  order), `mod.check`, `mod.save` (mistakes or not; they are given back), `mod.rows`, `json.text`, `json.use`;
- the forms and lists: `form.spec` (a form's fields and starting values), `form.apply` (what was typed, read and done
  as the Mod Maker's OK does), `list.remove`, `list.move`, `picture.take`;
- the game and the zip: `mod.install`, `mod.zip`;
- `convert.run`, `translate.status`, `translate.download`, `translate.run`.

## Build and run

Needs Rust (1.92 or newer), Node.js (24) and Python 3 with PyInstaller, ctranslate2 and sentencepiece.

```
cd tools/SCModStudio/ui
npm install
cd ..
node ui/node_modules/@tauri-apps/cli/tauri.js build --debug
src-tauri/target/debug/sc-mod-studio.exe --selftest
```

A build made in this repo runs the sidecar's script with the PC's Python; next to `scmk-sidecar.exe` it runs that
instead. `--selftest` checks the sidecar, the three templates, opening a mod, that a game folder is refused, that
machine translation can run and that Convert makes its copy, without a window; its lines also go to
`%TEMP%\scmk_studio_selftest.txt`. `cargo test` in `src-tauri/` builds the app without its window files (it would
look for the development server): build it with the Tauri CLI again before running it.

Version pins: `tauri` 2.12 and `tauri-plugin-dialog` 2.8 build on Rust 1.92 (newer ones need 1.94); the npm
`@tauri-apps/api` and `@tauri-apps/plugin-dialog` match them (the Tauri CLI refuses a mismatch).
