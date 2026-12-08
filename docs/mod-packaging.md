# Mod packaging, installation and testing

## Principles

- A mod is a **ZIP archive** holding only the files it adds or overrides, at the same paths they have in the game's file system. Don't include a leading `/`. Example: `GameMechanics/Creature/Creatures/Haven/Griffin.xdb`.
- **Never change or replace** `data/*.pak`. To uninstall a mod, delete its archive.
- Give the files in the archive a **timestamp newer than the game files**. Archive entries default to their file modification time, so recently edited files are already newer. Never write entries with a 1980 (ZIP epoch) date: the game reads them and then ignores them. See [game-data.md](game-data.md#override-resolution).

## Building

`zip` isn't installed, so build with Python:

```python
# build_mod.py SRC_DIR OUT_FILE
import sys, zipfile, pathlib
src, out = pathlib.Path(sys.argv[1]), sys.argv[2]
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
    for p in sorted(src.rglob("*")):
        if p.is_file():
            z.write(p, p.relative_to(src).as_posix())   # forward slashes, no leading slash
```

No repository build layout exists yet. When you create one, for example `src/` for files that mirror the game paths and a build script, record it here and in `AGENTS.md`.

## Installing

Put the archive in `$GAME/UserMODs/` with the extension **`.h5u`**, or `.zip`. According to senyaak/homm5-editor's `docs/ARCHIVES.md`, the program looks for these patterns:

```
Maps/*.h5m   DuelPresets/*.h5p   UserCampaigns/*.h5c   UserMODs/*.h5u   UserMODs/*.zip
```

So a `.pak` in `UserMODs/` is probably ignored. Two more points from the same source:

- An `.h5m` map is mounted for the **whole session**, not just its own mission. Any file it carries outside `Maps/...` overrides the game everywhere.
- A mod can include `name.txt` and `desc.txt` at its root for its name and description.

**Not yet verified in this install.** After the first successful test, record which folder and extension worked, and remove this note. A quick way to test: in a separate `.h5u`, add a marker to the main menu's version text (`UI/MainMenu2/Version.txt`, UTF-16 LE with a BOM).

Copying into `/mnt/c/Program Files (x86)/...` from WSL may fail with a permissions error. If it does, the user has to copy the file from Windows, or grant write access to the folder.

## Testing

Agents can't run the game. For each change, give the user a short checklist of what to look for in the game, for example: "In a Haven town, hire Griffins; the creature info should show Attack 8."

Restart the game after you change a mod. Whether the game reads archives only at startup is assumed, not checked.

## Uninstalling

Delete the mod archive from `UserMODs/`. Saved games that depend on the mod may stop loading.
