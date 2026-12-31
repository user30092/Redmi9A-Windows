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

## Current integration boundary

This creates a real standalone ARM64 GRUB binary and an SD-card directory
layout. It does not yet alter EDK2's persistent BootOrder or prove automatic
SD boot on the handset. Hardware validation must establish that EDK2
enumerates the SD controller as Block I/O, reads the card's partition/FAT
filesystem, and scans the removable-media fallback path. GRUB can only see
filesystems that EDK2 exposes and for which GRUB has a driver.

If firmware does not scan the SD fallback path, the next step is EDK2 BDS
boot-option integration, not another GRUB configuration workaround.

## References

- GNU GRUB manual: https://www.gnu.org/software/grub/manual/grub/grub.html
- UEFI removable-media fallback filename for AArch64: `EFI/BOOT/BOOTAA64.EFI`.
