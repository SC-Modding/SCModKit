# Troubleshooting (for modders)

Your mod's log is `mod_logs/<YourId>.txt` in the game folder. The kit's own is `mod_logs/SCModKit.txt`. Look there first: every warning, error and hook is written down.

## My mod doesn't load at all
- **Wrong folder depth:** the folder must be `mods/<YourMod>/mod.json`, not one folder deeper.
- **Not ticked:** tick it in Modifications and press Apply and Restart. Check `mods/enabled.json` lists it.
- **Wrong platform:** on Android the game loads no mods.
- **The kit is missing:** it must be ticked too. Without it the template's check shows "needs SC Mod Kit".

## The game crashes at start with a NameError or AttributeError
- **Name clash:** you named something like a name the game or Ren'Py already uses (`_p`, `hero`, `game`, `config`, `style`, `translation`…). Everything in `init python` shares one namespace. Use your prefix (`mymod_...`).
- **Kit used too early:** you used `scmk` before init -899. The kit runs at -900, so use `init 10 python:` like the template.
- **Code outside the guard:** code that may fail belongs in `@MYMOD.init` (switches only your mod off). Plain `init python` code that raises stops the whole game.

## "hero is not defined" (or `game`, `event_manager`)
They're made when a game starts, not at init or on the main menu (see GAME_REFERENCE.md). Use them only during play, or check `"hero" in globals()`.

## My changes don't show
- **Stale compiled files:** delete your mod's `.rpyc` files, then restart the game (not just reload).
- **Code inside an `.rpa`:** Ren'Py doesn't run `.rpy` from inside an `.rpa`, only `.rpyc`. Keep scripts loose, or compile them first.
- **Old value saved:** a setting is saved in `persistent`, so the old value wins over a new `default=`. Use Reset on your page, or delete the game's persistent data.

## My picture doesn't replace the game's
- **Path or case differs:** the path must be exactly the game's (`images/scenes/battle/attack_0_25.png`), letters' case included.
- **Another mod wins:** a mod that replaces the same file and loads earlier takes it. SCModStore shows file conflicts and the load order.
- **Wrong format:** a `.webp` doesn't replace a `.png`. Keep the game's file type.

## My key does nothing
Open the kit window (Options in Modifications) and look at the **Keys** page:
- "taken by" another mod: pick another key.
- "no key set": the player removed it.
- "also used by" a game key: change it.

## My hook isn't called, or is "switched off"
- **Not a game method:** a hook only works on a function the game calls. Check the name in `GAME_REFERENCE.md`, and in the game's code.
- **It raised:** "its change to X failed and is switched off" means your function raised before calling `original`. The kit called the game's version instead. The traceback is in your log.
- **Wrong owner:** for a method the heroine inherits (like `apply_status`), hook the class the game uses (`Hero`). The kit finds it through the base class.

## A setting doesn't change anything
- **Read only once:** if you read it at start-up, it needs a restart. Read it with `MYMOD.get(...)` when you use it, and mark it `at_once=True`.
- **Wrong key:** the key in `page.toggle("...")` and in `MYMOD.get("...")` must be the same.

## SCModStore shows "Logic patch warning" lines
It marks every assignment inside `init python` in every mod, so almost every mod with code gets them. It's not an error and doesn't mean your mod conflicts with another.

## A player's save broke after removing my mod
Don't store objects of your own classes on `hero`, `game` or other saved objects. Store plain values, or use `persistent` (see GAME_REFERENCE.md).

## Testing
- **Lint doesn't check mods:** Ren'Py's lint loads no mods. Use `tools/scmk_test/scmk_test.py`.
- **Saves and settings leak between test runs:** persistent data is kept in two places (the savedir and `game/saves`). The test runner clears both unless `--keep-saves`.
