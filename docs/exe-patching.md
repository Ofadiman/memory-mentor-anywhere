# Patching the game program

Some features live only in `bin/H5_Game.exe`, not in data files. This doc covers how to find code in it and how the patches in `exe-patches/` work.

## The program

- `H5_Game.exe` is an unencrypted 32-bit Windows program written in C++ and built with Visual Studio 2019 (linker 14.29). The GOG build was recompiled long after 2008, so addresses from guides for the original retail program don't apply.
- SHA-256 of the GOG Polish 3.1 build: `3eb6fce81071f48631360202d81d41c67b09d8b1807105b1f22c402e15d16268`.
- The base game (no expansions, `bin/H5_Game.exe` of the separate GOG install) is a different program, covered in its own section below.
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

The installer handles both patches: `unlearn_anywhere.json` (Tribes of the East) and `unlearn_anywhere_base.json` (base game). Without `-GamePath` it looks up each game's GOG registry entry (`1207661193`, `1207661143`) or default folder and patches every one it finds; `-Game TotE` or `-Game Base` limits it. Which patch fits a folder comes from the SHA-256 of `H5_Game.exe` or its `.orig`. The base game's JSON has two more fields: `truncate_at`, where the original is cut before the edits and the appended section (the certificate table), and `mod`, the files of `UserMODs/memory-mentor-anywhere-base.h5u`, which the installer packs with .NET's `ZipArchive` (entries dated now) and uninstalling deletes. Checked on 2026-12-09 with Windows PowerShell 5.1 on copies of both programs: install gives the same SHA-256 as the Python scripts, the archive holds the same files, and uninstall restores the original and removes the archive; `-Action Status` without `-GamePath` found both installed games.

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

## Base game: unlearning skills (`exe-patches/unlearn_anywhere_base.py`)

The base game's program (GOG install `Heroes of Might and Magic V`, `bin/H5_Game.exe`, PDB path `mainGame_p7`) has no unlearn feature: no `CUnlearnHeroSkillCmd`, no `hero_unlearn_skill`, no unlearn texts. Its hero only has 193 virtual functions in the main table against 230 in Tribes of the East. So the patch has to add the unlearning itself, modelled on Tribes of the East's code. Found by reading the disassembly on 2026-12-08.

### The program

- SHA-256 `820786b0f85c62ca96a1a5b18d03d60185047ae8dab09ef6f0b299e3abcfba7c`, 14 574 776 bytes, Visual Studio 2019 (linker 14.29), `DYNAMIC_BASE` set, `.text` at `0x401000` / file offset `0x400` like Tribes of the East.
- Unlike Tribes of the East, it's **signed**: a certificate table (Authenticode, data directory entry at file offset `0x1e8`) fills the file from `0xde2a00`, after `.reloc`, to the end. The patch removes it and puts the new section there.

### Heroes and skills

- A hero object has its main C++ interface at `+0x1c` (vtable `0x101aaf4`); the object itself starts with vtable `0x101aae4`. Most code, including the hero screen (`+0x1b0`) and the skill commands, holds a pointer to the interface. Below, `I` is that pointer and `H` = `I − 0x1c` the object.
- Skills and abilities are one list of `{level, id}` pairs at `I+0x78` (begin) and `I+0x7c` (end), like Tribes of the East's list at `+0x90`. An ability has level 1. Learning appends a new id, or raises the level of one already there (to at most 3), so an ability always comes after its skill.
- Learning (`CGiveSkillCmd`, hero virtual function `+0x1b4` = `0xcf3c90`) changes the list, then runs the learn effects `0xced5e0` (`this` = `H`; a switch on the id), then `0xcee930` and `0xcb6ba0` (both `this` = `H`). Tribes of the East's unlearn (`0xc29090`) does the reverse with an undo function `0xc1e870`, and the two switches line up:

