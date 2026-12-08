# 9. A new scene by reference

We'll make a whole new sex event, **Slow Grind**: a bandit grinds against the heroine, then takes her, while a second
bandit gets her hand. It runs on the game's own fight, with her skills, his finish, her orgasm and a gallery entry of
its own. Every picture in it is one of the game's, named by its path: nothing of the game's is copied, so your mod
stays small and you can share it. No code: one file, `scmk.json`.

It's the same scene as the kit's code example `examples/ExampleNewScene`, made without code, so at the end we can give
it the example's motion.

You need: the game with SC Mod Kit 0.9.21 or later, and SC Mod Studio (the modder download, as in
[tutorial 7](07_SKILL_WITHOUT_CODE.md)). The finished mod is in `docs\tutorials\files\09\MyNewScene`, to compare with
yours.

## 1. A new mod
In SC Mod Studio, **Mod**, then **Rules**, with the folder name `MyNewScene`, the name `My New Scene`, and a folder of
yours under **Goes in** (`C:\Users\you\Documents\MyMods`). **Make it**. The Studio fills `scmk.json` with a sample
rule we don't need: we replace the whole file next.

Close the mod in the Studio first (**Open** another one, or close the Studio): it keeps its own copy of the files and
would save that over yours.

## 2. The scene
Open `MyNewScene\scmk.json` in Notepad, select everything and put this in its place:

```json
{
  "kit": ">=0.9.21",
  "title": "My New Scene",
  "scenes": {
    "mynewscene_grind": {
      "title": {"en": "Slow Grind", "ru": "Медленное трение"},
      "hint": {"en": "A bandit grinds against her before he takes her (My New Scene)",
               "ru": "Бандит трётся о неё, прежде чем взять её (My New Scene)"},
      "desire": "pussy",
      "limit": 60,
      "enemies": ["bandit"],
      "layers": ["body", "head", "hand", "penis"],
      "pictures": {
        "body": "images/scenes/sex_event_type_bandit/body.png",
        "head": "image_sex_event_type_bandit_head_default",
        "hand": "image_sex_event_type_bandit_hand_default",
        "penis": "image_sex_event_type_bandit_penis_out"
      },
      "positions": [
        {"key": "main", "main": true, "cum": ["pussy_in", "pussy_on"], "steps": [
          {"status": "vaginal_petting", "act": "pussy_touch",
           "pictures": {"head": "image_sex_event_type_bandit_head_insert",
                        "hand": "image_sex_event_type_bandit_hand_sex"}},
          {"status": "vaginal_sex", "act": "pussy_fuck",
           "pictures": {"penis": "image_sex_event_type_bandit_penis_in",
                        "head": "image_sex_event_type_bandit_head_sex"}}
        ]},
        {"key": "left_hand", "cum": ["hand", "hair"], "steps": [
          {"status": "left_hand_handjob", "act": "handjob"}
        ]}
      ],
      "orgasm": {"head": "image_sex_event_type_bandit_head_sex_cum"},
      "cum_pictures": {
        "pussy_in": "images/scenes/sex_event_type_bandit/cum_pussy_in.png",
        "pussy_on": "images/scenes/sex_event_type_bandit/cum_pussy_on.png",
        "hand": "images/scenes/sex_event_type_bandit/cum_hand.png",
        "hair": "images/scenes/sex_event_type_bandit/cum_hair.png"
      },
      "gallery": {"location": "landingbay", "enemies": ["bandit"],
                  "preview": "images/scenes/gallery/sex_event_type_bandit.png"}
    }
  }
}
```

What it says, from the top:
- **`"kit"`**: the scene needs SC Mod Kit 0.9.21. An older kit says so instead of failing.
- **`"mynewscene_grind"`**: the scene's key. It starts with your mod's id in lower case, and it's also its gallery id.
- **`"title"`** and **`"hint"`**: its name on the gallery card and in the desire tooltip, in English and Russian.
- **`"desire"`** and **`"limit"`**: she must want pussy at least 60 (of 100) for a bandit to pick it, as the game's own
  events. **`"enemies"`**: bandits can pick it.
