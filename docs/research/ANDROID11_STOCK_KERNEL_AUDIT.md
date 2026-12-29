# Exact Android 11 stock kernel: EFI image and embedded Kconfig audit

**Research date:** 2026-12-29  
**Input:** the boot.img uploaded in this conversation. The work is read-only and does not execute the kernel or modify a device.

## Executive findings

The kernel payload in the uploaded Android boot image is a gzip-compressed ARM64 Linux Image. After decompression, the image contains a valid ARM64 PE32+ header with EFI Application subsystem. The kernel also contains a compressed IKCONFIG block. Its extracted configuration enables the Linux EFI stub.

This is strong evidence that the **stock Linux kernel binary was built with an EFI application entry point**. It is not evidence that the phone's stock LK bootloader implements UEFI Boot Services, nor that Windows can boot on the device.

A significant positive result is that the SHA-256 of the configuration extracted from the uploaded kernel is exactly:

51d6e0c956cae6eab6629982063f7afb58264d40a6e647eb48dad1780d4de181

This matches the identifier used by the kernel-config artifact linked from the firmware metadata page for V12.5.7.0.RCDMIXM. In addition, the Linux version banner embedded in the uploaded kernel matches the page's 4.19.127-perf build suffix, compiler and build timestamp.

## 1. ARM64 EFI PE/COFF image

The Android boot image declares a legacy header v2 and stores its kernel payload as gzip. The relevant component facts are:

| Field | Value |
|---|---:|
| Compressed kernel size | 13,075,583 bytes |
| Compressed kernel offset | 0x800 |
| Decompressed Image size | 36,102,656 bytes |
| Linux ARM64 Image magic | ARMd at offset 0x38 |
| DOS signature | MZ |
| PE signature offset | 0x40 |
| PE machine | 0xAA64 (ARM64) |
| Optional header | PE32+ (0x020B) |
| Subsystem | 10 (EFI Application) |
| Section count | 2 |
| Entry point RVA | 0x017A6F60 |
| SizeOfImage | 0x026EF000 |
| Section alignment | 0x1000 |
| File alignment | 0x200 |

Sections:

| Section | Virtual address | Virtual size | Raw offset | Raw size |
|---|---:|---:|---:|---:|
| .text | 0x1000 | 0x018B0000 | 0x1000 | 0x018B0000 |
| .data | 0x018B1000 | 0x00E3E000 | 0x018B1000 | 0x009BD200 |

The PE machine and subsystem fields were read from the actual decompressed bytes, not inferred from a Kconfig setting.

## 2. Embedded kernel configuration

The kernel contains exactly one IKCFG_ST marker and a matching IKCFG_ED terminator. The enclosed gzip stream decompresses to a Linux .config.

| Measurement | Result |
|---|---:|
| Extracted config size | 152,340 bytes |
| Parsed Kconfig symbols | 4,595 |
| SHA-256 | 51d6e0c956cae6eab6629982063f7afb58264d40a6e647eb48dad1780d4de181 |

The hash matches the identifier in the release-linked configuration artifact on the firmware metadata page. The config is embedded in the uploaded kernel itself, so the hardware-option findings below come from this binary rather than from the older Android Q 4.9 source tree.

### EFI and boot mode

| Option | Value |
|---|---|
| CONFIG_ARM64 | y |
| CONFIG_EFI_STUB | y |
| CONFIG_EFI | y |
| CONFIG_EFI_ARMSTUB | y |
| CONFIG_EFI_ARMSTUB_DTB_LOADER | y |
| CONFIG_EFI_PARAMS_FROM_FDT | y |
| CONFIG_EFI_RUNTIME_WRAPPERS | y |
| CONFIG_EFI_VARS | not set |
| CONFIG_ARM_PSCI_FW | y |
| CONFIG_CMDLINE_FROM_BOOTLOADER | y |

The Linux EFI Boot Stub documentation describes arm64 Image as a PE/COFF executable when CONFIG_EFI_STUB is enabled. The kernel can then be loaded as an EFI application by firmware that implements the required UEFI interfaces.

