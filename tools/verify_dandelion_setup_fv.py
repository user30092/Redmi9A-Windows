#!/usr/bin/env python3
"""Verify DandelionSetupDxe and its FormSet GUID in an EDK2 FV image."""
from __future__ import annotations

import argparse
from pathlib import Path
import struct
import sys
import uuid

DRIVER_GUID = uuid.UUID("6f45a3d2-8b19-4d7c-9a62-6765d0010001")
FORMSET_GUID = uuid.UUID("8c1f3a72-5d94-4b61-912e-6765d0010001")
FV_SIGNATURE = b"_FVH"
FFS_HEADER_SIZE = 24
FFS_ATTRIB_LARGE_FILE = 0x01


def iter_ffs_files(data: bytes):
    if len(data) < 0x38:
        raise ValueError("input is too small to contain an EFI firmware volume header")
    if data[0x28:0x2C] != FV_SIGNATURE:
        raise ValueError("EFI_FIRMWARE_VOLUME_HEADER signature _FVH not found at offset 0x28")
    fv_length = struct.unpack_from("<Q", data, 0x20)[0]
    header_length = struct.unpack_from("<H", data, 0x30)[0]
    if fv_length > len(data) or fv_length < header_length or header_length < 0x38:
        raise ValueError("invalid FV length or header length")

    offset = (header_length + 7) & ~7
    while offset + FFS_HEADER_SIZE <= fv_length:
        if data[offset:offset + 8] == b"\xff" * 8 or data[offset:offset + 8] == b"\x00" * 8:
            offset += 8
            continue
        file_guid = uuid.UUID(bytes_le=data[offset:offset + 16])
        attributes = data[offset + 19]
        size24 = int.from_bytes(data[offset + 20:offset + 23], "little")
        if attributes & FFS_ATTRIB_LARGE_FILE:
            if offset + 32 > fv_length:
                raise ValueError("truncated large-file FFS header")
            file_size = struct.unpack_from("<Q", data, offset + 24)[0]
            header_size = 32
        else:
            file_size = size24
            header_size = FFS_HEADER_SIZE
        if file_size < header_size or offset + file_size > fv_length:
            raise ValueError(f"invalid FFS file size at 0x{offset:x}")
        yield file_guid, data[offset:offset + file_size]
        offset = (offset + file_size + 7) & ~7


def verify(path: Path) -> None:
    data = path.read_bytes()
    matches = [
        payload for guid, payload in iter_ffs_files(data)
        if guid == DRIVER_GUID
    ]
    if len(matches) != 1:
        raise ValueError(
            f"expected exactly one DandelionSetupDxe FFS ({DRIVER_GUID}), found {len(matches)}"
        )
    payload = matches[0]
    if FORMSET_GUID.bytes_le not in payload:
        raise ValueError("Dandelion Setup FormSet GUID is not embedded in the driver FFS payload")
    print(f"FV: {path}")
    print(f"DandelionSetupDxe FFS: {DRIVER_GUID} (exactly one)")
    print(f"FormSet GUID bytes: {FORMSET_GUID} (present in driver payload)")
    print("This verifies FV packaging only; it does not prove DXE dispatch or browser navigation.")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("fv", type=Path, help="FV image containing FV.FvMain")
    args = parser.parse_args()
    verify(args.fv)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as error:
        print(f"FV verification failed: {error}", file=sys.stderr)
        raise SystemExit(2)
