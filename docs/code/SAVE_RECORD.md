# A save's mods

Since SC Mod Kit 0.9.23, every save of the game (the player's own, and the kit's autosaves, quick saves and crash
saves) records which mods were on when it was made. The kit reads it back to mark a save whose mods differ in the
game's Save and Load lists ("Mods changed", before the date) and to warn before loading it ("Load anyway" or
"Cancel"). It warns, never blocks. This page is for anyone who reads the record: a tool, a mod manager, a curious
modder. The kit's code is `SCModKit/scmk_62_savemods.rpy`.

## Where it is

In the save's json (what Ren'Py's `renpy.slot_json(slot)` and `FileJson(slot)` give, also inside the save file as
`json`), under the key `"scmk_mods"`:

```json
"scmk_mods": {
  "format": 1,
  "mods": {
    "SCModKit": {"name": "SC Mod Kit", "version": "0.9.23", "folder": "SCModKit"},
    "SCMotion": {"name": "SC Motion", "version": "0.2.12", "folder": "SCMotion"},
    "MyOldMod": {"name": "MyOldMod", "version": "", "folder": "MyOldMod"}
  }
}
```

| Key | What it is |
|---|---|
| `"format"` | `1`. A kit that meets another number doesn't warn (a later kit's record) |
| `"mods"` | every mod the game had enabled (`mods/enabled.json`), with or without the kit |
| a mod's key | its `mod.json` `"id"`, or its folder name when it has no `mod.json` (or one without an id) |
| `"name"` | its `mod.json` `"name"`, or the folder name |
| `"version"` | its `mod.json` `"version"`, else the version it gave `scmk.register`, else `""` |
| `"folder"` | its folder in `mods/` |

A save made before 0.9.23, or on a device without the game's mod list, has no `"scmk_mods"`.

## How a save is compared with now

- A mod of the save matches a mod now by its key, or else by its folder. So a mod that gained a `mod.json` since, or
  was moved to another folder with the same id, is still the same mod.
- **Warned:** a mod of the save that isn't installed now; one that is installed (a folder in `mods/`) but not enabled;
  one whose version now is lower than the save's (compared by their numbers: `"1.2.10"` above `"1.2.9"`; when either
  is empty, not compared).
- **Not warned:** a mod enabled since the save; a newer version of one. The save loads, and mods handle their own
  newer versions.
- The game's own check comes first: a save of another game save format is greyed out and can't be loaded at all.
