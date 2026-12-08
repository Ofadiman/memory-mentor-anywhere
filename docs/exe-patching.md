# Patching the game program

Some features live only in `bin/H5_Game.exe`, not in data files. This doc covers how to find code in it and how the patches in `exe-patches/` work.

## The program

- `H5_Game.exe` is an unencrypted 32-bit Windows program written in C++ and built with Visual Studio 2019 (linker 14.29). The GOG build was recompiled long after 2008, so addresses from guides for the original retail program don't apply.
- SHA-256 of the GOG Polish 3.1 build: `3eb6fce81071f48631360202d81d41c67b09d8b1807105b1f22c402e15d16268`.
- Function names aren't in the file, but C++ class names are (run-time type information, for example `.?AVCLevelUpBox@NUI@@`), and so are the message and text names the code compares against, such as `hero_unlearn_skill` or `UnlearnNoMoney`. Search for those strings to find code.
- `.text` starts at virtual address `0x401000`, file offset `0x400`. So file offset = address − `0x400c00`.
- Functions are separated by `int3` (`0xcc`) padding. Runs of 32 bytes or more are free space for small helper code (a "code cave"). One at `0x7f0141`–`0x7f0170` is used by the unlearn patch.

## Analysing with Ghidra

Ghidra is installed through mise (see [environment.md](environment.md)). Its command-line mode runs from WSL:

```bash
GHIDRA_HEADLESS_MAXMEM=12G mise exec -- analyzeHeadless "$PROJECT_DIR" h5 -import H5_Game.exe -analysisTimeoutPerFile 7200
```

- Copy `H5_Game.exe` out of the game folder first; Ghidra reads it faster from the Linux file system.
- The full analysis takes several minutes and needs more memory than the 2 GB default.
- After that, run scripts against the saved project with `-process H5_Game.exe -noanalysis -readOnly -scriptPath <dir> -postScript <Script>.java <args>`. Ghidra's Java scripts work without extra setup; Python scripts need PyGhidra.
- `objdump -d -M intel --start-address=… --stop-address=… H5_Game.exe` is enough to check a few instructions.

## Patch scripts

Each patch is one Python script in `exe-patches/` with `status`, `apply` and `revert`. A script:

1. checks the program's SHA-256 and refuses an unknown build,
2. copies the untouched program to `H5_Game.exe.orig` the first time, and never overwrites that copy,
3. patches a fresh copy of `.orig` each time, checking the original bytes at every address first.

`install.ps1` in the repository root applies a patch on Windows without Python, from a JSON description of it (`exe-patches/<name>.json`: file offsets with old and new bytes, appended bytes, and the SHA-256 of the original and the patched program). Run `python3 exe-patches/<name>.py export` after every change to a patch, with the original program available next to the game's `H5_Game.exe` as `.orig`, and commit the JSON with it: the installer downloads the JSON from the `main` branch on GitHub. Checked on 2026-12-08 with Windows PowerShell 5.1 on a copy of the program: install, status and uninstall give the same bytes as the Python script.

Because each script starts from `.orig`, applying one patch script undoes any other. Combine patches into one script, or change the scripts to stack, before using two at once.

## Hero screen: unlearning skills (`exe-patches/unlearn_anywhere.py`)

Found by reading the disassembly. Checked in game on 2026-12-08: selecting with a click, double-click and the button all open the unlearn dialog outside a Memory Mentor, and the button shows the Memory Mentor's unlearn icon while something is selected. Unlearning several skills in a row and the redraw of the skill pages after each one (fifth version) are **not yet verified**.

The hero screen object keeps a mode at `+0x7dc`. The function at `0x75c430` works it out each time the screen opens (code at `0x75c722`):

