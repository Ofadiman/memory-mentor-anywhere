# Game data

## Archives

Every `.pak` file in `data/` is a **plain ZIP archive**: it starts with the `PK\x03\x04` signature and uses deflate compression. Map files (`.h5m`) and mod archives use the same format. The game merges all loaded archives into one virtual file system, and file paths inside it start with `/`, for example `/GameMechanics/Creature/...`.

Use 7-Zip (`7zz`). Wildcards and paths refer to files inside the archive:

```bash
# list entries (date, size, path); -ba drops the header
7zz l -ba "$GAME/data/a2p1-data.pak" 'GameMechanics/RefTables/*'

# print one file to stdout
7zz e -so "$GAME/data/data.pak" 'GameMechanics/Creature/Creatures/Haven/Griffin.xdb'

# extract files with their folder structure into a working folder
7zz x -y -o"$WORK" "$GAME/data/data.pak" 'GameMechanics/Creature/Creatures/Haven/*'
```

Extracted files keep the **original archive date** (for example 2007-08-03), not the time you extracted them. See [mod-packaging.md](mod-packaging.md#building) for why that matters.

`texts.pak` includes separate entries for folders, and `a2p1-data.pak` doesn't, so the game accepts archives either way.

## Override resolution

When the same path exists in more than one archive, the **entry with the newest timestamp inside the archive wins**.

- What was checked: `a2p1-data.pak` and `data.pak` share 481 paths, and in all 481 the `a2p1` entry is newer. 31 of those shared files are gameplay files, including `RefTables/Artifacts.xdb`, `RefTables/CombatAbilities.xdb`, `RefTables/HeroClass.xdb`, `RPGStats/DefaultStats.xdb`, and some creatures and spells.
- The rule hasn't been confirmed in-game here. senyaak/homm5-editor confirmed it in-game and documents it in `docs/ARCHIVES.md` (see [references.md](references.md)), along with two more findings:
  - Archive entries dated at the ZIP epoch (1980) are **read and then ignored**. The archive mounts without error but has no effect.
  - Archives in `UserMODs/` are applied after everything in `data/`, including the `a2p1-*` archives.
- In practice: **give files in your mod archive a current timestamp**, and before you edit a file, check `a2p1-data.pak` for it first, then `data.pak`.

## The type schema: types.xml

`types.xml` sits at the root of `data.pak` (2.5 MB, dated 2007-10-02), and a newer copy sits in `a2p1-data.pak` (2.55 MB, dated 2008-07-20). Both were checked in this install. It declares every `.xdb` type: its fields, field types, base type and constraints. Use it to find the fields a document can have, instead of guessing from examples. senyaak/homm5-editor's `docs/TYPE_SPEC.md` explains the format. In particular, a `BaseType` refers to the base type's `__ServerPtr`, not its `TypeID`.

## Top-level layout of data.pak

| Folder | What it holds |
| --- | --- |
| `GameMechanics/` | Gameplay definitions: creatures, spells, buildings, reference tables, RPG stats. **This is where most mods make changes.** See [game-mechanics.md](game-mechanics.md). |
| `Text/` (in `texts.pak`) | Text shown in the game. See [text-and-localization.md](text-and-localization.md). |
| `scripts/` | Global Lua scripts. See [scripting.md](scripting.md). |
| `Maps/` | Built-in scenario and multiplayer maps, each with a `MapScript.lua` |
| `MapObjects/` | Objects placed on the adventure map, such as `(AdvMapMonsterShared)` and buildings |
| `UI/` | Screen and widget layouts |
| `Textures/` | `.dds` images, each with a matching `.xdb` descriptor |
| `Characters/`, `_(Model)/`, `bin/`, `_(Skeleton)/`, `_(AnimSet)/` | 3D models, animations and skeletons. The files in `bin/` are binary. |
| `Effects/`, `Arenas/`, `ArenaObjects/`, `Cameras/`, `Lights/` | Visual effects, combat arenas, cameras |
| `DialogScenes/`, `Campaigns/` | Campaign content |
| `RMG/` | Random map generator templates |

File types in `data.pak`: about 62k `.xdb`, 9.3k `.dds`, 294 `.bin`, and 47 `.lua`.

## The .xdb format

`.xdb` files are UTF-8 XML. Each file has one root element named after its type, usually with an `ObjectRecordID` attribute:

```xml
<Creature ObjectRecordID="1">
	<AttackSkill>7</AttackSkill>
	...
</Creature>
```

### References between files

Files point to each other with `href` attributes in this form:

```
/absolute/path/File.xdb#xpointer(/RootElement)
```

- `href="#n:inline(Type)"` together with an `id="item_<guid>"` attribute marks an object written inside the current file.
- An empty element such as `<DeadCharacter/>` means there's no reference.
- Text is linked by path alone, with no xpointer: `<CreatureNameFileRef href="/Text/Game/Creatures/Haven/Griffin.txt"/>`.
- File names often include the type in parentheses, for example `Griffin.(Character).xdb` or `ico.(Texture).dds`.

### Enum IDs

Gameplay values refer to other objects by symbolic ID, such as `CREATURE_ROYAL_GRIFFIN`, `TOWN_HEAVEN`, `ELEMENT_AIR` or `ABILITY_UNLIMITED_RETALIATION`. Reference tables in `GameMechanics/RefTables/` map those IDs to `.xdb` files. Lua scripts use the same IDs, and the official `HOMM5_IDs_for_Scripts.pdf` and `HOMM5_A2_IDs_for_Scripts.pdf` list them.

Adding new enum values, such as a new `CREATURE_*`, **can't be done with data alone**, according to senyaak/homm5-editor's `docs/NEW_CREATURES.md`. The number of creatures (180) is fixed inside `H5_Game.exe`, so a new creature needs a patched executable as well as `types.xml` and the reference table. MMH5.5's New Creature Framework is the community's version of this. This hasn't been checked here. Changing existing objects needs no patch. See [references.md](references.md).
