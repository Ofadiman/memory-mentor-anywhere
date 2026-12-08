# memory-mentor-anywhere

As a player of Heroes of Might and Magic V: Tribes of the East (GOG edition, patch 3.1, Polish), I want to unlearn my hero's skills and abilities from the hero screen anywhere on the map, so that I don't have to travel to a Memory Mentor to change my build.

## Install

1. Close the game.
2. Open **PowerShell** (Start menu → type `PowerShell`).
3. Paste this command and press Enter:

```powershell
Invoke-RestMethod -Uri https://raw.githubusercontent.com/Ofadiman/memory-mentor-anywhere/main/install.ps1 | Invoke-Expression
```
