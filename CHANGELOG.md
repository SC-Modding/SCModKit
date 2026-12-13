# Changelog

## 1.4.5 (2026-12-13, release)
For modders: rigs that use your own painting. A cut part now moves over everything a scene draws, on every picture
of it (her outfit stages too), and a rig's parts can be pieces you paint yourself over the game's picture in Krita or
Photoshop: an arm drawn on past the shoulder, under her body, lifts with no gap. SC Mod Studio 0.12.0 brings the PSD
in, layer by layer, and sets the order the pieces are drawn in. For players: smaller fixes (Auto quality rests once
it has picked, a scene whose mod is gone ends cleanly). Every rig made earlier plays as it did.

**Downloads:** `SCModKit-1.4.5.zip` for players (the `SCModKit` folder for the game's `mods` folder) and
`SCModKit-1.4.5-modder.zip` for modders (this repo with SC Mod Studio 0.12.0 ready to run in `tools/SCModStudio/app`).
The modder download is for making mods: unzip it into a folder of its own, never into the game.

**Updating from 1.0.0 or newer:** unzip over it. Nothing needs deleting, and your settings and saves are kept. Every
rig made earlier opens, plays and saves as it did; a rig whose cuts you change in SC Mod Studio 0.12.0 is saved in
the new form, which needs SC Mod Kit 1.4.5.

**For modders: rig files**
- **Cuts on every picture** (`skin.json`'s `"cuts"` without `"picture"`): a rig's cut parts are cut out of every
  picture it bends, each with its own fill (`"fills"`, by picture), pictures left uncut in `"skip"`. 1.4.0's form
  reads as before.
- **Parts over everything:** in a rig scene the lowest picture the rig catches draws the whole stack, every picture's
  base in the game's order, then every part, so an arm cut from her body moves over the outfit above it. A plain
  dissolve fades the old stack into the new with the parts on top; other transitions draw each picture on its own
  while they run. A scene layer's `"place"` says how the game places that layer's pictures, which the stack keeps.
- **Pieces** (`"cuts": {"pieces": [...]}`): the parts as named pieces in the order they're drawn, each with a bone, a
  shape (a mask the picture's size) or both, and art of its own per picture: your drawing of the piece, drawn instead
  of the game's pixels. An arm drawn on past the shoulder with a torso piece over it looks as the game's at rest and
  shows no gap when it lifts. A bound piece's art past its bone's painting bends with the bone (it takes the weights
  of the nearest painted point), at every quality tier; a piece without a bone bends with the body around it.
- **The scene's other draws in the order:** a scene layer's `"after": piece` draws it right after that piece (her eyes
  riding the neck over a torso piece).
- A see-through pixel under a cut stays see-through (1.4.0 filled it, which showed at rest). A scene's fills and
  pieces are made when it first comes on, nothing at game start.
- Art ships only packed, in `<mod id>_fills.rpa` with the fills; a PSD never ships. Every key in
  [Rig files](docs/code/RIG_FORMAT.md).

**For modders: SC Mod Studio 0.12.0**
- **Fills for** in Cut it out picks any of the scene's pictures the rig bends; **Skip this picture**; Check the rig
  warns about a game picture named like the scene's that no layer catches.
- **Bring in a PSD...** (8 bits, RGB, as Krita, Photoshop and GIMP save it): each layer becomes a piece with art, a
  shape, a fill, or is left out (the game's picture you painted over), guessed from its name and changeable before
  anything is written; bringing one in again updates the pieces it names. Checked with files Krita and GIMP saved
  themselves; Photoshop's layout only with test files built to it. **Write a starting PSD...** saves one with no art
  in it, a layer for each piece.
- **Pieces** list in Paint: the pieces and the scene's other draws in drawing order, moved up and down; a piece's
  bone; **Use a picture...** for a piece's art. Preview and Motion draw the pieces in order with their art, bending as
  the game does. Check the rig warns about a piece over a scene draw still below it, and a piece on an unpainted bone.
- Posing by dragging follows Force, as playing does. Check says when mod.json's id isn't the folder's name, as the
  game does, and Make the zip waits until it is.

**Fixes**
- For players: Quality Auto rests once it has picked; a held rig no longer keeps the screen redrawing at full rate; a
  scene whose mod is gone clears the men's positions as the game's own ends do, and a save loaded after a scene ended
  its own way leaves the map alone; the game's own notice stays when it refuses a mod set; a transition elsewhere on
  the screen leaves a rig scene drawn.
- For modders: one failing `"anims"` entry no longer drops a good one before it; a scene.json at a mod's root takes
  only its own files in the live link; NaN in a mod's files is "not valid JSON"; saving adds no game range to a mod
  that had none; a refused number shows the old one again; a cleared "Add a key" adds nothing; a stroke made while
  saving is kept; the live link says the game's kit must be 1.1.0 or later when it never links; and smaller ones.

## 1.4.0 (2026-12-11, release)
For modders: rigs from one picture, closer to what Spine and Live2D give you, in SC Mod Studio 0.11.0. A painted part
now bends exactly where it was painted at every quality, and can be cut out of the picture so it moves as a piece of
its own over what was behind it, which is filled: by the game, by a picture of your own, or by your own ComfyUI. With
zoom, a key bar in Motion, an eraser that erases and a check for an arm that wobbles the body. Nothing changes for
players: every rig made earlier plays as it did.

**Downloads:** `SCModKit-1.4.0.zip` for players (the `SCModKit` folder for the game's `mods` folder) and
`SCModKit-1.4.0-modder.zip` for modders (this repo with SC Mod Studio 0.11.0 ready to run in `tools/SCModStudio/app`).
The modder download is for making mods: unzip it into a folder of its own, never into the game.

**Updating from 1.0.0 or newer:** unzip over it. Nothing needs deleting, and your settings and saves are kept. Every
rig made earlier opens, plays and saves as it did.

**For modders: rig files**
- `skin.json`'s `"mesh"` (`mesh.json`, which SC Mod Studio writes when you save): a mesh a quality tier that follows
  the paintings, with many points along a painted edge and few elsewhere. Every tier draws a painted part on it,
  Light too, so its edge bends where it was painted, within a few pixels (before: up to 124 px at Light). A wrong or
  missing file leaves the rig as it was, with one line in the log.
- `skin.json`'s `"cuts"`: painted parts cut out of the rig's own picture. The game draws the picture with each part's
  area filled, bent without the cut bones, then each part on top, bent by the whole skin, at every tier: a sleeve
  swings away from her body and her side stays whole. A part is where its painting is over half, so the bone's soft
  reach stays on the body. The fill is made from the pixels around the hole when the rig
  loads, in memory, never written; or `"fill"` names a prepared picture beside the skin. A fill is made from the
  game's art, so it ships only packed in the mod's .rpa. Anything wrong leaves that part uncut, with one line in the
  log. Both keys need SC Mod Kit 1.4.0; an older kit ignores them. Every key in [Rig files](docs/code/RIG_FORMAT.md).

**For modders: SC Mod Studio 0.11.0**
- **Cut it out**, in Paint, for the chosen painted bone. What fills the hole: **Built-in** (the game makes it), **a
  picture of your own** (**Export the hole...** writes the hole and a start picture for any paint program, **Use a
  picture...** takes the result), or **AI fill** through your own ComfyUI (**List** its checkpoints, **Make it**,
  **Again**, **Stop**; the Studio works on meanwhile and never downloads a model; a few words steer it, as "bare
  arm"). Preview and Motion draw the cut as
  the game does. **Make the zip** packs every rig's fills into `<mod id>_fills.rpa`, never loose.
- **Hardness** for the brush: 0 is the soft brush as before, 100 keeps full strength almost to its rim, for an edge
  that bends cleanly. Saving builds the rig's mesh from the paintings; the **Mesh** icon shows it at each tier.
- **The eraser erases.** One stroke clears the middle half of the brush completely, a faint pull too, then fades out
  to its edge. Before, it only cleared the brush's very middle, so an arm's soft reach on the body stayed.
- **Check the rig catches an arm that wobbles the body.** An arm's soft reach on what the body holds (her head, her
  chest) swings it a few pixels when the arm turns: "bone2 pulls a little on what the body holds (up to 8%): it
  wobbles when bone2 moves". **Fade it**, or **Fix all**, fades that pull out over the body, never cutting it. A bone
  drawn by its circle becomes painted for it, and the rig then needs SC Mod Kit 1.3.0 (the note says so).
- **Zoom.** The mouse wheel zooms around the pointer (up to 1600%), a middle-button drag or **Space** and a drag
  moves the view, **Fit** brings back the whole picture. Every tool works zoomed in, the brush too, and Motion and
  Preview keep the same view.
- **The key bar** in Motion: each moving bone's keys along the stroke. Drag a key to change its time, double-click
  for a key that holds the pose there (at Extreme's smooth curve it bends a little), **Delete** to remove one. The stroke's start and end keys stay. An animation
  made with moves shows its keys greyed.
- **Icons** on the Rigs page's rows: less room, a cleaner page. Point at one to see its name; **Save the rig** keeps
  its words.

## 1.3.0 (2026-12-11, release)
For modders: rigs anyone can make, in SC Mod Studio 0.9.0. Add a bone by dragging from the joint to the tip, see what
each bone moves, let the Studio fix what's wrong, pose a part by dragging it, paint what each bone moves, and give a
sleeve or hair a trail. At High and up the game bends a painted part exactly where it was painted. For players:
fixes in SC Motion 0.4.1, Battle Motion 0.5.1 and Gallery Motion 1.7.1.

**Downloads:** `SCModKit-1.3.0.zip` for players (the `SCModKit` folder for the game's `mods` folder) and
`SCModKit-1.3.0-modder.zip` for modders (this repo with SC Mod Studio 0.9.0 ready to run in `tools/SCModStudio/app`).
The modder download is for making mods: unzip it into a folder of its own, never into the game.

**Updating from 1.0.0 or newer:** unzip over it. Nothing needs deleting, and your settings and saves are kept. Every
rig made earlier opens, plays and saves as it did.

**For players**
- Fixed: one breathing drawn on two sprites at once (each shown at another time) jolted both; each keeps its own.
- Rigs whose parts were painted in SC Mod Studio bend along the painting: at High, Ultra and Extreme exactly as
  painted, at Light and Medium by soft circles made from it.

**For modders: rig files**
- `skin.json`'s `"dabs"`: a bone's painting as soft circles added to its pull (8 a bone, 32 a rig), on every card
  and tier; a bone a tier leaves out takes its dabs with it.
- `skin.json`'s `"maps"` (`maps.json`, which SC Mod Studio writes): each painted bone's painting at the points of the
  High, Ultra and Extreme grids, which those tiers bend it by. A wrong or missing file only costs the exact painting:
  the rig plays on its dabs, with one line in the log. Both need SC Mod Kit 1.3.0. Every key in
  [Rig files](docs/code/RIG_FORMAT.md).

**For modders: SC Mod Studio 0.9.0**
- **Add bone is a drag from the joint to the tip of the part** (a shoulder to its hand): the pivot goes at the joint,
  a reach circle covers the part, its parent is the bone that holds the joint, and the body's circle makes room for
  it. A new rig starts on the figure, not the whole canvas.
- **What moves**: the picture tinted by what each bone moves, each bone in its own colour; pointing at a spot says it
  in words ("Here: bone2 62%, root 38%").
- **Check the rig**: plain warnings with a fix each (Place it again, Make room), and **Fix all** for every fix at
  once, one undo step.
- **Add a move** in Motion: Swing up and down, Swing side to side, Slide, Bob, Wobble, and **Trail** (a part follows
  its parent's turn a little late, swings past and settles: sleeves, hair), the direction worked out from the bone.
- **Pose it by dragging**: in Motion, click a part's dot, drag it up, then down; it swings both sides of where it's
  drawn. Shift + drag slides it instead. Faint ghosts show the two poses.
- **Paint**: pick a bone, paint where it moves the picture, erase where it shouldn't. Each stroke becomes the bone's
  soft dabs and is one undo step; the first stroke turns its reach circle into paint. The paintings are kept in the
  rig folder (`paint/<bone>.png`); saving writes `maps.json` from them. The preview at High and up shows the exact
  painting, as the game draws it. Export and import carry them.
- Every field of every form says what it does (point at its name). Lists you type in show every choice. A Browse...
  window for the game's pictures (folders, search, thumbnails). Undo and Redo everywhere (Ctrl+Z, Ctrl+Y).

## 1.2.0 (2026-12-09, release)
For players: with SC Motion 0.4.0, Battle Motion 0.5.0 and Gallery Motion 1.7.0, motion that follows her arousal,
sounds in step in fights and the gallery, her breathing in fights and on the map, and the gallery's photo mode,
camera and slideshow. The kit gives the general pieces; the mods tie them to the game.

**Downloads:** `SCModKit-1.2.0.zip` for players (the `SCModKit` folder for the game's `mods` folder) and
`SCModKit-1.2.0-modder.zip` for modders (this repo with SC Mod Studio 0.8.1 ready to run in `tools/SCModStudio/app`).
The modder download is for making mods: unzip it into a folder of its own, never into the game.

**Updating from 1.0.0 or newer:** unzip over it. Nothing needs deleting, and your settings and saves are kept. SC
Motion 0.4.0, Battle Motion 0.5.0 and Gallery Motion 1.7.0 need this kit; older versions of them keep working with it.

**For modders**
- `clock.follow(fn, speed, force, every, glide)`: a clock's speed and force follow a value from 0 to 1 (her arousal),
  0.7 to 1.6 times the speed and 85% to 115% of the force at first, along `value ** 1.5`, gliding, never jumping;
  `clock.amount()` is the force now (the kit's slides and rigs scale by it); `clock.ease(to, seconds)` eases one more
  factor on the speed (a climax's slow-down). The player's `set_speed` multiplies on top. The force moves a little
  on every frame, never in a step; after a rest the follow starts at its target. Clocks are `NoRollback`: they
  change while playing and stay out of rollback.
- `scmk.sound.Loop(clock, resolve, at)`: a scene's sounds in step with a clock's strokes (the stroke on two channels
  taking turns, a quieter "around", breaths with a gap and a volume, a moan every n strokes), the game's sounds by
  their keys through the mod's `resolve`; `"quiet"` waits for the game's own channels. One loop plays at a time.
  Five kit channels on the sfx mixer.
- `scmk.motion.breathe(rise, fall, amount, paused, height)`: the game's own breath made settable (every number may be a
  function), placed as the game's (truecenter), pausing to rest and starting again from rest, the bottom edge kept
  or `pivot` point still; in a save it goes as None, so saves never need the kit or the mod; `scmk_breath_at(...)`.
- API.md's Motion section: following, sound in step, breathing.

## 1.1.6 (2026-12-09, release)
A fix from a player's report: saving with SC Armour after the chapel's skill page. For modders, SC Mod Studio 0.8.1.

**Downloads:** `SCModKit-1.1.6.zip` for players (the `SCModKit` folder for the game's `mods` folder) and
`SCModKit-1.1.6-modder.zip` for modders (this repo with SC Mod Studio 0.8.1 ready to run in `tools/SCModStudio/app`).
The modder download is for making mods: unzip it into a folder of its own, never into the game.

**Updating from 1.0.0 or newer:** unzip over it. Nothing needs deleting, and your settings and saves are kept.

**Fixed**
- Saving could stop the game with "Can't get local object '_scmk_game_page.<locals>.<lambda>'" once the chapel's
  skill page had been open with a mod's tab on it (SC Armour's Armour tab): the tab kept the mod itself in what the
  game saves. It keeps only the tab's name and picture now. Your saves are fine: only saving failed, and it works
  again after the update.

**For modders**
- SC Mod Studio 0.8.1: the **Link** and **Edit** forms on the Pictures page show the pictures they name while you type or
  choose them (the game's, read where it is, and yours from `assets/<id>/`; an edit's colour, tint, flip and crop on
  it), so you see which picture you are linking before **OK**.

## 1.1.5 (2026-12-08, release)
For modders: SC Mod Studio 0.8.0's live link to the game, and pieces for mods that change fights (new enemy types,
attack skills, perks of your own, her outfit stage). Also two fixes from players' reports.

**Downloads:** `SCModKit-1.1.5.zip` for players (the `SCModKit` folder for the game's `mods` folder) and
`SCModKit-1.1.5-modder.zip` for modders (this repo with SC Mod Studio 0.8.0 ready to run in `tools/SCModStudio/app`).
The modder download is for making mods: unzip it into a folder of its own, never into the game.

**Updating from 1.0.0 or 1.0.1:** unzip over it. Nothing needs deleting, and your settings and saves are kept.

**For modders**
- The live link ([The live link](docs/nocode/MOD_STUDIO.md#the-live-link-since-080-sc-mod-kit-11)): the game SC Mod
  Studio's **Try it in the game** starts stays linked, and any file you save in your mod's folder then shows in it,
  half a second after the last save, without a restart. A rig file (of a scene the game has loaded) is read again at
  once, anywhere, the gallery too; a picture is shown anew; anything else (`scmk.json`, a script, a text) through Ren'Py's
  reload of the scripts, which comes back where the game was (in a fight, the same turn), and in a gallery replay waits
  until you leave the gallery. Next to **Save** the Studio says whether the game is linked and what it did with your
  last save ("In the game: the rig changed", "In the game: reloaded", "Waiting: leave the gallery and it reloads", "Not
  applied: ..." with the reason). `scmk.json` and `mod.json` with mistakes don't go until you fix them. Only the game
  Try it started listens: never a game started from its exe, nor a player's.
- Try it while the linked game runs only saves: the game gets it from the link, no second game starts.
- Fights, for code mods ([Fights](docs/code/API.md#fights-since-11)): your own enemy type made from one of the game's
  (its cards, sex events and sounds, your name, numbers and lines), joining a new expedition's fights by chance;
  skills that are real attacks (with a cut-in if you give one, costing more as her arousal grows as the game's attacks
  do); perks of your own on a tab of your own on the skill page, bought the game's way (a save keeps them only while
  their mod is there); her outfit stage; a status's stat changed while it lasts, with a number on its icon; five events (`hero_hit`,
  `hero_skill`, `enemy_hit`, `enemy_lewd_attack`, `enemies_made`). A save with a mod's enemies or statuses loads without that mod.
- `examples/CorruptedVoidsmen`: an enemy type of your own made from the bandit, joining the fights in the Landing Bay
  and Sump City after a story beat (with SC Armour, a mod of its own). The idea is V.'s.

**For players**
- A mod that needs another one that is installed at the right version but switched itself off now says so ("needs SC
  Motion, which is installed but switched itself off: see SC Motion's own notice"), instead of asking to install or
  update it.
- The game could stop at start with "zlib.error: Error -3 while decompressing data: incorrect header check" when the
  modder download (1.0.0 or 1.0.1) had been unzipped into the game: SC Mod Studio's tests carried a broken old-style
  archive (`.rpa`), and the game reads every one it finds at start, before any mod runs. The modder download has none
  now. If it happened to you: delete the `SCModKit-...-modder` folder from the game.

**For programmers**
- `scmk_71_live.rpy`: the link's files in `<game>\scmk_live\` (`link.json` from the Studio, the kit's heartbeat
  `state.json`, the Studio's notes `push-<n>.json`, the kit's answers `done-<n>.json`); nothing runs without a fresh
  `link.json`.
- `RigScene.reload()` reads a rig scene again into the same object (None, or why not, the scene then as it was);
  `RigScene.read_files()` lists every file it reads.
- A reload of the scripts (the link's, or Shift+R in developer mode) is safe: the game's own save patch (0.15 on
  Ren'Py 8.5.3) called itself after any reload, and the kit's hooks on Ren'Py's own functions stacked. The kit puts
  Ren'Py's rollback back first and takes the hooks of the boot before off. The kit's checks let Ren'Py's own jumps and
  restarts through.
- SC Mod Studio's test archives end in `.fixture` (`tools/SCModStudio/core/tests/fixtures`), and the kit's tests check
  that no file in the repo ends in `.rpa` or `.rpi`.
- SC Mod Studio 0.8.0: `studio_core::live` (snapshots, changes, the push, the watch), Try it links the game.
- The fight pieces: `scmk_56_battle.rpy` (the five events, set up only when a mod listens), `scmk_72_enemytype.rpy`
  (`MOD.enemy_type`, `MOD.game_text`), `scmk_59_skill.rpy` (`attack=`, the label `scmk_skill_attack`),
  `scmk_73_perks.rpy` (`MOD.perk`, `MOD.perk_set`: the tab sets the skill page's own `selected_perk_set`),
  `scmk_74_sprite.rpy` (`MOD.sprite_stage`), `scmk.status.set_stat`. The game's names they use are in
  `scmk_10_gamemap.rpy`. A save from a mod that is gone also loses its statuses on enemies waiting in an expedition's
  rooms, and its perks (a mod only switched off keeps hers). `MOD.skill(..., include_arousal=)`. A swap with `when`
  remembers only the reads its watch couldn't see coming, so a prefix swap's record stays small.
- Tests: 466 (kit), 6 (`examples/CorruptedVoidsmen`); SC Mod Studio's core, sidecar, window (90) and `--selftest` ("live link").

## 1.0.1 (2026-12-08, release)
Two fixes from the first players' reports.

**Downloads:** `SCModKit-1.0.1.zip` for players (the `SCModKit` folder for the game's `mods` folder) and
`SCModKit-1.0.1-modder.zip` for modders (this repo with SC Mod Studio 0.7.1 ready to run in `tools/SCModStudio/app`).

**Updating from 1.0.0:** unzip over it. Nothing needs deleting, and your settings and saves are kept. With Animation
quality on Auto, the first scene on a rig measures this PC once more.

**For players**
- Saving could fail with "Can't get local object '_scmk_rs_frame_class.<locals>.SCMKRigFrame'", and the crash help
  then named SC Mod Kit: while a scene on a rig (SC Motion's) was loaded, a picture of the game made from its file path
  came back drawn by the rig, and where the game kept such a picture in what a save writes, the save couldn't write it.
  It is now saved as the game's own picture, and drawn by the rig again after loading.
- Animation quality, Auto: on a screen faster than the game itself runs (144 Hz and up), every tier failed and Auto
  settled on Light even with a fast graphics card. Auto now measures Light first, the game's own pace on this PC, and
  keeps the best tier that holds 95% of it (never asking more than the screen's rate, nor less than 60 fps). The watch
  that lowers it for a session when the game stays slow uses the same pace. A pick made by 1.0.0 is measured once more.

**For programmers**
- A rig scene's wrapped picture saves as the game's picture with its scene's mod id, path, layer and name, and
  `_scmk_rs_restore` draws it by that scene again on load (the game's picture if the scene isn't loaded).
- `SCMKAutoQuality(target_hz, rate=None)` measures Light first; `.rate` and `.p95` are the pace to keep, and
  `persistent.scmk_g_quality_auto_rate` keeps each pick's pace. `scmk.motion.quality()`'s note says how Auto measures.
- Tests: 399.

## 1.0.0 (2026-12-07, release)
The first release: everything since the 0.9 test builds, reviewed once more as a whole.

**Downloads:** `SCModKit-1.0.0.zip` for players (the `SCModKit` folder for the game's `mods` folder) and
`SCModKit-1.0.0-modder.zip` for modders (this repo with SC Mod Studio 0.7.1 ready to run in `tools/SCModStudio/app`).

**Updating from a 0.9 test build:** unzip over it. Nothing was renamed or removed, so nothing needs deleting, and your
settings and saves are kept.

**For players** (0.9.23 to 0.9.27 had no download of their own):
- Every save remembers the mods it was made with, and the Load list warns before loading one whose mods changed (Load
  anyway or Cancel).
- Mod sets on the Game page: save which mods are on and their settings under a name, and switch between sets (the game
  restarts with them; SCModStore can read the same file).
- The small things a player met: notices in the kit's own words, a broken sets file said as such, test builds of a mod
  not counted as newer.

**For modders:**
- The converter moves more of an old mod onto the kit (settings the player chooses, keys, callbacks, folder paths,
  texts, a format 1 mod.json), and SC Mod Studio 0.7.1 walks through it change by change, with tutorial 11 and its
  video.
- The API reference, the tutorials and SC Mod Studio's page brought up to what ships.

**Fixed in the final review:**
- Switching to a mod set kept the settings a mod declares late (SC Motion's "New motion" and Force went back after
  every switch).
- A mod's mod.json id is read in the game, so saves and mod sets know a mod by its id even in another folder.
- The converter keeps a mod's own mod.json id, keeps the old folder name when a folder change is unticked, and says to
  take the old folder out; Try it says it replaces an earlier copy in the game.

**With it** (separate downloads): SC Motion 0.3.1, Gallery Motion 1.6.0, Battle Motion 0.4.1.

Tests: 394 (kit), 112 (Studio sidecar), 81 (Studio window), Rust (core, app, its self-test, the release build).

## 0.9.27 (2026-12-07, no download)
The fifth step toward 1.0: the small problems a player or a reader meets.

**For players**
- A save's mods: with the list of enabled mods unreadable, saves no longer warn that every mod is missing (and get no
  record); a test build of a mod (1.0.0-beta.2) no longer counts as newer than its release; Cancel on the warning
  leaves the bug report's "loaded save" as it was.
- Mod sets: an unreadable mod_sets.json says so under "Save the mods on now as a set..." (not "No sets saved yet."),
  and a set that couldn't be saved after the old file was kept aside says both.
- A mod with code and an scmk.json gets one notice for a mod it needs, not two; a mod without the kit that needs a
  newer kit gets the kit's own words (update SC Mod Kit), in six languages.

**For modders**
- The converter: `renpy.notify( "x" )` with spaces inside is converted too; the copy keeps a stricter SC Mod Kit range
  the mod already had, and its register() says what its mod.json says; an unticked setting is reported as skipped;
  "Next" names every kind of change to look for.
- SC Mod Studio 0.7.1: Convert's whole report is always the mod's on screen (cleared by a new folder, a failed
  Preview or a refusal; a refused Make the copy keeps the copy made before); "Left for you" says which items may need
  you; the released app keeps no folder of the computer it was built on; the package README covers Smart App Control.
- Docs: the API reference (anims_now's pace, shows, subrigs and subpose_now, a scene's spec changed between a save and
  its load), tutorial 8 (the preview's clock), tutorial 11, SC Mod Studio's page (WebView2 on Windows 10, New rig,
  Export), Moving your mod onto the kit (a kit key's action), Troubleshooting (mod sets).
- Every minor left for after 1.0, with why it stays: in the kit's 1.0 work notes.
- Tests: 388 (kit), 112 (Studio sidecar), 81 (Studio window), Rust (core, app, its self-test and the release build).

## 0.9.26 (2026-12-07, no download)
The fourth step toward 1.0: the guided Convert, tutorial 11 and its video.

**For modders**
- SC Mod Studio 0.7.0: Convert in three steps. Preview lists each change by kind in plain words, with a tick and its
  code before and after (the changed lines marked); "Left for you" lists what's left by hand, each with a How link to
  its page of the docs. Make the copy keeps the unticked changes as they were. Try it in the game puts the copy in the
  chosen game, switches it and SC Mod Kit on, and switches the old mod off there (never deleting it).
- The converter names a docs page for each thing left by hand (`manual_items`).
- Tutorial 11, "Move your mod onto the kit": Catch Breath, a mod written the old way for it, converted change by change
  and tried in the game, with the copy to compare; its video is in the release posts.
- Docs: SC Mod Studio's Convert, Moving your mod onto the kit, the tutorials list, Start here.
- Tests: 376 (kit), 111 (Studio sidecar), 78 (Studio window), Rust (core, app and its self-test).

## 0.9.25 (2026-12-07, no download)
The third step toward 1.0: the converter does more.

**For modders**
- `tools/scmk_convert.py` now converts, where it's safe, what it only reported before:
  - persistent values the player sets (a plain default, only your screens change it) become rows on your options page
    with the same key, so the player's value and your code stay as they are; values your code writes are reported as
    data;
  - a key made of a `config.keymap` entry and a `renpy.Keymap` in the underlay becomes a kit key (`MOD.key`);
  - `start_interact_callbacks`, `after_load_callbacks` and `label_callbacks` (when `abnormal` is unused) become
    `MOD.every_interaction`, `MOD.on("game_load")`, `MOD.on("label")`;
  - your mod's folder name in code works under any folder name (`<prefix>_folder`);
  - plain texts (`renpy.notify`, `text` and `textbutton` in your screens) go through the kit's texts, with
    `translation/en/mod_<id>.json` in the copy.
- Without the kit, the copy still runs its own keys, callbacks, values and texts.
- The copy gets a format 1 `mod.json` (id, version, game, needs with SC Mod Kit) when its `mod.json` has an author, and
  its folder is named after the id unless a line it can't rewrite names the old folder.
- It leaves alone what it can't convert safely, and reports it: blocks that run before its own file, lines with more
  than one statement, loops, keys and callbacks used elsewhere, paths with a prefix (`f"..."`), and mods already on the
  kit; a mod's own `translation/en/mod_<id>.json` is kept and added to.
- Every change has an id in the report; tools can leave chosen ones out (`convert(..., skip=...)`), which SC Mod
  Studio's Convert will use.
- The command line's summary counts every kind of change.
- Tried on the mods in `others\` (read only): see Moving your mod onto the kit for what still needs a hand.
- Docs: Moving your mod onto the kit, Troubleshooting.
- Tests: 374.

## 0.9.24 (2026-12-06, no download)
The second step toward 1.0: mod sets.

**For players**
- Mod sets, on the Game page under Saving: save which mods are on and the settings of every mod on the kit under a
  name, switch to another set (it asks first, then the game restarts with those mods and settings, like the game's
  Modifications menu), delete one. A mod of the set that isn't installed stays off and is named before the switch.
  The kit itself stays on, and so does SCModStore if it's on. "on now" marks the set whose mods and settings you have.
- The sets are kept in `mods/mod_sets.json`. A file that can't be read is never overwritten: the next save keeps it
  aside and says so.
- If the switch can't happen (the game can't write its list, or SCModStore refuses), the settings go back and you're
  told.
- In six languages, like the rest of the kit.

**For modders**
- The file's format, for tools and mod managers: [Mod sets](docs/code/MOD_SETS.md) (schema 1, the mods in load order,
  the settings by mod id, fields a tool adds are kept). It goes to SCModStore as a Shared format issue.
- A set writes only keys your settings page declares (a plain name, not `scmk_`), with values its row can take; keys
  no enabled mod declares go back at the next start.
- Docs: the players' page, Troubleshooting and the READMEs (six languages).
- Tests: 355.

## 0.9.23 (2026-12-06, no download)
The first step toward 1.0: a save's mods.

**For players**
- Every save records the mods that were on and their versions (your saves and the kit's autosaves, quick saves and
  crash saves).
- A save made with other mods is marked "Mods changed" before its date in the Save and Load lists: a mod it was made
  with isn't installed now, is switched off, or is older now. Loading it (from the list, with F6 or in a playthrough)
  tells you which, with Load anyway and Cancel. It warns, never blocks, and nothing in the save changes. A mod added
  since, or a newer version, doesn't count. Saves from before have no record and load as before.
- In six languages, like the rest of the kit.

**For modders**
- The record's format, for tools and mod managers: [A save's mods](docs/code/SAVE_RECORD.md) (`"scmk_mods"` in the
  save's json, format 1, each mod by its `mod.json` id or its folder). Keep your mod's id the same between versions:
  it's how a save knows your mod after a folder rename.
- Docs: the players' page, Troubleshooting and the READMEs (six languages).
- Tests: 332.

## 0.9.22 (2026-12-06, test build)
The end of 0.9: everything since 0.8.5 reviewed again, and the downloads.

**Downloads**
- `SCModKit-0.9.22-wip.zip`, for players: the SCModKit folder, unzipped into the game's `mods` folder.
- `SCModKit-0.9.22-wip-modder.zip`, for modders: the docs, tutorials 1 to 10, templates, examples, tools and SC Mod
  Studio 0.6.4 ready to run (`tools\SCModStudio\app\sc-mod-studio.exe`). Unzip it into a new folder: an older modder
  folder still holds the desktop Mod Maker, which 0.9.13 replaced.
- What 0.9 brings, step by step: the entries 0.9.0 to 0.9.21 below (rigs everywhere with five quality tiers and Auto,
  new scenes made of the game's pictures, SC Mod Studio, mod.json with SCModStore, tutorials 7 to 10).

**For players**
- The players' page and the READMEs (six languages) explain Animation quality: the five tiers, Auto and Measure again.
- A new scene's title and hint given only in other languages show in English too (the first language given), not a
  missing-text placeholder.

**For modders**
- A rig scene loaded without a clock and without `"anim"` plays the skeleton's first animation that has a length (SC
  Mod Studio puts a zero-length `still` first); with a clock, the first animation as before.
- SC Mod Studio 0.6.4: its helper gets a minute to start (on a first run it unpacks and is scanned; a shorter wait
  killed it and left its unpacked copy in %TEMP%); Make the zip into the mod's own folder no longer puts the zip (or an
  older one) inside the new zip; the package's licence texts carry each package's own copyright line, its exe no
  build paths, and its README says where it writes.
- The modder download checks that SC Mod Studio's helper carries the kit being zipped.
- Docs: tutorials 8 to 10 and the rig files reference put right in small places.
- Tests: 319.

## 0.9.21 (2026-12-06, no download)
Two tutorials that put rigs in scenes, and a reference for every key of a rig's files.

**For modders**
- Fixed: a mod whose `scmk.json` has `"scenes"` was switched off in the game ("a scene is a dict"): the scene check
  compared the file's plain JSON with the game's own kinds of dict and list. Scenes without code work from this
  version: ask for `"kit": ">=0.9.21"` (and `"SCModKit": ">=0.9.21"` in mod.json). Scenes in code were never touched.
- SC Mod Studio 0.6.3: a mod with scenes in scmk.json asks for SC Mod Kit 0.9.21 when it's saved (in mod.json and
  scmk.json), as skills ask for 0.7.2.
- Tests: 314.

**Docs**
- Tutorial 9, "A new scene by reference": a whole new sex event in `scmk.json`, no code, checked in SC Mod Studio, then
  given motion with the example's rig; the finished mod in `docs/tutorials/files/09/MyNewScene`.
- Tutorial 10, "Rigging a game scene for SC Motion": the fight's down picture breathes, rigged in SC Mod Studio on the
  game's picture by its path and handed to SC Motion (`scm_rig_add`, SC Motion 0.2.12) with its own switch; the
  finished mod in `docs/tutorials/files/10/MyDownRig`.
- `docs/code/RIG_FORMAT.md`: every key of `skeleton.json`, `skin.json` (springs too), `scene.json` and the Studio's own
  files, in tables.
- API.md "Motion" and "New scenes" name every call (the clock's `phase`, `stroke` and `depth`, `pose_mix`, `rigid`,
  a rig scene's `anims_now` and `shows`, `scmk_scene_check`); the glossary has Rig scene, scene.json and New scene;
  tutorial 8, the Studio's guide and Numbers and rules link the new tutorials.
- Videos for tutorials 9 and 10 (in the release post).

## 0.9.20 (2026-12-05, no download)
One mod.json for SC Mod Kit and SCModStore (issue #1, agreed with 0pt1mist): what a mod needs is written once, in
the file both read.

**For players**
- A notice when a mod needs another mod (or a game version) you don't have, read from its mod.json, for mods not
  built on the kit too; and one when a mod sits in a folder that isn't its id.

**For modders**
- `mod.json` format 1 (API.md, "Register"): `schema_version`, `id`, `name`, `version`, `author`, `game`, and
  `needs` with every mod yours needs by its id, `"SCModKit"` included. Its `needs` and `game` win over
  `scmk.register`'s `kit=`, `needs=` and `game=` and over `scmk.json`'s `"kit"`, `"needs"` and `"game"`, which stay
  as the fallback for older mods; a difference, or a requirement only there, is written to the mod's log.
- `kit=` (or `"kit"`) stays only so kits before 0.9.20, which can't read mod.json, switch a mod off too: keep it
  equal to mod.json's `"SCModKit"`.
- A broken mod.json is logged and the code's requirements are used; it never switches a mod off by itself.
- `scmk.mod_info(name)` (another mod's mod.json), `scmk.mod_json_check(text)`; `has_mod` and `mod_version` match a
  mod.json `id` too.
- The templates, the in-game Mod Maker's templates and the examples have format 1 files, with `game` and the needs
  moved there from their code and scmk.json (the examples keep their versions: nothing they do changes; PictureSwap,
  which works without the kit, needs only its game). A new mod from `scmk_new.py` gets its own id.
- SC Mod Studio 0.6.2: opening a mod moves scmk.json's `"game"` and `"needs"` (and its kit range) into mod.json,
  saving writes format 1 with `"kit"` kept equal in scmk.json, the Game field edits mod.json's, and Check names
  mod.json's mistakes too.
- Tests: 307.

**Docs**
- Tutorial 8, "Your first rig": a figure of the kit's own that waves, made in SC Mod Studio's Rigs section, with its
  finished rig in `docs/tutorials/files/08/rig`, and a video.
- SC Mod Studio's guide (`docs/nocode/MOD_STUDIO.md`): pictures of the window, what Save writes in mod.json, and a Rigs
  part with every button and tool; the in-game Mod Maker keeps its part.
- Tutorials 4 and 7 retaken in SC Mod Studio (tutorial 7's video too).
- The glossary has Rig, Bone and Weights; START_HERE and the tutorials' list have tutorial 8; the reference lists a part
  several files share (Motion) once.

## 0.9.19 (2026-12-05, no download)
Whole new sex events from a mod, made of the game's pictures by reference: nothing of the game's is copied.

**For modders**
- `MOD.scene(key, spec)` and `"scenes"` in `scmk.json` (API.md, "New scenes"): a key starting with the mod id;
  the title, the desire and its limit, the enemy types that can pick it; the layers and their pictures; the men's
  places, each with steps (the game's status and act, the pictures they change) and where he can finish; her
  orgasm's pictures; a picture over her for each place she's cummed at; the end; a gallery entry; a rig scene.
- It runs on the game's own fight: her skills, the men's turns (more men than places watch and stroke themselves, as
  in the game's events), their finish, her orgasm, the end back in the fight; the gallery entry unlocks when the
  scene is first seen, and replays it.
- A wrong shape names the field in the mod's log; a name the game doesn't have (a status, an enemy type, a picture)
  switches that scene off when the game starts, with a plain warning, and the rest of the mod stays on.
- Saves made inside a mod's scene load. Without that mod (or with it off), the player gets a notice and is back in
  the fight.
- `scmk_scene_check(key, spec, mod_id)`: a scene's mistakes; SC Mod Studio 0.6.1's scmk.json check uses it.
- Tests: 286.

## 0.9.18 (2026-12-04, no download)
What Exploration: Comfort Yourself, Night Faithful, After the Rite: Event 1 and the cult hideout's explore pictures
needed (SC Motion 0.2.11): loops slower than the clock, frames that loop, a picture inside a Transform.

**For modders**
- Rig scenes (API.md, "Rig scenes"):
  - `"strokes": n` (a whole number) on an `"anims"` entry, a `"rigs"` entry or a `"frames"` draw: it takes n clock
    strokes for one of its own, seamless (a robe drawn closed and open again, a slow handjob, a breath). An `"anims"`
    entry takes `"strokes"` or `"pace"`, not both;
  - `{"frames": set, "loop": true}`: first to last and round again (a leak, a drip), not there and back;
  - a picture the game gives by path to a `Transform` (`Transform(path, fit="contain")`, which Ren'Py turns into a
    picture with `renpy.easy.displayable_or_none`) is caught like one its screen adds.
- `{"shows": ...}` is sharper: a picture counts as on screen when it is drawn, not when Ren'Py predicts it; one drawn
  in the frame just before still counts, however long that frame was; while two `"shows"` pictures of an `"anims"`
  list are on screen (a dissolve), the one that came on last picks the animation; a layer the rig doesn't draw yet
  looks again soon while the rig may draw there, so it starts as soon as its phase does.
- Tests: 272.

## 0.9.17 (2026-12-04, no download)
What Investigation: Failure, Investigation: Paired Interrogation and Chapel: Cleansing needed (SC Motion 0.2.10): a
condition on the game's picture on screen.

**For modders**
- Rig scenes (API.md, "Rig scenes"): `{"shows": "body_2.png"}` or `{"shows": [names]}`, wherever a `"when"` goes,
  holds while one of those pictures of the game is on screen (a layer of the scene drew it within the last quarter
  second, `SCMK_RIG_SHOWS_FOR`). For a cinematic the game builds from picture paths, with no value saying which pose
  it shows, and for a picture that can sit in any of several slots. Each name must be one a layer catches; one no
  layer catches is refused when the scene loads. `RigScene.shows(name)` asks the same.
- Fixed: a set of frames on a scene whose animation has no length (a still body) stayed at rest; it now follows the
  clock's stroke.
- Refused when a scene loads, with the reason in the log (they were ignored, silently): a `"matrix"` on a set of
  frames, and two `"anims"` entries for one animation with different `"deep"`. The docs now say a picture's
  `"matrix"` applies after its `"at"`, in the rig picture's pixels.
- The three scenes were rigged in SC Mod Studio (made in its window); only `scene.json` by hand.
- Tests: 263 (a picture on screen, frames on a still body, two refused descriptors).

## 0.9.16 (2026-12-04, no download)
What Battle: The Mutant's Victory needed (SC Motion 0.2.9): he holds her still while she slides along his shaft.

**For modders**
- Rig scenes (API.md, "Rig scenes"):
  - a picture takes `"matrix": [a, b, c, d, tx, ty]`: laid out by that fixed affine, its point (x, y) going to
    (a x + b y + tx, c x + d y + ty). A man's whole shaft is mapped onto the part of it the game draws outside her
    (its own length and width), so she can slide along a still shaft;
  - an `"anims"` entry takes `"deep"`: the share of the stroke where it is deepest, where a frozen hold stays. For an
    animation whose furthest move isn't its deepest moment (a body lifted most at rest, the game's picture all the way
    in);
  - `"amount_max"` caps the force the scene is drawn with, for a scene whose pictures hold only the motion as made.
- `RigScene.anims_now()` is in the reference now. A mixed animation whose check fails is left out alone: the mixes
  after it still play (was: all of them left out).
- A scene's own small rig works out its deepest moment once, not every frame it is held.
- Battle: The Mutant's Victory was rigged in SC Mod Studio (the rig and eight masks, made in its window); only
  `scene.json` by hand. Found for its next steps: a bone can't be marked "detail" in the window (the skin file keeps
  the key).
- Tests: 261 (a picture's matrix, an animation's deepest moment, the force cap, a failing mix).

## 0.9.15 (2026-12-04, no download)
What Battle: Breast Sucking needed (SC Motion 0.2.8): several animations at once, and small rigs inside a scene.

**For modders**
- Rig scenes (API.md, "Rig scenes"):
  - an `"anims"` entry with `"mix": true` is added on top of the animation picked while its own condition holds:
    several parts of a scene moving at once, each its own animation, their moves added up where they share a bone. A
    held pose holds each part at its own deepest moment, or at rest. `Rig.pose_mix(parts, ...)`, and
    `SCMKRigScene.anims_now()`;
  - `"rigs"`: small rigs of the scene's own (their own bones, skin and animation, files in its folder), and a draw
    `{"rig": name, "picture": ..., "ride": bone, "offset": strokes}` that bends a picture with one of them, posed at
    the scene's clock and riding a bone of the main rig: a tongue that licks on a skin of its own. Each is made on a
    picture the size of the scene's; one of another size is refused when the scene loads. `"needs"` checks
    them by name;
  - a picture smaller than the rig's takes `"at": [x, y]`.
- Battle: Breast Sucking was rigged in SC Mod Studio: the main rig and each tongue's own rig, made in its window like
  any rig; only `scene.json` by hand. The Studio's canvas can't zoom in, so a small rig (a tongue) is tiny on it: for
  its next steps.
- The comment in `scmk_70_datamods.rpy` names SC Mod Studio.
- Tests: 257 (mixed animations, rigs inside a scene, a picture's "at").

## 0.9.14 (2026-12-03, no download)
Battle: Titjob on a skeleton (SC Motion 0.2.7), the first scene rigged in SC Mod Studio. The kit needed nothing new
for it.

**For players**
- The skills help in the game's Mod Maker (all six languages) points to SC Mod Studio, which replaced the desktop Mod
  Maker in 0.9.13.

**For modders**
- Battle: Titjob's rig was made in SC Mod Studio 0.6.0, through its window:
  - the bones, reach circles and pinned edge on the game's own picture;
  - two animations made with generators;
  - the mouth's two masks as polygons along her lips' outline.
  Only `scene.json` was written by hand (the Studio has no form for it yet). What it uses was already there: a cut of
  a picture bent by the skin, baked frames by the stroke's depth, masks, and a cum layer shown by a store value
  (`hero.cum.hand`).
- Found on the way, for SC Mod Studio's next steps:
  - its Mask tool draws over the rig's own picture only, so a mask for another picture (a mouth drawn on its own
    layer) has to be placed by its coordinates;
  - on a large picture, a polygon point clicked close to another picks that one up, and the canvas can't zoom in.
- Tests: 252 (the skills help names SC Mod Studio in every language).

## 0.9.13 (2026-12-03, test build)
SC Mod Studio 0.6.0: the Rigs section's masks, import and export, and rigs with a rotation. Its preview matches the
kit's own drawing of the same rig, checked against a screenshot of the game.

**For modders**
- SC Mod Studio, Rigs, Mask: masks of one colour (the shapes a rig scene's layers cut with), drawn as a polygon on the
  canvas or taken from a picture's alpha (a threshold, a box, a feather, a colour). Only the shape is kept: the Studio
  writes every pixel in the one colour you choose, so no picture's colours reach the file. How each was made is kept
  in `masks.json` beside the rig (the kit ignores it).
- Import a rig... (a rig folder, copied as it is) and Import Spine... (a Spine skeleton, with a skin made for one of
  the game's pictures and notes on what the kit leaves out). Export... writes only the kit's files into an empty
  folder, byte for byte: SC Motion's bandit imported and exported comes back the same.
- Rigs whose bones have a rotation can be edited: bones are placed as the kit places them. Only a scale, a shear or
  another transform still keeps a rig to looking. Removing a bone with a rotation, or moving a bone under another
  parent, is refused while that would turn how the bones under it move.

**For programmers**
- `core/src/masks.rs`: a PNG writer that takes one colour and an alpha, and nothing else; `rig::mask_write` (refused
  in a game folder, outside a rig folder, at another size), the command `rig_mask_write`.
- `sidecar/scmk_rig_project.py`: bones through their parents' world matrices (kitmath's); `import_rig`, `export_rig`,
  the sidecar's `rig.import` and `rig.export`, the core's `rig::import` and `rig::export` (never into or out of a game
  folder); the model's `masks` and `masks.json`.
- The window: `masks.ts` (a polygon's alpha supersampled, a picture's alpha above a threshold, a feather), the Mask tool
  and `MaskPanel.svelte`, Import and Export in the Rigs section's head.
- Tests: kit 249; Studio: sidecar 86 (import and export 6, masks 3, rotations 5), core 55 (masks 4), app 2, interface
  71 (masks 7); in the built app, bandit imported and exported byte for byte and masks made in the Mask tool; against
  the kit, the preview of bandit at its deepest moment is within 0.5 of 255 on average of the game's own screenshot.

### 0.9.13, part 2: SC Mod Studio replaces the Mod Maker
**For modders**
- The modder download carries SC Mod Studio ready to run, in `tools/SCModStudio/app/`: double-click
  `sc-mod-studio.exe` (keep `scmk-sidecar.exe`, its helper, next to it). It needs no Python: Windows 11 has the
  WebView2 that draws its window. `LICENSES/` lists everything it bundles, with each licence.
- The desktop Mod Maker is gone: SC Mod Studio does all it did, and the mods it makes are the same, file for file.
  The docs name SC Mod Studio; [SC Mod Studio and the in-game Mod Maker](docs/nocode/MOD_STUDIO.md) is the app's page
  (it was MOD_MAKER.md), and tutorials 4 and 7 follow the Studio's buttons (their pictures and video still show the Mod
  Maker, until the docs are redone in 0.9.21). A mod's `README.txt` is written in Notepad (the Studio has no README
  button).
- Your mods live in a folder of yours: the Studio never writes in the game's folder (only **Try it in the game** copies
  a mod in). A mod made in the game's `mods` folder before: copy its folder out and open the copy.

**For programmers**
- `tools/SCModStudio/package.ps1` builds `tools/SCModStudio/dist/SCModStudio/` (not in git): the release app, the
  sidecar, `LICENSES/` (`licenses.py`: the Rust crates, npm packages and Python packages it bundles, from this PC's
  own copies, the Python ones read from the sidecar build's record; a package without a licence file gets its
  licence's text from another bundled package, said so; the vendors' libraries, cuDNN and Intel OpenMP in
  ctranslate2, the WebView2 loader, OpenSSL and the C runtime, are named with their licence and where its text is),
  `README.txt` and `VERSION.txt`.
- The sidecar is stopped by closing its input (it ends and cleans up after itself, killed after 3 s); a hung or broken
  one is still killed at once. A kill left its unpacked files (about 115 MB) in the temp folder each time (the
  self-test did it on every run).
- `tools/SCModMaker/` removed. The tests already used the forms and the core from `tools/SCModStudio/sidecar`.
- Tests: kit 251 (the docs name the Studio, and no doc puts a Studio mod in the game's folder); Studio: sidecar 92
  (the package 6: its licences, against what the build bundled too, its files, no picture, its selftest from a folder
  with a space and a non-ASCII letter and no Python on the PATH, and nothing left in the temp folder); the
  modder download unzipped, its Studio makes the Mod Maker's files byte for byte.

## 0.9.12 (2026-12-03, no download)
SC Mod Studio 0.5.0: the Rigs section makes a rig's motion.

**For modders**
- SC Mod Studio, Rigs, Motion: each animation's moves, made while the rig plays them. With generators, each bone's x,
  y and turn is a sum of moves (a push, a wobble: a spring's swing round the push it follows, or points by hand),
  baked into the skeleton's keys by the same code SC Motion's rig scripts use; or keys by hand in a table. Each
  animation has its stroke length (and, with generators, its keys a stroke); new animations; each channel's curve over
  the stroke. Saving changes only what changed: a rig opened and saved keeps every file byte for byte.
- `motion.json` beside a rig: its generators (the recipe), written only when an animation uses them; the kit ignores
  it.
- Saving in the Motion or Preview view stays there, with the bone you chose.
- A wobble whose spring can't settle at its stroke (too stiff or too damped) is refused with its bone and channel; a
  `motion.json` the Studio can't read is left as it is.

**For programmers**
- `sidecar/scmk_rig_motion.py`: generator terms (push, wobble, points) as data, baked by `scrig_core.gen`; keys in
  the picture's terms and back, each unchanged number kept as the file wrote it. The model's `motion`, carried by
  `rig.open`, `rig.save`, `rig.check` and `rig.preview`; the sidecar's build bundles `scrig_core.gen`.
- The window: `motion.ts` (the edits), `MotionPanel.svelte`, `KeysTable.svelte`, `Curves.svelte`, the Motion view.
- `--selftest` adds `motion`.
- Tests: kit 249; Studio: sidecar 72 (rig project 31, motion 6), core 49, app 2 (`--selftest`, 11 lines), interface
  63 (motion 12); SC Motion's bandit motion written as the Studio's terms bakes its shipped keys byte for byte; in the
  built app, motion made and edited in the Motion view plays where the kit puts it and saves only what changed.

## 0.9.11 (2026-12-03, no download)
SC Mod Studio 0.4.0: the Rigs section's live preview, with the kit's own shader.

**For modders**
- SC Mod Studio, Rigs, Preview: the rig you are editing, saved or not, plays on its picture as the kit would play it
  after a save, through the kit's own skin shader and pose maths; nothing is written. Choose the animation, the
  quality tier (High at first; Light to Extreme draw as the game does), the clock (seconds a stroke), speed (50 to
  200 %), force (0 to 150 %) and whether the bones are drawn; Play/Pause and a scrub bar, with the deepest moment
  (the hold's pose) marked: a click on it goes there. A rig the kit refuses shows the kit's words instead; a still
  animation (a new rig's) says so; without a picture a plain grid bends.

**For programmers**
- `tools/SCRig`: `kitmath` also carries the kit's skin shader text (`_scmk_rig_skin_shader`), copied by
  `gen_kitmath.py`.
- The sidecar's `rig.preview`: the files saving would write, read by the kit's own rig (`kitmath`): its refusal, or
  the dicts, the animation, the deepest moment, each tier's knobs and drawn bones, and the shader for each bone count.
  The Rust core's `rig::preview`, the command `rig_preview`.
- The window: `kitrig.ts` (the kit's `SCMKRig` pose maths, springs and skin weights, ported line for line), held to
  `fixtures/kitrig.json`, which the kit's own maths wrote (`sidecar/kitrig_fixture.py`; a test fails when it is out
  of date); `clock.ts` (the kit's clock, with pause, seek and a stroke length changed in place); `skingl.ts` (the
  kit's GLSL in the frame Ren'Py runs it in, its grid mesh and uniforms); `RigPreview.svelte`.
- `--selftest` adds `preview`.
- Tests: kit 249; Studio: sidecar 51 (rig project 17, preview 4), core 48, app 2 (`--selftest`, 10 lines),
  interface 51 (kit rig 9, drawing 7); in the built app, bandit's posed bones are where the kit puts them and a test
  picture's dots are drawn where the kit's skin puts them.

## 0.9.10 (2026-12-03, no download)
SC Mod Studio 0.3.0: the Rigs section's first part, a rig's bones on its picture.

**For modders**
- SC Mod Studio, Rigs: open a rig's folder (`skeleton.json`, `skin.json`) and see it on its picture, read from the
  game by reference (never copied), or make a new rig on one of the game's pictures. Bones are added, moved and
  re-parented; reach circles (centre, radius, strength), the floor and the pinned edges are drawn and set; Check runs
  the kit's own checks. Saving changes only what you changed: SC Motion's six rigs opened and saved keep every file
  byte for byte. A rig folder inside a game folder is refused. A bone added since the last save can be renamed;
  a click selects without moving; leaving the section keeps the rig's edits.
- `studio.json` in a rig folder: the path of the rig's picture, nothing else; the kit ignores it.

**For programmers**
- `sidecar/scmk_rig_project.py`: a rig's files as an editing model (pivots in the picture's pixels, reach circles,
  floor, pins; what keeps each bone from going) and back, with `scrig_core.rigfile`; the sidecar's `rig.open`,
  `rig.new`, `rig.save`, `rig.check`; its build bundles `scrig_core`.
- The Rust core: `rig` (open, new, save, check, the rig's picture), `pictures::file_under`.
- `--selftest` adds `rig`.
- Tests: kit 249; Studio: sidecar 45 (forms 6, rig project 13), core 47, app 2 (`--selftest`, 9 lines), interface
  33; SC Motion's six rigs round trip through the app byte for byte.

## 0.9.9 (2026-12-03, no download)
SC Mod Studio 0.2.0 does everything the Mod Maker does, and the files it makes are the Mod Maker's, byte for byte.

**For modders**
- SC Mod Studio (`tools/SCModStudio`): Settings, Rules, Statuses, Skills, Numbers and Texts with the Mod Maker's
  lists and forms; Pictures with a preview (the game's picture read from the chosen game, never copied, beside
  yours, or with your edit laid on it: close to the game's result, not exact); the scmk.json view with Use this
  text; Try it in the game; Make the zip; Translate; Convert; the page title. It saves a mod with mistakes too, as
  the Mod Maker does (the game keeps it off until they are fixed); Try it and Make the zip wait until there are none.
- The Mod Maker and the Studio share one set of forms, so a mod made in either is the same mod.
- Translate: a model download that stops leaves nothing half there, and the next try starts that language again
  (the Mod Maker too).

**For programmers**
- `sidecar/scmk_maker_forms.py`: the Mod Maker's forms without a window (`spec`, `parse`, `apply`, `rows`, `remove`,
  `move`, `use_text`, `touch`), pinned by 60 cases recorded from the Mod Maker's window (`tests/golden_forms.json`);
  `SCModMaker.pyw` calls it.
- The sidecar: `mod.rows`, `form.spec`, `form.apply`, `list.remove`, `list.move`, `json.text`, `json.use`,
  `picture.take`, `mod.install`, `mod.zip`, `convert.run`, `translate.status`, `translate.download`,
  `translate.run`; long jobs send progress lines before their answer; `mod.save` saves with mistakes. Its build
  bundles the translation libraries and the translate and convert tools.
- The Rust core: the game's pictures listed and read in memory (`pictures`), long calls that wait from their last
  progress line, Try it in the game; JSON objects keep their keys' order through the core (scmk.json's parts stay
  where the Mod Maker puts them); while a long job runs, steps that change the mod are refused (they would bring
  back the mod as it was before it); a translation stopped midway opens the mod again, keeping the languages
  already written.
- `--selftest` adds the Mod Maker's own lines: `translate` and `convert`.
- Tests: kit 249; Studio: sidecar 29 (forms 6), core 44, app 2 (`--selftest`, 8 lines), interface 24; the Mod Maker
  and the Studio make the three templates' mods and tutorial 7's mod with the same files.

## 0.9.8 (2026-12-03, no download)
SC Mod Studio 0.1.0, a preview: the app that will replace the Mod Maker, its frame and its layers.

**For modders**
- `tools/SCModStudio` (Tauri 2): a window with the sections the Mod Maker has and Rigs, light and dark; the Mod
  section works (make a mod from a template, open one, edit its name, version, author and game, check it with or
  without saving, save it, recent mods); game folders it never writes into (also one not added yet, and through a
  link or a junction); it asks before throwing unsaved changes away (New, Open, closing the window). The other
  sections say which step brings them. Build and run: its README. The Mod Maker is unchanged and stays until the
  Studio does all it does.

**For programmers**
- The Mod Maker's core (`scmk_maker_core.py`) moved to `tools/SCModStudio/sidecar/` with its logic unchanged (only
  the line that finds the repo); the Mod Maker, its build and the tests use it from there.
- `sidecar/scmk_sidecar.py`: the core behind JSON over stdio (`ping`, `templates`, `mod.new`, `mod.open`,
  `mod.check`, `mod.save`); `build_sidecar.ps1` makes `scmk-sidecar.exe`.
- `core/` (Rust, `studio_core`): the game's `.rpa` archives read in memory with a pickle reader for plain data only
  (the same files and bytes as `tools/scmk_pack.py` on the game's own archives; a hostile archive is an error,
  with limits on its index's size, depth and lengths), game profiles, the sidecar process (restarted after a crash
  or a 10 s hang; its stderr read in any code page), the mod being worked on.
- `src-tauri/` (the app, its commands off the window's thread, `--selftest`) and `ui/` (Svelte 5, TypeScript, Vite).
- Tests: kit 249; Studio: sidecar 12, core 30, app 2 (`--selftest`), interface 12.

## 0.9.7 (2026-12-03, no download)
What rig scenes needed for Battle: Blowjob and Battle: Footjob, and saves that never fail on a rig.

**For players**
- Saving during a scene on a rig could fail with an error ("Mesh2 ... cannot be converted ... for pickling"): the
  rig's layers ended up in Ren'Py's rollback log, which every save writes. They take no part in rollback now, and
  their graphics-card data stays out of any save.

**For programmers**
- Rig scenes (API.md, "Rig scenes"):
  - `"offset"` on a `"frames"` draw: the frame for that many strokes on while the stroke runs (0 to below 1; two
    hands half a stroke apart); a held pose holds every draw at the held moment;
  - `"pace"` on an `"anims"` entry: that animation runs a whole number of strokes per clock stroke (a scene's fast
    part); `SCMKRigScene.depth_now(offset=0.0)`.
- `SCMKRigScene` and `SCMKRigLayer` inherit Ren'Py's `NoRollback`; `SCMKRigLayer.nosave` keeps its mesh and texture
  out of a save, and makes them again when it's next drawn.
- Tests: 249.

## 0.9.6 (2026-12-03, no download)
What rig scenes needed for Battle: Anal Sex, Battle: Defeat 1 and Battle: Defeat 2.

**For programmers**
- Rig scenes (API.md, "Rig scenes"):
  - a condition can be `"in": [...]` (one of several values: a picture and its cum version) as well as `"is"`;
  - a layer may have its own `"when"`: the rig draws that picture only while it holds too (a shaft for one hole);
  - `"anims"` picks the animation each frame, the first whose condition holds (the hole in use);
  - `"when"` on any draw, with `"else"`, beside `"tier"` (which body: the one with the holes in use cut out);
  - a set of frames as a picture and a `"frames"` draw: the frame for how deep the stroke is now, riding a bone if
    given (a hole's baked frames, as the scene had them, while the body bends round them), all of them predicted
    when the set is first drawn;
  - `SCMKRigScene.anim_now()`, `depth_now()`, and `ready()`: the rig may draw here whatever the scene's phase (the
    mod's gate and the renderer; `on()` adds the phase).
- `plain()` unwraps one of the game's `Animation`s (pictures in a loop, no transitions) to the picture it shows now,
  so it can be bent or ride a bone.
- A riding picture that changes now shows the new picture: the kept Transform is made unique, so Ren'Py's
  DynamicDisplayable shows it and not a copy it made once.
- Tests: 245.

## 0.9.5 (2026-12-02, no download)
The rig core library: what SC Mod Studio's rig editor will stand on, usable from scripts now.

**For programmers**
- `tools/SCRig`, package `scrig_core`:
  - `kitmath`: the kit's own rig maths (`SCMKRig`, the quality tiers) in plain Python, generated from
    `scmk_67_rig.rpy` and `scmk_66_motion.rpy` by `gen_kitmath.py` (a test fails when it's out of date; the same
    numbers as the game's, checked at Light, High and Extreme);
  - `gen`: motion generators (ease, push with a lag, a damped spring, keys by hand, sums and scales) baked into a
    skeleton's keys, the last key the first one again (a loop);
  - `rigfile`: a skeleton from pivots, a skin from centres, readers that say what's wrong, and one writer (the same
    bytes every time);
  - `masks`: shapes from a picture's alpha only (an edge, the area above it, fades, an outline), written in one
    colour by the only image writer in it. Needs numpy, Pillow and OpenCV; the rest is plain Python.
- `kitmath.frame_clock(rig, fps)`: Extreme's springs move one frame per pose in a script or a preview;
  `rigfile.check(skeleton, skin)`: the kit's own checks; `rigfile.write_json` never leaves a half-written file and
  refuses NaN; `gen.bake` refuses a move that doesn't loop unless `loop=False`.
- SC Motion's bandit rig script runs on it and writes the same five files as before.
- Tests: `python -I tools/SCRig/tests/test_scrig.py` (23; with plain Python the five that need numpy or the game
  are skipped). Kit tests: 236.

## 0.9.4 (2026-12-02, no download)
Scenes on a rig as data.

**For players**
- At Extreme, a looping animation's smooth curve runs on where each stroke starts again (it had a small kink
  there), and the live springs start again cleanly when a scene restarts or jumps.

**For programmers**
- `scmk.motion.rig_scene(path, mod, active, clock, amount)`: a scene on a rig from a `scene.json` descriptor:
  which of the game's pictures the rig draws (registered images by name, files the screens add by path), and how,
  as `skin`, `ride`, `mask`, `cut` or a `group` of them, with quality-tier choices (`"tier"`, `"else"`), the scene's
  phase (`when`, or `when_fn`), its hold and what it needs. Everything is checked when it loads: a wrong descriptor
  gives None and one log line, and the game's pictures show as they are. The kit wraps the pictures, works out one
  pose a frame for all of them and keeps every layer; a held pose redraws 10 times a second. API.md, "Rig scenes".
- The rig registers `scmk.rig.slide` (a picture moved, less and less toward an edge) with its other shaders.
- Smooth keys wrap round a loop's seam (a key list whose last key is its first); the springs' clock is
  `time.perf_counter`.
- Tests: 236.

## 0.9.3 (2026-12-02, no download)
The fixes from phase A's review.

**For players**
- **Auto** lowers the animation quality at most once a session when the game stays slow (it went on lowering it
  every 5 seconds), and a new frame rate cap (Game page) is measured afresh instead of reading as slow: a 30 cap no
  longer sends a fast PC down to Light.

**For programmers**
- A skin's `"detail"` bones are left out in the order they're listed (first listed, first out).
- A Ren'Py whose mesh internals differ: the rig's fallback Model now moves with every pose (it showed the first one).
- Tests: 215.

## 0.9.2 (2026-12-02, no download)
Extreme's live springs and smooth keys, and a way to keep a part from parting from the body.

**For players**
- At **Extreme** (Animation quality), parts of a scene made to swing (Battle: Vaginal Sex's breasts, with SC Motion
  0.2.2) swing live on springs: faster or harder strokes make them swing more.
- **Auto** measures a tier that stutters once more before settling lower: a moment of loading at the start of a
  scene no longer sends a fast PC to Light.

**For programmers**
- A skin's `"springs"`: secondary motion on a damped spring at Extreme, on real time (so speed and force change it),
  matching keys made with the same spring at speed 1. `Rig.pose(..., smooth=None, springs=None)`.
- Smooth keys at Extreme: Catmull-Rom curves through the keys (a stepped key stays stepped).
- A skin bone's fourth number is its strength: a strong bone centred on a part (a head) lets that part be drawn bent
  by the skin like the body, so where they overlap they move as one. [Motion](docs/code/API.md#motion).
- `scmk.motion.plain` also looks through a Position that places nothing (a loop's wrapper).
- Tests: 212.

## 0.9.1 (2026-12-02, no download)
Quality tiers for rigs: Light, Medium, High, Ultra and Extreme, and Auto, the default, which finds the best one for
the PC by itself.

**For players**
- **Animation quality** on the Game page (Performance): Auto, or a tier of your own. Auto measures your PC the first
  time a scene on a skeleton plays (about 15 seconds, with a notice), keeps the best tier that stays smooth, and
  remembers it for your graphics card and screen. If the game then stays slow for 5 seconds, it goes one tier lower
  for the rest of the session. **Measure again** forgets the pick.

**For programmers**
- `scmk.motion.quality()` and `scmk.motion.knobs(tier=None)`: the tier now and its settings (mesh, bones, rate,
  pose samples, whether layers on the body bend, fine outlines). [Motion](docs/code/API.md#motion).
- The rig follows the tier by itself: `Rig.skinned(grid=None)` and `Rig.displayable(redraw=None)` take the tier's
  mesh and rate when not given, and change them mid-scene.
- A skin's `"detail": ["bone", ...]`: bones a low tier may leave out; their points follow the bones left.
  `Rig.drawn_skin(tier=None)` gives the bones drawn.
- Tests: 204.

## 0.9.0 (2026-12-02, no download)
The first step of 0.9: the rig made cheap. Battle: Vaginal Sex on its rig costs about a sixth of what it did each
frame (0.5 ms instead of 3 ms on the test PC), so the scene draws 1.66 times the frames, and it looks the same.

**For players**
- Scenes on a rig run smoother: SC Motion 0.2.0 uses this.

**For programmers**
- `Rig.pose(t, ..., samples=240)` reads tables made once (`samples=None`: from the keys, exact) and keeps its last
  pose, so every layer of one frame shares it. A one-key animation, or one of no length, holds that key.
- `Rig.skinned(...)` gives a layer that keeps its mesh: keep it, and call `layer.set_pose(pose)` (and
  `layer.set_picture(p)`) each frame instead of making a new one. It tells Ren'Py to draw it again when its numbers
  change. A Ren'Py whose internals differ gets the 0.8 way (a Model), with the same numbers.
- `Rig.rigid(...)` is Ren'Py's own Transform with the bone's matrix (no shader of ours); `Rig.matrix(m)` gives that
  matrix, for a Transform you keep and move from its function.
- `Rig.displayable(..., redraw=0)`: seconds between frames; no redraws while `hold` gives True.
- `scmk.motion.plain(d)`: the plain picture under a switch or a wrapper that only moves it, so a rig draws it with no
  off-screen copy each frame. [Motion](docs/code/API.md#motion).
- Tests: 192.

## 0.8.5 (2026-12-02, test build)
The end of 0.8: the kit's motion and rig players, with SC Motion (a new mod holding the scenes' motion), Gallery
Motion 1.4.0 and Battle Motion 0.3.0 on them.

**For players**
- Install SC Mod Kit, then SC Motion, then Gallery Motion (the gallery) and/or Battle Motion (fights). Battle Motion
  doesn't need Gallery Motion any more.
- Battle: Vaginal Sex moves on a skeleton now (SC Motion's "New motion (bandit)"), with speed and force options.

**For programmers**
- A rig file whose keys hold words or lists where numbers belong is refused when it loads (None, one log line), not
  on every frame it's drawn.
- `scmk.motion.slide(..., size=)`: the layers' size, the game's screen size if not given (it was 1920 x 1080
  written in).
- The issue forms: a **Shared format** form for files more than one tool reads; the first is mod.json (issue #1).
- `tools/scmk_test`: the game runs muted (its sound still runs, into a silent device); `--sound` to hear it.
- Tests: 182.

## 0.8.4 (2026-12-02, no download)
What SC Motion's bandit scene on a rig needed from the kit. The kit's version now goes up only when the kit
itself changes, so it follows 0.8.3 (the motion mods' own steps in between didn't touch it).

**For players**
- A mod's motion can run faster or slower without jumping: SC Motion's speed option uses this.

**For programmers**
- `clock.set_speed(speed)`: the clock runs faster or slower from now on, with no jump, so every part on it stays in
  step; `clock.speed` is the speed now. [Motion](docs/code/API.md#motion).
- `RIG.pose(t, amount=)` and `RIG.displayable(..., amount=)`: the animation's moves scaled (0 none, 1 as made), for
  a force setting; `amount` may be a function, asked each frame.
- The skin's `"pin": {"right": 140}` (also `left`, `top`, `bottom`): for a picture cut off by the screen's edge, the
  bending fades out over that many pixels, so the edge never moves and no background shows there.
- Fixed: a rig drawn inside the game's screens could crash the game (`OverflowError` in `GL2Model`, a texture too
  large). The rig kept its size in fractions of a pixel, and Ren'Py reads a size with a fraction as a part of the
  space it's given, so a layer grew to thousands of times the screen. The rig's size is whole pixels now.
- Tests: 181.

## 0.8.3 (2026-12-01, no download)

**For programmers**
- `scmk.motion.rig(skeleton, skin, mod=)`: a picture bent by its bones on the graphics card:
  [Motion](docs/code/API.md#motion).
  - The skeleton is Spine-style JSON (bones, parents, translate and rotate keys, straight or stepped); the skin
    gives each bone's centre and radius, and each point of the picture follows the bones near it.
  - `RIG.displayable(picture, parts=, overlays=, clock=, hold=, extra=, fallback=)`: parts ride one bone (a
    function is asked each frame, so a face the game changes rides on), overlays bend with the skin, `hold` keeps
    the deepest moment, and on a clock the animation takes one stroke.
  - `RIG.pose(t)`, `RIG.at(pose, x, y)`, `RIG.skinned`, `RIG.rigid`: the numbers and the pieces, to build more on it.
  - None with one line in the mod's log when a file is missing or wrong or the game can't draw shaders; `fallback`
    when the renderer turns out to have none. The game goes on.
- Tests: 177.

## 0.8.2 (2026-12-01, no download)

**For programmers**
- `scmk.motion`, motion for pictures, general (it names no scene): [Motion](docs/code/API.md#motion).
  - `scmk.motion.Clock(period, mode)`: one clock per scene on real time, so a screen the game rebuilds doesn't
    restart its loops; `phase`, `stroke`, and `depth` (the eased in-and-out Gallery Motion's slide uses).
  - `scmk.motion.frames(paths, fps=, mode=, clock=)`: "loop", "pingpong" or "once"; on a clock the sequence takes
    one stroke and stays in step. A "once" counts each frame from when it's drawn, so a pause delays a frame
    instead of skipping it; `scmk.motion.once_done(d)` says when it's over.
  - `scmk.motion.slide(moving, static, dx, clock, mask=, dy=, hold=)`: a layer that slides with the clock's depth,
    under a layer that stays, behind a mask; `hold` keeps it where it stopped.
- These are Gallery Motion's own players made general; Gallery Motion and Battle Motion move onto them in 0.8.4.
- Tests: 168.

## 0.8.1 (2026-12-01, no download)
The first step of 0.8 (the animation player): what the 0.7 review left for later.

**For modders without code**
- The checker finds more: a status's `every_turn` with an unknown change, a change to the enemy (a status changes
  the one who has it) or `start_scene`; `"infinite"` that isn't true or false, `"group"` that isn't a name; a key
  used twice in one file.
- A skill or status naming a status that isn't there: the in-game **Check my mods** and the desktop Mod Maker say so
  (the desktop app for your own mod's keys, since it can't see the game's). At start-up such a skill is left out
  with a notice, instead of failing when used after its cost is paid.
- Names in other alphabets get keys of their own (`mymod_skill`, `mymod_skill_2`) instead of all `mymod_new`. The
  in-game form refuses only a skill with the same name.
- The "kit" the Mod Makers write keeps an upper limit (`">=0.6.8,<1"` becomes `">=0.7.2,<1"`), and reads a bare
  `"0.6.8"` as "0.6.8 or later".
- The desktop skill form starts with no target: like the in-game form, it comes from the changes.
- Machine translations are recorded by each skill's and status's key, so moving them never makes a hand
  translation look like the tool's.

**For programmers**
- An error while making one data status or skill at start-up leaves that one out with a notice; the game still
  starts. `scmk_json_check(text, known_events=None, known_statuses=None, own_prefix=None)`.
- The changelog no longer says "tagged" for steps without a download (their tags were removed).
- Tests: 163.

## 0.7.4 (test build, 2026-12-01)
The end of 0.7: the game's sex events from a mod, skills and statuses without code, the Mod Maker for them, and
tutorial 7. `main` moves here.

**For modders without code**
- [Tutorial 7, a skill without code](docs/tutorials/07_SKILL_WITHOUT_CODE.md): My Calming Word in the desktop Mod
  Maker, start to finish (a status with its own icon, a skill with a cut-in, Russian too), tried in a fight, and
  what a mod can do with the game's scenes without code. With its video.
- **Translate...** also translates skills' and statuses' names, tooltips, short names and chat lines.
- The Mod Makers write `"kit": ">=0.7.2"` in a mod that has skills or statuses.
- A mod made for a later kit now tells its player "needs SC Mod Kit ..." even when it uses parts this kit doesn't
  know, instead of "its settings file has a mistake".
- Fixed: with two or more mods without code that have skills or statuses, each one ran with the mod loaded last
  (its settings, its log). A skill using a setting of its own mod could switch itself off.
- Fixed: editing a status or skill in a form, then OK with no change, dropped the changes past the form's rows
  (more than 2 each turn, more than 3 for a skill), a tooltip written by hand and its other languages, and turned
  `true` / `false` into text.
- **Choose...** refuses any picture in the game's folder, other mods' there too (some are made from the game's
  art).

**For programmers**
- `scmk.scene.start` keeps the game's rules for who: only an event the enemy has (its own, or one a mod's
  `scene_pool` added for its type), and not with an enemy the game keeps out of sex events. A name the kit relies
  on more (55).
- `MOD.scene_picture` warns for a part the scene doesn't have at once, as it does later in start-up. The docs say
  how weights combine: several mods' adds and removes add up, a key's weight is the last mod's.
- No example uses `scmk.scene.profiles`, `can_start`, `start`, `parts` or the `"start_scene"` effect yet; they
  stay for the whole new scenes of 0.8.
- Tests: 152.

## 0.7.3 (test build, 2026-12-01)
Covers 0.7.1 to 0.7.3 (0.7.1 and 0.7.2 had no download).

**For modders without code**
- The desktop Mod Maker has **Statuses** and **Skills** tabs. Each one is made with a form (name and words,
  icon, turns, changes each turn; menu, cost, target, up to three changes, a status to give, one that greys it
  out, cut-in, icon, chat line), and the lists say each one in words ("Calming Word: willpower 30, enemy arousal
  -15, gives Calm"). Editing one keeps its other languages while its English stays the same.
- **Choose...** next to a picture copies a picture you made into `assets/<your mod>/`. A file from the game's own
  folder is refused, so the game's art never goes in a mod.
- The in-game Mod Maker has a fifth part, **Skills and statuses**: the mod's list with any mistakes, and a short
  form for a new skill (name, menu, cost, one change to the enemy or to her, a wait of some turns). It writes
  the same `scmk.json` as the desktop forms. [The Mod Maker](docs/nocode/MOD_STUDIO.md).

**For programmers**
- The forms' functions are in the checker's block of scmk_70_datamods.rpy (`scmk_form_status`,
  `scmk_form_skill`, their words and values), so the app and the game build entries the same way.
- Tests: 147.

## 0.7.2 (2026-12-01, no download)

**For modders without code**
- Skills and statuses in `scmk.json`: `"statuses"` (icon, turns, what it does each turn, its tooltip, a battle-only
  switch) and `"skills"` (menu, cost, target, cut-in, what it does, a line in the battle chat, not usable while a
  status is on). What they do is written like a rule's changes; in a skill, `"enemy.arousal"` is the enemy she
  faces. The game shows, charges and counts them like its own. [Skills and statuses](docs/nocode/SKILLS_AND_STATUSES.md).
- The checker knows every field and says what's wrong in plain words with its line. A key another mod has leaves
  out that one skill or status with a notice; a change to something that isn't there gives a notice when the skill
  is used, and the battle goes on. An enemy change with no enemy is skipped.
- New example `examples/CalmingWordNoCode`: Calming Word in `scmk.json` only.

**For programmers**
- A rule's `give_status` also takes a mod's own status keys.
- Tests: 143.

## 0.7.1 (2026-12-01, no download)

**For programmers**
- The game's sex events from a mod, through the game's own choice and start, so its rules stay (an event starts
  only when the heroine is down; only events her desires reach can be picked). [Scenes](docs/code/API.md#scenes).
  - `scmk.scene.profiles()` lists them (key, label, scene folder, desire, limit); `scmk.scene.start(key)` starts
    one with the enemy she faces; `scmk.scene.can_start()` says whether it can start now.
  - `MOD.scene_pool(enemy_type, add=, remove=, weight=)`: which events an enemy type picks, and how likely each
    is. Several mods' changes add up; the enemy's own list is left as it was.
  - `MOD.scene_picture(scene, part, our_path, when=)`: another picture for a part of a scene (an image part like
    `"head"` or a file like `"body_25.png"`), yours or one of the game's by its path. `scmk.scene.parts(scene)`
    lists the parts.
- Data mods: the rule effect `"start_scene"`.
- New example `examples/SceneTweaks`: bandits pick the anal event twice as often, and a switch for closed eyes in
  it (one of the game's own pictures, by its path).
- The game names they rely on are in scmk_10_gamemap.rpy and the start-up check (54 names).
- Tests: 137.

## 0.6.8 (test build, 2026-12-01)
The end of 0.6: battle helpers, mods talking to each other, statuses and skills of your own, and an example that
uses them. `main` moves here.

**For players**
- A new example mod, Calming Word (in the modder download, `examples/CalmingWord`): a willpower skill in battles
  with a short cut-in that calms the enemy and makes the heroine Calm for 3 turns.
- Battle Motion 0.2.0 and Gallery Motion 1.3.4 work with this kit.

**For programmers**
- `examples/CalmingWord` 0.1.0: `MOD.skill` with a cut-in and a condition, `MOD.status` with its own icon and
  `every_turn`, `scmk.stats` (get, set, max), `scmk.status` (give, has, take) and the `battle_end` event, texts in
  English and Russian. Its two pictures were drawn by a script for it (no game art). Linked from
  [Skills](docs/code/API.md#skills) and README.
- Every helper added in 0.6 is used by Battle Motion, Battle Journal or Calming Word. `lewd_shown` stays though
  none uses it yet: it is the same source as `cum_shown`.
- Tests: 128.

## 0.6.7 (2026-12-01, no download)

**For programmers**
- Skills of your own: `MOD.skill(key, menu, cost, cost_type, target, run, cutin=None, condition=None, icon=None)`
  makes the game's own kind of skill and lists it in the heroine's Willpower or Attack menu in battles. The game
  shows its name, tooltip and cost, greys it out when she can't pay or `condition` says no, and takes the cost.
  `run(e)` (`e.hero`, `e.enemy`, `e.skill`, `e.message(text)` for the battle chat) runs after the cut-in, which
  shows the game's way. Texts `skill.<key>_text` and `skill.<key>_tooltip` in your mod's texts.
  [Skills](docs/code/API.md#skills).
- The game stops at start-up on a skill key used twice; the kit refuses a key the game or another mod already has
  with a plain warning, so the game still starts. An error in `run` or `condition` gives a plain warning and the
  turn goes on. A mod's functions are kept out of the Skill, so saves never hold them.
- The game's text keys for mods' statuses and skills now go through one kit hook.
- The game names they rely on are in scmk_10_gamemap.rpy and the start-up check (50 names).
- Tests: 127.

## 0.6.6 (2026-12-01, no download)

**For programmers**
- Statuses of your own: `MOD.status(key, icon, duration, stats=None, every_turn=None, group=None, tags=(),
  infinite=False, skips_turn=False, when="post")` makes the game's own kind of status, so the game shows its icon
  and tooltip, counts its turns and applies its stats. The icon can be your own picture (the kit shows it in the
  game's status row) or one of the game's. Texts `status.<key>` and `status.<key>_abbreviation` in your mod's
  texts. `every_turn(e)` runs once a turn at the game's own tick and the heroine still acts; `skips_turn=True`
  makes a status like the game's stun. A key the game or another mod already has gets a plain warning.
  [Statuses](docs/code/API.md#statuses).
- `scmk.status.give(who, status, refresh=True)`, `take(who, key)` and `has(who, key)`, for the mods' statuses and
  the game's. Unlike the game, `give` puts a status that is already on back to its full duration.
- A save with a status of a mod that is no longer installed loads with that status taken off (its icon and texts
  went with the mod).
- File swaps (`MOD.swap_file`) of a path the game doesn't have now count as there for `renpy.loadable`.
- The game names they rely on are in scmk_10_gamemap.rpy and the start-up check (34 names).
- Tests: 121.

## 0.6.5 (test build, 2026-12-01)
The download for Battle Motion 0.2.0. The kit's code is the same as 0.6.4.

**For players**
- Goes with Battle Motion 0.2.0 (a separate download): Gallery Motion's cum animation in fights, and a switch that
  keeps the close-up on screen while you pick your next action. Battle Motion 0.2.0 also works with kit 0.6.4.

**For programmers**
- Battle Motion 0.2.0 is an example of the battle events in use: it listens to `cum_shown` and `battle_end`, and
  reads `scmk.battle.turn()` to know a battle is on.
- Tests: 114.

## 0.6.4 (test build, 2026-11-30)
The download for Battle Motion 0.1.0, the first mod that hooks another mod (Gallery Motion) through the kit.

**For players**
- Needed by Battle Motion 0.1.0 (Gallery Motion's motion outside the gallery, a separate download). Gallery Motion
  1.3.4 works with it too.

**For programmers**
- A hook on another mod's offer that never comes now gives one notice, not two, when your `needs=` already warned
  that the other mod is missing.
- Tests: 114.

## 0.6.3 (2026-11-30, no download)

**For programmers**
- Mods talking to each other: `MOD.offer(name, fn)` offers a function, `MOD.offered(name)` calls it through every
  other mod's hook, and `MOD.wrap_offered(mod_id, name, fn)` hooks another mod's offer like `MOD.wrap`
  (`fn(original, ...)`, before/after, an error switches that hook off and the offering mod's own answer is used).
  Load order doesn't matter: a hook on something not offered yet goes on when the offer comes, and one that never
  comes gets a plain warning once the game has started. Bug reports list them as `<mod>.offer.<name>`.
  `scmk.offers(mod_id)` lists what a mod offers. [Mods talking to each other](docs/code/API.md#mods-talking-to-each-other).
- Gallery Motion 1.3.4 is the first to offer one: `may_run(part)`, for Battle Motion (next).
- Tests: 113.

## 0.6.2 (2026-11-30, no download)

**For programmers**
- `scmk.battle`: `turn()`, `enemies()`, `current_enemy()` and `sex_event()` (None, or `.scene`, `.desire`,
  `.position` and `.enemy` of the sex event that is on). [Battles](docs/code/API.md#battles).
- New events: `turn_start` and `turn_end` (`e.turn`), `lewd_shown` and `cum_shown` (`e.label`, `e.image`,
  `e.enemy`: the game's close-up, in fights and everywhere else it shows one), `sex_start` (`e.scene`, `e.desire`,
  `e.enemy`) and `sex_end` (`e.scene`). Like the others they only touch the game once a mod listens. They are for
  code only for now: `scmk.json` rules don't offer them.
- The game names they rely on are in scmk_10_gamemap.rpy and the start-up check (28 names).
- `examples/BattleJournal` 0.3.0: a second file adds how many turns each battle took, how many enemies were in it
  and the sex event if there was one, using the new helpers and events; tutorial 6 has a part on it ("Going
  further"). Old journal entries show as before.
- Tests: 108.

## 0.6.1 (2026-11-30, no download)
The first of the small steps to 0.6.8 (battle helpers, Battle Motion, statuses and skills).

**For programmers**
- `scmk.stats.get(who, name, default)`, `scmk.stats.set(who, name, value)` and `scmk.stats.max(who, name)`: the
  heroine's (`"hero"`) and any heroine's or enemy's numbers, through the game's own properties, so its limits still
  apply. A number the game renamed or dropped gives your default and one line in the kit's log instead of a crash;
  a rename goes in `SCMK_STAT_ALIASES` (scmk_10_gamemap.rpy) and mods keep the old name. `max` knows the game's own
  limits (momentum, corruption, fatigue and arousal stop at 100). [Stats](docs/code/API.md#stats).
- Tests: 103.

## 0.5.4 (2026-11-30, no download)

**For programmers**
- `tools/scmk_convert.py`: moves a mod made without the kit onto it, as a copy (the mod itself is never changed).
  Game functions patched by hand (keep the original, put your own function in its place) become kit hooks, and the
  numbers and switches at the top of the code become settings on the mod's options page, with their own values as
  defaults. A new `<prefix>_00_kit.rpy` registers the mod. What needs a decision (persistent values, keys,
  callbacks, paths to the mods folder, texts through Translate.get_value) is listed in `CONVERT_REPORT.txt` with
  how to do it with the kit. It checks the converted code still parses before it writes anything.
  [Moving your mod onto the kit](docs/code/CONVERT.md). Tried on two mods made without the kit; one ran in the
  game with its hook on and its settings on the options page.
- The desktop Mod Maker has **Convert a mod...**: the converter in a window, with a Preview of the report before
  it writes the copy (SCModMaker.exe has the converter inside; its self-test converts a small mod).
- A mod whose folder isn't named like its id (a folder "MyMod-1.0" registering as MyMod) is found
  by its folder now: before, the kit didn't know its folder and also listed it among the mods not on the kit.
- The self-tests run on your own PC only again (`python -I tests/test_kit.py`): the GitHub workflow that ran them
  on every push is gone, so the repo uses no GitHub Actions at all.
- Tests: 99.

## 0.5.3 (test build, 2026-11-29)

**For everyone**
- The kit lives on GitHub now, in the SC-Modding organization:
  https://github.com/SC-Modding/SCModKit. Downloads are on its Releases page, problems and ideas go to its Issues
  (with Bug report and Feature request forms). The README, the players' page, tutorial 1 and the kit's own
  README.<lang>.txt say where.
- License: MIT for the kit. The templates and examples are MIT No Attribution, so they can be copied into any mod
  without keeping a notice. Neither covers the game, its art or the game's screenshots in the docs.
- The self-tests run on GitHub for every push and pull request (Tests workflow).
- CONTRIBUTING.md: how to report a problem, ask for a feature and send code (pull requests to `develop`; `main` moves
  at the bigger versions).

## 0.5.2 (test build, 2026-11-29)

**For players**
- "Click past the start warning": the warning now shows in Chinese too. It used Ren'Py's default font, which has
  no Chinese (all boxes); it uses the game's own fonts now. The game's own warning has the same bug (reported to
  its creator).

**For programmers**
- `tools/scmk_translate.py`: a translation that loses a `{placeholder}` or a name, or brings an unknown-word `<unk>`,
  is translated again between the kept parts, and stays in English if that fails too (the Chinese model turned
  "Members {n}/{max}" into `<unk>`). Found translating Gallery Motion; tested with a stand-in model that drops them.
- Tests: 94.

## 0.5.1 (test build, 2026-11-29; public as 1.0.0)
Fixes and clean-ups after the 0.5.0 test build, mod descriptions and machine translation in every game
language, and windows, HUDs and widgets for coders without screen language.

**For players**
- Keys page: arrows, Esc, Backspace, Delete, Insert, Home, End, Page Up and Page Down show by name (for example
  "Shift + Down") instead of the game's raw key names.
- After a game update that renames something the kit relies on, the kit's log and every bug report say what (and
  which part of the kit stops), instead of that part failing quietly.
- Mod descriptions in your language: in Modifications (and on a mod's tab in the kit window) a mod's
  `README.<lang>.txt` shows when you play in that language (`README.ru.txt`, `README.zh-Hans.txt`, ...), the usual
  README otherwise. It works for every mod in the list, built on the kit or not. The kit itself and Gallery Motion
  come with descriptions in the game's six languages.

**For programmers**
- Windows, HUDs and widgets without screen language: subclass `scmk.ui.Window` (override `rows()`), `scmk.ui.Hud`
  (rows on a game screen such as the map) or `scmk.ui.Widget` (override `draw(c, t)`: animated, draggable, the
  place it was dragged to remembered), then `MOD.window` / `MOD.hud` / `MOD.widget`. Rows: `scmk.ui.line`, `heading`,
  `gap`, `pair`, `bar`, `button`, `image`, with tones. The kit draws them in the game's look (panel, buttons, fonts in
  every language, backdrop, Escape, Close), guards every overridden method (an error stops only that window), closes
  them when the mod is switched off, and names an open one in bug reports.
- Your own screens, shorter: `use scmk_dialog(title):` (frame, backdrop that takes the clicks, Escape, Close), text
  styles `scmk_title`, `scmk_heading`, `scmk_line`, `scmk_dim`, `scmk_good`, `scmk_bad`, `scmk_warn`, `scmk_accent`,
  `use scmk_game_button(...)`, and `scmk.ui.show(name)` to show one above the game's screens.
- `attach_screen` can show one screen several times with arguments (what the HUDs and widgets use).
- Battle Journal example 0.2.0: its window is a `scmk.ui.Window` (25 lines of screen code became a short class),
  its map button one `use scmk_game_button` line; tutorial 6 follows.
- `scmk_10_gamemap.rpy`: every name of the game's the kit relies on (21 screens, labels, functions, values and files,
  plus the ones that only exist in a running game), with what each is for. Checked once at start;
  `SCMK_GAME_MISSING` holds what this game lacks. The constants the kit's code used (`SCMK_MAP_SCREEN`,
  `SCMK_MODMENU`, `SCMK_GAME_SLOTS`, ...) live there now.
- `tools/scmk_update_check.py --mod mods/SCModKit` checks the kit's list against a new game build. For every mod it
  now skips comments (examples, code switched off) and Ren'Py's own functions, and knows values set in
  `init python`, transforms and the game's `mod_support` module (no more false "not in the new game").
- One kit tick: the kit's own checks (notices, the Modifications button, attached screens, autosaves, performance,
  picture swaps, images, `every_interaction`, the crash handler check) run from one periodic callback (4 times a
  second, or each call for the frame timing) and one per interaction, instead of 13 separate Ren'Py callbacks. A
  check that fails is logged once and keeps running; one that has done its job leaves.
- Docs: RECIPES.md is merged into API.md (a table of common tasks at the top; the lock command is in "Content only some
  builds have"). TROUBLESHOOTING.md: what the kit's "game ... not found" lines mean.
- Desktop Mod Maker: **Translate...** machine-translates the open mod into the game's other languages: README.txt,
  the page title, the texts, tips and choices of its settings, headings, notes and rule notices (scmk.json texts
  become one per language). It downloads the models it needs once, with their size shown first, and uses the
  game's own words when it knows the game folder. Editing a setting keeps its other languages while its English
  stays the same. SCModMaker.exe carries the translator (50 MB now, was 13).
- MyMod template: the greeting's text no longer names F6 (the kit's quick load); it says "Say hello".
- `tools/scmk_translate.py`: machine-translates a mod's README.txt, `translation/en/mod_<id>.json` and scmk.json texts into the game's
  languages, offline (Argos Translate models with ctranslate2 and sentencepiece; `--setup` downloads them). It uses
  the game's own words for its menus, buttons and stats (read from the game's translation files, loose or in its
  .rpa), the kit's words for its window, and the mod's `translation/glossary.json`; keeps names, placeholders, file
  names, keys and versions; marks what it wrote "(ML)" like the game's own machine-translated languages; and never
  replaces a file or text someone wrote by hand.
- Looked at and left as they are: a fast path for hooks (measured: one hook costs about 0.5 microseconds a call, the
  fastest rewrite saved 0.1) and a cache for the autosave slots (Ren'Py already caches each slot's details).
- `scmk_readme_pick(names, lang)` / `scmk_readme_text(folder)`: the description file for a language (the kit hooks
  `mod_support.description` with it). Mod names stay as in mod.json, since mods find each other by that name.
- Tests: 93 (windows, HUDs and widgets; machine translation of scmk.json too with a stand-in model, descriptions, the tick, the game names in the log and the bug report, the update check reading the kit).

## 0.5.0 (work in progress, test build, 2026-11-28; public as 1.0.0)
The first build for players and modders to test, about half of what 1.0.0 will have. Refined, and everything Gallery
Motion needs to run fully on the kit. 0.3.0 was this version's working number; 0.1.0 and 0.2.0 were never released:
their parts are all in here.

**For programmers: new**
- `MOD.replace_image(name, picture, when=, make=)` / `MOD.restore_image(name)`: one of the game's images by its name.
  The kit puts it back when the game defines the image again while it runs; `make(game_image)` builds yours from the
  game's; a second call adds a layer. First mod wins, listed in bug reports.
- `scmk.game.in_replay()`, `replay_id()`, `replay_hero`; `MOD.gallery_redirect(entry, label)`,
  `MOD.gallery_entry(entry, show=, unlock=, texts=)`, `MOD.game_texts(by_lang)` (the game's texts from code).
- `scmk.pause(...)`: `renpy.pause` that the player's "shorter long pauses" never shortens. Pauses in gallery replays
  are never shortened either.
- Hooks: `MOD.call_original(owner, attr, ...)` (what lies under your own hook), `scmk.caller()` (who called the hooked
  function, past the kit's frames); `before=` / `after=` still hold when other mods hook later.
- `MOD.key(..., when=fn)`: a key that only works in some places.
- `MOD.every_interaction(fn)`, guarded, stops while the mod is off.
- `MOD.swap_file(..., prefix=True)`, `scmk.BLANK` (an empty picture), and swaps switch live: when `when()` changes, the
  kit drops those pictures from memory.
- `page.value(key, default)`: a saved value with no row; Reset clears it.
- `scmk.register(..., kit=">=0.3")` and `"kit"` in `scmk.json`: an older kit switches the mod off with a plain notice.
- `MOD.check_file_version(..., optional=True)` for add-ons players may leave out.
- `scmk.ui.panel()`, `scmk.ui.art()`, `scmk.ui.art_frame()`, `scmk.ui.button_style()` (the examples used the kit's
  inner names before). `scmk.json_check(text)`.
- The reference lists `MOD.enabled`, `MOD.id`, `MOD.name`, `MOD.folder`, `scmk.version`.

**Changed**
- A mod switched off (an error, or a kit too old for it) is undone completely: its hooks, swaps, replaced images and
  screens, gallery changes and keys go, its screens are hidden. `scmk.has_mod` / `mod_version` see it as not there.
- Crash help decides by the innermost frame: an error in the game's code that only passed through a mod's hook is the
  game's (bug report, the mod under "Check first"); scripts inside a mod's .rpa count as that mod's.
- `MOD.guard`: after its first error the function stays off, as its warning says.
- The settings page marks "after restart" on the settings that need one (the footer says so); `scmk.json` switches of
  `numbers` and `pictures` get it by themselves. Every row's text is shown as written (a `[` no longer breaks it).
- Reset runs each changed setting's `on_change` like a change does; a slider saves once when the window closes.
- Frame rate and power saving show "Game's own" instead of "Auto".
- The bug report key is Shift + F12 (F12 is Steam's screenshot key). The picture finder's F7 is only taken while
  "I make mods" is on. With bug reports off, the game's buttons are left alone.
- The kit's own patches (autosave on leaving, loading, the map stars) go through its hook chain, so they show in
  reports. `replace_screen` after start applies at once and comes off with the mod. A mod setting the error handler
  late is chained at the first screen.
- The list of enabled mods and the screen/file to mod lookups are read once (they were read again on every F12, error
  and window redraw).
- `scmk.json` settings rows report unknown parts (`"defualt"`). Saturation and contrast go 0 to 3 everywhere.
  `MOD.edit_picture` takes `None` for edits it doesn't use.
- `tools/scmk_update_check.py` reads `scmk.json` (numbers, linked and edited pictures, picture packs) and the new calls
  (`replace_image`, `attach/replace_screen`, `gallery_redirect`, `swap_file`, `edit_picture`).
- Templates: `kit=">=0.3"`, and each shows one notice on the main menu when the kit is missing. MyMod's key is N (F6 is
  the kit's quick load). The desktop app's .exe leaves out compiled scripts and logs; it no longer cuts the checker
  short at a comment.
- Docs: "who wins" table in LIFECYCLE, picture edits, images by name, gallery and keys `when` in API.md, tutorial 5
  in the list, Shift + F12.
- Self-tests: 76 (new: images, replays, gallery, pauses, hook order, call_original, keys `when`, undo on switch-off,
  prefix swaps, blame, kit version, update check); they remove their temp folders.

## 0.2.0 (never released; all of it is in 0.3.0)
The kit becomes the first mod to install, and mods no longer need code.

**For players: the Game page** (Modifications > SC Mod Kit > Options), every part with its own switch
- Crash help: an error in a mod shows a plain window that names the mod, with a crash save first. Keep playing (and the mod's screens are hidden), turn the mod off and restart, or show the full error. Errors in the game's own code get "The game had a problem", with a bug report for the game's creator.
- Autosaves when back on the map, on the daily report after sleeping, and when leaving (main menu, quit). Quick save F5, quick load F6. They are in the game's own Save / Load list, named Autosave, Quick save and Crash save, with the game's picture, day and stats: a new one takes an empty slot or replaces the oldest of its kind, never a save of the player's (a renamed one is the player's). Normal difficulty only, like the game's own saves.
- Speed (off at first): click to go on from the start warning (still shown); shorter long pauses, down to 25%.
- Performance: more picture memory (or Auto, picked from the PC's memory: 8 GB More, 16 GB Most), loading ahead, frame rate and power saving (a change now restarts the display, as Ren'Py's own menu does; 60 or 30 also caps how often the game's animations are redrawn). "Lighter map stars" (on): the map's 50 moving stars, which kept a whole CPU core busy, move the same way but are drawn 60 times a second (100% of a core down to about 45%); the game's own star_move is used again when it's off, or if an update changes it. "How the game runs now": the graphics card, how full picture memory is, CPU use, and the stops over 0.15 s this session (also in bug reports). "Get places ready on the map" (off): the places' room pictures load in the background while the map is open, for slow disks.
- The Game tab comes first, in the 6 languages.

**Mods without code**
- `scmk.json`: settings, rules ("when X happens, change Y"), the game's numbers, its texts, picture packs with a switch, game and mod versions. Texts can be per language. Mistakes are shown in plain words with their line; the mod stays off until they're fixed.
- The in-game Mod Maker ("I make mods" on the Game page): make a new mod and restart into it, a picture finder (F7) that shows the names and sizes of the pictures on screen, with "Link my picture" (a picture of yours in its place) and "Edit in the game" (sliders, tint, flip, your layer, live preview); both are saved as references to the game's picture, which is never copied; a text finder that saves changed texts in your mod, a check of every `scmk.json`.
- The desktop Mod Maker (`tools/SCModMaker`): forms for every part, check, try in the game, make the zip. Dark mode
  (the default) and light mode. `SCModMaker.exe` for people without Python (`build_exe.ps1`, `--selftest`).
- The in-game Mod Maker's tab comes in four parts (new mod, picture finder, text finder, check); F7 and Search open
  their own part.
- Templates `NoCodeRules`, `NoCodeBalance`, `NoCodePictures`; `examples/SecondWindNoCode`; `BalanceTweak` and `PictureSwap` are now data mods.
- A new picture pack without pictures yet says where to put them (on its page), instead of "a file is missing".

**Bug reports for the game's creator**
- Made by the kit: when the game itself has an error, the player writes nothing (the Game page says: ask first, make it by itself, or never). With F12, a short form, mostly filled in: about the game or a mod (the one whose window is open is picked), how they got there (from their last clicks, editable); the player only writes what looks wrong. One text file in `bug_reports`, no screenshots, written for the developer to fix it: at the top, only what's needed (the problem or the error in one line, the script position and screens, day and difficulty, any missing picture, and short steps to make it happen again: from the new game or the loaded save, each click with what it sets and what it opens; the player's own steps only if they changed them; other mods that are on). Below a line, the details only if needed: versions, every label the story passed click by click, what was on screen as text (texts and picture file names), the error in full, and only the errors and warnings from the mods' logs. A new game or a loaded save starts the steps again, so nothing from before it gets in. The last steps are kept only in memory, as text; folder and user names are taken out. Nothing is sent.
- Fewer false reports: a "Check first" list at the top names what may cause it instead of the game (a mod that changes a picture on screen, a mod's own screen that is open, mods that change game numbers, rules or functions, a save made in an older game version, Ren'Py's console used this session), so the developer can send it on to a mod's author or ask for a new game. The same error, or the same words at the same place, makes one report a session: the player is told it's already reported. F12 needs the player's own words on what's wrong (a few) before it makes a report. A small screen a mod only adds to a game screen (a button on the map) no longer makes the F12 report "about" that mod.
- Keep playing after a game error closes the screen that failed, so the game goes on.

**Picture edits**
- `"pictures"` in `scmk.json` takes `"link"` (the game's picture -> a picture of yours, any name) and `"edit"` (brightness,
  saturation, contrast, tint, opacity, flip, crop, a layer of yours): the game's picture is changed in memory while
  it loads, nothing is copied. `MOD.edit_picture(...)` does the same in code.

**For programmers**
- Events: `MOD.on("orgasm", fn)` and `game_start`, `game_load`, `map`, `new_day`, `battle_start`, `battle_end`, `status_gained`, `label`; custom ones with `scmk.emit`. The game's code is touched only for events someone listens to.
- Hooks rewritten as one chain per function: static methods, class methods and properties; `MOD.unwrap`; `before=` / `after=` other mods. Errors and Ren'Py jumps from inside the game's function pass through, and the hook stays on.
- Screens: `MOD.attach_screen`, `MOD.replace_screen`, custom rows (`page.custom`, `page.set`) and tabs (`MOD.tab`).
- `scmk.game`: `in_game()`, `hero`, `day`, `in_battle()`, `normal_difficulty()`, `can_save()`. `scmk.ui`: `open`, `close`, `text`, `restart`.
- `docs/reference/API_REFERENCE.md` built from `## api:` notes in the code (`tools/scmk_docs.py`); the self-tests fail when a public function has no note.
- `tools/scmk_game_index.py`: your copy of the game's numbers, statuses, skills, classes, labels and screens.
- The test runner: `start:label`, `click:x,y` and `index` steps.

**Changed**
- Docs in two tracks: `docs/nocode/` and `docs/code/`, with `docs/START_HERE.md` and a glossary. The tutorial makes its mod without code first, then in code.
- `docs/tutorials/`: six tutorials with pictures: a tour for players, a picture pack, texts, a balance mod in the
  desktop Mod Maker, Second Wind, and Battle Journal (`examples/BattleJournal`: events, save data, a key, a map
  button, its own window, two languages).
- The settings window moved to `scmk_41_window.rpy`. Labels, tips and titles can be functions (to follow the language).
- The hooks report lists mods in the order they run (newest first).
- Opening the kit window closes the notice list.
- The Options button in Modifications moved under the mod list, next to "Enabled: N of M". It sat over the details,
  where it covered long mod names (and, with SCModStore, had to share the row with its load order arrows).
- `on_change` errors also warn the player.
- A mod with both `scmk.json` and code is one mod, not "installed twice".

**Fixed**
- Save data refused plain dicts and lists that didn't come from Ren'Py's store.

## 0.1.0 (never released)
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
