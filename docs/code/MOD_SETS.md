# Mod sets

Since SC Mod Kit 0.9.24 a player can save the mods that are on, with their kit settings, as a named set on the kit's
Game page, switch to another set (the game restarts with it) and delete one. The sets live in one small file that
other tools can read, show and apply too: a mod manager such as SCModStore, or a tool of your own. This page is its
format and how the kit applies a set. The kit's code is `SCModKit/scmk_62_modsets.rpy`.

## Where it is

`mods/mod_sets.json`, beside the game's own `mods/enabled.json`. A file, not a folder: the game lists every folder in
`mods/` as a mod. Written as UTF-8 JSON, whole, through a temp file that replaces it.

```json
{
  "schema_version": 1,
  "sets": [
    {
      "name": "Story only",
      "saved": "2026-12-06T21:40:12",
      "kit": "0.9.24",
      "mods": [
        {"id": "SCModKit", "name": "SC Mod Kit", "version": "0.9.24", "folder": "SCModKit"},
        {"id": "MyMod", "name": "My Mod", "version": "1.2.0", "folder": "MyMod"},
        {"id": "MyOldMod", "name": "MyOldMod", "version": "", "folder": "MyOldMod"}
      ],
      "settings": {
        "MyMod": {"mymod_fast": true, "mymod_power": 20}
      }
    }
  ]
}
```

| Key | What it is |
|---|---|
| `"schema_version"` | `1`. A kit that meets a higher number shows no sets and never writes the file |
| `"sets"` | the sets, in the order the player made them |
| a set's `"name"` | what the player called it, 1 to 40 characters; names are unique ignoring case (saving under a name in use replaces that set, in its place) |
| `"saved"` | when it was saved, local time, `YYYY-MM-DDTHH:MM:SS` |
| `"kit"` | the kit's version that saved it |
| `"mods"` | every mod the game had enabled, **in load order**: the order of `mods/enabled.json` when it was saved (which SCModStore 0.4.0 uses as the load order; the bare game sorts it) |
| a mod's `"id"` | its `mod.json` `"id"`, or its folder name when it has none, as in [A save's mods](SAVE_RECORD.md) |
| `"name"`, `"version"`, `"folder"` | its `mod.json` name and version (or the folder name and `""`), and its folder in `mods/` |
| `"settings"` | for each mod on the kit with a settings page (not the kit's own Game page, which is about the PC), its page's values by key: `{mod id: {key: value}}`, the mod id being the same `"id"` its entry in `"mods"` has. Values are plain JSON. A mod without a kit page has no entry: a set only switches it on or off |

**Fields the kit doesn't know are kept.** When the kit rewrites the file it keeps any other top-level key, any other
key of a set, and any entry of `"sets"` it can't read (not an object, or without a name string), which it doesn't show.
So a tool can add its own fields.

**A file the kit can't read** (not JSON, not an object, `"schema_version"` missing or not a number, `"sets"` not a list)
is never overwritten: the next save renames it to `mod_sets.broken-YYYYMMDD-HHMMSS.json` beside it and starts a new
file, and the player is told the name.

## How the kit applies a set

1. **The mods:** each mod of the set is matched to an installed folder by its id, or else by its folder (as a save's
   record is). The kit's own folder is always added, and a mod manager that's on now (SCModStore) stays on. A mod of
   the set that isn't installed stays off; the player is told which before the switch.
2. **The settings:** for the mods the set turns on, each value goes into Ren'Py's `persistent` under its key, the old
   value kept for undo in `persistent.scmk_modset_undo`. A key is skipped unless it's a plain name
   (`[A-Za-z][A-Za-z0-9_]*`) not starting with `scmk_`. For a mod loaded now, only keys its own settings page declares
   are written, with a value its row can take (a toggle takes a bool, a slider a number in its range, a choice one of
   its values); an entry under the kit's own id is skipped. For a mod the set turns on that isn't loaded yet, the
   values are written and checked at the next start (step 5). A settings entry may also be keyed by a mod's register
   id (`scmk.register`), as the kit's first 0.9.24 builds wrote it.
3. **The switch:** the kit calls the game's own `mod_support.apply(folders)`, which writes `enabled.json` and restarts
   the game. SCModStore replaces that function with its own (its duplicate-label check and loose-file overrides run),
   and keeps its own order for the mods already on, adding new ones by name. The kit never writes `enabled.json`
   itself.
4. **If the game doesn't restart** (an error writing the file, or SCModStore refusing), every setting goes back to its
   old value and the player is told.
5. **At the next start**, when the game starts, after every mod's init code (build your settings page in init): a key the set
   wrote that no page of a mod on now declares, or whose value its row can't take, goes back to its old value. Then
   the undo is cleared.

## For a mod manager

The format is meant to be shared (it went to SCModStore as a Shared format issue). A manager may show the sets, apply
one itself (with the load order of `"mods"`, which the kit can't pass through the game's apply), or leave applying to
the kit. If it applies a set itself, writing the settings as in step 2 and clearing nothing else gives the same result
as the kit; a manager that skips the settings switches only the mods.
