# SC Mod Kit

Shared tools for Saintly Corruption mods: one settings window, keys that don't clash, hooks that chain, logs, an error guard, file, text and content helpers.

**Why it exists:** [docs/WHY.md](docs/WHY.md). In short, it's here to help the game grow without working against its creator.

## In this repo
- `SCModKit/`: the mod players install (`mods\SCModKit`)
- `docs/`:
  - [WHY](docs/WHY.md): why the kit exists
  - [Tutorial](docs/TUTORIAL.md): your first mod, step by step
  - [Getting started](docs/GETTING_STARTED.md)
  - [API](docs/API.md), [Recipes](docs/RECIPES.md)
  - [Game reference](docs/GAME_REFERENCE.md): the game's code for modders
  - [Troubleshooting](docs/TROUBLESHOOTING.md)
  - [Versioning](docs/VERSIONING.md)
  - [For players](docs/PLAYERS.md)
- `template/`: starter mods that run as installed: `MyMod`, `MyPictures`, `MyTweak`, `MyTranslation`, `MyAddon`
- `examples/`: `BalanceTweak` (sliders and a hook), `PictureSwap` (a picture-only mod), `SecondWind` (the tutorial's mod)
- `tests/test_kit.py`: the kit's self-tests, without the game (`python -I tests/test_kit.py`)
- `tools/`:
  - `scmk_new.py`: make your mod from a template, every name renamed
  - `scmk_pack.py`: archives and the content lock
  - `scmk_release.ps1`: tag and zip from git
  - `scmk_test/`: run the real game with your mod in a throwaway copy
  - `scmk_update_check.py`: what a new game version changed that your mod uses

## Status
0.1.0: the core, the template, examples, docs and tools. Gallery Motion 1.3.0 runs on it. Next: Battle Motion and game helpers (skills, statuses, scenes).

## Credits
Made by gAmb1t. The game Saintly Corruption and its art belong to its creator. Ideas learned from Gallery Motion, Raise Arms (Code), OrgasmDebuffMod, zlzk's gallery unlocker and SCModStore (0pt1mist).
