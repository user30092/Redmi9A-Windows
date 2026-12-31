# Porting ajejdsn/edk2-blossom to Redmi 9A

## Imported base

The platform source is pinned as a Git submodule:

- Repository: https://github.com/ajejdsn/edk2-blossom
- Pinned commit: `22589253695b6edf607075151a96d2af1bddf924`
- Upstream README explicitly names Redmi 9A / dandelion (2 GiB) as its main target.
- The fork reports reaching the UEFI Shell on its target, but also documents broken interrupts and a single-core configuration.

This is a pinned source dependency, not a claim that the fork has been independently verified on this handset or that its existing image is safe to boot.

## Dandelion profile

`DandelionPkg/Devices/dandelion.dsc` is a target-named platform descriptor derived from the fork's `MT6765Pkg/Devices/blossom.dsc`.

| Setting | Initial value | Basis / status |
|---|---:|---|
| DRAM base | `0x40000000` | Fork's 2 GiB dandelion map |
| DRAM size | `0x80000000` | 2 GiB physical profile; Android reports about 1.77 GiB usable |
| UEFI FD base | `0x50000000` | Fork's reserved UEFI FD range |
| UEFI FD size | `0x01000000` | Fork FDF declares a 16 MiB FD |
| framebuffer | `0x7EC50000` | Fork dandelion profile; runtime panel allocation still needs confirmation |
| display mode | 720 x 1600 x 32 | Fork profile; stride 2944 bytes |
| MSDC0 | `0x11230000` | Fork's MT6765 driver profile |
| CPU exposure | 1 core | Deliberate upstream limitation while interrupts/SMP remain broken |
| timer IRQs | 29 / 30 / 27 / 26 | Fork's dandelion descriptor |

The uploaded stock boot image's embedded base DTB declares only 512 MiB, while the running Android kernel reports `MemTotal=1856708 kB`. The fork's 2 GiB map is therefore a stronger candidate than the stale static DTB node, but it is not a substitute for the final post-LK memory map. Reserved ranges must still be checked against this exact firmware.

## BootShim and firmware-volume sizing

The fork's FDF declares a 16 MiB firmware device at `0x50000000`. The dandelion build must therefore use a 16 MiB BootShim copy length, not blindly reuse the fork helper's historical 2 MiB argument.

The image build is expected to fail if the generated FD is not exactly 16 MiB. The BootShim source retains the Linux ARM64 Image-compatible header and adds data-cache clean plus instruction-cache invalidation before branching to the copied FV.

## Known limitations inherited from upstream

- GIC/interrupt handling is documented as broken or incomplete.
- SMP is intentionally disabled; only one core is described to PEI and ACPI.
- MSDC0 is documented as working in 8-bit SDR mode, not DDR/HS200.
- SimpleFB and display behavior are platform-specific and not independently checked here.
- The upstream README's successful boot report is a maintainer report, not a test result for this repository's build.

## Build inputs and provenance

The initial reproducible image build uses the pinned fork's `blobs/dtb` and `blobs/initramfs` together with its MT6765 package. Before any device test, compare the fork DTB against the user's uploaded stock firmware DTB and verify that the bootloader, panel, memory reservations, and boot-image header parameters match.

EDK2 is pinned to `edk2-stable202302` (commit `f80f052277c88a67c55e107b550f504eeea947d3`). EDK2-platforms is pinned to commit `54306d023e7d610d326d103852bc6a45c803012e`.

## Safety and validation boundary

The build produces a research artifact only. It does not flash, erase, or modify handset partitions. A successful CI build proves source integration and image-container construction only; it does not prove LK acceptance, UEFI execution, display output, storage operation, or Windows compatibility. Do not treat the artifact as device-tested until the exact handset's recovery path and runtime memory map are independently established.
