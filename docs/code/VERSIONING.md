# Versions and compatibility

## Kit versions
The kit's version is `MAJOR.MINOR.PATCH` (`scmk.version`, and `version` in its `mod.json`).

| Change | Means | Your mod |
|---|---|---|
| PATCH (0.1.0 → 0.1.1) | fixes only | nothing to do |
| MINOR (0.1 → 0.2) | new features, nothing removed | keeps working; use the new parts if you want them |
| MAJOR (0.x → 1.0, 1.x → 2.0) | something you use may change | read the changelog's "Changed" part before updating |

**The promise from 1.0 on:** within one MAJOR version, nothing in [the reference](../reference/API_REFERENCE.md) is removed or changes meaning, and every `scmk.json` that works keeps working. A mod made for 1.2 works with 1.9. Something that has to go is first marked "deprecated" in the changelog and in the log, and only removed in the next MAJOR version.

Before 1.0 (now), MINOR versions may still change the API. Every change is listed in the changelog with what to do.

Only what's in the reference (and the `scmk.json` parts in [Numbers and rules](../nocode/NUMBERS_AND_RULES.md)) is promised. Names starting with `_scmk`, `SCMK_` and anything not in the reference may change in any version.

## Saying what your mod needs
```python
MYMOD = scmk.register("MyMod", version="1.2.0", game=">=0.15", needs={"Raise Arms": ">=1.0"})
if not scmk.version_ok(scmk.version, ">=0.2"):
    MYMOD.warn("needs SC Mod Kit 0.2 or newer")
```
- `game=` is the game versions you tested on. Use `">=0.15"` for code that works on newer versions, and `"==0.15"` for pictures made for one version.
- A spec that doesn't match only warns. The player decides.

## Your own versions
- Bump `version` in `mod.json` for every release. The release tool refuses a tag that doesn't match.
- Packed art (an `.rpa`) can carry its own version file. `MYMOD.check_file_version(...)` warns when scripts and art don't match.

## Game updates
- The game's names and files change between versions. The kit doesn't hide that.
- Run `tools/scmk_update_check.py` with the old and the new game. Fix what it lists. Test with `tools/scmk_test`, then raise your `game=` spec.
- Hooks through `MYMOD.wrap` and checks like `scmk.has_label` turn a missing name into a warning instead of a crash.
