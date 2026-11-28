#=============================================================================
# scmk_37_images.rpy  (SC Mod Kit)
#=============================================================================
#
# Replacing one of the game's images by its name (the name in `show` and
# `scene`, not a file). The game sometimes defines its images again while it
# runs; the kit notices and puts yours back on top of the new one.
#
#   MYMOD.replace_image("image_some_event_frame", MYMOD.asset("frame.webp"),
#                       when=lambda: MYMOD.get("mypics_on"))
#
#   # or built from the game's own image, each time the game defines it:
#   def mymod_make(game_image):
#       return Transform(game_image, zoom=1.1)
#   MYMOD.replace_image("image_some_event_frame", make=mymod_make)
#
# When two mods replace the same image, the first one registered keeps it and
# the other gets a quiet warning. A mod switched off gets the game's image back.

## api-section: Game images by name
## api: MOD.replace_image(name, picture=None, when=None, make=None) -> bool
## Shows `picture` (a file path or a displayable) wherever the game shows its image `name` (the name used in `show` / `scene`, like `"image_some_event_frame"`).
## - `when`: a function; while it returns False the game's own image shows.
## - `make`: instead of `picture`, a function `make(game_image)` that builds yours from the game's (None if the game has no such image yet). It runs again each time the game defines the image anew.
## Calling it again for the same image adds a layer: `make` then gets your previous layer as its image.
## When two mods replace the same image, the first one registered keeps it and the other gets a quiet warning. Returns False if it can't be used.
## api: MOD.restore_image(name) -> bool
## Gives the game its own image back (all your layers on it).

init -900 python:

    class SCMKImageLayer(object):
        def __init__(self, picture, when, make):
            self.picture = picture
            self.when = when
            self.make = make
            self.cond = None            # the condition in words, made once

    class SCMKImage(object):
        # one game image a mod replaces: its layers, built in order on top of the game's image
        def __init__(self, mod, ref):
            self.mod = mod
            self.ref = ref
            self.layers = []
            self.installed = None       # what the kit put in the game's image table
            self.original = None        # the game's image under it
            self.active = True

    SCMK_IMAGES = {}                    # image name tuple -> SCMKImage, in the order registered
    SCMK_IMG_STATE = {"ready": False, "n": 0}

    def _scmk_image_ref(name):
        return tuple(name.split()) if isinstance(name, str) else tuple(name)

    def _scmk_image_cond(e, layer):
        # ConditionSwitch takes a condition in words: the kit keeps the mod's function in the store under a name
        if isinstance(layer.when, str):
            return layer.when
        SCMK_IMG_STATE["n"] += 1
        name = "_scmk_img_when_{}".format(SCMK_IMG_STATE["n"])
        mod, when = e.mod, layer.when
        def cond():
            try:
                return bool(mod.enabled and when())
            except Exception as ex:
                mod.log("replace_image: the condition for {} failed: {}".format(" ".join(e.ref), ex))
                return False
        setattr(renpy.store, name, cond)
        return name + "()"

    def _scmk_image_apply(e, again=False):
        # (re)puts the mod's image in place; nothing to do while the game's table still has it
        # (again: a layer was added, build it anew on the game's image)
        if not (e.active and e.mod.enabled):
            return
        images = renpy.display.image.images
        cur = images.get(e.ref)
        if cur is not None and cur is e.installed:
            if not again:
                return
            cur = e.original
        try:
            new = cur
            for layer in e.layers:
                built = layer.make(new) if layer.make is not None else renpy.easy.displayable(layer.picture)
                if built is None:
                    continue
                if layer.when is not None:
                    if layer.cond is None:
                        layer.cond = _scmk_image_cond(e, layer)
                    built = ConditionSwitch(layer.cond, built, "True", new if new is not None else Null())
                new = built
        except Exception as ex:
            e.active = False
            e.mod.log("ERROR in replace_image {}: {}".format(" ".join(e.ref), ex))
            e.mod.log(_scmk_traceback.format_exc())
            e.mod.warn(scmk_t("w_part_off", log=e.mod._log_name()))
            return
        if new is None or new is cur:
            return
        e.original = cur
        e.installed = new
        images[e.ref] = new

    def _scmk_images_check(*args, **kwargs):
        for e in list(SCMK_IMAGES.values()):
            _scmk_image_apply(e)

    def _scmk_replace_image(mod, name, picture=None, when=None, make=None):
        if not mod.enabled:
            return False
        ref = _scmk_image_ref(name)
        if picture is None and make is None:
            mod.log("replace_image {}: give a picture or make=".format(" ".join(ref)))
            return False
        e = SCMK_IMAGES.get(ref)
        if e is not None and e.mod is not mod:
            mod.log("image clash: {} is already replaced by {}, this one is skipped".format(" ".join(ref), e.mod.id))
            mod.warn(scmk_t("w_image_taken", other=e.mod.name), notify=False)
            return False
        if e is None:
            e = SCMKImage(mod, ref)
            SCMK_IMAGES[ref] = e
            mod.log("replaces the image {}".format(" ".join(ref)))
        else:
            mod.log("adds a layer to the image {}".format(" ".join(ref)))
        e.layers.append(SCMKImageLayer(picture, when, make))
        if SCMK_IMG_STATE["ready"]:
            _scmk_image_apply(e, again=True)
        return True

    def _scmk_restore_image(mod, name):
        ref = _scmk_image_ref(name)
        e = SCMK_IMAGES.get(ref)
        if e is None or e.mod is not mod:
            return False
        del SCMK_IMAGES[ref]
        images = renpy.display.image.images
        if e.installed is not None and images.get(ref) is e.installed:
            if e.original is not None:
                images[ref] = e.original
            else:
                del images[ref]
        mod.log("gave the game its image {} back".format(" ".join(ref)))
        return True

    def _scmk_images_undo(mod):
        for ref, e in list(SCMK_IMAGES.items()):
            if e.mod is mod:
                _scmk_restore_image(mod, ref)

    SCMK_UNDO.append(_scmk_images_undo)
    SCMKMod.replace_image = lambda self, name, picture=None, when=None, make=None: _scmk_replace_image(self, name, picture, when, make)
    SCMKMod.restore_image = lambda self, name: _scmk_restore_image(self, name)

init 1000 python:
    # the game has defined its images by now; later ones are applied as they come.
    # The game may define an image again while it runs: checked at start, after a load and at each interaction.
    SCMK_IMG_STATE["ready"] = True
    _scmk_images_check()
    config.start_callbacks.append(_scmk_images_check)
    config.after_load_callbacks.append(_scmk_images_check)
    config.start_interact_callbacks.append(_scmk_images_check)
