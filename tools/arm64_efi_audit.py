#!/usr/bin/env python3
"""Read-only inspection of an ARM64 Linux Image's EFI PE/COFF header.

Accepts either an uncompressed arm64 Image or a legacy Android boot image
(v0-v2) whose kernel payload is gzip-compressed or already uncompressed.
This tool never writes to the input image, modifies firmware, or boots it.
"""
from __future__ import annotations

import argparse
import gzip
import json
import struct
import sys
from pathlib import Path
from typing import Any

from tools.bootimg_inspect import BootImageError, inspect_boot_image

ARM64_IMAGE_MAGIC = b"ARM\x64"
DOS_MAGIC = b"MZ"
PE_MAGIC = b"PE\0\0"
IMAGE_FILE_MACHINE_ARM64 = 0xAA64
PE32_PLUS_MAGIC = 0x020B
EFI_APPLICATION_SUBSYSTEM = 10


class ImageAuditError(ValueError):
    """Raised when an ARM64 Image or PE/COFF header is malformed."""


def read_u16(data: bytes, offset: int) -> int:
    if offset < 0 or offset + 2 > len(data):
        raise ImageAuditError(f"16-bit field outside image at 0x{offset:x}")
    return struct.unpack_from("<H", data, offset)[0]


def read_u32(data: bytes, offset: int) -> int:
    if offset < 0 or offset + 4 > len(data):
        raise ImageAuditError(f"32-bit field outside image at 0x{offset:x}")
    return struct.unpack_from("<I", data, offset)[0]


def extract_kernel_image(data: bytes) -> tuple[bytes, dict[str, Any]]:
    """Extract/decompress the kernel component from a legacy boot image."""
    try:
        report = inspect_boot_image(data)
    except BootImageError as exc:
        raise ImageAuditError(str(exc)) from exc

    component = report["components"]["kernel"]
    payload = data[component["offset"]:component["end"]]
    if payload.startswith(b"\x1f\x8b"):
        try:
            image = gzip.decompress(payload)
        except (OSError, EOFError) as exc:
            raise ImageAuditError(f"kernel gzip stream is invalid: {exc}") from exc
        compression = "gzip"
    else:
        image = payload
        compression = "none"

    return image, {
        "boot_header_version": report["header_version"],
        "boot_page_size": report["page_size"],
        "kernel_component_offset": component["offset"],
        "kernel_component_size": component["size"],
        "kernel_compression": compression,
        "uncompressed_kernel_size": len(image),
    }


