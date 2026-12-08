# AGENTS.md

This project is a mod for **Heroes of Might and Magic V: Tribes of the East**, patch 3.1, in the GOG Polish edition. You work from WSL2 on Linux, and the game is installed on Windows.

This file tells you which document to read. Read only the documents that match your task.

## Documentation map

- [docs/environment.md](docs/environment.md): read this to find the game install, profile folder, or available tools, or to understand the WSL/Windows setup.
- [docs/game-data.md](docs/game-data.md): read this to understand how game data is stored: `.pak` archives, folder layout, `.xdb` XML, `href`/`xpointer` links, reference tables, and which archive wins.
- [docs/game-mechanics.md](docs/game-mechanics.md): read this to change creatures, spells, artifacts, heroes, buildings, or other gameplay values.
- [docs/text-and-localization.md](docs/text-and-localization.md): read this to add or change in-game text such as names and descriptions, or to work with Polish text.
- [docs/scripting.md](docs/scripting.md): read this to write or read Lua for maps, combat, or global scripts.
- [docs/mod-packaging.md](docs/mod-packaging.md): read this to build the mod archive, install it into the game, test it, or remove it.
- [docs/exe-patching.md](docs/exe-patching.md): read this to change or analyse `bin/H5_Game.exe`, or to use the patch scripts in `exe-patches/`.
- [docs/references.md](docs/references.md): read this to find out how a mechanism works before you guess or reverse-engineer it. It lists outside projects, docs, tools and forums for Heroes V modding.

## Rules that always apply

1. **Back up a game file before you change it.** You may change any file in the GOG install, including `data/*.pak` and `bin/H5_Game.exe`. Before the first change to a file, copy it to `<file>.orig` next to it, unless that copy already exists. Never overwrite an existing `.orig`. To undo the change, copy the `.orig` back. As a last resort, the user can repair or reinstall the game in GOG Galaxy. Data changes that can live in a mod archive should go there, because it's easier to share and remove. See [docs/mod-packaging.md](docs/mod-packaging.md).
2. **Start from the file the game actually uses.** When the same path exists in more than one archive, the copy with the newest timestamp wins. Tribes of the East's `a2p1-data.pak` overrides 481 files in `data.pak`. See [docs/game-data.md](docs/game-data.md#override-resolution).
3. **Keep encodings intact.** `.xdb` files are UTF-8 XML. In-game `.txt` files are UTF-16 LE with a BOM. Saving them in the wrong encoding fails without any error. See [docs/text-and-localization.md](docs/text-and-localization.md).
4. **Player-facing text is Polish.** The installed language is Polish only (`pl-PL`), so any text you add has to be in Polish.
5. **Use 7-Zip (`7zz`) for archives.** It's installed for this project through mise. Run it as `mise exec -- 7zz …` unless your shell already has mise activated in the project. Commands are in [docs/game-data.md](docs/game-data.md#archives) and [docs/mod-packaging.md](docs/mod-packaging.md#building).
6. **Mark what you haven't checked.** These docs separate what was checked in this install from what comes from community knowledge. When you check something new, update the matching doc and remove its "not yet verified" note.

## Keeping these docs current

- Each topic gets one file in `docs/`, and each file gets one bullet in the documentation map above.
- When you learn something about the engine that isn't obvious, add it to the doc for that topic.
- Record repository layout and build commands here and in `docs/mod-packaging.md` when they're created. At the time of writing the repository contains these documentation files and `exe-patches/`, one Python script per patch to `H5_Game.exe`, with the assembly or C source of any added code, a folder of data files for a mod archive where the patch needs one, and a JSON export used by `install.ps1`; `tools/ghidra/` holds scripts for headless Ghidra; `README.md` holds the player-facing install instructions (see [docs/exe-patching.md](docs/exe-patching.md)).
