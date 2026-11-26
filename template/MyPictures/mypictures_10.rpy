#=============================================================================
# mypictures_10.rpy  (My Pictures, made from the SC Mod Kit template)
#=============================================================================
# A picture pack with an on/off switch. Every file under assets/MyPictures/images/ replaces the game's file
# with the same path under images/, while the switch is on. Rename MyPictures / mypictures_ / MYPICS_ to yours.
# Without SC Mod Kit this does nothing (see assets/MyPictures/images/PUT_PICTURES_HERE.txt for the no-code way).

init 10 python:

    if "scmk" in globals():
        MYPICS = scmk.register("MyPictures", version="0.1.0", game="==0.15")   # pictures fit one game version

        @MYPICS.init
        def mypictures_setup():
            page = MYPICS.settings("My Pictures")
            page.toggle("mypictures_on", "Use my pictures", default=True)
            page.note("Changes apply after a restart.")
            root = MYPICS.asset("images/")
            count = 0
            for f in renpy.list_files():
                if f.startswith(root) and not f.endswith(".txt"):
                    game_path = f[len(MYPICS.asset("")):]          # assets/MyPictures/images/x.png -> images/x.png
                    if MYPICS.swap_file(game_path, f, when=lambda: MYPICS.get("mypictures_on")):
                        count += 1
            MYPICS.log("{} picture(s) ready to swap".format(count))
