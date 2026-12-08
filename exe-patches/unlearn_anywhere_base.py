#!/usr/bin/env python3
"""Base game (no expansions): double-click a skill or ability on the hero screen to unlearn it.

Port of "unlearn anywhere" to Heroes of Might and Magic V without expansions, which has no
unlearn feature of its own. On the hero screen's skills page (a skill) or abilities page (a skill
or an ability), a double click lowers it by one level when the game's rules allow it: a skill
can't drop below the number of its learned abilities, an ability can't go while a learned ability
needs it, and the class skill and class abilities stay. A dialog asks for confirmation first; its
texts come from a small mod archive that `apply` writes to UserMODs/. There is no price yet.

Usage:
    python3 exe-patches/unlearn_anywhere_base.py status
    python3 exe-patches/unlearn_anywhere_base.py apply
    python3 exe-patches/unlearn_anywhere_base.py revert
    python3 exe-patches/unlearn_anywhere_base.py build   # rebuild unlearn_anywhere_base.bin
    python3 exe-patches/unlearn_anywhere_base.py export  # write unlearn_anywhere_base.json for install.ps1

The first `apply` copies the untouched program to H5_Game.exe.orig. Every `apply` patches a fresh
copy of that backup. The game must be closed: Windows doesn't allow writing a running program.

The code in the new section is unlearn_anywhere_base.bin, built from unlearn_anywhere_base.c by
`build` with gcc -m32 and ld (GNU binutils). `build` also regenerates
unlearn_anywhere_base_skills.h from the game's skill table (GameMechanics/RefTables/Skills.xdb in
data/p3c-data.pak) with 7-Zip.

An earlier version bound F to a `hero_unlearn_skill` message in input.cfg; `apply` and `revert`
remove that line from the default and the profiles' input.cfg.
"""

import argparse
import hashlib
import json
import shutil
import subprocess
import tempfile
import time
import xml.etree.ElementTree as ET
import zipfile
import struct
import sys
from pathlib import Path

GAME_DIR = Path("/mnt/c/Program Files (x86)/GOG Galaxy/Games/Heroes of Might and Magic V")
DEFAULT_EXE = GAME_DIR / "bin" / "H5_Game.exe"

# GOG base game (PDB path D:\work\heroes5\mainGame_p7\Release, linker 14.29).
ORIGINAL_SHA256 = "820786b0f85c62ca96a1a5b18d03d60185047ae8dab09ef6f0b299e3abcfba7c"
ORIGINAL_SIZE = 0xDE64B8
# The program is signed: a certificate table (Authenticode) follows .reloc from here to the end.
# Patching invalidates the signature anyway, so the patch drops it and appends the new section here.
CERTIFICATE_FILE = 0xDE2A00

IMAGE_BASE = 0x400000
# .text: virtual address 0x401000 starts at file offset 0x400.
TEXT_VA, TEXT_FILE = 0x401000, 0x400

# New executable section ".h5mod" after .reloc.
NEW_SECTION_RVA = 0xF83000
NEW_SECTION_VA = IMAGE_BASE + NEW_SECTION_RVA  # 0x1383000
NEW_SECTION_SIZE = 0x2000

HERE = Path(__file__).parent
SOURCE = HERE / "unlearn_anywhere_base.c"
SKILLS_HEADER = HERE / "unlearn_anywhere_base_skills.h"
BINARY = HERE / "unlearn_anywhere_base.bin"
ENTRY = "entry"  # must be at the start of the section: jumps to register_hook and dialog_hook
REGISTER_HOOK_VA = NEW_SECTION_VA
DIALOG_HOOK_VA = NEW_SECTION_VA + 5

# End of the hero screen's message registration (0x851fe0): add esp,4; pop esi; mov esp,ebp; pop ebp; ret
REGISTRATION_END_VA = 0x8529D2
REGISTRATION_END = bytes.fromhex("83c404 5e 8be5 5d c3")

# Texts for the confirmation dialog: the hero screen's related-texts tables with two more entries
# (UnlearnHeader, UnlearnWarning) and their Polish texts, packed into a mod archive.
MOD_SOURCE = HERE / "unlearn_anywhere_base_mod"
MOD_NAME = "memory-mentor-anywhere-base.h5u"

JSON_PATH = Path(__file__).with_suffix(".json")

# Start of the hero screen's dialog callback (0x8e8aa0): push ecx; mov eax,[esp+8]
DIALOG_CALLBACK_VA = 0x8E8AA0
DIALOG_CALLBACK = bytes.fromhex("51 8b442408")

OLD_BIND_LINE = "bind hero_unlearn_skill 'F'"


