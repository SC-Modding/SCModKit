#=============================================================================
# calmingword_10.rpy  (Calming Word, an SC Mod Kit example)
#=============================================================================
# A willpower skill for battles: the heroine speaks a calming word. A cut-in shows, the enemy she faces loses
# 15 arousal, and she gets the status Calm for 3 turns (+5 stamina each turn). She can't use it again while
# she is Calm. It shows:
# - a skill of your own in the game's battle menu (MOD.skill), with a cut-in and a condition;
# - a status of your own with its own icon (MOD.status) and something it does every turn;
# - the heroine's and the enemy's numbers through scmk.stats, so a game update that renames one can't crash it;
# - giving, checking and taking a status (scmk.status), and the battle_end event;
# - texts in two languages (translation/en and translation/ru).
# Its two pictures (assets/CalmingWord) were drawn by a script for this mod: no game art.

init 10 python:

    if "scmk" in globals():
        # kit=: only for kits before 0.9.20 (they can't read mod.json); keep it equal to mod.json's "SCModKit"
        CALMINGWORD = scmk.register("CalmingWord", version="0.1.0", kit=">=0.6.7")

        CALMINGWORD_AROUSAL = 15         # what the word takes off the enemy's arousal
        CALMINGWORD_STAMINA = 5          # what Calm gives back each turn

        def calmingword_calm_turn(e):
            # Calm, once a turn: a little stamina back, never over her maximum
            stamina = scmk.stats.get(e.who, "stamina", 0)
            most = scmk.stats.max(e.who, "stamina")
            new = stamina + CALMINGWORD_STAMINA
            scmk.stats.set(e.who, "stamina", min(new, most) if most is not None else new)

        CALMINGWORD_CALM = CALMINGWORD.status("calmingword_calm", icon=CALMINGWORD.asset("status_calm.png"),
                                              duration=3, every_turn=calmingword_calm_turn)

        def calmingword_speak(e):
            if e.enemy is not None:
                arousal = scmk.stats.get(e.enemy, "arousal", 0)
                scmk.stats.set(e.enemy, "arousal", max(0, arousal - CALMINGWORD_AROUSAL))
            scmk.status.give("hero", CALMINGWORD_CALM)
            e.message(CALMINGWORD.text("spoken").format(amount=CALMINGWORD_AROUSAL))

        def calmingword_usable(hero, event_manager):
            return not scmk.status.has("hero", "calmingword_calm")       # not again while she is Calm

        CALMINGWORD.skill("calmingword", menu="willpower", cost=30, cost_type="willpower", target="enemy",
                          run=calmingword_speak, cutin=CALMINGWORD.asset("cutin.png"), condition=calmingword_usable)

        def calmingword_after_battle(e):
            scmk.status.take("hero", "calmingword_calm")                 # Calm ends with the battle

        CALMINGWORD.on("battle_end", calmingword_after_battle)
