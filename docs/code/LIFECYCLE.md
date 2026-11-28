# How a mod loads

What happens, in order, from the game's start to a playthrough. Useful when something "isn't there yet".

```
game start
  |  mod_support.rpe.py: mods/enabled.json -> each enabled mod folder joins the game's files
  |
  |  init (every .rpy of the game and the mods, by init number, then by file name)
  |    init -901 .. -900   SC Mod Kit gets ready: `scmk` exists
  |    init -898           SC Mod Kit reads every mod's scmk.json (data mods)
  |    init 0              the game's own setup (classes, constants, screens)
  |    init 10             your mod: scmk.register(...), settings, keys, MYMOD.on(...), MYMOD.wrap(...)
  |    init 999            data mods' numbers are set; the kit's picture-memory settings
  |    init 1000           the kit hands out keys, sets up the events mods listen to, takes its
  |                        error help and file swaps last (after any mod that set the same thing)
  |
  |  the display starts, the start warning, the main menu
  |    the kit's notice list shows (warnings of every mod)
  |
  |  New game  -> label start: the game makes hero, game, story ... -> event game_start
  |  Load      -> the save's hero, game ... come back             -> event game_load
  |
  |  playing: map -> events, battles -> map ...
  |    events: map, new_day, battle_start, battle_end, status_gained, orgasm
  |
  quit (the kit can autosave first)
```

## What exists when

| Name | From | Note |
|---|---|---|
| `scmk` | init -900 | use it from init -899; the template uses init 10 |
| the game's classes (`Hero`, `Game` ...) | the game's init (mostly init 0 and before) | hook them from init 10 |
| the game's constants (`LEWD_ANIMATION_PAUSE` ...) | the game's init | data mods change them at init 999 |
| `translation` (texts) | the game's init | |
| `hero`, `game`, `event_manager`, `story` | when a playthrough starts or loads | not on the main menu: check `scmk.game.in_game()` |
| `persistent` (settings) | always | the same for every playthrough |
| save data (`MYMOD.save_get`) | during a playthrough | per save file |

## Init order
- Within one init number, files run in the order of their names (all mods together), so don't rely on running before another mod at the same number.
- Code at init below -900 runs before the kit: `scmk` doesn't exist yet.
- An error directly in `init python` stops the whole game at start. Put your setup in an `@MYMOD.init` function: an error there switches only your mod off.
- Keys, file swaps, replaced images and screens and events added after init (from init 1000, or while playing) still work: the kit applies them as they come.

## Who wins when two mods want the same thing
| what | who wins | the other mod |
|---|---|---|
| hooks (`MOD.wrap`) | all run, the newest first; `before=` / `after=` set the order, and it holds when more hooks come later | runs too |
| keys (`MOD.key`) | the first in load order | gets no key until the player picks one on the Keys page |
| file swaps, picture edits, replaced images (`swap_file`, `edit_picture`, `replace_image`) | the first registered | a quiet warning, the game's or the first mod's picture shows |
| replaced screens (`replace_screen`), gallery entries (`gallery_redirect`) | the first registered | a warning |
| events (`MOD.on`) | all run, in the order they were added (load order) | runs too |

When a mod is switched off (after an error, or a kit version it can't run on), the kit takes back all of the above for it.

## The kit window and notices
- Each mod on the kit gets a tab (its version, author, the description from its README, its settings).
- `MYMOD.warn(...)` before the main menu goes in the notice list shown there; later ones show as a short notice.

## Saves
- Settings (`persistent`) are shared by every playthrough; save data goes in each save.
- The kit saves only plain values for mods, so a save still loads when a mod is removed.
- The kit's autosaves happen on the map, on the daily report after sleeping and when leaving (main menu, quit), on normal difficulty only (the game has no saves on hard).

## Errors while playing
With crash help on (the default), an error in a mod's file shows the kit's window: which mod, a crash save, keep playing or turn the mod off. An error in the game's own code shows "The game had a problem", with a bug report for the game's creator (one text file: the error, the player's last steps, what was on screen as text, the mods that are on; no screenshots), unless the player chose no reports: then Ren'Py's usual error screen. Mods don't need to do anything for this.