def rel32(source_end: int, target: int) -> bytes:
    return ((target - source_end) & 0xFFFFFFFF).to_bytes(4, "little")


def section_header() -> bytes:
    return b".h5mod\0\0" + struct.pack(
        "<IIIIIIHHI",
        NEW_SECTION_SIZE,  # VirtualSize
        NEW_SECTION_RVA,  # VirtualAddress
        NEW_SECTION_SIZE,  # SizeOfRawData
        CERTIFICATE_FILE,  # PointerToRawData
        0,
        0,
        0,
        0,
        0xE0000020,  # code, executable, readable, writable
    )


# (address, original bytes, new bytes, why). Addresses below TEXT_VA are file offsets.
PATCHES = [
    (0x156, bytes.fromhex("0500"), bytes.fromhex("0600"), "PE header: 6 sections instead of 5"),
    (0x1A0, bytes.fromhex("0030f800"), (NEW_SECTION_RVA + NEW_SECTION_SIZE).to_bytes(4, "little"), "PE header: SizeOfImage covers .h5mod"),
    (
        0x1AE,
        bytes.fromhex("4081"),
        bytes.fromhex("0081"),
        "PE header: clear DYNAMIC_BASE so the program always loads at 0x400000; "
        "the new code uses absolute addresses",
    ),
    (
        0x1E8,
        bytes.fromhex("002ade00b83a0000"),
        bytes(8),
        "PE header: no certificate table; the signature is removed",
    ),
    (0x310, bytes(40), section_header(), "PE header: section entry for .h5mod"),
    (
        REGISTRATION_END_VA,
        REGISTRATION_END,
        b"\xe9" + rel32(REGISTRATION_END_VA + 5, REGISTER_HOOK_VA) + b"\xcc" * 3,
        "hero screen message registration: also register win_left_button_dblclk",
    ),
    (
        DIALOG_CALLBACK_VA,
        DIALOG_CALLBACK,
        b"\xe9" + rel32(DIALOG_CALLBACK_VA + 5, DIALOG_HOOK_VA),
        "hero screen dialog callback: handle the unlearn confirmation",
    ),
]


def offset(addr: int) -> int:
    return addr if addr < TEXT_VA else addr - TEXT_VA + TEXT_FILE


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def section_bytes() -> bytes:
    code = BINARY.read_bytes()
    assert len(code) <= NEW_SECTION_SIZE, f"{BINARY.name} is larger than the section"
    return code + b"\xcc" * (NEW_SECTION_SIZE - len(code))


def patched_bytes(original: bytes) -> bytes:
    if len(original) != ORIGINAL_SIZE:
        sys.exit(f"Unexpected size {len(original):#x}; expected {ORIGINAL_SIZE:#x}.")
    data = bytearray(original[:CERTIFICATE_FILE])
    for addr, old, new, why in PATCHES:
        assert len(old) == len(new), hex(addr)
        at = offset(addr)
        found = bytes(data[at : at + len(old)])
        if found != old:
            sys.exit(f"0x{addr:x}: expected {old.hex()}, found {found.hex()} ({why})")
        data[at : at + len(new)] = new
    return bytes(data) + section_bytes()


def input_cfgs(game_dir: Path) -> list[Path]:
    """The default key bindings and those of every existing profile."""
    paths = [game_dir / "profiles" / "default_profile" / "input.cfg"]
    # Profiles are copied to Documents\My Games\<game>\Profiles\<name>. The expansions' profiles use
    # input_a1.cfg and input_a2.cfg, so input.cfg only matches the base game's.
    paths += sorted(Path("/mnt/c/Users").glob("*/Documents/My Games/Heroes of Might and Magic V*/Profiles/*/input.cfg"))
    return [p for p in paths if p.exists()]


def install_mod(game_dir: Path) -> None:
    """Pack the dialog texts into UserMODs/. Entries get the current time so they win over data.pak."""
    target = game_dir / "UserMODs" / MOD_NAME
    target.parent.mkdir(exist_ok=True)
    now = time.localtime()[:6]
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, content in mod_files():
            info = zipfile.ZipInfo(name, now)
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, content)
    print(f"  {target}: dialog texts")


def remove_old_binding(cfg: Path) -> None:
    """Drop the F binding that the first version of this patch added."""
    data = cfg.read_bytes()
    lines = data.split(b"\n")
    kept = [line for line in lines if line.rstrip(b"\r").decode("latin-1") != OLD_BIND_LINE]
    if len(kept) != len(lines):
        cfg.write_bytes(b"\n".join(kept))
        print(f"  {cfg}: removed the old F binding")


