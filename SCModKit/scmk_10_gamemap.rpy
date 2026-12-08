#=============================================================================
# scmk_10_gamemap.rpy  (SC Mod Kit)
#=============================================================================
#
# Every name of the game's that the kit relies on, in one place: its screens, labels, functions, values and
# files. When the game changes one of them, this is the only file to update.
#
# It is checked once when the game starts: a name the game no longer has is written in the kit's log
# (mod_logs\SCModKit.txt) with what stops working, and every bug report says so. The tool
# tools\scmk_update_check.py reads SCMK_GAME_MAP too (keep it a plain dict of strings), so
# "--mod mods\SCModKit" checks the kit against a new game build before anyone plays it.
#
# Names a mod uses are the mod's own business: the update check reads those from its files.

init -900 python:

    SCMK_GAME_MAP = {
        # the game's screens: renpy.has_screen
        "screen": {
            "main_menu": "the kit's notices wait for the main menu",
            "map_screen": "autosaves on the map, the lighter map",
            "sleep_screen": "the autosave after sleeping",
            "battle_screen": "scmk.game.in_battle()",
            "modifications": "the SC Mod Kit button in Modifications",
            "lewd_animation": "the lewd_shown and cum_shown events (the game's close-up)",
            "battle_animation": "a mod skill's cut-in (MOD.skill cutin=)",
            "perk_upgrade_menu": "MOD.perk_set: the tab on the skill page",
            "diamond_button": "MOD.perk_set: the tab's diamond",
        },
        # the game's labels: renpy.has_label
        "label": {
            "map": "the autosave on the map",
            "splashscreen": "click past the start warning",
            "load_translation": "the kit's copy of the start warning (scmk_splashscreen)",
            "main_event.before_hero_action": "the turn_start event",
            "main_event.end_turn": "the turn_end event",
            "send_system_message": "a mod skill's lines in the battle chat (e.message)",
            "battle_hero_turn.hit": "MOD.skill attack=: each hit",
            "hero_walk": "MOD.skill attack=: back after the attack",
            "prepare_down_event": "MOD.scene: back to the fight at its end",
            "event_core.scene": "MOD.scene: shows the scene",
            "location_core.check_scene_availability": "MOD.scene",
            "check_ends": "MOD.scene: her defeat",
            "check_sex_event_stamina_skills": "MOD.scene: her skills",
            "check_sex_event_energy_skills": "MOD.scene: her skills",
            "check_sex_event_willpower_skills": "MOD.scene: her skills",
            "arousal_core.enemy_cum": "MOD.scene: his finish",
            "arousal_event.orgasm": "MOD.scene: her orgasm",
            "send_enemy_message": "MOD.scene: the chat",
            "send_hero_message": "MOD.scene: the chat",
            "gallery_replay": "MOD.scene: its gallery entry",
            "main_event.main_loop": "MOD.scene: the scene's turns",
        },
        # the game's functions and methods (Class.method, or a name in the store): hooked or called
        "function": {
            "Game.change_day": "the new_day event",
            "Game.is_normal_difficulty": "saves only on normal difficulty, scmk.game.normal_difficulty()",
            "start_battle_encounter": "the battle_start event",
            "Hero.apply_status": "the orgasm event",
            "Translate.load": "mods' texts in the game's languages",
            "star_move": "the lighter map stars",
            "mod_support.description": "mod descriptions in the player's language in Modifications",
            "EventManager.configure_event_scene": "the sex_start event",
            "EventManager.clean_scene_setup": "the sex_end event",
            "resolve_hero_attack": "the hero_hit event",
            "resolve_secondary_damage": "the hero_hit event (kind secondary)",
            "apply_enemy_attack_damage": "the enemy_hit event",
            "EventManager.clean_action": "the hero_skill event",
            "EventManager.clean": "the hero_skill event (none from a reset)",
            "resolve_enemy_lewd_action": "the enemy_lewd_attack event",
            "prepare_level_room_encounter": "the enemies_made event",
            "Enemy.get_portrait_image": "MOD.enemy_type: the like type's cards",
            "get_enemy": "MOD.enemy_type: its enemies (appears=, and a save without its mod)",
            "get_fight_generation_values": "MOD.enemy_type appears=: the level's difficulty and heresy",
            "AttackSpec": "MOD.skill attack=",
            "Perk": "MOD.perk",
            "GeneratedPerkTree": "MOD.perk_set",
            "make_selected_diamond_image": "MOD.perk_set: the tab picked",
            "SpriteInterface.get_corruption_sprite_stage": "MOD.sprite_stage",
            "Status.abbreviation": "scmk.status.set_stat number=",
            "begin_battle_action": "MOD.skill attack=",
            "Status": "MOD.status (mods' own statuses)",
            "StatusInterface.check_status": "a mod status's every_turn",
            "Translate.get_value": "mods' status and skill texts",
            "Skill": "MOD.skill (mods' own skills)",
            "Skill.check_available": "a mod skill's condition=",
            "Skill.bind_action": "MOD.skill",
            "get_basic_willpower_skills": "mods' skills in the Willpower menu",
            "get_basic_stamina_skills": "mods' skills in the Attack menu",
            "choose_enemy_sex_event": "MOD.scene_pool",
            "EventManager.request_event_scene_transition": "scmk.scene.start",
            "enemy_allows_sex_actions": "scmk.scene.start (the game's no_sex_actions status)",
            "SceneManager": "MOD.scene (mods' new scenes)",
        },
        # values the game defines when it starts
        "store": {
            "REPLAY_MENU_DATA": "gallery entries, scmk.has_replay()",
            "MOD_MENU_ART": "the kit window's buttons (flat colors without it)",
            "NOT_FOUND_TRANSLATE": "the kit's texts in the game's languages",
            "translation": "texts in the game's languages",
            "mod_support": "the mods list, load order, switching mods on and off",
            "FONT_TEXT_ANY": "the game's fonts in every language: the kit window, the start warning in Chinese",
            "PRE_ACTION_CALC": "MOD.status with when='pre'",
            "POST_ACTION_CALC": "MOD.status with when='post' (the default)",
            "BATTLE_ANIMATION_DURATION": "how long a mod skill's cut-in shows",
            "BATTLE_LABEL": "MOD.skill: the battle menus",
            "MAIN_MENU_ID": "MOD.skill: the menu after a skill",
            "SKILL_TARGET_NONE": "MOD.skill target='none'",
            "SKILL_TARGET_CURRENT_ENEMY": "MOD.skill target='enemy'",
            "WILLPOWER_LABEL": "MOD.skill cost_type='willpower'",
            "STAMINA_LABEL": "MOD.skill cost_type='stamina'",
            "ENERGY_LABEL": "MOD.skill cost_type='energy'",
            "MOMENTUM_LABEL": "MOD.skill cost_type='momentum'",
            "SEX_EVENT_PROFILES": "scmk.scene: the game's sex events",
            "EVENT_SOURCE_DOWN": "scmk.scene.start: only when the heroine is down",
            "SEX_EVENT_MENU_ID": "MOD.scene: her skills' menu",
            "jerk_status": "MOD.scene: men without a place",
            "ORGASM_CAUSE_ENEMY_INTERACTION": "MOD.scene: her orgasm",
            "ENEMY_SEX_REPLICA": "MOD.scene: the chat",
            "ENEMY_HARASSMENT_REPLICA": "MOD.scene: the chat",
            "REPLICA_SEX_REACTION_KEY": "MOD.scene: the chat",
            "REPLICA_HARASSMENT_REACTION_KEY": "MOD.scene: the chat",
            "TAGS_SEXUAL": "MOD.scene: the chat",
            "PERK_STAT_DEFENCE_MODIFIER": "the hero_hit and enemy_hit events' raw damage",
            "EVENT_SOURCE_BATTLE": "the hero_skill event (fights only)",
            "EVENT_SOURCE_DOWN": "the hero_skill event (fights only)",
        },
        # values that only exist in a running game: listed, not checked at start
        "runtime": {
            "hero": "scmk.game.hero, the orgasm event",
            "game": "scmk.game.day, difficulty",
            "battle_result": "the battle_end event",
            "event_manager": "scmk.battle (turn, enemies, current enemy, sex event)",
            "current_scene": "scmk.battle.sex_event().scene, the sex_start event",
            "orgasm_status": "the orgasm event",
            "str_gallery_scene": "scmk.game.replay_id(), MOD.scene's replay",
            "str_transition_label": "MOD.scene: which scene the game jumped to",
            "modifications.str_preview": "which mod is picked in Modifications (for the SC Mod Kit button)",
        },
        # the game's files
        "file": {
            "images/interface/chuch_menu/container.png": "the kit window's background (a flat color without it)",
            "sound/background/main_menu_splashscreen.ogg": "the music of the kit's copy of the start warning",
            "images/interface/status/debuff.png": "MOD.status: the game's status icons are here, mods' icons are added here",
        },
    }

    # the names the kit's code uses, from the map above
    SCMK_MAIN_MENU = "main_menu"
    SCMK_MAP_SCREEN = "map_screen"
    SCMK_BATTLE_SCREEN = "battle_screen"
    SCMK_MODMENU = "modifications"
    SCMK_EVENT_MANAGER = "event_manager"
    SCMK_TURN_START_LABEL = "main_event.before_hero_action"
    SCMK_TURN_END_LABEL = "main_event.end_turn"
    SCMK_CLOSEUP_SCREEN = "lewd_animation"                 # the game's close-up, args[0] is the picture's name
    SCMK_CLOSEUP_LABELS = ("arousal_event.", "cum_event.")  # the labels that show one
    SCMK_CUM_IMAGE_PREFIX = "image_cum_event"              # a close-up of a cum (the others are arousal)
    SCMK_AUTOSAVE_SCREENS = ("sleep_screen",)          # the game's screens that are a good moment to save
    SCMK_MAP_LABEL = "map"
    SCMK_SPLASH_LABEL = "splashscreen"
    SCMK_PANEL = "images/interface/chuch_menu/container.png"
    SCMK_GAME_SLOTS = (1, 50)                          # the game's save list: page 1, slots 1 to 50
    SCMK_BTN_POS = (755, 818)                          # in Modifications: right of "Enabled: N of M", inside the list
    SCMK_BTN_SIZE = (200, 50)
    SCMK_STATUS_CLASS = "Status"                       # MOD.status makes one of these
    SCMK_STATUS_ICONS = "images/interface/status/"     # the status_icon screen shows <here><icon>.png
    SCMK_SKILL_CLASS = "Skill"                         # MOD.skill makes one of these
    SCMK_SKILL_ICONS = "images/interface/skills/"      # a skill's icon is <here><key>.png, when there is one
    SCMK_SCENE_PROFILES = "SEX_EVENT_PROFILES"         # key -> {"label", "desire_key", "desire_limit"}
    SCMK_SCENE_CHOOSE = "choose_enemy_sex_event"       # (enemy, hero, difficulty, is_down, rng): picks from enemy.sex_event_pool
    SCMK_SCENE_DOWN = "EVENT_SOURCE_DOWN"              # event_manager.source while the heroine is down
    SCMK_SCENE_ALLOWS = "enemy_allows_sex_actions"     # (enemy) -> False while it has the no_sex_actions status
    SCMK_SCENE_FILES = "images/scenes/"                # a scene's files: <here><scene>/<file>
    SCMK_STATUS_TEXTS = "ui.statuses."                 # a status's name/tooltip is <here><key>, short name <key>_abbreviation
    # MOD.scene (a whole new sex event): the game's scene class, its names for a scene, and what a scene can use
    SCMK_SCENE_BASE = "SceneManager"                   # the class of current_scene (models/scene_manager.rpy)
    SCMK_SCENE_PREPARE = "prepare_{}_event"            # a scene's label: the profile's "label", jumped to
    SCMK_SCENE_STATUS = "{}_status"                    # a position's status: the game's Status object
    SCMK_SCENE_ENEMY_PREFIX = "ENEMY_"                 # the game's enemy configs: ENEMY_<TYPE> = {"enemy_type": ...}
    SCMK_SCENE_GALLERY_TEXTS = "ui.gallery."           # a gallery card's title and hint: <here><id>_title, _hint
    SCMK_SCENE_DESIRES = ("cock", "mouth", "breast", "pussy", "ass")
    SCMK_SCENE_ACTS = ("cock", "handjob", "mouth_fingers", "mouth_touch", "breast_nipples", "breast_touch",
                       "breast_slap", "footjob", "titjob", "pussy_clitor", "pussy_fingers", "pussy_touch", "ass_touch",
                       "ass_smash", "anal_fingers", "anal_hole", "mouth_fuck", "pussy_fuck", "anal_fuck")  # arousal_event.<act>
    SCMK_SCENE_CUM = {"miss": "cum_event.miss", "hair": "cum_event.hair", "hand": "cum_event.hand",
                      "legs": "cum_event.legs", "breast": "cum_event.breast", "mouth": "cum_event.mouth",
                      "face": "cum_event.face", "pussy_in": "cum_event.in_pussy", "pussy_on": "cum_event.on_pussy",
                      "ass_in": "cum_event.in_ass", "ass_on": "cum_event.on_ass"}  # a place (hero.cum's key) -> its label
    SCMK_SCENE_LOCATIONS = ("landingbay", "underdecks", "culthideout")       # the three gallery_replay knows
    # her orgasm in a turn is counted by the act (the game's STATISTIC_KEY_ORGASM_BY_<this>); others: PETTING
    SCMK_SCENE_ORGASM_BY = {"pussy_fuck": "PUSSY_SEX", "anal_fuck": "ANAL_SEX", "mouth_fuck": "MOUTH_SEX",
                            "handjob": "HANDJOB", "titjob": "BREAST", "breast_nipples": "BREAST",
                            "breast_touch": "BREAST", "breast_slap": "BREAST", "cock": "COCK_WATCH"}
    SCMK_SCENE_SEX_ACTS = ("pussy_fuck", "anal_fuck", "mouth_fuck")          # the chat's sex lines; others harassment
    SCMK_SCENE_LINES = {True: ("ENEMY_SEX_REPLICA", "REPLICA_SEX_REACTION_KEY"),
                        False: ("ENEMY_HARASSMENT_REPLICA", "REPLICA_HARASSMENT_REACTION_KEY")}
    # a man without a place watches and strokes himself, as the game's jerk turns (bandit's .jerk)
    SCMK_SCENE_JERK = {"status": "jerk", "act": "cock", "cum": ("hair", "face", "breast", "miss")}
    SCMK_SCENE_DOWN_LABEL = "prepare_down_event"       # back to the fight (the game's events' end)

    # scmk.stats: when the game renames one of the heroine's or the enemies' numbers, add
    # "the name mods use": ("the game's new name", ...) here, and mods keep working
    SCMK_FIGHT_HIT = "resolve_hero_attack"             # (hero, enemy, values, intent, ...) -> HitResolution
    SCMK_FIGHT_SECONDARY = "resolve_secondary_damage"  # (enemy, damage, ...) -> (enemy hit, damage after defence)
    SCMK_FIGHT_ENEMY_HIT = "apply_enemy_attack_damage"  # (hero, enemy, difficulty, stamina_multiplier) -> (damage, crit)
    SCMK_FIGHT_SKILL_DONE = "clean_action"             # EventManager: self.skill is the skill just used
    SCMK_FIGHT_BEGIN = "begin_battle_action"           # (event_manager, skill=...): a skill's action begins
    SCMK_FIGHT_RESET = "clean"                      # EventManager.clean(): a scene's or fight's reset (calls clean_action)
    SCMK_FIGHT_SOURCES = ("EVENT_SOURCE_BATTLE", "EVENT_SOURCE_DOWN")   # event_manager.source in a fight
    SCMK_FIGHT_LEWD = "resolve_enemy_lewd_action"      # -> (desire, action, label)
    SCMK_FIGHT_LEWD_ACTIONS = ("soft_lewd_attack", "hard_lewd_attack")
    SCMK_FIGHT_PREPARE = "prepare_level_room_encounter"   # (game, room, config, ...): fills room.prepared_enemies
    SCMK_FIGHT_DEF_STAT = "PERK_STAT_DEFENCE_MODIFIER"
    SCMK_ET_ENEMY_CLASS = "Enemy"                      # its get_portrait_image: images/interface/enemy_list/<type>_<card>/
    SCMK_ET_MAKE = "get_enemy"                         # (location, config, difficulty_modifier, heresy_modifier) -> Enemy
    SCMK_ET_CARDS = "/enemy_list/"
    SCMK_ET_REGULAR = "regular"                        # ENEMY_RARITY_REGULAR: the enemies a mod's type may stand in for
    SCMK_ET_TYPE_TEXT = "ui.enemies.type_{}"
    SCMK_ET_TOOLTIP_TEXT = "ui.enemies.{}_tooltip"
    SCMK_ET_TABLES = ("ENEMY_FAMILY_PRESSURE", "ENEMY_PASSIVES_BY_TYPE", "BATTLE_ENEMY_ATTACK_SFX_KEYS",
                      "SPEECH_PERSONALITIES", "SPEECH_SIGNATURES")   # the game's dicts by enemy type
    SCMK_ET_ENCOUNTERS_SUFFIX = "_LEVEL_ENCOUNTERS"    # LANDINGBAY_LEVEL_ENCOUNTERS...: wave_rules recipes by type
    SCMK_SPRITE_CLASS = "SpriteInterface"              # the heroine's pictures (models/sprite.rpy)
    SCMK_SPRITE_STAGE = "get_corruption_sprite_stage"  # her outfit stage from her corruption: 25, 50, 75, 100
    SCMK_SPRITE_STAGE_VALUES = (25, 50, 75, 100)
    SCMK_PERK_CLASS = "Perk"                        # Perk(key, icon, stats, required=[keys], price=n)
    SCMK_PERK_TREE = "GeneratedPerkTree"               # (perks, layout=, rank_labels=): the skill page's panel shows it
    SCMK_PERK_MENU = "perk_upgrade_menu"               # the skill page (zorder 10)
    SCMK_PERK_MENU_VARS = ("selected_perk_set", "selected_perk_label")   # its screen variables: what its panel shows
    SCMK_PERK_TITLE = "perks.{}_description"           # a perk's name (the game's key)
    SCMK_PERK_HELP = "perks.{}_text"                   # its card's text, "\n\n• " before the effect lines
    SCMK_PERK_SET_LABEL = "ui.perk_upgrade.scmk_{}"    # a mod set's title, over the panel
    SCMK_PERK_TAB_POS = (20, 640)                      # the first mod tab, under the game's six diamonds
    SCMK_STAT_ALIASES = {}

    SCMK_GAME_MISSING = []          # [(kind, name, what stops working)], filled when the game starts

    def _scmk_game_has(kind, name):
        if kind == "screen":
            return renpy.has_screen(name)
        if kind == "label":
            return renpy.has_label(name)
        if kind == "file":
            return renpy.loadable(name)
        if kind == "store":
            return name in renpy.store.__dict__
        if kind == "function":
            parts = name.split(".")
            obj = renpy.store.__dict__.get(parts[0])
            for p in parts[1:]:
                obj = getattr(obj, p, None)
            return obj is not None
        return True

    def scmk_game_check():
        # [(kind, name, what stops working)] for each name the kit relies on that this game doesn't have
        out = []
        for kind, names in SCMK_GAME_MAP.items():
            if kind == "runtime":
                continue
            for name, what in names.items():
                try:
                    ok = _scmk_game_has(kind, name)
                except Exception:
                    ok = False
                if not ok:
                    out.append((kind, name, what))
        return out

init 1001 python:
    # after the game and every mod have run their init code
    SCMK_GAME_MISSING[:] = scmk_game_check()
    if SCMK_GAME_MISSING:
        for _k, _n, _w in SCMK_GAME_MISSING:
            scmk.log("WARNING game {} {} not found (the game changed?): {} won't work".format(_k, _n, _w))
    else:
        scmk.log("game names: all {} the kit relies on are there".format(
            sum(len(v) for k, v in SCMK_GAME_MAP.items() if k != "runtime")))
