Picture Swap (SC Mod Kit example) 0.1.0

A picture-only mod needs no code and no kit. Put your picture at the same path as the game's picture it
replaces, and enable the mod in Modifications:

    mods/PictureSwap/
      mod.json
      README.txt
      images/scenes/battle/attack_0_25.png    <- your edited picture, same name and size as the game's

This example has no picture in it (it would be a copy of the game's art). Ask the game's creator before you
share edits of its art.

Optional: pictureswap_version.rpy warns players when the game updates (pictures may no longer fit), and
shows the mod on the SC Mod Kit Mods tab. It does nothing without the kit. Delete it if you don't want it.
The kit's update check tool also lists, for a new game version, every picture your mod replaces that changed.
