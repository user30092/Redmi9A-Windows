#!/usr/bin/env python3
"""Patch the MT6765 platform BDS with bounded, architecture-aware EFI discovery."""
from __future__ import annotations

import argparse
from pathlib import Path
import re
import sys

try:
    from .integrate_dandelion_setup import integrate as integrate_dandelion_setup
except ImportError:
    from integrate_dandelion_setup import integrate as integrate_dandelion_setup

DISCOVERY_C = r'''
#include <Guid/FileInfo.h>
#include <Library/BaseMemoryLib.h>
#include <Library/MemoryAllocationLib.h>
#include <Protocol/SimpleFileSystem.h>

#define EFI_DISCOVERY_MAX_CANDIDATES  48
#define EFI_DISCOVERY_MAX_DEPTH       8
#define EFI_DISCOVERY_MAX_DIRECTORIES 512
#define EFI_DISCOVERY_PATH_CHARS      512
#define EFI_DISCOVERY_IO_SIZE         4096

typedef struct {
  EFI_HANDLE Handle;
  CHAR16     Path[EFI_DISCOVERY_PATH_CHARS];
  CHAR16     Description[128];
  UINTN      Priority;
} EFI_DISCOVERY_CANDIDATE;

STATIC EFI_DISCOVERY_CANDIDATE mEfiDiscoveryCandidates[EFI_DISCOVERY_MAX_CANDIDATES];
STATIC UINTN mEfiDiscoveryCandidateCount;
STATIC UINTN mEfiDiscoveryDirectoryCount;
STATIC UINTN mEfiDiscoveryVolumeCount;
STATIC UINTN mEfiDiscoveryOpenedVolumeCount;
STATIC UINTN mEfiDiscoveryFileEntryCount;
STATIC UINTN mEfiDiscoveryEfiFileCount;
STATIC UINTN mEfiDiscoveryValidApplicationCount;

STATIC
UINT16
DiscoveryRead16 (
  IN CONST UINT8 *Data
  )
{
  return (UINT16)(Data[0] | ((UINT16)Data[1] << 8));
}

STATIC
UINT32
DiscoveryRead32 (
  IN CONST UINT8 *Data
  )
{
  return (UINT32)Data[0] |
         ((UINT32)Data[1] << 8) |
         ((UINT32)Data[2] << 16) |
         ((UINT32)Data[3] << 24);
}

/*
 * Accept only PE32+ AArch64 EFI applications. A suffix of ".efi" alone is
 * not enough: this prevents registering arbitrary data files or drivers as
 * executable boot applications.
 */
STATIC
BOOLEAN
DiscoveryIsArm64EfiApplication (
  IN EFI_FILE_PROTOCOL *File
  )
{
  EFI_STATUS Status;
  UINT8      Header[EFI_DISCOVERY_IO_SIZE];
  UINTN      ReadSize;
  UINT32     PeOffset;
  UINTN      OptionalOffset;
  UINT16     OptionalSize;

  Status = File->SetPosition (File, 0);
  if (EFI_ERROR (Status)) {
    return FALSE;
  }

  ReadSize = sizeof (Header);
  Status = File->Read (File, &ReadSize, Header);
  if (EFI_ERROR (Status) || ReadSize < 0x40) {
    return FALSE;
  }

  if (DiscoveryRead16 (Header) != 0x5A4D) {
    return FALSE;
  }

  PeOffset = DiscoveryRead32 (&Header[0x3C]);
  if ((PeOffset > ReadSize) || (ReadSize - PeOffset < 24)) {
    return FALSE;
  }

  if ((Header[PeOffset] != 'P') ||
      (Header[PeOffset + 1] != 'E') ||
      (Header[PeOffset + 2] != 0) ||
      (Header[PeOffset + 3] != 0)) {
    return FALSE;
  }

  if (DiscoveryRead16 (&Header[PeOffset + 4]) != 0xAA64) {
    return FALSE;
  }

  OptionalSize = DiscoveryRead16 (&Header[PeOffset + 20]);
  OptionalOffset = PeOffset + 24;
  if ((OptionalSize < 70) ||
      (OptionalOffset > ReadSize) ||
      (ReadSize - OptionalOffset < 70) ||
      (DiscoveryRead16 (&Header[OptionalOffset]) != 0x20B)) {
    return FALSE;
  }

  /* IMAGE_OPTIONAL_HEADER64.Subsystem == EFI_APPLICATION (10). */
  return (DiscoveryRead16 (&Header[OptionalOffset + 68]) == 10);
}

STATIC
CHAR16
DiscoveryToLower (
  IN CHAR16 Character
  )
{
  if ((Character >= L'A') && (Character <= L'Z')) {
    return (CHAR16)(Character - L'A' + L'a');
  }

  return Character;
}

STATIC
BOOLEAN
DiscoveryStringEqualInsensitive (
  IN CONST CHAR16 *Left,
  IN CONST CHAR16 *Right
  )
{
  while ((*Left != L'\0') && (*Right != L'\0')) {
    if (DiscoveryToLower (*Left) != DiscoveryToLower (*Right)) {
      return FALSE;
    }

    ++Left;
    ++Right;
  }

  return (*Left == L'\0') && (*Right == L'\0');
}

STATIC
BOOLEAN
DiscoveryHasEfiExtension (
  IN CONST CHAR16 *Name
  )
{
  UINTN Length;

  Length = StrLen (Name);
  return (Length >= 4) && (DiscoveryStringEqualInsensitive (&Name[Length - 4], L".efi"));
}

STATIC
VOID
DiscoveryDescribeCandidate (
  IN OUT EFI_DISCOVERY_CANDIDATE *Candidate,
  IN CONST CHAR16               *Path
  )
{
  CONST CHAR16 *BaseName;
  CONST CHAR16 *Scan;

  BaseName = Path;
  for (Scan = Path; *Scan != L'\0'; ++Scan) {
    if (*Scan == L'\\') {
      BaseName = Scan + 1;
    }
  }
  UnicodeSPrint (Candidate->Path, sizeof (Candidate->Path), L"%s", Path);

  if (DiscoveryStringEqualInsensitive (BaseName, L"bootmgfw.efi")) {
    UnicodeSPrint (Candidate->Description, sizeof (Candidate->Description),
                   L"Windows Boot Manager");
    Candidate->Priority = 0;
  } else if (DiscoveryStringEqualInsensitive (BaseName, L"grubaa64.efi") ||
             DiscoveryStringEqualInsensitive (BaseName, L"grub.efi")) {
    UnicodeSPrint (Candidate->Description, sizeof (Candidate->Description),
                   L"GRUB2");
    Candidate->Priority = 2;
  } else if (DiscoveryStringEqualInsensitive (BaseName, L"BOOTAA64.EFI")) {
    UnicodeSPrint (Candidate->Description, sizeof (Candidate->Description),
                   L"UEFI removable-media loader");
    Candidate->Priority = 2;
  } else {
    UnicodeSPrint (Candidate->Description, sizeof (Candidate->Description),
                   L"UEFI application: %s", BaseName);
    Candidate->Priority = 3;
  }
}

STATIC
VOID
DiscoveryAddCandidate (
  IN EFI_HANDLE     Handle,
  IN CONST CHAR16   *Path,
  IN EFI_FILE_PROTOCOL *File
  )
{
  EFI_DISCOVERY_CANDIDATE *Candidate;

  UINTN Index;

  for (Index = 0; Index < mEfiDiscoveryCandidateCount; ++Index) {
    if ((mEfiDiscoveryCandidates[Index].Handle == Handle) &&
        DiscoveryStringEqualInsensitive (mEfiDiscoveryCandidates[Index].Path, Path)) {
      return;
    }
  }

  if (mEfiDiscoveryCandidateCount >= EFI_DISCOVERY_MAX_CANDIDATES) {
    return;
  }

  if (!DiscoveryIsArm64EfiApplication (File)) {
    return;
  }

  ++mEfiDiscoveryValidApplicationCount;
  Candidate = &mEfiDiscoveryCandidates[mEfiDiscoveryCandidateCount++];
  ZeroMem (Candidate, sizeof (*Candidate));
  Candidate->Handle = Handle;
  DiscoveryDescribeCandidate (Candidate, Path);
  DEBUG ((DEBUG_INFO, "EFI discovery: %s (%s)\n",
          Candidate->Description, Candidate->Path));
}

STATIC
VOID
DiscoveryScanDirectory (
  IN EFI_HANDLE       Handle,
  IN EFI_FILE_PROTOCOL *Directory,
  IN CONST CHAR16     *DirectoryPath,
  IN UINTN            Depth
  )
{
  EFI_STATUS Status;
  VOID       *InfoBuffer;
  UINTN      InfoBufferSize;

  if ((Depth > EFI_DISCOVERY_MAX_DEPTH) ||
      (mEfiDiscoveryDirectoryCount++ >= EFI_DISCOVERY_MAX_DIRECTORIES)) {
    return;
  }

  InfoBufferSize = EFI_DISCOVERY_IO_SIZE;
  InfoBuffer = AllocateZeroPool (InfoBufferSize);
  if (InfoBuffer == NULL) {
    return;
  }

  Status = Directory->SetPosition (Directory, 0);
  if (EFI_ERROR (Status)) {
    FreePool (InfoBuffer);
    return;
  }

  for (;;) {
    EFI_FILE_INFO   *Info;
    EFI_FILE_PROTOCOL *Child;
    UINTN           ReadSize;
    CHAR16          ChildPath[EFI_DISCOVERY_PATH_CHARS];
    UINTN           PathLength;

    ReadSize = InfoBufferSize;
    Status = Directory->Read (Directory, &ReadSize, InfoBuffer);
    if (EFI_ERROR (Status) || (ReadSize == 0)) {
      break;
    }

    if (ReadSize < (OFFSET_OF (EFI_FILE_INFO, FileName) + sizeof (CHAR16))) {
      continue;
    }

    ++mEfiDiscoveryFileEntryCount;
    Info = (EFI_FILE_INFO *)InfoBuffer;
    if ((Info->FileName[0] == L'.') &&
        ((Info->FileName[1] == L'\0') ||
         ((Info->FileName[1] == L'.') && (Info->FileName[2] == L'\0')))) {
      continue;
    }

    if (DirectoryPath[0] == L'\0') {
      UnicodeSPrint (ChildPath, sizeof (ChildPath), L"\\%s", Info->FileName);
    } else {
      UnicodeSPrint (ChildPath, sizeof (ChildPath), L"%s\\%s",
                     DirectoryPath, Info->FileName);
    }

    PathLength = StrLen (ChildPath);
    if (PathLength >= EFI_DISCOVERY_PATH_CHARS - 1) {
      continue;
    }

    Child = NULL;
    Status = Directory->Open (
                          Directory,
                          &Child,
                          Info->FileName,
                          EFI_FILE_MODE_READ,
                          0
                          );
    if (EFI_ERROR (Status) || (Child == NULL)) {
      continue;
    }

    if ((Info->Attribute & EFI_FILE_DIRECTORY) != 0) {
      if (Depth < EFI_DISCOVERY_MAX_DEPTH) {
        DiscoveryScanDirectory (Handle, Child, ChildPath, Depth + 1);
      }
    } else if (DiscoveryHasEfiExtension (Info->FileName)) {
      ++mEfiDiscoveryEfiFileCount;
      DiscoveryAddCandidate (Handle, ChildPath, Child);
    }

    Child->Close (Child);
  }

  FreePool (InfoBuffer);
}

STATIC
VOID
DiscoveryScanKnownDirectory (
  IN EFI_HANDLE        Handle,
  IN EFI_FILE_PROTOCOL *Root,
  IN CONST CHAR16      *Path,
  IN UINTN             Depth
  )
{
  EFI_STATUS        Status;
  EFI_FILE_PROTOCOL *Directory;

  Directory = NULL;
  Status = Root->Open (Root, &Directory, (CHAR16 *)Path, EFI_FILE_MODE_READ, 0);
  if (EFI_ERROR (Status) || (Directory == NULL)) {
    DEBUG ((DEBUG_INFO, "EFI discovery: known path unavailable: %s (%r)\\n", Path, Status));
    return;
  }

  DEBUG ((DEBUG_INFO, "EFI discovery: scanning priority path %s\\n", Path));
  DiscoveryScanDirectory (Handle, Directory, Path, Depth);
  Directory->Close (Directory);
}

STATIC
VOID
DiscoveryRegisterCandidates (
  VOID
  )
{
  UINTN Index;
  UINTN Other;

  /* Windows first, then named alternate loaders, then other ARM64 EFI apps.
     Insert from the end at BootOrder index zero to preserve this ordering. */
  for (Index = 1; Index < mEfiDiscoveryCandidateCount; ++Index) {
    EFI_DISCOVERY_CANDIDATE Current;

    CopyMem (&Current, &mEfiDiscoveryCandidates[Index], sizeof (Current));
    Other = Index;
    while ((Other > 0) &&
           (mEfiDiscoveryCandidates[Other - 1].Priority > Current.Priority)) {
      CopyMem (&mEfiDiscoveryCandidates[Other],
               &mEfiDiscoveryCandidates[Other - 1],
               sizeof (Current));
      --Other;
    }
    CopyMem (&mEfiDiscoveryCandidates[Other], &Current, sizeof (Current));
  }

  for (Index = mEfiDiscoveryCandidateCount; Index > 0; --Index) {
    EFI_DEVICE_PATH_PROTOCOL *DevicePath;
    UINTN CandidateIndex;

    CandidateIndex = Index - 1;
    DevicePath = FileDevicePath (
                   mEfiDiscoveryCandidates[CandidateIndex].Handle,
                   mEfiDiscoveryCandidates[CandidateIndex].Path
                   );
    if (DevicePath == NULL) {
      continue;
    }

    PlatformRegisterBootOption (
      DevicePath,
      mEfiDiscoveryCandidates[CandidateIndex].Description,
      LOAD_OPTION_ACTIVE
      );
    FreePool (DevicePath);
  }
}

STATIC
UINTN
DiscoveryCountProtocolHandles (
  IN CONST EFI_GUID *ProtocolGuid
  )
{
  EFI_STATUS Status;
  EFI_HANDLE *Handles;
  UINTN Count;

  Handles = NULL;
  Count = 0;
  Status = gBS->LocateHandleBuffer (
                  ByProtocol,
                  (EFI_GUID *)ProtocolGuid,
                  NULL,
                  &Count,
                  &Handles
                  );
  if (EFI_ERROR (Status)) {
    return 0;
  }
  if (Handles != NULL) {
    FreePool (Handles);
  }
  return Count;
}

STATIC
VOID
PlatformRegisterDiscoveredEfiApplications (
  VOID
  )
{
  EFI_STATUS Status;
  EFI_HANDLE *Handles;
  UINTN      HandleCount;
  UINTN      Index;
  UINTN      BlockIoCount;
  UINTN      DiskIoCount;
  UINTN      MmcHostCount;

  mEfiDiscoveryCandidateCount = 0;
  mEfiDiscoveryDirectoryCount = 0;
  mEfiDiscoveryVolumeCount = 0;
  mEfiDiscoveryOpenedVolumeCount = 0;
  mEfiDiscoveryFileEntryCount = 0;
  mEfiDiscoveryEfiFileCount = 0;
  mEfiDiscoveryValidApplicationCount = 0;
  ZeroMem (mEfiDiscoveryCandidates, sizeof (mEfiDiscoveryCandidates));

  BlockIoCount = DiscoveryCountProtocolHandles (&gEfiBlockIoProtocolGuid);
  DiskIoCount = DiscoveryCountProtocolHandles (&gEfiDiskIoProtocolGuid);
  MmcHostCount = DiscoveryCountProtocolHandles (&gEmbeddedMmcHostProtocolGuid);
  Print (L"EFI devices: MmcHost=%u BlockIO=%u DiskIO=%u\n",
    (UINT32)MmcHostCount, (UINT32)BlockIoCount, (UINT32)DiskIoCount);

  Status = gBS->LocateHandleBuffer (
                  ByProtocol,
                  &gEfiSimpleFileSystemProtocolGuid,
                  NULL,
                  &HandleCount,
                  &Handles
                  );
  if (EFI_ERROR (Status)) {
    DEBUG ((DEBUG_WARN, "EFI discovery: no SimpleFileSystem handles: %r\n", Status));
    Print (L"EFI scan: no filesystem handles (%r)\n", Status);
    return;
  }

  mEfiDiscoveryVolumeCount = HandleCount;
  for (Index = 0; Index < HandleCount; ++Index) {
    EFI_SIMPLE_FILE_SYSTEM_PROTOCOL *FileSystem;
    EFI_FILE_PROTOCOL               *Root;

    Root = NULL;
    Status = gBS->HandleProtocol (
                    Handles[Index],
                    &gEfiSimpleFileSystemProtocolGuid,
                    (VOID **)&FileSystem
                    );
    if (EFI_ERROR (Status)) {
      continue;
    }

    Status = FileSystem->OpenVolume (FileSystem, &Root);
    if (EFI_ERROR (Status) || (Root == NULL)) {
      continue;
    }

    ++mEfiDiscoveryOpenedVolumeCount;

    // Check standard Windows/removable boot locations before a potentially
    // large directory tree can consume the bounded recursive-scan budget.
    DiscoveryScanKnownDirectory (Handles[Index], Root, L"\\EFI\\BOOT", 2);
    DiscoveryScanKnownDirectory (Handles[Index], Root, L"\\EFI\\Microsoft\\Boot", 3);
    DiscoveryScanDirectory (Handles[Index], Root, L"", 0);
    Root->Close (Root);
  }

  FreePool (Handles);

  DEBUG ((DEBUG_INFO,
    "EFI discovery: volumes=%u opened=%u entries=%u efi=%u valid=%u registered=%u\n",
    (UINT32)mEfiDiscoveryVolumeCount,
    (UINT32)mEfiDiscoveryOpenedVolumeCount,
    (UINT32)mEfiDiscoveryFileEntryCount,
    (UINT32)mEfiDiscoveryEfiFileCount,
    (UINT32)mEfiDiscoveryValidApplicationCount,
    (UINT32)mEfiDiscoveryCandidateCount));
  Print (L"EFI scan: FS=%u opened=%u entries=%u .efi=%u ARM64-apps=%u\n",
    (UINT32)mEfiDiscoveryVolumeCount,
    (UINT32)mEfiDiscoveryOpenedVolumeCount,
    (UINT32)mEfiDiscoveryFileEntryCount,
    (UINT32)mEfiDiscoveryEfiFileCount,
    (UINT32)mEfiDiscoveryValidApplicationCount);
  DiscoveryRegisterCandidates ();
}
'''


