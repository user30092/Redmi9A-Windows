#!/usr/bin/env python3
"""Register the standalone SD-card GRUB EFI application in the platform BDS."""
from __future__ import annotations

import argparse
from pathlib import Path
import re
import sys

GRUB_PATH = r"\\EFI\\BOOT\\BOOTAA64.EFI"


def patch_bds(platform_bm: Path) -> None:
    source = platform_bm.read_text(encoding="utf-8")
    include = "#include <Protocol/SimpleFileSystem.h>"
    if include not in source:
        anchor = "#include <Protocol/LoadedImage.h>"
        if anchor not in source:
            raise SystemExit(f"cannot find include insertion point in {platform_bm}")
        source = source.replace(anchor, anchor + "\n" + include, 1)

    helper = r'''
/*
 * Register GRUB from any UEFI-visible filesystem. The executable remains on
 * the SD card; it is deliberately not embedded in FVMAIN.
 */
STATIC
VOID
PlatformRegisterGrubFromSimpleFileSystems (
  VOID
  )
{
  EFI_STATUS                       Status;
  EFI_HANDLE                       *Handles;
  UINTN                            HandleCount;
  UINTN                            Index;

  Handles = NULL;
  HandleCount = 0;
  Status = gBS->LocateHandleBuffer (
                  ByProtocol,
                  &gEfiSimpleFileSystemProtocolGuid,
                  NULL,
                  &HandleCount,
                  &Handles
                  );
  if (EFI_ERROR (Status)) {
    DEBUG ((DEBUG_WARN, "GRUB: no UEFI filesystem handles: %r\\n", Status));
    return;
  }

  for (Index = 0; Index < HandleCount; ++Index) {
    EFI_SIMPLE_FILE_SYSTEM_PROTOCOL *FileSystem;
    EFI_FILE_PROTOCOL               *Root;
    EFI_FILE_PROTOCOL               *GrubFile;
    EFI_DEVICE_PATH_PROTOCOL        *DevicePath;

    Root = NULL;
    GrubFile = NULL;
    DevicePath = NULL;
    Status = gBS->HandleProtocol (
                    Handles[Index],
                    &gEfiSimpleFileSystemProtocolGuid,
                    (VOID **)&FileSystem
                    );
    if (EFI_ERROR (Status)) {
      continue;
    }

    Status = FileSystem->OpenVolume (FileSystem, &Root);
    if (EFI_ERROR (Status) || Root == NULL) {
      continue;
    }

    Status = Root->Open (
                     Root,
                     &GrubFile,
                     L"\\EFI\\BOOT\\BOOTAA64.EFI",
                     EFI_FILE_MODE_READ,
                     0
                     );
    if (!EFI_ERROR (Status) && GrubFile != NULL) {
      DevicePath = FileDevicePath (
                     Handles[Index],
                     L"\\EFI\\BOOT\\BOOTAA64.EFI"
                     );
      if (DevicePath != NULL) {
        PlatformRegisterBootOption (
          DevicePath,
          L"GRUB2 (SD)",
          LOAD_OPTION_ACTIVE
          );
        FreePool (DevicePath);
        DEBUG ((DEBUG_INFO, "GRUB: registered SD-card EFI application\\n"));
      }
      GrubFile->Close (GrubFile);
    }
    Root->Close (Root);
  }

  if (Handles != NULL) {
    FreePool (Handles);
  }
}
'''
    if "PlatformRegisterGrubFromSimpleFileSystems" not in source:
        marker = re.search(
            r"(?m)^STATIC\s+VOID\s+PlatformRegisterOptionsAndKeys\s*\(\s*VOID\s*\)\s*\{.*?^\}",
            source,
            re.DOTALL,
        )
        if marker is None:
            raise SystemExit(f"cannot locate PlatformRegisterOptionsAndKeys in {platform_bm}")
        replacement = helper + r'''
STATIC
VOID
PlatformRegisterOptionsAndKeys (
  VOID
  )
{
  PlatformRegisterFvBootOption (
    &gUefiShellFileGuid,
    L"UEFI Shell (recovery)",
    LOAD_OPTION_ACTIVE
    );
  PlatformRegisterGrubFromSimpleFileSystems ();
}'''
        source = source[:marker.start()] + replacement + source[marker.end():]
    else:
        source = re.sub(
            r"(?m)^STATIC\s+VOID\s+PlatformRegisterOptionsAndKeys\s*\(\s*VOID\s*\)\s*\{.*?^\}",
            '''STATIC
VOID
PlatformRegisterOptionsAndKeys (
  VOID
  )
{
  PlatformRegisterFvBootOption (
    &gUefiShellFileGuid,
    L"UEFI Shell (recovery)",
    LOAD_OPTION_ACTIVE
    );
  PlatformRegisterGrubFromSimpleFileSystems ();
}''',
            source,
            count=1,
            flags=re.DOTALL,
        )
    platform_bm.write_text(source, encoding="utf-8")



def remove_grub_fv_registration(edk2: Path) -> None:
    """GRUB is a removable-media EFI app, never an EDK2 FV module."""
    dsc_candidates = list(edk2.glob("MT6765Pkg/**/*.dsc")) + list(edk2.glob("DandelionPkg/**/*.dsc"))
    for dsc in dsc_candidates:
        lines = dsc.read_text(encoding="utf-8").splitlines(keepends=True)
        kept = [line for line in lines if "Grub2App.inf" not in line]
        if len(kept) != len(lines):
            dsc.write_text("".join(kept), encoding="utf-8")

    for fdf in edk2.glob("MT6765Pkg/**/*.fdf"):
        lines = fdf.read_text(encoding="utf-8").splitlines(keepends=True)
        kept = []
        skipping_grub_file_block = False
        for line in lines:
            upper = line.strip().upper()
            if not skipping_grub_file_block and upper.startswith("FILE APPLICATION") and "GRUB2APP" in upper:
                skipping_grub_file_block = True
                if "}" in line:
                    skipping_grub_file_block = False
                continue
            if skipping_grub_file_block:
                if "}" in line:
                    skipping_grub_file_block = False
                continue
            if "Grub2App.inf" in line:
                continue
            kept.append(line)
        fdf.write_text("".join(kept), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--edk2", type=Path, required=True)
    args = parser.parse_args()
    edk2 = args.edk2.resolve()
    platform_bm = (
        edk2 / "MT6765Pkg" / "Library" /
        "PlatformBootManagerLib" / "PlatformBm.c"
    )
    if not platform_bm.is_file():
        raise SystemExit(f"platform boot manager source not found: {platform_bm}")
    patch_bds(platform_bm)
    remove_grub_fv_registration(edk2)
    print(
        "GRUB is configured as a standalone SD-card EFI application; "
        "BDS registers \\EFI\\BOOT\\BOOTAA64.EFI on each UEFI filesystem."
    )
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"GRUB integration failed: {exc}", file=sys.stderr)
        raise SystemExit(2)