def audit_arm64_image(image: bytes) -> dict[str, Any]:
    """Validate the arm64 Image magic and parse its PE32+ EFI header."""
    if len(image) < 64 or image[56:60] != ARM64_IMAGE_MAGIC:
        raise ImageAuditError("missing ARM64 Linux Image magic at offset 0x38")
    if image[:2] != DOS_MAGIC:
        raise ImageAuditError("missing DOS MZ signature; EFI PE/COFF header not found")

    pe_offset = read_u32(image, 0x3C)
    if pe_offset < 64 or pe_offset + 24 > len(image):
        raise ImageAuditError("PE header offset is outside the kernel image")
    if image[pe_offset:pe_offset + 4] != PE_MAGIC:
        raise ImageAuditError("invalid PE signature")

    file_header = pe_offset + 4
    machine = read_u16(image, file_header)
    section_count = read_u16(image, file_header + 2)
    timestamp = read_u32(image, file_header + 4)
    optional_size = read_u16(image, file_header + 16)
    characteristics = read_u16(image, file_header + 18)
    if machine != IMAGE_FILE_MACHINE_ARM64:
        raise ImageAuditError(f"PE machine is 0x{machine:04x}, not ARM64 0xaa64")
    if section_count == 0 or section_count > 96:
        raise ImageAuditError(f"implausible PE section count: {section_count}")

    optional = file_header + 20
    optional_end = optional + optional_size
    if optional_size < 70 or optional_end > len(image):
        raise ImageAuditError("PE optional header is truncated or too small")
    optional_magic = read_u16(image, optional)
    if optional_magic != PE32_PLUS_MAGIC:
        raise ImageAuditError(f"optional header is 0x{optional_magic:04x}, not PE32+")

    entry_point = read_u32(image, optional + 16)
    image_base = struct.unpack_from("<Q", image, optional + 24)[0]
    section_alignment = read_u32(image, optional + 32)
    file_alignment = read_u32(image, optional + 36)
    size_of_image = read_u32(image, optional + 56)
    size_of_headers = read_u32(image, optional + 60)
    subsystem = read_u16(image, optional + 68)
    if not section_alignment or section_alignment & (section_alignment - 1):
        raise ImageAuditError("PE section alignment is not a power of two")
    if not file_alignment or file_alignment & (file_alignment - 1):
        raise ImageAuditError("PE file alignment is not a power of two")
    if size_of_headers > len(image) or size_of_image == 0:
        raise ImageAuditError("PE image/header size is invalid")
    if entry_point >= size_of_image:
        raise ImageAuditError("PE entry point lies outside SizeOfImage")

    section_table = optional_end
    if section_table + section_count * 40 > len(image):
        raise ImageAuditError("PE section table is truncated")

    sections = []
    highest_virtual_end = 0
    for index in range(section_count):
        offset = section_table + index * 40
        name = image[offset:offset + 8].split(b"\0", 1)[0].decode("ascii", "replace")
        virtual_size, virtual_address, raw_size, raw_pointer = struct.unpack_from(
            "<IIII", image, offset + 8
        )
        flags = read_u32(image, offset + 36)
        if raw_size and raw_pointer + raw_size > len(image):
            raise ImageAuditError(f"section {name!r} raw data exceeds image bounds")
        highest_virtual_end = max(
            highest_virtual_end, virtual_address + max(virtual_size, raw_size)
        )
        sections.append({
            "name": name,
            "virtual_size": virtual_size,
            "virtual_address": f"0x{virtual_address:x}",
            "raw_size": raw_size,
            "raw_pointer": f"0x{raw_pointer:x}",
            "characteristics": f"0x{flags:08x}",
        })

    if highest_virtual_end > size_of_image:
        raise ImageAuditError("PE sections extend beyond SizeOfImage")

    return {
        "format": "ARM64 Linux Image / PE32+",
        "image_size": len(image),
        "linux_image_magic": image[56:60].decode("ascii"),
        "dos_signature": image[:2].decode("ascii"),
        "pe_signature": "PE\\0\\0",
        "pe_offset": f"0x{pe_offset:x}",
        "machine": f"0x{machine:04x}",
        "machine_name": "ARM64",
        "section_count": section_count,
        "timestamp": timestamp,
        "file_characteristics": f"0x{characteristics:04x}",
        "optional_header_magic": f"0x{optional_magic:04x}",
        "optional_header": "PE32+",
        "entry_point_rva": f"0x{entry_point:x}",
        "image_base": f"0x{image_base:x}",
        "section_alignment": f"0x{section_alignment:x}",
        "file_alignment": f"0x{file_alignment:x}",
        "size_of_image": f"0x{size_of_image:x}",
        "size_of_headers": f"0x{size_of_headers:x}",
        "subsystem": subsystem,
        "subsystem_name": "EFI Application" if subsystem == EFI_APPLICATION_SUBSYSTEM else "other",
        "is_efi_application": subsystem == EFI_APPLICATION_SUBSYSTEM,
        "sections": sections,
        "notes": [
            "A valid ARM64 PE/COFF EFI application image does not prove that the device firmware implements UEFI.",
            "A kernel extracted from Android boot.img may be compressed and may need a final device tree supplied through UEFI.",
            "This audit does not load or execute the image.",
        ],
    }


def inspect_input(data: bytes) -> dict[str, Any]:
    if data.startswith(b"ANDROID!"):
        image, boot_metadata = extract_kernel_image(data)
        result = audit_arm64_image(image)
        result["source"] = boot_metadata
    else:
        result = audit_arm64_image(data)
        result["source"] = {"input_format": "raw-kernel-image"}
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path, help="Android boot.img or uncompressed arm64 Image")
    parser.add_argument("-o", "--output", type=Path, help="write JSON output")
    args = parser.parse_args(argv)
    try:
        report = inspect_input(args.image.read_bytes())
    except (OSError, ImageAuditError) as exc:
        print(f"arm64_efi_audit: error: {exc}", file=sys.stderr)
        return 2
    rendered = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if args.output:
        args.output.write_text(rendered, encoding="utf-8")
    else:
        sys.stdout.write(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
