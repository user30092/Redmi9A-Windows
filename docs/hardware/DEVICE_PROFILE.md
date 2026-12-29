# Redmi 9A device profile

**Codename:** dandelion  
**Reported firmware:** MIUI V12.5.7.0.RCDRUXM  
**Reported bootloader state:** unlocked  
**Reported memory/storage:** 2 GB RAM / 32 GB eMMC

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

## Evidence policy

Do not treat product listings or specifications for related devices as proof of the exact board configuration. Record the source, date, device identifier and method for every confirmed value.

## Required collection

- Full model number from the device and Android properties.
- `/proc/cpuinfo`, `/proc/meminfo`, kernel version and device-tree model.
- Read-only partition map and block-device inventory.
- Bootloader version and fastboot variable output.
- Kernel command line and relevant device-tree compatible strings.
- Display, touch, storage, PMIC, charger and wireless component identifiers.

Avoid publishing serial numbers, IMEIs, MAC addresses, account identifiers or other unique device identifiers.
