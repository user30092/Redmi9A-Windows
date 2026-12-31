#!/usr/bin/env python3
"""Stage the CI-built ARM64 GRUB binary and wire it into the Dandelion FV/BDS."""
from __future__ import annotations
import argparse
from pathlib import Path
import re
import shutil
import sys

GRUB_FILE_GUID = "6B4E2D9A-6D41-4F8E-9B72-4C8D2A9F6101"
SHELL_FILE_GUID = "7C04A583-9E3E-4F1C-AD65-E05268D0B4D1"

def replace_once(path: Path, pattern: str, replacement: str, label: str) -> None:
    data = path.read_text(encoding="utf-8")
    updated, count = re.subn(pattern, replacement, data, count=1, flags=re.MULTILINE | re.DOTALL)
    if count != 1:
        raise RuntimeError(f"{label}: expected exactly one patch point in {path}, found {count}")
    path.write_text(updated, encoding="utf-8")

def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--edk2", type=Path, required=True)
    parser.add_argument("--grub", type=Path, required=True)
    parser.add_argument("--package-inf", type=Path, required=True)
    args = parser.parse_args()
    if not args.grub.is_file() or args.grub.stat().st_size < 4096:
        raise SystemExit(f"missing or implausibly small GRUB EFI image: {args.grub}")

    package = args.edk2 / "DandelionPkg" / "Grub2App"
    package.mkdir(parents=True, exist_ok=True)
    shutil.copy2(args.package_inf, package / "Grub2App.inf")
    shutil.copy2(args.grub, package / "Grub2.efi")

    fdf = args.edk2 / "MT6765Pkg" / "MT6765Pkg.fdf"
    replace_once(
        fdf,
        r"(  INF ShellPkg/Application/Shell/Shell\.inf)",
        r"  INF DandelionPkg/Grub2App/Grub2App.inf\n\1",
        "FDF GRUB application insertion",
    )

    platform_bm = args.edk2 / "MT6765Pkg" / "Library" / "PlatformBootManagerLib" / "PlatformBm.c"
    source = platform_bm.read_text(encoding="utf-8")
    old = re.compile(
        r"STATIC\s+VOID\s+PlatformRegisterOptionsAndKeys\s*\(\s*VOID\s*\)\s*"
        r"\{.*?\n\}",
        re.DOTALL,
    )
    new = (
        "STATIC\nVOID\nPlatformRegisterOptionsAndKeys (\n  VOID\n  )\n"
        "{\n"
        "  EFI_GUID Grub2FileGuid = {\n"
        "    0x6B4E2D9A, 0x6D41, 0x4F8E,\n"
        "    { 0x9B, 0x72, 0x4C, 0x8D, 0x2A, 0x9F, 0x61, 0x01 }\n"
        "  };\n"
        "  // Insert Shell first, then GRUB at BootOrder position zero.\n"
        "  PlatformRegisterFvBootOption (\n"
        "    &gUefiShellFileGuid,\n"
        "    L\"UEFI Shell (recovery)\",\n"
        "    LOAD_OPTION_ACTIVE\n"
        "    );\n"
        "  PlatformRegisterFvBootOption (\n"
        "    &Grub2FileGuid,\n"
        "    L\"GRUB2 Boot Menu\",\n"
        "    LOAD_OPTION_ACTIVE\n"
        "    );\n"
        "}"
    )
    updated, count = old.subn(new, source, count=1)
    # Position zero prepends new FV entries. Register Shell first, then GRUB,
    # so GRUB becomes the first BootOrder entry without deleting recovery.
    updated = updated.replace(
        "EfiBootManagerAddLoadOptionVariable (&NewOption, MAX_UINTN);",
        "EfiBootManagerAddLoadOptionVariable (&NewOption, 0);",
        1,
    )
    if count != 1:
        raise SystemExit(f"could not locate PlatformRegisterOptionsAndKeys in {platform_bm}")
    platform_bm.write_text(updated, encoding="utf-8")
    print("GRUB staged in FV; Platform BDS registers GRUB before the recovery Shell.")
    return 0

if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"GRUB integration failed: {exc}", file=sys.stderr)
        raise SystemExit(2)
