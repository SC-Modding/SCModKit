# 7. A skill without code

We'll make **My Calming Word**, a skill for the heroine's Willpower menu in battle:
- it costs 30 willpower and shows a picture over the battle for a moment (a **cut-in**);
- the enemy she faces loses 15 arousal;
- she is **Calm** for 3 turns (a **status**, with its own icon): 5 stamina back each turn, and the skill can't be used again until it's gone.

All in SC Mod Studio, the desktop app, no code, in English and Russian. It's the same mod as `examples\CalmingWordNoCode`.

You need: the game with SC Mod Kit 0.7.3 or later, and the modder download. In it, `tools\SCModStudio\app\sc-mod-studio.exe` needs nothing else (Windows may warn that it's from an unknown publisher: it isn't signed). If you haven't used SC Mod Studio yet, [tutorial 4](04_RULES_AND_NUMBERS.md) shows it step by step.

## 1. Two pictures
Draw them, or take the example's to follow along (`examples\CalmingWordNoCode\assets\CalmingWordNoCode`):
- the status icon: **50 x 50**, a PNG (`status_calm.png`);
- the cut-in: **1920 x 1080**, a PNG that is see-through around what you drew (`cutin.png`). The game shows it over the battle for under a second, like its own skills' cut-ins.

Only pictures you made: SC Mod Studio refuses any file in the game's folder (the game's art can't go in a mod). Keep yours somewhere else, like your Pictures folder.

