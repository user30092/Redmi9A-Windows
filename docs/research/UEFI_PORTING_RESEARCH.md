# UEFI / EDK2 porting research

Research snapshot: 2026-12-29

## Executive finding

There is a real MediaTek-focused EDK2 codebase, and it contains an **MT6765Pkg**. This is the strongest lead found so far for the Redmi 9A project. It is not a ready-made Redmi 9A firmware: the public repository's supported-device list does not include `dandelion`, and the only Xiaomi platform package currently visible in that tree is `emeraldPkg` for a different device/SoC.

The correct next step is a source-level compatibility audit and a device-specific platform package, not flashing an image built for another phone.

## 1. Most relevant source: linux-mediatek/edk2-mtk

Repository: https://github.com/linux-mediatek/edk2-mtk

- Purpose: EDK2 UEFI environment for MediaTek SoCs.
- README-supported devices: Redmi Note 13 Pro 4G (`emerald`), FPlus T1100, Mashtab T1 / Ayya T1, Nokia 3.1 Plus.
- License stated by its README: BSD-2-Clause.
- GitHub currently marks the repository **archived/read-only since 2025-10-04**. It has a substantial history and forks, but upstream is not accepting new changes.
- Build entry point: `build.sh`; it delegates to a per-platform `PlatformBuild.py` and supports AARCH64 platform builds through the platform package.

### 1.1 MT6765 silicon package

Source directory:
https://github.com/linux-mediatek/edk2-mtk/tree/next/Silicon/MediaTek/MT6765Pkg

Files inspected:
- `MT6765.dsc`
- `MT6765.dec`
- `Library/KeypadDeviceImplLib`
- `Library/PlatformPeiLib`
- `Library/PlatformPrePiLib`
- `Library/MtkGpioImplLib`
- `Library/PmicWrapperImplLib`

The DSC contains platform-level constants for the architectural timer, GIC distributor/redistributor/interface addresses, and four CPU cores / one cluster. It wires in MediaTek GPIO, keypad, PEI/PrePi and PMIC-wrapper implementation libraries.

This is meaningful reusable silicon-family work, but it does **not** prove that the Redmi 9A board is supported. In particular:
- The Redmi 9A is identified by its Android device tree as MT6762G / Helio G25, while that tree labels its Android platform `mt6765`.
- The exact relationship between the marketing/stepping name MT6762G and the MT6765 software platform must be validated against the handset's actual hardware identifiers, vendor boot firmware and register map.
- Static addresses and timer/GIC settings must not be copied into a dandelion package until confirmed for this board and boot stage.

## 2. Xiaomi example in edk2-mtk: emeraldPkg

Source:
https://github.com/linux-mediatek/edk2-mtk/tree/next/Platform/Xiaomi/emeraldPkg

This is useful as an example of a complete platform package and build flow, but it is **not a Redmi 9A target**:
- Its DSC includes `MT6789Pkg`, not `MT6765Pkg`.
- Its memory configuration is for an 8 GB device.
- It defines a different display framebuffer geometry/address.
- Its build script creates a BootShim + UEFI FD image, compresses it, then wraps it in an Android boot image.

Therefore, emerald's memory map, framebuffer address, image layout and device settings are examples only. They are not safe values for dandelion.

## 3. Device-specific Redmi 9A Android tree

Repository:
https://github.com/dandelion-dev/android_device_xiaomi_dandelion-1

Branch inspected: `lineage-18.1`.

The `BoardConfig.mk` records:
- `TARGET_BOARD_PLATFORM := mt6765`
- `TARGET_BOARD_PLATFORM_GPU := POWERVR_GE8320`
- `TARGET_USES_UEFI := true`
- Android kernel image name `Image.gz-dtb`
- a prebuilt DTB, DTBO and kernel in the device tree.

This is a valuable lead. However, `TARGET_USES_UEFI := true` is an Android build configuration flag, not proof by itself that the stock Redmi 9A boot ROM/LK chain can load a generic EDK2 image, nor proof that a working dandelion UEFI binary exists. The corresponding build logic, dependencies, boot image and device-specific firmware path must be traced before assigning meaning to that flag.

The same tree's platform label `mt6765` is supporting evidence for investigating the MT6765 EDK2 package, but it is not sufficient to collapse all MT6762G/MT6765 variants into one identical silicon target.

## 4. Working Windows-on-ARM examples (architecture references)

