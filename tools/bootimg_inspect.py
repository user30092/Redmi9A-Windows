#!/usr/bin/env python3
"""Inspect legacy Android boot images (header versions 0, 1 and 2).

The parser is intentionally read-only. It validates image bounds and reports
component offsets; it never modifies, repacks, flashes or boots an image.
Modern boot header versions 3 and 4 are explicitly reported as unsupported.
"""
from __future__ import annotations

import argparse
import json
import struct
import sys
from pathlib import Path
from typing import Any

MAGIC = b"ANDROID!"
BASE_HEADER_SIZE = 1632
HEADER_SIZES = {0: 1632, 1: 1648, 2: 1660}


class BootImageError(ValueError):
    """Raised for malformed or unsupported Android boot images."""


def u32(data: bytes, offset: int) -> int:
    if offset < 0 or offset + 4 > len(data):
        raise BootImageError(f"32-bit field outside image at 0x{offset:x}")
    return struct.unpack_from("<I", data, offset)[0]


def u64(data: bytes, offset: int) -> int:
    if offset < 0 or offset + 8 > len(data):
        raise BootImageError(f"64-bit field outside image at 0x{offset:x}")
    return struct.unpack_from("<Q", data, offset)[0]


def align(value: int, alignment: int) -> int:
    if alignment <= 0 or alignment & (alignment - 1):
        raise BootImageError("page size must be a positive power of two")
    return (value + alignment - 1) & ~(alignment - 1)


def c_string(data: bytes) -> str:
    return data.split(b"\0", 1)[0].decode("utf-8", errors="replace")


def inspect_boot_image(data: bytes) -> dict[str, Any]:
    if len(data) < BASE_HEADER_SIZE:
        raise BootImageError("file is shorter than the legacy Android boot header")
    if data[:8] != MAGIC:
        raise BootImageError('missing Android boot image magic "ANDROID!"')

    kernel_size = u32(data, 8)
    kernel_addr = u32(data, 12)
    ramdisk_size = u32(data, 16)
    ramdisk_addr = u32(data, 20)
    second_size = u32(data, 24)
    second_addr = u32(data, 28)
    tags_addr = u32(data, 32)
    page_size = u32(data, 36)
    header_version = u32(data, 40)
    os_version = u32(data, 44)

    if header_version not in HEADER_SIZES:
        raise BootImageError(
            f"unsupported legacy header version {header_version}; "
            "this tool supports versions 0, 1 and 2 only"
        )
    if page_size < 512 or page_size > 65536 or page_size & (page_size - 1):
        raise BootImageError(f"invalid page size {page_size}")
    if len(data) < HEADER_SIZES[header_version]:
        raise BootImageError("file is shorter than the declared boot header")

    declared_header_size = HEADER_SIZES[header_version]
    if header_version >= 1:
        declared_header_size = u32(data, 1644)
        if declared_header_size < HEADER_SIZES[header_version]:
            raise BootImageError("header_size is smaller than the required structure")
        if declared_header_size > page_size:
            raise BootImageError("header_size exceeds the boot image page size")

    name = c_string(data[48:64])
    cmdline = " ".join(
        part for part in (c_string(data[64:576]), c_string(data[608:1632]))
        if part
    )

    components: dict[str, dict[str, int]] = {}
    kernel_offset = page_size
    ramdisk_offset = kernel_offset + align(kernel_size, page_size)
    second_offset = ramdisk_offset + align(ramdisk_size, page_size)

    def add_component(label: str, offset: int, size: int) -> None:
        end = offset + size
        if end > len(data):
            raise BootImageError(
                f"{label} component ends at 0x{end:x}, beyond file size 0x{len(data):x}"
            )
        components[label] = {"offset": offset, "size": size, "end": end}

    add_component("kernel", kernel_offset, kernel_size)
    add_component("ramdisk", ramdisk_offset, ramdisk_size)
    add_component("second", second_offset, second_size)

    recovery_dtbo_size = 0
    recovery_dtbo_offset = second_offset + align(second_size, page_size)
    dtb_size = 0
    dtb_addr = 0

    if header_version >= 1:
        recovery_dtbo_size = u32(data, 1632)
        stored_recovery_offset = u64(data, 1636)
        if recovery_dtbo_size:
            if stored_recovery_offset == 0:
                raise BootImageError("recovery_dtbo_size is nonzero but its offset is zero")
            recovery_dtbo_offset = stored_recovery_offset
            if recovery_dtbo_offset % page_size:
                raise BootImageError("recovery_dtbo offset is not page-aligned")
            if recovery_dtbo_offset < second_offset + align(second_size, page_size):
                raise BootImageError("recovery_dtbo overlaps an earlier component")
            add_component("recovery_dtbo", recovery_dtbo_offset, recovery_dtbo_size)
        elif stored_recovery_offset not in (0, recovery_dtbo_offset):
            # Some packers preserve an offset even when the component is absent.
            if stored_recovery_offset % page_size:
                raise BootImageError("empty recovery_dtbo has a non-aligned offset")

    if header_version >= 2:
        dtb_size = u32(data, 1648)
        dtb_addr = u64(data, 1652)
        dtb_offset = (
            recovery_dtbo_offset + align(recovery_dtbo_size, page_size)
            if recovery_dtbo_size
            else second_offset + align(second_size, page_size)
        )
        if dtb_size:
            add_component("dtb", dtb_offset, dtb_size)

    # A non-empty component must not overlap any other parsed component.
    ordered = sorted(
        (
            (name, item["offset"], item["end"])
            for name, item in components.items() if item["size"]
        ),
        key=lambda component: component[1],
    )
    for previous, current in zip(ordered, ordered[1:]):
        if current[1] < previous[2]:
            raise BootImageError(
                f"components {previous[0]} and {current[0]} overlap"
            )

    return {
        "format": "android-boot-image",
        "file_size": len(data),
        "header_version": header_version,
        "header_size": declared_header_size,
        "page_size": page_size,
        "os_version_raw": f"0x{os_version:08x}",
        "board_name": name,
        "cmdline": cmdline,
        "load_addresses": {
            "kernel": f"0x{kernel_addr:x}",
            "ramdisk": f"0x{ramdisk_addr:x}",
            "second": f"0x{second_addr:x}",
            "tags": f"0x{tags_addr:x}",
            "dtb": f"0x{dtb_addr:x}" if header_version >= 2 else None,
        },
        "components": components,
        "trailing_bytes": len(data) - max(
            (item["end"] for item in components.values()), default=page_size
        ),
        "notes": [
            "Offsets are parsed from the supplied file; this does not prove bootloader acceptance.",
            "A parsed DTB is not necessarily the final DTB after bootloader fixups or overlay selection.",
            "Header versions 3 and 4 use a different format and are not supported by this utility.",
        ],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path, help="Android boot image to inspect")
    parser.add_argument("--output", type=Path, help="write JSON report to this path")
    args = parser.parse_args(argv)

    try:
        report = inspect_boot_image(args.image.read_bytes())
    except (OSError, BootImageError) as exc:
        print(f"bootimg_inspect: error: {exc}", file=sys.stderr)
        return 2

    rendered = json.dumps(report, indent=2, sort_keys=True)
    if args.output:
        args.output.write_text(rendered + "\n", encoding="utf-8")
    else:
        print(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
