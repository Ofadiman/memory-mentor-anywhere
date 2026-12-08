# Environment

## Installed game

| Property | Value |
| --- | --- |
| Product | Heroes of Might and Magic V: Tribes of the East (stand-alone; runs without the base game or Hammers of Fate) |
| Store | GOG, gameId `1207661193`, buildId `58812602200645111` |
| Patch | 3.1, from June 2008. This is the final official patch, so mods should target it. |
| Language | Polish only (`pl-PL`). Polish title: "Dzikie Hordy". |
| Other HoMM5 installs | Since 2026-12-08, the GOG base game with Hammers of Fate (GOG game ID `1207661143`) in `C:\Program Files (x86)\GOG Galaxy\Games\Heroes of Might and Magic V`: `bin/H5_Game.exe` is the base game (PDB path `mainGame_p7`), `bina1/H5_Game.exe` is Hammers of Fate (`HoF_p2`), with data in `data/` and `dataa1/`. Neither program contains the unlearn feature (no `hero_unlearn_skill`, `UnlearnNoMoney` or `BUILDING_MEMORY_MENTOR` strings); the Memory Mentor is a Tribes of the East addition. No community mods such as MMH5.5. |

## Paths

Windows drive C: is mounted at `/mnt/c` in WSL.

```
GAME=/mnt/c/Program Files (x86)/GOG Galaxy/Games/Heroes of Might and Magic V - Tribes of the East
```

| Path (relative to `GAME`) | Contents |
| --- | --- |
| `bin/H5_Game.exe` | Game program |
| `bin/H5_MapEditor.exe` | Official map editor: maps, scripts, triggers, and the in-editor object/property browser |
| `binDM/H5_Game.exe` | A separate older-engine build (ProductName "Heroes of Might and Magic V"). It sits next to `DuelPresets/` and `CustomContentDM/DM.map`. According to nvzoll/homm5-widescreen-patch it's the **Dark Messiah mod**, a separate standalone program build (see [references.md](references.md)). Not checked here. |
| `data/data.pak` | Base game data: 1.4 GB, about 84k files |
| `data/a2p1-data.pak` | Tribes of the East and patch data that overrides `data.pak` |
| `data/texts.pak`, `data/a2p1-texts.pak` | Localized text (Polish) |
| `data/sound.pak`, `data/soundsfx.pak` | Audio |
| `UserMODs/` | Mod folder. Empty at the time of writing. |
| `Maps/`, `UserCampaigns/` | Folders for user maps and campaigns |
| `Editor/` | Map editor configuration in XML |
| `Editor Documentation/` | Official PDFs: script functions, script IDs (base game and `A2_` for Tribes of the East), editor theory and practice, preset editor, random map generator, cheat codes, user campaign editor |
| `FanDocuments/` | Fan manual 3.0, a changelog, and `Skillwheel.exe` |
| `Readme 3.1.txt` | Patch notes, in Polish, UTF-16 |

The profile and save folder is `/mnt/c/Users/ofadi/Documents/My Games/Heroes of Might and Magic V - Dzikie Hordy/Profiles`. It holds `global_a2.cfg`, `HallOfFame.sav`, and a profile folder `Ofadiman/` containing `user_a2.cfg`, `input_a2.cfg` and `Saves/`.

### Screenshots

The game binds Print Screen to its own `screenshot` command (`bind screenshot 'SYSRQ'` in `input_a2.cfg`), so the Windows Snipping Tool doesn't open while the game has focus. The engine writes uncompressed 32-bit BGRA `.tga` files (about 33 MB at 3840×2160) to `<game>/screenshots/ScrnShot_DDMMYY_HHMMSSmmm.tga`, resolved from the working folder `bin/` as `..\screenshots`. It doesn't create that folder: until it exists, Print Screen saves nothing and shows no error. The folder was created on 2026-12-08, and a screenshot saved there was checked. The executable also contains a `screenshotHQ` command that writes to `..\screenshotsHQ`. Its key binding hasn't been checked.

