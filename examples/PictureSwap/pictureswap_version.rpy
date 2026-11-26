# Optional for a picture mod: a warning when the game version is not the one the pictures were made for.
init 10 python:
    if "scmk" in globals():
        PICSWAP = scmk.register("PictureSwap", version="0.1.0", game="==0.15")
