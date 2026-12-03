# 4. Rules and numbers with SC Mod Studio

We'll make **Quick Fights**, a small balance mod:
- the close-ups in battle are shorter (two of the game's **numbers**);
- after each battle she wins, the heroine gets some energy back, with a slider for how much (a **rule**).

All in SC Mod Studio, the desktop app, no code.

*Its pictures still show the desktop Mod Maker, which SC Mod Studio replaced in kit 0.9.13 (the same forms, the same files); they're redone with the docs in kit 0.9.21.*

You need: the game with SC Mod Kit, and the modder download. In it, `tools\SCModStudio\app\sc-mod-studio.exe` needs nothing else (Windows may warn that it's from an unknown publisher: it isn't signed). Keep `scmk-sidecar.exe` next to it.

## 1. Start it
Double-click `sc-mod-studio.exe`. **Look**, at the bottom left, switches between dark and light, and it remembers. Choose your game in the toolbar (**+** adds its folder): Try it and the previews need it.

## 2. A new mod
**New** (or the **Mod** section's **Make new**):
- **Numbers** (*give some of the game's numbers new values*): **Choose**;
- **Folder name**: `QuickFights` (letters only, no spaces: it becomes the folder);
- **Name**: `Quick Fights`; **Author**: your name.

Then **Goes in**: where to make it, a folder of yours such as `Documents/MyMods` (not in the game's folder: the Studio never writes there), and **Make it**. The mod opens:

![Quick Fights open](../img/tutorials/t04_app_settings.jpg)

- **Mod**: name, version, author, the game versions it's made for (`>=0.15`: 0.15 and later).
- The sections on the left: **Settings**, **Rules**, **Numbers**, **Texts**, **Pictures**, and **scmk.json**, the file it all becomes.
- At the bottom right, messages: mistakes show there in red, in plain words.

## 3. The numbers
**Numbers** section. The template already has two:

![The Numbers section](../img/tutorials/t04_app_numbers.jpg)

- `LEWD_ANIMATION_PAUSE` = `0.5` (the game's is 1.0) and `ANIMATION_PAUSE` = `0.4` (the game's is 0.8): the pauses of the battle close-ups, in seconds.
- They apply only while the switch `quickfights_on` is on.

Where do these names come from? The game has hundreds of numbers. To see them all, make your **game index** once (it needs Python 3, see [Numbers and rules](../nocode/NUMBERS_AND_RULES.md)) and press **Load a game index...** under the list: the Numbers form then offers every name, and shows the game's value.

Numbers are set when the game starts: changing them needs a restart.

## 4. A slider
**Settings** section. The switch from the template is there; rename it: double-click it (or **Edit**), **Text** `Shorter close-ups in battle`, OK.

Now **Slider**, under the list:
- **Name**: `quickfights_energy` (always start with your mod's id);
- **Text**: `Energy back after a win`;
- **Lowest** 0, **Highest** 50, **Step** 5, **At first** 15;
- **Tip**: `Energy pays for skills. She gets this much back after each battle she wins.`

## 5. The rule
**Rules** section, **Rule** (under the list):

![The rule form](../img/tutorials/t04_app_rule_form.jpg)

- **When**: `battle_end`; **Battle result**: `won`;
- **Change 1**: how `add`, what `energy`, by `$quickfights_energy` (the `$` means: the slider's value);
- **Notice to show**: `Quick Fights: energy back`.

The list says it in words:

![The rule, in words](../img/tutorials/t04_app_rules.jpg)

## 6. Save and check
**Save** writes `mod.json` and `scmk.json`. **Check** reads the file the way the game will. "No mistakes" is what you want; anything else is listed with what to fix.

## 7. Try it
**Try it in the game** copies your mod into the game you chose in the toolbar, switches it and SC Mod Kit on, and starts the game. Press it again after each change: it copies the new version over the old one.

Its page in the game:

![Quick Fights' page in the game](../img/tutorials/t04_page.jpg)

Win a battle: the notice "Quick Fights: energy back", and her energy goes up by the slider's value. The close-ups are shorter.

Its log, `mod_logs\QuickFights.txt` in the game folder, lists the numbers it changed (with the game's old values) and any problem.

## 8. Share it
Write what your mod does in its `README.txt` (in your mod's folder: open it with Notepad). Then **Make the zip**: `QuickFights-0.1.0.zip`, ready to share. It refuses a mod with mistakes. See [Sharing](../nocode/SHARING.md).

## Ideas to try next
- `"on": "orgasm"` with `sub` on `willpower`: an orgasm costs willpower (that's `examples\BalanceTweak`).
- `"on": "new_day"` with `set` `fatigue` to `0`.
- **Chance**: `25` for a rule that only works a quarter of the time.
- **Only while** with `!quickfights_on`: a rule for when the switch is *off*.

Everything rules can do: [Numbers and rules](../nocode/NUMBERS_AND_RULES.md). The same mod can be written by hand in Notepad: the **scmk.json** section shows how.

Next, if you'd like to code: [Second Wind](../code/TUTORIAL.md).