Interpretation:
- Positive: the exact stock kernel is prepared to enter through an EFI stub.
- Not established: the stock LK bootloader provides UEFI Boot Services or an EFI System Table.
- Not established: the bootloader can launch this kernel as an EFI application.
- CONFIG_EFI_VARS being disabled means this kernel configuration does not enable the normal EFI variables interface; it does not negate the EFI application header.
- The Android boot image contains the kernel compressed with gzip. A UEFI loader would need to handle that Android packaging and provide the correct device tree and initrd.
- This is a Linux-kernel capability, not a Windows boot manager or Windows device driver.

### Platform, console, storage and USB

| Subsystem | Embedded configuration evidence | Interpretation |
|---|---|---|
| Platform identity | CONFIG_MACH_MT6765=y, CONFIG_MTK_PLATFORM="mt6765", CONFIG_ARCH_MTK_PROJECT="dandelion" | Exact config labels this build as dandelion / MT6765 |
| UART | CONFIG_SERIAL_EARLYCON=y, CONFIG_SERIAL_8250_CONSOLE=y, CONFIG_SERIAL_8250_MT6577=y | Linux build includes the MediaTek 8250 UART console path |
| eMMC | CONFIG_MMC_MTK_PRO=y, CONFIG_MTK_EMMC_SUPPORT=y | Vendor eMMC host/storage path is enabled |
| USB | CONFIG_USB_MTK_HDRC=y, CONFIG_MTK_MUSB_QMU_SUPPORT=y, CONFIG_USB_MTK_OTG=y | MediaTek USB controller, QMU and OTG code paths are enabled |
| Clock controller | CONFIG_COMMON_CLK_MT6765=y | MT6765 clock-controller support enabled |
| PMIC / charger | CONFIG_MFD_MT6370_PMU=y, CONFIG_MT6370_PMU_CHARGER=y | MT6370 PMIC/charger support compiled in |

These options identify Linux implementation paths in the stock kernel. They do not prove each physical component's exact board revision or supply Windows-compatible drivers.

### Display and touch

The embedded configuration explicitly states:

- CONFIG_MTK_LCM=y
- CONFIG_MTK_FB=y
- CONFIG_LCM_WIDTH="720"
- CONFIG_LCM_HEIGHT="1600"
- CONFIG_MTK_LCM_DEVICE_TREE_SUPPORT is not set

The CONFIG_CUSTOM_KERNEL_LCM value contains multiple candidate panel driver names, including nt36525b, ft8006s, hx83102d, ili9882n, icnl9911c and td4160 variants.

Touchscreen support is also compiled for multiple alternatives, including:
- MediaTek touchscreen framework;
- Himax HX83102;
- Chipone;
- FocalTech FTS;
- Novatek NT36xxx SPI host-download;
- OmniVision TCM over I2C.

This is a set of compiled-in alternatives, not proof that all those controllers exist in the target phone. The active panel and touch controller remain to be identified.

The disabled CONFIG_MTK_LCM_DEVICE_TREE_SUPPORT is particularly important: the panel configuration is not simply a standard LCM description read from the device tree. The vendor kernel has a compile-time list of candidate LCM drivers. For Windows display support, the selected panel driver and its DSI initialization sequence must be identified separately from DTBO target resolution.

### Device-tree overlay support in the kernel

- CONFIG_OF_RESERVED_MEM=y
- CONFIG_OF_OVERLAY is not set.

The Android bootloader is expected to assemble the base DT and selected overlays before passing the resulting tree to the kernel. The stock Linux kernel config does not enable the generic in-kernel OF overlay framework.

This is consistent with treating DTBO selection/merging as a pre-kernel bootloader responsibility. It does not reveal which entry the phone actually applies.

## 3. Kernel-source availability status

A search of the official MiCode/Xiaomi_Kernel_OpenSource repository's branches for dandelion returned only dandelion-q-oss after exhausting the branch-search pagination.

The official repository's dandelion-q-oss Makefile declares Linux 4.9.190. This does not match the exact uploaded Android 11 kernel, Linux 4.19.127-perf.

