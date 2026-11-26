# Texts

## Changing the game's texts

Every text the game shows has a **key**, like `ui.settings.load_game`. Your mod gives some keys new texts, per language, in `scmk.json`:

```json
{
  "game": ">=0.15",
  "texts": {
    "en": {"ui.settings.load_game": "Load a game"},
    "ru": {"ui.settings.load_game": "Загрузить игру"}
  }
}
```

- Only the keys you list change; every other text stays the game's.
- They apply when the game loads its texts: at start and when the player changes language.
- Keep the game's `{tags}` (like `{color=#B54A4A}` or `{size=-4}`) where they were, and `[names]` in square brackets: the game fills those in.

### Finding a key
The in-game text finder: SC Mod Kit's Options, Game page, switch on **I make mods**, then the **Make mods** tab. Search for a word you see in the game, click the text, write the new one, **Save in my mod**. It's written into your mod's `scmk.json` and shown at once.

### Fixing a whole translation
The same way: the `texts` part for one language, with as many keys as you fix. Players keep the game's own file, and your fixes go on top, so a game update that adds new texts loses nothing.

## Texts of other mods
A mod built on the kit can be translated without touching it: put `translation/<lang>/mod_<ModId>.json` in your own mod, with that mod's keys. For the kit's own window, the file is `translation/<lang>/mod_SCModKit.json` (keys in `scmk_05_texts.rpy` and `scmk_06_texts_game.rpy`).

## Texts in your own mod
Labels, tips and notices in your `scmk.json` can be one text per language (see [Numbers and rules](NUMBERS_AND_RULES.md)):

```json
"label": {"en": "Stamina back", "ru": "Выносливость"}
```
