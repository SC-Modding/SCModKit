#=============================================================================
# examplenewscene_10.rpy  (Example New Scene, an SC Mod Kit example)
#=============================================================================
# A whole new sex event for bandits, made of the game's own pictures of Battle: Vaginal Sex in a new arrangement: he
# first grinds against her, then takes her, while a second bandit gets her hand. It shows:
# - MOD.scene: the scene's layers and pictures, its places and their steps, where each man finishes, her orgasm's
#   picture, the cum on her, a gallery entry (it unlocks the first time the scene is seen in a fight);
# - its own motion: "rig" names a rig of this mod's (assets/ExampleNewScene/rigs/grind/, made in SC Mod Studio on the
#   game's body.png), which moves her hips along his shaft while he grinds and with his thrusts after.
# Nothing of the game's is copied: every picture is named by its path or image name. See docs/code/API.md, "New scenes".

init 10 python:

    if "scmk" in globals():
        # kit=: only for kits before 0.9.20 (they can't read mod.json); keep it equal to mod.json's "SCModKit"
        EXAMPLENEWSCENE = scmk.register("ExampleNewScene", version="0.1.0", kit=">=0.9.19")

        _ens_files = "images/scenes/sex_event_type_bandit/"         # the game's files of the bandit's event
        _ens_image = "image_sex_event_type_bandit_"                  # and its image names

        EXAMPLENEWSCENE.scene("examplenewscene_grind", {
            "title": "Bandit: Grind",
            "hint": "A bandit grinds against her before he takes her (Example New Scene, an SC Mod Kit example)",
            "desire": "pussy", "limit": 60,
            "enemies": ["bandit"],
            "layers": ["body", "head", "hand", "penis"],
            "pictures": {"body": _ens_files + "body.png", "head": _ens_image + "head_default",
                         "hand": _ens_image + "hand_default", "penis": _ens_image + "penis_out"},
            "positions": [
                {"key": "main", "main": True, "cum": ["pussy_in", "pussy_on"], "steps": [
                    {"status": "vaginal_petting", "act": "pussy_touch",
                     "pictures": {"head": _ens_image + "head_insert", "hand": _ens_image + "hand_sex"}},
                    {"status": "vaginal_sex", "act": "pussy_fuck",
                     "pictures": {"penis": _ens_image + "penis_in", "head": _ens_image + "head_sex"}}]},
                {"key": "left_hand", "cum": ["hand", "hair"], "steps": [
                    {"status": "left_hand_handjob", "act": "handjob"}]},
            ],
            "orgasm": {"head": _ens_image + "head_sex_cum"},
            "cum_pictures": {p: _ens_files + "cum_{}.png".format(p)
                             for p in ("pussy_in", "pussy_on", "hand", "hair", "breast")},
            "gallery": {"location": "landingbay", "enemies": ["bandit"],
                        "preview": "images/scenes/gallery/sex_event_type_bandit.png"},
            "rig": EXAMPLENEWSCENE.asset("rigs/grind/scene.json"),
        })