The public issue #40275, opened 2025-07-30, asks Xiaomi for the missing Redmi 9A Android 11 / 4.19.127 source. The page remained open in the 2026-12-29 research snapshot and contains later requests, including a June 2026 comment. This is community evidence about the missing release; it is not a statement by Xiaomi.

The exact embedded configuration and PE/COFF image now allow continued binary analysis without pretending that the older 4.9 source tree is the matching kernel source.

## 4. Impact on the Windows port

This improves the feasibility investigation in one specific way: the stock kernel can serve as a **Linux EFI-stub test payload** for a future, independently validated UEFI implementation. That gives the platform project a potential intermediate milestone before attempting Windows Boot Manager.

The remaining blockers are unchanged:
1. prove what firmware interfaces the stock LK actually exposes;
2. establish a safe and reproducible EDK2 handoff design for this board;
3. reconstruct the final, bootloader-patched FDT and correct 2 GiB memory map;
4. determine the active panel, touch controller, clocks, PMIC and storage configuration;
5. implement and validate native Windows drivers.

The exact uploaded static base DTB still declares only 512 MiB. The supplied DTBO does not modify /memory or /reserved-memory. Do not use that static memory node as a UEFI memory map.

## 5. Reproducible read-only tools

The repository provides:

- tools/arm64_efi_audit.py — extracts/decompresses the Android boot image's kernel and validates the ARM64 Linux Image / PE32+ header.
- tools/kernel_config_extract.py — extracts the compressed embedded IKCONFIG, computes its SHA-256 and reports a curated set of platform options.

Examples:

    python3 tools/arm64_efi_audit.py boot.img --output arm64-efi-report.json
    python3 tools/kernel_config_extract.py boot.img --output kernel-config-report.json --extract-config dandelion-kernel.config

The tools do not load, execute or modify the kernel. Their tests use synthetic fixtures and validate parsers only; they are not device boot tests.

## Sources

- Uploaded stock boot image analysis: INSTALLED_BOOT_DTBO_AUDIT.md
- Firmware metadata for V12.5.7.0.RCDMIXM and its linked kernel config: https://xmfirmwareupdater.com/miui/dandelion/stable/V12.5.7.0.RCDMIXM/
- Release-linked kernel config text: https://xmfirmwareupdater.com/kernel-configs/51d6e0c956cae6eab6629982063f7afb58264d40a6e647eb48dad1780d4de181.txt
- Linux EFI Boot Stub documentation: https://docs.kernel.org/admin-guide/efi-stub.html
- Linux arm64 Kconfig EFI description: https://kernel.googlesource.com/pub/scm/linux/kernel/git/dhowells/linux-fs/+/refs/heads/afs-dns/arch/arm64/Kconfig
- Official Xiaomi kernel source index: https://github.com/MiCode/Xiaomi_Kernel_OpenSource
- Redmi 9A 4.19.127 source request, Xiaomi issue #40275: https://github.com/MiCode/Xiaomi_Kernel_OpenSource/issues/40275

### Cross-check against the uploaded DTBO panel-name field

The uploaded DTBO fragment 0 writes the string \`nt35695B_fhd_dsi_cmd_auo_rt5081_drv\` to \`/chosen/atag,videolfb-lcmname\`.

A binary cross-check against the decompressed kernel found:
- that exact LCM name is not present in the stock kernel image;
- the embedded CONFIG_CUSTOM_KERNEL_LCM list contains several other panel families (nt36525b, ft8006s, hx83102d, ili9882n, icnl9911c and td4160 variants);
- the string literals for several of those configured candidates are present in the kernel image;
- CONFIG_MTK_LCM_DEVICE_TREE_SUPPORT is not set.

This is an unresolved display-metadata discrepancy between the uploaded DTBO and boot kernel. It raises the possibility that the files came from different builds or device variants. It does **not** by itself prove incompatibility: the /chosen ATAG string may be consumed by LK/framebuffer handoff rather than selecting the Linux LCM driver, and the DTBO's exact package provenance has not been independently verified.

Do not choose a Windows panel driver from this string. The active LCM driver still needs runtime evidence from the target (for example, normal boot logs identifying the selected panel).
