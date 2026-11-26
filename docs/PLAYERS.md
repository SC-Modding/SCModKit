# SC Mod Kit for players

SC Mod Kit is a helper mod. Some mods need it, like Gallery Motion. On its own it changes nothing in the game.

## Install
1. Unzip so you have `mods\SCModKit\mod.json`. The `mods` folder is next to the game's exe; create it if it isn't there.
2. In the game: Modifications, tick **SC Mod Kit** (and the mods that need it), then **Apply and Restart**.

Needs game 0.15 or newer, on PC. The game loads no mods on Android.

## The options window
- Pick a mod in Modifications and press **Options**, or press the key the mod gives (Gallery Motion: F8).
- Every mod built on the kit has its own page on the left. It starts with the mod's version, author and what it does.
- Point the mouse at a setting to see what it does, at the bottom of the window.
- **Restart now** restarts the game for changes that need it. Changes marked "at once" work right away.
- **Reset to defaults** puts that mod's settings back.

## Keys page
Every key mods use, and which mod uses it.
- If two mods want the same key, the second one gets none and says "taken by …". Click **Change** and press another key.
- **Default** puts a key back. Delete or Backspace removes it.
- **Clashes only** shows just the keys with a problem.

## Mods page
- Which mods run on the kit, their versions, and any warnings in plain words.
- Other enabled mods.
- **Details for mod authors** (off at first): technical notes a mod's author may ask you for. You don't need them to play.

## Notices at start
If a mod has something to tell you (a missing file, an older game version), a list shows on the main menu. Close it, or open the mods window for more.

## "… switched off" notice
A mod hit an error and the kit turned it off, so the game keeps running. Everything else still works. Tell that mod's author and send its log (below).

## Reporting a bug
Send to the mod's author:
- what you were doing;
- the files in the `mod_logs` folder (in the game folder);
- `traceback.txt` if the game showed an error.

Gallery Motion's log is `gm_log.txt` in the game folder.
