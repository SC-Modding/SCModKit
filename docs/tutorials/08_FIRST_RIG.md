# 8. Your first rig

We'll make a **rig**: a picture that moves because bones bend it. Our figure will wave: its right arm swings out and
back, its head tilts a little, and its feet stay on the ground. All in SC Mod Studio's **Rigs** section, no code.

A rig is a few small files next to the picture: the bones (`skeleton.json`), how much each bone pulls on each part of
the picture (`skin.json`), and how they move (`motion.json`, the Studio's, which it bakes into `skeleton.json`'s keys). The game draws the picture bent by the bones, on the
graphics card. SC Motion's scenes are rigs made the same way.

You need: the game with SC Mod Kit 0.9.20 or later, and the modder download. In it, `tools\SCModStudio\app\sc-mod-studio.exe`
needs nothing else (Windows may warn that it's from an unknown publisher: it isn't signed).

The picture: `docs\tutorials\files\08\rig\figure.png` in the modder download, 1920 x 1080, see-through around the
figure. It's the kit's own, so you can share what you make with it. The finished rig is in the same folder, to compare
with yours.

## 1. The game, and a folder for the rig
- Make an empty folder for your rig, for example `C:\Users\you\Documents\MyMods\FirstRig`, and copy `figure.png`
  into it. The rig keeps only the picture's path inside its folder, so the picture has to be there.
- In the toolbar, pick your game (the **+** next to it adds one: choose the game's folder). The Studio reads the
  game's pictures from there; it never writes in the game's folder.

## 2. A new rig
**Rigs** (under Scenes), then **New rig...** (the plus at the top; since SC Mod Studio 0.10.0 the Rigs page's buttons
are icons: point at one to see its name):

![New rig](../img/tutorials/t08_new.jpg)

- **Its folder**: your folder: **Choose...** it, or type its full path (`C:\Users\you\Documents\MyMods\FirstRig`;
  a short one like `MyMods\FirstRig` makes the rig somewhere else).
- **The game's picture**: a new rig starts on one of the game's pictures, the size of yours. Type
  `images/scenes/map/map_bg.png` (the map, 1920 x 1080). We swap it for the figure at once.

**Make it**. Then, on the right under **Its picture**, **Choose...**, **A file in the rig folder...**, and pick
`figure.png`. The canvas shows the figure, with one bone, **root**, in the middle:

![The figure, with its first bone](../img/tutorials/t08_picture.jpg)

Select **root** in **Bones** and set **Pivot x, y** to `960`, `600`: its hips. Every other bone hangs from root, so
moving root moves the whole figure.

## 3. Bones
A bone is a point the picture turns or slides around. For each one: select its **parent** in the list, press the
**Add bone** tool (the bone with a plus), click the canvas where it goes, then type its **Name** (and correct **Pivot x, y** if your click
was off):

| Bone | Parent | Pivot x, y | Where |
|---|---|---|---|
| `body` | root | 960, 420 | the chest |
| `head` | body | 960, 310 | the neck |
| `arm_r` | body | 870, 385 | its right shoulder (on the left of the picture) |
| `arm_l` | body | 1050, 385 | its left shoulder |

![Five bones](../img/tutorials/t08_bones.jpg)

Press **Move** (the four arrows) when you're done: with it you can drag a bone's pivot, without adding new ones.

## 4. Reach circles and a pin
A bone pulls the parts of the picture near it. Its **reach circle** says how near: select the bone, **Add a reach
circle** (root already has one: change its fields), then **Centre x, y** and **Radius** (pixels of the picture). **Strength** (empty means 1) is how hard it pulls
inside its circle, against the other bones:

| Bone | Centre x, y | Radius | Strength |
|---|---|---|---|
| root | 960, 720 | 240 | |
| body | 960, 460 | 150 | |
| head | 960, 240 | 120 | 40 |
| arm_r | 810, 500 | 110 | 40 |
| arm_l | 1110, 500 | 110 | 40 |

A circle around each arm keeps the arm's pull on the arm: without them, turning the arm would drag the shirt with it.

Then, under **The rig**, **Pinned bottom (px)** `150`: the bending fades out over the lowest 150 pixels, and the
bottom edge itself never moves. Our figure's feet stay put anyway, because root doesn't move; a pin matters for a
picture the screen cuts off at an edge (a body cut off at the bottom of a scene), so the cut never shows.

![Reach circles](../img/tutorials/t08_circles.jpg)

**Save the rig**.

## 5. The wave
**Motion** (the wave), then **New animation...**, name it `wave`, **Make**. **Stroke length (s)** `1`: the wave's own length. It
plays at the pace of a clock: in the game the scene's, in **Preview** its own **Clock** (0.8 s a stroke unless you
change it), so there one wave takes 0.8 s.

An animation is made of **generators** on each bone: a **Push** goes out and comes back once a stroke; a **Wobble**
shakes; **Points** follow values you type. Pick the bone under **Bone**, then add a generator to a channel: **x** and
**y** slide the bone, **turn** turns it (degrees, clockwise):

| Bone | Channel | Generator | Amount | Lag |
|---|---|---|---|---|
| arm_r | turn | Push | 30 | 0 |
| head | turn | Push | 5 | 0.15 |
| arm_l | turn | Push | -6 | 0.1 |
| body | x | Push | -3 | 0.05 |

**Lag** starts that push a little later in the stroke (0.15 = 15% later): the head follows the arm instead of moving
with it, which looks alive.

![The wave's generators on the right arm](../img/tutorials/t08_motion.jpg)

**Save the rig**.

## 6. Watch it
**Preview** (the eye) plays the rig as the game will: the kit's own shader and maths. Change **Quality** (Light to Extreme, as
players choose on the kit's Game page, in its Performance part), the **Speed** and the **Force**:

![The preview](../img/tutorials/t08_preview.jpg)

Too stiff? Bigger amounts. The shirt stretches? A smaller arm circle, or more strength on it. Back to **Move** or
**Circle** to change the rig, **Motion** for the wave.

## 7. Check it
**Check** (the tick) runs the kit's own check on the files: "No mistakes".

![Check: no mistakes](../img/tutorials/t08_check.jpg)

Your folder now holds `figure.png`, `skeleton.json`, `skin.json`, `motion.json` and `studio.json` (the Studio's note
of which picture the rig bends).

## Next
- **Put it in a scene.** A rig moves where a scene shows its picture: [A new scene by reference](09_NEW_SCENE.md)
  gives a scene of your own its motion, and [Rigging a game scene for SC Motion](10_RIG_A_GAME_SCENE.md) puts one of
  the game's pictures on a rig. Coders: `scmk.motion.rig_scene` in [API.md, Motion](../code/API.md#motion).
- **Rig a game picture.** The same steps on one of the game's pictures: the rig keeps only its name, and the picture is
  read from the game each time, so nothing of the game's goes into your mod.
- Every part of the Rigs section: [SC Mod Studio](../nocode/MOD_STUDIO.md).
