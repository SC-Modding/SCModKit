# SC Mod Kit for players

Install it first. On its own it makes the game nicer to play: help when a mod has an error, autosaves, quick save and load keys, faster starts and more memory for pictures. And it's what many mods are built on, like Gallery Motion.

## Install
1. Unzip so you have `mods\SCModKit\mod.json`. The `mods` folder is next to the game's exe; create it if it isn't there.
2. In the game: Modifications, tick **SC Mod Kit** (and the mods that need it), then **Apply and Restart**.

Needs game 0.15 or newer, on PC. The game loads no mods on Android.

## The options window
Modifications, pick **SC Mod Kit** (or a mod built on it), press **Options**. Or press the key a mod gives (Gallery Motion: F8).
- **Game**: the kit's own options, below.
- One tab per mod built on the kit. It starts with the mod's version, author and what it does.
- Point the mouse at a setting to see what it does, at the bottom of the window.
- **Restart now** restarts the game for changes that need it.
- **Reset to defaults** puts that tab's settings back.

## The Game page

**Safety**
- **Crash help** (on): when a mod has an error, a plain window says which mod, and you choose: **Keep playing** (skips the step that failed), **Turn the mod off and restart**, or **Show the full error** (to send to the mod's author). Errors in the game itself still show the game's usual error screen.
- **Save first when an error comes** (on): a "Crash save" is made before that window, so you lose nothing.

**Saving** (normal difficulty only: the game has no saves on hard, on purpose, and the kit keeps it that way)
- **Autosave on the map** (on): each time you're back on the map, between events and battles. **Autosaves kept**: how many (the oldest is replaced).
- **Autosave when you leave** (on): when you go to the main menu or quit.
- **Quick save F5, quick load F6.** Change the keys on the Keys page.
- Your autosaves, quick saves and the crash save: the **Autosaves** button on the Load screen, or the button on this page.

**Speed** (off at first)
- **Click to go on from the start warning**: the warning still shows; a click goes on instead of waiting 10 seconds.
- **Long pauses**: the pauses you can't click through, mostly in battle, down to 25%.

**Performance**
- **Picture memory**: Normal, More, Most. More memory means fewer stops while pictures load. Most needs 8 GB of RAM or more. After a restart.
- **Load ahead**: gets the next pictures ready sooner. After a restart.
- **Frame rate**, **Power saving**: lower rates save power on laptops.

**Making mods**
- **I make mods** (off): adds the Make mods tab, for making mods without code. See the modder download's `docs/START_HERE.md`.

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
If a mod has something to tell you (a missing file, an older game version, a mistake in its settings file), a list shows on the main menu. Close it, or open the mods window for more.

## "… switched off" notice
A mod hit an error and the kit turned it, or a part of it, off, so the game keeps running. Everything else still works. Tell that mod's author and send its log (below).

## Reporting a bug
Send to the mod's author:
- what you were doing;
- the files in the `mod_logs` folder (in the game folder);
- `traceback.txt` if the game showed an error (or "Show the full error" in the crash window, then Copy).

Gallery Motion's log is `gm_log.txt` in the game folder.
