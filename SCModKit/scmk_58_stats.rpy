#=============================================================================
# scmk_58_stats.rpy  (SC Mod Kit)
#=============================================================================
#
# The heroine's and the enemies' numbers, read and written so a mod keeps working when a game update renames one.
#
#   scmk.stats.get("hero", "stamina")             the heroine's stamina (None if the game has no such number)
#   scmk.stats.get(enemy, "arousal", 0)           an enemy's arousal, 0 if it has none
#   scmk.stats.set("hero", "willpower", 40)       through the game's own setter, so its limits still apply
#   scmk.stats.max("hero", "stamina")             the most it can be now
#
# A name the game doesn't have gives the default and one line in the kit's log, never a crash. When the game
# renames a number, the new name goes in SCMK_STAT_ALIASES (scmk_10_gamemap.rpy) and mods keep using the old one.

## api-section: Stats
## api: scmk.stats
## The heroine's and the enemies' numbers, safe across game updates: `get`, `set` and `max` below.
## api: scmk.stats.get(who, name, default=None) -> value
## A number of the heroine (`who="hero"`) or of any heroine or enemy object (`scmk.battle.current_enemy()`), like `"stamina"`, `"willpower"`, `"arousal"`, `"corruption"`. If the game has no such number (or there is no heroine), you get `default`, and the kit's log says so once.
## api: scmk.stats.set(who, name, value) -> bool
## Sets it through the game's own setter, so the game's limits apply (stamina never goes over its maximum). False if the game has no such number.
## api: scmk.stats.max(who, name) -> number or None
## The most that number can be now: the game's `max_<name>` (which shrinks with fatigue), 100 for momentum and for an enemy's arousal (the game's own limits), None if the game has neither.

init -880 python:

    SCMK_STAT_MAX_FIXED = {"momentum": 100, "arousal": 100, "corruption": 100, "fatigue": 100, "cruelty": 100}

    class SCMKStats(object):
        def __init__(self):
            self._said = set()

        def _who(self, who):
            if isinstance(who, str):
                return getattr(renpy.store, who, None) if who == "hero" else None
            return who

        def _name(self, obj, name):
            # the name this game uses for it: the kit's own first, then the names it had before or after a rename
            for n in (name,) + tuple(SCMK_STAT_ALIASES.get(name, ())):
                try:
                    getattr(obj, n)
                    return n
                except AttributeError:
                    continue
                except Exception:
                    return n
            return None

        def _missing(self, obj, name):
            key = (type(obj).__name__, name)
            if key not in self._said:
                self._said.add(key)
                scmk.me.log("stats: {} has no number '{}' in this game version".format(type(obj).__name__, name))

        def get(self, who, name, default=None):
            obj = self._who(who)
            if obj is None:
                return default
            n = self._name(obj, name)
            if n is None:
                self._missing(obj, name)
                return default
            try:
                return getattr(obj, n)
            except Exception:
                return default

        def set(self, who, name, value):
            obj = self._who(who)
            if obj is None:
                return False
            n = self._name(obj, name)
            if n is None:
                self._missing(obj, name)
                return False
            try:
                setattr(obj, n, value)
                return True
            except Exception as e:
                scmk.me.log("stats: can't set '{}' of {}: {}".format(name, type(obj).__name__, e))
                return False

        def max(self, who, name):
            obj = self._who(who)
            if obj is None:
                return None
            if name in SCMK_STAT_MAX_FIXED:          # the game's setters clamp these to 100, whatever max_<name> says
                return SCMK_STAT_MAX_FIXED[name]
            n = self._name(obj, "max_" + name)
            if n is None:
                return None
            try:
                return getattr(obj, n)
            except Exception:
                return None

    SCMKKit.stats = SCMKStats()
