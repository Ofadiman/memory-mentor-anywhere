# Scripting (Lua)

## Where scripts are stored

| Location | Purpose |
| --- | --- |
| `scripts/advmap-startup.lua` | Constants for the adventure map: players, resources, floors, filters. The file says `DO NOT EDIT`. |
| `scripts/advmap-common.lua`, `advmap-check.lua` | Shared helper code for the adventure map |
| `scripts/combat-startup.lua`, `combat-common.lua` | Combat scripting environment |
| `scripts/town-startup.lua` | Town screen scripting |
| `scripts/common.lua`, `events.lua` | Shared code, loaded with `doFile('/scripts/events.lua')` |
| `scripts/A2_Artifact_Sets/`, `scripts/A2_Zehir/` | Tribes of the East feature scripts |
| `Maps/<Type>/<Map>/MapScript.lua` | Per-map script. The map folder also holds `<Map>.xdb`, `map-tag.xdb`, terrain `.bin` files and preview `.dds` images. |

## Dialect

The scripts are written in an **old Lua dialect, probably based on Lua 4**. Evidence: `advmap-startup.lua` contains `true = not nil` and `false = nil`, which Lua 5 doesn't allow. Points to keep in mind:

- Two third-party sources agree: senyaak/homm5-editor describes the game's Lua as "4.0-shaped", and HSerg/HoMM5MapScriptsEditor bundles a Lua 4.0.1 DLL (see [references.md](references.md)).
- Don't assume Lua 5 features or the Lua 5 standard library.
- Copy the patterns used in existing game scripts.
- The built-in scripts end statements and blocks with `;`, as in `end;`.

## API

The engine adds global functions. Example from `Maps/Multiplayer/M5/MapScript.lua`:

```lua
function on_obj1_changed(player)
	if GetObjectiveState("obj1", player) == OBJECTIVE_FAILED then
		SetObjectiveState("obj2", OBJECTIVE_ACTIVE);
		Trigger(OBJECTIVE_STATE_CHANGE_TRIGGER, "obj1", nil);   -- remove the trigger
	end;
end;

Trigger(OBJECTIVE_STATE_CHANGE_TRIGGER, "obj1", "on_obj1_changed");  -- handler is passed by name, as a string
```

The official reference is in the PDFs in `$GAME/Editor Documentation/`:

- `HOMM5_Script_Functions.pdf`, `HOMM5_A2_Script_Functions.pdf`: function reference
- `HOMM5_IDs_for_Scripts.pdf`, `HOMM5_A2_IDs_for_Scripts.pdf`: ID constants
- `HOMM5_Editor_Theory.pdf`, `HOMM5_Editor_Practical_Guide.pdf`: how scripts connect to maps

senyaak/homm5-editor has a searchable Markdown version of the API: `docs/SCRIPT_API.md`, generated from the manuals, and `docs/EXE_LUA_REGISTRY.md`, the functions the program actually registers. See [references.md](references.md).

`pdftotext` isn't installed. If an agent needs to search these PDFs, install `poppler-utils` with the user's permission and add a short summary of what it finds to this doc.

## Testing

Map scripts are attached to a map in `H5_MapEditor.exe` and run in the game. Neither can be run from WSL, so the user tests in-game.