CLASS_SKILLS = [
    "HERO_SKILL_TRAINING",
    "HERO_SKILL_GATING",
    "HERO_SKILL_NECROMANCY",
    "HERO_SKILL_AVENGER",
    "HERO_SKILL_ARTIFICIER",
    "HERO_SKILL_INVOCATION",
]
CLASSES = [
    "HERO_CLASS_KNIGHT",
    "HERO_CLASS_DEMON_LORD",
    "HERO_CLASS_NECROMANCER",
    "HERO_CLASS_RANGER",
    "HERO_CLASS_WIZARD",
    "HERO_CLASS_WARLOCK",
]
# SkillType values in Skills.xdb (with the game's spelling) and the names used in the C code.
SKILL_TYPES = ["SKILL", "STANDART_PERK", "SPECIAL_PERK", "CLASS_PERK", "UINQUE_PERK"]
TYPE_NAMES = ["SKILL", "STANDARD_PERK", "SPECIAL_PERK", "CLASS_PERK", "UNIQUE_PERK"]


def skills_header(game_dir: Path) -> str:
    """C tables from the game's skill table: ids are positions in Skills.xdb."""
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(
            ["mise", "exec", "--", "7zz", "x", "-y", f"-o{tmp}", str(game_dir / "data" / "p3c-data.pak"),
             "GameMechanics/RefTables/Skills.xdb"],
            check=True, stdout=subprocess.DEVNULL, cwd=HERE,
        )
        root = ET.parse(Path(tmp) / "GameMechanics" / "RefTables" / "Skills.xdb").getroot()
    items = root.find("objects").findall("Item")
    ids = {item.findtext("ID"): n for n, item in enumerate(items)}
    first_class_skill = ids[CLASS_SKILLS[0]]
    assert [ids[name] for name in CLASS_SKILLS] == list(range(first_class_skill, first_class_skill + 6))
    types, basics, deps = [], [], []
    for n, item in enumerate(items):
        obj = item.find("obj")
        types.append(SKILL_TYPES.index(obj.findtext("SkillType").removeprefix("SKILLTYPE_")))
        basics.append(ids[obj.findtext("BasicSkillID")])
        for prerequisite in obj.iterfind("SkillPrerequisites/Item"):
            cls = prerequisite.findtext("Class")
            if cls not in CLASSES:
                continue
            for dep in prerequisite.iterfind("dependenciesIDs/Item"):
                deps.append((n, ids[dep.text], CLASSES.index(cls)))
    lines = [
        "/* Generated by unlearn_anywhere_base.py build from GameMechanics/RefTables/Skills.xdb (p3c-data.pak). */",
        f"#define SKILL_COUNT {len(items)}",
        f"#define FIRST_CLASS_SKILL {first_class_skill} /* class skills: {', '.join(CLASS_SKILLS)} */",
        "#define CLASS_COUNT 6",
        *[f"#define TYPE_{name} {i}" for i, name in enumerate(TYPE_NAMES)],
        "typedef struct { unsigned char perk, needs, hero_class; } PerkDependency;",
        "static const unsigned char SKILL_TYPE[SKILL_COUNT] = {" + ", ".join(map(str, types)) + "};",
        "static const unsigned char BASIC_SKILL[SKILL_COUNT] = {" + ", ".join(map(str, basics)) + "};",
        "/* ability, an ability it needs, the hero class that needs it (index into the class skills) */",
        "static const PerkDependency PERK_DEPENDENCIES[] = {",
        *[f"    {{{a}, {b}, {c}}}," for a, b, c in deps],
        "    {0, 0, 0},",
        "};",
    ]
    return "\n".join(lines) + "\n"


def build(game_dir: Path) -> None:
    SKILLS_HEADER.write_text(skills_header(game_dir))
    with tempfile.TemporaryDirectory() as tmp:
        obj, script = Path(tmp) / "code.o", Path(tmp) / "link.ld"
        script.write_text(
            f"SECTIONS {{ . = {NEW_SECTION_VA:#x}; .text : {{ *(.text.hook) *(.text*) *(.rodata*) *(.data*) *(.bss*) }}"
            " /DISCARD/ : { *(.comment) *(.note*) *(.eh_frame*) } }\n"
        )
        subprocess.run(
            ["gcc", "-m32", "-O2", "-ffreestanding", "-fno-pic", "-fno-asynchronous-unwind-tables", "-mno-sse",
             "-fno-stack-protector", "-fno-builtin", "-Wall", "-Werror", "-c", str(SOURCE), "-o", str(obj)],
            check=True,
        )
        elf = Path(tmp) / "code.elf"
        subprocess.run(["ld", "-m", "elf_i386", "-T", str(script), "-e", ENTRY, str(obj), "-o", str(elf)], check=True)
        subprocess.run(["objcopy", "-O", "binary", "-j", ".text", str(elf), str(BINARY)], check=True)
        nm = subprocess.run(["nm", str(elf)], check=True, capture_output=True, text=True).stdout
    address = {line.split()[2]: int(line.split()[0], 16) for line in nm.splitlines() if len(line.split()) == 3}
    assert address[ENTRY] == NEW_SECTION_VA, "entry must be first"
    print(f"Built {BINARY.name}: {BINARY.stat().st_size} bytes; on_double_click at {address['on_double_click']:#x}.")


