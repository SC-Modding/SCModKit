#=============================================================================
# secondwind_10.rpy  (Second Wind, the SC Mod Kit tutorial mod)
#=============================================================================
# After an orgasm in battle the heroine catches her breath: she gets some stamina back.
# Made in docs/code/TUTORIAL.md, step by step. examples/SecondWindNoCode is the same mod without code.

init 10 python:

    if "scmk" in globals():
        SECONDWIND = scmk.register("SecondWind", version="0.2.0", game=">=0.15")

        def secondwind_after_orgasm(e):
            if not SECONDWIND.get("secondwind_on"):
                return
            amount = SECONDWIND.get("secondwind_stamina")
            e.hero.stamina += amount
            SECONDWIND.save_set("count", SECONDWIND.save_get("count", 0) + 1)
            SECONDWIND.log("orgasm: +{} stamina (second wind number {})".format(amount, SECONDWIND.save_get("count")))

        @SECONDWIND.init
        def secondwind_setup():
            page = SECONDWIND.settings("Second Wind")
            page.toggle("secondwind_on", "Second wind after an orgasm", default=True, at_once=True,
                        tip="After an orgasm in battle she gets some stamina back.")
            page.section("How much", show_if="secondwind_on")
            page.slider("secondwind_stamina", "Stamina back", 0, 300, step=25, default=100,
                        show_if="secondwind_on", at_once=True,
                        tip="Stamina is her health in battle. She can't go over her maximum.")
            SECONDWIND.on("orgasm", secondwind_after_orgasm)