def patch_bds(platform_bm: Path) -> None:
    source = platform_bm.read_text(encoding="utf-8")
    includes = [
        "#include <Guid/FileInfo.h>",
        "#include <Library/BaseLib.h>",
        "#include <Protocol/SimpleFileSystem.h>",
        "#include <Protocol/BlockIo.h>",
        "#include <Protocol/DiskIo.h>",
        "#include <Protocol/MmcHost.h>",
    ]
    anchor = "#include <Protocol/DevicePath.h>"
    if anchor not in source:
        raise SystemExit(f"cannot find include insertion point in {platform_bm}")
    for include in includes:
        if include not in source:
            source = source.replace(anchor, anchor + "\n" + include, 1)

    if "PlatformRegisterDiscoveredEfiApplications" not in source:
        marker = re.search(
            r"(?m)^STATIC\s+VOID\s+PlatformRegisterOptionsAndKeys\s*"
            r"\(\s*VOID\s*\)\s*\{.*?^\}",
            source,
            re.DOTALL,
        )
        if marker is None:
            raise SystemExit(f"cannot locate PlatformRegisterOptionsAndKeys in {platform_bm}")
        replacement = DISCOVERY_C + r'''
STATIC
VOID
PlatformRegisterOptionsAndKeys (
  VOID
  )
{
  PlatformRegisterDiscoveredEfiApplications ();
}'''
        source = source[:marker.start()] + replacement + source[marker.end():]
    else:
        source = re.sub(
            r"(?m)^STATIC\s+VOID\s+PlatformRegisterOptionsAndKeys\s*"
            r"\(\s*VOID\s*\)\s*\{.*?^\}",
            '''STATIC
VOID
PlatformRegisterOptionsAndKeys (
  VOID
  )
{
  PlatformRegisterDiscoveredEfiApplications ();
}''',
            source,
            count=1,
            flags=re.DOTALL,
        )

    # Remove the old firmware-volume Shell registration helper and dependency.
    source = re.sub(
        r"(?m)^STATIC\s+INTN\s+PlatformRegisterFvBootOption\s*"
        r"\(.*?^\}\s*",
        "",
        source,
        count=1,
        flags=re.DOTALL,
    )
    source = source.replace("#include <Protocol/LoadedImage.h>\n", "")
    platform_bm.write_text(source, encoding="utf-8")

    # The injected code uses explicit memory and allocation library classes.
    inf = platform_bm.with_name("PlatformBootManagerLib.inf")
    inf_source = inf.read_text(encoding="utf-8")
    if "[LibraryClasses]" not in inf_source:
        raise SystemExit(f"missing [LibraryClasses] in {inf}")
    for library in ("BaseMemoryLib", "MemoryAllocationLib"):
        if re.search(rf"(?m)^\s*{library}\s*$", inf_source) is None:
            inf_source = inf_source.replace(
                "[LibraryClasses]",
                "[LibraryClasses]\n  " + library,
                1,
            )
    inf_source = inf_source.replace("  ShellPkg/ShellPkg.dec\n", "")
    if "EmbeddedPkg/EmbeddedPkg.dec" not in inf_source:
        inf_source = inf_source.replace(
            "[Packages]",
            "[Packages]\n  EmbeddedPkg/EmbeddedPkg.dec",
            1,
        )
    inf_source = inf_source.replace("  gUefiShellFileGuid\n", "")
    if "[Protocols]" not in inf_source:
        inf_source += "\n[Protocols]\n"
    for protocol in ("gEfiDiskIoProtocolGuid", "gEmbeddedMmcHostProtocolGuid"):
        if re.search(rf"(?m)^\s*{protocol}\s*$", inf_source) is None:
            inf_source = inf_source.replace(
                "[Protocols]",
                "[Protocols]\n  " + protocol,
                1,
            )
    inf.write_text(inf_source, encoding="utf-8")


