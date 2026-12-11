# SC Mod Studio

A desktop app for making Saintly Corruption mods, and scenes on a rig. It replaced the desktop Mod Maker in kit 0.9.13
(the same forms, the same files). The modder download carries it ready to run, in `tools/SCModStudio/app/`; build that
folder with `package.ps1` (below).

**0.7.1:** everything the Mod Maker does (since 0.2.0), and the Rigs section: bones (since 0.3.0), live preview
(since 0.4.0), motion (since 0.5.0), masks, import and export; mod.json in format 1, the file SCModStore reads too
(since 0.6.2); a mod with scenes in scmk.json asks for SC Mod Kit 0.9.21, which they need (since 0.6.3); its helper gets a minute to start, and Make the zip leaves the mod's own
zips out (since 0.6.4); the guided Convert: each change shown in plain words with its code before and after and a
tick, the copy made with the ticked ones, tried in the game with the original mod switched off there, and a How link
to the docs for each thing left by hand (since 0.7.0); Convert's whole report is always the mod's on screen, and the
released app keeps no folder of the computer it was built on (since 0.7.1).
The scmk.json it makes is the
Mod Maker's, byte for byte, but for "game", which is mod.json's since 0.6.2 (the forms are one Python module both apps use, `sidecar/scmk_maker_forms.py`):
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
- Translate (the models downloaded once, for every mod) and Convert (guided, in three steps: Preview with
  each change ticked, Make the copy, Try it in the game on the copy).

- Rigs: a rig folder (`skeleton.json`, `skin.json`, as SC Motion's `rigs/<key>/`) on its picture, read by reference
  from the chosen game or the rig folder. Bones added, moved and re-parented; reach circles (`skin`: centre, radius,
  strength), the floor (`root_floor`) and the pinned edges (`pin`); the kit's own checks. Saving writes only what
  changed: every bone, circle and number left as it was keeps its exact text, and a file nothing changed in isn't
  written. A new rig is made on one of the game's pictures. `studio.json` in the rig folder holds the picture's
  path, nothing else (`{"format": 1, "picture": {"game": "images/..."}}` or `{"file": "<in the rig folder>"}`).
  Bone names are a to z, 0 to 9 and `_`; a bone an animation, `scene.json`, `springs` or `detail` names can't be
  removed. Bones with a rotation are placed through their parents' world matrices (the kit's), so such a rig is
  edited like any other; a rig whose bones have a scale, a shear or another transform can be looked at only. The rig
  open last comes back.
- Rigs, Preview: the rig being edited, saved or not, played as the kit would play it after a save, written nowhere.
  The sidecar builds the files saving would write and has the kit's own rig read them (`kitmath`): its refusal shows
  instead of the preview. The window draws the picture with the kit's own skin shader (its GLSL text, from the kit,
  in the frame Ren'Py runs it in) on the quality tier's mesh, posed by the kit's pose maths ported to TypeScript
  (`ui/src/lib/kitrig.ts`, held to numbers the kit's maths gave: `ui/src/lib/fixtures/kitrig.json`, written by
  `sidecar/kitrig_fixture.py`). Animation, quality tier (High at first; each tier's mesh, bones drawn, frame rate,
  samples, smooth keys and springs as the game has them), clock (seconds a stroke, 0.8 at first), speed (50 to 200
  %), force (0 to 150 %), the bones drawn over it, Play/Pause and a scrub bar with the deepest moment (the hold's
  pose) marked. Without a picture it bends a plain grid. Only the skin's picture plays; a scene's other layers wait
  for 0.9.13.

- Rigs, Motion: each animation's moves, made and played at once (the preview plays the motion being edited).
  An animation is made one of two ways:
  - with generators: each bone's x, y (pixels, y down) and turn (degrees, clockwise) is a sum of moves, baked into
    the skeleton's keys by `tools/SCRig`'s `scrig_core.gen`, the code SC Motion's rig scripts use (bandit's motion
    written as these moves bakes its shipped keys byte for byte). A push (`amount`, `lag`: the most at the deepest
    moment, a part of a stroke later), a wobble (`amount`, `lag`, `shift`, stiffness `k`, damping `c`, `gain`: a
    spring's swing round the push it follows) and points (`[[t, value], ...]`, straight between, round the loop).
    The recipe is kept in `motion.json` beside the rig: `{"format": 1, "animations": {name: {"per_stroke": 16,
    "bones": {bone: {"x": [move...], "y": [...], "turn": [...]}}}}}`; the kit ignores it;
  - by hand: the keys table (time, x, y, turn, stepped).

  Each animation has its stroke length (seconds; keys by hand have their times scaled), and generators their keys a
  stroke. New animations; one `scene.json` names, or the last one, can't go. Each channel's curve over the stroke is
  drawn under the canvas. Saving changes only what changed, every number left as it was keeping its text.

- Rigs, Mask: masks of one colour in the rig folder, as `scene.json`'s `pictures` and `layers` use them: a polygon
  clicked on the canvas (points dragged, right-click removes one), or a picture's alpha (the rig's picture, another
  game picture by reference, or a file in the rig folder) above a threshold, inside a box dragged on the canvas; a
  feather, a colour, a file name (a to z, 0 to 9 and `_`, `.png`). The window works out only the alpha; the core
  writes it as a PNG of one colour (`core/src/masks.rs`, the only picture the Studio writes), so no picture's colours
  reach the file. How each was made is kept in `masks.json` (`{"format": 1, "masks": {name: recipe}}`; the kit
  ignores it); masks made by scripts show and can be replaced.
