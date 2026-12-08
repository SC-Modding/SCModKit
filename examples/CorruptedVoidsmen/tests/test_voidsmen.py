"""Corrupted Voidsmen's tests: the kit's test loader with stand-ins for the game, SC Armour (mods/SCArmour, next to
the kit's repo) when it is there, then this example's init blocks.

    python -I examples/CorruptedVoidsmen/tests/test_voidsmen.py
"""
import os
import sys
import types
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
EXAMPLE = os.path.dirname(HERE)
REPO = os.path.dirname(os.path.dirname(EXAMPLE))
ARMOUR = os.environ.get("SCA_REPO") or os.path.join(os.path.dirname(REPO), "SCArmour")
sys.path.insert(0, os.path.join(REPO, "tests"))
import test_kit as T  # noqa: E402

HAVE_ARMOUR = os.path.isfile(os.path.join(ARMOUR, "tests", "test_armour.py"))
if HAVE_ARMOUR:
    sys.path.insert(0, os.path.join(ARMOUR, "tests"))
    import test_armour as A  # noqa: E402


def blocks(folder):
    out = []
    for fn in sorted(os.listdir(folder)):
        if fn.endswith(".rpy"):
            out += [(p, fn, c) for p, c in T.python_blocks(os.path.join(folder, fn))]
    return out


def voidsmen_kit(armour=True):
    if armour and HAVE_ARMOUR:
        k, store = A.armour_kit(load_mod=False)
        mods = A.mod_blocks() + blocks(EXAMPLE)
    else:
        k = T.load_kit()
        store = k["store"]
        store.main_menu = False
        store.hero = types.SimpleNamespace(corruption=10)
        store.Translate = type("Translate", (T._GameTranslate,), {})
        store.translation = store.Translate()
        k["SCMK_EVENT_STATE"]["ready"] = True
        mods = blocks(EXAMPLE)
    store.ENDURANCE = "endurance"
    store.ENEMY_BATTLE_ACTION_HIT, store.ENEMY_BATTLE_ACTION_LEWD_ATTACK = "hit", "lewd_attack"
    store.ENEMY_BANDIT = {"enemy_type": "bandit", "endurance": 400, "experience": 100, "hit_replica": 3,
                          "die_replica": 3, "bait_replica": 3, "enemy_card_image": {"1": 1, "2": 1},
                          "sex_event_pool": ["cock", "vaginal"],
                          "actions_weights": {"no_mood": {"hit": 1.0, "lewd_attack": 2.0},
                                              "horny": {"hit": 0.0, "lewd_attack": 2.0}}}
    store.ENEMY_FAMILY_PRESSURE = {"bandit": 1.25}
    store.Enemy = type("Enemy", (T._GameEnemy,), {})
    store.get_enemy = lambda location, enemy_config, difficulty_modifier=1, heresy_modifier=1: \
        store.Enemy(**enemy_config)
    store.get_fight_generation_values = lambda game_state, location=None, difficulty=None, heresy_score=None: \
        (1.0, 1.0, 3)
    store.game = types.SimpleNamespace(day=1, level=types.SimpleNamespace(
        location=types.SimpleNamespace(key="landingbay"), difficulty=1, heresy_score=0, nodes=[]))
    store.cv_fallen = False                                           # the example's `default`
    k["renpy"].random = types.SimpleNamespace(random=lambda: 0.1)
    called = []
    k["renpy"].call_in_new_context = lambda label, *a: called.append(label)
    for _, fn, code in sorted(mods, key=lambda b: (b[0], b[1])):
        exec(compile(code, fn, "exec"), k)
    return k, store, called


def made(k, store, location="landingbay"):
    enemies = [store.Enemy(enemy_type="bandit"), store.Enemy(enemy_type="bandit")]
    e = k["scmk"].emit("enemies_made", enemies=enemies, room=None, location=location, encounter="x", config={})
    return [x.enemy_type for x in e.enemies]


class Voidsmen(unittest.TestCase):
    def test_type_registered(self):
        k, store, _ = voidsmen_kit()
        d = k["SCMK_ENEMY_TYPES"]["voidsman"]
        self.assertEqual(d["like"], "bandit")
        c = d["config"]
        self.assertEqual((c["endurance"], c["experience"]), (520, 150))            # 30% tougher, his hits too
        self.assertEqual(c["actions_weights"]["no_mood"]["hit"], 1.5)               # the bigger gun, used more
        self.assertEqual(store.ENEMY_BANDIT["actions_weights"]["no_mood"]["hit"], 1.0)   # the game's untouched
        self.assertEqual(d["appears"], {"landingbay": 0.25, "underdecks": 0.25})

    def test_appear_only_after_the_beat(self):
        k, store, _ = voidsmen_kit()
        self.assertEqual(made(k, store), ["bandit", "bandit"])
        store.cv_fallen = True
        self.assertEqual(made(k, store), ["voidsman", "voidsman"])
        self.assertEqual(made(k, store, "underdecks"), ["voidsman", "voidsman"])
        self.assertEqual(made(k, store, "culthideout"), ["bandit", "bandit"])
        store.hero.corruption = 60                                                  # fallen men don't come back
        self.assertEqual(made(k, store), ["voidsman", "voidsman"])

    def test_beat_once(self):
        k, store, called = voidsmen_kit()
        store.hero.corruption = 70
        k["scmk"].emit("label", label="go_room.after_room")
        self.assertEqual((called, store.cv_fallen), ([], False))
        store.hero.corruption = 80
        k["scmk"].emit("label", label="map")
        self.assertEqual(called, [])
        k["scmk"].emit("label", label="go_room.after_room")
        k["scmk"].emit("label", label="go_room.after_room")
        self.assertEqual((called, store.cv_fallen), (["cv_fallen_beat"], True))

    @unittest.skipUnless(HAVE_ARMOUR, "SC Armour isn't next to the kit's repo")
    def test_armour_40(self):
        k, store, _ = voidsmen_kit()
        self.assertEqual(k["sca_points_for"]("voidsman"), 40)

    def test_without_sc_armour(self):
        k, store, _ = voidsmen_kit(armour=False)
        self.assertIn("voidsman", k["SCMK_ENEMY_TYPES"])

    def test_texts_in_six_languages(self):
        import json
        k, store, _ = voidsmen_kit()
        d = k["SCMK_ENEMY_TYPES"]["voidsman"]
        for lang in ("en", "ru", "fr", "es", "de", "zh-Hans"):
            self.assertIn(lang, d["name"])
            for kind, by_lang in d["lines"].items():
                self.assertIn(lang, by_lang, (kind, lang))
                if kind != "tooltip":
                    self.assertEqual(len(by_lang[lang]), len(by_lang["en"]), (kind, lang))
            with open(os.path.join(EXAMPLE, "translation", lang, "mod_CorruptedVoidsmen.json"),
                      encoding="utf-8-sig") as f:
                texts = json.load(f)
            self.assertEqual(sorted(texts), sorted(k["CV_TEXTS_EN"]), lang)
            for v in list(texts.values()) + [d["name"][lang]]:
                self.assertNotIn("—", v)


if __name__ == "__main__":
    unittest.main(verbosity=2)
