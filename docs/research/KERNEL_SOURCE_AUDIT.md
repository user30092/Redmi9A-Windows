# Dandelion kernel-source and firmware-version audit

Research snapshot: 2026-12-29

## Executive result

The target firmware reported by the maintainer is MIUI V12.5.7.0.RCDMIXM (Android 11, dandelion_global). Public firmware metadata identifies its running kernel as:

- Linux 4.19.127-perf
- build suffix: ga0b9294047ee
- build date: 2022-11-07
- compiler: Android Clang 11.0.1 / LLD
- build fingerprint: Redmi/dandelion_global/dandelion:11/RP1A.200720.011/V12.5.7.0.RCDMIXM:user/release-keys

This exact firmware/kernel pairing is documented by the firmware metadata page linked below. It is not the same kernel version as Xiaomi's publicly listed dandelion Q/Android 10 source branch.

**Critical conclusion:** the public Xiaomi `dandelion-q-oss` source inspected here is Linux 4.9.190, while the target Android 11 firmware uses Linux 4.19.127. Do not describe the 4.9.190 tree as the source for the installed 4.19.127 kernel.

## 1. Target firmware identity

| Field | Value | Evidence |
|---|---|---|
| Device codename | dandelion | Firmware fingerprint |
| Firmware | V12.5.7.0.RCDMIXM | Target firmware supplied by maintainer and public metadata |
| Android | 11 | Firmware metadata |
| Kernel | 4.19.127-perf | Firmware metadata |
| Kernel build suffix | ga0b9294047ee | Kernel version string |
| Build date | 2022-11-07 | Firmware metadata |
| Compiler | Clang 11.0.1 / LLD | Firmware metadata |
| Device type | Non-A/B | Separate dump metadata for V12.5.6.0; independently confirmed on target by fastboot slot-count=0 |

The V12.5.6.0.RCDMIXM public dump is a close predecessor, not the exact V12.5.7.0 package. Its README independently records Android 11, kernel 4.19.127, dandelion, and A/B Device: false. Treat it as corroborating family/version evidence only, not a byte-identical substitute for the target firmware.

## 2. Xiaomi-published kernel source branch

The public Xiaomi kernel source index lists `dandelion-q-oss` for Redmi 9C, POCO C3 and Redmi 9A under Android Q.

The inspected source mirror's top-level Makefile declares:

```make
VERSION = 4
PATCHLEVEL = 9
SUBLEVEL = 190
```

Therefore the published dandelion Q source branch is Linux 4.9.190. It is useful for MT6765 platform research and older Android 10-era implementation details, but it does not match the target Android 11 firmware's 4.19.127 kernel ABI or source revision.

A public GitHub issue opened on 2025-07-30 specifically reports that the Redmi 9A Android 11 / 4.19.127 source is missing from Xiaomi's public kernel repository, while the listed dandelion branch covers Android 10 / 4.9. The issue page remained open in the inspected snapshot. This is community-reported evidence, not an official Xiaomi statement.

## 3. Nearby firmware dump

The public `redmi-mt6765-dev/redmi_dandelion_dump` repository branch inspected is:

`dandelion-user-11-RP1A.200720.011-V12.5.6.0.RCDMIXM-release-keys`

Its README records:
- Platform: mt6765
- Codename: dandelion
- Android release: 11
- Kernel: 4.19.127
- Incremental: V12.5.6.0.RCDMIXM
- A/B Device: false

This is useful for comparing a nearby stock Android 11 build and identifying boot image / vendor artifacts. It must not be silently treated as the exact V12.5.7.0 target image.

## 4. Consequences for the existing DTB audit

The previously inspected public kernel DTS belongs to the 4.9.190 source line. Its findings (including the generic 512 MiB memory node and FPGA/no-LK display source) remain valid descriptions of that source tree, but they are **not yet proven to be the exact DTS used to build the target 4.19.127 kernel**.

Accordingly:
- retain the earlier DTB binary audit as a separate audit of the public Android device-tree candidate;
- do not claim that its source DTS is the exact source for the target stock kernel;
- do not use its memory, reserved-memory or display values as a dandelion UEFI platform map;
- prioritize extracting the exact target boot image / final DTB and comparing it with the V12.5.6.0 dump and the 4.9.190 source tree.

