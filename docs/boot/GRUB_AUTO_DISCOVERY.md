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
modules. It does not need a separate GRUB installation at runtime.

## Firmware boot registration

GRUB is intentionally **not embedded in FVMAIN**. The build pipeline stages
`BOOTAA64.EFI` as a separate file on the SD-card payload. The EDK2 platform BDS
code enumerates handles exposing `EFI_SIMPLE_FILE_SYSTEM_PROTOCOL`, opens each
filesystem, checks for `\\EFI\\BOOT\\BOOTAA64.EFI`, and registers a normal
UEFI Boot#### option using a device-path file node. The option is labelled
`GRUB2 (SD)`. The UEFI Shell remains registered as `UEFI Shell (recovery)`.

This avoids dependence on GenFds binary-INF handling and avoids placing the
multi-megabyte GRUB image in the firmware volume. The boot option is created
only when the file is visible to EDK2 during BDS registration. The code checks
the file exists before adding the option; it does not claim that the SD card is
present if the controller or filesystem driver has failed to enumerate it.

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
`grub-script-check`, builds the standalone executable, validates its ARM64
PE32+ machine type and EFI application subsystem, and builds the EDK2 Android
boot image. The artifact includes the SD-card GRUB tree and the research boot
image. This static validation does not prove that the phone's SD controller is
initialized correctly or that the boot option executes on hardware.

Local GRUB build:

```sh
sudo apt-get install grub-common grub-efi-arm64-bin
OUT_DIR="$PWD/out/dandelion" bash tools/build_grub_sd.sh
```

## Limitations and first-boot checks

- The platform's BDS registration executes after `EfiBootManagerConnectAll()`.
  SD/MMC, partition and FAT drivers must have produced Simple File System
  handles by then.
- The file path is registered for every UEFI-visible filesystem containing the
  fallback EFI file. If multiple filesystems contain it, multiple equivalent
  options may be present.
- Persistent BootOrder variables can affect selection order; the user may need
  to select `GRUB2 (SD)` manually from the boot manager.
- GRUB must itself be able to access the Windows partition and its filesystem.
- Hardware boot of this new SD-file registration path remains unverified until
  tested on the Redmi 9A.

## References

- GNU GRUB manual: https://www.gnu.org/software/grub/manual/grub/grub.html
- UEFI removable-media fallback filename for AArch64: `EFI/BOOT/BOOTAA64.EFI`.
