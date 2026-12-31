#!/usr/bin/env python3
"""Read-only validator for an uncompressed BootShim + firmware payload blob."""
from __future__ import annotations

import argparse
import json
import struct
import sys
from pathlib import Path
from typing import Any


class BootShimError(ValueError):
    """Raised when a shim/payload blob violates the expected layout."""


def audit_blob(data: bytes, shim_size: int) -> dict[str, Any]:
    if len(data) < 0x40:
        raise BootShimError("blob is shorter than the 64-byte ARM64 Image header")
    if shim_size < 0x40 or shim_size > len(data):
        raise BootShimError("shim_size is outside the supplied blob")

    text_offset = struct.unpack_from("<Q", data, 0x08)[0]
    image_size = struct.unpack_from("<Q", data, 0x10)[0]
    magic = data[0x38:0x3C]

    if magic != b"ARM\x64":
        raise BootShimError("missing ARM64 Image magic at offset 0x38")
    if text_offset == 0:
        raise BootShimError("text_offset must not be zero")
    if image_size == 0:
        raise BootShimError("image_size must not be zero")
    if image_size & 0xF:
        raise BootShimError("image_size must be a multiple of 16")
    if shim_size + image_size > len(data):
        raise BootShimError(
            f"payload is truncated: need {image_size} bytes after shim, "
            f"have {len(data) - shim_size}"
        )

    return {
        "format": "arm64-image-compatible-bootshim-payload",
        "file_size": len(data),
        "shim_size": shim_size,
        "payload_offset": shim_size,
        "payload_size": image_size,
        "payload_available": len(data) - shim_size,
        "destination_address": f"0x{text_offset:x}",
        "magic": magic.decode("ascii", errors="replace"),
        "checks": {
            "header_magic": True,
            "nonzero_destination": True,
            "nonzero_payload_size": True,
            "copy_loop_alignment": True,
            "payload_bounds": True,
        },
        "limitations": [
            "The appended bytes are not parsed as an EFI firmware volume.",
            "The destination is not checked against the target runtime memory map.",
            "This does not establish LK acceptance or hardware bootability.",
            "Do not treat a successful audit as authorization to execute or flash the blob.",
        ],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("blob", type=Path, help="uncompressed shim followed by payload")
    parser.add_argument("--shim-size", required=True,
                        type=lambda value: int(value, 0),
                        help="payload offset in bytes (decimal or 0x-prefixed)")
    parser.add_argument("--output", type=Path, help="write JSON report")
    args = parser.parse_args(argv)

    try:
        report = audit_blob(args.blob.read_bytes(), args.shim_size)
    except (OSError, BootShimError) as exc:
        print(f"bootshim_audit: error: {exc}", file=sys.stderr)
        return 2

    rendered = json.dumps(report, indent=2, sort_keys=True)
    if args.output:
        args.output.write_text(rendered + "\n", encoding="utf-8")
    else:
        print(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
