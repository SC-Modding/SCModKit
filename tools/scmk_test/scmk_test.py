"""SC Mod Kit test runner: starts the real game with your mods in a throwaway copy, and reports.

    python -I scmk_test.py --game <clean game folder> --work <work folder> --mod <your mod folder>
                           [--mod <another>] [--kit <SCModKit folder>] [--steps "shot:menu||open:MyMod||shot:page"]
                           [--timeout 120] [--fresh] [--keep-saves] [--sound]

- The game is copied once to <work>/g (again with --fresh). Your game and its saves are never touched.
- Each run: the game's mods folder gets only the kit, your mods and the test driver, enabled in that order.
  Saves and persistent data start empty (own --savedir), unless --keep-saves.
  The game runs muted (its sound goes to a silent device, so sound code still runs), unless --sound.
- The driver waits for the main menu, writes report.txt (every mod's version, warnings, settings, keys,
  shared hooks, hooks switched off), runs the steps (see zz_scmk_test.rpy) and quits.
- Results in <work>/out: report.txt, screenshots, and the run prints traceback.txt / errors.txt if the
  game showed an error, and the end of each mod's log.

Exit code 0 = the game ran and quit by itself with no error. A real game window opens: don't close it.
Note: the game loads no mods for "lint", so lint does not check mods; this runner does.
"""
import argparse
import glob
import json
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DRIVER = "SCMKTestDriver"


def find_launcher(g):
    pys = [p for p in glob.glob(os.path.join(g, "*.py")) if os.path.isfile(p[:-3] + ".exe") or os.path.isfile(p[:-3] + ".sh")]
    if not pys:
        raise SystemExit("no game launcher (.py next to the .exe) in " + g)
    exe = glob.glob(os.path.join(g, "lib", "py3-*", "python.exe")) + glob.glob(os.path.join(g, "lib", "py3-*", "python"))
    if not exe:
        raise SystemExit("no python in " + os.path.join(g, "lib"))
    return exe[0], os.path.basename(pys[0])


def copy_mod(src, mods):
    name = os.path.basename(os.path.normpath(src))
    dst = os.path.join(mods, name)
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns("*.rpyc", ".git", "mod_logs", "__pycache__"))
    return name


def tail(path, n):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read().splitlines()[-n:]
    except OSError:
        return []


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--game", required=True)
    p.add_argument("--work", required=True)
    p.add_argument("--mod", action="append", default=[])
    p.add_argument("--kit", default=os.path.normpath(os.path.join(HERE, "..", "..", "SCModKit")))
    p.add_argument("--steps", default="shot:menu")
    p.add_argument("--timeout", type=int, default=120)
    p.add_argument("--fresh", action="store_true")
    p.add_argument("--keep-saves", action="store_true")
    p.add_argument("--no-kit", action="store_true", help="run without the kit (to test a mod's no-kit fallback)")
    p.add_argument("--sound", action="store_true", help="play the game's sound (muted by default)")
    a = p.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")   # reports can hold any language
    except Exception:
        pass

    work = os.path.abspath(a.work)
    g = os.path.join(work, "g")
    out = os.path.join(work, "out")
    sv = os.path.join(work, "sv")
    if a.fresh and os.path.isdir(g):
        shutil.rmtree(g)
    if not os.path.isdir(g):
        print("copying the game to", g)
        shutil.copytree(a.game, g, ignore=shutil.ignore_patterns("saves", "log.txt", "traceback.txt", "errors.txt", "mod_logs"))

    mods = os.path.join(g, "mods")
    shutil.rmtree(mods, ignore_errors=True)
    os.makedirs(mods)
    enabled = []
    if not a.no_kit:
        enabled.append(copy_mod(a.kit, mods))
    for m in a.mod:
        enabled.append(copy_mod(m, mods))
    os.makedirs(os.path.join(mods, DRIVER))
    shutil.copy(os.path.join(HERE, "zz_scmk_test.rpy"), os.path.join(mods, DRIVER))
    with open(os.path.join(mods, DRIVER, "mod.json"), "w") as f:
        json.dump({"name": "SC Mod Kit test driver", "version": "1", "author": "test"}, f)
    enabled.append(DRIVER)
    with open(os.path.join(mods, "enabled.json"), "w") as f:
        json.dump(enabled, f, indent=2)

    shutil.rmtree(out, ignore_errors=True)
    os.makedirs(out)
    for fn in ("traceback.txt", "errors.txt", "log.txt"):
        try:
            os.remove(os.path.join(g, fn))
        except OSError:
            pass
    shutil.rmtree(os.path.join(g, "mod_logs"), ignore_errors=True)
    if not a.keep_saves:
        shutil.rmtree(sv, ignore_errors=True)
        shutil.rmtree(os.path.join(g, "game", "saves"), ignore_errors=True)

    py, launcher = find_launcher(g)
    env = dict(os.environ, SCMKT_OUT=out, SCMKT_STEPS=a.steps)
    if not a.sound:
        env["SDL_AUDIODRIVER"] = "dummy"          # muted: the game's sound runs, into a silent device
    print("running", ", ".join(enabled), "steps:", a.steps)
    try:
        rc = subprocess.call([py, launcher, ".", "run", "--savedir", sv], cwd=g, env=env, timeout=a.timeout)
    except subprocess.TimeoutExpired:
        rc = "timeout"
    print("game exit:", rc)

    ok = rc == 0
    for fn in ("traceback.txt", "errors.txt"):
        lines = tail(os.path.join(g, fn), 30)
        if lines:
            ok = False
            print("==== " + fn)
            print("\n".join(lines))
    rep = tail(os.path.join(out, "report.txt"), 400)
    print("==== report.txt")
    print("\n".join(rep) if rep else "(none: the game did not reach the main menu)")
    if not rep or "DONE" not in rep:
        ok = False
    for log in sorted(glob.glob(os.path.join(g, "mod_logs", "*.txt"))):
        print("==== " + os.path.relpath(log, g))
        print("\n".join(tail(log, 12)))
    print("results in", out)
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
