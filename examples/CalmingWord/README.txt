Calming Word 0.1.0, an SC Mod Kit example

A willpower skill for battles. Eliana speaks a calming word: a short cut-in shows, the enemy she faces loses 15
arousal, and she is Calm for 3 turns (5 stamina back each turn). She can't use it again while she is Calm, and Calm
ends with the battle. It costs 30 willpower and is in the Willpower menu, after the game's own skills.

Needs SC Mod Kit 0.6.7 or newer. Made for game 0.15.

Install: unzip so you have mods\CalmingWord\mod.json, then Modifications, tick SC Mod Kit and Calming Word, Apply
and Restart.

For modders: calmingword_10.rpy is short and commented. It shows a skill of your own with a cut-in and a
condition (MOD.skill), a status of your own with its own icon (MOD.status), scmk.stats, scmk.status and the
battle_end event, with texts in two languages. See docs/code/API.md, "Skills" and "Statuses". Its two pictures
in assets/CalmingWord were drawn by a script for this mod: no game art.