## 5. What can be reused, and what cannot

Potentially useful as reference material:
- SoC peripheral register descriptions, with exact SoC revision checks;
- MediaTek clock, pinctrl, interrupt and timer driver logic;
- MT6765 binding headers and register definitions;
- generic protocol knowledge and hardware initialization sequences;
- device-specific configuration clues from the Android 11 stock image and matching vendor blobs.

Not directly reusable as a Windows/UEFI driver:
- Linux platform drivers;
- Linux kernel memory-management assumptions;
- Linux device-tree reserved-memory allocation policy;
- Android init, HAL and vendor userspace components.

Any EDK2 driver must be implemented against UEFI protocols and verified on the target hardware. Linux source is evidence and a technical reference, not a drop-in driver package.

## 6. Required next evidence

1. Exact stock `boot.img` from V12.5.7.0.RCDMIXM, preserved read-only.
2. Extracted kernel image and embedded DTB, with hashes.
3. Exact stock `dtbo.img`, hash and overlay metadata.
4. Runtime kernel version from the target (`uname -a` or `/proc/version`) to confirm firmware metadata against the handset.
5. Final live device tree from the running target where available, including `/memory`, `/reserved-memory`, selected panel and touch compatibles.
6. Read-only RAM evidence from `/proc/iomem`, `/proc/meminfo` and kernel boot logs.

No experimental firmware was built or flashed during this audit.

## Sources

- Target firmware metadata, V12.5.7.0.RCDMIXM / kernel 4.19.127: https://xmfirmwareupdater.com/miui/dandelion/stable/V12.5.7.0.RCDMIXM/
- Xiaomi kernel source repository and branch index: https://github.com/MiCode/Xiaomi_Kernel_OpenSource
- Public issue reporting the missing Android 11 / 4.19.127 source: https://github.com/MiCode/Xiaomi_Kernel_OpenSource/issues/40275
- Inspected dandelion 4.9.190 kernel source mirror: https://github.com/redmi-mt6765-dev/android_kernel_xiaomi_dandelion/tree/dandelion-q-oss
- Nearby Android 11 V12.5.6.0 dump metadata: https://github.com/redmi-mt6765-dev/redmi_dandelion_dump/tree/dandelion-user-11-RP1A.200720.011-V12.5.6.0.RCDMIXM-release-keys
- Public dandelion Android device tree: https://github.com/dandelion-dev/android_device_xiaomi_dandelion-1

## 7. Corroboration from the uploaded stock kernel binary (2026-12-29)

The uploaded boot.img kernel banner matches the V12.5.7.0.RCDMIXM firmware metadata: Linux 4.19.127-perf-ga0b9294047ee, Clang 11.0.1 / LLD and the 2022-11-07 build timestamp. The kernel payload decompresses to a 36,102,656-byte ARM64 Image.

The decompressed Image contains:
- ARM64 Linux Image magic ARMd;
- MZ and PE signatures;
- PE machine 0xAA64 (ARM64);
- PE32+ optional header;
- subsystem 10 (EFI Application).

The kernel also contains an embedded gzip-compressed IKCONFIG. Extracting it from this uploaded binary yields a 152,340-byte configuration with SHA-256 51d6e0c956cae6eab6629982063f7afb58264d40a6e647eb48dad1780d4de181, matching the identifier in the release-linked config artifact. Its options include CONFIG_EFI_STUB=y, CONFIG_EFI=y, CONFIG_EFI_ARMSTUB=y, CONFIG_EFI_ARMSTUB_DTB_LOADER=y and CONFIG_EFI_PARAMS_FROM_FDT=y.

This provides direct evidence that the actual uploaded Linux kernel supports an EFI application entry point. It does not prove that stock LK implements UEFI or that it can invoke this entry point. See [the full stock-kernel audit](ANDROID11_STOCK_KERNEL_AUDIT.md).

A fresh branch search in the official MiCode/Xiaomi_Kernel_OpenSource repository for dandelion returned only dandelion-q-oss after pagination was exhausted. Its official Makefile identifies Linux 4.9.190. The public issue #40275 requesting the missing Android 11 / 4.19.127 source remained open in the 2026-12-29 snapshot. This branch search is a dated repository snapshot and should be repeated if Xiaomi publishes additional branches later.
