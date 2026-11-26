"""SC Mod Kit game index: what YOUR copy of the game has, in one page you can search.

    python -I tools/scmk_game_index.py --game "C:\\Games\\SaintlyCorruption" --out C:\\mods\\game_index

It starts the game once in a throwaway copy (with tools/scmk_test, your game and saves are never touched),
reads from the running game and writes:
- game_index.md    labels, screens, the game's classes with their methods, the objects made from them
                   (statuses, skills, perks, enemies ... with their keys), and the numbers a data mod can change;
- game_index.json  the same, for tools.

Use it to find the name to hook, the status key to check, or the number to change in scmk.json.
It describes your own copy of the game: keep it for yourself, don't publish it.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))


def write_md(idx, path):
    L = ["# Game index (game {})".format(idx.get("game", "?")), "",
         "Made by `tools/scmk_game_index.py` from your copy of the game. Keep it for yourself.", ""]
    L += ["## Numbers a data mod can change ({})".format(len(idx["numbers"])), "",
          "Put them under `\"numbers\"` in `scmk.json`. Some are read only when the game starts; see docs/nocode/NUMBERS_AND_RULES.md.", ""]
    for k in sorted(idx["numbers"]):
        L.append("- `{}` = `{!r}`".format(k, idx["numbers"][k]))
    L += ["", "## Classes ({})".format(len(idx["classes"])), ""]
    for name in sorted(idx["classes"]):
        c = idx["classes"][name]
        bases = " ({})".format(", ".join(c["bases"])) if c["bases"] else ""
        L.append("- **{}**{}: {}".format(name, bases, ", ".join("`{}`".format(m) for m in c["methods"]) or "-"))
    L += ["", "## Objects, by class", ""]
    for cls in sorted(idx["objects"]):
        objs = idx["objects"][cls]
        L.append("### {} ({})".format(cls, len(objs)))
        L.append("")
        for name, key in objs:
            L.append("- `{}`{}".format(name, "  key `{}`".format(key) if key else ""))
        L.append("")
    L += ["## Screens ({})".format(len(idx["screens"])), "", ", ".join("`{}`".format(s) for s in idx["screens"]), ""]
    L += ["## Labels ({})".format(len(idx["labels"])), "", ", ".join("`{}`".format(s) for s in idx["labels"]), ""]
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(L))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--game", required=True, help="your game folder (the one with the .exe)")
    ap.add_argument("--out", required=True, help="folder for game_index.md and game_index.json")
    ap.add_argument("--work", default=None, help="folder for the throwaway copy (default: a temp folder)")
    a = ap.parse_args()
    work = a.work or os.path.join(tempfile.gettempdir(), "scmk_game_index")
    r = subprocess.run([sys.executable, "-I", os.path.join(HERE, "scmk_test", "scmk_test.py"), "--game", a.game,
                        "--work", work, "--steps", "index", "--timeout", "180"])
    src = os.path.join(work, "out", "game_index.json")
    if r.returncode != 0 or not os.path.isfile(src):
        print("the game run failed: no index made (see the output above)")
        return 1
    os.makedirs(a.out, exist_ok=True)
    shutil.copyfile(src, os.path.join(a.out, "game_index.json"))
    with open(src, encoding="utf-8") as f:
        idx = json.load(f)
    write_md(idx, os.path.join(a.out, "game_index.md"))
    print("wrote {} and game_index.json".format(os.path.join(a.out, "game_index.md")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