- Rigs, Import and Export: Import a rig... copies a rig folder's files into a new folder as they are; Import Spine...
  takes a Spine skeleton (.json) as it is and makes its skin for one of the game's pictures (a reach circle over the
  picture for the first bone, 80 px for the next 23), saying what the kit leaves out (scale and shear, slots and
  skins, bezier curves, bones past 24). Export... writes the kit's files (`skeleton.json`, `skin.json`, `scene.json`
  and the files it names in the rig folder) into an empty folder, byte for byte, nothing of the Studio's own; it's
  refused while the kit has mistakes. Nothing is imported out of, or exported into, a game folder.


## Its parts

| Folder | What | Tests |
|---|---|---|
| `sidecar/` | Python: `scmk_sidecar.py`, a JSON-over-stdio server around `scmk_maker_core.py` (the Mod Maker's core, moved here unchanged) and `scmk_maker_forms.py` (its forms; `tests/golden_forms.json` holds cases recorded from the Mod Maker's window) and `scmk_rig_project.py` (a rig's files as the Rigs section's model, and back, with `tools/SCRig`'s `scrig_core`) and `scmk_rig_motion.py` (motion recipes baked with `scrig_core.gen`, keys in the picture's terms) and `scmk_ai_fill.py` (AI fill: a cut part's hole drawn by the person's own ComfyUI over its HTTP API, run in a second sidecar so the first stays free). `build_sidecar.ps1` makes `dist/scmk-sidecar.exe` (PyInstaller, with the translation libraries, the translate and convert tools and `scrig_core`). | `python -I -m unittest discover -s tools/SCModStudio/sidecar/tests` |
| `core/` | Rust (`studio_core`): the game's `.rpa` archives read in memory (never written; the one archive it writes is a mod's own `<mod id>_fills.rpa`, its rigs' fill pictures, when it makes the zip), the game's pictures for previews, the rigs (refused inside a game folder; their pictures read, never copied), game profiles, the sidecar process (restarted after a crash or a hang; long jobs wait from their last progress line), the mod being worked on. | `cargo test` in `core/` |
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
- `convert.run` (with `skip`: the change ids left as they were; gives `changes` and `manual`), `convert.install` (a
  converted copy into the game, the original switched off), `translate.status`, `translate.download`, `translate.run`;
- rigs: `rig.open` (the model, the picture's path, the kit's mistakes, the scene's picture folder), `rig.new`,
  `rig.save` (only what changed; the model's `motion` too, with `motion.json`), `rig.check`, `rig.preview` (what
  the kit would play after a save, the motion baked: the files,
  the animation, the deepest moment, each tier's knobs and drawn bones, the kit's skin shader; or the kit's
  refusal), `rig.import` (a rig folder or a Spine skeleton into a new folder: the notes), `rig.export` (the names
  written). The masks' PNGs are written by the core (`rig_mask_write`), not the sidecar.

## Build and run

Needs Rust (1.92 or newer), Node.js (24) and Python 3 with PyInstaller, ctranslate2 and sentencepiece.

```
cd tools/SCModStudio/ui
npm install
cd ..
node ui/node_modules/@tauri-apps/cli/tauri.js build --debug
src-tauri/target/debug/sc-mod-studio.exe --selftest
```

The modder download's `app/` folder: `powershell -ExecutionPolicy Bypass -File tools/SCModStudio/package.ps1` builds
the sidecar's exe and the release app, and writes them with a README and the bundled licences into `app/`.

A build made in this repo runs the sidecar's script with the PC's Python; next to `scmk-sidecar.exe` it runs that
instead. `--selftest` checks the sidecar, the three templates, opening a mod, that a game folder is refused, that
machine translation can run, that Convert makes its copy, that a new rig is made and saved, that its preview
comes back with the kit's shader and that a generator given to it is baked and kept, without a window; its lines
also go to
`%TEMP%\scmk_studio_selftest.txt`. `cargo test` in `src-tauri/` builds the app without its window files (it would
look for the development server): build it with the Tauri CLI again before running it.

Version pins: `tauri` 2.12 and `tauri-plugin-dialog` 2.8 build on Rust 1.92 (newer ones need 1.94); the npm
`@tauri-apps/api` and `@tauri-apps/plugin-dialog` match them (the Tauri CLI refuses a mismatch).
