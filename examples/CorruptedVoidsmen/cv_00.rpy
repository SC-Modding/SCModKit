#=============================================================================
# cv_00.rpy  (Corrupted Voidsmen, an SC Mod Kit example)
#=============================================================================
# A new enemy type made from one of the game's, and a story beat that lets it in. The first time Eliana comes out of
# a room with her corruption over 75, word reaches her that a squad of the ship's voidsmen fell to heresy; from her
# next expedition on, they stand in for some of the enemies in the Landing Bay and in Sump City, for good.
# It shows:
# - an enemy type of your own (MOD.enemy_type) made from the bandit: his cards, sex events and sounds, its own name,
#   numbers and lines in six languages, joining the fights of two places by chance once a saved flag says so;
# - a story beat on a label event (the game's go_room.after_room), kept once per playthrough by a `default`;
# - talking to another mod when it is there: SC Armour gives the Voidsmen 40 armour.
# The idea of the Voidsmen is V.'s. No game picture or text is copied: the bandit's are used where they are.

default cv_fallen = False

init 20 python:

    if "scmk" in globals():
        # kit=: only for kits before 0.9.20 (they can't read mod.json); keep it equal to mod.json's "SCModKit"
        CV = scmk.register("CorruptedVoidsmen", version="0.1.0", kit=">=1.1.5")

        CV_TOUGHER = 1.3        # his endurance against the bandit's: his stamina and his hits (the game ties a hit to it)
        CV_MORE_HITS = 1.5      # how much more often he shoots rather than gropes
        CV_CHANCE = 0.25        # each ordinary enemy at the two places is a Voidsman with this chance
        CV_EXPERIENCE = 150

        CV_TEXTS_EN = {
            "beat_1": "Word runs through the decks: a squad of the ship's voidsmen has fallen to heresy.",
            "beat_2": "They threw in with the smugglers, and they took the ship's heavy guns with them.",
            "beat_3": "From now on they will be waiting for her in the Landing Bay and in Sump City.",
        }
        CV.add_text({"en": CV_TEXTS_EN})

        CV_NAME = {"en": "Voidsman", "ru": "Пустотник", "fr": "Matelot du Vide", "es": "Marinero del Vacío",
                   "de": "Leerenmatrose", "zh-Hans": "虚空水手"}
        CV_LINES = {
            "hit": {
                "en": ["The void taught us to hit harder, Sister.", "Feel that? Ship's guns don't miss twice.",
                       "Your Emperor left us out there. Now kneel."],
                "ru": ["Пустота научила нас бить сильнее, сестра.", "Чувствуешь? Корабельные пушки не промахиваются дважды.",
                       "Твой Император бросил нас там. А теперь на колени."],
                "fr": ["Le Vide nous a appris à frapper plus fort, ma Sœur.",
                       "Tu sens ça ? Les canons du vaisseau ne ratent pas deux fois.",
                       "Ton Empereur nous a laissés là-bas. À genoux, maintenant."],
                "es": ["El vacío nos enseñó a golpear más fuerte, Hermana.",
                       "¿Lo sientes? Los cañones de la nave no fallan dos veces.",
                       "Tu Emperador nos dejó allí fuera. Ahora, de rodillas."],
                "de": ["Die Leere hat uns gelehrt, härter zuzuschlagen, Schwester.",
                       "Spürst du das? Schiffsgeschütze verfehlen nicht zweimal.",
                       "Dein Imperator hat uns da draußen gelassen. Jetzt knie."],
                "zh-Hans": ["虚空教会了我们下手更狠，修女。", "感觉到了吗？舰炮不会打偏第二次。",
                            "你的帝皇把我们丢在了外面。现在，跪下。"],
            },
            "bait": {
                "en": ["Too slow. The void moves faster.", "Is that all the chapel gave you?"],
                "ru": ["Слишком медленно. Пустота быстрее.", "И это всё, что дала тебе часовня?"],
                "fr": ["Trop lente. Le Vide va plus vite.", "C'est tout ce que la chapelle t'a donné ?"],
                "es": ["Demasiado lenta. El vacío es más rápido.", "¿Eso es todo lo que te dio la capilla?"],
                "de": ["Zu langsam. Die Leere ist schneller.", "Ist das alles, was dir die Kapelle gegeben hat?"],
                "zh-Hans": ["太慢了。虚空可比你快。", "礼拜堂就只教了你这些？"],
            },
            "die": {
                "en": ["The void... takes me back...", "Should have... stayed faithful..."],
                "ru": ["Пустота... забирает меня...", "Надо было... хранить веру..."],
                "fr": ["Le Vide... me reprend...", "J'aurais dû... rester fidèle..."],
                "es": ["El vacío... me reclama...", "Debí... seguir siendo fiel..."],
                "de": ["Die Leere... holt mich zurück...", "Hätte... treu bleiben sollen..."],
                "zh-Hans": ["虚空……要把我收回去了……", "早该……守住信仰的……"],
            },
            "tooltip": {
                "en": "One of the ship's voidsmen, fallen to heresy with his squad. Armoured, and he carries a heavier gun.",
                "ru": "Один из корабельных пустотников, вместе со своим отрядом впавший в ересь. В броне и с оружием потяжелее.",
                "fr": "Un des matelots du Vide du vaisseau, tombé dans l'hérésie avec son escouade. En armure, avec une arme plus lourde.",
                "es": "Uno de los marineros del vacío de la nave, caído en la herejía con su escuadra. Con armadura y un arma más pesada.",
                "de": "Einer der Leerenmatrosen des Schiffs, mit seinem Trupp der Häresie verfallen. Gepanzert, mit einer schwereren Waffe.",
                "zh-Hans": "舰上的一名虚空水手，与他的小队一同堕入异端。身披护甲，手持更重的枪械。",
            },
        }

        def cv_t(key):
            return CV.text(key, CV_TEXTS_EN.get(key, key))

        def cv_config():
            # his numbers from the bandit's, so a game update to the bandit carries over
            bandit = getattr(store, "ENEMY_BANDIT", None) or {}
            hit = getattr(store, "ENEMY_BATTLE_ACTION_HIT", "hit")
            weights = {mood: dict((a, w * CV_MORE_HITS if a == hit else w) for a, w in by_action.items())
                       for mood, by_action in (bandit.get("actions_weights") or {}).items()}
            return {"experience": CV_EXPERIENCE, "actions_weights": weights}

        def cv_after_room(e):
            # the story beat: the first time she comes out of a room with her corruption over 75
            if e.label != "go_room.after_room" or store.cv_fallen:
                return
            hero = getattr(store, "hero", None)
            if hero is None or (hero.corruption or 0) <= 75:
                return
            store.cv_fallen = True
            CV.log("the voidsmen fell (corruption {})".format(hero.corruption))
            renpy.call_in_new_context("cv_fallen_beat")

        @CV.init
        def cv_setup():
            bandit = getattr(store, "ENEMY_BANDIT", {})
            CV.enemy_type("voidsman", like="bandit", name=CV_NAME,
                          stats={store.ENDURANCE: int(round(bandit.get(store.ENDURANCE, 400) * CV_TOUGHER))},
                          config=cv_config(), lines=CV_LINES,
                          appears={"landingbay": CV_CHANCE, "underdecks": CV_CHANCE},
                          when=lambda: bool(getattr(store, "cv_fallen", False)))
            if "sca_set_points" in globals():
                sca_set_points("voidsman", 40)                      # SC Armour: heavier armour than a bandit's 20
            CV.on("label", cv_after_room)

label cv_fallen_beat:
    $ narrator(cv_t("beat_1"))
    $ narrator(cv_t("beat_2"))
    $ narrator(cv_t("beat_3"))
    return
