"""SC Mod Kit pack tool: archives (.rpa) and the content lock, for mod releases.

    python -I scmk_pack.py pack <release.zip> <out.zip> --rpa NAME.rpa --dir img [--dir assets/MyMod]
        Same zip, but the given folders of the mod go into one Ren'Py archive at the mod folder's root.
        The names inside are the file paths (img/a.png), so the mod's scripts find them as before. Every rig's
        fill pictures (fill/<bone>.png beside its skin.json: made from the game's art) go in too, never loose;
        Export the hole's working files (_hole.png, _start.png) go nowhere.

    python -I scmk_pack.py tree <mod folder> <out.rpa> --dir img
        Packs folders of a mod folder into an archive, for a test in the game (the folder is not changed), every
        rig's fill pictures with them.

    python -I scmk_pack.py lock <mod folder> <out.rpa> --dir assets/MyMod/extra
            --game <game folder> --key-file images/x/a.png --key-file images/x/b.png
            --check assets/MyMod/check --check-text "MyMod extra, locked" [--plain assets/MyMod/version.txt]
        Locks every file of --dir to content of the game: <name>.gmx = the file XOR a keystream of the key and
        its name. The key comes from the game's own key files (loose or inside the game's .rpa archives), so it is
        never in the mod. In the game: MYMOD.lock(key_files, check, check_text).image(name) (scmk_30_lock.rpy).

An .rpa is an obstruction, not protection: anyone can unpack it. The lock is for content of the game that only
some players have; use it to keep that content theirs, never to unlock what the game's creator sells.
"""
import argparse
import hashlib
import io
import json
import os
import pickle
import shutil
import sys
import tempfile
import zipfile
import zlib

RPA_KEY = 0x4D4F4453


def _read(path, encoding=None):
    # read a whole file and close it
    if encoding is None:
        with open(path, "rb") as f:
            return f.read()
    with open(path, encoding=encoding, errors="replace") as f:
        return f.read()


def _write(path, data):
    with open(path, "wb") as f:
        f.write(data)


# ---- archives ------------------------------------------------------------------------------------
def build_rpa(path, files):
    """files: [(name, bytes)] -> an RPA-3.0 archive, checked by reading it back."""
    index = {}
    with open(path, "wb") as f:
        f.write(b"RPA-3.0 %016x %08x\n" % (0, RPA_KEY))
        for name, data in files:
            off = f.tell()
            f.write(data)
            index[name] = [(off ^ RPA_KEY, len(data) ^ RPA_KEY)]
        idx_off = f.tell()
        f.write(zlib.compress(pickle.dumps(index, 2)))
        f.seek(0)
        f.write(b"RPA-3.0 %016x %08x\n" % (idx_off, RPA_KEY))
    back = read_rpa(path)
    if set(back) != {n for n, _ in files}:
        raise SystemExit("archive check failed: file names differ")
    for n, d in files:
        if hashlib.sha256(back[n]).digest() != hashlib.sha256(d).digest():
            raise SystemExit("archive check failed: content differs: " + n)


class _PlainUnpickler(pickle.Unpickler):
    # Ren'Py's archive format stores its index as a pickle, so it can't be read as JSON. The index only holds
    # dicts, lists, tuples, numbers and strings. find_class refuses every class and function lookup, which is
    # the only way a pickle can run code, so even a hostile archive can at most fail to load here.
    def find_class(self, module, name):
        raise pickle.UnpicklingError("not a plain archive index ({}.{})".format(module, name))


def rpa_index(path):
    """{name: (offset, length, prefix)} of an RPA-3.0 archive (the game's or ours), read with a plain unpickler."""
    with open(path, "rb") as f:
        head = f.readline().split()
        if not head or head[0] != b"RPA-3.0":
            raise ValueError("not an RPA-3.0 archive: " + path)
        off, key = int(head[1], 16), int(head[2], 16)
        f.seek(off)
        raw = _PlainUnpickler(io.BytesIO(zlib.decompress(f.read()))).load()
    out = {}
    for name, ent in raw.items():
        e = ent[0]
        prefix = e[2] if len(e) > 2 else b""
        if isinstance(prefix, str):
            prefix = prefix.encode("latin-1")
        out[name if isinstance(name, str) else name.decode("utf-8")] = (e[0] ^ key, e[1] ^ key, prefix)
    return out


def rpa_read(path, entry):
    off, length, prefix = entry
    with open(path, "rb") as f:
        f.seek(off)
        return prefix + f.read(length - len(prefix))


def read_rpa(path):
    idx = rpa_index(path)
    return {n: rpa_read(path, e) for n, e in idx.items()}