| Id | Base game, on learning | Tribes of the East, on unlearning |
| --- | --- | --- |
| `4`, `0x80` | `0xced280(0)` (recalculation) | `0xc1d1b0(0)` |
| `5` | `0xced150(0)` (recalculation) | `0xc1d080(0)` |
| `0x19` | `H+0x138` = `0xced0c0()` | the same at `+0x15c` |
| `0x4f`, `0x92` | primary stat 2 +2 | stat 2 −2 |
| `0x51`, `0x57`, `0x77`, `0x7f` | stat 3 +2 | stat 3 −2 |
| `0x65` | stat 2 +1 | stat 2 −1 |
| `0x73` | stat 1 +2 | stat 1 −2 |
| `0x83` | stat 0 +2 | stat 0 −2 |
| `0x37`, `0x38`, `0x3a`, … `0x8b`, `0x8f`, `0x90` | teach a spell (`0xcef020(spell)`) | `0xc1eb00(id)`, which takes it back |
| `3` | random primary stats, one per hero level | removes them, using a record at `+0x2b0` the base game doesn't keep |

Primary stats are changed with interface virtual function `+0x1a8(stat, amount)` (`0xcf3b80`; `+0x1ac` jumps to it), which clamps at 0: stat 0 is `I+0x34`, 1 `I+0x30`, 2 `I+0x3c` (also recalculates mana), 3 `I+0x38`. Some learn effects aren't undone by Tribes of the East either: `0x51` also adds 100 to `H+0x134`, `0x7f` adds 1000 to a value behind `H+0x120`, `0x8c` changes `H+0x64`, and `0x4f` refills mana.

- Tribes of the East's rules for what may be unlearned (`0xc28d10`) look the skill up with `0xb1ef90` (type at `+0x48`: 0 skill, 1–4 abilities) and protect the faction skill (`0xb42630`). Their base game counterparts haven't been looked for yet.

### Hero screen

- The hero screen is `NUI::CHeroScreen2`. Its messages are registered by name in `0x851fe0`, called with the message map in `esi`: for each message it builds the name as a `{begin, end, capacity}` buffer (allocated with `0x5e3e60`, freed with `0x5e40c0`, both cdecl) and calls `0x8558d0` (`this` = map; arguments: the name buffer, the handler, 0, 0; `ret 0x10`). A handler is `thiscall` with the screen in `ecx` and one argument (`ret 4`). `dismiss_hero` is `0x84db10`, which asks the dismiss question.
- Keys reach these messages through `bind <message> '<key>'` lines in the `bindsection hero_screen` block of `profiles/default_profile/input.cfg`. The game copies that file into a profile when the profile is created, so existing profiles need the line too.
- `0x850d90` (`this` = screen) redraws the skill and ability pages from the hero at `+0x1b0`, like Tribes of the East's `0x758fb0`.

### The patch (step 2: double click)

