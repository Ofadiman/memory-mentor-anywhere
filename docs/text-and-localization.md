# Text and localization

## Where text is stored

- `data/texts.pak` holds about 18k files. `data/a2p1-texts.pak` holds the Tribes of the East additions and overrides.
- Main folders:
  - `Text/Game/` (6.7k files): names and descriptions of creatures, spells, artifacts, heroes and so on, for example `Text/Game/Creatures/Haven/Griffin.txt` → `Gryf`
  - `Maps/` (map text)
  - `DialogScenes/` (campaign dialogue)
  - `UI/Consts/`
  - `Text/WeekTexts/`
- `.xdb` files point to text files by path alone, for example `<CreatureNameFileRef href="/Text/Game/Creatures/Haven/Griffin.txt"/>`.

## Encoding

**In-game `.txt` files are UTF-16 LE with a BOM** (`FF FE`). One file holds one string.

```python
# read
text = raw_bytes.decode("utf-16")          # handles the BOM
# write
data = "Gryf".encode("utf-16")             # Python adds an FF FE BOM on little-endian systems
# a plain UTF-8 file will show garbage or nothing in the game
```

`Readme 3.1.txt` in the install folder is also UTF-16.

## Language

The install is **Polish only**. Text you add or change has to be in Polish, with correct diacritics (ą ć ę ł ń ó ś ź ż), which UTF-16 stores without any problem.

For real-world examples of Polish game text, see the MMH5.5 Polish translation, [MMH55-Texts-PL](https://github.com/Might-Magic-Heroes-5-5/MMH55-Texts-PL) (see [references.md](references.md)). Use it as a style reference.

Text in the game can contain formatting tags. Look at existing files before you write new text, and copy their style. The tag syntax isn't documented here yet.

## Adding text for new content

When you add new content, put its text under a mod-specific path, for example `Text/Game/<ModName>/...`, and point to it from your `.xdb`. That way no original file is overwritten. If you need to change existing text, override the file at its original path.