## 2. A new mod
**New** (or the **Mod** section's **Make new**):
- **Rules**: **Choose** (any kind works: we'll take out what it starts with);
- **Folder name**: `MyCalmingWord`; **Name**: `My Calming Word`; **Author**: your name.

**Goes in**: a folder of yours such as `Documents/MyMods` (not in the game's folder: the Studio never writes there); then **Make it**. The Rules kind starts with a switch, a slider and a rule: in the **Settings** section select the last one and press **Delete**, up to the first (from the bottom up: the others are shown only while the switch is on, so deleting the switch first shows a mistake until they're gone too), then the same for the rule in the **Rules** section. (They'd work alongside the skill, but this mod doesn't need them.)

## 3. The status
**Statuses** section, **Status** (under the list):

![The status form](../img/tutorials/t07_app_status_form.jpg)

- **Key**: leave it empty: it becomes `mycalmingword_calm`, your mod's id and the name. Every status and skill in the game needs its own key; your mod's id in front keeps it apart from other mods'.
- **Name** `Calm` and **What it does, in words** `A quiet mind. Eliana gets 5 stamina back each turn.`: the tooltip when the player points at the icon.
- **Icon**: **Choose...** and pick `status_calm.png`. SC Mod Studio copies it into your mod (`assets\MyCalmingWord\`). Or pick one of the game's own icons from the list: `debuff`, `defence`, `stun`, `arousal`.
- **Turns** `3`; **Comes off when the battle ends**: ticked.
- **Every turn**: how `add`, what `stamina`, by `5`. `stamina` is the one who has the status: her.

OK. The list says it in words: *Calm: 3 turns, stamina +5 each turn, battle only*.

## 4. The skill
**Skills** section, **Skill** (under the list):

![The skill form](../img/tutorials/t07_app_skill_form.jpg)

- **Name in the menu** `Calming Word`, and **What it does, in words** (its tooltip).
- **Menu** `willpower` (the Willpower menu; `stamina` is the Attack menu), **Cost** `30`, **Paid with** `willpower`. The game greys it out when she can't pay. It also changes the cost the way it does for its own skills (with her fatigue, for one), so the menu may show 27.
- **Target** `enemy`: it works on the enemy she faces.
- **Change 1**: how `sub`, what `enemy.arousal`, by `15`. `enemy.` in front means the enemy; without it, the change is to her.
- **Gives her a status** and **Greyed out while she has**: both `mycalmingword_calm`.
- **Cut-in picture**: **Choose...** and pick `cutin.png`.
- **Line in the battle chat after it works**: `A calming word: the enemy's arousal drops by 15. Eliana feels calm.`

OK:

![The Skills section](../img/tutorials/t07_app_skills.jpg)

*Calming Word: willpower 30, enemy arousal -15, gives Calm.*

## 5. Russian too
Each text can be one text, or one per language. Two ways:
- **Translate** (on the left) writes the game's other languages for you, on your PC, marked "(ML)" (see [SC Mod Studio](../nocode/MOD_STUDIO.md#translate)).
- By hand, in the **scmk.json** section: change `"Calm..."` into `{"en": "...", "ru": "..."}`, then press **Use this text**.

![Russian in the scmk.json section](../img/tutorials/t07_app_json.jpg)

Change the English later in a form and its other languages are dropped, since they no longer match: translate again.

## 6. Save and check
**Save**, then **Check**: "No mistakes". SC Mod Studio also wrote `"SCModKit": ">=0.7.2"` in mod.json's `"needs"` (and `"kit": ">=0.7.2"` in scmk.json, for kits before 0.9.20): skills came in kit 0.7.2, and the mod stays off on an older kit. (From kit 0.7.4 on, a mod made for a later kit tells its player to update SC Mod Kit.)

## 7. Try it in a fight
**Try it in the game** (it copies the mod into the game, switches it on and starts the game). Its log, `mod_logs\MyCalmingWord.txt`, says *status mycalmingword_calm made* and *skill mycalmingword_calming_word made*. The game stays linked to the Studio while it runs: change the skill, **Save**, and the game reloads its scripts with it, no restart ([The live link](../nocode/MOD_STUDIO.md#the-live-link-since-080-sc-mod-kit-11)).

Start a fight and open **Willpower**:

![Calming Word in the Willpower menu](../img/tutorials/t07_menu.jpg)

Pick **Calming Word**. The cut-in:

![The cut-in over the battle](../img/tutorials/t07_cutin.jpg)

Then her willpower is down by the cost, the enemy's arousal by 15, the Calm icon is up next to her other statuses, and the battle chat has your line:

![Calm on her, and the line in the chat](../img/tutorials/t07_calm.jpg)

Calming Word is greyed out while she is Calm. Three turns later Calm is gone (5 stamina back each turn) and she can use it again.

## 8. The same in the game
The in-game Mod Maker (Modifications > SC Mod Kit > Options, **I make mods**, then the **Make mods** tab) has **Skills and statuses**: your mod's list, any mistake in it, and a short form for a new skill with one change and a wait:

![Skills and statuses in the game](../img/tutorials/t07_ingame_form.jpg)

**Wait (turns)** makes a status named like the skill that greys it out for that many turns. Restart the game to use a new skill.

## 9. Scenes
Two more things that need no code:
- **A scene's pictures.** The game's scenes are pictures in `images/scenes/<scene>/`, and they can be swapped like any other picture (**Pictures** section, **Link**, or the in-game picture finder: [tutorial 2](02_PICTURE_PACK.md)). Link `images/scenes/sex_event_ass_1/head.png` to a head you drew, the same size, and it shows in that scene. Behind a switch, players choose.
- **Starting one of the game's sex events.** A rule can do `"start_scene": "mouth"`. Like in the game, it only starts while the heroine is down, with an enemy that has that event, and when no event is on; at any other time nothing happens. (Skills are used while she's standing, so a skill can't start one.) See [Numbers and rules](../nocode/NUMBERS_AND_RULES.md).

Which events each enemy picks, and a scene picture that changes with a switch at once, need a few lines of code: `examples\SceneTweaks` and [Scenes](../code/API.md#scenes).

## 10. Share it
Write what your mod does in its `README.txt` (in your mod's folder: open it with Notepad), then **Make the zip**: `MyCalmingWord-0.1.0.zip`. See [Sharing](../nocode/SHARING.md).

## Ideas to try next
- **Paid with** `stamina` and **Menu** `stamina`: a skill in the Attack menu.
- A status with **Until something takes it off**, given by a rule `"on": "orgasm"`, `"give_status": "mymod_shaken"`.
- **The game's stats while on**: `_evade_modifier=0.1` makes her harder to hit (names in your game index).
- Two changes: `sub enemy.arousal 15` and `add willpower 10`.

Every field: [Skills and statuses](../nocode/SKILLS_AND_STATUSES.md). The same skill in code: `examples\CalmingWord`.
