# Mod packaging, installation and testing

## Principles

- A mod is a **ZIP archive** holding only the files it adds or overrides, at the same paths they have in the game's file system. Don't include a leading `/`. Example: `GameMechanics/Creature/Creatures/Haven/Griffin.xdb`.
- Prefer a mod archive to changing `data/*.pak`: to uninstall a mod, delete its archive. If you do change a game file, back it up first (rule 1 in `AGENTS.md`).
- Give the files in the archive a **timestamp newer than the game files**. Archive entries default to their file modification time, so recently edited files are already newer. Never write entries with a 1980 (ZIP epoch) date: the game reads them and then ignores them. See [game-data.md](game-data.md#override-resolution).

## Building

Build with 7-Zip, from **inside** the source folder, so the paths in the archive start at the game's top-level folders:

```bash
find "$SRC" -type f -exec touch {} +                # give every entry the current time
cd "$SRC" && 7zz a -tzip -mx=9 "$OUT/mymod.h5u" .   # -tzip is needed: the .h5u extension doesn't tell 7-Zip the format
```

- **Run `touch` first.** A file you extracted from the game and left unchanged keeps its 2007 or 2008 date. The game would then use the copy in `data.pak` or `a2p1-data.pak` instead of yours. 7-Zip stores each file's modification time, so touching the files makes your copies the newest.
- 7-Zip writes forward slashes, no leading `/`, and separate entries for folders. All of these are fine. Checked here with a test build.
- Delete the old archive before rebuilding. `7zz a` adds to an existing archive and doesn't remove files you've deleted from the source.

No repository build layout exists yet. When you create one, for example `src/` for files that mirror the game paths and a build script, record it here and in `AGENTS.md`.

## Installing

Put the archive in `$GAME/UserMODs/` with the extension **`.h5u`**, or `.zip`. According to senyaak/homm5-editor's `docs/ARCHIVES.md`, the program looks for these patterns:

```
Maps/*.h5m   DuelPresets/*.h5p   UserCampaigns/*.h5c   UserMODs/*.h5u   UserMODs/*.zip
```

So a `.pak` in `UserMODs/` is probably ignored. Two more points from the same source:

- An `.h5m` map is mounted for the **whole session**, not just its own mission. Any file it carries outside `Maps/...` overrides the game everywhere.
- A mod can include `name.txt` and `desc.txt` at its root for its name and description.

Checked on 2026-12-08 in the base game (no expansions): a ZIP archive `UserMODs/memory-mentor-anywhere-base.h5u`, written by `exe-patches/unlearn_anywhere_base.py apply` with entries dated at the time of writing, overrides `UI/HeroScreen2/HeroScreen.(WindowRelatedTexts).xdb` from `data.pak` and adds new `.txt` files; the user saw its texts in game. Not yet verified for Tribes of the East. A quick way to test there: in a separate `.h5u`, add a marker to the main menu's version text (`UI/MainMenu2/Version.txt`, UTF-16 LE with a BOM).

Copying into `/mnt/c/Program Files (x86)/...` from WSL may fail with a permissions error. If it does, the user has to copy the file from Windows, or grant write access to the folder.

## Testing

Agents can't run the game. For each change, give the user a short checklist of what to look for in the game, for example: "In a Haven town, hire Griffins; the creature info should show Attack 8."

Restart the game after you change a mod. Whether the game reads archives only at startup is assumed, not checked.

## Uninstalling

Delete the mod archive from `UserMODs/`. Saved games that depend on the mod may stop loading.
