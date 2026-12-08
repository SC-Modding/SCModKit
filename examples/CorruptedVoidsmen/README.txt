Corrupted Voidsmen 0.1.0, an SC Mod Kit example

A new enemy for the fights. The first time Eliana comes out of a room with her corruption over 75, word reaches her
that a squad of the ship's voidsmen has fallen to heresy. From her next expedition on, some of the enemies in the
Landing Bay and in Sump City are Voidsmen (each ordinary enemy there with a chance of one in four), for good, even if
her corruption drops again. A Voidsman looks like a bandit and has the bandit's sex events, but he is 30% tougher, hits
30% harder, shoots more often, wears armour 40 (with SC Armour) and gives 150 experience. He has his own name and
lines in six languages.

Needs SC Mod Kit 1.1.5 and SC Armour 0.1.0 or newer. Made for game 0.15. The idea of the Voidsmen is V.'s.

Install: unzip so you have mods\CorruptedVoidsmen\mod.json, then Modifications, tick SC Mod Kit, SC Armour and
Corrupted Voidsmen, Apply and Restart. A save made with it loads without it: its Voidsmen come back as bandits.

For modders: cv_00.rpy is short and commented. It shows an enemy type of your own made from one of the game's
(MOD.enemy_type) with its own numbers, name and lines, joining two places' fights by chance once a saved flag says so,
and a story beat on a label event. See docs/code/API.md, "Fights". No game picture or text is copied: the bandit's
cards and sex events are used where they are.
