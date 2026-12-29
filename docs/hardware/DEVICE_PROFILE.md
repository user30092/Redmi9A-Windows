# Redmi 9A device profile

**Codename:** dandelion  
**Reported firmware:** MIUI V12.5.7.0.RCDMIXM  
**Reported bootloader state:** unlocked  
**Reported memory/storage:** 2 GB RAM / 32 GB eMMC  
**Exact model number / board revision:** not yet recorded from the target handset

## Preliminary inventory

| Component | Preliminary identification | Verification needed |
|---|---|---|
| SoC | MediaTek Helio G25, MT6762G family | Exact silicon/board revision |
| CPU | 8 × Cortex-A53, ARMv8-A | Runtime CPU information |
| GPU | PowerVR GE8320 | GPU integration and firmware |
| RAM | 2 GB | Exact usable capacity and memory map |
| Storage | 32 GB eMMC | eMMC model, partition map |
| Display | Built-in phone panel | Panel ID, DSI configuration |
| Touch | Integrated touch controller | Controller ID and interface |
| Wireless | Wi-Fi / Bluetooth | Exact combo chip and firmware |

## Public device-specific reference

The [SheatNoisette PostmarketOS research repository](https://github.com/SheatNoisette/postmarket_redmi_9a) documents a reference EU Redmi 9A model M2006C3LG, codename dandelion. Its hardware notes report MT6762G, eight Cortex-A53 cores, PowerVR GE8320, 2 GB LPDDR3 and 32 GB eMMC.

This is a third-party reference device, not a direct measurement of the target handset. Do not assume the target is M2006C3LG until its model number is read from the device. Shared codename does not prove identical panel, touch controller, PMIC, memory map, bootloader, firmware or GPT layout.

The same repository contains a downstream AArch64 Linux 4.9.190 kernel package. Its README reports that the custom kernel does not boot. Its kernel config selects CONFIG_MACH_MT6765 and leaves CONFIG_EFI disabled. This is useful source material, not proof of working Linux or UEFI support.

## Kernel-source component leads (not yet target-verified)

The public dandelion vendor kernel tree has a device-tree source and a dandelion defconfig. The defconfig enables support symbols for MT6357 PMIC, BQ2560X charger, MT6577-compatible 8250 UART, MediaTek LCM/framebuffer, several touchscreen families (including Himax HX83102, FTS and Novatek NT36xxx SPI), MediaTek eMMC/MSDC, MediaTek combo Wi-Fi/Bluetooth/GPS, USB OTG and an RGX GPU stack.

These are clues for further investigation only. A vendor defconfig can enable drivers for multiple board variants; it does not prove that every listed controller is fitted to this handset. Exact panel/touch IDs and the active device-tree nodes must be checked on the target device.

## Evidence policy

Do not treat product listings or specifications for related devices as proof of the exact board configuration. Record the source, date, device identifier and method for every confirmed value. Separate target-device measurements from third-party reference data.

## Required collection

- Full model number from the device and Android properties.
- /proc/cpuinfo, /proc/meminfo, kernel version and device-tree model.
- Read-only partition map and block-device inventory.
- Bootloader version and fastboot variable output.
- Kernel command line and relevant device-tree compatible strings.
- Display, touch, storage, PMIC, charger and wireless component identifiers.

Avoid publishing serial numbers, IMEIs, MAC addresses, account identifiers or other unique device identifiers.


## Device-tree audit findings (2026-12-29)

The public dandelion-dev Android tree contains a DTB and DTBO, but binary inspection shows they are not yet a trustworthy final hardware description for this handset:

- The base DTB is wrapped in an Android DT table and identifies itself only as generic MT6765.
- Its /memory node declares 512 MiB at 0x40000000, conflicting with this target's reported 2 GiB RAM.
- The common display overlay source explicitly describes an FPGA/no-LK case and supplies 1080x1920 touch geometry, while the product configuration declares 720x1600.
- The public kernel's ZMC allocator uses existing memblock memory; it does not prove the 512 MiB tree is expanded to the target's physical RAM.

See [Dandelion DT binary audit](../research/DANDELION_DT_AUDIT.md). Do not use this public prebuilt pair as the dandelionPkg memory map or framebuffer configuration. The exact final DTB handed to the target kernel remains required.

## Target Android 11 kernel version (2026-12-29)

Public firmware metadata for the reported V12.5.7.0.RCDMIXM build identifies Linux **4.19.127-perf**, build suffix **ga0b9294047ee**, built on 2022-11-07 with Clang 11.0.1. The public Xiaomi dandelion-q-oss source branch inspected in this project declares Linux **4.9.190** in its top-level Makefile and targets Android Q.

Therefore the published 4.9.190 tree is not the matching source for the target Android 11 / 4.19.127 kernel. A public V12.5.6.0.RCDMIXM dump is a nearby Android 11 reference and also reports 4.19.127, but it is not the exact V12.5.7.0 target image. See [Kernel source and firmware audit](../research/KERNEL_SOURCE_AUDIT.md).

Do not label the 4.9.190 DTS or drivers as exact sources for the target 4.19.127 kernel. Keep them as SoC-family reference material until the exact target boot image, live DTB and matching source revision are identified.
