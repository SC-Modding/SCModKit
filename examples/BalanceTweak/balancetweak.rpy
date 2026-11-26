#=============================================================================
# balancetweak.rpy  (SC Mod Kit example)
#=============================================================================
# What it shows:
# - sliders on an options page, read each time (they apply at once, no restart)
# - a hook on a game method (Hero.apply_status) that chains with other mods
# - the needs-kit check in one line, the error guard (@BALTW.init)
# The game names used (Hero.apply_status, orgasm_status, hero.stamina ...) are from game 0.15.

init 10 python:

    if "scmk" in globals():
        BALTW = scmk.register("BalanceTweak", version="0.1.0", game=">=0.15")

        def baltw_apply_status(original, self, status):
            result = original(self, status)
            if BALTW.get("baltw_on") and self is hero and status.key == orgasm_status.key:
                self.stamina -= BALTW.get("baltw_stamina")
                self.energy -= BALTW.get("baltw_energy")
                self.willpower -= BALTW.get("baltw_willpower")
                BALTW.log("orgasm: -{} stamina, -{} energy, -{} willpower".format(
                    BALTW.get("baltw_stamina"), BALTW.get("baltw_energy"), BALTW.get("baltw_willpower")))
            return result

        @BALTW.init
        def baltw_setup():
            page = BALTW.settings("Balance Tweak")
            page.toggle("baltw_on", "Orgasm costs resources", default=True, at_once=True,
                        tip="Each orgasm in battle costs the heroine the amounts below.")
            page.section("Cost of an orgasm", show_if="baltw_on")
            page.slider("baltw_stamina", "Stamina lost", 0, 50, step=5, default=20, show_if="baltw_on", at_once=True,
                        tip="Stamina is her health in battle. At 10% of it and of energy she loses.")
            page.slider("baltw_energy", "Energy lost", 0, 50, step=5, default=20, show_if="baltw_on", at_once=True,
                        tip="Energy pays for skills like Defence stance.")
            page.slider("baltw_willpower", "Willpower lost", 0, 50, step=5, default=20, show_if="baltw_on", at_once=True,
                        tip="Willpower pays for resisting desires.")
            page.note("Applies to the heroine's orgasms in battle. Idea from OrgasmDebuffMod.")
            BALTW.wrap(Hero, "apply_status", baltw_apply_status)
