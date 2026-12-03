# SCRig: the rig core library

The part of SC Mod Studio's rig editor that isn't its window, usable from scripts too: a rig's maths, its motion,
its masks and its files. Package `scrig_core`:

- `kitmath`: the kit's own rig maths (`SCMKRig` and the quality tiers), generated from `SCModKit/scmk_67_rig.rpy` and
  `scmk_66_motion.rpy` by `gen_kitmath.py`. Never edit it: run `python -I tools/SCRig/gen_kitmath.py` after the kit's
  rig changes (a test fails until you do). It also carries the text of the kit's skin shader
  (`_scmk_rig_skin_shader(n)`: its variables and vertex code for n skin bones), which SC Mod Studio's preview runs.
- `gen`: motion generators (an ease, pushes with a lag, a damped spring, keys by hand) baked into a skeleton's keys.
- `rigfile`: the rig's files (`skeleton.json`, `skin.json`, `scene.json`): made from pivots and centres, read
  back, written the same way every time (an error leaves the old file as it was). `rigfile.check(skeleton, skin)`
  runs the kit's own checks (what the game would refuse).
- `masks`: shapes taken from a picture's alpha only (the fold over a shaft, its outline), written in one colour.
  A game picture is never written: `masks.write_mask` is the only image writer.

`kitmath`, `gen` and `rigfile` need nothing but Python. `masks` needs numpy, Pillow and OpenCV.

```
python -I tools/SCRig/tests/test_scrig.py
```

runs the tests (with Python alone, the mask tests are skipped; with a Python that has numpy, Pillow and OpenCV, all
of them). Tests that read SC Motion's bandit rig, its script or the game's pictures are skipped where those aren't
there; point to them with `SCRIG_BANDIT`, `SCRIG_RIG_BANDIT` and `SCRIG_GAME_BANDIT` (the bandit scene's folder in
an extracted copy of the game).

At Extreme a rig's springs run on the PC's clock, as in the game. A script or a preview that works out poses in a
loop sets `kitmath.frame_clock(rig, 60)` first, so they move one frame per pose.