def remove_legacy_grub_fv_registration(edk2: Path) -> None:
    """GRUB is discovered as a standalone EFI app, never embedded in FVMAIN."""
    for dsc in edk2.glob("MT6765Pkg/**/*.dsc"):
        lines = dsc.read_text(encoding="utf-8").splitlines(keepends=True)
        kept = [line for line in lines if "Grub2App.inf" not in line]
        if len(kept) != len(lines):
            dsc.write_text("".join(kept), encoding="utf-8")

    for fdf in edk2.glob("MT6765Pkg/**/*.fdf"):
        lines = fdf.read_text(encoding="utf-8").splitlines(keepends=True)
        kept = []
        skipping = False
        for line in lines:
            upper = line.strip().upper()
            if (not skipping and upper.startswith("FILE APPLICATION") and
                    ("GRUB2APP" in upper or
                     "6B4E2D9A-6D41-4F8E-9B72-4C8D2A9F6101" in upper)):
                skipping = True
                if "}" in line:
                    skipping = False
                continue
            if skipping:
                if "}" in line:
                    skipping = False
                continue
            if "Grub2App.inf" not in line:
                kept.append(line)
        if len(kept) != len(lines):
            fdf.write_text("".join(kept), encoding="utf-8")


def remove_uefi_shell_component(edk2: Path) -> None:
    """Do not put the UEFI Shell application in the firmware image."""
    for dsc in edk2.glob("MT6765Pkg/**/*.dsc"):
        lines = dsc.read_text(encoding="utf-8").splitlines(keepends=True)
        kept = []
        index = 0
        changed = False
        while index < len(lines):
            line = lines[index]
            if "ShellPkg/Application/Shell/Shell.inf" in line:
                changed = True
                depth = line.count("{") - line.count("}")
                index += 1
                while depth > 0 and index < len(lines):
                    depth += lines[index].count("{") - lines[index].count("}")
                    index += 1
                continue
            if "ShellPkg/DynamicCommand/TftpDynamicCommand/TftpDynamicCommand.inf" in line:
                changed = True
                index += 1
                continue
            kept.append(line)
            index += 1
        if changed:
            dsc.write_text("".join(kept), encoding="utf-8")

    for fdf in edk2.glob("MT6765Pkg/**/*.fdf"):
        lines = fdf.read_text(encoding="utf-8").splitlines(keepends=True)
        kept = [
            line for line in lines
            if "ShellPkg/Application/Shell/Shell.inf" not in line
            and "ShellPkg/DynamicCommand/TftpDynamicCommand/TftpDynamicCommand.inf" not in line
        ]
        if len(kept) != len(lines):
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
    remove_legacy_grub_fv_registration(edk2)
    remove_uefi_shell_component(edk2)
    integrate_dandelion_setup(edk2)
    print(
        "Installed bounded ARM64 EFI discovery: all connected SimpleFileSystem "
        "volumes, recursive .efi scan, PE32+ AArch64 EFI_APPLICATION validation, "
        "named Boot#### entries; UEFI Shell component excluded."
    )
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"EFI discovery integration failed: {exc}", file=sys.stderr)
        raise SystemExit(2)
