#!/usr/bin/env python3
"""Let a hero unlearn a skill or ability from the hero screen anywhere, not only at a Memory Mentor.

How it works in game: open the hero screen and go to the skills or abilities page. Either
double-click a skill or ability, which opens the game's own unlearn dialog, or left-click it to
select it. While something is selected, the jog dial shows the Memory Mentor's unlearn button where
the dismiss-hero button normally is; pressing it opens the same dialog. Clicking an empty slot
clears the selection and brings the dismiss-hero button back.

Usage:
    python3 exe-patches/unlearn_anywhere.py status
    python3 exe-patches/unlearn_anywhere.py apply
    python3 exe-patches/unlearn_anywhere.py revert
    python3 exe-patches/unlearn_anywhere.py export   # rewrite unlearn_anywhere.json for install.ps1

The first `apply` copies the untouched program to H5_Game.exe.orig. Every `apply` patches a fresh
copy of that backup, so running it again replaces an older version of this patch. `revert` copies
the backup back. The game must be closed: Windows doesn't allow writing a running program.

The code added in a new section comes from unlearn_anywhere.asm. To rebuild SECTION_CODE after
changing it:
    uv run --isolated --with keystone-engine python -I -c "from keystone import *; \
        print(bytes(Ks(KS_ARCH_X86, KS_MODE_32).asm(open('exe-patches/unlearn_anywhere.asm').read(), 0x1305000)[0]).hex())"
"""

import argparse
import hashlib
import json
import shutil
import struct
import sys
from pathlib import Path

DEFAULT_EXE = Path(
    "/mnt/c/Program Files (x86)/GOG Galaxy/Games/"
    "Heroes of Might and Magic V - Tribes of the East/bin/H5_Game.exe"
)

# GOG Polish edition, patch 3.1 (linker 14.29, PDB path D:\work\heroes5\TotE-p2\Release).
ORIGINAL_SHA256 = "3eb6fce81071f48631360202d81d41c67b09d8b1807105b1f22c402e15d16268"
ORIGINAL_SIZE = 0xDAAA00

IMAGE_BASE = 0x400000
# .text: virtual address 0x401000 starts at file offset 0x400.
TEXT_VA, TEXT_FILE = 0x401000, 0x400

# New executable section ".h5mod", appended after .reloc at the end of the file.
NEW_SECTION_RVA = 0xF05000
NEW_SECTION_VA = IMAGE_BASE + NEW_SECTION_RVA  # 0x1305000
NEW_SECTION_FILE = ORIGINAL_SIZE
NEW_SECTION_SIZE = 0x1000

# Hero screen object field +0x7dc is the screen mode. Mode 6 is set when the hero visits a Memory
# Mentor; 0 is an own hero on the adventure map, 4 is another own-hero context (probably a town).
# This helper, in int3 padding after the function that ends at 0x7f0141, sets ZF when the mode is
# 0, 4 or 6, so `call` to it can stand in for `cmp dword [esi+0x7dc], 6`.
MODE_CHECK_VA = 0x7F0150
MODE_CHECK = bytes.fromhex(
    "83be dc070000 00"  # cmp dword [esi+0x7dc], 0
    "74 10"  #            je   ret
    "83be dc070000 04"  # cmp dword [esi+0x7dc], 4
    "74 07"  #            je   ret
    "83be dc070000 06"  # cmp dword [esi+0x7dc], 6
    "c3"  #               ret  (flags from the last cmp survive)
)