def mod_files() -> list[tuple[str, bytes]]:
    return [
        (path.relative_to(MOD_SOURCE).as_posix(), path.read_bytes())
        for path in sorted(MOD_SOURCE.rglob("*"))
        if path.is_file()
    ]


def export_json(original: bytes) -> None:
    """Write the patch as data for install.ps1, which applies it on Windows without Python."""
    if sha256(original) != ORIGINAL_SHA256:
        sys.exit("Need the original program to compute the patched hash; it doesn't match.")
    code = BINARY.read_bytes()
    data = {
        "name": "unlearn_anywhere_base",
        "game": "Heroes of Might and Magic V (base game)",
        "original_sha256": ORIGINAL_SHA256,
        "original_size": ORIGINAL_SIZE,
        "truncate_at": CERTIFICATE_FILE,
        "patched_sha256": sha256(patched_bytes(original)),
        "edits": [
            {"offset": offset(addr), "old": old.hex(), "new": new.hex(), "why": why}
            for addr, old, new, why in PATCHES
        ],
        "append": {"hex": code.hex(), "pad_byte": "cc", "pad_count": NEW_SECTION_SIZE - len(code)},
        "mod": {
            "path": f"UserMODs/{MOD_NAME}",
            "files": [{"name": name, "hex": content.hex()} for name, content in mod_files()],
        },
    }
    JSON_PATH.write_text(json.dumps(data, indent=2) + "\n")
    print(f"Wrote {JSON_PATH}.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("action", choices=["status", "apply", "revert", "build", "export"])
    parser.add_argument("--exe", type=Path, default=DEFAULT_EXE, help="path to the base game's bin/H5_Game.exe")
    args = parser.parse_args()

    exe: Path = args.exe
    orig = exe.with_name(exe.name + ".orig")
    game_dir = exe.parent.parent

    if args.action == "build":
        build(game_dir)
        return

    if args.action == "export":
        export_json((orig if orig.exists() else exe).read_bytes())
        return

    if args.action == "status":
        current = exe.read_bytes()
        state = "original" if sha256(current) == ORIGINAL_SHA256 else "modified"
        if orig.exists() and patched_bytes(orig.read_bytes()) == current:
            state = "patched by this version of the script"
        print(f"{exe.name}: {state}")
        print(f"backup {orig.name}: {'present' if orig.exists() else 'missing'}")
        print(f"UserMODs/{MOD_NAME}: {'present' if (game_dir / 'UserMODs' / MOD_NAME).exists() else 'missing'}")
        return

    if args.action == "revert":
        if not orig.exists():
            sys.exit(f"No backup at {orig}; nothing to revert.")
        try:
            shutil.copy2(orig, exe)
        except PermissionError:
            sys.exit(f"Can't write {exe}. Close the game and try again.")
        print(f"Restored {exe} from {orig.name}.")
        mod = game_dir / "UserMODs" / MOD_NAME
        if mod.exists():
            mod.unlink()
            print(f"Removed {mod}.")
        for cfg in input_cfgs(game_dir):
            remove_old_binding(cfg)
        return

    # apply
    if not orig.exists():
        if sha256(exe.read_bytes()) != ORIGINAL_SHA256:
            sys.exit(f"{exe} isn't the known original build and there's no backup; refusing to patch.")
        shutil.copy2(exe, orig)
        print(f"Backed up the original to {orig.name}.")
    original = orig.read_bytes()
    if sha256(original) != ORIGINAL_SHA256:
        sys.exit(f"{orig} isn't the known original build; refusing to patch.")
    result = patched_bytes(original)
    try:
        exe.write_bytes(result)
    except PermissionError:
        sys.exit(f"Can't write {exe}. Close the game and try again.")
    print(f"Patched {exe}.")
    for addr, _, _, why in PATCHES:
        print(f"  0x{addr:x}: {why}")
    print(f"  0x{NEW_SECTION_VA:x}: new section .h5mod")
    install_mod(game_dir)
    for cfg in input_cfgs(game_dir):
        remove_old_binding(cfg)


if __name__ == "__main__":
    main()
