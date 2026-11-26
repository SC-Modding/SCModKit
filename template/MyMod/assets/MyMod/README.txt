Put your mod's own files (pictures, sounds) here, under assets/MyMod/.
Every mod folder shares one file space with the game and all other mods, so a file like images/a.png in two
mods collides. Load your files with MYMOD.asset("name.png") -> "assets/MyMod/name.png".
To REPLACE a picture of the game, use the game's own path instead (see examples/PictureSwap).
