# Native EDK2 EFI application discovery

## Design

The Dandelion platform uses the EDK2 Boot Device Selection (BDS) layer as its
native boot manager. It does not require GRUB or the UEFI Shell.

During platform boot-option registration, the integration enumerates every
handle exposing `EFI_SIMPLE_FILE_SYSTEM_PROTOCOL`. This covers every
filesystem that the platform's DXE drivers have successfully exposed at that
point: for example, FAT partitions on the microSD card or USB storage, and
other supported filesystems. It does not magically discover raw devices whose
controller, partition, or filesystem drivers have not bound successfully.

Each filesystem is traversed recursively with hard limits:

- maximum directory depth: 8;
- maximum directories visited across the scan: 512;
- maximum registered candidates: 48;
- maximum candidate path: 511 UTF-16 characters.

Only files with an `.efi` extension are considered. Before registration, the
scanner checks the DOS/PE signature, PE signature, AArch64 machine type
(`0xAA64`), PE32+ optional-header magic (`0x20B`), and EFI application
subsystem (10). This is a structural filter, not a cryptographic signature
check and not proof that the application will run successfully.

## Names and ordering

The filename and path are used to produce a human-readable UEFI Boot#### name:

| Recognized filename | Boot option description | Initial priority |
|---|---|---:|
| `bootmgfw.efi` | Windows Boot Manager | 0 |
| `grubaa64.efi`, `grub.efi` | GRUB2 | 2 |
| `BOOTAA64.EFI` | UEFI removable-media loader | 2 |
| Other valid `.efi` files | UEFI application: filename | 3 |

Windows Boot Manager is inserted first in BootOrder on first discovery; other
valid applications remain available as additional boot options. Existing
matching Boot#### entries are reused rather than recreated. Existing firmware
NVRAM state may therefore retain an earlier order and should be inspected
during device testing.

The description is a useful label inferred from the filename. It is not read
from a standardized PE/COFF product-name field: PE version resources are
optional and are not a reliable universal source of UEFI application identity.
A filename can be misleading, so the PE architecture and subsystem checks are
performed independently.

## Boot flow

1. Platform BDS connects available devices.
2. The discovery pass enumerates all Simple File System handles.
3. EFI applications are found, structurally validated, named, and registered
   as normal UEFI Boot#### options.
4. EDK2's standard Boot Manager applies BootOrder and timeout policy.
5. Windows Boot Manager, when selected, takes over the Windows boot process.

The UEFI Shell application and its explicit firmware-volume registration are
removed from the platform build. This is intentional for the current design;
there is no Shell fallback menu.

## Boundaries and limitations

- "All filesystems" means all filesystems visible through
  `EFI_SIMPLE_FILE_SYSTEM_PROTOCOL` when discovery runs. The scanner cannot
  access unsupported filesystems or uninitialized controllers.
- The current implementation does not parse GPT partition labels, Windows BCD,
  PE version resources, or embedded vendor metadata.
- It does not authenticate EFI binaries. Secure Boot policy, if enabled, is
  handled by the normal UEFI image-loading path.
- Structural validation does not guarantee successful `LoadImage()` or
  `StartImage()`; firmware protocol dependencies and device access still
  matter.
- A 48-entry cap and traversal limits prevent unbounded scans on large or
  malformed volumes. Very deep or very large directory trees may be truncated.
- Registering an application does not prove that the corresponding physical
  medium is bootable. Hardware testing must verify SD/MMC enumeration, FAT
  access, BootOrder persistence, and successful image execution on the phone.
- The implementation currently discovers applications during BDS registration;
  removable media inserted after that pass will not appear until a later boot
  or a future rescan feature is added.

## Validation

The project CI runs host-side tests for the integration patcher and then builds
the actual AArch64 EDK2 platform against the pinned source baseline. The build
also checks the produced FV and Android boot-image structure.

A successful CI build proves that the patched platform compiles and packages.
It does not prove that the Redmi 9A initializes its SD controller or launches
Windows on hardware.
