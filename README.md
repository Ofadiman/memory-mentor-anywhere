# Heroes of Might and Magic V: Tribes of the East: unlearn skills anywhere

A patch for **Heroes of Might and Magic V: Tribes of the East**, GOG edition, patch 3.1, Polish language. It lets a hero unlearn skills and abilities from the hero screen anywhere, as at a Memory Mentor, without visiting one.

## Install

1. Close the game.
2. Open **PowerShell** (Start menu → type `PowerShell`).
3. Paste this command and press Enter:

```powershell
Invoke-RestMethod -Uri https://raw.githubusercontent.com/Ofadiman/heroes-of-might-and-magic-5/main/install.ps1 | Invoke-Expression
```

It prints `Installed the unlearn-anywhere patch.` when it's done.

If it says Windows refused to write the file, close PowerShell, open it again with **Run as administrator** (right-click the PowerShell entry in the Start menu), and paste the command again.

The script finds the game through GOG Galaxy's registry entry. If your copy isn't found, pass its folder, the one that contains `bin\H5_Game.exe`:

```powershell
& ([scriptblock]::Create((Invoke-RestMethod -Uri https://raw.githubusercontent.com/Ofadiman/heroes-of-might-and-magic-5/main/install.ps1))) -GamePath "D:\Games\Heroes of Might and Magic V - Tribes of the East"
```

## Use

1. Open a hero's screen and go to the **Talenty i zdolności** (skills and abilities) page.
2. Either **double-click** a skill or ability, or **click** it once and press the unlearn button in the round menu at the bottom right. That button replaces the dismiss-hero button while something is selected. With a skill selected, the **F** key works too.
3. Confirm in the dialog. The price is the Memory Mentor's: 500 gold × the square root of the hero's level, rounded up.

The game's own rules decide what can be unlearned: for example, an ability can't be removed while another ability depends on it, and a skill may need its abilities removed first. Clicking something that can't be unlearned does nothing. Click an empty slot to clear the selection.

## Uninstall

```powershell
& ([scriptblock]::Create((Invoke-RestMethod -Uri https://raw.githubusercontent.com/Ofadiman/heroes-of-might-and-magic-5/main/install.ps1))) -Action Uninstall
```

`-Action Status` shows whether the patch is installed. You can also undo it by hand: copy `bin\H5_Game.exe.orig` over `bin\H5_Game.exe`, or use **Verify / Repair** in GOG Galaxy.

## What it changes

- It changes the game program, `bin\H5_Game.exe`, and nothing else. No data files, saves or settings are touched.
- Before the first change it saves the untouched program as `bin\H5_Game.exe.orig`, and it never overwrites that copy.
- It only works on the exact program it was made for. It checks the file's SHA-256 checksum before and after patching and stops, changing nothing, if the program is a different build: another language, Steam, a retail disc or another patch.
- A GOG Galaxy update or repair puts the original program back. Run the install command again afterwards.
- In multiplayer, every player needs the same program.

This is an unofficial fan patch, not made or supported by Ubisoft or GOG. Use it at your own risk.

## For developers

The patch is defined in [`exe-patches/unlearn_anywhere.py`](exe-patches/unlearn_anywhere.py), which can also apply it directly (`python3 exe-patches/unlearn_anywhere.py apply --exe <path to H5_Game.exe>`). The code it adds is in [`exe-patches/unlearn_anywhere.asm`](exe-patches/unlearn_anywhere.asm). `install.ps1` applies the same patch from [`exe-patches/unlearn_anywhere.json`](exe-patches/unlearn_anywhere.json), which `python3 exe-patches/unlearn_anywhere.py export` writes. How the patch works is described in [`docs/exe-patching.md`](docs/exe-patching.md); [`AGENTS.md`](AGENTS.md) is the index of the modding notes.