# Assembled from unlearn_anywhere.asm at NEW_SECTION_VA. Entry point `refresh` is at offset 0,
# `confirm_tail` at CONFIRM_TAIL_OFFSET.
# It replaces the hero screen's calls to the selection-highlight function 0x753910. After calling
# it, in modes 0 and 4 it puts the unlearn button (texts UnlearnSkillOrPerk_Tooltip and
# HeroScreen_UnlearnSkillOrPerk) or the dismiss-hero button into jog dial slot 2, the same way
# the jog dial builder at 0x7581b0 does, and enables slot 2 the way that builder does.
SECTION_CODE = bytes.fromhex(
    "5356575589ceff742414e801e944ff81eed00500008b86dc07000085c0740983"
    "f8040f858700000083bee407000000741368ec69f60068d069f600e876000000"
    "b201eb5a688069f60068346af600e86300000030d28b8eb401000085c9740d8b"
    "41048b4004837c0808007d328b8ea40100008b01ff5074ffb6b001000089c18b"
    "10ff523c84c0b200741483bedc07000001740b80be60070000007402b2010fb6"
    "d28b8e3c0700008b01526a02ff50085d5f5e5bc2040083ec30ff7424348d4c24"
    "04e87a781dffff7424388d4c2410e86d781dff8b8ea00000008b41048d490403"
    "48088b018d142452ff900c01000089c78d4c240ce807cc2bff8944241885c074"
    "03ff4008c644241c00578d4c2424e89d781dffc744242c00000000ff74240ce8"
    "ec831dff83c404ff3424e8e1831dff83c4048b8e3c0700008b018d542418526a"
    "02ff500483c430c208008b8ea8010000528b01ff108d8ed00500006a00e89efe"
    "ffff5ec3"
)

SET_SELECTION_HIGHLIGHT = 0x753910
CONFIRM_TAIL_OFFSET = 0x14A
# End of the unlearn confirm step: mov ecx,[esi+0x1a8]; push edx; mov eax,[ecx]; call [eax]; pop esi; ret
CONFIRM_TAIL_VA = 0x75D78F
CONFIRM_TAIL = bytes.fromhex("8b8ea8010000 52 8b01 ff10 5e c3")


def rel32(source_end: int, target: int) -> bytes:
    return ((target - source_end) & 0xFFFFFFFF).to_bytes(4, "little")


def call_at(va: int, target: int) -> bytes:
    return b"\xe8" + rel32(va + 5, target)


def call_mode_check(va: int) -> bytes:
    """`call MODE_CHECK_VA` plus a 2-byte nop, replacing a 7-byte cmp at `va`."""
    return call_at(va, MODE_CHECK_VA) + b"\x66\x90"


def section_header() -> bytes:
    return b".h5mod\0\0" + struct.pack(
        "<IIIIIIHHI",
        NEW_SECTION_SIZE,  # VirtualSize
        NEW_SECTION_RVA,  # VirtualAddress
        NEW_SECTION_SIZE,  # SizeOfRawData
        NEW_SECTION_FILE,  # PointerToRawData
        0,
        0,
        0,
        0,
        0x60000020,  # code, executable, readable
    )


CMP_ESI_MODE_6 = bytes.fromhex("83be dc070000 06")  # cmp dword [esi+0x7dc], 6

# (address, original bytes, new bytes, why). Addresses below TEXT_VA are file offsets.
PATCHES = [
    (0x166, bytes.fromhex("0500"), bytes.fromhex("0600"), "PE header: 6 sections instead of 5"),
    (0x1B0, bytes.fromhex("0050f000"), bytes.fromhex("0060f000"), "PE header: SizeOfImage covers .h5mod"),
    (
        0x1BE,
        bytes.fromhex("4081"),
        bytes.fromhex("0081"),
        "PE header: clear DYNAMIC_BASE so the program always loads at 0x400000; "
        "the new code uses absolute addresses of game strings",
    ),
    (0x320, bytes(40), section_header(), "PE header: section entry for .h5mod"),
    (
        0x755300,
        bytes.fromhex("83b9 dc070000 06 0f84"),  # cmp dword [ecx+0x7dc], 6 ; je dismiss_hero handler
        bytes.fromhex("83b9 e4070000 00 0f85"),  # cmp dword [ecx+0x7e4], 0 ; jne dismiss_hero handler
        "hero_unlearn_skill handler: act whenever a skill is selected, not only at a Memory Mentor",
    ),
    (
        0x755316,
        bytes.fromhex("83bf dc070000 06 75 0c"),  # cmp dword [edi+0x7dc], 6 ; jne dismiss
        bytes.fromhex("83bf e4070000 00 74 0c"),  # cmp dword [edi+0x7e4], 0 ; je  dismiss
        "dismiss_hero handler: open the unlearn dialog when a skill is selected",
    ),
    (0x75DAB6, CMP_ESI_MODE_6, call_mode_check(0x75DAB6), "left click: select skills in modes 0, 4 and 6"),
    (0x75DAF6, CMP_ESI_MODE_6, call_mode_check(0x75DAF6), "double click: same as left click"),
    (MODE_CHECK_VA, b"\xcc" * len(MODE_CHECK), MODE_CHECK, "helper: ZF=1 when the mode is 0, 4 or 6"),
    *[
        (
            va,
            call_at(va, SET_SELECTION_HIGHLIGHT),
            call_at(va, NEW_SECTION_VA),
            "selection change: also swap the jog dial button between dismiss and unlearn",
        )
        for va in (0x75D7E5, 0x75D823, 0x75DA5E, 0x75DA9F)
    ],
    (
        CONFIRM_TAIL_VA,
        CONFIRM_TAIL,
        b"\xe9" + rel32(CONFIRM_TAIL_VA + 5, NEW_SECTION_VA + CONFIRM_TAIL_OFFSET) + b"\xcc" * 8,
        "unlearn confirm: after sending the command, put the dismiss-hero button back",
    ),
    (
        0x75CC87,
        bytes.fromhex("837f9806 756a"),  # cmp dword [edi-0x68], 6 ; jne skip   (edi-0x68 = mode)
        bytes.fromhex("660f1f440000"),  # 6-byte nop
        "screen update: once an unlearn has gone through, redraw the skill pages and clear the "
        "pending unlearn (+0x7e8) in every mode, not only at a Memory Mentor",
    ),
]


