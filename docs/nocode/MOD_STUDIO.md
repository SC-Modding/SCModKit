# SC Mod Studio

SC Mod Studio is the desktop app that writes your mod's files for you: settings, rules, statuses, skills, numbers,
texts, pictures, machine translation, and rigs, with no code. The game also has a small **Mod Maker** inside it, for
picture packs, texts and simple skills while you play ([below](#the-in-game-mod-maker)). Both make the same mods; use
either, or both.

![SC Mod Studio with a mod open](../img/studio/studio_window.jpg)

## Start it
`tools/SCModStudio/app/sc-mod-studio.exe` in the modder download: double-click it. Keep `scmk-sidecar.exe` next to it (its helper, which it starts by itself). It needs nothing else: Windows 11 has WebView2, which draws its window; on Windows 10, if the window stays blank or doesn't open, install Microsoft's free WebView2 Runtime (Evergreen) from Microsoft's site and start it again. Windows may warn that it's from an unknown publisher, because it isn't signed. SC Mod Studio replaced the desktop Mod Maker in kit 0.9.13.

**Look** (at the bottom left) switches between dark, light and your PC's choice, and it remembers. Step by step: [tutorial 4](../tutorials/04_RULES_AND_NUMBERS.md).

The window: a toolbar at the top, the sections on the left, the section you chose in the middle, the open mod on the
right (its name, version, the game versions, its check, what it has, its files), messages at the bottom right.
- **Mod**: **Make new**: pick a kind (Rules, Numbers, Pictures) with **Choose**, then the **Folder name** (letters and numbers: it becomes the folder), the **Name**, the **Author** and where it **Goes in**, and **Make it**. **Recent** lists the mods you opened; **Open another...** opens any mod folder (the one with `mod.json`). The open mod's name, version, author, the game versions it's made for and its page title are under **The mod**, in the panel on the right.
- **Settings**: add switches, sliders, choices, headings and notes with the buttons under the list (**Switch**, **Slider**, **Choice**, **Heading**, **Note**); double-click a row or press **Edit** to change it, ▲ and ▼ to move it.
- **Rules**: **Rule** adds one with a form: when, only while (a switch), chance, up to three changes, a status to give, a notice. The list says each rule in words.
- **Statuses**: **Status** adds one with a form: its name and what it does in words (shown when the player points at it), its icon (one of the game's, or **Choose...** a picture you made), how many turns, up to two changes it makes every turn, the game's stats while it is on, a group and letters on the icon.
- **Skills**: **Skill** adds one with a form: its name and words, the menu, cost and what pays it, its target, up to three changes (`enemy.arousal` is the enemy she faces), a status it gives her, a status that greys it out, a cut-in and an icon (**Choose...**), and its line in the battle chat. Both lists say each one in words. [Skills and statuses](SKILLS_AND_STATUSES.md) has every field.
  **Choose...** copies your picture into `assets/<your mod>/`. It refuses any file in the game's folder, other mods' pictures there too (some are made from the game's art): the game's art can't go in a mod.
- **Numbers**: the game's numbers and their new values (**Number** adds one). **Load a game index...** offers the game's names in a list and shows the game's own value.
- **Texts**: a tab per language, each key and its new text (**Text** adds one).
- **Pictures**: switch the pack on, pick the switch that turns it on and off, and **Link** / **Edit** the game's pictures (the same links and edits as the in-game finder, crop included), with a preview of each: the game's picture is read where it is (choose the game in the toolbar), never copied. The Link and Edit forms show it too, as you type or choose the names, so you see which picture you are linking (and the edit on it) before **OK**.
- **scmk.json**: the file as it will be saved. You can edit it there too and press **Use this text**.
- **Translate** and **Convert** (under Tools): below.
- **Rigs** (under Scenes): a picture bent by bones, with reach circles, motion, a live preview, masks, and import and
  export: [Rigs](#rigs), below.
- The toolbar: **New**, **Open**, **Save**, **Check** (mistakes in plain words), **Try it in the game** (saves, copies your mod into the game's mods folder, switches it and SC Mod Kit on, and starts the game: choose the game in the toolbar first, **+** adds its folder), **Make the zip** (`<id>-<version>.zip`, ready to share; it refuses a mod with mistakes). The game list in the toolbar is also what the previews and Translate read the game's words from: the Studio never changes the game's files.
- Where your mod lives: a folder of yours (`Documents/MyMods`, say). The Studio never writes in the game's folder: it refuses to make a mod there, and only **Try it in the game** copies your mod in. A mod you made in the game's `mods` folder before (with the in-game Mod Maker, say): copy its folder somewhere of yours
  and **Open** the copy.

**Check** reads your mod the way the game will, and says what's wrong in plain words, in the panel on the right and at
the bottom:

![Check finds a mistake](../img/studio/studio_check.jpg)

The **scmk.json** section shows the whole file as it will be saved:

![The scmk.json section](../img/studio/studio_json.jpg)

Your mod's `README.txt` (what it does, shown to players in Modifications) is a plain text file in your mod's folder: write it in Notepad.

### The live link (since 0.8.0, SC Mod Kit 1.1)
The game **Try it in the game** starts stays linked to the Studio: any file you save in your mod's folder after that
(from the Studio, or from another program such as an image editor) shows in that game, half a second after the last
save, without restarting it. Next to **Save** the toolbar says whether the game is linked (**Linked**, **Waiting for
the game**, **Not linked**) and what the game did with your last save:
- **A rig** (any file of a rig scene the game has loaded: its `skeleton.json`, `skin.json`, `scene.json` or one of its
  pictures): the scene is read again at once, anywhere, the gallery too. "In the game: the rig changed". A rig file
  with a mistake isn't used: the scene stays as it was and the line says why ("Not applied: ...").
- **A picture**: the game drops its old copy and shows the new one. "In the game: the picture changed".
- **Anything else** (`scmk.json`, a `.rpy` file, a text): the game reloads its scripts (it saves, restarts its scripts
  and loads that save, so it comes back where it was, in a fight at the same turn). "In the game: reloaded". In a
  gallery replay the game can't do that: "Waiting: leave the gallery and it reloads", and it does when you leave. A
  script error shows the game's own error screen, as a restart would.
- `scmk.json` and `mod.json` with mistakes don't go ("Not sent: scmk.json has mistakes"): the game keeps the last good
  ones, and they go once you fix them.
- Only the game Try it started listens, and only to the mod you tried: a game started from its own exe, or one you
  played before, never does. Opening another mod or closing the Studio ends the link. When the game closes, the toolbar
  says **Not linked** (or "The game didn't answer"); **Try it in the game** starts it again. Try it while the linked game
  runs just saves: the game gets it from the link.
- A rig you open from a folder outside the linked mod doesn't go to the game (the Rigs section says so when you save
  it). The Convert section's **Try it** doesn't link: try your converted copy, then open it to work on it.

### mod.json
**Save** writes two files: `scmk.json` (everything above) and `mod.json`, the file SC Mod Kit and SCModStore both read
to know your mod:

```json
{
  "schema_version": 1,
  "id": "QuickFights",
  "name": "Quick Fights",
  "version": "0.1.0",
  "author": "you",
  "game": ">=0.15",
  "needs": {"SCModKit": ">=0.3"}
}
```

- `id` is your mod's folder name; **Name**, **Version**, **Author** and **Game** are the fields under **The mod**, in
  the panel on the right.
- `needs` lists the mods yours needs by their id. The Studio keeps `SCModKit` right for you: it raises it to 0.7.2 when
  your mod has skills or statuses, and writes the same range as `"kit"` in `scmk.json` for kits before 0.9.20, which
  can't read `mod.json`.
- Opening an older mod moves its `"game"` and `"needs"` from `scmk.json` into `mod.json` when you save. While `mod.json`
  has a mistake (Check names it), `scmk.json` keeps its copies, so the game still warns players.
- Another mod yours needs: add it to `needs` in Notepad, by its id (its folder's name), like `"SCMotion": ">=0.2.4"`,
  with the mod closed in the Studio (or open it again before you save there): the Studio saves the copy it read when
  it opened the mod. See [Numbers and rules](NUMBERS_AND_RULES.md).

### Translate
**Translate** (on the left) machine-translates your mod into the game's other languages (Russian, French, Spanish, German, Chinese), on your PC: nothing is sent anywhere.
- What it translates: `README.txt` (into `README.ru.txt` and so on, which players in that language see in Modifications), your page's title, the text, tip and choices of each setting, headings, notes, the notices of your rules, and the names, tooltips and chat lines of your skills and statuses. The numbers, rules and keys themselves are never touched.
- The first time, **Download the models...** gets the free translation models for the languages you ticked (65 to 200 MB each, once).
- With a game chosen in the toolbar, the game's own words are used for its menus, buttons and stats, as players already see them in their language.
- What it wrote is marked "(ML)", like the game's own machine-translated languages, and it never changes a text someone wrote in that language by hand. After you change the English, tick **Make my earlier machine translations again**.
- Changing a setting's English text drops its other languages (they no longer match): translate again.
- Read the result, or ask a player who knows the language: free models get the gist, not every word. The same tool works without the app: [Sharing](SHARING.md#machine-translation-on-your-pc).

### Convert a mod
**Convert** (on the left) is for a mod made with code but without SC Mod Kit, yours or one you maintain. It makes a copy that runs on the kit, change by change, in three steps. The mod itself is never changed. Step by step, with an example: [tutorial 11](../tutorials/11_MOVE_ONTO_THE_KIT.md).
1. **The mod:** its folder (the one with its `mod.json` and `.rpy` files), and **Preview**. The **Id for the kit** fills itself in: the id the mod's `mod.json` already has, else its name. The changes show by kind (game functions it patches, numbers and switches, settings the player chooses, keys, things that run at the game's moments, its folder, texts, `mod.json`), each in plain words, ticked. **Show the code** opens its code as it is and as the copy will have it, the changed lines marked. Untick a change to keep that code as it is. **Left for you** lists what the converter leaves to you, each with **How**, which opens the page of the docs that explains it.
2. **The copy:** where to put it (empty: `<folder>_kit` next to the mod), and **Make the copy**, with the changes ticked. The report is next to it (`CONVERT_REPORT.txt`); **The whole report** shows it in the window too.
3. **Try it:** with a game chosen at the top, **Try it in the game** puts the copy in the game's mods folder, switches it and SC Mod Kit on, switches the old mod off there (it stays in the folder), and starts the game. Test it, then share the copy.

All the rules the converter follows: [Moving your mod onto the kit](../code/CONVERT.md).

The game index for **Load a game index...**:

```
python -I tools/scmk_game_index.py --game "C:\Games\SaintlyCorruption" --out C:\mods\index
```

Then pick `C:\mods\index\game_index.json`.

## Rigs
**Rigs** (under Scenes) makes a **rig**: a picture bent by bones, as SC Motion's scenes are. Step by step:
[tutorial 8, your first rig](../tutorials/08_FIRST_RIG.md).

![A rig in the Studio: bones and reach circles](../img/studio/studio_rig.jpg)

At the top, as icons (since 0.11.0; each one's name and what it does show when you point at it):
- **Open a rig...** (the folder): a rig's folder (it has `skeleton.json` and `skin.json`; SC Motion's are in its `rigs` folder).
- **New rig...** (the plus): **Its folder** (a folder of yours without a rig in it: empty, or holding the picture you'll rig) and **The game's picture** it bends, by its name
  (`images/scenes/.../body.png`): choose the game in the toolbar first. One bone, **root**, starts in the middle. To
  rig a picture of your own instead, put it in the rig's folder, then **Its picture**, **Choose...**, **A file in the
  rig folder...** (the same size as the game's picture you started on).
- **Import a rig...** (the arrow down) and **Import Spine...** (the spine): a rig folder, or a Spine skeleton (`.json`) with the game picture it bends.
  **Export...** (the arrow up) copies the rig's files for the kit to an empty folder: `skeleton.json`, `skin.json`, `scene.json`,
  the files `scene.json` names (pictures, masks), and the paintings with their `maps.json` (since 0.9.0) and
  `mesh.json`.
  The Studio's own `studio.json`, `motion.json` and `masks.json` stay behind: keep the rig folder itself to go on
  editing.
- **Check** (the tick): the kit's own check on the rig's files. **Save the rig**, in words.

The tools, over the canvas, as icons too (since 0.11.0):
- **Zoom** (since 0.11.0): the mouse wheel zooms in and out around the pointer (up to 1600%), a drag with the middle
  button, or with **Space** held, moves the view, and **Fit** (the four corners) or a double-click with the middle
  button brings back the whole picture. The zoom shows beside **Fit**. Every tool works zoomed in, the brush too (its
  size stays in the picture's pixels), and **Motion** and **Preview** keep the same view.
- **Move** (the four arrows): drag a bone's pivot. **Add bone** (the bone with a plus, since 0.9.0): drag from the joint the part bends at to the tip of the
  part (a shoulder to its hand). The pivot goes at the joint, a reach circle covers the part, its parent is the bone
  that holds the joint, and the body's circle makes room for it. A click adds a bone where you click instead.
- **Circle** (the circle): a bone's **reach circle** (**Centre x, y**, **Radius**, and **Strength**, empty for 1): the parts of the
  picture inside it follow that bone, weighed against the other bones' circles. The rig's own fields: **Floor** (the
  first bone's least pull) and **Pinned top / bottom / left / right (px)**, edges that never move.
- **Mask** (the outline): a picture's shape, as polygons you click or from the picture's see-through parts, in one colour: for the
  parts that must not bend together (a hand over a body). The game's art is never copied: a mask is only its outline.
- **Paint** (the brush, since 0.9.0): choose a bone, then paint where it moves the picture, or **Erase** where it
  shouldn't, with the brush's **Size** and **Hardness** (since 0.11.0: 0 is the soft brush, fading from its middle; 100
  keeps full strength to 8 px from its rim, for an edge that bends cleanly: paint a sleeve's or a lock's edge hard). A sleeve on a bone of its own, painted to it, moves with that bone and not with
  the arm. The first stroke turns the bone's reach circle into paint, so the eraser can take any of it away: it clears
  the middle half of the brush completely, a faint pull too, and fades out to its edge (since 0.11.0; before, it only
  cleared the brush's very middle). Each stroke is one undo step. Saving builds the rig's mesh from the paintings (since 0.11.0), and the game draws a
  painting from it as painted at every quality; a kit from before the mesh draws it from `maps.json` at **High**,
  **Ultra** and **Extreme** and by soft circles made from it at **Light** and **Medium**.
- **Cut it out** (in Paint, for the chosen painted bone; since 0.11.0): the bone's part is cut out of the picture and
  moves as a piece of its own, its edge where it was painted over half strength (paint it hard for a clean cut; the bone's soft reach isn't cut), over what was behind it,
  which is filled. Her side no longer stretches after a sleeve that swings away. What fills the hole:
  - **Built-in** (the start): the game makes it from the pixels around the hole when the rig loads, in memory, never
    written: see-through where the background was, the art beside the hole carried in.
  - **A picture of your own**: **Export the hole...** writes `fill/<bone>_hole.png` (the hole's shape) and
    `fill/<bone>_start.png` (the hole's box as the game fills it); paint over the start picture in any program, save
    it, and **Use a picture...** takes it as `fill/<bone>.png` when it is the box's size.
  - **AI fill**: your own ComfyUI draws it (start it first; its address, `http://127.0.0.1:8188` at first, a
    checkpoint it has (**List**), and a few words of what's behind). **Make it**, **Again** for another, **Stop**. It
    works on while you do; the Studio never downloads a model. ComfyUI keeps the last picture sent in its `input`
    folder (`scmk_fill_crop.png`, written over each time); what it draws goes to its temp folder, which it clears as
    it starts.
  Preview and Motion draw the cut as the game does. A fill picture is made from the game's art, so it never goes out
  loose: **Make the zip** packs every rig's fills into `<mod id>_fills.rpa`. A kit before 1.4.0 plays the rig
  uncut.

  **Every picture of a scene** (since SC Mod Kit 1.4.5): the cut cuts every picture the rig bends (a scene's outfit
  stages, the pictures stacked over her body), and in the game the part moves over all of them. **Fills for** picks
  one of the scene's pictures (the rig's own first): Preview and the canvas show it, and Export the hole, Use a picture
  and AI fill make that picture's fill, in `fill/<picture>/` (`fill/legs_1/sleeve.png`). Each picture without a fill
  of its own gets the built-in one. **Skip this picture** leaves one uncut (an outfit layer whose part shouldn't move
  with the bone). **Check the rig** warns about a picture of the game named like the scene's that no layer catches:
  it would show above the parts. A rig cut before opens with its fills under its own picture and saves in the new
  form, which needs SC Mod Kit 1.4.5.

  **Pieces and PSD import** (since SC Mod Kit 1.4.5): the **Pieces** list (in Paint, under Cut it out) shows the rig's
  cut as named pieces in the order they're drawn, the first lowest; **Up** and **Down** move one (a cut bone is the
  piece of its name). A piece is cut by its art where it has art on a picture, else by its shape, else by its bone's
  painting; it bends with its bone, or with the body around it when it has none. In a scene, the list also shows the
  scene's other draws (the eyes riding a bone, a glove, another rig): move one up to draw it after a piece (saved as
  that layer's `"after"` in scene.json), so a torso piece can sit under the eyes. **Check the rig** warns about a
  piece without a bone drawn over one of them.
  - **Bring in a PSD...**: paint over the picture **Fills for** shows, in Krita, Photoshop or GIMP, each piece on a
    layer of its own (the arm drawn on past the shoulder, under the body, so lifting it shows no gap; a torso piece
    over the shoulder above it), save as PSD at the picture's size (8 bits a channel, RGB), and bring it in. Each
    layer shows what it becomes, guessed from its name and changeable before anything is written: a piece with its
    own art (the layer's pixels, drawn instead of the game's), a piece's shape only (a name ending " shape": cut from
    the game's pixels), a piece's fill (" fill"), or left out (the bottom layer, the game's picture you painted over,
    and hidden ones). A piece's bone is a bone of its name, or none, or the one you pick. Bring it in writes
    `art/<picture>/<piece>.png`, `piece/<piece>.png` and `fill/<picture>/<piece>.png`, and the PSD's order, bottom to
    top, becomes the pieces' order. Bring in a PSD again (or one for another picture) to update the pieces it names;
    the others stay. Blend modes, layer masks, clipping and effects are noted and drawn as plain layers; a PSD of
    another size is refused.
  - **Write a starting PSD...**: one at the picture's size with no art in it: an empty layer per piece, each
    painting or shape as a hidden white layer to paint over, and an empty bottom layer to put the game's picture in
    yourself.
  - **Use a picture...** (on a piece): its art on the picked picture from a PNG the picture's size, without a PSD.
  Art is your drawing over the game's art: like fills, it goes out only packed in `<mod id>_fills.rpa`. A PSD is a
  working file and never goes in the zip. A rig with pieces needs SC Mod Kit 1.4.5; an older kit plays it uncut.
- **Mesh** (the grid icon, since 0.11.0): the points the game bends the picture by, at the quality tier chosen in
  Preview, drawn over it, with how many ("High: 3,120 points of 3,600"). With a bone painted, **Save the rig** builds
  a mesh a tier: the tier's grid, its squares split small along every painted edge, so the edge bends where you
  painted it, at every tier (Light too); nothing to place or tune. It's saved as `mesh.json` beside the rig; a kit from
  before it ignores the file and bends the rig on its grid.
- **What moves** (the drop, since 0.9.0): the picture tinted by what each bone moves, each bone in its own colour (its dot and
  its row in **Bones** too). Point at a spot to read it in words ("Here: bone2 62%, root 38%").
- **Check the rig** (since 0.9.0, beside **Bones**): plain warnings, each with its fix: a reach circle that moves only
  a dot (**Place it again**), a body circle that holds every part still (**Make room**) and, since 0.11.0, an arm
  whose soft reach swings what the body holds, her head or her chest, when it turns ("bone2 pulls a little on what the
  body holds (up to 8%): it wobbles when bone2 moves"; **Fade it** fades that pull out over the body, never cutting
  it, so nothing tears; a bone drawn by its circle becomes painted, and the rig then needs SC Mod Kit 1.3.0). **Fix
  all** does every fix at once, as one undo step, then says what it did.
- **Motion** (the wave): the animations. **New animation...**, its **Stroke length (s)** and **Keys a stroke**. **Add a move**
  (since 0.9.0) gives the selected bone a move by name: **Swing up and down**, **Swing side to side**, **Slide**,
  **Bob**, **Wobble** and **Trail** (it follows its parent's turn a little late, swings past and settles: sleeves,
  hair), the direction worked out from the bone. **Pose it by dragging** (since 0.9.0): click a part's dot on the
  picture, drag it up, then drag it down, and it swings both sides of where it's drawn (**Shift** + drag slides it).
  Under **Fine-tune** each bone's channels (**x**, **y**, **turn**) show the moves as **generators**: **Push** (out and
  back once a stroke, with a **Lag**), **Wobble** (a shake), **Trail**, **Pose** and **Points** (values you type).
  **Edit its keys by hand** turns them into keys you change one by one, as numbers in a table. **The key bar** (since
  0.11.0), at the top of Motion's panel: a row for each bone the animation moves, its keys along the stroke. Drag a
  key sideways to change its time (to the hundredth of a second, never past its neighbours; the keys at the stroke's
  start and end stay: change the length in **Stroke length**), double-click a row for a key that holds the pose there (exactly at Light to Ultra; at Extreme, which plays a smooth
  curve through the keys, a new key bends that curve a little),
  click a key and press **Delete** to remove it, click the bar to go to that moment. An animation made with moves
  shows its keys greyed: **Edit its keys by hand** first.
- **Preview** (the eye): the rig played as the game plays it, with the kit's own shader and maths: the **Animation**, the
  **Quality** (Light to Extreme, as players choose), the scene's **Clock**, **Speed** and **Force**.

![The preview](../img/studio/studio_rig_preview.jpg)

A rig's files: `skeleton.json` (the bones and the animations), `skin.json` (the picture's size, the reach circles, the
painted bones' soft circles and the pins), `maps.json` (the paintings at the grid's points, for High and up),
`mesh.json` (a mesh a tier that follows the paintings, since 0.11.0),
`paint/<bone>.png` (each bone's painting, one colour, the paint in its see-through), `motion.json` (the generators,
the Studio's), `studio.json` (which picture it bends) and `masks.json` (the masks you drew). The rig keeps only the picture's path: a game picture is read from the game each time, so nothing
of the game's goes into your mod. To make a rig move in a scene, `scene.json` says which pictures it bends and when:
step by step in [A new scene by reference](../tutorials/09_NEW_SCENE.md) and [Rigging a game scene for SC
Motion](../tutorials/10_RIG_A_GAME_SCENE.md); every key in [Rig files](../code/RIG_FORMAT.md).

## The in-game Mod Maker

1. Modifications > SC Mod Kit > **Options**, the **Game** page.
2. At the bottom, switch on **I make mods**. A **Make mods** tab appears on the left, in five parts: the buttons at its top pick **Make a new mod**, **Picture finder**, **Text finder**, **Skills and statuses** or **Check my mods**.

Step by step with pictures: [tutorial 2, a picture pack](../tutorials/02_PICTURE_PACK.md) and [tutorial 3, texts](../tutorials/03_CHANGE_TEXTS.md).

### Make a new mod
Pick the **Kind** (click to change it):
- **Rules**: when something happens, change the heroine's numbers (starts as "stamina back after an orgasm");
- **Numbers**: give some of the game's numbers new values (starts with shorter battle close-up pauses);
- **Pictures**: a picture pack with an on/off switch.

Write a **Name** in Latin letters (it becomes the folder: "Quick Fights" makes `mods/QuickFights`) and **Your name**, then **Make it and restart**. The game restarts with your mod switched on, and its page is in the kit window.

### Changes go to
The finders save into one of your enabled mods that has an `scmk.json`: the **Changes go to** row shows which. Click it to pick another.

### Picture finder
While playing, where the picture is on screen, press **F7** (change it on the Keys page): the window opens on the Picture finder. Or open it yourself and press **Find the pictures on screen**. You get the name and size of every picture that was on screen, each with two buttons:
- **Link my picture**: give your picture's name; the kit makes its folder in your mod and opens it. Put your picture there (the same size as the game's) and restart.
- **Edit in the game**: brightness, colour, contrast, tint, flip and a picture of yours on top, with a live preview. **Save the edit**; it shows after a restart.

Both are saved in your `scmk.json` as references to the game's picture: the game's art is never copied. See [Pictures](PICTURES.md).

### Text finder
Type a word you see in the game (2 letters or more) and press **Search the texts**. Short texts (buttons, names) come first. Click one, write the new text, **Save in my mod**. It shows at once, and your mod applies it from then on. See [Texts](TEXTS.md).

### Skills and statuses
Lists your mod's skills and statuses, one line each ("Calming Word: willpower 30, enemy arousal -15, gives Calm"), and any mistake in them. Below is **A new skill**, a short form for the common case:
- **Name**, the **Menu** it is in (Willpower, or Attack: click to change) and its **Cost** (paid in willpower or stamina, like the menu);
- one change: **Changes** what (the enemy's arousal, stamina or fatigue, or one of her numbers: click to change), **How** (lowers it or raises it) and **By** how much;
- **Wait (turns)**: after she uses it, how many turns before she can again. The kit makes a status of that name for the wait, which greys the skill out while it's on. 0 or empty: no wait.

**Save the skill in my mod** writes it in your `scmk.json`; restart the game to use it. A cut-in, an icon of yours, a status that does something each turn and more than one change are in SC Mod Studio, or in `scmk.json` itself: [Skills and statuses](SKILLS_AND_STATUSES.md).

### Check my mods
Reads the `scmk.json` of each of your enabled mods and lists any mistake, in plain words, with its line.

For everything else (rules, sliders, numbers) edit the mod's `scmk.json` in Notepad ([Numbers and rules](NUMBERS_AND_RULES.md)) or use SC Mod Studio. Restart the game to see changes to `scmk.json`.
