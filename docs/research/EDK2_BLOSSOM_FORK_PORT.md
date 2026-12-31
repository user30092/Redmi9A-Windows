# Porting ajejdsn/edk2-blossom to Redmi 9A

## Hardware-confirmed reference

The user has reported that the upstream release asset
[boot-uefi.img v07](https://github.com/ajejdsn/edk2-blossom/releases/tag/v07)
boots successfully on their Redmi 9A. This is a hardware-confirmed upstream
reference, not proof that this repository's independently rebuilt image works.

The v07 release metadata identifies the asset as 8,110,080 bytes with SHA-256
`38f929b1baccf62402048df5993cfa01f0c583c8eb3448472db64af506ed3fe6`.
The release notes state that FVMAIN was resized to 16 MiB and that the image
requires the proper ramdisk (the author used the one from alpican).

The submodule is pinned to the exact v07 tag commit:
`a0d24b50ebe5353ccd1c97fae2411b3daf3c51d6`.

## Dandelion platform profile

`DandelionPkg/Devices/dandelion.dsc` is a target-named descriptor based on
the fork's `MT6765Pkg/Devices/blossom.dsc`.

| Setting | Value | Evidence / status |
|---|---:|---|
| DRAM base | `0x40000000` | Fork's 2 GiB dandelion profile |
| DRAM size | `0x80000000` | Fork profile; Android reports about 1.77 GiB usable |
| UEFI FD base | `0x50000000` | Fork's FDF |
| UEFI FD container | `0x01000000` (16 MiB) | Fork's FDF and v07 release notes |
| BootShim copy window | `0x00200000` (2 MiB) | Fork's v07 `build_bootshim.sh` |
| framebuffer | `0x7EC50000` | Fork's dandelion profile; exact runtime allocation still needs verification |
| display mode | 720 x 1600 x 32 | Fork profile; stride 2944 bytes |
| MSDC0 | `0x11230000` | Fork's MT6765 driver profile |
| CPU exposure | 1 core | Deliberate upstream limitation while interrupts/SMP remain broken |
| timer IRQs | 29 / 30 / 27 / 26 | Fork's dandelion descriptor |

The 16 MiB FD container and 2 MiB BootShim copy window are distinct upstream
settings. The builder checks the FD size independently and passes the 2 MiB
window to BootShim, matching the v07 helper script. Do not silently conflate
these values.

## v07 boot-image packaging

The upstream v07 build sequence is:

- concatenate `BootShim.bin` and `MT6765PKG_UEFI.fd`;
- GZIP the concatenated payload;
- place the GZIP stream in Android boot-image `kernel`;
- include `blobs/initramfs` as `ramdisk`;
- include `blobs/dtb` as `dtb`;
- use Android boot header version 2 and the upstream load/offset parameters.

The release author explicitly reports that the image did not start without the
proper ramdisk. The project build now preserves both GZIP packaging and the
matching ramdisk instead of treating either as optional.

## Known limitations inherited from upstream

- GIC/interrupt handling is documented as broken or incomplete.
- SMP is intentionally disabled; only one core is described to PEI and ACPI.
- MSDC0 is documented as working in 8-bit SDR mode, not DDR/HS200.
- SDMMC/MSDC1 is marked untested by upstream; microSD boot/storage is therefore
  not a current capability claim.
- Touchscreen support is not complete.
- The upstream README reports UEFI Shell and Windows/Tiny11 ARM64 installer
  launch, but those reports do not establish a stable Windows installation.

## Build inputs and provenance

The build consumes the exact v07 submodule revision's `blobs/dtb`,
`blobs/initramfs`, and MT6765 package. EDK2 is pinned to
`edk2-stable202302` (commit `f80f052277c88a67c55e107b550f504eeea947d3`).
EDK2-platforms is pinned to
`54306d023e7d610d326d103852bc6a45c803012e`.

## Validation boundary

A successful CI build proves source integration and image-container
construction only. It does not prove that this repository's rebuilt artifact
boots on the handset, nor that Windows Setup can access internal eMMC or that
Windows has working display, touch, interrupt, storage, power, audio, Wi-Fi,
Bluetooth, or GPU drivers. The upstream v07 image is the user's working
hardware reference; the new build must be treated as unverified until separately
validated. This project does not automate flashing or partition changes.
