#!/usr/bin/env python3
"""Static safety/consistency audit for the Redmi9A GRUB configuration."""
from __future__ import annotations
import argparse
from pathlib import Path
import re
import sys

REQUIRED = (
    'if [ "$grub_platform" != "efi" ]; then',
    "insmod chain",
    "insmod search_fs_file",
    "search --no-floppy --file --set=windows_device /EFI/Microsoft/Boot/bootmgfw.efi",
    "chainloader /EFI/Microsoft/Boot/bootmgfw.efi",
    'menuentry "UEFI Shell - EFI/TOOLS/Shell.efi"',
    'menuentry "No known EFI loader found"',
    'menuentry "Restart phone"',
)

def audit_config(text: str) -> list[str]:
    errors: list[str] = []
    for token in REQUIRED:
        if token not in text:
            errors.append(f"missing required GRUB directive: {token}")
    if "--efidisk-only" in text:
        errors.append("EFI-disk-only search could exclude removable/block devices")
    if "BOOTAA64.EFI" in text and "chainloader /EFI/BOOT/BOOTAA64.EFI" in text:
        errors.append("must not chainload the GRUB removable-media entry point (recursive boot)")
    for line_number, line in enumerate(text.splitlines(), start=1):
        stripped = line.strip()
        if stripped.startswith("chainloader "):
            target = stripped.split(None, 1)[1].strip().lower()
            if target.endswith((".img", ".iso", ".bin")):
                errors.append(f"line {line_number}: raw image files must not be passed to chainloader")
    if not re.search(r"set\s+timeout\s*=\s*\d+", text):
        errors.append("missing numeric menu timeout")
    return errors

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config", type=Path)
    args = parser.parse_args()
    try:
        text = args.config.read_text(encoding="utf-8")
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    errors = audit_config(text)
    if errors:
        for error in errors:
            print(f"FAIL: {error}", file=sys.stderr)
        return 1
    print(f"GRUB configuration audit passed: {args.config}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
