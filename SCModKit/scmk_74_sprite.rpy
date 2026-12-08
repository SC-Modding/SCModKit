#=============================================================================
# scmk_74_sprite.rpy  (SC Mod Kit)
#=============================================================================
#
# Her outfit stage: the game picks 25, 50, 75 or 100 from her corruption, and every picture of her that changes
# with it reads that stage (her battle pictures, her suit, the stats menu, some scenes). A mod can have a say:
#
#   def mymod_stage(stage):
#       return 100 if mymod_torn() else None          # None: no say
#   MYMOD.sprite_stage(mymod_stage)
#
# Mods are asked in the order they registered, each told the stage so far, after the game's own rule.

## api-section: Her pictures
## api: MOD.sprite_stage(fn) -> bool
## Lets `fn(stage)` change her outfit stage (25, 50, 75 or 100) everywhere the game reads it: her battle pictures, her suit, the stats menu, the scenes that follow it. Return a stage or None (no say). Mods are asked in their registration order, each told the stage so far; a switched-off mod isn't asked. False if the game has changed.

init -880 python:

    SCMK_SPRITE_STAGES = []             # (mod, fn)
    SCMK_SPRITE_STATE = {"hooked": False}

    def _scmk_sprite_stage(original, self, *args, **kwargs):
        stage = original(self, *args, **kwargs)
        for mod, fn in SCMK_SPRITE_STAGES:
            if not mod.enabled:
                continue
            r = fn(stage)
            if r in SCMK_SPRITE_STAGE_VALUES:
                stage = r
        return stage

    def _scmk_sprite_stage_add(mod, fn):
        if not mod.enabled:
            return False
        if not SCMK_SPRITE_STATE["hooked"]:
            cls = getattr(renpy.store, SCMK_SPRITE_CLASS, None)
            SCMK_SPRITE_STATE["hooked"] = (cls is not None and getattr(cls, SCMK_SPRITE_STAGE, None) is not None
                                           and scmk.me.wrap(cls, SCMK_SPRITE_STAGE, _scmk_sprite_stage))
        if not SCMK_SPRITE_STATE["hooked"]:
            mod.log("sprite_stage: the game has changed (no {}.{})".format(SCMK_SPRITE_CLASS, SCMK_SPRITE_STAGE))
            mod.warn(scmk_t("w_part_missing", log=mod._log_name()))
            return False
        SCMK_SPRITE_STAGES.append((mod, mod.guard(fn)))
        mod.log("asked about her outfit stage")
        return True

    SCMKMod.sprite_stage = lambda self, fn: _scmk_sprite_stage_add(self, fn)
