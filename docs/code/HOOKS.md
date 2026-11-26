# Hooks

A hook runs your function around one of the game's, every time the game calls it. Use one when no [event](EVENTS.md) fits.

```python
def mymod_apply_status(original, self, status):
    result = original(self, status)     # the game's version (and other mods' hooks)
    if self is hero and status.key == orgasm_status.key:
        self.willpower -= MYMOD.get("mymod_cost")
    return result                       # what the game's caller gets
MYMOD.wrap(Hero, "apply_status", mymod_apply_status)
```

Your function gets `original` first, then the call's own arguments. Call `original(...)` to run the game's version; return what the call should return. Change the arguments before the call, or the result after it.

## What can be hooked

| Kind | Example | Your function |
|---|---|---|
| a method | `MYMOD.wrap(Hero, "apply_status", fn)` | `fn(original, self, status)` |
| a method the class inherits | `MYMOD.wrap(Hero, "remove_status", fn)` | the same; only `Hero` changes, not its base class |
| a static method | `MYMOD.wrap(Thing, "make", fn)` | `fn(original, ...)` |
| a class method | `MYMOD.wrap(Thing, "load", fn)` | `fn(original, cls, ...)` |
| a property (read) | `MYMOD.wrap(Thing, "size", fn)` | `fn(original, self)`, return the value |
| a function of the game | `MYMOD.wrap(store, "start_battle_encounter", fn)` | `fn(original, ...)` |
| a Ren'Py function | `MYMOD.wrap(renpy, "pause", fn)` | `fn(original, ...)` |

`store` is the game's namespace (`renpy.store`); the game's own functions live there.

## Many mods on one function
Every mod's hook runs. The newest runs first (it's outermost) and its `original` is the previous mod's hook, down to the game's function. To place yours:

```python
MYMOD.wrap(Hero, "apply_status", fn, before=["OtherMod"])   # mine runs before (outside) theirs
MYMOD.wrap(Hero, "apply_status", fn, after=["OtherMod"])    # theirs runs before mine
```

The kit window's Mods tab, "Details for mod authors", lists every function hooked by more than one mod, in the order they run.

## Errors
- **Your function raises:** that one hook is switched off, the kit logs the traceback, warns the player once, and runs `original` instead (or returns its result if it already ran). The game goes on.
- **The game's code raises inside `original`:** it's not your hook's fault. The error passes through as if there were no hook, and your hook stays on.
- **Ren'Py's jumps, calls and loads** inside `original` pass through too.
- **The function doesn't exist** in this game version: `wrap` returns False, logs it and warns the player that a part of your mod doesn't fit this version.

## Taking a hook off
```python
MYMOD.unwrap(Hero, "apply_status")          # all your hooks on it
MYMOD.unwrap(Hero, "apply_status", fn)      # just that one
```
With no kit hook left, the game's own function is put back.

## Good hooks
- **Call `original`**, unless you mean to replace what the game does. Other mods' hooks are inside it.
- **Read settings each time** (`MYMOD.get(...)`), so changes apply at once.
- **Keep it fast**: some functions run every frame or every turn.
- **Check who**: `apply_status` runs for enemies too. `self is hero` (or `self is scmk.game.hero`).
- **Never keep your own objects** on the game's objects (`hero.mymod_thing = MyClass()`): a save holding them won't load once your mod is removed. Use plain values or `MYMOD.save_set`.

## Finding the function
- [Game reference](GAME_REFERENCE.md): the game's main objects, the heroine, statuses, skills, battles, scenes.
- Your game index (`tools/scmk_game_index.py`): every class with its methods.
- The game's code, extracted (`game/source/`).
- After a game update, `tools/scmk_update_check.py` lists hooked functions that moved or vanished.
