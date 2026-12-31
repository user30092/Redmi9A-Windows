#!/usr/bin/env python3
"""Validate the uncompressed ARM64 Image-compatible BootShim payload."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

ARM64_IMAGE_MAGIC_OFFSET = 0x38
ARM64_IMAGE_MAGIC = b"ARM\x64"
GZIP_MAGIC = b"\x1f\x8b"


def audit(path: Path) -> list[str]:
    data = path.read_bytes()
    errors: list[str] = []
    if len(data) < ARM64_IMAGE_MAGIC_OFFSET + len(ARM64_IMAGE_MAGIC):
        return [f"payload too small for ARM64 Image header: {len(data)} bytes"]
    if data.startswith(GZIP_MAGIC):
        errors.append("payload is GZIP-compressed; LK would not see the ARM64 Image header")
    if data[ARM64_IMAGE_MAGIC_OFFSET:ARM64_IMAGE_MAGIC_OFFSET + 4] != ARM64_IMAGE_MAGIC:
        errors.append(
            f"ARM64 Image magic missing at offset 0x{ARM64_IMAGE_MAGIC_OFFSET:x}"
        )
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("payload", type=Path)
    args = parser.parse_args()
    errors = audit(args.payload)
    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        return 1
    print(f"ARM64 Image header visible at byte zero ({args.payload.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
