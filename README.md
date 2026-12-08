# SC Mod Kit

The first mod to install for Saintly Corruption, and the base to build mods on.

Fan-made and unofficial: not made or endorsed by the game's creator. It contains none of the game's files or art.

- **For players:** help when a mod has an error (it names the mod and saves your game first), bug reports for the game's creator (made by the kit, or with Shift + F12; they say first when a mod or an old save may be the cause), autosaves on the map and after sleeping, quick save and load keys, an option to go on from the start warning with a click, shorter long pauses, more memory for pictures (or Auto, by the PC), a lighter map that no longer keeps a CPU core busy, and a line on how the game runs (also in bug reports). One options window for every mod built on the kit, keys that don't clash. See [docs/PLAYERS.md](docs/PLAYERS.md).
- **For people who don't code:** make mods with one small text file, `scmk.json`: settings, rules ("after an orgasm, she gets stamina back"), the game's numbers, its texts and pictures. Or click them together in the Mod Maker in the game, or in SC Mod Studio on your desktop.
- **For programmers:** events, hooks that chain (methods, static and class methods, properties), screens you can attach or replace, keys, settings, save data that never breaks a save, logs and an error guard, a reference built from the code, a game index of your copy of the game, and a test runner.

**Start here:** [docs/START_HERE.md](docs/START_HERE.md). **Why it exists:** [docs/WHY.md](docs/WHY.md): to help the game grow, without working against its creator.

