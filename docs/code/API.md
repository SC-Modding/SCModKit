# SC Mod Kit by topic (0.9.19)

How the kit's parts fit together, for coded mods. Every function with all its arguments: [the reference](../reference/API_REFERENCE.md). Mods without code (pictures, texts, numbers, rules) need none of this: [Start here](../START_HERE.md).

Common tasks, and where they are below (each assumes `MYMOD = scmk.register(...)` from the template):

| To | Use |
|---|---|
| change a number when something happens | an [event](#events), or a rule in `scmk.json` without code |
| change what a game function does | a [hook](#hooks), when no event fits |
| put a window, a panel or a button on screen | [`scmk.ui.Window`, `Hud`, `Widget`](#screens), `attach_screen` |
| do something only in a playthrough | [`scmk.game.in_game()`](#the-game-and-other-mods) |
| give the heroine or an enemy a status of your own | [`MYMOD.status`, `scmk.status`](#statuses) |
| add a skill to the heroine's battle menu | [`MYMOD.skill`](#skills) |
| change which sex events enemies pick, or a picture in one | [`MYMOD.scene_pool`, `MYMOD.scene_picture`](#scenes) |
| talk to another mod | your own [event](#events) |
| let players turn a feature on and off | a [settings](#settings) toggle |
| add a key | [`MYMOD.key`](#keys) |
| show your own picture, swap or edit one of the game's | [Files](#files) |
| run only when another mod or some content is there | [`has_mod`](#the-game-and-other-mods), [`"needs"` in mod.json](#register), [`has_replay`](#content-only-some-builds-have) |
| ship files locked to content only some builds have | [Content only some builds have](#content-only-some-builds-have) |
| texts in several languages | [Texts in the player's language](#texts-in-the-players-language) |
| tell the player something went wrong, code that may fail | [Logs, warnings, the error guard](#logs-warnings-the-error-guard) |

## Basics

The kit gets ready at `init -900` (see [How a mod loads](LIFECYCLE.md)). Use it from `init -899` or later; the template uses `init 10`. Always check that it's there, so your mod still loads without it:

```python
init 10 python:
    if "scmk" in globals():
        MYMOD = scmk.register("MyMod", version="1.0.0")
        ...
```

Everything in `init python` shares one namespace with the game and with every other mod, so prefix your own names (`mymod_...`, `MYMOD_...`). A test mod that named a variable `_p` replaced Ren'Py's own `_p()`, and the game crashed at start-up.

## Register

```python
init 10 python:
    if "scmk" in globals():
        MYMOD = scmk.register("MyMod", version="1.0.0", kit=">=0.9.20")
```

- **id**: use your mod folder name (letters, digits, `_` and `-`).
- **name**: by default, the `name` from your mod.json.

What your mod needs goes in its `mod.json`, the one file SC Mod Kit and SCModStore both read (format 1):

```json
{
  "schema_version": 1,
  "id": "MyMod",
  "name": "My Mod",
  "version": "1.0.0",
  "author": "you",
  "game": ">=0.15",
  "needs": {"SCModKit": ">=0.9.20", "RaiseArms": ">=1.0"}
}
```

- **id** is your folder's name, and never changes. **version** is digits and dots only (`1.2.0`, no `-beta`).
- **game** and every mod in **needs** (by its id, `"SCModKit"` included) take ranges: `">=0.15"`, `">=1.0,<2"`, `"==0.15"`; a bare version means `>=`, an empty one any.
- A `game` or another mod's range that doesn't match only warns, so the player knows why something may not work. An older kit than `"SCModKit"` asks keeps your mod off (`MYMOD.enabled` is False) and tells the player to update the kit.
- A mod without the kit (no `scmk.register`) gets the same warnings from its `mod.json`, when the kit is installed.
- `register`'s `game=`, `needs=` and `kit=` (and `"game"`, `"needs"`, `"kit"` in `scmk.json`) are the older way: the kit still reads them when `mod.json` doesn't say, and writes a line to your log asking you to move them. Keep `kit=` (or `"kit"`) only so kits before 0.9.20, which can't read `mod.json`, switch your mod off too, and keep it equal to `mod.json`'s `"SCModKit"`.
- `scmk.mod_info("OtherMod")` gives another mod's `mod.json`; `scmk.mod_json_check(text)` checks one.

## The game and other mods

| Call | Gives |
|---|---|
| `scmk.has_mod("Raise Arms", ">=1.0")` | True if enabled (kit id, folder, or mod.json id or name, any case) and the version matches |
| `scmk.mod_version("RaiseArms")` | its version or None |
| `scmk.game_version()` | `"0.15"` |
| `scmk.has_label("some_label")` | the game has this label |
| `scmk.has_replay("some_entry")` | the gallery has this entry (content only some builds have) |
| `scmk.version_ok(have, spec)` | compare versions yourself |
| `scmk.game.in_game()` | a playthrough runs (not the main menu, not a gallery replay) |
| `scmk.game.hero`, `scmk.game.day` | the heroine and the day, or None outside a playthrough |
| `scmk.game.in_battle()`, `scmk.game.normal_difficulty()`, `scmk.game.can_save()` | |

## Stats

```python
scmk.stats.get("hero", "stamina")                 # None if the game has no such number
scmk.stats.set("hero", "willpower", 40)           # through the game's setter, its limits apply
scmk.stats.max("hero", "stamina")                 # the most it can be now
scmk.stats.get(enemy, "arousal", 0)               # any heroine or enemy object
```

- Use these instead of `hero.stamina` when you want your mod to survive a game update: a number the game renamed or dropped gives your default and one line in the kit's log, not a crash.
- `max` knows the game's own limits: momentum, corruption, fatigue and arousal stop at 100 (enemies have no maximum arousal of their own).

## Battles

| Call | Gives |
|---|---|
| `scmk.battle.turn()` | the turn number, None outside a battle or event scene |
| `scmk.battle.enemies()`, `scmk.battle.current_enemy()` | the enemies in it (a list), the one the heroine faces |
| `scmk.battle.sex_event()` | None, or `.scene`, `.desire`, `.position` and `.enemy` of the sex event that is on |

With the events `turn_start`, `turn_end`, `lewd_shown`, `cum_shown`, `sex_start` and `sex_end` below (`examples/BattleJournal` uses them).

## Statuses

```python
def mymod_calm_tick(e):
    scmk.stats.set(e.who, "stamina", scmk.stats.get(e.who, "stamina", 0) + 5)

MYMOD_CALM = MYMOD.status("mymod_calm", icon=MYMOD.asset("calm.png"), duration=3,
                          stats={PERK_STAT_EVADE_MODIFIER: 0.1}, every_turn=mymod_calm_tick,
                          tags=[STATUS_TAG_BATTLE])

scmk.status.give("hero", MYMOD_CALM)              # on her; already on: back to its full 3 turns
scmk.status.has("hero", "mymod_calm")             # True while it is on
scmk.status.take("hero", "mymod_calm")            # off
```

- It is the game's own kind of status: the game shows its icon in the heroine's (or the enemy's) row, counts its turns, applies its `stats` and shows the tooltip. Make it at init, once.
- Texts in your mod's texts: `status.<key>` is the tooltip, written like the game's (`"{size=+3}Calm{/size}
{i}What it does.{/i}"`); the game adds the effect lines. `status.<key>_abbreviation` (a letter or two on the icon) is optional.
- `icon`: your own 50 x 50 picture under `assets/<id>/`, or one of the game's by name (`"debuff"`, `"defence"`, `"stun"`...).
- `every_turn(e)` runs once a turn while it is on, at the game's own tick (`e.who`, `e.hero`, `e.status`, `e.turns_left`). The heroine still acts. For a status that makes her (or an enemy) lose the turn like the game's stun, use `skips_turn=True`.
- Give your keys your mod's prefix (`mymod_calm`): a key the game or another mod already has is refused with a plain warning.
- `scmk.status.give`, `take` and `has` work for the game's statuses too (`scmk.status.has("hero", "stun")`). Unlike the game, `give` puts a status that is already on back to its full duration (`refresh=False`: the game's way).
- `STATUS_TAG_BATTLE` makes the game take it off when the battle ends. A save with your status loads without your mod: the kit takes the status off as it loads.

## Skills

```python
def mymod_calming_word(e):
    scmk.stats.set(e.enemy, "arousal", scmk.stats.get(e.enemy, "arousal", 0) - 15)
    e.message(MYMOD.text("calming_word_done"))

MYMOD.skill("mymod_calming_word", menu="willpower", cost=30, cost_type="willpower", target="enemy",
            run=mymod_calming_word, cutin=MYMOD.asset("cutin.png"), icon=MYMOD.asset("calming.png"),
            condition=lambda hero, em: not scmk.status.has("hero", "mymod_calm"))
```

- It is the game's own kind of skill: the game lists it (after its own) in the Willpower menu (`menu="willpower"`) or the Attack menu (`"stamina"`), shows its cost, greys it out when she can't pay, when `target="enemy"` and there's no enemy, or when `condition` says no, and takes the cost.
- `run(e)` does what it does: `e.hero`, `e.enemy` (the one she faces), `e.skill`, and `e.message(text)` for a line in the battle chat. The cut-in, if you give one, shows first, the game's way (a picture over the battle for the game's 0.8 seconds).
- Texts in your mod's texts: `skill.<key>_text` (its name in the menu) and `skill.<key>_tooltip`.
- Make it at init, once, with your mod's prefix on the key. The game checks all skills when it starts and stops on a key used twice; the kit refuses a taken key with a plain warning instead, so the game still starts.
- Battles only for now: not in the down menu or in sex events.

The example `examples/CalmingWord` has a skill with a cut-in and a condition, a status with its own icon and `every_turn`, and `scmk.stats` and `scmk.status` around them.

## Fights (since 1.1)

Pieces for mods that change how fights go. Each one leaves the game as it is until a mod uses it.

**Events.** `hero_hit` (her attack: `e.kind`, `e.skill`, `e.damage`, `e.raw` before his defence), `hero_skill` (a skill she used), `enemy_hit` (his hit on her: `e.damage`, `e.raw` before her defence), `enemy_lewd_attack` (an enemy going for a soft or hard lewd attack) and `enemies_made` (a new expedition's enemies, a list you may change). See [Events](EVENTS.md).

**Your own enemy type**, made from one of the game's: the game's cards, sex events and sounds of the `like` type, your name, numbers and lines.

```python
VOID = MYMOD.enemy_type("mymod_voidsman", like="bandit", name={"en": "Voidsman", "ru": "..."},
                        stats={ENDURANCE: 600}, config={"experience": 150},
                        lines={"hit": {"en": ["Void take you!"], "ru": ["..."]}},
                        appears={"landingbay": 0.25}, when=lambda: store.mymod_story_done)
```

- `appears`: in a new expedition at those places, each ordinary enemy (not an elite or a boss) is one of yours with that chance, while `when()` says yes. Or put `VOID` (the game's enemy config) in your own fights.
- Lines you leave out are the like type's. A save with your enemies loads without your mod: they come back as the like type. `examples/CorruptedVoidsmen` has a whole one.

**A skill that is an attack**: `MYMOD.skill(..., target="enemy", attack={"kind": "heavy", "multiplier": 0.4})`. The game makes her attack as for its own heavy (light, mass) attacks, with your multiplier on the damage, then calls `run(e)` with `e.resolution` (`.hit`, `.damage`). The hits fire `hero_hit` with your skill's key. Its cut-in shows first, and its cost grows with her arousal as the game's attacks do (`include_arousal=False` to stop that).

**Perks and a tab of your own on the skill page.**

```python
B1 = MYMOD.perk("mymod_breaker_1", "defence_stance", {"_mymod_breaker": 1}, 300, title=TITLE, help=HELP)
B2 = MYMOD.perk("mymod_breaker_2", "defence_stance_1", {"_mymod_breaker": 1}, 450, title=TITLE, help=HELP,
                required=[B1])
MYMOD.perk_set("mymod_armour", "images/interface/church/perks/holy.png", {"en": "Armour", ...}, [B1, B2])
rank = hero.get_perk_value("_mymod_breaker")      # 0, 1 or 2
```

The perks are the game's own: bought on the skill page as the game's are, kept in the save, their stats added to her. Your tab is a diamond under the game's six and shows your set in the game's own panel. `title` is a perk's name, `help` its card's text (effect lines after `\n\n• `). Ranks (each perk requiring the one before) get I, II, III. The game raises every perk's price a little for each one she has, yours included.

**Her outfit stage**: `MYMOD.sprite_stage(fn)`, `fn(stage)` returns 25, 50, 75, 100 or None (no say). It changes the stage everywhere the game reads it: her battle pictures, her suit, the stats menu, the scenes that follow it.

**A status's stat while it lasts**: `scmk.status.set_stat(enemy, "mymod_armour", PERK_STAT_DEFENCE_MODIFIER, 0.1, number=12)` changes it on that enemy only and shows 12 on its icon.

**Game texts for what you made**: `MYMOD.game_text("perks.mymod_x_text", {"en": ..., "ru": ...})` answers one of the game's text keys it has no text for.

## Scenes

```python
scmk.scene.profiles()                     # the game's sex events: key, label, scene, desire, limit
scmk.scene.start("mouth")                 # with the enemy she faces; only while she is down and none is on
MYMOD.scene_pool("bandit", add=["mouth"], remove=["titjob"], weight={"vaginal": 2})
MYMOD.scene_picture("sex_event_ass_1", "head", MYMOD.asset("head.png"), when=lambda: MYMOD.get("mymod_on"))
scmk.scene.parts("sex_event_ass_1")       # what scene_picture can change in that scene
```

- These go through the game's own choice and start, so its rules stay: an event starts only when the heroine is down, and only events her desires reach can be picked. `start` returns False otherwise.
- `scene_pool` is per enemy type (`"bandit"`, `"robber"`, `"beggar"`, `"cultist"`...). Weights: 1 is the game's, 2 twice as likely, 0 never. Several mods' adds and removes add up; for one key's weight, the mod that loads last wins.
- `scene_picture` takes a part of the scene: an image part (`"head"`) or a file of its folder (`"body_25.png"`). Your picture, or one of the game's by its path; nothing is copied. A part the scene doesn't have gives a plain warning once the game has started.
- Data mods: the rule effect `"start_scene"` ([Numbers and rules](../nocode/NUMBERS_AND_RULES.md)). The example `examples/SceneTweaks` has a weight and a picture behind a switch.

## New scenes

A whole new sex event, made of the game's pictures (or yours) by reference. It runs on the game's own fight: her skills, the men's turns, their finish, her orgasm, the end back in the fight, the gallery.

```python
B, I = "images/scenes/sex_event_type_bandit/", "image_sex_event_type_bandit_"
MYMOD.scene("mymod_grind", {
    "title": {"en": "Grind", "ru": "..."}, "hint": "Shown on its gallery card",
    "desire": "pussy", "limit": 80,                 # the desire she needs, and how high (as the game's events)
    "enemies": ["bandit"],                          # enemy types that can pick it
    "layers": ["body", "head", "penis"],            # drawing order, over the room (blurred, as the game's)
    "pictures": {"body": B + "body.png", "head": I + "head_default", "penis": I + "penis_out"},
    "positions": [
        {"key": "main", "main": True, "cum": ["pussy_in", "pussy_on"], "steps": [
            {"status": "vaginal_petting", "act": "pussy_touch"},
            {"status": "vaginal_sex", "act": "pussy_fuck", "pictures": {"penis": I + "penis_in", "head": I + "head_sex"}}]},
        {"key": "left_hand", "cum": ["hand"], "steps": [{"status": "left_hand_handjob", "act": "handjob"}]},
    ],
    "orgasm": {"head": I + "head_sex_cum"},          # what changes when she climaxes
    "cum_pictures": {"pussy_in": B + "cum_pussy_in.png"},
    "gallery": {"location": "landingbay", "enemies": ["bandit"], "preview": "images/scenes/gallery/sex_event_type_bandit.png"},
})
```

| Part | What it is |
|---|---|
| key | lower case, starting with your mod id (`"mymod_grind"`; other characters of the id as `_`). It is the scene's folder name, gallery id and profile key: `scmk.scene.start` works on it. Its pictures are its spec's (`MOD.scene_picture` is for the game's scenes), and `"enemies"` puts it in those enemy types' choice (`MOD.scene_pool` with its key works once the game has started) |
| `"title"`, `"hint"` | the gallery card's title (also the scene's name in the desire tooltip) and hint; one text or one per language |
| `"desire"`, `"limit"` | `"cock"`, `"mouth"`, `"breast"`, `"pussy"` or `"ass"`; 0 to 100, default 80 |
| `"enemies"` | enemy types (`"bandit"`, `"robber"`, `"cultist"`...) that can pick it, with the game's rules for starting it: she is down, one of his kinks is that desire, hers is high enough. Inside the scene the game's own events also check her desire for each act (a man may stay at petting, a side place may turn him away); a mod scene doesn't yet: each man plays his next step every turn |
| `"layers"`, `"pictures"` | the layers in drawing order, and each one's picture at the start: a game path, a game image name, or a picture of your mod |
| `"positions"` | the men's places, exactly one `"main": true`. More men than places watch and stroke themselves, as in the game's events |
| `"steps"` | per place: `"status"` (the game's status name without `_status`, like `"vaginal_sex"`; each status in one place only), `"act"` (one of the game's: `cock`, `handjob`, `mouth_fingers`, `mouth_touch`, `breast_nipples`, `breast_touch`, `breast_slap`, `footjob`, `titjob`, `pussy_clitor`, `pussy_fingers`, `pussy_touch`, `ass_touch`, `ass_smash`, `anal_fingers`, `anal_hole`, `mouth_fuck`, `pussy_fuck`, `anal_fuck`) and the `"pictures"` it changes. A man plays his next step each turn; the last repeats |
| `"cum"` | per place, where he can finish, one picked at random: `miss`, `hair`, `hand`, `legs`, `breast`, `mouth`, `face`, `pussy_in`, `pussy_on`, `ass_in`, `ass_on` |
| `"orgasm"`, `"cum_pictures"` | the layers that change when she climaxes; a picture over her for each place she's cummed at |
| `"end"` | `"down"` (default: back to the fight) or a label of yours |
| `"gallery"` | `"location"` (`"landingbay"`, `"underdecks"` or `"culthideout"`), the `"enemies"` of the replay, a `"preview"`. It unlocks when the scene is first seen, as the game's. No `"gallery"`, no entry |
| `"rig"` | optional: a rig scene of your mod (`scmk.motion.rig_scene`), on only while this scene is |

- A wrong shape gives False and names the field in your log. The game's names (statuses, enemy types, pictures) are checked when the game starts: a wrong one switches that scene off with a plain warning, the rest of your mod stays on.
- In `scmk.json`: `"scenes": {"mymod_grind": {...}}`, the same parts ([Numbers and rules](../nocode/NUMBERS_AND_RULES.md#scenes)).
- Saves: a save made inside a scene loads as long as the kit is there. Without the scene's mod (or with it off), the player gets a notice and is back in the fight. Without the kit, such a save can't load. If you change the spec between a save and its load, the scene going on in the save plays on as saved: a new layer shows from the next scene, and a position key you renamed sends the main man to jerk turns for the rest of that scene.
- `scmk_scene_check(key, spec, mod_id, known=None)` gives a spec's mistakes as `(field, message)` pairs, empty when it's right; with `known` (the game's names) it checks those too. `scmk.json`'s `"scenes"` and SC Mod Studio's Check use it.
- How it runs: the scene's label (`prepare_<key>_event`) doesn't exist; the kit's `config.missing_label_callback` sends it to the kit's own labels. The kit answers only its scenes' labels; any other goes to the callback that was there before, and a mod that sets its own later gets the kit's put back in front of it when the game starts. One scene class, `SCMKNewScene`, for every mod's scene.
- `"rig"`: the rig scene is on only while this scene is, so the game's own scene with the same pictures isn't bent.

## Motion

Every key of a rig's files: [RIG_FORMAT.md](RIG_FORMAT.md). Step by step: [Your first rig](../tutorials/08_FIRST_RIG.md), [A new scene by reference](../tutorials/09_NEW_SCENE.md) and [Rigging a game scene for SC Motion](../tutorials/10_RIG_A_GAME_SCENE.md).

```python
CLOCK = scmk.motion.Clock(0.8)                     # one stroke (in and out) every 0.8 s
loop = scmk.motion.frames([MYMOD.asset("f0.png"), MYMOD.asset("f1.png")], mode="pingpong", clock=CLOCK)
shaft = scmk.motion.slide(moving, static, dx=120, clock=CLOCK, mask=MYMOD.asset("mask.png"))
cum = scmk.motion.frames(frames, fps=12, mode="once")
scmk.motion.once_done(cum)                         # True once it's on its last frame
```

- One clock per scene, and every moving part of the scene on it: they stay in step, and the clock runs on real time, so a screen the game rebuilds between turns doesn't make the loop start again.
- `CLOCK.set_speed(1.5)` for a speed option: from now on everything on the clock runs half as fast again, with no jump. Your own timing reads `CLOCK.t()` (the clock's seconds), not the wall clock, so it follows too.
- `CLOCK.follow(lambda: hero.arousal / 100.0)` (since 1.2): the speed and the force follow a value from 0 to 1, slow and gentle at 0, fast and hard at 1 (0.7 to 1.6 times the speed, 85% to 115% of the made motion, both settable). The value is asked a few times a second and the speed glides to it, so a sudden drop never jumps. After a rest (nothing drew from the clock for a second) it starts at the speed of now. `CLOCK.amount()` is the force now: the kit's slides and rigs scale by it themselves, scale your own layers' moves by it. `CLOCK.ease(0.3, 1.0)` slows everything to 0.3 times over a second (a climax), `CLOCK.ease(1.0, 1.0)` goes back. The player's speed option (`set_speed`) multiplies on top. `CLOCK.follow(None)` stops following.
- `CLOCK.phase()` is where in the stroke it is (0 to 1), `CLOCK.stroke()` how many whole strokes have gone by, and `CLOCK.depth()` how far in (0 out, 1 deepest; eased in "smooth" mode, 0 at a quarter of the stroke and 1 at three quarters). Each takes `t`, the clock's seconds, or reads now.
- `frames` without a clock counts from when it's shown (`fps`). A `"once"` counts each frame from when it's first drawn: a pause in the game delays a frame, it never skips one.
- These are displayables: show them, or put them in for one of the game's pictures with `MOD.replace_image`. The frames are your mod's own pictures, never copies of the game's.

**A rig: a picture bent by its bones.** Two small JSON files: a Spine-style skeleton (bones, their parents, translate and rotate keys) and a skin (how far each bone's pull reaches).

```python
RIG = scmk.motion.rig(MYMOD.asset("rig/skeleton.json"), MYMOD.asset("rig/skin.json"), mod=MYMOD)   # at init
if RIG:
    d = RIG.displayable(body, parts={"neck": lambda: mymod_face()}, overlays=[lambda: mymod_drops()],
                        clock=CLOCK, hold=lambda: mymod_held, fallback=old_pictures)
```

- `skin.json`: `{"size": [1920, 1080], "skin": {"root": [640, 500, 330], "hips": [1580, 580, 220]}, "root_floor": 0.02}`: each bone's centre and radius in the picture's pixels. A point of the picture follows the bones near it, more the nearer it is; the first bone holds what no other reaches. The skeleton's origin is the picture's centre, y up as in Spine.
- `parts` ride one bone without bending (a face, a hand); a function is asked each frame, so when the game changes the face, the new one rides on. `overlays` bend with the skin (a layer drawn on the body). `hold` keeps the deepest moment while it gives True; set `"deep"` (seconds) in the skin if the moment where the skin moves furthest isn't the one you mean.
- On the clock, the animation takes one stroke. `RIG.pose(t)` and `RIG.at(pose, x, y)` give the numbers, to put more on top with `extra`.
- `amount=` on `pose` and `displayable` scales the moves (0 still, 1 as made, a function for a force option). A picture cut off by the screen's edge: `"pin": {"right": 140}` in the skin fades the bending out over the last 140 pixels, so the edge stays put.
- `rig()` gives None, with one line in your log, when a file is missing or wrong or the game can't draw shaders; `fallback` is shown if the renderer turns out to have none. Either way, show your old pictures: the game goes on.
- Spine-style, not Spine: no meshes, slots, scale, shear or constraints, and Spine's bezier curves play straight (at Extreme the keys play on smooth curves through them, round the seam of a loop); up to 24 bones in a skin.
- Every key of both files: [RIG_FORMAT.md](RIG_FORMAT.md#skeletonjson) ([skin.json](RIG_FORMAT.md#skinjson), [springs](RIG_FORMAT.md#springs)).

**Keeping a rig cheap.** A frame of a rig costs little when nothing new is made in it:

- `RIG.pose(t)` reads tables made once (`samples=240` a stroke; `samples=None` for the keys themselves, exact) and keeps its last pose, so every layer of one frame shares it.
- `RIG.skinned(picture, pose)` gives a layer that keeps its mesh: make it once, then `layer.set_pose(pose)` each frame (and `layer.set_picture(p)` when the picture changes). It tells Ren'Py to draw it again when its numbers change; a new one each frame costs a new mesh.
- A part riding a bone: keep one `Transform(child, function=f, matrixanchor=(0, 0), xysize=RIG.size)` whose function sets `trans.matrixtransform = RIG.matrix(pose[bone])` and returns 0 (`RIG.rigid(picture, matrix)` makes a new one, for one-off use).
- Give the rig plain pictures: `scmk.motion.plain(d)` looks through a ConditionSwitch, a DynamicDisplayable and a Transform whose function only moves its picture (a push: the rig moves it instead), down to the image. Don't hand it a Transform whose function does more (a zoom, a fade): that would be left out. Anything else would be drawn into an off-screen copy each frame first.
- `RIG.displayable(..., redraw=1 / 30.0)` draws at most 30 times a second; it never redraws while `hold` gives True.

**Quality tiers.** The player picks Light, Medium, High, Ultra or Extreme on the Game page (Performance), or Auto, the default: Auto measures the PC the first time a rig is drawn and keeps the best tier that stays smooth, per graphics card and screen.

- The kit's rig follows the tier by itself: the mesh (`grid`), the skin's bones (`"detail": ["bone", ...]` in the skin lists the ones a low tier may leave out), the pose tables and the redraw rate, changed mid-scene too.
- For your own layers: `scmk.motion.quality()` is the tier now, `scmk.motion.knobs()` its settings (`cum_skinned`: bend layers on the body or let them ride a bone; `outline`: draw fine outlines; `rate`: frames a second, 0 = every frame; `shaft_grid` for a smaller mesh of your own).
- Read them once a frame, not once a scene: the player may change the tier, or Auto may lower it for the rest of the session when the game stays slow.

**Extreme: live springs and smooth keys.** At Extreme a skin's `"springs"` swing live and the keys play on curves:

- `"springs": {"breast": {"follow": "chest", "k": 180, "c": 11, "scale": [1.6, -1.1], "lag": 0.016}}`: the bone swings on a damped spring behind the sideways move of the bone it follows (against the skeleton's first bone), `scale` times how far it lags, as a local move; `lag` (seconds) makes it chase where that bone was a moment ago. It runs on real time, so the player's speed and force change how it swings. Below Extreme the bone's own keys play: make them with the same spring, so the two agree at speed 1 (within half a pixel for the bandit).
- `RIG.pose(t, smooth=..., springs=...)` to choose yourself; left out, the tier decides.

**A part that must not part from the body.** A picture riding a bone drifts from the body where they overlap (a head over a collar), since the body is bent by the skin's other bones there. Put the bone in the skin with a strength (`"neck": [x, y, radius, 40]`, centred on the face) and draw the part with `RIG.skinned` like the body: where they overlap they move as one, and the face still moves almost as its bone.

**Rig scenes: a scene on a rig as data.** Instead of wiring each picture yourself, a `scene.json` next to the rig's files says which of the game's pictures the rig draws and how, and the kit does the rest: it puts itself in for those pictures, works out one pose a frame for all of them, keeps every layer, follows the quality tier, and shows the game's own picture whenever the rig doesn't draw.

```python
SCENE = scmk.motion.rig_scene("rigs/myscene/scene.json", mod=MYMOD, active=lambda: mymod_rig_switch(),
                              clock=CLOCK, amount=lambda: mymod_force())     # at init, after the game's images
```

```json
{"format": 1, "skeleton": "skeleton.json", "skin": "skin.json",
 "images": "image_myscene_", "files": "images/scenes/myscene/",
 "when": {"store": "current_scene.penis", "is": "image_myscene_penis_in"},
 "hold": {"run": "MY_RUN", "freeze": "MY_FREEZE"}, "clock": {"offset": 0.25},
 "needs": {"bones": ["root", "neck"], "points": ["lips"], "files": ["img/my/shaft.webp"]},
 "pictures": {"body": {"file": "images/scenes/myscene/body.png"}, "shaft": {"file": "img/my/shaft.webp"}},
 "layers": [
   {"for": {"file": "body.png"}, "draw": {"skin": "body"}},
   {"for": {"image_prefix": "head_"}, "draw": {"ride": "neck", "bend": true}},
   {"for": {"file_prefix": "cum_"}, "draw": {"skin": "self", "tier": "cum_skinned", "else": {"ride": "chest"}}}]}
```

- `for` picks one of the game's pictures: a registered image by name (`image`, `image_prefix`, after `images`) or a file its screen adds by path (`file`, `file_prefix`, under `files`). The first layer that fits draws it.
- `draw` is one of four kinds, or a `group` of them stacked: `skin` (bent by the skin; `"self"` is the game's picture, a name is one of `pictures`, bent once a frame however many layers use it), `ride` (on one bone; `"bend": true` bends it with the skin while the tier draws that bone, as a head must; `"move": "translate"` only moves it, `"follow"` adds a point's up and down move, `"edge"` moves it less toward the right edge, `"grid"` names the knob for its mesh), `mask` (a picture seen through a shape; `{"ref": n}` reuses the group's n-th item) and `cut` (a picture with `"cut": [x, y, w, h]`: that rectangle, where it was).
- `{"frames": "holes", "ride": "hips"}` draws a set of pictures (`"pictures": {"holes": {"frames": "img/my/f{:02d}.webp", "count": 31, "at": [880, 660]}}`, every file checked at load), the one for how deep the stroke is now: the first at rest, the last at the deepest moment, riding the bone if given. Baked frames of a hole stay as they were made, while the body bends round them. `"offset": 0.5` shows the frame for half a stroke on while the stroke runs (two hands, one going down while the other comes up); a held pose holds them all at the held moment.
- A set of frames with `"loop": true` (0.9.18) plays first to last and round again (a leak, a drip), not there and back. `"strokes": 4` on a set of frames, an `"anims"` entry or a `"rigs"` entry makes it take four clock strokes for one of its own: a loop slower than the clock (a robe drawn closed and open again, a slow handjob), seamless. An `"anims"` entry takes `"strokes"` or `"pace"`, not both. A held pose holds them all at the held moment.
- `"amount_max": 1.0` (0.9.16) caps the force the scene is drawn with (`amount` above it is drawn as 1.0): for a scene whose pictures hold only the motion as made (a body painted in under her for the lift as made).
- `"tier": "outline"` on any draw keeps it only where that quality knob is true; `"when": {...}` on any draw keeps it only while that holds (which body: the one with the holes in use cut out); `"else"` is drawn otherwise.
- `{"shows": "body_2.png"}` or `{"shows": [names]}` (0.9.17), wherever a `"when"` goes, holds while one of those pictures of the game is on screen (a layer of the scene drew it within the last quarter second): for a cinematic the game builds from picture paths with no value saying which pose it shows, or a picture that can sit in any of several slots. Each name must be one a layer catches. (0.9.18) On screen means drawn: Ren'Py predicting a picture doesn't count; one drawn in the frame just before still counts, however long that frame was; while two of an `"anims"` list's `"shows"` pictures are on screen (a dissolve), the one that came on last picks the animation.
- A picture of the game given by path to a `Transform` (`Transform("images/scenes/x/body.png", fit="contain")`, which Ren'Py turns into a picture with `renpy.easy.displayable_or_none`) is caught by the same rule as one the screen adds (0.9.18).
- `when` is the scene's phase where the rig draws: `{"store": "current_scene.partner", "is": "..."}`, or `"in": [...]` for one of several values (a picture and its cum version); `"when_fn"`, a function's name in the store, when one value can't say it.
- A layer may have its own `"when"`: the rig draws that picture only while it holds too (a shaft for one hole), and the game's picture otherwise.
- `"anims": [{"when": {...}, "anim": "pussy"}, {"when": {...}, "anim": "ass"}, {"anim": "idle"}]` picks the animation each frame: the first whose condition holds (the last, with none, is the fallback). Every animation can move every bone, so shafts in several holes slide at once whichever the body follows. An entry's `"pace": 2` runs that animation two strokes per clock stroke (a scene's fast phase); a whole number, so the loop stays seamless. An entry with `"mix": true` (0.9.15) is added on top of the animation picked, while its own condition holds: several parts of a scene moving at once, each its own animation (a mouth at her breast, a man between her breasts), their moves added up where they share a bone (`RIG.pose_mix([(anim, t), ...])`). A held pose holds each part at its own deepest moment, or at rest. `"deep": 0.5` (0.9.16) on an entry says where in the stroke its animation is deepest, where a frozen hold stays: for one whose furthest move isn't its deepest moment (a body lifted most at rest, the game's picture all the way in). One place per animation: two entries naming it with different `"deep"` are refused.
- `"rigs": {"tongue": {"skeleton": "tongue/skeleton.json", "skin": "tongue/skin.json", "anim": "lick"}}` (0.9.15) gives the scene small rigs of its own, each with its own bones, skin and animation: a part that bends on a skin of its own (a tongue over a man's lips), not with the body around it. Make each on a picture the size of the scene's (the game's whole picture, say): one of another size is refused when the scene loads. A draw `{"rig": "tongue", "picture": "tongue_pic", "ride": "head", "offset": 0.35}` bends the picture with that rig, posed by its animation at the scene's clock (`offset` strokes on), held as the scene is, and riding a bone of the main rig. `"needs": {"rigs": [...]}` checks them when the scene loads. A picture smaller than the rig's (a crop of a man's head) takes `"at": [x, y]`: where its top left goes on the rig's picture. `"matrix": [a, b, c, d, tx, ty]` (0.9.16) lays it out by that fixed affine, its point (x, y) going to (a x + b y + tx, c x + d y + ty): a man's whole shaft mapped onto the part of it the game draws outside her, so she can slide along it. It applies after `"at"`, to the picture as placed on the rig's picture (so (x, y) are the rig picture's pixels); a set of frames takes none.
- `hold`: while the store's `run` is False the pose stays (at the deepest moment if `freeze` isn't None, at rest otherwise), drawn again 10 times a second until it moves.
- `active` is yours: your switches and where your mod lets it run. `SCENE.on()` says whether it draws now; `SCENE.ready()` whether it may draw here whatever the phase (for a mod that picks the picture the phase reads). `SCENE.anims_now()` gives the animations playing now, each with its pace (the one `"anims"` picks, then each `"mix"` on top; an entry with `"strokes": 2` has the pace 0.5); `SCENE.shows(name)` whether that picture of the game is on screen (what `{"shows": ...}` asks: drawn within the last 0.25 s, or in the frame before, so a long frame doesn't lose it); `SCENE.subpose_now(name)` one of its `"rigs"` posed now, for a draw of your own.
- Everything is checked when it loads: a wrong descriptor gives None and one line in your log (`rig scene not used`), and the game's pictures show as they are.
- `SCENE.reload()` reads it again from its files into the same object (what holds it keeps working): None, or why not, the scene then as it was; `SCENE.read_files()` lists every file it reads. SC Mod Studio's live link calls them when you save one of those files (1.1, [The live link](../nocode/MOD_STUDIO.md#the-live-link-since-080-sc-mod-kit-11)).
- Every key of `scene.json`, in tables: [RIG_FORMAT.md](RIG_FORMAT.md#scenejson).

**Making a rig's files with a script.** `tools/SCRig` (package `scrig_core`, see its README) has the kit's own rig maths in plain Python (`kitmath`, generated from the kit, the same numbers as the game), motion generators that bake into a skeleton's keys (`gen`: eases, pushes with a lag, a damped spring, keys by hand), the files made from pivots and centres and written the same way every time (`rigfile`), and shapes taken from a picture's alpha only, written in one colour (`masks`). SC Motion's bandit rig is made with it (that script isn't published); `tools/SCRig/tests/test_scrig.py` builds the same stroke and fold as examples. For a preview or a script at Extreme, `kitmath.frame_clock(rig, 60)` makes the springs move one frame per pose instead of by the PC's clock, and `rigfile.check(skeleton, skin)` runs the kit's own checks on a rig before you ship it.

**Breathing (since 1.2).** `scmk.motion.breathe(rise=2.0, fall=1.5, amount=0.01, paused=..., height=...)` is a transform like the game's own `breath` (a 0.2% zoom, 2.5 s up, 1.5 s down), with every number settable or a function asked each frame. `paused()` True brings it to rest within half a second; it starts again from rest, so nothing jumps. `height` with `pivot` (0 the top, 1 the bottom edge, as at first) keeps that point still: a body whose head is a layer of its own breathes about its neck (0.2). In a save it goes as None (the game's screen sets its breath again when it redraws), so saves never need the kit or your mod to load. `scmk_breath_at(t, rise, fall, amount, height)` gives the zoom and offset at a moment, for your own drawing.

**Sound in step (since 1.2).** A scene's sounds with its strokes, the game's own sounds by reference:

```python
LOOP = scmk.sound.Loop(CLOCK, sfx_manager.resolve)            # resolve(key) -> the game's file, or None
LOOP.play({"stroke": "sex.jerk", "breath": "sex.breath", "breath_gap": 0.5, "breath_volume": 0.8,
           "moan": lambda: get_arousal_moan_sfx_key(hero), "moan_every": 3})
LOOP.stop()
```

- The stroke sound plays once a stroke, at `at` of its first half (0.5 by default), on two channels taking turns, so a sound longer than a stroke isn't cut off. `"around"` is a quieter one for other members. Breaths play one after another, `"breath_gap"` seconds apart; a moan every `"moan_every"` strokes, only when the last one is over. `"quiet"` names the game's channels each part waits for while they play (`{"stroke": ("sfx_action",), "breath": ("sfx_breath",), "moan": ("sfx_reaction",)}`), so the game's own one-off sounds aren't doubled. Leave out what shouldn't play; `play` again changes the plan on the fly (her arousal rising).
- **One loop at a time:** `play` on a loop stops any other kit loop first, so a fight's loop and the gallery's never sound together.
- The kit's own five channels, on the game's sfx mixer: the player's sound volume applies. A key with no file is written once to your log and skipped.
- Loops stay out of saves; keep yours in a variable set at init, never in a screen's variables.

## Events

```python
def mymod_after_orgasm(e):
    e.hero.stamina += 50
MYMOD.on("orgasm", mymod_after_orgasm)
```

`game_start`, `game_load`, `map`, `new_day`, `battle_start`, `battle_end`, `status_gained`, `orgasm`, `label`, a battle's `turn_start`, `turn_end`, `lewd_shown`, `cum_shown`, `sex_start`, `sex_end`, the fights' `hero_hit`, `hero_skill`, `enemy_hit`, `enemy_lewd_attack`, `enemies_made`, and your own (`scmk.emit("MyMod.thing", ...)`). See [Events](EVENTS.md).

- Read your settings inside the handler (`MYMOD.get(...)`) each time, so a slider applies at once.
- Your own events are how mods talk to each other: `scmk.emit("MyMod.boss_beaten", boss=enemy)` in yours, `OTHER.on("MyMod.boss_beaten", fn)` in theirs.
- A number that only changes when something happens needs no code: a rule in `scmk.json` ([Numbers and rules](../nocode/NUMBERS_AND_RULES.md), `examples/BalanceTweak`).

## Mods talking to each other

```python
# Gallery Motion offers a function...
GMK.offer("may_run", gm_may_run)                  # gm_may_run(part) -> its answer
GMK.offered("may_run")("cum")                     # it calls it this way, so other mods' hooks run
# ...and Battle Motion hooks it, like MOD.wrap
def bm_may_run(original, part):
    return "game_pace" if not scmk.game.in_replay() else original(part)
BM.wrap_offered("GalleryMotion", "may_run", bm_may_run)
```

- Load order doesn't matter: a hook on something not offered yet goes on when the offer comes. If it never comes (the mod isn't installed, or is too old), the hooking mod gets a plain warning once the game has started.
- Errors work like `MOD.wrap`: that hook is switched off with a warning and the offering mod's own answer is used.
- Bug reports list who hooks what, like `GalleryMotion.offer.may_run (BattleMotion)`.
- For "something happened", your own events (above) are simpler; an offer is for "may I change your answer?".

## Logs, warnings, the error guard

```python
MYMOD.log("text")                  # mod_logs/MyMod.txt and log.txt
MYMOD.warn("pictures missing")     # in the notice list at start, top of your page, log

@MYMOD.init                        # runs now; if it raises, your mod is switched off,
def mymod_setup():                 # the player gets a notice, the game keeps running
    ...

@MYMOD.guard                       # for callbacks and actions: on an error it is logged, warned
def mymod_on_start():              # and that function stays off
    ...
config.start_callbacks.append(mymod_on_start)

MYMOD.every_interaction(mymod_check)   # each time the game waits for the player; guarded, stops when your mod is off
```

Check `MYMOD.enabled` before doing work in code that runs later. When the kit switches your mod off, it also takes back everything it set up for it: hooks, keys, swaps, replaced images and screens, gallery changes.

The guard only covers code run through the kit. An error directly in `init python` still stops the game, so put your setup in a `@MYMOD.init` function.

## Files

Every mod folder is on the same search path, so two mods with `images/a.png` collide. Keep your files under `assets/<YourId>/`.

To replace a picture of the game for good, no code is needed: put yours at the game's own path in your mod (`images/scenes/battle/attack_0_25.png`), or make a pack players can switch ([Pictures](../nocode/PICTURES.md)). Ask the creator before sharing edits of their art.

```python
MYMOD.asset("cutin.png")           # "assets/MyMod/cutin.png"
MYMOD.loadable(path)               # True / False
MYMOD.read(path)                   # bytes
MYMOD.read_text(path, default)     # text
MYMOD.image(path)                  # a displayable, Null() + log line if missing
MYMOD.check_file_version("assets/MyMod/art_version.txt", "1.2.0")   # for art packed in an .rpa
```

Swap a game file for yours while a setting is on:

```python
MYMOD.swap_file("images/scenes/battle/attack_0_25.png", MYMOD.asset("battle/attack_0_25.png"),
                when=lambda: MYMOD.get("mymod_pics_on"))
```

- The kit owns Ren'Py's one file-open hook (`config.file_open_callback`) and shares it, so swaps from several mods work together. It also chains a hook another mod set.
- When two mods swap the same file, the first one registered wins. The other gets a warning on its page.
- When `when()` changes, the kit drops those pictures from memory, so the new look shows the next time they're drawn.
- `prefix=True` swaps every file whose path starts with the text you give: `MYMOD.swap_file("images/interface/chat_", scmk.BLANK, when=..., prefix=True)`. `scmk.BLANK` is an empty picture that comes with the kit.

Change one of the game's pictures in memory, without a file of yours (colour, flip, crop, a layer on top):

```python
MYMOD.edit_picture("images/map/background.png", brightness=-0.2, tint="#a0b0ff",
                   when=lambda: MYMOD.get("mymod_night"))
```

- Nothing is copied: the game's picture is changed while it loads. See [Pictures](../nocode/PICTURES.md) for every edit and its range.

Replace one of the game's images by its name (the name in `show` and `scene`), not a file:

```python
MYMOD.replace_image("image_some_event_frame", MYMOD.asset("frame.webp"), when=lambda: MYMOD.get("mymod_on"))
MYMOD.replace_image("image_other_frame", make=lambda game_image: Transform(game_image, zoom=1.1))
```

- `make` builds yours from the game's own image, again each time the game defines it anew while it runs.
- `when` keeps the game's image while it returns False. `MYMOD.restore_image(name)` gives it back for good.

## Hooks

```python
def mymod_apply_status(original, self, status):
    result = original(self, status)     # the game's version, or the previous mod's
    ...
    return result
MYMOD.wrap(Hero, "apply_status", mymod_apply_status)
MYMOD.wrap(store, "some_function", fn)      # store functions too
MYMOD.unwrap(Hero, "apply_status")          # off again
```

- Every mod's hook runs; the newest first. `before=["OtherMod"]` / `after=["OtherMod"]` place yours. The Mods tab lists functions changed by more than one mod.
- Methods, static and class methods, properties, store and Ren'Py functions.
- If your hook raises, the kit switches that hook off, calls `original` instead, logs it and warns. Errors from inside `original` (the game's) pass through.
- `MYMOD.call_original(Hero, "apply_status", hero, status)`: from your own code, call what lies under your hook (skip what your hook does).
- `scmk.caller()` inside your hook: the frame of the code that called the hooked function, without the kit's frames (`scmk.caller().f_code.co_filename`).
- An error from the game's code that only passes through your hook is reported as the game's error, with your mod named under "Check first" in the bug report.

See [Hooks](HOOKS.md).

## Screens

No screen language needed for most mods: subclass and override, the kit draws it in the game's look.

```python
class StatsWindow(scmk.ui.Window):                     # a window in the middle: rows()
    def rows(self):
        return [scmk.ui.heading("Today"), scmk.ui.pair("Stamina", scmk.game.hero.stamina), scmk.ui.line("Rested", "good")]
MYMOD.window("stats", StatsWindow())                   # then MYMOD.open_window("stats")
MYMOD.hud("count", CountHud())                         # scmk.ui.Hud: rows on a game screen (the map)
MYMOD.widget("compass", Compass())                     # scmk.ui.Widget: draw(c, t) yourself, animated, draggable
```

Your own screen with the kit's frame: `use scmk_dialog(title):`, the styles `scmk_line`, `scmk_good`..., `use scmk_game_button(...)`, shown with `scmk.ui.show(name)`.

```python
MYMOD.attach_screen("load", "mymod_button")              # yours on top of the game's, while it shows
MYMOD.replace_screen("preferences", "mymod_preferences")  # yours instead (one mod per screen)
page.custom("mymod_row", key="mymod_color")               # your own row on your settings page
MYMOD.tab("mymod_tab")                                    # your own screen at the bottom of your tab
```

See [Screens](SCREENS.md).

## Data mods and code together
A coded mod can have an `scmk.json` too: its settings, rules, numbers, texts and pictures are set up by the kit before your code runs, and `scmk.register(...)` in your code gives you the same mod. See [Numbers and rules](../nocode/NUMBERS_AND_RULES.md).

## Keys

```python
MYMOD.key("open", "K_SLASH", mymod_open, "Open my window")
```

- Key names are Ren'Py's: `"K_F8"`, `"K_SLASH"`, `"K_a"`, `"shift_K_F8"`, `"ctrl_K_s"`.
- When two mods want the same key, the first in load order keeps it. The other gets no key until the player picks one on the **Keys** page, where the clash is shown.
- Keys the game or a mod without the kit put in `config.keymap` are reported there too, except Ren'Py's developer-only keys.
- `when=fn`: the key only works while `fn()` is True (in a replay, while your screen shows); otherwise the key does what it did without your mod.

## Gallery and replays

```python
scmk.game.in_replay()                         # a gallery replay is running
scmk.game.replay_id()                         # which entry, or None
scmk.game.replay_hero                         # the heroine in a replay (scmk.game.hero is None there)
MYMOD.gallery_redirect("some_entry", "mymod_label")    # the entry plays your label; None gives it back
MYMOD.gallery_entry({"id": "MyMod_scene", "label": "mymod_scene", "preview": MYMOD.asset("preview.webp")},
                    texts={"en": {"title": "My scene", "hint": "What it shows"}})
MYMOD.game_texts({"en": {"ui.some.key": "New text"}})  # the game's own texts, per language
scmk.pause(2.0, hard=True)                    # renpy.pause, never shortened by the player's "long pauses"
```

- The game's gallery reads its list when it opens: a redirect shows the next time it opens, a new entry after a restart.
- The player's "long pauses" setting never shortens pauses in replays.

## Settings

```python
page = MYMOD.settings("My Mod")                 # one page in the kit window
page.toggle("mymod_fast", "Fast mode", default=False)
page.toggle("mymod_a", "Option A", half=True, show_if="mymod_fast")   # two half-width toggles share a row
page.slider("mymod_power", "Power", 0, 100, step=5, default=20)
page.choice("mymod_side", "Side", [("l", "Left"), ("r", "Right")], default="l")
page.note("Read this first.")                   # color "dim", "warn" or "#hex"
page.section("Experimental")                     # a heading that groups the rows below it
page.button("Do something", mymod_action)
page.value("mymod_seen", default=[])            # saved with the settings, no row; Reset clears it

if MYMOD.get("mymod_fast"):
    ...
MYMOD.open_settings()                            # open the window on your page
```

- Values are saved in `persistent` under the key you give, so use your prefix.
- `at_once=True` marks a setting that applies without a restart. Use `on_change=fn` to apply it. The others show "after restart" on the page.
- `tip="..."` on a toggle, slider, choice or button shows that line at the bottom of the window while the mouse is on the row. Use it to say what a setting does.
- Your tab starts with your mod's version, author and description. The description is the second paragraph of your `README.txt` (the first if it's long), or of `README.<lang>.txt` in the player's language when you ship one. Every mod on the kit gets a tab, even without settings.
- The window opens from your mod's **Options** button in the game's Modifications menu, or from a key you bind to `MYMOD.open_settings`.
- Every page gets a **Reset to defaults** button by itself. It clears the saved values and calls the `on_change` of each setting it changes, with the default.

## What players see

Warnings and notes on screen are for players, so keep yours in plain words: what happened and what to do, not code names. Put the technical part in your log with `MYMOD.log(...)`.
- The kit's own warnings say "a part of it stopped working" and point to the log. The code name and error go to the log only.
- The kit window follows the game's language (en, ru, fr, es, de, zh-Hans) and uses the game's fonts.
- Better translations of the kit's texts can be shipped as `translation/<lang>/mod_SCModKit.json`, with the keys from `scmk_05_texts.rpy`.

## Save data (per playthrough)

```python
MYMOD.save_set("count", MYMOD.save_get("count", 0) + 1)
n = MYMOD.save_get("count", 0)
```

- Saved with the game, one dict per mod. Only plain values are allowed: numbers, text, True/False/None, and lists, tuples and dicts of them. Anything else raises `TypeError`, so a save never holds something that breaks it when your mod is removed.
- Outside a running game (the main menu) there's no save data: `save_get` gives the default and `save_set` does nothing.
- Settings that are the same for every playthrough belong on your settings page instead.

## Texts in the player's language

Put a file per language in your mod. The game loads it itself:

```
translation/en/mod_MyMod.json    {"title": "My Mod"}
translation/ru/mod_MyMod.json    {"title": "..."}
```

```python
MYMOD.text("title")                       # current language, else English, else the key
MYMOD.text("title", "My Mod")             # with a default
MYMOD.add_text({"en": {"title": "My Mod"}})   # or texts in code
```

## Content only some builds have

Gate it:

```python
if scmk.has_replay("some_entry"):
    ...
```

Lock files you ship for paid content to that content. The key is made from the game's own files, so it is never in your mod:

```python
MYMOD_LOCK = MYMOD.lock(key_files=("images/some/a.png", "images/some/b.png"),
                        check="assets/MyMod/check", check_text=b"MyMod extra")
if MYMOD_LOCK.ready():
    pic = MYMOD_LOCK.image("assets/MyMod/extra/f00.webp")     # reads f00.webp.gmx in memory
```

Lock the files in your release with the game's own files as the key (the folder, the build that has them, the key files, and the check file):

```
python -I tools/scmk_pack.py lock C:\mods\MyMod out.rpa --dir assets/MyMod/extra ^
       --game "C:\Games\SC-build-with-it" --key-file images/some/a.png --key-file images/some/b.png ^
       --check assets/MyMod/check --check-text "MyMod extra"
```

Lock and gate paid content, never use this to unlock it (see [WHY.md](../WHY.md)).