Print Screen doesn't always work: in a later game session on 2026-12-08 it saved nothing, on the adventure map or in the hero screen, and no file appeared anywhere on C:. The cause wasn't found. **Win + Shift + S** (Windows Snipping Tool) works while the game runs. It copies a PNG to the clipboard, which the user can paste into Claude Code. Its temporary copy lands in `C:\Users\ofadi\AppData\Local\Packages\MicrosoftWindows.Client.Core_cw5n1h2txyewy\TempState\ScreenClip\`.

Your Windows user name is `ofadi`, while your WSL user name is `ofadiman`.

## Tools available in WSL

- Project tools, installed through mise and pinned in `mise.toml`:
  - `7zz` (7-Zip 26.06) for listing, extracting and building archives
  - `prettier` for formatting
  - `lefthook` for git hooks
  - Ghidra 12.2, from the `github:` backend, for reverse engineering `H5_Game.exe`. `bin_path = "support"` puts `analyzeHeadless`, the command-line mode with no window, on the PATH. Run `ghidraRun` from `$(mise where github:NationalSecurityAgency/ghidra)` for the window. Ghidra writes its settings and log to `~/.config/ghidra/`.
  - Java (Temurin 25), which Ghidra needs. Ghidra 12.2 requires Java 25 or newer (`application.java.min=25` in `Ghidra/application.properties`), so Java 21 isn't enough.
- `python3` (3.14), from the global mise config. Useful for XML work (`xml.etree`) and text encoding.
- Not installed: `zip`, `unzip`, `pdftotext`. Install them only if you ask for it.
- The game and the editor are Windows programs. An agent can't launch or watch them from WSL, so you test in-game by hand.

## Working with the Windows mount

- File access through `/mnt/c` is slow. Read archives in place, but extract files you'll work on into the repository or the scratchpad.
- Paths contain spaces, so always quote them.
- Files on `/mnt/c` show as `rwxrwxrwx`. Ignore those permissions.

## Base game (no expansions)

- Its profiles are in `/mnt/c/Users/ofadi/Documents/My Games/Heroes of Might and Magic V/Profiles/<name>/` (`input.cfg`, `user.cfg`), copied from the game's `profiles/default_profile/` when a profile is created. The profile `Ofadiman` was created on 2026-12-08.
- The first start, in full screen, showed only a black screen and stopped responding; the user had to sign out of Windows to get out (Windows logged it as hung, not crashed). That start used the patched program, so it isn't yet known whether the unpatched program does the same in full screen.
- `setvar gfx_resolution = 1600x900` in the profile's and the default `user.cfg` (the profile's original backed up as `user.cfg.orig`) gives a 1600×900 window, checked on 2026-12-08 by reading the window's client area.
- `setvar gfx_fullscreen = 0` in `profiles/default_profile/user.cfg` (original backed up as `user.cfg.orig`) makes it start in a window. Checked on 2026-12-08: both the original and the patched program start to the main menu in a window, and a window can't lock the desktop.
- To watch a hero's data while the user plays, read the game's memory from PowerShell: `OpenProcess` with `PROCESS_VM_READ | PROCESS_QUERY_INFORMATION`, walk committed private regions with `VirtualQueryEx`, read them with `ReadProcessMemory`, and look for the hero interface vtable `0x101aaf4`; the skill list is at `+0x78`/`+0x7c` of each hit (see [exe-patching.md](exe-patching.md)). The 32-bit game's memory can be read this way from 64-bit Windows PowerShell 5.1. Checked on 2026-12-08: it found 48 heroes in a loaded game.
- To check a start without the user, launch `bin\H5_Game.exe` from PowerShell with `bin` as the working folder, wait, take a screenshot with `System.Drawing` (`Graphics.CopyFromScreen`), read `Process.Responding`, then stop the process.