# ---- the game's own files ------------------------------------------------------------------------
def game_file(game, name):
    """A file of the game by its game path (images/x/a.png): loose in game/, or inside one of game/*.rpa."""
    gdir = os.path.join(game, "game") if os.path.isdir(os.path.join(game, "game")) else game
    loose = os.path.join(gdir, *name.split("/"))
    if os.path.isfile(loose):
        return _read(loose)
    for fn in sorted(os.listdir(gdir)):
        if fn.lower().endswith(".rpa"):
            p = os.path.join(gdir, fn)
            try:
                idx = rpa_index(p)
            except Exception:
                continue
            if name in idx:
                return rpa_read(p, idx[name])
    raise SystemExit("key file not found in the game (loose or in its .rpa): " + name)


# ---- the lock (the same as scmk_30_lock.rpy) -----------------------------------------------------
def lock_key(game, key_files, salt=b"GMX1"):
    h = hashlib.sha256(salt)
    for p in key_files:
        h.update(hashlib.sha256(game_file(game, p)).digest())
    return h.digest()


def xor_stream(key, name, data):
    ks = hashlib.shake_256(key + name.encode("utf-8")).digest(len(data))
    return (int.from_bytes(data, "little") ^ int.from_bytes(ks, "little")).to_bytes(len(data), "little")


# ---- helpers -------------------------------------------------------------------------------------
def walk(mod_folder, sub):
    root = os.path.join(mod_folder, *sub.split("/"))
    if not os.path.isdir(root):
        raise SystemExit("folder not found: " + root)
    out = []
    for r, _, fs in os.walk(root):
        for fn in fs:
            full = os.path.join(r, fn)
            out.append((os.path.relpath(full, mod_folder).replace("\\", "/"), _read(full)))
    return sorted(out)


def named_fills(read, present):
    """Rigs stage 2: the fill pictures the rigs' cuts name (skin.json "cuts": {"bones": {bone: {"fill": path}}}, and
    1.4.5's {"fills": {picture: {bone: {"fill": path}}}}), as paths from the mod folder; read(rel) gives a file's
    bytes. A path leaving its rig folder is left out."""
    out = set()
    for rel in present:
        if not (rel == "skin.json" or rel.endswith("/skin.json")):
            continue
        rig = rel[:-len("skin.json")]
        try:
            cuts = json.loads(read(rel).decode("utf-8-sig"))["cuts"]
        except Exception:
            continue
        entries = []
        if isinstance(cuts, dict) and isinstance(cuts.get("bones"), dict):
            entries += list(cuts["bones"].values())
        if isinstance(cuts, dict) and isinstance(cuts.get("fills"), dict):
            for bones in cuts["fills"].values():
                entries += list(bones.values()) if isinstance(bones, dict) else []
        # (1.4.5 part 2) each piece's art: {"pieces": [{"art": {picture: {"file": path}}}]}
        for p in (cuts.get("pieces") if isinstance(cuts, dict) and isinstance(cuts.get("pieces"), list) else []):
            art = p.get("art") if isinstance(p, dict) else None
            for e in (art.values() if isinstance(art, dict) else []):
                if isinstance(e, dict):
                    entries.append({"fill": e.get("file")})
        for e in entries:
            fill = e.get("fill") if isinstance(e, dict) else None
            if isinstance(fill, str) and fill.lower().endswith(".psd"):
                continue                            # a PSD is a working file: never packed
            parts = fill.replace("\\", "/").split("/") if isinstance(fill, str) else []
            if parts and fill[:1] not in ("/", "\\") and ":" not in fill and all(p not in ("", ".", "..") for p in parts):
                out.add(rig + "/".join(parts))
    return out


def rig_fill(rel, present, named=()):
    """Rigs stage 2: "pack" for a fill picture a rig's cut names (made from the game's art, it goes only packed),
    "drop" for anything else in a rig's fill folder (Export the hole's _hole.png and _start.png, and fills no cut names
    any more: never shipped), None for anything else. (1.4.5 part 2) A piece's art likewise (art/<picture>/<file>), and
    a PSD anywhere: a working file, never shipped."""
    if rel.lower().endswith(".psd"):
        return "drop"
    if rel in named:
        return "pack"
    parts = rel.split("/")
    # fill/<file>, or (1.4.5) fill/<picture>/<file>, or (part 2) art/<picture>/<file>
    if len(parts) >= 2 and parts[-2] == "fill":
        rig = "/".join(parts[:-2])
    elif len(parts) >= 3 and parts[-3] in ("fill", "art"):
        rig = "/".join(parts[:-3])
    else:
        return None
    if not all((rig + "/" if rig else "") + n in present for n in ("skin.json", "skeleton.json")):
        return None
    return "drop"


def report(what, path):
    print("{}: {} ({:.1f} MB)".format(what, path, os.path.getsize(path) / 1048576.0))


