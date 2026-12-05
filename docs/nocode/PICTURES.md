# Pictures

Ways to change the game's pictures, all without code. Step by step with pictures: [tutorial 2](../tutorials/02_PICTURE_PACK.md).

## 1. Same path: always on

The game looks for its pictures in your mod's folder too. Put your picture at the same path as the game's, and it's used instead:

```
mods/MyPics/
  mod.json
  README.txt
  images/scenes/battle/attack_0_25.png      your picture, same name, same size, same file type
```

This works even without SC Mod Kit. Say in `mod.json` which game version your pictures fit, and with the kit players get a warning when the game updates (your pictures may no longer fit):

```json
{"schema_version": 1, "id": "MyPics", "name": "My Pics", "version": "1.0", "author": "you", "game": "==0.15"}
```

Add an `scmk.json` too (even an empty `{}`) and your pack also shows on the kit's Mods tab.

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

Make it in one step: the template `NoCodePictures`, or the "Pictures" kind in SC Mod Studio or the in-game Mod Maker.

### Your pictures under any name: "link"
Instead of copying the game's folders, name the game's picture and yours:

```json
"pictures": {
  "switch": "mypack_on",
  "link": {"images/scenes/map/map_bg.png": "my_sky.png"}
}
```

`my_sky.png` is in `assets/MyPack/` (folders allowed: `"skies/night.png"`).

## 3. Edit the game's picture, in the game
No picture of yours at all: the game's picture is changed in memory while it loads. Your mod keeps only the changes.

```json
"pictures": {
  "switch": "mypack_on",
  "edit": {
    "images/scenes/map/map_bg.png": {"brightness": 0.15, "tint": "#a8c8ff", "flip": "horizontal"}
  }
}
```

| Edit | Does | As it is |
|---|---|---|
| `"brightness"` | -1 darker to 1 lighter | 0 |
| `"saturation"` | colours, 0 grey to 3 vivid | 1 |
| `"contrast"` | 0 to 3 | 1 |
| `"tint"` | a colour the picture is multiplied by, like `"#a8c8ff"` (cold) | none |
| `"opacity"` | 0 invisible to 1 | 1 |
| `"flip"` | `"horizontal"`, `"vertical"` or `"both"` | none |
| `"crop"` | `[x, y, width, height]`: that part, scaled up to the picture's size | none |
| `"layer"` | a picture of yours in `assets/<your id>/`, drawn on top (transparent parts let the game's show) | none |
| `"layer_opacity"` | 0 to 1 | 1 |

The in-game picture finder does it with sliders and a preview (**Edit in the game**). A link and an edit of the same picture: the edit is done on your picture.

## Finding the picture to replace

The in-game picture finder: SC Mod Kit's Options, Game page, switch on **I make mods**. While playing, where the picture is on screen, press **F7** (change the key on the Keys page). The **Make mods** tab lists the name and size of every picture on screen, each with:
- **Link my picture**: a picture of yours in its place (it makes the folder and opens it);
- **Edit in the game**: sliders, tint, flip and your own layer, with a preview.

Both are saved as references to the game's picture. The game's art is never copied or written anywhere: it belongs to the game's creator, and some of it is paid content. Share only pictures you made, and ask the creator if your edits change their art a lot.

## Good to know
- **Same size, same type.** A `.webp` doesn't replace a `.png`. Keep the game's size, or the picture sits wrong.
- **Letters' case matters** in paths.
- **Two mods, one picture:** with the switch way, the first mod in load order wins and the other gets a quiet warning on its page. With the same-path way, the game picks one; SCModStore shows these conflicts.
- **Ask first.** The art belongs to the game's creator: ask before you share edits of it. Never share the art of paid content.
- After a game update, `tools/scmk_update_check.py` lists which of the pictures you replace changed.