### Lumia 950 / 950 XL
https://github.com/WOA-Project/Lumia950XLPkg

This is a real AArch64 EDK2 implementation reported to boot Windows 10 ARM64 and Linux on supported Qualcomm Lumia devices. Its README documents platform drivers, ACPI, build requirements and a Boot Shim handoff. It demonstrates the overall engineering shape, not reusable MediaTek drivers. Qualcomm-specific PMIC, GPIO, storage, timer and display implementations are not suitable for direct use on dandelion.

### Android phone UEFI / Windows workflows
https://github.com/edk2-porting/edk2-msm
https://github.com/0xSelenicDove/woa-installer

The installer project explicitly separates a generic Windows installation workflow from the device-specific UEFI firmware: a compatible UEFI installer is still required for each device. This reinforces that an installer cannot substitute for a dandelion platform port.

### Recent technical walkthrough
https://squadri.me/posts/asteroids-woa-1-theory/

The 2026 Nothing Phone (3a) series explains boot-chain handoff, UEFI/ACPI, platform extraction, driver bring-up and Windows boot. Its demonstrated device is Qualcomm-based, so use it as methodology only.

## 5. Current compatibility assessment

| Area | Evidence | Status for Redmi 9A |
|---|---|---|
| AArch64 EDK2 framework | EDK2 and MediaTek port exist | Reusable framework candidate |
| MediaTek MT6765 silicon package | MT6765Pkg exists in edk2-mtk | Strong lead; board compatibility unproven |
| dandelion board package | No dandelion platform package found in inspected edk2-mtk tree | Missing |
| BootShim / Android boot-image wrapper | Used by emeraldPkg | Mechanism reference; must validate against Redmi 9A boot chain |
| DRAM initialization / handoff | No dandelion-specific proof found | Unknown / critical |
| GIC, timer, PSCI and CPU startup | MT6765 package has configuration | Must verify exact hardware and execution level |
| eMMC / GPT / UEFI Block I/O | No dandelion-specific UEFI driver evidence found | Missing / unknown |
| Display / framebuffer | Emerald has device-specific values | Not reusable; dandelion panel path unknown |
| Touch / USB / audio / Wi-Fi | No dandelion Windows drivers found | Missing |
| Windows Boot Manager handoff | Demonstrated on other architectures/devices | Not demonstrated on dandelion |

## 6. Next engineering tasks

1. Trace the dandelion Android tree's `TARGET_USES_UEFI` flag to the exact build-system definition and identify any referenced UEFI/bootshim project.
2. Inspect the dandelion boot image, DTB/DTBO and partition metadata from a read-only dump; record the exact bootloader stages and handoff state.
3. Identify the exact MTK SoC ID, DRAM layout, GIC/timer configuration, PMIC and storage controller from device evidence and source.
4. Audit MT6765Pkg source implementations (not only the DSC) and map each library to dandelion hardware.
5. Check forks of edk2-mtk for maintained work, but preserve upstream provenance and license notices.
6. Only then create a dedicated `Platform/Xiaomi/dandelionPkg` in this project, with board-specific memory map, boot entry, console and verified minimal drivers.
7. Keep all first-stage testing non-destructive and require a verified stock recovery route before any write to boot-critical partitions.

## 7. Safety and evidence rules

- Do not flash `emerald`, Nokia, FPlus, Lumia or other-device UEFI images onto Redmi 9A.
- Do not infer that a successful AARCH64 compile means the firmware can execute on this handset.
- Do not mark a driver as working without a hardware test and recorded evidence.
- Do not reuse emerald memory/framebuffer constants.
- Do not erase MIUI or boot-critical partitions until the full partition map and a tested recovery path are available.

## Sources

- MediaTek EDK2: https://github.com/linux-mediatek/edk2-mtk
- MT6765 package: https://github.com/linux-mediatek/edk2-mtk/tree/next/Silicon/MediaTek/MT6765Pkg
- Xiaomi emerald platform example: https://github.com/linux-mediatek/edk2-mtk/tree/next/Platform/Xiaomi/emeraldPkg
- Redmi 9A Android device tree: https://github.com/dandelion-dev/android_device_xiaomi_dandelion-1
- Lumia UEFI implementation: https://github.com/WOA-Project/Lumia950XLPkg
- WOA installer workflow: https://github.com/0xSelenicDove/woa-installer
- Windows-on-ARM phone porting walkthrough: https://squadri.me/posts/asteroids-woa-1-theory/
