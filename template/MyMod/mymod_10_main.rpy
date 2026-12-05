#=============================================================================
# mymod_10_main.rpy  (My Mod, made from the SC Mod Kit template)
#=============================================================================
# Start here:
# 1. Rename the folder, "MyMod" (the id, = folder name), "My Mod" (mod.json) and every mymod_ / MYMOD_ name.
#    Everything in init python shares one namespace with the game and every other mod, so keep your prefix.
# 2. Change the texts in translation/en/mod_MyMod.json (add translation/<lang>/ for other languages).
# 3. Put your code in mymod_setup() below. If it raises, only your mod is switched off, with a notice.
# Docs: docs/START_HERE.md, then docs/code/ (GETTING_STARTED.md, API.md) and docs/reference/.

init 10 python:

    if MYMOD_KIT:
        # kit=: only for kits before 0.9.20 (they can't read mod.json); keep it equal to mod.json's "SCModKit"
        MYMOD = scmk.register("MyMod", version="0.1.0", kit=">=0.3")

        def mymod_hello():
            # what the key does (defined before setup, which runs at once)
            if MYMOD.get("mymod_hello"):
                renpy.notify(MYMOD.text("hello"))

        @MYMOD.init
        def mymod_setup():
            # the options page (Modifications > My Mod > Options)
            page = MYMOD.settings(MYMOD.text("title"))
            page.toggle("mymod_hello", MYMOD.text("greet"), default=True, at_once=True)

            # a key; the player can change it on the kit's Keys page
            MYMOD.key("hello", "K_n", mymod_hello, MYMOD.text("greet"))

            # an example hook, off: it would log every status the heroine gets.
            # def mymod_apply_status(original, self, status):
            #     result = original(self, status)
            #     if self is hero:
            #         MYMOD.log("status: {}".format(status.key))
            #     return result
            # MYMOD.wrap(Hero, "apply_status", mymod_apply_status)

            MYMOD.log("ready")
