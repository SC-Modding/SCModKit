# Skills and statuses without code (scmk.json)

A skill is something the heroine can do in battle, from her Willpower or Attack menu. A status is an icon in her
row that lasts some turns and can do something every turn. Both go in `scmk.json`, next to
[numbers, rules and settings](NUMBERS_AND_RULES.md). The game shows, charges and counts them like its own.

[SC Mod Studio and the in-game Mod Maker](MOD_STUDIO.md) make them with forms: every field on your desktop, and a short form for a skill
in the game. The example `examples/CalmingWordNoCode` is the whole thing: a skill with a cut-in that calms the enemy and makes
the heroine Calm for 3 turns. `examples/CalmingWord` is the same mod in code.

## A status

```json
"statuses": [
  {
    "key": "mymod_calm",
    "icon": "calm.png",
    "turns": 3,
    "every_turn": {"add": {"stamina": 5}},
    "tooltip": {"en": "{size=+3}Calm{/size}\n{i}5 stamina back each turn.{/i}",
                "ru": "{size=+3}Покой{/size}\n{i}5 выносливости каждый ход.{/i}"}
  }
]
```

| | What | Needed |
|---|---|---|
| `"key"` | its name for the game: letters, digits and `_`, starting with your mod's name (`"mymod_calm"`), so no other mod has it | yes |
| `"icon"` | your picture, 50 x 50, in `assets/<your folder>/` (`"calm.png"`), or one of the game's icons by name: `"debuff"`, `"defence"`, `"stun"`, `"arousal"` | yes |
| `"turns"` | how many turns it lasts; or `"infinite": true` until something takes it off | yes |
| `"every_turn"` | changes made once a turn while it is on, like a rule's (`add`, `sub`, `set`, `mult`, `give_status`, `notify`). A name like `"stamina"` is the one who has the status | no |
| `"stats"` | the game's stat changes while it is on, like its own statuses: `{"_evade_modifier": 0.1}` (names in the game index) | no |
| `"group"` | a name: a new status of the same group replaces the old one | no |
| `"battle_only"` | `true`: it comes off when the battle ends | no |
| `"tooltip"` | what shows when the player points at the icon: a name in `{size=+3}...{/size}`, then the text. One text, or one per language | no |
| `"short"` | a letter or two shown on the icon | no |

The heroine still acts while she has your status. A status of a mod that is no longer installed is taken off when
a save loads.

## A skill

```json
"skills": [
  {
    "key": "mymod_calming_word",
    "name": {"en": "Calming Word", "ru": "Слово покоя"},
    "tooltip": {"en": "{size=+3}Calming Word{/size}\n{i}The enemy loses 15 arousal; she is Calm for 3 turns.{/i}"},
    "menu": "willpower",
    "cost": 30,
    "cost_type": "willpower",
    "target": "enemy",
    "cutin": "cutin.png",
    "not_while": "mymod_calm",
    "does": [{"sub": {"enemy.arousal": 15}, "give_status": "mymod_calm"}],
    "message": {"en": "A calming word: the enemy's arousal drops by 15."}
  }
]
```

| | What | Needed |
|---|---|---|
| `"key"` | its name for the game, with your mod's name in front | yes |
| `"menu"` | `"willpower"` (the Willpower menu) or `"stamina"` (the Attack menu); battles only | yes |
| `"cost"`, `"cost_type"` | what it costs: `"willpower"`, `"stamina"`, `"energy"` or `"momentum"`. The game greys it out when she can't pay, and takes it | yes |
| `"target"` | `"enemy"` (needs an enemy to face) or `"none"` | yes |
| `"does"` | a list of changes, each like a rule's. `"enemy.arousal"` is the enemy she faces, `"stamina"` is her. `give_status` gives her a status: yours (from `"statuses"`) or one of the game's | yes |
| `"name"`, `"tooltip"` | its name in the menu and what shows when the player points at it. One text, or one per language | no |
| `"cutin"` | a picture shown over the battle for a moment before it works (1920 x 1080, see-through around it), in `assets/<your folder>/` | no |
| `"icon"` | a small picture next to its name in the menu | no |
| `"not_while"` | a status key: greyed out while she has it | no |
| `"message"` | a line in the battle chat after it works | no |

## Mistakes

The kit checks the file when the game starts. A mistake is written in your mod's log (`mod_logs\<your mod>.txt`)
with its line, in plain words, and your mod stays off until it's fixed. [SC Mod Studio and the in-game Mod Maker](MOD_STUDIO.md) check it
while you edit. A key the game or another mod already has gives a short notice; that one status or skill is left
out and the rest of your mod works. A change to something that isn't there (`"enemy.lust"`) gives a notice the
first time the skill is used, and the battle goes on.
