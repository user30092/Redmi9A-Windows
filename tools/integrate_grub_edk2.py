#!/usr/bin/env python3
"""Stage GRUB in the platform's active FV and register it with platform BDS."""
from __future__ import annotations

import argparse
from pathlib import Path
import re
import sys

GRUB_INF = "DandelionPkg/Grub2App/Grub2App.inf"
GRUB_GUID = "6B4E2D9A-6D41-4F8E-9B72-4C8D2A9F6101"


def resolve_active_fdf(edk2: Path) -> Path:
    """Resolve FLASH_DEFINITION from the actual platform DSC used by the build."""
    dsc = edk2 / "MT6765Pkg" / "Devices" / "dandelion.dsc"
    if not dsc.is_file():
        raise SystemExit(f"platform DSC not found: {dsc}")
    source = dsc.read_text(encoding="utf-8")
    match = re.search(
        r"(?mi)^\s*FLASH_DEFINITION\s*=\s*([^#\r\n]+)",
        source,
    )
    if match is None:
        raise SystemExit(f"FLASH_DEFINITION not found in {dsc}")
    relative = Path(match.group(1).strip().replace("\\", "/"))
    if relative.is_absolute() or ".." in relative.parts:
        raise SystemExit(f"unsafe FLASH_DEFINITION path in {dsc}: {relative}")
    fdf = edk2 / relative
    if not fdf.is_file():
        raise SystemExit(f"active FDF not found: {fdf}")
    return fdf


def patch_fdf(fdf: Path) -> None:
    source = fdf.read_text(encoding="utf-8")
    section = re.compile(r"(?ms)^\[FV\.FvMain\]\s*$(.*?)(?=^\[FV\.|\Z)")
    match = section.search(source)
    if match is None:
        raise SystemExit(f"could not locate [FV.FvMain] in active FDF {fdf}")

    body = match.group(1)
    entries = re.findall(r"(?m)^\s*INF\s+([^\s#]+)", body)
    if GRUB_INF not in entries:
        shell = "ShellPkg/Application/Shell/Shell.inf"
        if entries.count(shell) != 1:
            raise SystemExit(
                f"expected exactly one Shell INF in [FV.FvMain] of {fdf}"
            )
        shell_line = re.search(
            r"(?m)^[ \t]*INF[ \t]+ShellPkg/Application/Shell/Shell\.inf[^\r\n]*",
            body,
        )
        if shell_line is None:
            raise SystemExit(f"could not locate Shell INF line in {fdf}")
        insert_at = shell_line.end()
        body = body[:insert_at] + "\n  INF " + GRUB_INF + body[insert_at:]
        source = source[:match.start(1)] + body + source[match.end(1):]
        fdf.write_text(source, encoding="utf-8")

    # Re-read and assert that the active FV, not a similarly named unused FDF,
    # contains exactly one GRUB application entry.
    verified = fdf.read_text(encoding="utf-8")
    active = section.search(verified)
    if active is None:
        raise SystemExit(f"[FV.FvMain] disappeared while patching {fdf}")
    count = re.findall(r"(?m)^\s*INF\s+([^\s#]+)", active.group(1)).count(GRUB_INF)
    if count != 1:
        raise SystemExit(f"expected one GRUB INF in active [FV.FvMain], found {count}")


def patch_bds(platform_bm: Path) -> None:
    source = platform_bm.read_text(encoding="utf-8")
    if "#include <Library/BaseLib.h>" not in source:
        source = source.replace("#include <Library/BootLogoLib.h>", "#include <Library/BaseLib.h>\\n#include <Library/BootLogoLib.h>", 1)
    old = re.compile(
        r"STATIC\s+VOID\s+PlatformRegisterOptionsAndKeys\s*\(\s*VOID\s*\)\s*"
        r"\{.*?\n\}",
        re.DOTALL,
    )
    new = (
        "STATIC\nINTN\nEFIAPI\nCompareDandelionBootOptions (\n"
        "  IN CONST VOID *Buffer1,\n"
        "  IN CONST VOID *Buffer2\n"
        "  )\n"
        "{\n"
        "  CONST EFI_BOOT_MANAGER_LOAD_OPTION *Option1 = Buffer1;\n"
        "  CONST EFI_BOOT_MANAGER_LOAD_OPTION *Option2 = Buffer2;\n"
        "  INTN Rank1 = 2;\n"
        "  INTN Rank2 = 2;\n"
        "  if (Option1->Description != NULL) {\n"
        "    if (StrCmp (Option1->Description, L\"GRUB2 Boot Menu\\") == 0) Rank1 = 0;\n"
        "    else if (StrCmp (Option1->Description, L\"UEFI Shell (recovery)\\") == 0) Rank1 = 1;\n"
        "  }\n"
        "  if (Option2->Description != NULL) {\n"
        "    if (StrCmp (Option2->Description, L\"GRUB2 Boot Menu\\") == 0) Rank2 = 0;\n"
        "    else if (StrCmp (Option2->Description, L\"UEFI Shell (recovery)\\") == 0) Rank2 = 1;\n"
        "  }\n"
        "  if (Rank1 != Rank2) return Rank1 - Rank2;\n"
        "  if (Option1->OptionNumber < Option2->OptionNumber) return -1;\n"
        "  if (Option1->OptionNumber > Option2->OptionNumber) return 1;\n"
        "  return 0;\n"
        "}\n\n"
        "STATIC\nVOID\nPlatformRegisterOptionsAndKeys (\n  VOID\n  )\n"
        "{\n"
        "  EFI_GUID Grub2FileGuid = {\n"
        "    0x6B4E2D9A, 0x6D41, 0x4F8E,\n"
        "    { 0x9B, 0x72, 0x4C, 0x8D, 0x2A, 0x9F, 0x61, 0x01 }\n"
        "  };\n"
        "  PlatformRegisterFvBootOption (\n"
        "    &gUefiShellFileGuid,\n"
        "    L\"UEFI Shell (recovery)\\",\n"
        "    LOAD_OPTION_ACTIVE\n"
        "    );\n"
        "  PlatformRegisterFvBootOption (\n"
        "    &Grub2FileGuid,\n"
        "    L\"GRUB2 Boot Menu\\",\n"
        "    LOAD_OPTION_ACTIVE\n"
        "    );\n"
        "  // Rebuild BootOrder so GRUB is first even if a stale variable existed.\n"
        "  EfiBootManagerSortLoadOptionVariable (\n"
        "    LoadOptionTypeBoot,\n"
        "    CompareDandelionBootOptions\n"
        "    );\n"
        "}"
    )
    updated, count = old.subn(new, source, count=1)
    if count != 1:
        if (
            "CompareDandelionBootOptions" not in source
            or "GRUB2 Boot Menu" not in source
            or "EfiBootManagerSortLoadOptionVariable" not in source
        ):
            raise SystemExit(
                f"could not locate PlatformRegisterOptionsAndKeys in {platform_bm}"
            )
        updated = source

    platform_bm.write_text(updated, encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--edk2", type=Path, required=True)
    args = parser.parse_args()
    edk2 = args.edk2.resolve()

    fdf = resolve_active_fdf(edk2)
    platform_bm = (
        edk2 / "MT6765Pkg" / "Library" /
        "PlatformBootManagerLib" / "PlatformBm.c"
    )
    if not platform_bm.is_file():
        raise SystemExit(f"platform boot manager source not found: {platform_bm}")

    patch_fdf(fdf)
    patch_bds(platform_bm)
    print(f"GRUB staged in active FV ({fdf}) and registered ahead of recovery Shell.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"GRUB integration failed: {exc}", file=sys.stderr)
        raise SystemExit(2)
