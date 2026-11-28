#=============================================================================
# scmk_36_picedit.rpy  (SC Mod Kit)
#=============================================================================
#
# Picture edits: change one of the game's pictures without copying it.
#
#   MYMOD.edit_picture("images/scenes/map/map_bg.png", tint="#80a0ff", brightness=0.1,
#                      when=lambda: MYMOD.get("mymod_on"))
#
# The game's picture stays in the game. When the game loads it, the kit
# applies the edits to it in memory: colour (tint, brightness, saturation,
# contrast, opacity), flip, crop (then scaled back to the picture's size), and
# a picture of your own drawn on top (layer). A mod ships only these settings
# and its own layers, never the game's art.
#
# Edits apply when the picture is loaded, so a change shows after a restart.
# When two mods edit the same picture, the first one registered wins and the
# other gets a quiet warning, as with swap_file. A picture another mod swaps
# (swap_file) is edited as it comes out of that swap.

## api-section: Picture edits
## api: MOD.edit_picture(game_path, when=None, tint=None, brightness=0, saturation=1, contrast=1, opacity=1, flip=None, crop=None, layer=None, layer_opacity=1) -> bool
## Changes one of the game's pictures in memory while the game loads it: nothing is copied. `tint` is a `"#rrggbb"` colour the picture is multiplied by; `brightness` -1 to 1 (0: as it is); `saturation` 0 (grey) to 3 (1: as it is); `contrast` 0 to 3 (1: as it is); `opacity` 0 to 1; `flip` `"horizontal"`, `"vertical"` or `"both"`; `crop` `[x, y, width, height]`, scaled back to the picture's size; `layer` a picture of yours drawn on top (a path like `MOD.asset("stars.png")`), with `layer_opacity`. Applies while `when()` is True; changes show after a restart.

init -900 python:

    SCMK_PIC_EDITS = {}          # game path -> (mod, edits, when)
    # SCMK_PIC_EDIT_KEYS, SCMK_PIC_FLIPS and scmk_check_picture_edits are in scmk_70_datamods.rpy (the shared checker)
    _SCMK_PIC_STATE = {"hooked": False}
    _SCMK_IM = renpy.display.im

    class SCMKRawPicture(_SCMK_IM.Image):
        # the game's picture as it is, without any mod's edits (for the Mod Maker's preview)
        pass

    class _SCMKSurface(_SCMK_IM.ImageBase):
        # an already loaded picture, as the start of a chain of edits (never cached)
        def __init__(self, surf, name, **properties):
            properties["cache"] = False
            super(_SCMKSurface, self).__init__("scmk_surface", name, id(surf), **properties)
            self.surf = surf

        def load(self):
            return self.surf

    def _scmk_hex_rgb(color):
        c = str(color).lstrip("#")
        if len(c) == 3:
            c = "".join(ch * 2 for ch in c)
        return tuple(int(c[i:i + 2], 16) / 255.0 for i in (0, 2, 4))

    def scmk_picture_edited(base, edits, size, cache=True):
        # the image manipulators that do `edits` to `base` (an image of `size`)
        IM = _SCMK_IM
        kw = {} if cache else {"cache": False}
        d = base
        mats = []
        b = float(edits.get("brightness", 0) or 0)
        if b:
            mats.append(IM.matrix.brightness(b))
        s = float(edits.get("saturation", 1) if edits.get("saturation") is not None else 1)
        if s != 1:
            mats.append(IM.matrix.saturation(s))
        c = float(edits.get("contrast", 1) if edits.get("contrast") is not None else 1)
        if c != 1:
            mats.append(IM.matrix.contrast(c))
        if edits.get("tint"):
            mats.append(IM.matrix.tint(*_scmk_hex_rgb(edits["tint"])))
        o = float(edits.get("opacity", 1) if edits.get("opacity") is not None else 1)
        if o != 1:
            mats.append(IM.matrix.opacity(o))
        if mats:
            m = mats[0]
            for x in mats[1:]:
                m = x * m
            d = IM.MatrixColor(d, m, **kw)
        flip = edits.get("flip")
        if flip in SCMK_PIC_FLIPS:
            d = IM.Flip(d, horizontal=flip in ("horizontal", "both"), vertical=flip in ("vertical", "both"), **kw)
        crop = edits.get("crop")
        if crop:
            x, y, w, h = [int(v) for v in crop]
            d = IM.Scale(IM.Crop(d, (x, y, w, h), **kw), size[0], size[1], **kw)
        layer = edits.get("layer")
        if layer:
            top = IM.Image(layer)
            lo = float(edits.get("layer_opacity", 1) if edits.get("layer_opacity") is not None else 1)
            if lo != 1:
                top = IM.MatrixColor(top, IM.matrix.opacity(lo), **kw)
            d = IM.Composite(size, (0, 0), d, (0, 0), top, **kw)
        return d

    def _scmk_pic_load(original, self, *args, **kwargs):
        if type(self) is not _SCMK_IM.Image:
            return original(self, *args, **kwargs)
        e = SCMK_PIC_EDITS.get(self.filename)
        if e is None:
            return original(self, *args, **kwargs)
        mod, edits, when = e
        try:
            on = mod.enabled and (when is None or when())
        except Exception as ex:
            mod.log("picture edit: condition for {} failed: {}".format(self.filename, ex))
            on = False
        if not on:
            return original(self, *args, **kwargs)
        raw = original(self, *args, **kwargs)
        try:
            d = scmk_picture_edited(_SCMKSurface(raw, self.filename), edits, raw.get_size(), cache=False)
            return d.load()
        except Exception as ex:
            mod.log("picture edit of {} failed, the game's picture is shown: {}".format(self.filename, ex))
            mod.log(_scmk_traceback.format_exc())
            mod.warn(scmk_t("w_part_off", log=mod._log_name()), notify=False)
            return raw

    def _scmk_edit_picture(mod, game_path, when=None, **edits):
        if not mod.enabled:
            return False
        edits = {k: v for k, v in edits.items() if v is not None}       # None: that edit isn't used
        bad = scmk_check_picture_edits(edits)
        if bad:
            for b in bad:
                mod.log("edit_picture {}: {}".format(game_path, b))
            mod.warn(scmk_t("w_part_missing", log=mod._log_name()))
            return False
        if game_path in SCMK_PIC_EDITS and SCMK_PIC_EDITS[game_path][0] is not mod:
            other = SCMK_PIC_EDITS[game_path][0]
            mod.log("picture edit clash: {} is already edited by {}, this one is skipped".format(game_path, other.id))
            mod.warn(scmk_t("w_image_taken", other=other.name), notify=False)
            return False
        if not mod.loadable(game_path):
            mod.log("edit_picture: the game has no {}".format(game_path))
            mod.warn(scmk_t("w_part_missing", log=mod._log_name()))
            return False
        if edits.get("layer") and not mod.loadable(edits["layer"]):
            mod.log("edit_picture: the layer {} is missing".format(edits["layer"]))
            mod.warn(scmk_t("w_file"))
            return False
        SCMK_PIC_EDITS[game_path] = (mod, dict(edits), when)
        if not _SCMK_PIC_STATE["hooked"]:
            _SCMK_PIC_STATE["hooked"] = scmk.me.wrap(_SCMK_IM.Image, "load", _scmk_pic_load)
        mod.log("picture edit for {}: {}".format(game_path, ", ".join("{}={}".format(k, v) for k, v in sorted(edits.items()))))
        return True

    SCMKMod.edit_picture = lambda self, game_path, when=None, **edits: _scmk_edit_picture(self, game_path, when, **edits)
