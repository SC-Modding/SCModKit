# SC Mod Kit for players

Install it first. On its own it adds a few extra comforts: help when a mod has an error, autosaves, quick save and load keys, faster starts and more memory for pictures. And it's what many mods are built on, like Gallery Motion.

## Install
1. Download `SCModKit-<version>.zip` from [Releases](https://github.com/SC-Modding/SCModKit/releases) (not the `-modder` one, and not "Source code"). Unzip it so you have `mods\SCModKit\mod.json`. The `mods` folder is next to the game's exe; create it if it isn't there.
2. In the game: Modifications, tick **SC Mod Kit** (and the mods that need it), then **Apply and Restart**.

Needs game 0.15 or newer, on PC. The game loads no mods on Android.

## Updating
Unzip the new `SCModKit-<version>.zip` over the old `mods\SCModKit` folder (a 0.9 test build too). Nothing was renamed or removed, so nothing needs deleting, and your settings and saves are kept. A mod built on the kit says in its own README how it updates (SC Motion: replace its whole folder).

## The options window
Modifications, pick **SC Mod Kit** (or a mod built on it), press **Options**. Or press the key a mod gives (Gallery Motion: F8).
- **Game**: the kit's own options, below.
- One tab per mod built on the kit. It starts with the mod's version, author and what it does.
- Point the mouse at a setting to see what it does, at the bottom of the window.
- **Restart now** restarts the game for changes that need it.
- **Reset to defaults** puts that tab's settings back.

## The Game page

**Safety**
- **Crash help** (on): when a mod has an error, a plain window says which mod, and you choose: **Keep playing** (skips the step that failed), **Turn the mod off and restart**, or **Show the full error** (to send to the mod's author). Errors in the game itself get "The game had a problem": a bug report for the game's creator, then keep playing.
- **Bug reports** ("When the game itself has an error": Ask me / Make a report by itself / No reports): bug reports for the game's creator, made by the kit: when the game itself has an error (it asks first, or makes them by itself, or never), or when you press Shift + F12 (a short form, mostly filled in: you only write what looks wrong, about the game or a mod). One text file with what happened, how to make it happen again (your last steps), what was on screen (its texts and picture names), the game version and the mods that are on. If something other than the game may cause it (a mod that changes a picture on screen or the game's numbers, a save from an older version), the report says so at the top, so it reaches the right person. The same error makes one report a session, and Shift + F12 needs a few words from you. No screenshots. Nothing is sent: you send the file. Send it in the game's bug report channel.
- **Save first when an error comes** (on): a "Crash save" is made before that window, so you lose nothing.

**Saving** (normal difficulty only: the game has no saves on hard, on purpose, and the kit keeps it that way)
- **Autosave on the map and after sleeping** (on): each time you're back on the map, between events and battles, and on the daily report after sleeping. **Autosaves kept**: how many (the oldest is replaced).
- **Autosave when you leave** (on): when you go to the main menu or quit.
- **Quick save F5, quick load F6.** Change the keys on the Keys page.
- Your autosaves, quick saves and the crash save are in the game's own **Load Game** list, named **Autosave**, **Quick save** and **Crash save**. A new autosave takes an empty slot, or replaces the oldest autosave; your own saves are never written over. Rename one (the quill) and it's yours: the kit won't replace it.
- **A save made with other mods** is marked **Mods changed** before its date in the Save and Load lists: a mod it was made with isn't installed now, is switched off, or is an older version now. Loading it tells you which, with **Load anyway** (it loads as it is: it may not load, or what those mods added may be gone) and **Cancel**. Nothing in the save changes. A mod added since, or a newer version, doesn't count. Saves from before SC Mod Kit 0.9.23 have no record of their mods and load as before.

**Mod sets** (on the Game page, under Saving; not on phones)
- **Save the mods on now as a set...** keeps which mods are on and the settings of every mod on the kit (not the kit's own Game page: that's about your PC) under a name you give. A set with the same name is replaced.
- **Switch** asks first, then the game restarts with that set's mods and their settings, like the game's own Modifications menu. A mod of the set that isn't installed stays off, and the question names it. The kit itself stays on, and so does SCModStore if it's on.
- **on now** shows next to the set whose mods and settings are the ones you have now. **Delete** asks first, then removes the set (your mods and settings stay as they are).
- The sets are kept in one file, `mods/mod_sets.json`, beside the game's own list of enabled mods. If that file can't be read, the next save keeps the old one aside as `mod_sets.broken-<date>.json` and starts a new one.

**Speed** (off at first)
- **Click to go on from the start warning**: the warning still shows; a click goes on instead of waiting 10 seconds.
- **Long pauses**: the pauses you can't click through, mostly in battle, down to 25%.

**Performance**
- **Animation quality**: how finely scenes on a skeleton (SC Motion's) are drawn: Light, Medium, High, Ultra, Extreme, or **Auto**, the default. Auto measures this PC the first time such a scene plays (a notice, "Finding the best animation quality for this PC...", shows for about 15 seconds) and keeps the best that stays smooth, per graphics card and screen; if the game stays slow later, it lowers it for the session. **Measure again** starts over (after a new graphics card or driver).
- **Picture memory**: Normal (Ren'Py's own 400 MB), Auto, More (800 MB), Most (1200 MB). More memory means fewer stops while pictures load. **Auto** picks for this PC's memory: under 8 GB Normal, 8 GB More, 16 GB Most. After a restart.
- **Load ahead**: gets the next pictures ready sooner. After a restart.
- **Get places ready on the map** (off): while the map is open, the places' pictures load in the background, as many as half of picture memory holds. Meant for slow disks; on a fast PC it makes no difference.
- **Lighter map stars** (on): the map's 50 moving stars move the same way, but are drawn 60 times a second instead of as often as the PC can. Without it, the map kept a whole CPU core busy on a fast PC; with it, about 45%. Switch it off to see the game's own.
- **Frame rate**, **Power saving**: lower rates save power on laptops. 60 or 30 also limits how often the game's animations are redrawn.
- **How the game runs now**: your graphics card, how full picture memory is, how much of one CPU core the game uses, and how often the game stopped for more than 0.15 s this session. Bug reports carry the same line, so the creator can see the PC.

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

A problem with SC Mod Kit itself: [open an issue](https://github.com/SC-Modding/SCModKit/issues) with the same files.
