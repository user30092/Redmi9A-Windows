#!/usr/bin/env python3
"""Stage GRUB in FVMAIN and register it as the first Dandelion UEFI boot option."""
from __future__ import annotations

import argparse
from pathlib import Path
import re
import sys

GRUB_INF = "DandelionPkg/Grub2App/Grub2App.inf"
GRUB_GUID = "6B4E2D9A-6D41-4F8E-9B72-4C8D2A9F6101"


def patch_fdf(fdf: Path) -> None:
    source = fdf.read_text(encoding="utf-8")
    if GRUB_INF in source:
        return

    # GRUB must be a file in FVMAIN (the inner FV), not merely listed in the
    # DSC. The outer FVMAIN_COMPACT only wraps/compresses FVMAIN.
    section = re.compile(r"(?ms)^\[FV\.FvMain\]\s*$(.*?)(?=^\[FV\.|\Z)")
    match = section.search(source)
    if match is None:
        raise SystemExit(f"could not locate [FV.FvMain] in {fdf}")
    shell = "  INF ShellPkg/Application/Shell/Shell.inf"
    body = match.group(1)
    if body.count(shell) != 1:
        raise SystemExit(f"expected exactly one Shell INF in [FV.FvMain] of {fdf}")
    patched_body = body.replace(shell, shell + "\n  INF " + GRUB_INF, 1)
    source = source[:match.start(1)] + patched_body + source[match.end(1):]
    fdf.write_text(source, encoding="utf-8")


def patch_bds(platform_bm: Path) -> None:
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
    if count != 1:
        raise SystemExit(f"could not locate PlatformRegisterOptionsAndKeys in {platform_bm}")

    append_call = "EfiBootManagerAddLoadOptionVariable (&NewOption, MAX_UINTN);"
    if append_call in updated:
        updated, append_count = updated.replace(
            append_call,
            "EfiBootManagerAddLoadOptionVariable (&NewOption, 0);",
            1,
        ), 1
    elif "EfiBootManagerAddLoadOptionVariable (&NewOption, 0);" in updated:
        append_count = 1  # already patched; keep the operation idempotent
    else:
        append_count = 0
    if append_count != 1:
        raise SystemExit(f"could not locate boot-option insertion point in {platform_bm}")
    platform_bm.write_text(updated, encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--edk2", type=Path, required=True)
    args = parser.parse_args()

    fdf = args.edk2 / "MT6765Pkg" / "MT6765Pkg.fdf"
    platform_bm = (
        args.edk2 / "MT6765Pkg" / "Library" /
        "PlatformBootManagerLib" / "PlatformBm.c"
    )
    if not fdf.is_file():
        raise SystemExit(f"firmware description file not found: {fdf}")
    if not platform_bm.is_file():
        raise SystemExit(f"platform boot manager source not found: {platform_bm}")

    patch_fdf(fdf)
    patch_bds(platform_bm)
    print(f"GRUB staged in FVMAIN ({GRUB_INF}) and registered ahead of recovery Shell.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"GRUB integration failed: {exc}", file=sys.stderr)
        raise SystemExit(2)
