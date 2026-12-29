# Redmi 9A device profile

**Codename:** dandelion  
**Reported firmware:** MIUI V12.5.7.0.RCDRUXM  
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
