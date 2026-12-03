# Why SC Mod Kit

**SC Mod Kit exists to help Saintly Corruption grow.** More good mods mean more reasons to play the game and to support its creator. The kit makes those mods easier to write, safer to run together, and longer lived, without ever working against the game or the person who makes it.

A modder asks for a feature, on Discord or as an issue, and says which mods need it. The kit's maintainer decides whether it goes into the kit, using the aims below. A feature only one mod needs stays in that mod.

## The aims

### 1. Lower the barrier
Someone with a good idea shouldn't have to learn Ren'Py's internals and the game's code before they can try it, or learn to code at all. Pictures, texts, numbers and simple rules ("after an orgasm, she gets stamina back") need only a small text file, or a few clicks in the Mod Maker or SC Mod Studio. For coders, the template runs as soon as it's installed, events say when things happen, and a recipe shows each common task. A first mod should take an evening, not a week.

### 2. Mods that get along
Players want to run several mods at once. Today two mods can patch the same function, take the same key, or ship a file with the same name, and one of them quietly stops working. Nobody knows why. The kit gives mods shared ways to do these things:
- hooks that chain instead of overwriting each other;
- keys that report clashes and can be rebound;
- one settings window with a page per mod.

When something does go wrong, the kit says which mod and what happened.

### 3. Make the game better to play
The kit is worth installing on its own: help when a mod has an error, autosaves, quick save and load, faster starts. Players who install it first make every mod built on it easier to try.

### 4. Survive game updates
Every game update can break mods. The kit checks game versions, reports what a mod expected but didn't find, and comes with a tool that compares two game builds. The community's work shouldn't be lost with each update.

### 5. Respect the creator
The game, its story and its art belong to its creator. The kit encourages credit, and asking permission before using the creator's art. It keeps the game's design: no saves on hard difficulty, the start warning always shown.

A mod built on the kit should make people want to support the game, never give them a reason not to.

### 6. Open and shared
The kit is free to use and build on ([MIT license](../LICENSE)). It works alongside SCModStore (load order, conflict checks, downloads) instead of duplicating it, and it credits the mods it learned from.

## Rules of the road for modders
1. **Credit** the game's creator. For anyone else whose work you build on, follow what they ask: some require credit, others say it's appreciated but not required.
2. **Ask permission** before shipping edits of the creator's art, and respect the answer.
3. **Never repost paid content.** Gate it, so it only works for players who have it.
4. **Keep your files under your own folder** (`assets/<YourMod>/...`). All mods share one file space, and the same name in two mods collides.
5. **Use the kit's hooks, keys and settings** instead of replacing game functions directly, so other mods keep working.
6. **Test with the popular mods enabled**, not only on a clean game.
7. **Say what game version you tested on**, and update or mark your mod when the game updates.

## What the kit is not
- Not a mod manager. Use SCModStore for load order, installing and conflicts between files.
- Not a way to change the game's own files. Everything works through the game's Modifications menu.
- Not a cheat or unlock tool for paid content.