| Mode | When |
| --- | --- |
| 0 | Own hero on the adventure map, none of the cases below |
| 1 | Hero that isn't in the player's hero list (someone else's) |
| 2 | A second hero is present (`+0x1b4`), probably a hero meeting |
| 4 | `0x736240` returns true, probably a hero in a town |
| 6 | `+0x7e0` is set: the hero is visiting a Memory Mentor |
| 3, 5 | Set elsewhere. Both get the `MP_DUEL_COMMON` text, so probably multiplayer duel screens |

Mode 6 restricts the screen to the skills (page 3) and abilities (page 4) pages, greys out skills that can't be unlearned, and puts the unlearn button in jog dial slot 2, where the dismiss-hero button normally is. Other parts:

- `+0x7e4` is the selected skill or ability. A left click (`win_left_button_down`, handler `0x75dab0`) selects one; a double click (`win_left_button_dblclk`, handler `0x75daf0`) selects it and opens the unlearn dialog. Both handlers only act in mode 6.
- Jog dial slot 2 sends `dismiss_hero` in every mode; only its icon and tooltip change. The `dismiss_hero` message handler (`0x755310`) opens the unlearn dialog in mode 6 and the dismiss dialog otherwise. `hero_unlearn_skill` is a keyboard command (`bind hero_unlearn_skill 'F'` in `input_a2.cfg`); its handler (`0x755300`) jumps to the same code in mode 6.
- The unlearn dialog (`0x75d4c0`) and the confirm step (`0x75d6a0`, which sends `NWorld::CUnlearnHeroSkillCmd`) don't check the mode or the Memory Mentor. The price comes from the hero object (virtual function `+0x33c`), and the gold check uses the player's resources.
- The confirm step stores the skill in `+0x7e8` and the mastery it will drop to in `+0x7ec`, and clears the selection (`+0x7e4`) directly, without the selection-highlight call. While `+0x7e8` is set, the dialog, the confirm step and both click handlers refuse to act. The screen's update function (`0x75c980`, reached through `0x762c35` with `this` = screen + `0x844`) checks on each update whether the skill's mastery has dropped to `+0x7ec`. When it has, it redraws the skills and abilities pages (`0x763620`, `0x762d80`, `0x7634d0`) and clears `+0x7e8` and `+0x7ec`. That check only runs in mode 6, so outside a Memory Mentor the pages are never redrawn and the lock stays until the screen is reopened. Seen in game: a version that cleared `+0x7e8` straight after confirming allowed several unlearns, but the pages kept showing the old skills.
- Which skills and abilities can be unlearned is decided by the hero (`NWorld::CHero` virtual function `+0x334`, `0xc28d10`): the hero's level (`+0x64`) must be at least a stored minimum (`+0xd8`), a skill needs fewer abilities than its mastery, the faction skill can't go below its starting level, and an ability can't be removed while another ability depends on it. Clicking anything else selects nothing.
- The price is `500 × ceil(sqrt(level))` (`0xc29020`), so 500 gold at level 1. A Memory Mentor dialog showing 500 gold for a level 1 hero matches this.
- The jog dial is built by `0x7581b0`, called from the screen refresh at `0x75add0`. **Don't call it a second time on an open screen**: it creates a new jog dial object (`0x7fd190`) without removing the old one, so the buttons don't visibly change and each press is handled twice (two dialogs, each needing OK). This was seen in game with an earlier version of the patch.
- A jog dial slot is set through the jog dial object at screen `+0x73c`: virtual `+0x4(slot, desc)` sets the button and `+0x8(slot, enabled)` enables it. `desc` is 0x18 bytes: `+0x0` the button resource from `0x5c1d00` (looked up by a name such as `HeroScreen_UnlearnSkillOrPerk`, reference-counted at `+0x8`), `+0x4` a byte flag (0), `+0x8` the tooltip as a wide string (copied with `0x4dc9b0` from the text the screen's text table returns for a key such as `UnlearnSkillOrPerk_Tooltip`), `+0x14` 0.
- The console commands `get_unlearn_skills` and `unlearn_skill` (handler `0x797b70`) also unlearn without a Memory Mentor.

The patch:

1. makes the two click handlers act in modes 0, 4 and 6, through a helper at `0x7f0150`,
2. makes the `dismiss_hero` and `hero_unlearn_skill` handlers open the unlearn dialog whenever a skill is selected, in any mode. So `F` also unlearns the selected skill,
3. adds a section `.h5mod` (RVA `0xf05000`, address `0x1305000`, appended at the end of the file) with code assembled from `exe-patches/unlearn_anywhere.asm`. The four calls that update the selection highlight (`0x753910`) go through it. In modes 0 and 4 it then puts the unlearn button in jog dial slot 2 while something is selected, and the dismiss-hero button otherwise, with the dismiss button's usual enabled state,
4. removes the mode 6 check from the screen update (`0x75c980`, at `0x75cc87`), so the pages are redrawn and the lock released after every unlearn in any mode,
5. replaces the end of the confirm step (`0x75d78f`) with a jump to `.h5mod`, which sends the command as before and then runs the button swap with no selection, so the dismiss-hero button comes back,
6. updates the PE header for the new section (section count, SizeOfImage, section entry) and clears `DYNAMIC_BASE`, so the program always loads at `0x400000` and the absolute addresses of game strings in the new code stay valid.

The program has no digital signature and nothing after `.reloc`, so appending a section is safe. The `int3` caves were too small for the jog dial code (330 bytes).

Known limits of this version:

- Click an empty slot to clear the selection and get the dismiss-hero button back.
- Each button swap leaks one small tooltip string and one reference to the button resource.
- Unlearnable skills aren't greyed out outside a Memory Mentor.
- A selected skill stays selected after switching to another page.
- The price is the game's own price; it isn't changed.
