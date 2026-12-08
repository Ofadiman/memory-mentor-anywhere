#!/usr/bin/env python3
"""Base game (no expansions): unlearn the hero's last skill or ability with a key on the hero screen.

First step of porting "unlearn anywhere" to Heroes of Might and Magic V without expansions, which
has no unlearn feature of its own. On the hero screen, F lowers the last entry of the hero's skill
list that has a level above 0 by one level: the most recently added ability, or else the most
recently added skill. There is no dialog and no price yet. The first skill in the list (normally
the faction skill) is never lowered below level 1.

Usage:
    python3 exe-patches/unlearn_anywhere_base.py status
    python3 exe-patches/unlearn_anywhere_base.py apply
    python3 exe-patches/unlearn_anywhere_base.py revert

`apply` also binds F to the new `hero_unlearn_skill` message in the hero screen section of the
game's default key bindings (profiles/default_profile/input.cfg) and of every existing profile's
input.cfg, which the game copies from the default when a profile is created. Every changed file is
backed up to `<file>.orig` first, and `revert` copies the backups back.

The first `apply` copies the untouched program to H5_Game.exe.orig. Every `apply` patches a fresh
copy of that backup. The game must be closed: Windows doesn't allow writing a running program.

The code in the new section comes from unlearn_anywhere_base.asm, which is split into blocks that
each start with a line `#### <address>`. To rebuild the hex below after changing it:
    uv run --isolated --with keystone-engine python -I -c "from keystone import *; ks = Ks(KS_ARCH_X86, KS_MODE_32); \
        [print(b.split()[0], bytes(ks.asm(b.split(chr(10), 1)[1], int(b.split()[0], 16))[0]).hex()) \
        for b in open('exe-patches/unlearn_anywhere_base.asm').read().split(chr(10) + '#### ')[1:]]"
"""

import argparse
import hashlib
import shutil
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
NEW_SECTION_SIZE = 0x1000

# Assembled from unlearn_anywhere_base.asm: {address: code}.
CODE_BLOCKS = {
    # register_hook: registers `hero_unlearn_skill` with the hero screen, then finishes the
    # registration function's epilogue.
    0x1383000: bytes.fromhex(
        "83c4045383ec0c6a13e8520e26ff83c4048904248d5012895424048d50138954240831db8a930032380188141843"
        "83fb1375f189e36a006a0068803038015389f1e88a284dffff3424e8721026ff83c40483c40c5b5e89ec5dc3"
    ),
    # unlearn_last: the message handler.
    0x1383080: bytes.fromhex(
        "5356575589cd8bb5b001000085f60f84e2000000813ef4aa01010f85d60000008b46788b5e7c39c30f84c8000000"
        "83eb08833b007ef08b7b0439c37509833b010f8eb0000000ff0b8d4ee483ff04747281ff80000000746a83ff0574"
        "6e83ff197472b802000000bafeffffff83ff4f744381ff92000000743b83ff657507baffffffffeb2fb801000000"
        "83ff73742531c081ff83000000741bb80300000083ff51741183ff57740c83ff77740783ff7f7402eb2b525089f1"
        "8b06ff90a8010000eb1d6a00e837a196ffeb146a00e8fe9f96ffeb0be8679f96ff89861c0100008d4ee4e8c9b796"
        "ff8d4ee4e8313a93ff89e9e81adc4cff5d5f5e5bc20400"
    ),
    0x1383200: b"hero_unlearn_skill\0",
}

# End of the hero screen's message registration (0x851fe0): add esp,4; pop esi; mov esp,ebp; pop ebp; ret
REGISTRATION_END_VA = 0x8529D2
REGISTRATION_END = bytes.fromhex("83c404 5e 8be5 5d c3")

MESSAGE = "hero_unlearn_skill"
BIND_LINE = f"bind {MESSAGE} 'F'"
# The line after which the bind is added, in the `bindsection hero_screen` block of input.cfg.
BIND_ANCHOR = "bind input_hero_page_down 'S'"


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
        0x60000020,  # code, executable, readable
    )


# (address, original bytes, new bytes, why). Addresses below TEXT_VA are file offsets.
PATCHES = [
    (0x156, bytes.fromhex("0500"), bytes.fromhex("0600"), "PE header: 6 sections instead of 5"),
    (0x1A0, bytes.fromhex("0030f800"), bytes.fromhex("0040f800"), "PE header: SizeOfImage covers .h5mod"),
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
        b"\xe9" + rel32(REGISTRATION_END_VA + 5, NEW_SECTION_VA) + b"\xcc" * 3,
        f"hero screen message registration: also register {MESSAGE}",
    ),
]


def offset(addr: int) -> int:
    return addr if addr < TEXT_VA else addr - TEXT_VA + TEXT_FILE


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def section_bytes() -> bytes:
    section = bytearray(b"\xcc" * NEW_SECTION_SIZE)
    for va, code in CODE_BLOCKS.items():
        at = va - NEW_SECTION_VA
        assert all(b == 0xCC for b in section[at : at + len(code)]), f"block at {va:#x} overlaps another"
        section[at : at + len(code)] = code
    return bytes(section)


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


def bind_key(cfg: Path) -> None:
    text = cfg.read_bytes().decode("latin-1")
    if BIND_LINE in text:
        print(f"  {cfg}: F already bound")
        return
    if BIND_ANCHOR not in text:
        print(f"  {cfg}: no `{BIND_ANCHOR}` line; add `{BIND_LINE}` to its hero_screen section by hand")
        return
    backup = cfg.with_name(cfg.name + ".orig")
    if not backup.exists():
        shutil.copy2(cfg, backup)
    newline = "\r\n" if "\r\n" in text else "\n"
    text = text.replace(BIND_ANCHOR + newline, BIND_ANCHOR + newline + BIND_LINE + newline, 1)
    cfg.write_bytes(text.encode("latin-1"))
    print(f"  {cfg}: bound F to {MESSAGE}")


def unbind_key(cfg: Path) -> None:
    backup = cfg.with_name(cfg.name + ".orig")
    if backup.exists():
        shutil.copy2(backup, cfg)
        print(f"  {cfg}: restored from {backup.name}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("action", choices=["status", "apply", "revert"])
    parser.add_argument("--exe", type=Path, default=DEFAULT_EXE, help="path to the base game's bin/H5_Game.exe")
    args = parser.parse_args()

    exe: Path = args.exe
    orig = exe.with_name(exe.name + ".orig")
    game_dir = exe.parent.parent

    if args.action == "status":
        current = exe.read_bytes()
        state = "original" if sha256(current) == ORIGINAL_SHA256 else "modified"
        if orig.exists() and patched_bytes(orig.read_bytes()) == current:
            state = "patched by this version of the script"
        print(f"{exe.name}: {state}")
        print(f"backup {orig.name}: {'present' if orig.exists() else 'missing'}")
        for cfg in input_cfgs(game_dir):
            bound = BIND_LINE in cfg.read_bytes().decode("latin-1")
            print(f"{cfg}: {'F bound' if bound else 'F not bound'}")
        return

    if args.action == "revert":
        if not orig.exists():
            sys.exit(f"No backup at {orig}; nothing to revert.")
        try:
            shutil.copy2(orig, exe)
        except PermissionError:
            sys.exit(f"Can't write {exe}. Close the game and try again.")
        print(f"Restored {exe} from {orig.name}.")
        for cfg in input_cfgs(game_dir):
            unbind_key(cfg)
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
    print("Key bindings:")
    for cfg in input_cfgs(game_dir):
        bind_key(cfg)


if __name__ == "__main__":
    main()
