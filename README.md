# Redmi9A-Windows

<p align="center">
  <img src="docs/images/project-logo.svg" alt="Redmi9A-Windows project logo" width="650">
</p>

**ChatGPT-assembled experimental research project** exploring whether Windows 10 ARM64 can be booted and brought up on the Xiaomi Redmi 9A (codename dandelion, MediaTek Helio G25 / MT6762G).

> **Status: experimental UEFI baseline confirmed.** The user has successfully booted the upstream `ajejdsn/edk2-blossom` v07 image on a physical Redmi 9A. This confirms that the upstream UEFI baseline starts on this handset; it does not mean this repository's rebuilt image, EFI discovery changes, or Windows 10 ARM64 are working.

## Target device

| Item | Target |
|---|---|
| Device | Xiaomi Redmi 9A |
| Codename | dandelion |
| SoC | MediaTek Helio G25 (MT6762G family) |
| CPU | 8 × Arm Cortex-A53, AArch64-capable |
| GPU | PowerVR GE8320 |
| RAM | 2 GB |
| Storage | 32 GB eMMC |
| Current firmware | MIUI V12.5.7.0.RCDRUXM |
| Bootloader | Unlocked (user-reported) |
| Target OS | Windows 10 ARM64 |

Device details are preliminary and must be verified against the exact hardware revision and firmware. Do not assume that related MT6765/MT6762 devices have interchangeable device trees, firmware, or partition layouts.

## Project goals

1. Document the exact hardware, firmware and boot chain.
2. Determine whether a suitable UEFI implementation can be built for this device.
3. Investigate the requirements for Windows Boot Manager and Windows 10 ARM64.
4. Develop platform support and drivers only where technically feasible.
5. Provide reproducible build and validation workflows.
6. Preserve a documented recovery path before any destructive device changes.

## Repository layout

- docs/hardware/ — hardware inventory and evidence.
- docs/platform/ — target-specific EDK2 platform requirements and static DTB-derived topology.
- DandelionPkg/ — EDK2 platform package with GPIO/EINT work, passive UART library, and a separate touch-report cores: Novatek parser for the observed active driver and an isolated FocalTech parser (neither is a complete DXE touchscreen driver).
- BootShim/ — parameterized AArch64 Image-compatible handoff shim; synthetic CI build only, not device-ready.
- docs/boot/ — boot-chain and UEFI research, including [Redmi UEFI Setup visual and interaction design](docs/boot/REDMI_SETUP_UI_DESIGN.md), [pinned UiApp rendering and style integration audit](docs/boot/REDMI_SETUP_RENDERING_AUDIT.md), [native EDK2 EFI application discovery](docs/boot/EFI_DISCOVERY.md), [UEFI and Windows boot graphics](docs/boot/BOOT_GRAPHICS.md) and [BootShim implementation](docs/boot/BOOTSHIM_PORT.md).
- docs/drivers/ — driver requirements and status, including [MT6765 GPIO/EINT/MSDC1 implementation status](docs/drivers/MT6765_GPIO_EINT_MSDC1_STATUS.md) and [Novatek touchscreen report core](docs/drivers/NVT_TOUCH_CORE.md) and [isolated FocalTech report core](docs/drivers/FTS_TOUCH_CORE.md).
- docs/research/ — references and findings: [ASUS AMI Setup reference audit](docs/research/ASUS_AMI_SETUP_REFERENCE_AUDIT.md), [Linux driver porting audit for GPIO/EINT, GIC, touchscreen, I2C and MSDC1 microSD](docs/research/DANDELION_LINUX_DRIVER_PORT_AUDIT.md), [dandelion DT audit](docs/research/DANDELION_DT_AUDIT.md), [kernel source audit](docs/research/KERNEL_SOURCE_AUDIT.md), [boot image audit](docs/research/INSTALLED_BOOT_DTBO_AUDIT.md), [DTBO fixup audit](docs/research/DTBO_FIXUP_RESOLUTION.md), [stock kernel EFI/config audit](docs/research/ANDROID11_STOCK_KERNEL_AUDIT.md), [ramdisk/fstab audit](docs/research/ANDROID11_RAMDISK_FSTAB_AUDIT.md), [MT6765 EDK2 reference-port audit](docs/research/MT6765_EDK2_REFERENCE_AUDIT.md), [read-only live hardware inventory capture](docs/research/ANDROID_HARDWARE_INVENTORY.md), and [Dandelion platform requirements](docs/platform/DANDELION_PLATFORM_REQUIREMENTS.md).
- tools/dtinspect.py — read-only Android DT table / FDT inspection utility.
- tools/integrate_efi_discovery.py — injects bounded, recursive ARM64 EFI application discovery into the EDK2 platform BDS implementation.
- EDK2 scans every connected Simple File System handle, validates PE32+ AArch64 EFI applications, creates named Boot#### entries, and puts Windows Boot Manager first on initial registration. See [EFI discovery design and limitations](docs/boot/EFI_DISCOVERY.md).
- UEFI Shell and GRUB are not required by the current firmware build. The standard EDK2 Boot Manager owns EFI application selection; Windows Boot Manager is launched directly when selected. The ASUS reference's Shell-labelled Setup item is tracked separately in [the ASUS UEFI Shell menu audit](docs/research/ASUS_UEFI_SHELL_MENU_AUDIT.md); it is not evidence that ASUS contains a working Shell payload and is not a reason to add a dead item to Redmi Setup.
- tools/bootimg_inspect.py — read-only Android boot image v0-v2 structure inspector.
- tools/bootshim_audit.py — read-only ARM64 BootShim header and payload-bounds validator.
- tools/arm64_efi_audit.py — checks ARM64 Linux Image / PE32+ EFI application headers.
- tools/kernel_config_extract.py — extracts the compressed IKCONFIG embedded in a Linux kernel.
- tools/ramdisk_inspect.py — reads the Android ramdisk CPIO archive and summarizes embedded fstabs without extracting files.
- tools/dtbo_resolve.py — read-only resolver for DTBO fragment targets and external fixups.
- tools/dandelion_platform_audit.py — reports CPU affinity, PSCI, GIC, timer, UART and static RAM from the boot image's base DTB.
- tools/android_runtime_snapshot.py — collects read-only Android runtime memory evidence through ADB and compares live FDT, /proc/iomem and MemTotal.
- tools/android_hardware_inventory.py — collects privacy-filtered, read-only platform/I2C/SPI/MMC/display/network/input driver bindings through ADB.
- tools/android_runtime_memory_audit.py — captures the live Android FDT, MemTotal, cmdline and iomem view over read-only ADB for memory-map reconciliation.
- DandelionPkg/Drivers/MtkGpioDxe/ — MT6765 GPIO/pinctrl DXE: GPIO I/O, mux, IES, SMT, bias and raw drive-strength configuration; hardware-unverified.\n- DandelionPkg/Drivers/MtkEintDxe/ — MT6765 AP EINT register-control DXE; no GIC interrupt dispatch or EFI event delivery yet.\n- DandelionPkg/Library/MtkPinctrlCoreLib/ — per-pin IOCFG field maps translated from the MT6765 Linux pinctrl tables.\n- DandelionPkg/Library/MtkUartSerialPortLib/ — passive 16550-compatible MMIO transport; host-tested core, not yet hardware-verified.
- DandelionPkg/Tests/UartLibraryBuildTest.dsc — AArch64 EDK2 smoke-test target for the UART library; build-only, not a firmware image.
- tests/ — host-side parser tests. Start with [UEFI / EDK2 porting research](docs/research/UEFI_PORTING_RESEARCH.md), [MT6765 BootShim compatibility analysis](docs/research/MT6765_BOOTSHIM_COMPATIBILITY.md), and [Windows 10 ARM64 image sourcing](docs/research/WINDOWS_IMAGE_SOURCE.md).
- docs/phases/ — implementation roadmap and acceptance criteria.
- firmware/, boot/, uefi/, platform/, drivers/ — implementation areas, populated only as validated work is produced.
- .github/workflows/ — automated checks and future cross-build jobs.

