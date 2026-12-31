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
    relative = Path(match.group(1).strip().replace(chr(92), "/"))
    if relative.is_absolute() or ".." in relative.parts:
        raise SystemExit(f"unsafe FLASH_DEFINITION path in {dsc}: {relative}")
    fdf = edk2 / relative
    if not fdf.is_file():
        raise SystemExit(f"active FDF not found: {fdf}")
    return fdf


def patch_dsc(dsc: Path) -> None:
    """Declare the prebuilt GRUB INF in the active DSC Components section.

    EDK2 GenFds requires an INF referenced by an FV to also be present in the
    active platform DSC. The module is binary-only (UEFI_APP in [Binaries]),
    so it is not compiled from source, but it still must be declared here.
    """
    source = dsc.read_text(encoding="utf-8")
    component = re.compile(
        r"(?mis)^\[Components(?:\.common)?\][ \t]*\r?\n(.*?)(?=^\[|\Z)"
    )
    match = component.search(source)
    if match is None:
        source = source.rstrip() + f"\n\n[Components.common]\n  {GRUB_INF}\n"
    else:
        body = match.group(1)
        entries = re.findall(
            r"(?mi)^\s*" + re.escape(GRUB_INF) + r"\s*(?:#.*)?$",
            body,
        )
        if not entries:
            body = body.rstrip() + f"\n  {GRUB_INF}\n"
            source = source[:match.start(1)] + body + source[match.end(1):]
        elif len(entries) > 1:
            raise SystemExit(f"duplicate GRUB INF entries in DSC Components: {dsc}")
    dsc.write_text(source, encoding="utf-8")
    verified = dsc.read_text(encoding="utf-8")
    active = component.search(verified)
    if active is None or len(re.findall(
        r"(?mi)^\s*" + re.escape(GRUB_INF) + r"\s*(?:#.*)?$",
        active.group(1),
    )) != 1:
        raise SystemExit(f"expected exactly one GRUB INF in DSC Components: {dsc}")


def patch_fdf(fdf: Path) -> None:
    source = fdf.read_text(encoding="utf-8")
    section = re.compile(r"(?mis)^\[FV\.FVMAIN\][ \t]*\r?\n(.*?)(?=^\[FV\.|\Z)")
    match = section.search(source)
    if match is None:
        raise SystemExit(f"could not locate [FV.FvMain] in active FDF {fdf}")

    body = match.group(1)
    # GenFds resolves an INF entry through the active DSC [Components].
    # A hand-authored FILE/PE32 block was silently omitted from the FV.
    inf_line = re.compile(r"(?mi)^[ \t]*INF[ \t]+" + re.escape(GRUB_INF) + r"[ \t]*$")
    direct_file = re.compile(
        r"(?ms)^[ \t]*FILE[ \t]+APPLICATION[ \t]*=[ \t]*"
        + re.escape(GRUB_GUID)
        + r"[ \t]*\{.*?^[ \t]*\}[ \t]*$"
    )
    body = direct_file.sub("", body)
    if not inf_line.search(body):
        shell_line = re.search(
            r"(?mi)^[ \t]*INF[ \t]+ShellPkg/Application/Shell/Shell\.inf[^\r\n]*",
            body,
        )
        if shell_line is None:
            raise SystemExit(
                f"expected Shell INF or existing GRUB INF entry in [FV.FvMain] of {fdf}"
            )
        insert_at = shell_line.start()
        body = body[:insert_at] + f"  INF {GRUB_INF}\n" + body[insert_at:]

    source = source[:match.start(1)] + body + source[match.end(1):]
    fdf.write_text(source, encoding="utf-8")

    verified = fdf.read_text(encoding="utf-8")
    active = section.search(verified)
    if active is None:
        raise SystemExit(f"[FV.FvMain] disappeared while patching {fdf}")
    body = active.group(1)
    count = len(inf_line.findall(body))
    if count != 1 or direct_file.search(body):
        raise SystemExit(
            f"expected one GRUB INF entry in active [FV.FvMain], found {count}"
        )


def patch_bds(platform_bm: Path) -> None:
    source = platform_bm.read_text(encoding="utf-8")
    if "#include <Library/BaseLib.h>" not in source:
        source = source.replace("#include <Library/BootLogoLib.h>", "#include <Library/BaseLib.h>\n#include <Library/BootLogoLib.h>", 1)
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
        "    if (StrCmp (Option1->Description, L\"GRUB2 Boot Menu\") == 0) Rank1 = 0;\n"
        "    else if (StrCmp (Option1->Description, L\"UEFI Shell (recovery)\") == 0) Rank1 = 1;\n"
        "  }\n"
        "  if (Option2->Description != NULL) {\n"
        "    if (StrCmp (Option2->Description, L\"GRUB2 Boot Menu\") == 0) Rank2 = 0;\n"
        "    else if (StrCmp (Option2->Description, L\"UEFI Shell (recovery)\") == 0) Rank2 = 1;\n"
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
        "    L\"UEFI Shell (recovery)\",\n"
        "    LOAD_OPTION_ACTIVE\n"
        "    );\n"
        "  PlatformRegisterFvBootOption (\n"
        "    &Grub2FileGuid,\n"
        "    L\"GRUB2 Boot Menu\",\n"
        "    LOAD_OPTION_ACTIVE\n"
        "    );\n"
        "  // Rebuild BootOrder so GRUB is first even if a stale variable existed.\n"
        "  EfiBootManagerSortLoadOptionVariable (\n"
        "    LoadOptionTypeBoot,\n"
        "    CompareDandelionBootOptions\n"
        "    );\n"
        "}"
    )
    if (
        "CompareDandelionBootOptions" in source
        and "EfiBootManagerSortLoadOptionVariable" in source
        and "GRUB2 Boot Menu" in source
    ):
        updated = source
    else:
        updated, count = old.subn(new, source, count=1)
        if count != 1:
            raise SystemExit(
                f"could not locate PlatformRegisterOptionsAndKeys in {platform_bm}"
            )

    platform_bm.write_text(updated, encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--edk2", type=Path, required=True)
    args = parser.parse_args()
    edk2 = args.edk2.resolve()

    fdf = resolve_active_fdf(edk2)
    platform_dsc = edk2 / "MT6765Pkg" / "Devices" / "dandelion.dsc"
    grub_inf = edk2 / GRUB_INF
    grub_binary = edk2 / "DandelionPkg" / "Grub2App" / "Grub2.efi"
    if not grub_inf.is_file():
        raise SystemExit(f"GRUB metadata INF not found: {grub_inf}")
    inf_source = grub_inf.read_text(encoding="utf-8")
    guid_match = re.search(r"(?mi)^\s*FILE_GUID\s*=\s*([0-9A-F-]+)", inf_source)
    if guid_match is None or guid_match.group(1).upper() != GRUB_GUID:
        raise SystemExit(
            f"GRUB INF FILE_GUID must match {GRUB_GUID}: {grub_inf}"
        )
    if not grub_binary.is_file() or grub_binary.stat().st_size == 0:
        raise SystemExit(f"staged GRUB PE/COFF binary not found: {grub_binary}")
    platform_bm = (
        edk2 / "MT6765Pkg" / "Library" /
        "PlatformBootManagerLib" / "PlatformBm.c"
    )
    if not platform_bm.is_file():
        raise SystemExit(f"platform boot manager source not found: {platform_bm}")

    patch_dsc(platform_dsc)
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
