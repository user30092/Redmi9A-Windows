#!/usr/bin/env python3
"""Verify the AArch64 GRUB PE/COFF image is present in the built inner FV."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import struct
import sys
import uuid

GRUB_FILE_GUID = "6B4E2D9A-6D41-4F8E-9B72-4C8D2A9F6101"
AARCH64_MACHINE = 0xAA64


def audit(fv_path: Path, efi_path: Path) -> dict[str, object]:
    fv = fv_path.read_bytes()
    efi = efi_path.read_bytes()

    if b"_FVH" not in fv:
        raise ValueError(f"{fv_path} does not contain an EFI firmware-volume header")
    guid_bytes = uuid.UUID(GRUB_FILE_GUID).bytes_le
    guid_offset = fv.find(guid_bytes)
    if guid_offset < 0:
        raise ValueError(
            f"GRUB FFS file GUID {GRUB_FILE_GUID} is absent from {fv_path}; "
            "the application was not placed in the active FV"
        )

    if len(efi) < 0x40 or efi[:2] != b"MZ":
        raise ValueError(f"{efi_path} is not a valid DOS/PE image")
    pe_offset = struct.unpack_from("<I", efi, 0x3C)[0]
    if pe_offset + 6 > len(efi) or efi[pe_offset:pe_offset + 4] != bytes((0x50, 0x45, 0, 0)):
        raise ValueError(f"{efi_path} has no valid PE signature")
    machine = struct.unpack_from("<H", efi, pe_offset + 4)[0]
    if machine != AARCH64_MACHINE:
        raise ValueError(
            f"{efi_path} machine is 0x{machine:04x}, expected AArch64 0xaa64"
        )

    return {
        "firmware_volume": str(fv_path),
        "firmware_volume_size": len(fv),
        "firmware_volume_header_offset": fv.find(b"_FVH"),
        "grub_ffs_guid": GRUB_FILE_GUID,
        "grub_ffs_guid_offset": guid_offset,
        "grub_efi": str(efi_path),
        "grub_efi_size": len(efi),
        "grub_pe_machine": f"0x{machine:04x}",
        "grub_efi_sha256": hashlib.sha256(efi).hexdigest(),
        "firmware_volume_sha256": hashlib.sha256(fv).hexdigest(),
        "result": "pass",
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fv", type=Path, required=True)
    parser.add_argument("--efi", type=Path, required=True)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    result = audit(args.fv, args.efi)
    rendered = json.dumps(result, indent=2) + "\n"
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(rendered, encoding="utf-8")
    print(rendered, end="")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"GRUB FV audit failed: {exc}", file=sys.stderr)
        raise SystemExit(2)
