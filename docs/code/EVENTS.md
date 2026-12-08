# Events

"Tell me when X happens." The kit knows where each event happens in the game's code. When the game changes, the kit is updated, not every mod.

```python
init 10 python:
    if "scmk" in globals():
        MYMOD = scmk.register("MyMod", version="1.0.0")

        def mymod_new_day(e):                    # e: the event. e.name is "new_day", e.day the day number
            MYMOD.log("day {} begins".format(e.day))

        MYMOD.on("new_day", mymod_new_day)
```

Your function gets one argument, the event `e`. Its data are attributes (`e.day`). It runs after the game did its part.

## The events

| Event | When | Data |
|---|---|---|
| `game_start` | a new playthrough begins: `hero` and `game` exist, before the difficulty choice | |
| `game_load` | a save was loaded | |
| `map` | the heroine is back on the map, between events and battles | |
| `new_day` | a new day began | `e.day` |
| `battle_start` | a battle began | `e.encounter`: the game's battle state |
| `battle_end` | a battle ended | `e.result`: the game's `BATTLE_RESULT_...` value; `e.won`: True for a win (also a compromised win) |
| `status_gained` | someone got a status | `e.who` (the one who got it), `e.status`, `e.hero` (True if it's the heroine) |
| `orgasm` | the heroine had an orgasm | `e.hero` (the heroine), `e.status` |
| `label` | the game reached a label | `e.label` (its name) |
| `turn_start` | the heroine's turn in a battle or event scene begins | `e.turn` |
| `turn_end` | her turn ends (the enemies act next) | `e.turn` |
| `lewd_shown` | an arousal close-up is shown (in a fight or anywhere else the game shows one) | `e.label` (the game's `arousal_event.<x>` label), `e.image` (the picture's name), `e.enemy` |
| `cum_shown` | a cum close-up is shown | `e.label` (`cum_event.<x>`), `e.image`, `e.enemy` |
| `sex_start` | a sex event (an event scene) begins | `e.scene` (its folder name), `e.desire`, `e.enemy` (the main enemy) |
| `sex_end` | it ended | `e.scene` |
| `hero_hit` | her attack landed or missed (her skills, her counters, the game's second hits) | `e.enemy` (the one hit), `e.kind` (`"light"`, `"heavy"`, `"mass"`, `"counter"`, or `"secondary"` for a second hit like Rapture's), `e.skill` (the skill's key, or None), `e.hit`, `e.critical`, `e.damage` (after his defence), `e.raw` (before it; 0 on a miss) |
| `hero_skill` | she used a skill in a fight, standing or down (after it, before the enemies act; a skill that leaves the fight, like a successful Flee, gives none) | `e.skill` (its key), `e.target` (the enemy she faces, or None) |
| `enemy_hit` | an enemy's hit landed on her in a fight, standing or down (his misses give none) | `e.enemy`, `e.damage` (the stamina she lost), `e.raw` (about what it was before her defence: the game's other cuts, like an angry enemy's perk, aren't counted back), `e.critical`, `e.down` (True while she is down), `e.lewd` (True when it is the damage of his lewd attack, which came first as `enemy_lewd_attack`) |
| `enemy_lewd_attack` | an enemy goes for a soft or hard lewd attack on her (not looks and words) | `e.enemy`, `e.action` (`"soft_lewd_attack"` or `"hard_lewd_attack"`), `e.down` (True while she is down) |
| `enemies_made` | a new expedition's fights got their enemies (one event per room) | `e.enemies` (a list: change it in place to change the room's enemies), `e.room`, `e.location` (`"landingbay"`...), `e.encounter` (the room's event), `e.config` (its encounter settings) |

The kit only touches the game's code for the events some mod listens to: with no mod listening to `new_day`, `Game.change_day` stays the game's own.

## Your own events
Let other mods react to yours. Name them with your mod's id:

```python
scmk.emit("MyMod.boss_beaten", boss=enemy, turns=12)        # in your mod
OTHER.on("MyMod.boss_beaten", lambda e: ...)                 # in theirs: e.boss, e.turns
```

`scmk.emit` returns the event, so listeners can leave something on it for you (`e.extra_reward = 10`).

## Errors
If your function raises, the kit logs it with the traceback, switches that one function off and warns the player once ("a part of it stopped working"). The game and the other mods' functions go on.

Ren'Py's own jumps and returns (a `renpy.jump` in your function) pass through as they would without the kit.

## Order
Functions run in the order they were added: load order, then the order in your code. Don't rely on running before another mod; if two mods must agree on an order, use a hook with `before=`/`after=` ([Hooks](HOOKS.md)).

## Stop listening
```python
MYMOD.off("new_day", mymod_new_day)     # that function
MYMOD.off("new_day")                     # all of yours for that event
```

## When there's no event for it
Hook the game's function ([Hooks](HOOKS.md)). If many mods would need the same event, ask for it to be added to the kit (see [WHY.md](../WHY.md)).

## Data mods
Rules in `scmk.json` use the same events (except `label`), so a rule and a coded mod react at the same moment. See [Numbers and rules](../nocode/NUMBERS_AND_RULES.md).
