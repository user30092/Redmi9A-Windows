# Development roadmap

This roadmap is exploratory. A phase is not complete until its acceptance criteria are met and evidence is recorded.

## Phase 0 — Hardware and firmware research

- [ ] Confirm exact model and board revision from the target handset.
- [x] Find and inspect a device-specific public Linux research attempt.
- [x] Identify the reference downstream AArch64 kernel version/configuration.
- [ ] Record SoC, memory, storage, display, touch, PMIC and wireless identifiers from the target handset.
- [ ] Map target boot stages and partition layout using read-only methods.
- [ ] Establish verified backup and recovery procedures.
- [x] Separate confirmed reference-device facts from target-device assumptions.
- [x] Add a privacy-filtered, read-only ADB hardware inventory collector and document its capture format; live target capture remains pending.

**Exit criteria:** a sourced hardware profile and boot-chain report for the exact target device. Phase 0 remains open.

Research records: [Linux driver porting audit](../research/DANDELION_LINUX_DRIVER_PORT_AUDIT.md), [Dandelion DT binary audit](../research/DANDELION_DT_AUDIT.md), [kernel source and firmware audit](../research/KERNEL_SOURCE_AUDIT.md), [uploaded boot.img / dtbo.img audit](../research/INSTALLED_BOOT_DTBO_AUDIT.md), [DTBO fixup resolution](../research/DTBO_FIXUP_RESOLUTION.md), [Android 11 stock kernel EFI/config audit](../research/ANDROID11_STOCK_KERNEL_AUDIT.md), [Android 11 ramdisk/fstab audit](../research/ANDROID11_RAMDISK_FSTAB_AUDIT.md), [MT6765 EDK2 reference-port audit](../research/MT6765_EDK2_REFERENCE_AUDIT.md), [Dandelion platform requirements](../platform/DANDELION_PLATFORM_REQUIREMENTS.md), [Android runtime memory/FDT capture](../research/ANDROID_RUNTIME_MEMORY_CAPTURE.md), [live Android hardware inventory](../research/ANDROID_HARDWARE_INVENTORY.md), [UEFI / EDK2 porting research](../research/UEFI_PORTING_RESEARCH.md), [MT6765 BootShim compatibility analysis](../research/MT6765_BOOTSHIM_COMPATIBILITY.md), [Android boot image format audit](../research/ANDROID_BOOT_IMAGE_AUDIT.md), [Windows 10 ARM64 image sourcing](../research/WINDOWS_IMAGE_SOURCE.md), and [MediaTek modem support investigation](../drivers/MTK_MODEM_SUPPORT.md). The target V12.5.7.0.RCDMIXM firmware is the user's stated target, but the uploaded binaries' exact package provenance remains to be verified. The reported firmware kernel is Linux 4.19.127, while the public Xiaomi dandelion-q-oss source is 4.9.190; source-level DTS findings from that branch are reference-only. The Nokia roo implementation reaches UEFI Shell and shares boot-image layout parameters with dandelion, but its memory map, DTB and panel configuration are not interchangeable. Phase 1 remains open.

## Phase 1 — Boot architecture feasibility

- [ ] Determine the vendor bootloader's supported handoff mechanisms.
- [x] Locate and parse a public dandelion Android DTB/DTBO candidate.
- [x] Identify critical inconsistencies: candidate base DTB declares 512 MiB RAM versus the target's reported 2 GiB; display overlay is FPGA/no-LK-oriented and reports 1080x1920 versus product 720x1600.
- [ ] Obtain and validate the exact final DTB/DTBO used by the target handset; public candidate is not suitable for a final memory/display map.
- [x] Investigate EDK2 feasibility and identify the MediaTek MT6765Pkg reference; exact dandelion board support remains unproven.
- [x] Compare the MT6765 EDK2 reference BootShim packaging with dandelion BoardConfig and the uploaded boot header; offsets/header/cmdline match, but target execution remains unproven.
- [x] Audit the reference MT6765 EDK2 implementation: its roo memory map is 3 GiB, display is 720x1440, and active PEI/ACPI CPU descriptions expose one core; it is not a drop-in dandelion platform.
- [x] Extract target CPU/PSCI/GIC/timer/UART inventory from the uploaded boot DTB: eight Cortex-A53 entries across two clusters, PSCI 1.0 via SMC, GICv3 and ARMv8 timer, plus two MediaTek UART register ranges.
- [x] Add a read-only legacy Android boot-image inspector for header versions 0–2, with synthetic format and bounds tests.
- [x] Inspect the uploaded boot.img and dtbo.img: parse boot header v2, compressed ARM64 Linux kernel and ramdisk, embedded Android DT table, external DTBO table, and record hashes. Exact package provenance and final bootloader-patched FDT remain unresolved.
- [x] Resolve all 72 DTBO fragment targets against the uploaded boot.img base DTB: 56 external labels, 130 external fixup sites and 67 local phandle offsets; no missing symbols or malformed sites.
- [x] Inspect the decompressed stock ARM64 Image PE/COFF header: ARM64 machine 0xAA64, PE32+ and EFI Application subsystem 10.
- [x] Decompress and parse the Android ramdisk CPIO archive; compare both embedded fstabs and record logical volumes, AVB chain and boot/recovery naming.
- [ ] Verify the actual runtime block-device inventory; generic fstab references odmdtbo, which was not shown in the previously supplied fastboot partition-size list.
- [x] Extract the embedded IKCONFIG from the exact boot.img kernel: 4,595 symbols; SHA-256 matches the release-linked config artifact.
- [ ] Verify whether the running stock firmware actually exposes UEFI services; an EFI-capable Linux kernel does not prove that LK implements UEFI.
- [ ] Verify runtime DTBO selection and inspect the final bootloader-patched FDT; the static base tree still reports 512 MiB and the overlay does not modify memory nodes.
- [ ] Obtain a read-only view of the final DTB passed to the kernel and reconcile its memory map with the physical RAM inventory.
- [x] Add a privacy-filtered, read-only ADB collector for live FDT, /proc/meminfo, /proc/iomem and bootargs; actual target capture remains pending.
- [ ] Identify the active LCM panel and touch controller; the stock kernel config enables multiple candidates and disables LCM device-tree selection. The downstream dandelion touchscreen DTSI is multi-vendor (FocalTech/Novatek/Chipone/ILITEK/Himax/OmniVision) and does not identify the fitted IC.
- [ ] Define dandelion-specific CPU, memory, timer, interrupt and console services. Use the eight static CPU affinities as a design input, but verify runtime PSCI/GIC behavior; do not copy roo's 3 GiB memory map, one-core MADT, or 720x1440 framebuffer.
- [x] Port the reference ARM64 BootShim mechanism into a parameterized source module and add host-side header/payload bounds validation. Synthetic build only; no dandelion memory address or device boot is validated.
- [ ] Document a safe proof-of-concept path and recovery requirements.