## Safety and recovery

**Do not erase MIUI, repartition eMMC, flash experimental preloader/LK images, or overwrite boot-critical partitions during the research phase.** First obtain and verify a complete backup of the device's partition table and recoverable firmware images, and document a tested restoration procedure. A wrong MediaTek preloader or partition image can make recovery difficult or impossible.

No device flashing instructions will be considered validated until they are specific to this exact device variant and supported by evidence.

## Current limitations

- Upstream `ajejdsn/edk2-blossom` v07 has been reported booting on the user's Redmi 9A; this repository's rebuilt image is not yet device-verified.
- No confirmed Windows-compatible display, touch, storage, power, audio, Wi-Fi, Bluetooth or GPU drivers.
- Windows 10 ARM64 compatibility with the device's firmware and hardware is unproven.
- 2 GB RAM and 32 GB eMMC impose significant practical constraints.
- Linux device support may help document hardware, but Linux drivers cannot simply be reused as Windows drivers.

## Project credits

**Redmi9A-Windows is a ChatGPT-assembled project.**

OpenAI ChatGPT assists with research, architecture planning, documentation, code generation, debugging and build automation. The project maintainer provides the device, project direction, hardware testing and validation.

This is an independent experimental project and is not affiliated with Xiaomi, Microsoft or OpenAI. Windows is a trademark of Microsoft; Xiaomi and Redmi are trademarks of Xiaomi or its affiliates.

## Contributing

Research claims should include links to primary sources, exact device/board identifiers and a clear distinction between confirmed facts, assumptions and unresolved questions. Do not submit fabricated hardware responses, placeholder drivers presented as functional, or untested flashing procedures.


### MSDC1 register groundwork

The source-pinned EDK2 register contract and host-side tests are documented in [MSDC1_REGISTER_CONTRACT.md](docs/drivers/MSDC1_REGISTER_CONTRACT.md). The Linux-derived board resources and explicit DTB/DTBO limitations are recorded in [MSDC1_BOARD_CONTRACT.md](docs/drivers/MSDC1_BOARD_CONTRACT.md). The exact MT6765 clock-provider, TOPCKGEN mux, and MT6357 VMCH/VMC source contracts are recorded in [MSDC1_CLOCK_POWER_CONTRACT.md](docs/drivers/MSDC1_CLOCK_POWER_CONTRACT.md). This is research groundwork only; no MSDC1 DXE host driver or hardware validation is claimed.


Setup implementation: [Dandelion Setup HII FormSet](docs/boot/DANDELION_SETUP_HII.md); [pinned EDK2 Setup stack audit](docs/boot/REDMI_SETUP_STACK_AUDIT.md), including the existing HII/UiApp modules and Boot Manager Menu key path.
