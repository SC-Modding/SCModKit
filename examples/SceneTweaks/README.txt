Scene Tweaks 0.1.0, an SC Mod Kit example

Two small changes to the game's own sex events:
- Bandits pick the anal event twice as often as before when they get the heroine down. The game's own rules still
  decide whether it can happen at all (her desire has to be high enough).
- A switch on its options page: in the anal event she keeps her eyes closed (the game's own closed-eyes picture is
  shown instead of the blinking one). Applies at once.

Needs SC Mod Kit 0.7.1 or newer. Made for game 0.15.

Install: unzip so you have mods\SceneTweaks\mod.json, then Modifications, tick SC Mod Kit and Scene Tweaks, Apply
and Restart.

For modders: scenetweaks_10.rpy shows MOD.scene_pool (which events an enemy type picks, and how likely) and
MOD.scene_picture (another picture in a scene's pose: here one of the game's own, by its path, so nothing is
copied). See docs/code/API.md, "Scenes".
