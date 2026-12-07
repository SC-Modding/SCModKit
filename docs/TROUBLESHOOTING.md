# Troubleshooting (for modders)

Your mod's log is `mod_logs/<YourId>.txt` in the game folder. The kit's own is `mod_logs/SCModKit.txt`. Look there first: every warning, error, rule and hook is written down.

The first parts are for every mod; the later ones for coded mods.

## "its settings file (scmk.json) has a mistake"
Your log has the mistake in plain words, with its line:
- **"a comma is missing"**: between two entries, after the line it names (or the one before).
- **"a name must be in double quotes, or there is one comma too many"**: look for a comma right before a `}` or `]`.
- **"a value is missing or not valid"**: texts need "double quotes"; yes and no are `true` and `false`.
- **"... is not a setting of this file"**: a rule's `"if"` or `"$name"` names a setting your `"settings"` doesn't have. Check the spelling.
- **"... goes in mod.json"**: `name`, `author` and `version` belong in `mod.json`.

The **Check** of the Mod Maker in the game, or of SC Mod Studio on the desktop, shows the same without starting the game.

## My rule does nothing
- **Its switch is off**: the rule's `"if"` names a switch; is it on, on your page?
- **The event didn't happen**: `orgasm` is the heroine's; `battle_end` with `"won": true` only counts wins.
- **Switched off after an error**: your log says "ERROR in rule_2 ..." with why, for example a name the game doesn't have ("there is nothing named ..."). Check the name in your game index.
- **The value is too small to see**: the game keeps resources between 0 and their maximum.

## My numbers change nothing
- They're set when the game starts: restart after changing them, and check the switch (`"numbers": {"switch": ...}`) is on.
- Your log lists each number it changed, with the old value. "the game has no ..." means a wrong name.
- Some numbers are only read once while the game starts, or copied into other values early; changing those does nothing. Try another one.

## My mod doesn't load at all
- **Wrong folder depth:** the folder must be `mods/<YourMod>/mod.json`, not one folder deeper.
- **Not ticked:** tick it in Modifications and press Apply and Restart. Check `mods/enabled.json` lists it.
- **Wrong platform:** on Android the game loads no mods.
- **The kit is missing:** it must be ticked too. Without it the template's check shows "needs SC Mod Kit".

## The kit's crash window names my mod
The error happened while your mod's code was running. "Show the full error" (or `traceback.txt`) has the file and line. It may still be the game's code your mod called with something unexpected; the traceback shows the whole way.

## The game crashes at start with a NameError or AttributeError
- **Name clash:** you named something like a name the game or Ren'Py already uses (`_p`, `hero`, `game`, `config`, `style`, `translation`…). Everything in `init python` shares one namespace. Use your prefix (`mymod_...`).
- **Kit used too early:** you used `scmk` before init -899. The kit runs at -900, so use `init 10 python:` like the template.
- **Code outside the guard:** code that may fail belongs in `@MYMOD.init` (switches only your mod off). Plain `init python` code that raises stops the whole game.

## "hero is not defined" (or `game`, `event_manager`)
They're made when a game starts, not at init or on the main menu (see [How a mod loads](code/LIFECYCLE.md)). Use them only during play, or check `scmk.game.in_game()`.

## isinstance(x, dict) is False for a dict
In Ren'Py code, `dict` and `list` are Ren'Py's own versions (they follow rollback), so a plain dict from `json.loads` isn't one of them. Check against Python's own: `import builtins` and `isinstance(x, builtins.dict)` covers both.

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
- **Not a game method:** a hook only works on a function the game calls. Check the name in [GAME_REFERENCE.md](code/GAME_REFERENCE.md), your game index, and the game's code.
- **It raised:** "a part of it stopped working" means your function raised. The kit called the game's version instead. The traceback is in your log.
- **No event for it?** Maybe there is: [Events](code/EVENTS.md).
- **Wrong owner:** for a method the heroine inherits (like `apply_status`), hook the class the game uses (`Hero`). The kit finds it through the base class.

## A setting doesn't change anything
- **Read only once:** if you read it at start-up, it needs a restart. Read it with `MYMOD.get(...)` when you use it, and mark it `at_once=True`.
- **Wrong key:** the key in `page.toggle("...")` and in `MYMOD.get("...")` must be the same.

## SCModStore shows "Logic patch warning" lines
It marks every assignment inside `init python` in every mod, so almost every mod with code gets them. It's not an error and doesn't mean your mod conflicts with another.

## After a game update, the kit's log says "game screen ... not found (the game changed?)"
The kit keeps every name of the game's it relies on in one file, `scmk_10_gamemap.rpy`, and checks them when the game starts. A missing one means the game renamed or removed it: the part named after "won't work" stops, the rest of the kit carries on, and bug reports say so. It is the kit's to fix, not your mod's. Before a game update reaches players, `python -I tools/scmk_update_check.py --old <old game> --new <new game> --mod mods/SCModKit --mod <your mod>` lists what the kit and your mod use that changed.

## A player's save broke after removing my mod
Don't store objects of your own classes on `hero`, `game` or other saved objects. Store plain values, use `MYMOD.save_set`, or `persistent` (see [GAME_REFERENCE.md](code/GAME_REFERENCE.md)).

## A player's save says "Mods changed"
Since 0.9.23 every save records the mods that were on ([A save's mods](code/SAVE_RECORD.md)). The mark means one of them isn't installed now, is switched off, or is older now; loading it lists which, with Load anyway and Cancel. If your mod is the one named, the player removed or downgraded it: Load anyway loads the save as it is. Your mod's `mod.json` `"id"` is how it's known across folder names, so keep it the same between versions.

## A converted mod's texts stay in English in another language
Since 0.9.25 the converter puts your mod's plain texts in `translation/en/mod_<id>.json` in the copy ([Moving your mod onto the kit](code/CONVERT.md)), and a translation goes in `translation/<lang>/mod_<id>.json` with the same keys. The game reads the other languages only when the `en` file is there too, with the same name: keep it next to your mod, and if you change your mod's id, rename both. A text missing from a language shows in English, never as its key.

## Switching a mod set didn't change the mods
Since 0.9.24 the kit switches a set through the game's own apply (or SCModStore's, which replaces it), so the game's
checks, or the store's, run first. When they refuse, the game doesn't restart, the kit puts the set's settings back and
says so ("The mods weren't switched..."). With SCModStore that is usually two mods with the same label: the store
shows which. The kit's log, `mod_logs/SCModKit.txt`, has a "mod sets:" line for each step. If your mod's settings
didn't come back after a switch, check the keys on your settings page: for a mod that's on, a set writes only keys
its page declares, with a value its row can take; for a mod it switches on, it writes its keys and checks them at the
next start, when a key no page declares, or a value its row can't take, goes back ([Mod sets](code/MOD_SETS.md)).

## Testing
- **Lint doesn't check mods:** Ren'Py's lint loads no mods. Use `tools/scmk_test/scmk_test.py`.
- **Saves and settings leak between test runs:** persistent data is kept in two places (the savedir and `game/saves`). The test runner clears both unless `--keep-saves`.
