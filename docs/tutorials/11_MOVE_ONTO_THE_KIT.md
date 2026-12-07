# 11. Move your mod onto the kit

You have a mod that works, written the way mods were written before SC Mod Kit: it puts its own function in place of
one of the game's, keeps its numbers at the top of its code, adds a key of its own. We'll move it onto the kit with SC
Mod Studio's **Convert**, change by change, and try it in the game. Your mod's own folder is never changed: the Studio
makes a copy.

Why move?
- **Your patches get along with other mods' patches.** Two mods that replace the same game function by hand: the one
  loaded last wins, and the other stops working without a word. As a kit hook, both run, and an error in yours
  switches off only that hook, with a notice, instead of breaking the game.
- **Your numbers become settings** on your own options page (Modifications > your mod > Options): players change them
  without opening your code.
- **Your keys never clash:** they're on the kit's Keys page, where the player can change them, and two mods never get
  the same key.
- **Your texts can be translated:** a file per language, no code.
- **SCModStore and the kit read the same `mod.json`,** so a player who installs your mod is told what it needs.

You need: the game with SC Mod Kit 0.9.26 or later and SC Mod Studio 0.7.0 or later (both in the modder download).
You don't need to know the kit: you need to read your mod's code. Our example is **Catch Breath**, a mod made for this
tutorial (after an orgasm in battle, the heroine gets some stamina back). It's in `docs\tutorials\files\11\`:
`CatchBreath-1.0` as it was written, `CatchBreath` as the Studio converts it, to compare with yours.

## 1. The mod as it was
Catch Breath is one file and a `mod.json` (`name`, `version`, `author`). It patches the game's `Hero.apply_status`
the usual way: it keeps the original, writes its own function, and puts it in its place.

```python
    _catchbreath_keep = Hero.apply_status

    def _catchbreath_apply(self, status):
        result = _catchbreath_keep(self, status)
        if persistent.catchbreath_on and self is hero and getattr(status, "key", None) == orgasm_status.key:
            self.stamina += CATCHBREATH_STAMINA
```

```python
    Hero.apply_status = _catchbreath_apply
```

Its numbers are at the top, a switch lives in `persistent`, and F9 opens its little window:

```python
    CATCHBREATH_STAMINA = 100      # stamina she gets back
    CATCHBREATH_NOTICE = True      # say so on screen
```

```python
    config.keymap["catchbreath_open_window"] = ["K_F9"]
    config.underlay.append(renpy.Keymap(catchbreath_open_window=Function(catchbreath_window)))
```

![Catch Breath's own window, before the kit](../img/tutorials/t11_old_window.jpg)

It works. But a second mod patching `Hero.apply_status` the same way would switch it off, its numbers need an editor,
and F9 is taken from anyone else who wants it.

## 2. Preview
Open SC Mod Studio, and **Convert** on the left (under Tools). Choose your mod's folder (the one with `mod.json`), and
**Preview**. Nothing is written yet.

![The preview: each change, by kind](../img/tutorials/t11_preview.jpg)

The Studio lists what it would change, by kind, each in plain words, with where it is and a tick. Catch Breath gets
ten:

| Kind | In Catch Breath |
|---|---|
| Game functions your mod patches | `Hero.apply_status` becomes a kit hook |
| Numbers and switches | `CATCHBREATH_STAMINA` and `CATCHBREATH_NOTICE` become settings on its page |
| Settings the player chooses | `persistent.catchbreath_on` becomes a row on its page, with the same key |
| Keys | F9 becomes a kit key, "Open window" |
| Texts | the four texts the player reads go through the kit's texts |
| mod.json | the format SC Mod Kit and SCModStore both read |

The **Id for the kit** fills itself in from your mod's name (`CatchBreath`; a mod whose `mod.json` already has an
`"id"` keeps that one): it's how the kit and SCModStore know your mod, and the copy's folder takes it. Untick a change
to your mod's folder name and the copy keeps the old folder name instead, so its code still finds its files.

## 3. Look at the code
**Show the code** opens a change's code as it is now and as the copy will have it, side by side; the lines that change
are marked.

![Before and after](../img/tutorials/t11_code.jpg)

The hook: your function now gets the game's function first, `original`, and calls it where it called the one it kept.
The kit installs it, and the line that put it in place is gone:

```python
    def _catchbreath_apply(original, self, status):
        result = original(self, status)
```

```python
    if CATCHBREATH_KIT: CATCHBREATH.wrap(Hero, "apply_status", _catchbreath_apply)
```

The numbers read the player's value from the options page, with yours as the default:

```python
    CATCHBREATH_STAMINA = catchbreath_setting("catchbreath_stamina", 100)      # stamina she gets back
    CATCHBREATH_NOTICE = catchbreath_setting("catchbreath_notice", True)      # say so on screen
```

The key goes on the kit's Keys page; without the kit, the old line still runs:

```python
    if not CATCHBREATH_KIT: config.keymap["catchbreath_open_window"] = ["K_F9"]
```

And a text the player reads is looked up in the player's language, English if there's no translation:

```python
                renpy.notify(catchbreath_t("she_catches_her_breath", "She catches her breath"))
```

Don't want a change? **Untick it.** The copy then keeps that code exactly as it is, and the report lists it under
"Skipped". **Show the code** shows each change as if every one were ticked: a text inside a game function you patch
shows changed in that hook's After even when you untick the text (the copy keeps it as it was).

## 4. Left for you
Below the changes, **Left for you** lists what the converter doesn't change on its own, because only you can decide.
Most are optional: the copy runs without them. A block the converter couldn't read, or a script it has only
compiled, may need you before the copy works. **How** opens the page of the kit's docs that explains it.

![Left for you](../img/tutorials/t11_left.jpg)

Catch Breath has one: `persistent.catchbreath_times`, which its code counts up while playing. A setting the player
chooses can go on the options page, but a count the mod keeps is data. Is it about every playthrough (keep it in
`persistent`), or one save (`MOD.save_get` / `MOD.save_set`)? Your call: How says what each does.

## 5. Make the copy
**Make the copy.** It goes next to your mod, in `CatchBreath-1.0_kit\CatchBreath`, unless you choose another place.
Its report, `CONVERT_REPORT.txt`, is next to it.

![The copy is made](../img/tutorials/t11_made.jpg)

What's in the copy:
- `catchbreath.rpy`, your code with the changes you ticked;
- `catchbreath_00_kit.rpy`, new: it registers the mod with the kit and makes its options page;
- `mod.json` in format 1, with what the mod needs:

```json
{
  "schema_version": 1,
  "id": "CatchBreath",
  "name": "Catch Breath",
  "version": "1.0.0",
  "author": "you",
  "game": ">=0.15",
  "needs": {
    "SCModKit": ">=0.9.20"
  }
}
```

- `translation\en\mod_CatchBreath.json`, its texts:

```json
{
  "catch_breath": "Catch Breath",
  "catch_breath_after_an": "Catch breath after an orgasm",
  "close": "Close",
  "she_catches_her_breath": "She catches her breath"
}
```

A translator copies it to `translation\ru\mod_CatchBreath.json` (or `fr`, `es`, `de`, `zh-Hans`), translates the
texts and keeps the keys. Keep the `en` file with your mod: the game reads the other languages only when it's there.

## 6. Try it in the game
Choose your game at the top of the Studio, then **Try it in the game**. The Studio puts the copy in the game's mods
folder, switches it and SC Mod Kit on, and switches your old mod off there (it stays in the folder: tick it again in
Modifications to go back). Then the game starts.

On your mod's page (Modifications > Catch Breath > Options) are its settings:

![Catch Breath's options page](../img/tutorials/t11_options.jpg)

The converter guessed the labels from the names ("Stamina", "Notice", "On"). Make them yours in
`catchbreath_00_kit.rpy`, for example `"Catch breath after an orgasm"` for `"On"`, and add a tip. Edit it in the copy
you made, not the one in the game's mods folder: the next Try it replaces that one.

F9 is on the kit's Keys page, under your mod's name:

![Catch Breath's key on the Keys page](../img/tutorials/t11_keys.jpg)

And it does what it did: after an orgasm in battle, she catches her breath.

![The notice after an orgasm](../img/tutorials/t11_notice.jpg)

Without SC Mod Kit, the copy still loads with your own values, its key and its texts; its hook and its page wait for
the kit, and the player gets one notice to install it.

## 7. Share it
- Raise the version in `mod.json` (1.1.0, say), and write in your post that the mod needs SC Mod Kit.
- The copy's folder is named after the id: tell players to remove the old folder when they install it.
- Zip the copy as in [Sharing your mod](../nocode/SHARING.md).

## Next
- Every rule the converter follows, what it leaves alone and why: [Moving your mod onto the kit](../code/CONVERT.md).
- More than the converter does: hooks by hand in [HOOKS.md](../code/HOOKS.md), events in [EVENTS.md](../code/EVENTS.md).
- Your mod's own window, events, save data: [tutorial 6, Battle Journal](06_BATTLE_JOURNAL.md).
