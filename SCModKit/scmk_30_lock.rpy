#=============================================================================
# scmk_30_lock.rpy  (SC Mod Kit)
#=============================================================================
#
# Content that only works where the player has it.
#
# Gating: show something only when the game has it.
#     if scmk.has_replay("some_entry"): ...       the gallery has that entry
#     if scmk.has_label("some_label"): ...         the game has that label
#
# Locking: files a mod ships for paid content can be locked to that content,
# so outside a game that has it they are just noise. The key is made from the
# game's own files (key_files), which only exist in the builds that have the
# content; the key is never in the mod. The kit's pack tool locks the files
# (<file>.gmx); in the game they are opened in memory only.
#
#     LOCK = MYMOD.lock(key_files=("images/some/a.png", "images/some/b.png"),
#                       check="assets/MyMod/check",            # check.gmx holds check_text, locked
#                       check_text=b"MyMod extra, locked")
#     if LOCK.ready():
#         pic = LOCK.image("assets/MyMod/extra/f00.webp")    # reads f00.webp.gmx
#
# Respect the creator: lock and gate paid content, never use this to unlock it.

## api-section: Locked content
## api: MOD.lock(key_files, check, check_text, salt=b"GMX1") -> lock
## Files your mod ships for content only some game builds have, locked to that content: the key comes from the game's own `key_files`, never from the mod. Lock the files with `tools/scmk_pack.py lock`. Use it to keep paid content gated, never to unlock it.
## api: lock.ready() -> bool
## True when the player's game opens the lock (tried once, logged).
## api: lock.loadable(path) -> bool
## True if the locked file `path` (`path.gmx` on disk) exists.
## api: lock.data(path) -> bytes
## A locked file, opened in memory.
## api: lock.image(path) -> displayable
## A locked picture, opened in memory and made once.
## api-skip: lock.decrypt

init -900 python:

    import hashlib as _scmk_hashlib

    class SCMKLock(object):

        def __init__(self, mod, key_files, check, check_text, salt=b"GMX1"):
            self.mod = mod
            self.key_files = tuple(key_files)
            self.check = check
            self.check_text = check_text
            self.salt = salt
            self.key = None
            self.state = None           # None not tried, "ok", "nokey", "locked"
            self._cache = {}

        def _make_key(self):
            h = _scmk_hashlib.sha256(self.salt)
            for p in self.key_files:
                if not renpy.loadable(p):
                    return None
                h.update(_scmk_hashlib.sha256(self.mod.read(p)).digest())
            return h.digest()

        def decrypt(self, name, data):
            # the same both ways: XOR with a keystream from the key and the file's own name
            ks = _scmk_hashlib.shake_256(self.key + name.encode("utf-8")).digest(len(data))
            return (int.from_bytes(data, "little") ^ int.from_bytes(ks, "little")).to_bytes(len(data), "little")

        def ready(self):
            # True when the game's own files open the lock. Tried once, logged.
            if self.state is None:
                try:
                    self.key = self._make_key()
                    if self.key is None:
                        self.state = "nokey"
                    elif renpy.loadable(self.check + ".gmx") and \
                            self.decrypt(self.check, self.mod.read(self.check + ".gmx")) == self.check_text:
                        self.state = "ok"
                    else:
                        self.state = "locked"
                except Exception as e:
                    self.mod.log("lock: opening failed: {}".format(e))
                    self.state = "locked"
                self.mod.log({"ok": "lock: opened by the game's own files",
                              "nokey": "lock: this game does not have the content, locked files stay unused",
                              "locked": "lock: the files do not open with this game (another game version?)"}[self.state])
            return self.state == "ok"

        def loadable(self, path):
            return renpy.loadable(path + ".gmx")

        def data(self, path):
            return self.decrypt(path, self.mod.read(path + ".gmx"))

        def image(self, path):
            # the picture of path (it reads path + ".gmx"), opened in memory, made once
            d = self._cache.get(path)
            if d is None:
                d = self._cache[path] = im.Data(self.data(path), path)
            return d

    SCMKMod.lock = lambda self, key_files, check, check_text, salt=b"GMX1": SCMKLock(self, key_files, check, check_text, salt)