## Download and help
- **Download:** [Releases](https://github.com/SC-Modding/SCModKit/releases). Players take `SCModKit-<version>.zip`; modders take the `-modder` zip (this repo plus SC Mod Studio, ready to run, in `tools/SCModStudio/app`). The "Source code" files GitHub adds are not the mod.
- **A problem with the kit, or an idea for it:** [Issues](https://github.com/SC-Modding/SCModKit/issues). A problem with the game itself goes to the game's bug report channel, with the kit's report from the `bug_reports` folder.
- **Stuck making a mod, or want yours in SCModStore's catalog:** [open an issue](https://github.com/SC-Modding/SCModKit/issues/new/choose) and pick **Help making a mod** or **Add a mod to the catalog**.
- **Want to help:** [CONTRIBUTING.md](CONTRIBUTING.md). Everyone here follows the [code of conduct](CODE_OF_CONDUCT.md); a security problem goes privately, see [SECURITY.md](SECURITY.md).

## In this repo
- `SCModKit/`: the mod players install (`mods\SCModKit`)
- `docs/`:
  - [Start here](docs/START_HERE.md): what do you want to do?
  - [Tutorials](docs/tutorials/README.md): eleven, step by step with pictures, for players, no-code modders and coders
  - [Glossary](docs/GLOSSARY.md), [Troubleshooting](docs/TROUBLESHOOTING.md), [For players](docs/PLAYERS.md), [Why](docs/WHY.md)
  - `nocode/`: [Pictures](docs/nocode/PICTURES.md), [Texts](docs/nocode/TEXTS.md), [Numbers and rules](docs/nocode/NUMBERS_AND_RULES.md) (all of `scmk.json`), [SC Mod Studio and the in-game Mod Maker](docs/nocode/MOD_STUDIO.md), [Sharing](docs/nocode/SHARING.md)
  - `code/`: [Tutorial](docs/code/TUTORIAL.md), [Getting started](docs/code/GETTING_STARTED.md), [The kit by topic](docs/code/API.md), [Events](docs/code/EVENTS.md), [Hooks](docs/code/HOOKS.md), [Screens](docs/code/SCREENS.md), [How a mod loads](docs/code/LIFECYCLE.md), [Game reference](docs/code/GAME_REFERENCE.md), [Versioning](docs/code/VERSIONING.md), [Moving a mod onto the kit](docs/code/CONVERT.md)
  - `reference/`: [every function of the kit](docs/reference/API_REFERENCE.md), built from the code
- `template/`:
  - no code: `NoCodeRules`, `NoCodeBalance`, `NoCodePictures`
  - code: `MyMod`, `MyPictures`, `MyTweak`, `MyTranslation`, `MyAddon`
- `examples/`: `SecondWindNoCode` and `SecondWind` (the tutorial's mod, without and with code), `BattleJournal` (events, save data, a key, a map button, a window, two languages), `CalmingWord` (a battle skill with a cut-in, a status with its own icon, stats), `SceneTweaks` (which sex events an enemy picks, another picture in a scene), `CalmingWordNoCode` (Calming Word without code), `BalanceTweak` (sliders and a rule, no code), `PictureSwap` (a picture-only mod), `ExampleNewScene` (a whole new sex event of the game's pictures by reference, with its own motion on a rig made in SC Mod Studio)
- `tests/test_kit.py`: the kit's self-tests, without the game (`python -I tests/test_kit.py`)
- `tools/`:
  - `SCModStudio/`: SC Mod Studio, the desktop app (it replaced the Mod Maker in 0.9.13; `package.ps1` builds it;
    since 0.9.9 it does all the Mod Maker did, with the same files, shows the game's pictures in a preview, since 0.9.10 edits rigs' bones, reach
    circles and pinned edges, since 0.9.11 plays them in a live preview with the kit's own shader, since 0.9.12
    makes their motion, and since 0.9.13 makes masks and imports and exports rigs; see its README)
  - `scmk_new.py`: make your mod from a template, every name renamed
  - `scmk_convert.py`: a copy of a mod made without the kit, moved onto it ([how](docs/code/CONVERT.md))
  - `scmk_game_index.py`: what your copy of the game has (numbers, statuses, classes, labels, screens)
  - `scmk_test/`: run the real game with your mod in a throwaway copy
  - `scmk_update_check.py`: what a new game version changed that your mod uses
  - `scmk_pack.py`: archives and the content lock; `scmk_release.ps1`: tag and zip from git
  - `scmk_docs.py`: builds the reference from the code; `scmk_maker_sync.py`: copies the no-code templates into the kit
  - `SCRig/`: the rig core library for scripts (the kit's rig maths, motion generators, a rig's files, masks from a picture's alpha)

## Status
1.1.0, with SC Mod Studio 0.8.0's live link to the game (what you save shows in the game Try it started: rigs and pictures at once, the rest through Ren'Py's reload, see [The live link](docs/nocode/MOD_STUDIO.md#the-live-link-since-080-sc-mod-kit-11)) and, since 1.0.1, the first release's first fixes (saving during some scenes on a rig, and Auto's pick on fast screens): the Game page, mods without code, the Mod Maker in the game and SC Mod Studio on the desktop (it replaced the desktop Mod Maker in 0.9.13, ready to run in the modder download; with machine translation), which since 0.9.9 does all the Mod Maker did, since 0.9.10 edits rigs' bones, since 0.9.11 plays them in a live preview, since 0.9.12 makes their motion and since 0.9.13 makes masks and imports and exports rigs, events, hooks on anything, windows, HUDs and widgets without screen language, game images by name, the gallery, mod descriptions in the player's language, stats that survive game updates, battle helpers and events, mods offering functions to each other, statuses and skills of your own (with code, in scmk.json, or with the forms of the Mod Maker and SC Mod Studio), the game's sex events from a mod (which ones enemies pick, other pictures in them), whole new sex events made of the game's pictures by reference since 0.9.19 (`MOD.scene`, or `"scenes"` in scmk.json), one mod.json that SC Mod Kit and SCModStore both read since 0.9.20 (every need by id, for mods with or without the kit), the reference. Motion players and a skeletal rig player (a picture bent by its bones on the graphics card, with speed and force; since 0.9.0 about a sixth of the cost a frame it had, with five quality tiers and Auto since 0.9.1, live springs at Extreme since 0.9.2, scenes on a rig as data since 0.9.4, a rig core library for scripts since 0.9.5, baked frames and conditions in rig scenes since 0.9.6, frames apart and animations at a pace since 0.9.7, several animations at once and small rigs inside a scene since 0.9.15, a picture laid out by a fixed affine and a force cap since 0.9.16, a condition on the game's picture on screen since 0.9.17, loops slower than the clock and frames that loop since 0.9.18). SC Motion holds the scenes' motion on them, with Battle: Vaginal Sex, Battle: Anal Sex, Battle: Defeat 1, Battle: Defeat 2, Battle: Blowjob, Battle: Footjob, Battle: Titjob, Battle: Breast Sucking, Investigation: Failure, Investigation: Paired Interrogation, Chapel: Cleansing, Exploration: Comfort Yourself, Night Faithful, After the Rite: Event 1 and the cult hideout's explore pictures (rigged in SC Mod Studio) on rigs, and Battle: The Mutant's Victory (experimental, in the gallery); Gallery Motion 1.6.0 (the gallery) and Battle Motion 0.4.1 (fights and the story) each only say where it runs. Eleven tutorials, the last four your first rig, a new scene by reference, rigging a game scene for SC Motion and moving your mod onto the kit, with videos for tutorials 7 to 11 (in the release posts), and every key of a rig's files ([Rig files](docs/code/RIG_FORMAT.md)). Since 0.9.23 every save records the mods it was made with, and the Load list marks and warns about one whose mods differ ([A save's mods](docs/code/SAVE_RECORD.md)). Since 0.9.24 the Game page saves which mods are on and their settings as named sets and switches between them, in a file SCModStore can read too ([Mod sets](docs/code/MOD_SETS.md)). Since 0.9.25 the converter also turns persistent settings, keys, callbacks, folder paths and plain texts into kit code, and gives the copy a format 1 mod.json ([Moving your mod onto the kit](docs/code/CONVERT.md)). Since 0.9.26 SC Mod Studio 0.7.0 converts change by change (each change shown with its code and a tick, the copy tried in the game) and tutorial 11 walks through it ([Move your mod onto the kit](docs/tutorials/11_MOVE_ONTO_THE_KIT.md)). 0.9.27 fixed the small problems a player or a modder reading the docs would meet (SC Mod Studio 0.7.1). Updating from 1.0.0, 1.0.1 or a 0.9 test build: unzip over it, nothing needs deleting. Next: 1.2, for players (motion that follows the game, timed sounds, the gallery's photo mode).

## License
[MIT](LICENSE): use it, change it, build on it, keep the notice. The templates and examples are [MIT No Attribution](template/LICENSE): copy them into your own mod under any license, no notice needed. Neither covers Saintly Corruption, its code or its art, nor the screenshots of the game in `docs/img`.

## Credits
Made by gAmb1t. The game Saintly Corruption and its art belong to its creator. Ideas learned from Gallery Motion, Raise Arms (Code), OrgasmDebuffMod, zlzk's gallery unlocker and SCModStore (0pt1mist).
