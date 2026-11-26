#=============================================================================
# scmk_99_finish.rpy  (SC Mod Kit)
#=============================================================================
#
# After every mod has run its init code: a summary in the kit's log.

init 1001 python:

    def _scmk_summary():
        scmk.log("summary: {} mod(s) on the kit: {}".format(
            len(scmk.mods), ", ".join("{} {}{}".format(m.id, m.version, "" if m.enabled else " (off)") for m in scmk.mods.values())))
        others = [f for f in scmk.active_mods() if f not in set(m.folder for m in scmk.mods.values())]
        if others:
            scmk.log("other enabled mods: " + ", ".join(others))
        for name, ids in _scmk_hooks_report():
            scmk.log("shared hook {}: {}".format(name, " > ".join(ids)))
        for k in SCMK_KEYS:
            scmk.log("key {} = {}{}".format(k.full, k.bound or "-", " ({})".format(k.note) if k.note else ""))

    _scmk_summary()
