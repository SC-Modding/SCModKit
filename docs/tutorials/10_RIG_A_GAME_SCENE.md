# 10. Rigging a game scene for SC Motion

We'll put one of the game's own pictures on a rig and let SC Motion play it, with its speed, its force and a switch of
its own on SC Motion's page. The picture: the heroine **down in a fight**, the one you see every time she's knocked
down, before the men come. Now she lies there still; with our rig she **breathes**: her chest rises and falls, her
head and legs follow a moment later.

Why this one? SC Motion already moves every scene in the gallery, and a second rig on the same pictures would only
fight it. Nothing moves the down picture yet, it has few parts (her body, her clothes, her legs, her head), and it
takes every step a scene of SC Motion's takes. It's the same work for any picture of the game.

Like every rig, ours keeps only the picture's path: the picture is read from the game each time, so nothing of the
game's goes into your mod.

You need: the game with SC Mod Kit 0.9.18 or later, **SC Motion** 0.2.12 or later and **Battle Motion** 0.4.0 or later
(the down picture is in fights, where Battle Motion lets SC Motion run), and SC Mod Studio. You'll write ten lines of
code, copied from here. It helps to have done [tutorial 8](08_FIRST_RIG.md) first. The finished mod is in
`docs\tutorials\files\10\MyDownRig`, to compare with yours.

The pictures on this page leave the game's picture out: in your Studio you'll see her under the bones.

## 1. A folder, and mod.json
Make a folder `MyDownRig` (for example in `C:\Users\you\Documents\MyMods`) and, in Notepad, a file `mod.json` in it:

```json
{
  "schema_version": 1,
  "id": "MyDownRig",
  "name": "My Down Rig",
  "version": "0.1.0",
  "author": "you",
  "game": ">=0.15",
  "needs": {
    "SCModKit": ">=0.9.18",
    "SCMotion": ">=0.2.12",
    "BattleMotion": ">=0.4.0"
  }
}
```

`"needs"` says what it needs: the kit, SC Motion (0.2.12 brought the call we use) and Battle Motion. The kit tells a
player who lacks one.

## 2. The rig
In SC Mod Studio pick your game in the toolbar, then **Rigs** (under Scenes), **New rig...** (the plus at the top; the Rigs page's
buttons are icons: point at one to see its name):

- **Its folder**: `MyDownRig\assets\MyDownRig\rigs\down` inside your mod, its full path
  (`C:\Users\you\Documents\MyMods\MyDownRig\assets\MyDownRig\rigs\down`). Your mod's own files go under
  `assets\<its id>`.
- **The game's picture**: `images/scenes/down/body_1.png`, her body as she lies down. The Studio reads it from the
  game.

![New rig on the game's picture](../img/tutorials/t10_new.jpg)

**Make it**. One bone, **root**: select it and set **Pivot x, y** to `1060`, `640`, her hips. Then **Add bone** (the bone with a plus)
for each of these, as in tutorial 8 (select the parent first, click, then the name and the pivot):

| Bone | Parent | Pivot x, y | It moves |
|---|---|---|---|
| chest | root | 1100, 420 | her chest and shoulders |
| neck | chest | 1110, 240 | her head |
| leg_l | root | 930, 660 | the leg on your left |
| leg_r | root | 1200, 660 | the leg on your right |

![The bones](../img/tutorials/t10_bones.jpg)

Then a **reach circle** for each bone (**Circle**, the circle icon, select the bone, **Add a reach circle**):

| Bone | Centre x, y | Radius | Strength |
|---|---|---|---|
| root | 1060, 700 | 300 |  |
| chest | 1100, 400 | 200 |  |
| neck | 1130, 150 | 140 | 40 |
| leg_l | 650, 450 | 260 |  |
| leg_r | 1450, 520 | 260 |  |

The neck's strength 40 keeps her face with her head: the head is a picture of its own, and riding the neck with the
same pull, the two move as one. Last, **Pinned bottom (px)** `120`: her feet and the floor fade out of the bending, so
they stay where the game drew them.

![The reach circles and the pin](../img/tutorials/t10_circles.jpg)

**Save the rig**.

## 3. The breath
**Motion** (the wave), **New animation...**, `breathe`. **Stroke length (s)** `0.8`: one stroke of SC Motion's clock (step 4
slows it to a breath). Then, bone by bone, a **Push** on these channels (**y** is down, so a negative push lifts;
**turn** is in degrees, clockwise):

| Bone | Channel | Generator | Amount | Lag |
|---|---|---|---|---|
| chest | y | Push | -4 | 0 |
| neck | turn | Push | 2 | 0.1 |
| leg_l | turn | Push | 1.5 | 0.2 |
| leg_r | turn | Push | -1.5 | 0.2 |

The lags make her head follow her chest, and her legs follow a little later: alive, not wooden.

![The breath](../img/tutorials/t10_motion.jpg)

**Save the rig**, **Preview** (the eye) to watch it (at its own clock, faster than it will be), then **Check**: "No mistakes".

