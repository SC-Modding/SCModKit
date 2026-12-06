# My Down Rig: the fight's "down" picture on a rig, played by SC Motion (SC Mod Kit's tutorial 10).
# At 9997: SC Motion takes scenes from other mods until it loads its own at 9999.
init 9997 python:
    if "scm_rig_add" in globals():
        scm_rig_add("mydownrig_down", "assets/MyDownRig/rigs/down/scene.json", {
            "en": {"name": "New motion (Down)", "tip": "She breathes while she's down in a fight."},
            "ru": {"name": "Новая анимация (Повержена)", "tip": "Она дышит, пока лежит поверженной в бою."},
        })
