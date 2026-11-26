# Pictures

Two ways to replace the game's pictures, both without code.

## 1. Same path: always on

The game looks for its pictures in your mod's folder too. Put your picture at the same path as the game's, and it's used instead:

```
mods/MyPics/
  mod.json                                  {"name": "My Pics", "author": "you", "version": "1.0"}
  README.txt
  images/scenes/battle/attack_0_25.png      your picture, same name, same size, same file type
```

This works even without SC Mod Kit. With the kit, add a small `scmk.json` so players get a warning when the game updates (your pictures may no longer fit):

```json
{"game": "==0.15"}
```

See `examples/PictureSwap`.

## 2. With an on/off switch

Players switch your pack on and off on its page, without unticking the mod. Keep your pictures under `assets/<your id>/images/`, at the same path below that as the game's:

```
mods/MyPack/
  mod.json
  README.txt
  scmk.json
  assets/MyPack/images/scenes/battle/attack_0_25.png     replaces images/scenes/battle/attack_0_25.png
```

```json
{
  "game": "==0.15",
  "settings": [
    {"toggle": "mypack_on", "label": "Use my pictures", "default": true, "at_once": false,
     "tip": "Turns the whole pack on or off. Applies after a restart."}
  ],
  "pictures": {"switch": "mypack_on"}
}
```

- `"pictures": true` swaps them always; `{"switch": "name"}` only while that switch is on.
- `"folder"` (optional): another folder than `images`, like `{"folder": "gui"}` for `assets/MyPack/gui/...`.
- The switch applies after a restart: pictures already loaded keep their look until then.

Make it in one step: the template `NoCodePictures`, or the Mod Maker's "Pictures" kind.

## Finding the picture to replace

The in-game picture finder: SC Mod Kit's Options, Game page, switch on **I make mods**. While playing, where the picture is on screen, press **F7** (change the key on the Keys page). The **Make mods** tab lists the files of every picture on screen. **Copy to my mod** puts the game's picture in your mod, at the right place, ready to edit.

## Good to know
- **Same size, same type.** A `.webp` doesn't replace a `.png`. Keep the game's size, or the picture sits wrong.
- **Letters' case matters** in paths.
- **Two mods, one picture:** with the switch way, the first mod in load order wins and the other gets a quiet warning on its page. With the same-path way, the game picks one; SCModStore shows these conflicts.
- **Ask first.** The art belongs to the game's creator: ask before you share edits of it. Never share the art of paid content.
- After a game update, `tools/scmk_update_check.py` lists which of the pictures you replace changed.
