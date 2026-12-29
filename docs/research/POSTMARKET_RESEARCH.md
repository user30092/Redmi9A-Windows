# Redmi 9A Linux-port and firmware research

**Research date:** 2026-12-29  
**Target codename:** dandelion  
**Scope:** public research repositories; no device was connected or modified during this research.

## Executive result

A public, device-specific PostmarketOS research attempt exists for Redmi 9A. It contains a device package, a downstream ARM64 Linux kernel package, a kernel configuration and notes about the Android boot image. However, its own README explicitly reports that the kernel does not boot on the device and that the author could not obtain a kernel log. The repository's last recorded commit is from 2023-09-02. It is a research reference, not a working Linux port and not a working Windows/UEFI foundation.

The key result: there is concrete device-specific source material to study, but no demonstrated successful handoff from the vendor bootloader to a custom kernel, much less to UEFI or Windows Boot Manager.

## Sources inspected

1. [SheatNoisette/postmarket_redmi_9a](https://github.com/SheatNoisette/postmarket_redmi_9a) — README, SPECS.md, PMBOOTSTRAP.md, device package and kernel package metadata.
   - Inspected HEAD: df4da966000c9459a9e4bd51546a75d308263c67.
   - HEAD commit date: 2023-09-02.
2. [SheatNoisette/linux-xiaomi-dandelion](https://github.com/SheatNoisette/linux-xiaomi-dandelion) — downstream kernel mirror.
   - Branch: dandelion-q-oss.
   - Kernel source revision: 8974b9164af90d94603900b229264ae879a83a83.
   - Revision commit is Xiaomi's 2021-02-04 Android Q kernel change for Redmi 9A / Redmi 9C / POCO C3.
   - GitHub currently marks this mirror repository archived; its metadata reports its last push in 2023.
3. [dandelion-dev/android_device_xiaomi_dandelion-1](https://github.com/dandelion-dev/android_device_xiaomi_dandelion-1) — Android device tree. Useful as a source of Android configuration and proprietary component names, not as Windows driver support.
4. [TianoCore EDK II AArch64 platform documentation](https://www.tianocore.org/tianocore-wiki.github.io/platforms-packages/core-packages/armplatformpkg_aarch64.html) — build/run example for Arm FVP platforms. It does not provide a Redmi 9A platform port.

## What the PostmarketOS repository establishes

### Kernel package

The package metadata identifies:
- Kernel package version: 4.9.190.
- Target architecture: AArch64.
- Source branch/revision: dandelion-q-oss / 8974b9164af90d94603900b229264ae879a83a83.
- Kernel configuration: config-xiaomi-dandelion.aarch64.
- The source revision is an Android Q downstream kernel change, not a modern mainline kernel.

The checked-in configuration contains:
- CONFIG_ARM64=y.
- CONFIG_MACH_MT6765=y.
- CONFIG_BUILD_ARM64_APPENDED_DTB_IMAGE=y.
- CONFIG_BUILD_ARM64_DTB_OVERLAY_IMAGE=y.
- CONFIG_EFI is not set.

The last point is important: this kernel configuration is not evidence of EFI/UEFI support. AArch64 kernel support does not make the vendor bootloader UEFI-capable.

The package carries downstream build patches. One patch adds a dummy firmware file for an FT8006S SPI touchscreen driver. A dummy firmware patch must not be interpreted as proof that the real touchscreen is initialized correctly.

### Device package and boot image notes

The device package describes an AArch64 device and gives Android boot-image parameters. Its deviceinfo file sets:
- page size: 2048 bytes;
- boot image header version: 0;
- kernel offset: 0x00008000;
- ramdisk offset: 0x11a88000;
- base: 0x40078000;
- command line: bootopt=64S3,32N2,64N2 buildvariant=user.

The separate SPECS.md document describes a captured boot image as Android boot image header version 2, page size 2048, with a separate DTB. These two sources disagree about the header version and DTB handling. Do not select either set of values for the target phone without reading its own boot image and matching the values to its exact firmware.

The research README says the custom kernel was built but would not boot: the bootloader did not load the kernel image correctly, and the author could not obtain a kernel log. The README explicitly warns not to flash the PostmarketOS build because the device was not booting.

### Hardware identity caveat

The researcher's SPECS.md identifies the tested phone as EU model M2006C3LG, codename dandelion, with 2 GB RAM and 32 GB eMMC. The target project's exact model number and board revision have not yet been collected from the user's handset. Shared codename and SoC family are not enough to assume identical display, touch, PMIC, memory layout, bootloader or partition geometry.

That document reports a MediaTek MT6762G Helio G25, eight Cortex-A53 cores, PowerVR GE8320, 2 GB LPDDR3 and 32 GB eMMC. Treat these as a useful reference profile, not as measurements from the target handset.

## Boot-chain conclusions

Supported by the inspected sources:
- The Android firmware uses a MediaTek boot chain and Android boot-image packaging.
- The reference device has distinct GPT partitions including lk, lk2, boot, recovery, dtbo and many vendor/secure partitions.
- The PostmarketOS experiment attempted to boot a custom Android-style kernel image through the existing device boot path and failed.
- The public experiment does not demonstrate a UEFI implementation or a successful custom-kernel boot.

Not established:
- The exact boot ROM / preloader / LK handoff sequence for the user's firmware.
- Whether the unlocked bootloader permits a custom first- or second-stage payload.
- A usable UART/debug path on the target handset.
- A complete, tested recovery procedure for the target handset.
- Any EDK2 platform port for this board.
- Windows Boot Manager or Windows kernel startup.

Terminology caution: the third-party SPECS.md calls a dumped file lk.bin the “preloader”, while the same document's GPT listing separately contains an lk partition. Do not copy this naming as a verified stage map. The actual binary headers, partition metadata and boot logs must resolve the stage identities.

## Additional kernel-tree inspection

The referenced source tree contains an ARM64 device-tree source at `arch/arm64/boot/dts/mediatek/dandelion.dts` and a matching `arch/arm64/configs/dandelion_defconfig`. The DTS includes common MediaTek configuration, touchscreen definitions and a dandelion-specific custom DTSI. The visible dandelion DTS also defines a Goodix SPI fingerprint node; this is a source-tree declaration and does not prove that the target handset has that hardware.

The dandelion defconfig provides useful component leads, but it is a broad vendor kernel configuration and must not be mistaken for proof that every enabled driver is wired to the target board. Notable configuration symbols include:
- PMIC: MT6357 family support.
- Charger: BQ2560X support.
- Serial console: 8250 / MT6577 UART driver, with two UARTs configured.
- Display: MediaTek LCM and framebuffer stack.
- Touchscreen: Himax HX83102, FTS and Novatek NT36xxx SPI driver families are enabled in the config.
- Storage: MediaTek eMMC/MSDC support.
- Connectivity: MediaTek combo Wi-Fi, Bluetooth and GPS support.
- USB: MediaTek USB host/device/OTG support.
- GPU: MediaTek GPU support with an RGX Rogue driver version string.

These are kernel configuration clues, not a Windows driver inventory. The actual panel/touch variant, exact peripheral wiring, firmware dependencies, and whether the corresponding Linux drivers work on the handset remain to be verified against its live device tree and hardware. In particular, do not assume the PowerVR driver in this old vendor kernel can be ported to Windows.

## Implications for the Windows project

1. Do not begin with Windows drivers. The first technical gate is a reliable, observable custom-kernel or firmware handoff on the exact board.
2. Do not assume EDK2 is a drop-in build. TianoCore's published ArmPlatformPkg instructions demonstrate reference FVP platforms, not MTK6762G phone hardware. A real port needs board-specific initialization, memory map, interrupt controller, timer, console, storage and boot-services integration.
3. Do not reuse Linux drivers as Windows drivers. Linux source is useful for discovering register maps, buses, panel/controller identifiers and power sequencing, but Windows requires its own driver implementation or an existing compatible driver.
4. Do not import the reference partition map. It belongs to the researcher's M2006C3LG firmware snapshot. The target handset's own GPT and firmware must be read and backed up before any write.
5. Keep the stock firmware intact. The upstream experiment itself failed to boot and warns against flashing. No destructive operation is justified by the current evidence.

## Next engineering tasks

- Obtain the target handset's exact model number, board/device-tree model, bootloader version and kernel build using read-only Android properties.
- Capture the target's own boot image metadata and DTB identity; compare against the third-party v0/v2 discrepancy.
- Identify the exact vendor kernel source release matching the installed MIUI firmware, rather than assuming the Android Q 4.9.190 source is binary-compatible with the current Android 11 firmware.
- Inspect the dandelion kernel source for actual serial console, boot mode, memory reservation, storage and display initialization paths.
- Determine whether the device's current bootloader has a documented and recoverable way to launch a diagnostic payload. Do not experiment with boot-critical writes until recovery is proven.
- Only after a custom kernel can produce observable boot logs should we make an EDK2 feasibility prototype.

## Status

| Item | Status |
|---|---|
| Device-specific Linux research repository found | Confirmed |
| Downstream AArch64 kernel source/config found | Confirmed |
| Kernel configuration has EFI enabled | No |
| Reference custom Linux kernel boots | No; upstream author reports failure |
| Exact target model/board matched to reference phone | Not yet |
| Target boot image header verified | Not yet |
| UEFI/EDK2 port for dandelion | Not found |
| Windows Boot Manager handoff | Not demonstrated |
| Windows 10 ARM64 boot | Not demonstrated |

This report records research evidence only. It is not a flashing guide.