- **`"layers"`**: the pictures drawn, bottom first. **`"pictures"`**: each one's picture at the start, by the game's
  path (`images/scenes/...png`) or by the game's image name (`image_sex_event_type_bandit_head_default`).
- **`"positions"`**: the men's places. The main man's **`"steps"`**: first he grinds (the status `vaginal_petting`, the
  act `pussy_touch`, her head and hand change), then he takes her (`vaginal_sex`, `pussy_fuck`, the penis goes in). A
  man plays his next step each turn; the last repeats. The second man's place is her left hand. **`"cum"`**: where
  each can finish, one picked at random.
- **`"orgasm"`**: her head when she climaxes. **`"cum_pictures"`**: a picture over her for each place he finishes.
- **`"gallery"`**: its card at the landing bay, with the game's bandit card as its picture.

Every part, and what each can be: [API.md, "New scenes"](../code/API.md#new-scenes) (the same parts as in code).

Where do the names come from? The game's statuses, acts, places and pictures: the
[game index](../nocode/NUMBERS_AND_RULES.md#numbers) lists them, and SC Mod Kit's picture finder shows a picture's path or name
in the game (tutorial 2).

## 3. Check it
Back in the Studio, open the mod (**Recent**) and **Check**. Try a mistake first: change `pussy_fuck` to `pussy_fukc`,
save in Notepad, open the mod again and **Check**:

![Check finds the misspelt act](../img/tutorials/t09_check.jpg)

It names the scene, the place and the step, and lists the acts it could be. (The line number counts the file as the
Studio would write it.) Put `pussy_fuck` back, open the mod again, **Check**: "No mistakes".

![No mistakes](../img/tutorials/t09_clean.jpg)

The Studio has no form for scenes yet: you write them in Notepad, the Studio checks them and keeps them as they are.

## 4. Try it in the game
**Try it in the game** (the Studio copies the mod into the game's `mods` folder), then Modifications: tick SC Mod Kit
and My New Scene, Apply and Restart.

Try it saves the mod first. A mod with scenes needs SC Mod Kit 0.9.21, so the Studio writes that into `mod.json` too
(`"SCModKit": ">=0.9.21"`): SCModStore and the kit read your mod's needs there, and the `"kit"` line in scmk.json is
the same range for kits older than 0.9.20 (see [Versioning](../code/VERSIONING.md)).

The game stays linked to the Studio while it runs: what you save from now on shows in it, a rig at once, the rest
after the game reloads its scripts ([The live link](../nocode/MOD_STUDIO.md#the-live-link-since-080-sc-mod-kit-11)).

Start a game and fight bandits at the landing bay. When one gets her down, he picks one of his events at random,
among those her desires reach: Slow Grind is one of them now. It may take a few fights. To see it sooner while you
test, lower `"limit"` to 0 (put it back after).

Then the scene plays: he grinds, then takes her, the second man at her hand, his finish, and back to the fight. In
**Gallery**, at the landing bay, its card is there once you've seen it.

A name the game doesn't have (a misspelt picture, say) turns only that scene off when the game starts, with a notice
on the first screen; your mod's log (`mod_logs\MyNewScene.txt`) says which name:

![A notice for a picture the game doesn't have](../img/tutorials/t09_notice.jpg)

## 5. Give it motion
The scene shows the game's pictures as they are, still. A rig bends them: the example's rig, made in SC Mod Studio on
the bandit's `body.png` (as [tutorial 8](08_FIRST_RIG.md), on a game picture), rocks her hips along his shaft while he
grinds, and moves her with his thrusts after. It's only shapes and numbers, so you can copy it:

1. Copy the folder `examples\ExampleNewScene\assets\ExampleNewScene\rigs\grind` from the modder download to
   `MyNewScene\assets\MyNewScene\rigs\grind`.
2. In its `scene.json`, `"when"` names the scene it draws in: change `"examplenewscene_grind"` to `"mynewscene_grind"`.
3. In `scmk.json`, give the scene its rig, after `"gallery"`:
   `"rig": "assets/MyNewScene/rigs/grind/scene.json"`. It's the path the game finds the file by: your mod's own files
   are under `assets/<your mod's id>/`, so it's written out whole, as the game's pictures are.

The whole `scmk.json` now:

```json
{
  "kit": ">=0.9.21",
  "title": "My New Scene",
  "scenes": {
    "mynewscene_grind": {
      "title": {"en": "Slow Grind", "ru": "Медленное трение"},
      "hint": {"en": "A bandit grinds against her before he takes her (My New Scene)",
               "ru": "Бандит трётся о неё, прежде чем взять её (My New Scene)"},
      "desire": "pussy",
      "limit": 60,
      "enemies": ["bandit"],
      "layers": ["body", "head", "hand", "penis"],
      "pictures": {
        "body": "images/scenes/sex_event_type_bandit/body.png",
        "head": "image_sex_event_type_bandit_head_default",
        "hand": "image_sex_event_type_bandit_hand_default",
        "penis": "image_sex_event_type_bandit_penis_out"
      },
      "positions": [
        {"key": "main", "main": true, "cum": ["pussy_in", "pussy_on"], "steps": [
          {"status": "vaginal_petting", "act": "pussy_touch",
           "pictures": {"head": "image_sex_event_type_bandit_head_insert",
                        "hand": "image_sex_event_type_bandit_hand_sex"}},
          {"status": "vaginal_sex", "act": "pussy_fuck",
           "pictures": {"penis": "image_sex_event_type_bandit_penis_in",
                        "head": "image_sex_event_type_bandit_head_sex"}}
        ]},
        {"key": "left_hand", "cum": ["hand", "hair"], "steps": [
          {"status": "left_hand_handjob", "act": "handjob"}
        ]}
      ],
      "orgasm": {"head": "image_sex_event_type_bandit_head_sex_cum"},
      "cum_pictures": {
        "pussy_in": "images/scenes/sex_event_type_bandit/cum_pussy_in.png",
        "pussy_on": "images/scenes/sex_event_type_bandit/cum_pussy_on.png",
        "hand": "images/scenes/sex_event_type_bandit/cum_hand.png",
        "hair": "images/scenes/sex_event_type_bandit/cum_hair.png"
      },
      "gallery": {"location": "landingbay", "enemies": ["bandit"],
                  "preview": "images/scenes/gallery/sex_event_type_bandit.png"},
      "rig": "assets/MyNewScene/rigs/grind/scene.json"
    }
  }
}
```

Open the mod again in the Studio (**Recent**): the Studio keeps its own copy of the files, and Try it saves that copy
first, so without this your rig line would be gone. **Check**, then **Try it in the game** again: she moves with him while he grinds, and with his thrusts after. The rig
draws only in your scene: the game's own Battle: Vaginal Sex keeps its own (SC Motion's, if you have it).

What `scene.json` says, line by line: [Rig files](../code/RIG_FORMAT.md#scenejson).

## 6. Share it
Write what it does in `README.txt` (the Studio's sample still talks about stamina), then **Make the zip**, as in
[Sharing your mod](../nocode/SHARING.md) (open the mod again first if you changed a file in Notepad: Make the zip
saves the Studio's copy too). Your zip holds your three files and the rig: none of the game's pictures.

## Next
- A rig of your own for it: [tutorial 8](08_FIRST_RIG.md), on the game's `body.png`, then a `scene.json` like the
  example's that names your animation in `"anim"` (a rig from SC Mod Studio starts with one called `still`, with no
  length, which can't play on its own), and point `"rig"` at it.
- The game's own scenes on a rig, through SC Motion: [tutorial 10](10_RIG_A_GAME_SCENE.md).
- The same scene in code, with more control: `examples/ExampleNewScene` and [API.md, "New scenes"](../code/API.md#new-scenes).