![Check](../img/tutorials/t10_check.jpg)

## 4. scene.json: which pictures, and when
The rig bends a picture; `scene.json` tells the kit which of the game's pictures it draws, and when. In Notepad, a file
`scene.json` in the rig's folder, next to the Studio's files:

```json
{
  "format": 1,
  "skeleton": "skeleton.json",
  "skin": "skin.json",
  "anim": "breathe",
  "images": "down_",
  "when": {"store": "current_scene.body", "is": "down_body"},
  "anims": [{"anim": "breathe", "strokes": 4}],
  "layers": [
    {"for": {"image": "body"}, "draw": {"skin": "self"}},
    {"for": {"image_prefix": "strip_"}, "draw": {"skin": "self"}},
    {"for": {"image": "legs"}, "draw": {"skin": "self"}},
    {"for": {"image": "head"}, "draw": {"ride": "neck", "bend": true}}
  ]
}
```

- **`"anim": "breathe"`**: the animation it plays. The Studio's New rig made one called `still` too, first in the
  skeleton, with no length: naming yours says which one you mean.
- **`"images": "down_"`**: the game's pictures here are images named `down_...`: `down_body`, `down_strip_0` to
  `down_strip_4` (her clothes, fewer as the fight goes on), `down_legs`, `down_head`. A layer names them without the
  `down_`.
- **`"when"`**: the rig draws only while the scene's body is `down_body`. When she's hit, the game shows its own hit
  pictures (`down_body_hit` and the others) for a moment: the rig steps aside and they play as the game made them.
- **`"anims"`**: `breathe`, one breath every 4 strokes of SC Motion's clock (3.2 seconds at its speed 100%).
- **`"layers"`**: her body, her clothes and her legs bent by the skin (`"skin": "self"`, the game's own picture); her
  head riding the neck, bent with it (`"ride": "neck", "bend": true`): the game's blink keeps playing in it.

Every key, and what else a layer can do: [Rig files](../code/RIG_FORMAT.md#scenejson).

## 5. The code: hand it to SC Motion
In Notepad, a file `mydownrig_10.rpy` in `MyDownRig`:

```renpy
# My Down Rig: the fight's "down" picture on a rig, played by SC Motion (SC Mod Kit's tutorial 10).
# At 9997: SC Motion takes scenes from other mods until it loads its own at 9999.
init 9997 python:
    if "scm_rig_add" in globals():
        scm_rig_add("mydownrig_down", "assets/MyDownRig/rigs/down/scene.json", {
            "en": {"name": "New motion (Down)", "tip": "She breathes while she's down in a fight."},
            "ru": {"name": "Новая анимация (Повержена)", "tip": "Она дышит, пока лежит поверженной в бою."},
        })
```

- **`init 9997`**: SC Motion takes scenes from other mods until it loads its own, at 9999.
- **`if "scm_rig_add" in globals()`**: without SC Motion (or with an older one) the mod does nothing, and the game
  goes on.
- **`"mydownrig_down"`**: the scene's key, lower case, starting with your mod's id. **The path**: your scene.json, as
  the game finds it (`assets/<your mod's id>/...`).
- **The texts**: the switch's name and tip on SC Motion's page, per language.

## 6. Try it
Copy `MyDownRig` into the game's `mods` folder. In Modifications tick SC Mod Kit, SC Motion, Battle Motion and My Down
Rig, Apply and Restart. Or open `MyDownRig` in SC Mod Studio and use **Try it in the game**: the game then stays
linked, and a rig file you save shows in it at once, in a fight or the gallery
([The live link](../nocode/MOD_STUDIO.md#the-live-link-since-080-sc-mod-kit-11)).

SC Motion's page (Modifications, SC Motion, Options) has a new switch under New motion, on at first:

![New motion (Down) on SC Motion's page](../img/tutorials/t10_scm_page.jpg)

Start a fight and let her fall: she breathes while she's down. A hit shows the game's own pictures, then she breathes
again. SC Motion's **Speed of the motion** and **Force (new motion)** change it, as for its own scenes, and New
motion off (or your switch off) gives the game's still picture back. The kit's quality tier (Game page, Performance)
applies too.

Nothing happens? `mod_logs\SCMotion.txt` says whether it took your scene (`mydownrig_down: a scene on a rig from
another mod`) and, if the rig didn't load, why.

## 7. Share it
Write what it does in a `README.txt`, then zip the folder, as in [Sharing your mod](../nocode/SHARING.md). Your zip
holds your rig, your scene.json and ten lines of code: none of the game's pictures.

A rig meant to go into SC Motion itself, for everyone: see `CONTRIBUTING.md` in SC Motion's download.

## Next
- Every key of a rig's files: [Rig files](../code/RIG_FORMAT.md).
- A scene of your own, made of the game's pictures: [tutorial 9](09_NEW_SCENE.md).
- In code, without SC Motion: `scmk.motion.rig_scene` in [API.md, "Motion"](../code/API.md#motion).
