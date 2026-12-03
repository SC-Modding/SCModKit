# Security

## What to report privately
- A way for a mod file, an `scmk.json` or a picture to run code it shouldn't, or to read or write files outside the
  game's folder.
- A way around the kit's lock for paid content (files locked to a game build that has that content).
- Anything in the kit, its tools, the Mod Maker or SC Mod Studio that could harm a player's PC or saves.

Report these with GitHub's **Report a vulnerability** button (the **Security** tab of this repo). Only the
maintainers see it. Please don't open a public issue for them, and give us time to fix it before you talk about it.

Ordinary bugs (a crash, a wrong text, a mod that doesn't load) are [issues](https://github.com/SC-Modding/SCModKit/issues).

## Which versions
Only the latest release on [Releases](https://github.com/SC-Modding/SCModKit/releases) gets fixes. The kit is a
work-in-progress test build, so a fix comes as the next version.

## What the kit does with files
The kit reads mods' `scmk.json` as plain data (never as code) and reads pictures. It writes its logs, bug reports
and the mods the in-game Mod Maker makes inside the game's folder, and saves and settings through the game's own
save system. SC Mod Studio writes only in
the folders you pick (and, for Try it in the game, your mod into the game's mods folder). Nothing is sent over the internet, except SC Mod Studio's **Translate** downloading its
translation models when you ask it to.
