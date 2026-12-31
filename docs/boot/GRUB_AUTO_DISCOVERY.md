# GRUB2 ARM64 integration and automatic EFI discovery

## Build output

CI builds a standalone AArch64 UEFI GRUB executable using Ubuntu's
`grub-efi-arm64-bin` package. `tools/build_grub_sd.sh` validates the PE/COFF
architecture with `grub-file --is-arm64-efi`.

The generated SD-card tree is:

```text
EFI/
├── BOOT/
│   └── BOOTAA64.EFI
└── Redmi9A/
    ├── grubaa64.efi
    └── grub.cfg
SHA256SUMS
```

The standalone executable embeds the project GRUB configuration and required
modules. It does not need a separate GRUB installation at runtime. The
standard AArch64 removable-media fallback path is provided for UEFI firmware
that scans FAT-formatted removable media.

## Menu behavior

The menu probes UEFI-visible filesystems for:

- `/EFI/Microsoft/Boot/bootmgfw.efi` — Windows Boot Manager (ARM64);
- `/EFI/TOOLS/Shell.efi` — common UEFI Shell location;
- `/shellaa64.efi` — alternate UEFI Shell location.

It deliberately does not chainload `/EFI/BOOT/BOOTAA64.EFI`, because that
file is GRUB itself and would recurse. Arbitrary IMG/ISO files are not treated
as EFI applications.

## Build and validation

CI installs `grub-efi-arm64-bin`, checks config syntax with
`grub-script-check`, builds the standalone executable, and validates its
architecture with `grub-file`. The output is uploaded in the
`dandelion-uefi-research-image` artifact under `grub-sd/`.

Local build:

```sh
sudo apt-get install grub-common grub-efi-arm64-bin
OUT_DIR="$PWD/out/dandelion" bash tools/build_grub_sd.sh
```

## Firmware integration

The EDK2 workflow builds the standalone ARM64 GRUB payload before the Dandelion
firmware. The integration script reads `FLASH_DEFINITION` from the exact
platform DSC and edits that active FDF's `FV.FvMain` section. It removes any stale registration of
`DandelionPkg/Grub2App/Grub2App.inf` from the DSC's `[Components.common]`
section and adds `INF RuleOverride = BINARY
DandelionPkg/Grub2App/Grub2App.inf` to the active FV. The INF declares
`Grub2.efi` as an AArch64 PE32 binary. This explicitly selects the platform's
`UEFI_APPLICATION.BINARY` rule from `CommonFdf.fdf.inc`. A normal application
rule expects a build-produced `$(INF_OUTPUT)/Grub2App.efi`; that is not our
externally-built GRUB payload and must not be selected. The binary INF is
included directly from the FDF rather than being treated as a source-built
DSC component. The script also
patches platform BDS registration so GRUB is sorted ahead of the recovery
Shell.

The Shell remains a separate firmware boot option. After GenFds completes,
`tools/grub_fv_audit.py` checks that the GRUB FFS GUID exists in the generated
inner `FVMAIN.Fv` and that the staged PE/COFF image targets AArch64. The build
script archives the exact FDF selected by `FLASH_DEFINITION` (not a guessed
path) so the artifact can be compared with the FV contents. CI uploads the
inner FV, GRUB EFI binary, and machine-readable audit report with the research
boot image. This FDF registration order is the
intended first-boot order; existing persistent BootOrder variables may require
additional handling and must be checked on the actual device.

This is a build-time integration, not yet a hardware-verified boot result.
The current fork's emulated variable store and BootOrder behavior must be
checked on the handset. A stale pre-existing BootOrder can still affect which
option runs first. The SD controller and filesystem must also be exposed to
GRUB by EDK2 before external Windows EFI files can be discovered.

## References

- GNU GRUB manual: https://www.gnu.org/software/grub/manual/grub/grub.html
- UEFI removable-media fallback filename for AArch64: `EFI/BOOT/BOOTAA64.EFI`.
