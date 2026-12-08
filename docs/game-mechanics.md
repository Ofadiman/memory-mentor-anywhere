# Game mechanics

Gameplay definitions are stored under `/GameMechanics/` in `data.pak`, and some of them are overridden by `a2p1-data.pak`. See [game-data.md](game-data.md#override-resolution).

## Folders

| Path | Files | Contents |
| --- | --- | --- |
| `GameMechanics/Creature/Creatures/<Faction>/` | 198 | Creature stats. Tribes of the East's alternative upgrades are in `<Faction>/3rd/`. |
| `GameMechanics/CreatureVisual/` | 206 | Creature names, descriptions, icons and 3D model links |
| `GameMechanics/Spell/` | 509 | Spells, for example `Combat_Spells/LightMagic/DivineVengeance.xdb` |
| `GameMechanics/TownBuildingSharedStats/` | 328 | Town buildings |
| `GameMechanics/TownSpecialization/` | 281 | Town specializations |
| `GameMechanics/RefTables/` | 77 | ID → file tables: `Creatures.xdb`, `Artifacts.xdb`, `CombatAbilities.xdb`, `HeroClass.xdb`, `RMGPresetTable.xdb`, … |
| `GameMechanics/RPGStats/` | 4 | Global rules: `DefaultStats.xdb`, `RPGRoot.xdb` |
| `GameMechanics/Shot/`, `CreatureDamage/`, `SpellVisual/` |  | Projectiles and visual effects for damage and spells |

Faction folder names are the internal names, not the names shown in the game. For example, Haven creatures belong to `TOWN_HEAVEN`, and some file names use `Heaven`.

## Example: a creature

`GameMechanics/Creature/Creatures/Haven/Griffin.xdb` (shortened):

```xml
<Creature ObjectRecordID="1">
	<AttackSkill>7</AttackSkill>
	<DefenceSkill>5</DefenceSkill>
	<Shots>0</Shots>
	<MinDamage>5</MinDamage>
	<MaxDamage>10</MaxDamage>
	<Speed>7</Speed>
	<Initiative>15</Initiative>
	<Flying>true</Flying>
	<Health>30</Health>
	<SpellPoints>0</SpellPoints>
	<Exp>38</Exp>
	<Power>524</Power>              <!-- AI strength value -->
	<CreatureTier>4</CreatureTier>
	<Upgrade>false</Upgrade>
	<PairCreature>CREATURE_ROYAL_GRIFFIN</PairCreature>
	<CreatureTown>TOWN_HEAVEN</CreatureTown>
	<MagicElement><First>ELEMENT_AIR</First><Second>ELEMENT_NONE</Second></MagicElement>
	<WeeklyGrowth>5</WeeklyGrowth>
	<Cost><Wood>0</Wood>…<Gold>250</Gold></Cost>
	<SubjectOfRandomGeneration>true</SubjectOfRandomGeneration>
	<MonsterShared href="/MapObjects/Haven/Griffin.(AdvMapMonsterShared).xdb#xpointer(/AdvMapMonsterShared)"/>
	<CombatSize>2</CombatSize>
	<Visual href="/GameMechanics/CreatureVisual/Creatures/Haven/Griffin.xdb#xpointer(/CreatureVisual)"/>
	<BaseCreature>CREATURE_UNKNOWN</BaseCreature>
	<Upgrades><Item>CREATURE_ROYAL_GRIFFIN</Item><Item>CREATURE_BATTLE_GRIFFIN</Item></Upgrades>
	<Abilities><Item>ABILITY_UNLIMITED_RETALIATION</Item><Item>ABILITY_IMMUNITY_TO_BLIND</Item></Abilities>
</Creature>
```

### Files a creature depends on

```
RefTables/Creatures.xdb  (CREATURE_GRIFFIN → Griffin.xdb)
        │
        ▼
Creature/Creatures/Haven/Griffin.xdb   stats, cost, abilities
        ├── Visual → CreatureVisual/Creatures/Haven/Griffin.xdb
        │               ├── CreatureNameFileRef / DescriptionFileRef / CreatureAbilitiesFileRef → /Text/Game/Creatures/Haven/*.txt
        │               ├── Icon / Icon32 / Icon64 / Icon128 → /Textures/Interface/CombatArena/Faces/...
        │               └── AnimCharacter → /Characters/Creatures/Haven/Griffin.(Character).xdb
        └── MonsterShared → /MapObjects/Haven/Griffin.(AdvMapMonsterShared).xdb
```

## How to make a balance change

1. Find the file the game uses: check `a2p1-data.pak` first, then `data.pak`.
2. Copy it into the mod source tree at **the same path**.
3. Change only the values you need. Keep the UTF-8 encoding, the tabs, and the order of elements.
4. If the change affects text, such as an ability description, update the matching `.txt` too. See [text-and-localization.md](text-and-localization.md).
5. Package and test. See [mod-packaging.md](mod-packaging.md).

## Not yet verified

- What every field means. Check `types.xml` for the declared fields and constraints (see [game-data.md](game-data.md#the-type-schema-typesxml)). For example, it's unclear whether `TimeToCommand` and `SpellPoints1`/`SpellPoints2` do anything. Fill this in as you learn.
- Whether the engine checks field order or rejects unknown elements.
- Hero, artifact and skill definitions haven't been explored yet. Start from `RefTables/HeroClass.xdb` and `RefTables/Artifacts.xdb`, and document them here. senyaak/homm5-editor's `ARTIFACTS.md`, `HERO_CLASSES.md` and `engineInternals/SPELLS.md` describe them in detail (see [references.md](references.md)).
- Adding _new_ creatures, artifacts, spells or classes runs into limits built into the program. Read [game-data.md](game-data.md#enum-ids) before you plan one.
