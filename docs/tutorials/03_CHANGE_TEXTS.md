# 3. Change the game's texts

We'll rename the map's "Under control" to "Held by the Church". The same steps fix a translation or reword anything the game says.

You need: a mod of your own with an `scmk.json`, for example My Pack from [tutorial 2](02_PICTURE_PACK.md) (or make one now: Make mods > **Make a new mod**, any kind).

## 1. Find the text
1. Play in the language you want to change, and go where the text shows (the map).
2. SC Mod Kit's window, **Make mods** tab, **Text finder**.
3. Check **Changes go to**: your mod.
4. In **Search**, type a word or two of the text: `Under control`. Press **Search the texts**.

![The text finder's results](../img/tutorials/t03_found.jpg)

Short texts (buttons, names) come first. Each result has its **key** in small letters above it: the game's name for that text. The map's is `ui.map.location_status_0`.

## 2. Change it
Click the text. Write the new one in **New text**, then **Save in my mod**:

![Writing the new text](../img/tutorials/t03_pick.jpg)

It shows at once, and your mod keeps it from now on:

![The map with the new text](../img/tutorials/t03_map.jpg)

(The game writes its map texts in its own style, so letters' case may change.)

## 3. What was saved
Your mod's `scmk.json` now has:

```json
"texts": {
  "en": {"ui.map.location_status_0": "Held by the Church"}
}
```

- One part per language: `en`, `ru`, `de`, `fr`, `es`, `zh-Hans`. Change the game's language and use the finder again to add another.
- Only the keys you list change. A game update that adds new texts loses nothing.
- Keep the game's `{tags}` (colours, sizes) and `[names]` where they were, if a text has them.

You can also type keys and texts into `scmk.json` by hand, or in the desktop Mod Maker's **Texts** tab.

## Translating
To improve a whole translation, put every fixed text under its language. Players keep the game's file; yours goes on top. Tell them which game version you checked: new versions bring new texts.

More: [Texts](../nocode/TEXTS.md). Next: [rules and numbers](04_RULES_AND_NUMBERS.md).
