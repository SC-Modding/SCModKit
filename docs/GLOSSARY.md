# Glossary

Words the guides use, in plain terms.

**Mod**: a folder in the game's `mods` folder that changes the game. Players switch mods on and off in the game's Modifications menu.

**Mod id**: your mod's folder name, like `SecondWind`. Latin letters, digits, `_` and `-`, no spaces. The kit and other mods know your mod by it.

**mod.json**: a small file in every mod: its id, name, version and author, the game versions it's made for, and the mods it needs (`needs`, by their id). The game reads its name, author and version for the Modifications menu; SC Mod Kit and SCModStore read the rest. SC Mod Studio writes it for you.

**scmk.json**: the file SC Mod Kit reads for a mod without code: its settings, pictures, texts, numbers and rules. See [Numbers and rules](nocode/NUMBERS_AND_RULES.md).

**JSON**: the way `mod.json` and `scmk.json` are written. Names and texts go in "double quotes", a list is `[ ... ]`, a group is `{ ... }`, and a comma goes between two entries (never after the last one). `true` and `false` are yes and no. The kit tells you the line of a mistake.

**Path**: where a file is, folders separated by `/`: `images/scenes/battle/attack_0_25.png`. Letters' case matters.

**Setting**: a switch, slider or choice on your mod's page in the kit window. Players change it; your rules read it. Each has a **name** (like `secondwind_on`) that you start with your mod's id, so it never clashes with another mod's.

**Rule**: "when X happens, change Y", in `scmk.json`. For example: when she has an orgasm, add 100 to her stamina.

**Event**: a moment in the game a rule or a coded mod can react to: a new day, the start or end of a battle, an orgasm, a loaded save.

**Status**: something the heroine has for a while, like being aroused or exhausted. Each has a **key** (a short name like `orgasm`). The game index lists them.

**Game index**: a list of what your copy of the game has (numbers, statuses, skills, labels, screens), made by `tools/scmk_game_index.py`. Keep it for yourself.

**Number** (of the game): a value the game uses everywhere, written in CAPITALS, like `LEWD_ANIMATION_PAUSE`. A data mod can give it a new value.

**Kit window**: SC Mod Kit's options window: Modifications, pick a mod, **Options**.

**Log**: a text file where a mod writes what it did and what went wrong: `mod_logs/<id>.txt` in the game folder. The first place to look when something doesn't work.

**Restart**: quitting and starting the game again. Some changes (pictures, numbers) only show after one.

**Rig**: a picture that moves because bones bend it, drawn by the graphics card. SC Motion's scenes are rigs; you make one in SC Mod Studio's **Rigs** section ([tutorial 8](tutorials/08_FIRST_RIG.md)).

**Bone**: a point a rig's picture turns or slides around (a hip, a shoulder). Bones hang from each other: moving one moves the ones below it.

**Weights**: how much each bone pulls on each part of the picture. In SC Mod Studio you set them with **reach circles**: the parts inside a bone's circle follow that bone.

**Rig scene**: a rig put on a scene of the game: which of the game's pictures it bends, how, and when. It's written in a **scene.json** next to the rig's files; SC Motion plays its own and yours ([tutorial 10](tutorials/10_RIG_A_GAME_SCENE.md)).

**scene.json**: the file that makes a rig a rig scene. Every key: [Rig files](code/RIG_FORMAT.md#scenejson).

**New scene**: a whole new sex event from a mod, made of the game's pictures by reference: its own gallery card, and bandits (or others) can pick it in a fight ([tutorial 9](tutorials/09_NEW_SCENE.md)).

---

For coded mods:

**Ren'Py**: the engine the game is made with. Its scripts are `.rpy` files; it compiles them to `.rpyc`.

**Python**: the programming language Ren'Py code is written in. Lines inside `init python:` are Python.

**Indentation**: the spaces at the start of a line. In Python they say what belongs to what, so they must line up exactly. Use spaces, not tabs, 4 per level.

**init / init priority**: code that runs once while the game starts, before the main menu. `init 10 python:` runs after `init -900` (where the kit gets ready). Your mod uses `init 10`.

**Store**: the place where the game's names live (`hero`, `game`, `config` ...). Every mod shares it, which is why your names start with your prefix.

**Hook**: your function wrapped around one of the game's, so it runs every time the game calls it. See [Hooks](code/HOOKS.md).

**Handle**: what `scmk.register(...)` gives you, like `MYMOD`. You call the kit through it: `MYMOD.log(...)`, `MYMOD.on(...)`.

**Screen**: a Ren'Py window or overlay (a menu, the battle buttons). See [Screens](code/SCREENS.md).

**Persistent**: data kept across all playthroughs (settings). **Save data**: kept in one save file (`MYMOD.save_set`).

**Displayable**: anything Ren'Py can draw: a picture, a text, a screen.
