# 1. A tour for players

What SC Mod Kit does for you as a player, in ten minutes. No modding here.

## Install it
1. Download `SCModKit-<version>-wip.zip` from [Releases](https://github.com/SC-Modding/SCModKit/releases) (not the `-modder` one) and unzip it into the game's `mods` folder, so you have `mods\SCModKit\mod.json`. The `mods` folder is next to the game's `.exe`; make it if it isn't there.
2. Start the game. **Modifications** (main menu), tick **SC Mod Kit**, then **Apply and Restart**.

Needs game 0.15 or newer, on PC. The game loads no mods on Android.

## Open its options
In **Modifications**, click **SC Mod Kit** in the list. Its **Options** button is under the list, next to "Enabled":

![SC Mod Kit picked in Modifications, with the Options button](../img/tutorials/t01_modmenu.jpg)

Every mod built on the kit has this button. (Gallery Motion's window also opens with F8.)

## The Game page
The first page is the kit's own: a few extra comforts, each with its own switch. Point the mouse at a row to read what it does, at the bottom of the window.

![The Game page](../img/tutorials/t01_game.jpg)

**Safety**
- **Crash help** (on): when a mod has an error, a plain window says which one, instead of Ren'Py's wall of code.
- **Save first when an error comes** (on): you lose nothing.

**Saving**: only on normal difficulty. The game has no saves on hard on purpose, and the kit keeps it that way.
- **Autosave on the map and after sleeping** (on): each time you're back on the map, between events and battles, and on the daily report after sleeping.
- **Autosaves kept**: how many, the oldest is replaced.
- **Autosave when you leave** (on): when you go to the main menu or quit.
- **Quick save F5, quick load F6.**

**Speed** (off at first)
- **Click to go on from the start warning**: the warning still shows, a click skips the 10-second wait.
- **Long pauses**: the pauses you can't click through, mostly in battle, down to 25%.

**Performance**
- **Picture memory**: *Auto* picks for your PC's memory (8 GB: More, 16 GB: Most), or choose *More* or *Most* yourself if pictures load slowly. After a restart.
- **Lighter map stars** (on): the map's moving stars look the same but no longer keep a whole CPU core busy.
- **Get places ready on the map** (off): for slow disks.
- **Frame rate** and **Power saving**: lower is kinder to laptop batteries.
- At the bottom, **how the game runs now**: your graphics card, picture memory in use, CPU use, and the stops over 0.15 s. Bug reports carry the same line.

Changes marked "at once" work right away; the others after **Restart now**.

## Try the autosaves
1. Start a game on **normal** difficulty and play until you're on the map. An autosave is made.
2. Press **F5**: "Quick save done."
3. Open the game's menu, **Load Game**. They're in the game's own list, named **Autosave** and **Quick save**, with their picture, day and stats:

![Autosaves and a quick save in the game's Load list](../img/tutorials/t01_load.jpg)

- A new autosave takes an empty slot. Once there are as many as **Autosaves kept**, it replaces the oldest autosave.
- Your own saves are never written over. Rename an autosave (the quill) and it's yours: the kit won't replace it.
- F6 loads the quick save from anywhere, even the main menu.

## If a mod breaks
When a mod has an error, you see this instead of a crash:

![The crash help window](../img/tutorials/t01_crash.jpg)

- **Keep playing**: skips what went wrong. Usually that's all you need.
- **Turn the mod off and restart**: if it keeps happening. The mod is unticked in Modifications for you.
- **Show the full error**: Ren'Py's error screen, for the mod's author (it can copy the text).

Your game was saved first: **Crash save**, in the Load list.

## If the game itself breaks: a bug report
When the error is in the game, not in a mod, the window says **The game had a problem**. **Make a bug report**, and the kit writes it for you, nothing to fill in and no screenshots. One text file in the game folder's `bug_reports`:
- first, what the creator needs to fix it: what happened (the error), where in the game, and short steps to make it happen again (from your new game or loaded save, the buttons you clicked and what they opened);
- if something other than the game may cause it (a mod that changes a picture on screen or the game's numbers, a save from an older version), a "Check first" list says so, so the right person gets it;
- below a line, the details, only if they need them: what was on screen, written out (every text shown and the names of the pictures; a picture the game can't find is marked missing), the versions, the full error, and any errors in the mods' logs.

Then **Keep playing**. Send the file to the game's creator in the game's bug report channel: it helps them fix it.

Something wrong that isn't an error (a picture missing, a button that does nothing)? Press **Shift + F12** where it shows. A short form opens, mostly filled in: **About** (the game, or the mod whose window is open), **How you got here** (your last clicks, which you can change), and what's on screen is added by itself. You only write **What looks wrong?**, then **Make the report**.

On the Game page, **When the game itself has an error**: *Ask me* (the default), *Make a report by itself*, or *No reports*. Your last steps are only kept in memory, and the kit never sends anything: you choose to send the file.

## Keys
The **Keys** tab lists every key mods use. If two mods want the same key, the second one waits until you give it another: click **Change** and press a key.

![The Keys tab](../img/tutorials/t01_keys.jpg)

## Mods tab, notices, logs
- **Mods** tab: which mods run, their versions, and any warning in plain words.
- When a mod has something to tell you (a missing file, made for another game version), a list shows on the main menu.
- Reporting a bug: send the mod's author the `mod_logs` folder (in the game folder) and say what you were doing.

That's the player side. More: [For players](../PLAYERS.md). Curious about making mods? [Tutorial 2](02_PICTURE_PACK.md) needs no code.
