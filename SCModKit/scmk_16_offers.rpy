#=============================================================================
# scmk_16_offers.rpy  (SC Mod Kit)
#=============================================================================
#
# Mods talking to each other: one mod offers a function, others may hook it.
#
#   in Gallery Motion:   GMK.offer("may_run", gm_may_run)          gm_may_run(part) -> its answer
#                        GMK.offered("may_run")("cum")              calls it through every other mod's hook
#   in Battle Motion:    BM.wrap_offered("GalleryMotion", "may_run", bm_may_run)
#                        def bm_may_run(original, part): ... return original(part) or something else
#
# The hooks work like MOD.wrap: the newest runs first, before=/after= order them, an error switches that hook off
# with a warning and the offering mod's own answer is used. A mod later in the load order may offer what an
# earlier one already hooks: the hook is put on when the offer comes. One that never comes gets a plain warning
# when the game has started. Bug reports list who hooks what (as "GalleryMotion.offer.may_run").

## api-section: Mods talking to each other
## api: MOD.offer(name, fn) -> None
## Offers your function `fn` under `name`, so other mods can hook it with `wrap_offered`. Call it yourself through `MOD.offered(name)`, so their hooks run.
## api: MOD.offered(name) -> callable
## Your offered function with every other mod's hook on it. Raises KeyError if you never offered `name`.
## api: MOD.wrap_offered(mod_id, name, fn, before=None, after=None) -> bool
## Hooks the function another mod offers, like `MOD.wrap`: `fn(original, ...)`. True when it is on now. False when that mod hasn't offered it (yet): it goes on when the mod offers it, and if it never does, you get a plain warning when the game has started.
## api: scmk.offers(mod_id) -> list
## The names that mod offers.

init -895 python:

    class SCMKOffers(object):
        # one per offering mod: its offered functions are attributes, so MOD.wrap hooks them like any function
        def __init__(self, mod_id):
            self.__name__ = "{}.offer".format(mod_id)
            self._names = []

    SCMK_OFFERS = {}             # mod id -> SCMKOffers
    SCMK_OFFER_WAITING = []      # [(wrapping mod, mod id, name, fn, before, after)] until the offer comes

    def _scmk_offer(mod, name, fn):
        o = SCMK_OFFERS.setdefault(mod.id, SCMKOffers(mod.id))
        setattr(o, name, fn)
        if name not in o._names:
            o._names.append(name)
        mod.log("offers {}".format(name))
        for w in list(SCMK_OFFER_WAITING):
            if w[1] == mod.id and w[2] == name:
                SCMK_OFFER_WAITING.remove(w)
                w[0].wrap(o, name, w[3], before=w[4], after=w[5])

    def _scmk_offered(mod, name):
        o = SCMK_OFFERS.get(mod.id)
        if o is None or name not in o._names:
            raise KeyError("{} offers no {!r}".format(mod.id, name))
        return lambda *args, **kwargs: getattr(o, name)(*args, **kwargs)

    def _scmk_wrap_offered(mod, mod_id, name, fn, before=None, after=None):
        if not mod.enabled:
            return False
        o = SCMK_OFFERS.get(mod_id)
        if o is not None and name in o._names:
            return mod.wrap(o, name, fn, before=before, after=after)
        SCMK_OFFER_WAITING.append((mod, mod_id, name, fn, before, after))
        mod.log("waits for {} to offer {}".format(mod_id, name))
        return False

    def _scmk_offers_finish():
        # start-up is over: what was never offered won't be
        for mod, mod_id, name, fn, before, after in SCMK_OFFER_WAITING:
            mod.log("{} never offered {} (is it installed, and new enough?)".format(mod_id, name))
            # a mod that isn't there, when the hooking mod's needs= already warned about a missing one: no second notice
            needs_said = any(not scmk.has_mod(n, spec) for n, spec in mod.needs.items())
            if mod_id in scmk.mods and scmk.mods[mod_id].enabled or not needs_said:
                mod.warn(scmk_t("w_part_missing", log=mod._log_name()))
        del SCMK_OFFER_WAITING[:]

    SCMKMod.offer = lambda self, name, fn: _scmk_offer(self, name, fn)
    SCMKMod.offered = lambda self, name: _scmk_offered(self, name)
    SCMKMod.wrap_offered = lambda self, mod_id, name, fn, before=None, after=None: \
        _scmk_wrap_offered(self, mod_id, name, fn, before, after)
    SCMKKit.offers = lambda self, mod_id: list(SCMK_OFFERS[mod_id]._names) if mod_id in SCMK_OFFERS else []

init 1000 python:
    _scmk_offers_finish()
