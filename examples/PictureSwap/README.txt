Picture Swap (SC Mod Kit example) 0.1.0

A picture-only mod needs no code and no kit. Put your picture at the same path as the game's picture it replaces, and enable the mod in Modifications:

    mods/PictureSwap/
      mod.json
      README.txt
      scmk.json                               <- optional, see below
      images/scenes/battle/attack_0_25.png    <- your edited picture, same name and size as the game's

This example has no picture in it (it would be a copy of the game's art). Ask the game's creator before you share edits of its art.

Optional: mod.json's "game" says which game version the pictures were made for. With SC Mod Kit, players get a warning when the game updates (pictures may no longer fit); with scmk.json there too, the mod shows on the kit's Mods tab. Delete scmk.json if you don't want that.
For a pack players can switch on and off, use the template NoCodePictures instead.
The kit's update check tool also lists, for a new game version, every picture your mod replaces that changed.
