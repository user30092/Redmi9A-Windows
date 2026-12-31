#!/usr/bin/env python3
"""Audit the standalone AArch64 GRUB EFI payload staged for the SD card."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import struct
import sys

AARCH64_MACHINE = 0xAA64
EFI_APPLICATION = 10


def audit(efi_path: Path) -> dict[str, object]:
    efi = efi_path.read_bytes()
    if len(efi) < 0x40 or efi[:2] != b"MZ":
        raise ValueError(f"{efi_path} is not a valid DOS/PE image")
    pe_offset = struct.unpack_from("<I", efi, 0x3C)[0]
    if pe_offset + 24 > len(efi) or efi[pe_offset:pe_offset + 4] != b"PE\\0\\0":
        raise ValueError(f"{efi_path} has no valid PE signature")
    machine, sections, _, _, _, optional_size, characteristics = struct.unpack_from(
        "<HHIIIHH", efi, pe_offset + 4
    )
    if machine != AARCH64_MACHINE:
        raise ValueError(
            f"{efi_path} machine is 0x{machine:04x}, expected AArch64 0xaa64"
        )
    optional = pe_offset + 24
    if optional + optional_size > len(efi) or optional_size < 2:
        raise ValueError("truncated PE optional header")
    magic = struct.unpack_from("<H", efi, optional)[0]
    if magic != 0x20B:
        raise ValueError(f"expected PE32+ optional header, got 0x{magic:04x}")
    subsystem_offset = optional + 68
    if subsystem_offset + 2 > optional + optional_size:
        raise ValueError("PE optional header has no subsystem field")
    subsystem = struct.unpack_from("<H", efi, subsystem_offset)[0]
    if subsystem != EFI_APPLICATION:
        raise ValueError(
            f"PE subsystem is {subsystem}, expected EFI application ({EFI_APPLICATION})"
        )
    if sections == 0:
        raise ValueError("PE image contains no sections")
    return {
        "grub_efi": str(efi_path),
        "grub_efi_size": len(efi),
        "pe_machine": f"0x{machine:04x}",
        "pe32_plus": True,
        "pe_subsystem": subsystem,
        "pe_sections": sections,
        "sha256": hashlib.sha256(efi).hexdigest(),
        "result": "pass",
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--efi", type=Path, required=True)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    result = audit(args.efi)
    rendered = json.dumps(result, indent=2) + "\\n"
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(rendered, encoding="utf-8")
    print(rendered, end="")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"GRUB EFI audit failed: {exc}", file=sys.stderr)
        raise SystemExit(2)