# ---- commands ------------------------------------------------------------------------------------
def cmd_pack(a):
    dirs = [d.strip("/") + "/" for d in a.dir]
    zin = zipfile.ZipFile(a.src)
    names = [i.filename for i in zin.infolist() if not i.is_dir()]
    tops = {n.split("/", 1)[0] for n in names}
    if len(tops) != 1:
        raise SystemExit("the zip must hold one mod folder, found: " + ", ".join(sorted(tops)))
    prefix = tops.pop() + "/"
    keep, packed = [], []
    present = {n[len(prefix):] for n in names}
    named = named_fills(lambda rel: zin.read(prefix + rel), present)
    for n in names:
        rel = n[len(prefix):]
        fill = rig_fill(rel, present, named)
        if fill == "drop":
            continue
        (packed if fill == "pack" or rel.startswith(tuple(dirs)) else keep).append((rel, zin.read(n)))
    if not packed:
        raise SystemExit("none of the folders {} in {}".format(a.dir, a.src))
    tmp = tempfile.mkdtemp()
    try:
        rpa = os.path.join(tmp, a.rpa)
        build_rpa(rpa, sorted(packed))
        with zipfile.ZipFile(a.dst, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as zout:
            for rel, data in keep:
                zout.writestr(prefix + rel, data)
            zout.write(rpa, prefix + a.rpa, compress_type=zipfile.ZIP_STORED)
        print("packed {} files into {}, checked by reading them back".format(len(packed), a.rpa))
        report("wrote", a.dst)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def cmd_tree(a):
    files = []
    for d in a.dir:
        files += walk(a.mod, d)
    # rigs stage 2: every rig's fill pictures too (never their working files)
    every = [(os.path.relpath(os.path.join(r, f), a.mod).replace("\\", "/"), os.path.join(r, f))
             for r, _, fs in os.walk(a.mod) for f in fs]
    present = {rel for rel, _ in every}
    named = named_fills(lambda rel: _read(os.path.join(a.mod, *rel.split("/"))), present)
    have = {rel for rel, _ in files}
    files += [(rel, _read(full)) for rel, full in every if rig_fill(rel, present, named) == "pack" and rel not in have]
    build_rpa(a.out, sorted(files))
    print("packed {} files, checked by reading them back".format(len(files)))
    report("wrote", a.out)


def cmd_lock(a):
    salt = a.salt.encode("utf-8")
    key = lock_key(a.game, a.key_file, salt)
    out = [(a.check + ".gmx", xor_stream(key, a.check, a.check_text.encode("utf-8")))]
    plain = set(a.plain or [])
    n_locked = 0
    for d in a.dir:
        for name, data in walk(a.mod, d):
            if name in plain:
                out.append((name, data))
                continue
            locked = xor_stream(key, name, data)
            if xor_stream(key, name, locked) != data:
                raise SystemExit("lock check failed: " + name)
            out.append((name + ".gmx", locked))
            n_locked += 1
    for p in plain:
        if not any(n == p for n, _ in out):
            out.append((p, _read(os.path.join(a.mod, *p.split("/")))))
    build_rpa(a.out, sorted(out))
    print("locked {} files with the key from {} game file(s), checked by reading them back".format(n_locked, len(a.key_file)))
    report("wrote", a.out)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("pack", help="pack folders of a release zip into an .rpa")
    s.add_argument("src")
    s.add_argument("dst")
    s.add_argument("--rpa", required=True, help="archive name, for example mymod_img.rpa")
    s.add_argument("--dir", action="append", required=True, help="folder to pack (repeat)")
    s.set_defaults(fn=cmd_pack)

    s = sub.add_parser("tree", help="pack folders of a mod folder into an .rpa (for a test)")
    s.add_argument("mod")
    s.add_argument("out")
    s.add_argument("--dir", action="append", required=True)
    s.set_defaults(fn=cmd_tree)

    s = sub.add_parser("lock", help="lock folders of a mod to game content, into an .rpa")
    s.add_argument("mod")
    s.add_argument("out")
    s.add_argument("--dir", action="append", required=True)
    s.add_argument("--game", required=True, help="the game folder (with game/ inside) of a build that has the content")
    s.add_argument("--key-file", action="append", required=True, help="game path of a key file (repeat)")
    s.add_argument("--check", required=True, help="name of the check file, for example assets/MyMod/check")
    s.add_argument("--check-text", required=True)
    s.add_argument("--plain", action="append", help="file to keep unlocked, for example a version file (repeat)")
    s.add_argument("--salt", default="GMX1")
    s.set_defaults(fn=cmd_lock)

    a = p.parse_args(argv)
    a.fn(a)


if __name__ == "__main__":
    main()
