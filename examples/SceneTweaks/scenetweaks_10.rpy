#=============================================================================
# scenetweaks_10.rpy  (Scene Tweaks, an SC Mod Kit example)
#=============================================================================
# Two changes to the game's own sex events. It shows:
# - MOD.scene_pool: which events an enemy type picks, and how likely each is (the game's desire limits still apply);
# - MOD.scene_picture: another picture in a scene's pose, behind a switch. Here it is one of the game's own pictures,
#   named by its path, so the mod ships no art at all.

init 10 python:

    if "scmk" in globals():
        # kit=: only for kits before 0.9.20 (they can't read mod.json); keep it equal to mod.json's "SCModKit"
        SCENETWEAKS = scmk.register("SceneTweaks", version="0.1.0", kit=">=0.7.1")

        # bandits: the anal event ("ass_1") twice as likely as the game makes it
        SCENETWEAKS.scene_pool("bandit", weight={"ass_1": 2})

        # the anal event: eyes closed instead of the blinking head (the part "head" of its images)
        SCENETWEAKS.scene_picture("sex_event_ass_1", "head", "images/scenes/sex_event_ass_1/head_closed.png",
                                  when=lambda: SCENETWEAKS.get("scenetweaks_eyes"))

        @SCENETWEAKS.init
        def scenetweaks_setup():
            page = SCENETWEAKS.settings("Scene Tweaks")
            page.note("Bandits pick the anal event twice as often (always on).")
            page.toggle("scenetweaks_eyes", "Eyes closed in the anal event", default=True, at_once=True,
                        tip="She keeps her eyes closed instead of blinking. The game's own picture.")
