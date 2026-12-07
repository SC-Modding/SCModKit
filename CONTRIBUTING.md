# Helping with SC Mod Kit

Thanks for wanting to help. The kit is there so Saintly Corruption's mods get along, survive game updates and are easy to make ([why](docs/WHY.md)).

## Reporting a problem
[Open an issue](https://github.com/SC-Modding/SCModKit/issues/new/choose) and pick **Bug report**. Say:
- what you did and what happened;
- the game version, the kit version and the other mods that were on;
- the files in the `mod_logs` folder (in the game folder), and the kit's report from `bug_reports` if it made one.

A problem with the game itself (it happens with no mods) goes to the game's bug report channel, not here.

## Asking for a feature
Open an issue and pick **Feature request**. Say which mods would use it. A feature only one mod needs usually stays in that mod; the aims in [WHY.md](docs/WHY.md) decide what goes into the kit.

## Asking for help with a mod
Stuck making a mod, with or without code, or moving yours onto the kit? Open an issue and pick **Help making a mod**. Say which page of the docs or which tutorial you followed: a question often shows where the docs need more.

## Getting a mod into SCModStore's catalog
Open an issue and pick **Add a mod to the catalog**: a download link, the mod's mod.json, and what players must do when they update. SCModStore's maintainer sees it too. The mod doesn't have to use the kit.

## Sending code
- Branches: `develop` is where work and test builds go. `main` only moves at the bigger versions (0.6, 0.7, 1.0 and so on). **Point pull requests at `develop`.**
- Something more than one project uses (like a mod saying which other mods it needs) is talked through in an issue first, before anyone builds it: open an issue and pick **Shared format**.
- Run the self-tests before you send: `python -I tests/test_kit.py`. If you change a function's `## api:` note, run `python -I tools/scmk_docs.py` too, so the reference matches.
- Keep player texts plain, in the game's words, and in every language the kit has (its texts are in `SCModKit/scmk_05_texts.rpy`).
- Never put the game's art in the repo, and never name the game's paid content in code, comments or docs.
- Say in the pull request how you tested it: which tests, and what you did in the game.

By sending code you agree that it's under the kit's [MIT license](LICENSE).

## What the repo never takes
- **The game's art or files**, whole, cut, edited or packed: pictures, sounds, scripts, archives. Mods made with the
  kit change the game's pictures by reference (a picture of yours in its place, or an edit made while it loads).
- **Anything that unlocks or copies the game's paid content**, or names it. The kit's lock exists to keep paid
  content gated, never to open it.
- **Sexually explicit images**, in files, issues or pull requests: GitHub doesn't allow them. Describe what you see
  in words, or use a non-explicit screen.
- **Code you may not share**: another mod's code needs its author's license or permission.
- **Secrets**: keys, passwords, tokens, personal details.

Everyone here follows the [code of conduct](CODE_OF_CONDUCT.md). Security problems go privately, as
[SECURITY.md](SECURITY.md) says.
