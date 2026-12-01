Calming Word (no code) 0.1.0, an SC Mod Kit example

The same mod as examples/CalmingWord, made without code: everything is in scmk.json. A willpower skill for
battles: Eliana speaks a calming word, a short cut-in shows, the enemy she faces loses 15 arousal, and she is Calm
for 3 turns (5 stamina back each turn). She can't use it again while she is Calm, and Calm ends with the battle. It costs 30 willpower and is in
the Willpower menu, after the game's own skills. Texts in English and Russian.

Needs SC Mod Kit 0.7.2 or newer. Made for game 0.15. Install one of the two Calming Words, not both (they would
give her two skills that do the same).

Install: unzip so you have mods\CalmingWordNoCode\mod.json, then Modifications, tick SC Mod Kit and Calming Word
(no code), Apply and Restart.

For modders: scmk.json has a "statuses" part (Calm: its icon, 3 turns, what it does each turn, its tooltip) and a
"skills" part (the skill: its menu, cost, target, cut-in, what it does, the line in the battle chat). The pictures
are in assets/CalmingWordNoCode/; they were drawn by a script for this mod: no game art. See
docs/nocode/SKILLS_AND_STATUSES.md. examples/CalmingWord is the same mod in code.
