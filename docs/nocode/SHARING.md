# Sharing your mod

## Before you share
- **Test it** with a new game and with a save, and with the popular mods switched on too.
- **Check it**: the Mod Maker's **Check**, or your log (`mod_logs/<id>.txt`) after a start of the game.
- **Write README.txt**: the first lines are what players read in Modifications and on your page. Say what it does, that it needs SC Mod Kit, and which game version you tested.
- **Raise the version** in `mod.json` (`0.1.0`, then `0.1.1` for a fix, `0.2.0` for something new).
- Read the rules of the road in [WHY.md](../WHY.md): credit the game's creator, ask before sharing edits of their art, never share paid content.

## The zip
Players unzip it into the game's `mods` folder, so the zip holds one folder, your mod's:

```
QuickFights-0.1.0.zip
  QuickFights/
    mod.json
    README.txt
    scmk.json
```

The desktop Mod Maker's **Make the zip** does exactly this. By hand: right-click your mod's folder > Send to > Compressed (zipped) folder.

## Where
Where the game's community shares mods: its Discord, and SCModStore's catalog (ask 0pt1mist). Say in your post:
- it needs **SC Mod Kit**, with a link;
- the game version you tested;
- how to install (unzip into `mods`, tick it and SC Mod Kit in Modifications, Apply and Restart).

## After a game update
Your pictures, numbers and texts may have changed in the game. Test again; then raise `"game"` in `scmk.json`. Coders can compare two game versions with `tools/scmk_update_check.py`.
