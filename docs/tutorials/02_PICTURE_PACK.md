# 2. Your first picture pack

We'll make **My Pack**, which changes the map's space background in two ways, and players can switch it on and off:
- **edit the game's picture in the game**: a colder, brighter sky with no drawing at all;
- **link a picture of your own** in its place: our own starry sky.

No code, no tools outside the game, except a picture editor for the second way. Either way the game's art stays in the game: your mod only keeps a reference to it (its name, and your changes or your own picture).

You need: the game with SC Mod Kit ticked ([tutorial 1](01_PLAYER_TOUR.md)).

## 1. Switch on the Mod Maker
Modifications > SC Mod Kit > **Options**. At the bottom of the Game page, switch on **I make mods**. A **Make mods** tab appears on the left.

## 2. Make the mod
On **Make mods**, the first part, **Make a new mod**:
- **Kind**: click until it says **Pictures: a picture pack**.
- **Name**: `My Pack` (Latin letters: it becomes the folder `mods\MyPack`).
- **Your name**.

![Make a new mod, kind Pictures](../img/tutorials/t02_maker.jpg)

Press **Make it and restart**. The game restarts with My Pack switched on. In the mods window it has its own tab.

## 3. Pick the picture
Start or load a game and go to the map. With the map on screen, press **F7**. The **Picture finder** opens with every picture that was on screen, its name and its size:

![The picture finder on the map](../img/tutorials/t02_finder.jpg)

Check that **Changes go to** says **MyPack** (click it to pick another of your mods). The map's space background is `images/scenes/map/map_bg.png`, 1920 x 1080. Next to it:
- **Edit in the game** (step 4), or
- **Link my picture** (step 5).

## 4. Way one: edit it in the game
**Edit in the game** opens the editor, with a preview:

![Editing the map's background](../img/tutorials/t02_edit.jpg)

- **Brightness**, **Colour** (how strong the colours are), **Contrast**: drag the sliders.
- **Tint**: click through Warm, Cold, Red, Green, Blue, Gold, Purple.
- **Flip**: left-right, upside down, or both.
- **My picture on top**: optional, a picture of yours drawn over the game's (transparent parts let the game's show through).

We took brightness 0.15, tint **Cold**, flip **Left-right**. Press **Save the edit** and restart:

![The map with the edited background](../img/tutorials/t02_map_edited.jpg)

What was saved in `scmk.json` is only this:

```json
"pictures": {
  "switch": "mypack_on",
  "edit": {
    "images/scenes/map/map_bg.png": {"brightness": 0.15, "tint": "#a8c8ff", "flip": "horizontal"}
  }
}
```

When the game loads its picture, the kit changes it in memory. Your mod contains no copy of it.

## 5. Way two: link a picture of your own
**Link my picture** asks for your picture's name, then makes the folder for it and opens it:

![Linking a picture of yours](../img/tutorials/t02_link.jpg)

Make your picture in any editor (Paint works, GIMP or Krita are free):
- the same **size** as the game's (1920 x 1080 here), a `.png`;
- the name you gave, saved in the folder that opened (`mods\MyPack\assets\MyPack\`).

Paint it, use a photo of your own, anything that's yours. We made a starry sky. Restart:

![The map with our own starry background](../img/tutorials/t02_map_mine.jpg)

In `scmk.json`:

```json
"link": {"images/scenes/map/map_bg.png": "my_sky.png"}
```

(A link and an edit of the same picture: the edit is done on your picture.)

## 6. The switch
Your pack's tab has the switch players use, made for you:

![My Pack's page](../img/tutorials/t02_page.jpg)

Turn it off and restart: the game's own picture is back. Pictures change after a restart because the game keeps loaded pictures in memory.

## 7. More pictures
Repeat steps 3 to 5 for each picture. They all share the one switch. In your mod's folder:

```
mods\MyPack\
  mod.json        name, author, version
  README.txt      what players read in Modifications: write what your pack changes
  scmk.json       the switch, your edits and links
  assets\MyPack\  your own pictures, if you link any
```

Open `scmk.json` in Notepad to see how little it takes ([all of it explained](../nocode/NUMBERS_AND_RULES.md)). The desktop Mod Maker's **Pictures** tab edits the same links and edits.

## Before you share
- Write what the pack changes in `README.txt`, and the game version you made it for.
- Share only pictures you made. Edits of the game's pictures travel as settings, not as pictures; still, ask the game's creator if your edits change their art a lot.
- Zip the `MyPack` folder: [Sharing](../nocode/SHARING.md).

More about pictures: [Pictures](../nocode/PICTURES.md). Next: [change the game's texts](03_CHANGE_TEXTS.md).