def offset(addr: int) -> int:
    return addr if addr < TEXT_VA else addr - TEXT_VA + TEXT_FILE


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def patched_bytes(original: bytes) -> bytes:
    if len(original) != ORIGINAL_SIZE:
        sys.exit(f"Unexpected size {len(original):#x}; expected {ORIGINAL_SIZE:#x}.")
    data = bytearray(original)
    for addr, old, new, why in PATCHES:
        assert len(old) == len(new), hex(addr)
        at = offset(addr)
        found = bytes(data[at : at + len(old)])
        if found != old:
            sys.exit(f"0x{addr:x}: expected {old.hex()}, found {found.hex()} ({why})")
        data[at : at + len(new)] = new
    section = SECTION_CODE + b"\xcc" * (NEW_SECTION_SIZE - len(SECTION_CODE))
    return bytes(data) + section


JSON_PATH = Path(__file__).with_suffix(".json")


def export_json(original: bytes) -> None:
    """Write the patch as data for install.ps1, which applies it on Windows without Python."""
    if sha256(original) != ORIGINAL_SHA256:
        sys.exit("Need the original program to compute the patched hash; it doesn't match.")
    data = {
        "name": "unlearn_anywhere",
        "original_sha256": ORIGINAL_SHA256,
        "original_size": ORIGINAL_SIZE,
        "patched_sha256": sha256(patched_bytes(original)),
        "edits": [
            {"offset": offset(addr), "old": old.hex(), "new": new.hex(), "why": why}
            for addr, old, new, why in PATCHES
        ],
        "append": {
            "hex": SECTION_CODE.hex(),
            "pad_byte": "cc",
            "pad_count": NEW_SECTION_SIZE - len(SECTION_CODE),
        },
    }
    JSON_PATH.write_text(json.dumps(data, indent=2) + "\n")
    print(f"Wrote {JSON_PATH}.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("action", choices=["status", "apply", "revert", "export"])
    parser.add_argument("--exe", type=Path, default=DEFAULT_EXE, help="path to H5_Game.exe")
    args = parser.parse_args()

    exe: Path = args.exe
    orig = exe.with_name(exe.name + ".orig")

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
        return

    if args.action == "revert":
        if not orig.exists():
            sys.exit(f"No backup at {orig}; nothing to revert.")
        try:
            shutil.copy2(orig, exe)
        except PermissionError:
            sys.exit(f"Can't write {exe}. Close the game and try again.")
        print(f"Restored {exe} from {orig.name}.")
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
    print(f"  0x{NEW_SECTION_VA:x}: new section .h5mod ({len(SECTION_CODE)} bytes of code)")


if __name__ == "__main__":
    main()
