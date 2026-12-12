# Rig files: every key

A rig is a few JSON files in one folder. The kit reads three of them: the bones and their moves (`skeleton.json`), how
far each bone pulls on the picture (`skin.json`), and, for a scene, which of the game's pictures the rig draws and how
(`scene.json`). SC Mod Studio adds three of its own, which the game never reads. Nothing in a rig is a picture: a game
picture is named by its path and read from the game each time.

Step by step: [Your first rig](../tutorials/08_FIRST_RIG.md), [A new scene by reference](../tutorials/09_NEW_SCENE.md)
and [Rigging a game scene for SC Motion](../tutorials/10_RIG_A_GAME_SCENE.md). The calls that load them:
[API.md, "Motion"](API.md#motion).

Everything is checked when it loads. A wrong file, a key a draw doesn't have, a bone the skeleton doesn't have: the
rig (or the rig scene) isn't used, one line in your mod's log says why, and the game's pictures show as they are.

Coordinates: `skeleton.json` is Spine's, its origin at the picture's centre and y up. `skin.json` and `scene.json`
are the picture's pixels, from its top left, y down.

## skeleton.json

Spine-style (the JSON Spine exports, a small part of it): bones, and animations that move them.

```json
{"bones": [{"name": "root"},
           {"name": "chest", "parent": "root", "x": 0, "y": 120},
           {"name": "neck", "parent": "chest", "x": 0, "y": 160, "rotation": 0}],
 "animations": {"breathe": {"bones": {
     "chest": {"translate": [{"time": 0, "x": 0, "y": 0}, {"time": 0.4, "x": 0, "y": 4}, {"time": 0.8, "x": 0, "y": 0}]},
     "neck": {"rotate": [{"time": 0, "value": 0}, {"time": 0.5, "value": 2}, {"time": 0.8, "value": 0}]}}}}}
```

| Key | What it is |
|---|---|
| `"skeleton"` | Spine's header: `"spine"` (its version), `"width"` and `"height"` (the picture's size); SC Mod Studio adds `"made_by"`. The kit doesn't read it |
| `"bones"` | the list of bones, a parent before its children |
| `"name"` | a bone's name, once in the skeleton |
| `"parent"` | the bone it hangs from; left out for the first (the root) |
| `"x"`, `"y"` | where the bone sits, from its parent (Spine's units: pixels, y up); 0 if left out |
| `"rotation"` | its turn in degrees, counter-clockwise; 0 if left out |
| `"animations"` | `{name: {"bones": {...}}}`, at least one; the first is the rig's own animation |
| `"translate"` | a bone's moves: keys `{"time": s, "x": dx, "y": dy}`, from where the bone sits |
| `"rotate"` | a bone's turns: keys `{"time": s, "value": degrees}` (`"value"`), counter-clockwise; `"angle"` (Spine 3's name) is read too |
| `"time"` | the key's time in seconds; the last key's time is the animation's length, one stroke |
| `"curve"` | `"stepped"` holds the key until the next one; anything else plays straight between keys (Spine's bezier curves too) |

- The last key of a loop is the same as its first, so the stroke starts again with no jump.
- At Extreme the keys play on smooth curves through them, round the seam of a loop.
- Not read: meshes, slots, scale, shear, constraints, events.

## skin.json

How much each bone pulls on each part of the picture: a circle per bone. A point of the picture follows the bones
whose circles reach it, more the nearer it is to their centres; the first bone holds what no other reaches.

```json
{"size": [1920, 1080],
 "skin": {"root": [960, 700, 420], "chest": [960, 430, 260], "neck": [960, 260, 150, 40]},
 "root_floor": 0.02, "pin": {"bottom": 120}, "detail": ["neck"], "deep": 0.4,
 "lips": [1010, 300]}
```

| Key | What it is |
|---|---|
| `"size"` | `[width, height]`: the picture's size in pixels, whole numbers |
| `"skin"` | `{bone: [x, y, radius]}` or `[x, y, radius, strength]`: the circle's centre and radius in pixels; strength (1 if left out) makes a bone pull harder than its neighbours where they overlap (a face that must not part from the body: 40). Up to 24 bones; each one the skeleton has |
| `"root_floor"` | how much the first bone holds everywhere, above 0; 0.02 if left out |
| `"dabs"` | `{bone: [[x, y, radius, strength], ...]}`: a bone's painting as soft circles, each added to its pull the way its circle is (`exp(-d^2 / r^2) * strength`); each bone one with a circle in `"skin"`; 8 a bone and 32 a skin at most; a bone a quality tier leaves out takes its dabs with it. SC Mod Studio's Paint makes them (full paint is strength 20). Needs SC Mod Kit 1.3.0 |
| `"maps"` | a file name beside the skin (SC Mod Studio writes `maps.json`): `{"format": 1, "size": [w, h], "grids": {"65x37": {bone: base64}, "97x55": ..., "129x73": ...}}`, each value one byte a grid point (rows down, then across; point `j * cols + i` at `(i * w / (cols - 1), j * h / (rows - 1))`), the painting there, its pull `byte / 255 * 20`. At High, Ultra and Extreme a painted bone is drawn by it instead of its circle and dabs, on a layer whose grid is in the file; 16 bones at most. Anything wrong in it leaves the rig on its dabs, with one line in the log. Needs SC Mod Kit 1.3.0 |
| `"mesh"` | a file name beside the skin (SC Mod Studio writes `mesh.json`): `{"format": 1, "size": [w, h], "tiers": {"light": {...}, "medium", "high", "ultra", "extreme"}}`, each tier `{"points": base64, "triangles": base64, "bones": [bone, ...], "values": {bone: base64}}`: the points as little-endian float32 x, y pairs (picture pixels), the triangles as little-endian uint32 point indices (three a triangle), each painted bone's value one byte a point (its pull `byte / 255 * 20`). At every tier the file has, the rig is drawn on that mesh, its painted bones by these values (16 at most), the others by their circles and dabs; a point between mesh points takes its triangle's values straight between its three corners. SC Mod Studio builds it from the paintings on save: many points along a painted edge, few elsewhere, so the edge bends where it was painted. Anything wrong in it leaves the rig as it was without it, with one line in the log; an older kit ignores the key. Needs the kit 1.4.0 |
| `"cuts"` | painted parts cut out of every picture the rig bends, each moving as a piece of its own over everything the scene's rig draws, over what was behind it, which is filled: `{"bones": {bone: {}}, "fills": {picture: {bone: {"fill": file, "at": [x, y]}}}, "skip": [picture, ...]}`. Each bone is a painted bone of the skin (its `paint/<bone>.png` ships with the rig), never its first; its painting is the part's shape on every picture, where it's over half (a bone's soft reach, its circle turned into paint, isn't cut out with it). A picture is named by its game path (`"images/scenes/rite/legs_1.png"`; a game image is known by its file), or by a file beside the skin. `"fills"`: prepared fills by picture, then bone: a picture (RGBA) of the hole's box placed at `"at"` (picture pixels), beside the skin (SC Mod Studio writes `fill/<picture>/<bone>.png`); a picture or bone without one gets the built-in fill, made from the pixels around the hole, in memory (never written), when the scene first comes on. `"skip"`: pictures drawn as they are, never cut. A picture with nothing under the cut (see-through there) is drawn uncut, and a see-through pixel under a cut stays see-through (nothing was in front of it). In a rig scene the lowest picture the rig catches draws the whole stack: every caught picture's base in the game's order (placed as its layer's `"place"` says), then every cut part, so a part is drawn over everything the scene's rig draws; during a plain dissolve the kit fades the old stack into the new itself; during any other transition, or if anything goes wrong (one line in the log), each picture draws itself with its parts over it alone. Without a scene, the picture the rig is shown with is cut. The 1.4.0 form, `{"picture": the one picture cut, "bones": {bone: {} or {"fill": "fill/<bone>.png", "at": [x, y]}}}`, still reads as before (that picture only, its parts over it alone). A fill ships only packed in the mod's .rpa (SC Mod Studio packs it in `<mod id>_fills.rpa`). Anything wrong leaves that bone uncut (a missing fill: the built-in one), with one line in the log; an older kit plays the rig uncut. **Pieces** (the pieces form): `{"pieces": [{"name": name, "bone": bone, "shape": "piece/<name>.png", "art": {picture: {"file": "art/<picture>/<name>.png", "at": [x, y]}}}, ...], "fills": {picture: {piece: {"fill": file, "at": [x, y]}}}, "skip": [...]}`, the list's order the drawing order. A piece's name is small letters, digits and `_`, a letter first, once in the list. It needs a `"bone"` (a painted bone of the skin, never its first; pieces may share one) or a `"shape"` (a mask the picture's size, the piece where it isn't see-through, its alpha the cut's), or both. `"art"`: the modder's own drawing of the piece on that picture, a picture of its box placed at `"at"`, drawn instead of the game's pixels; on that picture its coverage is the piece's shape, so an arm drawn on past the shoulder, under the body, is cut there and its hole filled. A picture without art for a piece cuts the game's pixels in the piece's `"shape"`, else its bone's painting. A piece with a bone bends with the whole skin; where it has art or a shape, its pixels past its bone's painting take the weights of the nearest point painted over half, so the overlap moves as the arm's edge does. A piece without a bone bends as the body around it (a torso piece over the shoulder, cut from the picture as it was, hides the arm's overlap at rest). In the stack: every caught picture's base, then for each piece in order its part from every caught picture in the game's order, a scene layer's `"after"` placing its draws among them. Fills are keyed by piece. Art ships only packed, in `<mod id>_fills.rpa` with the fills; shapes ship with the rig like paintings. Anything wrong (a missing or wrong-sized file, a bone the skin doesn't have, a name twice) leaves that piece out with one line in the log; the `"bones"` form and the 1.4.0 form read as pieces named after their bones. Needs the kit 1.4.5 (the 1.4.0 form: 1.4.0); kits 1.4.0 and before 1.4.5 play a rig in the pieces form uncut |
| `"pin"` | `{"left" | "right" | "top" | "bottom": pixels}`: the bending fades out over that many pixels from that edge, so a picture cut off by the screen's edge stays put there |
| `"detail"` | bones a low quality tier may leave out of the skin (not the first) |
| `"deep"` | seconds into the stroke where its deepest moment is (a held pose stays there); left out, the moment the skin moves furthest |
| `"springs"` | live springs at Extreme, see below |
| any other name | a named point `[x, y]`, for a scene's `"follow"` and `"needs"` (`"lips": [1010, 300]`) |

### Springs

`"springs": {"breast": {"follow": "chest", "k": 180, "c": 11, "scale": [1.6, -1.1], "lag": 0.016}}`: at Extreme the
bone swings live on a damped spring behind the sideways move of the bone it follows. Below Extreme the bone's own keys
play: bake them with the same spring, so both agree.

| Key | What it is |
|---|---|
| `"follow"` | the bone whose move it swings behind (against the skeleton's first bone) |
| `"k"` | the spring's stiffness, above 0 |
| `"c"` | its damping, 0 or more |
| `"scale"` | `[x, y]`: how far it moves for how far it lags, as a local move |
| `"lag"` | seconds: it chases where the followed bone was that long ago; 0 if left out |

## scene.json

A scene on a rig as data: which of the game's pictures the rig draws, how, and when. Loaded with
`scmk.motion.rig_scene(path)`, by SC Motion (`scm_rig_add`), or by a new scene's `"rig"`. Its files are named relative
to its own folder.

```json
{
  "format": 1,
  "skeleton": "skeleton.json",
  "skin": "skin.json",
  "anim": "breathe",
  "images": "down_",
  "when": {"store": "current_scene.body", "is": "down_body"},
  "anims": [{"anim": "breathe", "strokes": 4}],
  "layers": [
    {"for": {"image": "body"}, "draw": {"skin": "self"}},
    {"for": {"image_prefix": "strip_"}, "draw": {"skin": "self"}},
    {"for": {"image": "legs"}, "draw": {"skin": "self"}},
    {"for": {"image": "head"}, "draw": {"ride": "neck", "bend": true}}
  ]
}
```

This one is tutorial 10's, the fight's down picture breathing.

### The scene

| Key | What it is |
|---|---|
| `"format"` | `1` |
| `"skeleton"`, `"skin"` | the rig's two files |
| `"anim"` | the skeleton's animation it plays; the first if left out, or, loaded without a clock (a new scene's `"rig"`), the first with a length. A rig made in SC Mod Studio starts with `still` (no keys, no length): name yours, so the scene plays the one you mean wherever it's loaded |
| `"images"` | the prefix of the game's image names it draws (`"down_"`: `down_body` is `"body"` to a layer) |
| `"files"` | the folder of the picture files the game's screens add by path (`"images/scenes/down/"`) |
| `"when"` | the scene's phase where the rig draws (see When); always, if left out |
| `"when_fn"` | instead, the name of a function in the store that gives True where it draws |
| `"anims"` | which animation plays, each frame (see Animations) |
| `"clock"` | `{"offset": strokes}`: starts that far into the stroke |
| `"hold"` | `{"run": name, "freeze": name}`, store names: while `run` is False the pose stays, at the deepest moment if `freeze` isn't None, at rest otherwise |
| `"amount_max"` | the force it goes up to: a force above it is drawn as this |
| `"needs"` | `{"bones": [...], "points": [...], "files": [...], "rigs": [...]}`: checked when it loads |
| `"pictures"` | pictures of your own (or the game's by path) a draw can use, by name (see Pictures) |
| `"rigs"` | small rigs of the scene's own (see Small rigs) |
| `"layers"` | the list of layers: each catches one of the game's pictures and draws it |

### When

Wherever a `"when"` goes (the scene, a layer, an `"anims"` entry, a draw):

| Form | Holds while |
|---|---|
| `{"store": "current_scene.body", "is": "down_body"}` | that store value is `"is"` |
| `{"store": "...", "in": ["a", "b"]}` | it is one of `"in"` |
| `"shows"`: `{"shows": "body_2.png"}` or `{"shows": [names]}` | one of those pictures of the game is on screen (a layer drew it in the last quarter second); each name one a layer catches |

`"store"` is a dotted name in the game's store (`"current_scene.partner"`).

### Layers

`{"for": {...}, "when": {...}, "draw": {...}, "place": {...}}`. The first layer whose `"for"` fits a picture draws it; a
picture no layer catches is the game's own, untouched. A layer's own `"when"`: the rig draws that picture only while it
holds, the game's picture otherwise.

`"place"` (since 1.4.5, read only when the rig cuts every picture, see `"cuts"`): how the game places this layer's
pictures for good, which the stack keeps when it draws them inside the lowest picture's place: `{"zoom": z, "align":
[x, y]}` (as an ATL transform's `zoom` and `align`) or `{"matrix": [a, b, c, d, tx, ty]}`. Underdecks Rite's legs, drawn
`at underdecks_rite_legs_idle`, are `{"zoom": 1.02, "align": [0.5, 1.0]}`. A movement the game puts on one picture
alone (a shake) isn't kept. A wrong one is said once in the log and left out. A game picture drawn between the
scene's that no layer catches would show above the parts: catch it with a layer.

`"after"` (since 1.4.5, read only when the rig cuts every picture and its `"cuts"` has that piece): the name of a
piece of the rig's cut. The layer's draws (eyes riding `neck`, a glove, another rig, frames) are drawn in the stack
right after that piece's parts and under the pieces after it, so a torso piece can sit under the eyes riding the
neck. Without it a layer is drawn among the pictures, under every piece. A piece the rig doesn't have: one line in the
log, drawn among the pictures. While a transition other than a plain dissolve runs, or if the stack fails, each picture
draws itself and its parts, in order, over it alone.

| `"for"` | Catches |
|---|---|
| `"image"` | the game's image of that name after `"images"` |
| `"image_prefix"` | every image whose name after `"images"` starts so |
| `"file"` | the file of that name in `"files"`, added by a screen |
| `"file_prefix"` | every file there whose name starts so |

### Draws

A draw is one kind, with that kind's keys only (any other is a misspelling and refused). The picture `"self"` is the
game's own picture the layer caught; another name is one of `"pictures"`.

| Kind | Keys | Draws |
|---|---|---|
| `"skin"` | `"skin": picture` | the picture bent by the skin (a picture of `"pictures"` is bent once a frame, however many layers use it) |
| `"ride"` | `"ride": bone`, `"picture"`, `"bend"`, `"move"`, `"follow"`, `"edge"`, `"grid"` | the picture riding one bone: `"bend": true` bends it with the skin too while the tier draws that bone (a head); `"move": "translate"` only moves it (no turn); with it, `"follow": point` adds that point's up and down move, `"edge": [x0, x1]` moves it less toward the right edge, `"grid": knob` names the quality knob for its mesh |
| `"mask"` | `"mask"`: a draw; `"shape"`: a draw, or `{"ref": n}` | a draw seen through a shape; `"ref"` reuses the group's n-th item |
| `"cut"` | `"cut": picture` | a picture with its `"cut"` rectangle, where it was |
| `"frames"` | `"frames": set`, `"ride"`, `"offset"`, `"loop"`, `"strokes"` | one picture of a set: the one for how deep the stroke is now (the first at rest, the last at the deepest moment), riding the bone if given; `"offset"` strokes on (0 to below 1); `"loop": true` plays first to last and round again; `"strokes": n` takes n clock strokes for one of its own |
| `"rig"` | `"rig": name`, `"picture"`, `"ride"`, `"offset"` | the picture bent by one of the scene's small rigs, posed by its animation at the scene's clock, riding the main rig's bone if given |
| `"group"` | `"group": [draws]` | the draws stacked, first at the bottom |

Any draw also takes `"tier": knob` (kept only where that quality knob is true, `"outline"` or `"cum_skinned"`),
`"when"` (kept only while it holds) and `"else": draw` (drawn otherwise).

### Animations

`"anims": [{"when": {...}, "anim": "pussy"}, {"anim": "idle"}]`: each frame, the first entry whose `"when"` holds
picks the animation; the last, with none, is the fallback.

| Key | What it is |
|---|---|
| `"anim"` | the skeleton's animation |
| `"when"` | when this entry holds |
| `"pace"` | a whole number of its strokes per clock stroke (2: twice as fast); 1 if left out |
| `"strokes"` | instead, a whole number of clock strokes for one of its own (4: four times slower); not with `"pace"` |
| `"mix"` | `true`: added on top of the animation picked while its own `"when"` holds (two parts of a scene moving at once) |
| `"deep"` | the share of the stroke (0 to below 1) where it is deepest, where a frozen hold stays; one per animation |

### Pictures

`"pictures": {name: {...}}`. A path without a folder is in the rig's folder; every file is checked when it loads.

| Key | What it is |
|---|---|
| `"file"` | the picture's path |
| `"crop"` | `"rig"`: cut to the rig's size |
| `"cut"` | `[x, y, w, h]`: only that rectangle, for a `"cut"` draw |
| `"at"` | `[x, y]`: where a smaller picture's top left goes on the rig's picture |
| `"matrix"` | `[a, b, c, d, tx, ty]`: laid out by that fixed affine, (x, y) to (a x + b y + tx, c x + d y + ty), after `"at"` |
| `"frames"` | instead of `"file"`, a set: `"img/my/f{:02d}.webp"`, one `{}` for the number |
| `"count"` | how many frames the set has (from 0) |

A set of frames takes `"at"` and no `"matrix"`.

### Small rigs

`"rigs": {"tongue": {"skeleton": "tongue/skeleton.json", "skin": "tongue/skin.json", "anim": "lick", "strokes": 1}}`:
each made on a picture the size of the scene's (another size is refused), drawn with a `"rig"` draw.

## The Studio's files

SC Mod Studio keeps these next to the rig. The game never reads them, and the Studio's Export leaves them out.

| File | Keys | What it is |
|---|---|---|
| `studio.json` | `"format": 1`, `"picture": {"game": path}` or `{"file": name}` | the picture the rig bends: a game picture by its path, or a file in the rig's folder |
| `motion.json` | `"format": 1`, `"animations": {name: {"per_stroke": n, "bones": {bone: {"x" | "y" | "turn": [moves]}}}}` | the generators of each animation, which the Studio bakes into `skeleton.json`'s keys (`per_stroke` keys a stroke). A move is `{"kind": "push", "amount", "lag"}`, `{"kind": "wobble", "amount", "lag", "shift", "k", "c", "gain"}` or `{"kind": "points", "points": [[t, value], ...]}`; x and y in pixels (y down), turn in degrees clockwise, lag and shift in parts of a stroke |
| `masks.json` | `"format": 1`, `"masks": {file: {"from": "polygon", "points", "feather", "colour"} or {"from": "alpha", "picture", "threshold", "box", "feather", "colour"}}` | how each mask PNG was made: one colour, the shape only, never a picture's colours |
| `*.psd` | (a layered picture) | a modder's working file, painted over the game's picture and brought in with SC Mod Studio's Bring in a PSD... (since 1.4.5): its layers become pieces, their art and fills. Never shipped, never packed. The art it gives (`art/<picture>/<piece>.png`) is a rig file (`"cuts"`) and ships only packed, in `<mod id>_fills.rpa` |
| `fill/<bone>_hole.png`, `fill/<bone>_start.png` | (pictures) | Export the hole's working files for a cut part (since 1.4.0): the hole's shape over its box, and the box as the game fills it, to paint over and save as `fill/<bone>.png`. Never shipped. `fill/<bone>.png` itself is a rig file (`"cuts"`), made from the game's art: it ships only packed (Make the zip puts the fills in `<mod id>_fills.rpa`) |