Step 1 (commit `4a9f28e`) lowered the last entry above level 0 when F was pressed. It worked in game on 2026-12-08: a memory log of the hero (read with `ReadProcessMemory` every 3 seconds; see [environment.md](environment.md#base-game-no-expansions)) showed the list `{level:id}` going from `1:10 3:5 1:1f 0:40 0:41 0:42 1:20 0:21 1:9 1:2b 0:74` to `1:10 0:5 0:1f … 0:9 0:2b …`. The recalculation after the first press appended `0:2c 0:2d`, so the game itself adds level-0 entries, and because entries at level 0 are reused when learned, "the last entry" wasn't always the most recently learned one. Step 2 replaces the key with a double click and the game's rules.

The code is C (`exe-patches/unlearn_anywhere_base.c`), compiled by `unlearn_anywhere_base.py build` with `gcc -m32 -ffreestanding` and linked with `ld` to run at `0x1383000`; the result, `unlearn_anywhere_base.bin`, is committed so `apply` needs no compiler. `build` also writes `unlearn_anywhere_base_skills.h` from `GameMechanics/RefTables/Skills.xdb` in `data/p3c-data.pak` (the newest copy): each skill's type, its basic skill and the ability prerequisites per hero class. Ids are positions in that table (`0x13` Pathfinding … `0x96` Absolute Chains, 151 entries). `apply`:

1. adds a section `.h5mod` (RVA `0xf83000`, address `0x1383000`) in place of the certificate table, and updates the PE header (section count, SizeOfImage, section entry, no certificate table, `DYNAMIC_BASE` cleared),
2. jumps from the end of the message registration (`0x8529d2`) to code that also registers `win_left_button_dblclk` with `0x855940` (the bool observer),
3. on a double click, when the screen shows one hero and its skills page (page `3`) or abilities page (page `4`) — the page shown is `[screen + 0x1bc]`, or `+0x33c` when the byte at `+0x4b8` is set (see `0x84da20`) — finds the clicked entry: on the skills page, the frame widget (first of three) of slot _i_ is the _i_-th skill of `+0x168`; on the abilities page, row _r_ is the _r_-th skill of `+0x168` after the first that isn't of record type 3 (`0x859b40`), with the skill icon at row `+4` and the learned abilities' widgets at `+8`/`+0xc` in `+0x16c` order. The hit test is the widget's vfunc `+0x5c(point)`, as in TotE's `0x75d830`,
4. checks the rules ported from TotE's `0xc28d10`: a skill only while it has fewer learned abilities than its level, never a class skill (Training, Gating, Necromancy, Avenger, Artificier, Invocation); an ability only while no learned ability lists it as a prerequisite for the hero's class (the class comes from the class skill the hero has), never a class or unique ability,
5. lowers the entry by one level (an entry at level 0 stays in the list; the hero screen skips it, and learning the id again sets it back to 1), undoes the primary stat bonus of the abilities in the table above, runs the recalculations for ids `4`, `0x80`, `5` and `0x19`, then `0xcee930` and `0xcb6ba0`, and redraws the pages with `0x850d90`,
6. removes the step 1 `bind hero_unlearn_skill 'F'` line from `profiles/default_profile/input.cfg` and the base game profiles' `input.cfg`.

Checked in game on 2026-12-08: the user reported that double-clicking skills and abilities unlearns them, so `win_left_button_dblclk` reaches the screen's observer and the hit tests work. Not yet verified: each rule case on its own, saving and loading after an unlearn, learning a removed skill again, and the stat undo.

### Confirmation dialog (step 2b)

The double click now opens the hero screen's own message box instead of unlearning at once; "yes" unlearns. Found by reading the disassembly on 2026-12-08:

- `0x7c9870` opens the message box: `ecx` = callback object (the screen's `+0x184`), `edx` = an id, then five stack arguments (`ret 0x14`): button style `1`, `1`, header text, body text, `1`. "Yes" (`0x7c9e70`) calls the callback's first virtual function with the id, "no" (`0x7c9e30`) its second, which for the screen is an empty `ret 4` (`0x434a10`).
- The screen's first callback function is `0x8e8aa0` (vtable `0xfb4898`): `0xb92c1301` dismisses the hero, `0xb92c1300` is another dialog. The patch replaces its first 5 bytes (`push ecx; mov eax,[esp+8]`) with a jump to `dialog_hook`, which sends the id `0x4d4d4101` to `on_confirm` and runs the replaced instructions for any other id.
- Texts come from the screen's related-texts table at `+0xa0`: `table = [screen+0xa0] + 4`, adjusted by the virtual base offset `[[table]+8]`, then vfunc `+0x100(&name)`, where `name` is `{begin, end, capacity}`. The result goes straight to the message box; the caller doesn't release it. The table is `UI/HeroScreen2/HeroScreen.(WindowRelatedTexts).xdb` for `UI/HeroScreen.(WindowScreen).xdb` and `UI/HeroScreen3/...` for `HeroScreen3`; which screen the base game loads wasn't checked, so the mod changes both.
- The existing texts don't fit (`AreYouSure` is about leaving the default-options section), so `apply` writes `UserMODs/memory-mentor-anywhere-base.h5u` from `exe-patches/unlearn_anywhere_base_mod/`: both tables with `UnlearnHeader` and `UnlearnWarning` added, and their texts in UTF-16 LE with a BOM, worded like Tribes of the East's ("Zapomnij talent"). The base program contains the pattern `UserMODs/*.h5u`. `revert` deletes the archive.
- The clicked entry is kept in the section's data until the answer; `on_confirm` checks that the same hero is still shown and the rules still allow it.

Checked in game on 2026-12-08: the user saw the dialog with the mod's texts and "yes" unlearned, so the base game loads the archive from `UserMODs/`. Not yet verified: what the text lookup returns for a missing name (without the archive).

### Price (step 3a)

Found by reading the disassembly on 2026-12-08:

- Tribes of the East's price (hero vfunc `+0x33c`, `0xc29020`) is `500 * max(1, ceil(sqrt(level)))`, with the level from `[I+0x64]`, which its vfunc `+0x20` returns. In the base game vfunc `+0x20` returns `[I+0x4c]` and is what the script function `GetHeroLevel` (`0x6d5660`, found through the script function table entry for the name) calls.
- Tribes of the East's unlearn command (`0xb33300`) gets the owner with hero vfunc `+0`, its resources with the player's vfunc `+0xd8` (7 amounts, gold at `+0x18`), checks them with `0xa462c0` and pays with vfunc `+0xe0(&cost)`. The base game has the same functions: hero vfunc `+0` returns `[I+0x104]`; on the player's `IPlayer` vtable (offset `0x1c` of `CPlayer`, `0x1019cfc`) `+0xd8` is `lea eax,[ecx+0x3c]` (`0xa4a7a0`) and `+0xe0` is `0xcdb230`, the same code as Tribes of the East's `0xc05720`.
- The message box's texts are plain wide-string pointers (`{begin, end, capacity}`, 2-byte characters): `0x8c7970` passes them to `0xe38e00`, which compares and copies `[text]`..`[text+4]`. The related-texts lookup returns such a pointer into the table, so the patch can pass its own string.
- `0xc4da30` builds a skill's name: `ecx` = new wide string, `edx` = id, stack: level (ret 4), as the skills page does at `0x85a793`.

The double click now computes the price, fills `<value=skill_name>` and `<value=price>` in the mod's `UnlearnWarning` (Tribes of the East's wording, "Pragniesz zatem zapomnieć …") and opens the dialog; without enough gold it shows `UnlearnNoMoney` with only an OK button (callback `0`). "Yes" checks the rules and the gold again, pays with `+0xe0` and unlearns. The code and its 2 KB text buffer no longer fit in 4 KB, so the section is now `0x2000` bytes.

Checked in game on 2026-12-09: the user reported that the price dialog, the payment and the not-enough-gold box work. Not yet verified: whether `<br>` breaks the line in this box.

### Relearning (fix)

Reported in game on 2026-12-09: an unlearned skill is lost for good. In Tribes of the East every unlearned skill becomes a free pick: after unlearning, the game shows one skill-choice window per unlearned skill (counter at hero `+0x2a4`, offers at `+0xec`, picking in `0xc29600`, the window created at `0x7a67f0` from the adventure map's update loop around `0x6b4634`). The base game patch doesn't port that yet. Every version so far also left the entry in the list at level 0, which this fix removes, as a first step. Tribes of the East's unlearn (`0xc29090`, read on 2026-12-09) does more after lowering the level:

- a skill (record type 0) that reaches 0 is erased from the list (`0xc2fc80`),
- entries at level 0 are offers: abilities the hero may get at a level up, which the game adds once their skill or prerequisites are learned (seen in the memory log: `0:40 0:41 0:42` next to `1:10`, and `0:2c 0:2d` appended after learning). When a skill is unlearned it erases the level-0 offers whose basic skill (record `+0x5c`) is that skill; when an ability is unlearned it erases the level-0 offers of special and unique abilities that list it as a prerequisite for the hero's class (vfunc `+0x258`),
- then it rebuilds a pending level-up (vfunc `+0x2b4(2)`) and recalculates the hero.

The patch now erases those entries the same way: skills at level 0, level-0 offers whose basic skill isn't learned, and, after an ability, level-0 offers that need it. It does the first two each time a double click lands on the skills or abilities page, which repairs heroes changed by earlier versions. It doesn't rebuild a pending level-up. Not yet verified in game.

Known limits: spells taught by abilities stay, the stats from skill `3` stay, the hero gets nothing back for the removed skill, there's no button for it (only the double click), the meeting screen (two heroes) is ignored, and it works on any hero the screen shows, including other players' heroes. Unlearning bypasses the command queue, so it's meant for single-player only.