**Exit criteria:** evidence-backed architecture decision; no assumption that UEFI is already available.

## Phase 2 — Minimal platform bring-up

The exact stock Linux kernel is built with an ARM64 EFI stub and has a PE32+ EFI Application header. It can be considered a candidate Linux EFI-stub validation payload only after a Dandelion UEFI handoff and a correct final FDT are established. This is not a hardware-verified boot result.

- [ ] Build a reproducible ARM64 toolchain environment.
- [x] Add a host-tested passive MTK 16550-style SerialPortLib candidate (static UART base + upstream MEM32/regshift evidence); the EDK2 adapter and hardware handoff remain unverified.
- [ ] Implement only verified platform components.
- [ ] Add serial/debug output where hardware support is established.
- [ ] Test memory and interrupt initialization independently. The Linux driver audit identifies MT6765 GIC/sysirq/EINT layers; exact target GIC data and UEFI interrupt delivery remain unverified.
- [ ] Establish a working GOP/display path before integrating the UEFI splash.
- [ ] Integrate the UEFI splash through the EDK2 boot-logo path with a text/serial fallback.
- [ ] Validate image dimensions, pixel format and framebuffer mode on the exact panel.

**Exit criteria:** repeatable, observable platform bring-up on hardware.

## Phase 2.5 — UEFI boot menu and discovery

- [x] Add an ARM64 GRUB2 menu configuration that searches UEFI-visible filesystems without hard-coded disk numbers or UUIDs.
- [x] Add conditional entries for Windows Boot Manager, removable-media fallback EFI loader and common UEFI Shell paths.
- [x] Add host-side configuration audits and tests; raw IMG/ISO files are not treated as EFI executables.
- [ ] Pin/build a GRUB AArch64 EFI binary and required modules; package it into the research image.
- [ ] Verify EDK2 Block I/O and filesystem protocols for eMMC and microSD on hardware. Linux DT distinguishes MSDC0 (8-bit non-removable eMMC) from MSDC1 (4-bit removable SD); see [driver porting audit](../research/DANDELION_LINUX_DRIVER_PORT_AUDIT.md).
- [ ] Add true all-volume directory enumeration for arbitrary EFI applications (requires a dedicated UEFI discovery component or GRUB extension).
- [ ] Add format-specific handling for supported Linux kernels/UKIs and installation media; do not assume arbitrary disk images are bootable.
- [ ] Verify button input and connect Volume/Power controls only after the hardware key interface is identified.

**Exit criteria:** GRUB launches from EDK2, detects known boot entries on every available storage class, and reliably hands off to a selected EFI application. The current static config does not meet this exit criterion yet.

## Phase 3 — Windows boot feasibility

- [ ] Verify the required UEFI interfaces and Boot Services.
- [ ] Verify storage access and boot media layout.
- [ ] Investigate Windows Boot Manager compatibility.
- [ ] Determine whether Windows consumes a firmware-provided BGRT image on the target ARM64 build; do not assume BGRT replaces the native Windows boot logo.
- [ ] Record the first point of failure if Windows cannot proceed.

**Exit criteria:** demonstrated boot-manager handoff, not merely a successful firmware build.

## Phase 4 — Windows device support

- [ ] Identify a viable driver path for each required subsystem.
- [ ] Prioritize storage, display, touch, USB and power.
- [ ] Investigate cellular modem identity and transport; do not assume MBIM or implement a speculative DXE driver.
- [ ] Prioritize a Windows ARM64 modem transport/WWAN strategy only after the hardware interface is established.
- [ ] Validate each driver on the exact hardware.
- [ ] Document unsupported components and limitations.

**Exit criteria:** only hardware-verified functionality is marked working.

## Phase 5 — Stability and usability

- [ ] Measure memory use and boot reliability.
- [ ] Validate thermal and power behaviour.
- [ ] Test suspend/resume and charging.
- [ ] Document known issues and recovery.

## Non-goals

- Fake hardware responses presented as real functionality.
- Placeholder drivers marked as complete.
- Destructive flashing before recovery is verified.
- Claims of a working Windows port based only on compilation or emulator output.
