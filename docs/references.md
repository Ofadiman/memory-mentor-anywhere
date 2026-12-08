# External references

Public projects and documentation about modding Heroes V. Use them to learn how the engine works before you guess. When something from a reference is checked in this install, move the fact into the doc for its topic and say it was verified here.

Last surveyed: 2026-12-08.

None of these projects distributes game files. Don't add game content from them, or from the install, to this repository.

## Primary sources

### senyaak/homm5-editor

https://github.com/senyaak/homm5-editor

A map and campaign editor for Tribes of the East, written in TypeScript and Electron and still actively developed. Its `docs/` folder is **the most detailed public write-up of the engine's file formats and internals**, based on reverse engineering and checked in-game. Start with `docs/README.md`, which is an index.

Most useful documents:

| Document | Read it for |
| --- | --- |
| `docs/ARCHIVES.md` | How the game mounts archives: scanned folders and extensions, which copy wins, the ZIP-date trap, maps acting as global mods |
| `docs/TYPE_SPEC.md` | `types.xml`, the schema that every `.xdb` follows |
| `docs/NEW_CREATURES.md` | Adding a creature: the 180-creature limit built into the program, and which files a creature mod needs |
| `docs/ARTIFACTS.md`, `docs/ARTIFACT_EFFECTS.md` | Adding an artifact, and what data, scripts and the program each control |
| `docs/HERO_CLASSES.md`, `docs/engineInternals/SPELLS.md`, `docs/engineInternals/SPECIALIZATIONS.md` | Hero classes, skills, spells and specializations |
| `docs/SCRIPT_API.md`, `docs/EXE_LUA_REGISTRY.md`, `docs/engineInternals/LUA.md` | The Lua API, generated from the manuals and from the program itself |
| `docs/OBJECT_FIELDS.md`, `docs/OBJECT_DEFAULTS.md`, `docs/MAP_PROPERTIES.md`, `docs/NAMES_AND_SCRIPTING.md` | Map objects and `map.xdb` |
| `docs/LOCALIZATION.md` | Text: the game reads only one language |
| `docs/TERRAIN_FORMAT.md`, `GEOMETRY_FORMAT.md`, `GR2_FORMAT.md`, `ANIMATION_FORMAT.md`, `EFFECTS_FORMAT.md`, `OODLE1_FORMAT.md` | Binary formats for terrain, meshes, animations and effects |
| `docs/RECIPES.md` | Step-by-step notes on how to make things |
| `src/format/pak.ts`, `src/mods/*.ts` | Code showing how archives are written and how creatures, artifacts, heroes and towns are built |

Things to keep in mind: the editor's own build reads mods from `<game>/H5E/`, while the stock game uses `UserMODs/`. Some of its findings refer to the Steam executable, and it also patches the executable, which this project doesn't do.

Related: [senyaak/h5e-lobby](https://github.com/senyaak/h5e-lobby), a replacement for the game's discontinued Ubi.com online services.

### Might & Magic: Heroes 5.5 (MMH5.5)

The largest overhaul mod for Tribes of the East. Its releases are on [ModDB](https://www.moddb.com/mods/might-magic-heroes-55), and its source is in the GitHub organization [Might-Magic-Heroes-5-5](https://github.com/Might-Magic-Heroes-5-5).

| Repository | Read it for |
| --- | --- |
| [MMH55](https://github.com/Might-Magic-Heroes-5-5/MMH55) | Where the mod is developed. `Frameworks/` holds the New Creature Framework (NCF), the New Dwelling Framework and the New Hero Class Framework, with templates. `guides/MMH55_CombatScripts_examples.pak` has example combat scripts. `assembly/` shows how the mod is packaged. |
| [MMH55-Texts-PL](https://github.com/Might-Magic-Heroes-5-5/MMH55-Texts-PL) | **Polish** text for the mod. A real example of how Polish game text is written. |
| [MMH55-Texts-EN](https://github.com/Might-Magic-Heroes-5-5/MMH55-Texts-EN) | The main text repository, which describes the translation workflow |
| [Packager](https://github.com/Might-Magic-Heroes-5-5/Packager) | An Inno Setup installer for Heroes V mods |
| [campaigns](https://github.com/Might-Magic-Heroes-5-5/campaigns) | Lua changes that make the campaigns work with the mod |
| [minun_mod_resolver](https://github.com/Might-Magic-Heroes-5-5/minun_mod_resolver) | A JavaScript tool that resolves `.pak` contents, including which file wins |

The ModDB tutorials page is https://www.moddb.com/mods/might-magic-heroes-55/tutorials. It includes a guide to the NCF utility and a [translation guide](https://www.moddb.com/tutorials/mod-translation-guide).

## Tools

| Project | What it is |
| --- | --- |
| [pegnoly/homm5-runtime](https://github.com/pegnoly/homm5-runtime) | Rust tools for the map editor: Lua code generation, a file parser, a repacker, and code injection with Frida |
| [pegnoly/Homm5FilesParser](https://github.com/pegnoly/Homm5FilesParser) | A C# parser for game files |
| [HSerg/HoMM5MapScriptsEditor](https://github.com/HSerg/HoMM5MapScriptsEditor) | A Delphi Lua editor for map scripts (last updated 2015). It bundles **Lua 4.0.1**, which supports the claim that the game uses Lua 4. |
| [jozrcr/h5-together](https://github.com/jozrcr/h5-together) | A native add-on for 3.1 and MMH5.5 that speeds up AI turns and adds online play. A reference for injecting native code without changing game files. |
| [nvzoll/homm5-widescreen-patch](https://github.com/nvzoll/homm5-widescreen-patch) | A widescreen patch for Heroes V and Hammers of Fate. Its README says the **`binDM/` folder in Tribes of the East is the Dark Messiah mod**, a separate standalone program build. |
| [DmitryPerkov/Homm5IRMG](https://github.com/DmitryPerkov/Homm5IRMG) | A random map generator |

## Example mods

- [finnbard/HoMM5-ToE_LotR-mod](https://github.com/finnbard/HoMM5-ToE_LotR-mod): a Lord of the Rings map and mod built on MMH5.5. Paused.
- [MigotechPL/MMH55-PL-Patch-Workspace](https://github.com/MigotechPL/MMH55-PL-Patch-Workspace): a workspace for a Polish MMH5.5 patch.
- Mods distributed without public source: H5X (Heroes 5 Expanded), ClassicBalanceMod, Chaos Theory (needs NCF). You can find them on Nexus Mods, ModDB and GamePressure.

## Official documentation

The PDFs in `$GAME/Editor Documentation/` (see [environment.md](environment.md)). A community scripting guide for Hammers of Fate and Tribes of the East (version 2.01) has also been passed around, but there's no reliable official place to download it.

## Forums

- Heroes Community (heroescommunity.com): the main forum for modding Heroes V
- Celestial Heavens: a community site with maps and mods
- The MMH5.5 Discord, linked from the MMH55 README
