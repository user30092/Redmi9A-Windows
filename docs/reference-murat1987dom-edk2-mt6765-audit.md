# Audit: murat1987dom-sketch/edk2-mt6765

**Audit date:** 2027-01-02  
**Repository:** https://github.com/murat1987dom-sketch/edk2-mt6765  
**Branch:** `master`  
**Audited HEAD:** `c4da1932a07599562feec434b16bbb1a0a638a27`  
**Upstream:** `xiaomi-blossom-dev/edk2-mt6765`  
**Purpose:** determine whether this fork contains reusable MT6765/Redmi 9A platform work beyond the previously reviewed `ilapertsev-cmd/edk2-blossom`.

> This is a source/configuration audit. The README's report that the firmware boots to UEFI Shell is maintainer-reported and was not independently reproduced. No build or device test was run during this audit.

## 1. Repository and fork delta

The recursive tree contains 115 entries: 86 blobs and 29 tree entries. The source layout is a compact MT6765 EDK2 platform:
- `MT6765Pkg/PrePi` and `Library/MemoryInitPeiLib` for early boot and memory setup.
- `DeviceMemoryMap.h` for static memory/MMU descriptors.
- `SimpleFbDxe`, `FrameBufferBltLib` and `FrameBufferSerialPortLib` for display/console.
- `AcpiTables` for DSDT, MADT, GTDT, FADT and DBG2.
- `BootShim` plus shell scripts for Android boot-image packaging.

GitHub identifies it as a fork of `xiaomi-blossom-dev/edk2-mt6765`. Comparing the upstream master tip `debee5b0ff6f504ff2264cee980f95c5293b4fa6` with this fork HEAD reports 13 commits ahead, zero behind, and only one changed path: `.github/workflows/build.yml`. Thus the platform source/configuration is unchanged from the compared upstream tip; the fork's substantive delta is its CI workflow, not new device drivers or platform code.

## 2. Reported status and actual scope

The README says:
- firmware boots to UEFI Shell;
- `SimpleFbDxe` is broken because of the MediaTek framebuffer behavior;
- `FrameBufferSerialLib` works;
- UART works when `FrameBufferSerialLib` is disabled.

These are maintainer reports, not results reproduced in this audit. The tree has no MSDC host-controller driver, no MediaTek GPIO/EINT implementation, no SPI host driver, and no Windows-specific storage driver. The FDF includes generic USB mass-storage, FAT, partition and shell modules, but that is not eMMC support.

## 3. Memory map findings

`DeviceMemoryMap.h` defines:
- MMIO/peripherals: `0x00000000 + 0x1B000000`.
- HLOS 0: `0x40000000 + 0x00C00000`.
- UEFI Stack: `0x40C00000 + 0x00040000`.
- CPU Vectors: `0x40C40000 + 0x00010000`.
- HLOS 1: `0x40C50000 + 0x0F3B0000`, ending at `0x50000000`.
- UEFI FD: `0x50000000 + 0x00200000`.
- ATF Reserved: `0x47D80000 + 0x00050000`.
- SPM Reserved: `0x77FF0000 + 0x00010000`.
- Display Reserved: `0x7BEE0000 + 0x00E20000`.
- TEE Reserved: `0x7CD00000 + 0x03200000`.
- SSPM Reserved: `0x7FF00000 + 0x000C0000`.
- SCP Reserved: `0x9F900000 + 0x00600000`.

**Confirmed descriptor overlap:** HLOS 1 is emitted as system memory over `0x40C50000..0x50000000`, while ATF Reserved is separately emitted as reserved memory over `0x47D80000..0x47DD0000`. These ranges overlap. The table also does not describe the full system-memory span configured by `roo.dsc`: `PcdSystemMemoryBase=0x40000000`, `PcdSystemMemorySize=0xC0000000` (3 GiB). There are large un-described gaps after the UEFI FD and between later reserved ranges. This map cannot be adopted as-is for the Redmi 9A target.

The PEI memory implementation builds resource/allocation HOBs and an MMU descriptor array directly from this static table; it does not parse or reconcile a runtime FDT. `InitMmu()` returns `VOID`, logs `ArmConfigureMmu()` failure, and does not propagate the error. `MemoryPeim()` then returns `EFI_SUCCESS`. This is a fail-open error path and must not be copied.

`roo.dsc` selects a 3 GiB memory size and configures:
- UEFI stack at `0x40C00000`, size `0x40000`;
- UEFI pool at `0x40D00000`, size `0x03300000`;
- CPU vector base `0x40C40000`;
- framebuffer `0x7C2D4800`, 720x1440, 32 bpp.

The framebuffer address lies inside the declared Display Reserved interval. However, the `roo.dsc` profile is the one selected by `build.sh`; it is not evidence that these values match the dandelion runtime handoff or the current target device.

## 4. GIC and timer configuration

The DSC sets:
- GIC distributor base `0x0C000000`;
- `PcdGicInterruptInterfaceBase=0x0C100000`;
- timer interrupt IDs `0x12` and `0x13`;
- core count and cluster count to one.

The FDF includes `ArmPkg/Drivers/ArmGic/ArmGicDxe.inf` and `ArmPkg/Drivers/TimerDxe/TimerDxe.inf`. The MADT advertises GIC distributor version 3 and emits a GICR structure whose discovery range base comes from `PcdGicRedistributorsBase`. In contrast, the DSC excerpt assigns `0x0C100000` to `PcdGicInterruptInterfaceBase`, and the active GICC structure uses that same PCD as its GIC base. This needs reconciliation against the exact EDK2 GIC driver implementation and the live DTB. A GICR address must not be treated as proof of a valid GICC/CPU interface address or GICv3 runtime support.

Only one CPU is enabled in the active MADT GICC array; other CPU entries are under `#if 0`. This is a single-core configuration, not SMP support.

## 5. Display and console

The GOP implementation takes framebuffer address, width and height from PCDs, assumes 32 bpp, and computes stride as width times four. It uses `FrameBufferBltLib`, clears the buffer, and performs cache writeback/invalidation. It does not initialize the MediaTek display pipeline, DSI, panel or clocks. The README explicitly says this SimpleFbDxe path is broken on the target hardware.

The framebuffer serial library is a separate text-output path and is reported by the README to work. UART uses a separate serial implementation. These console paths should not be conflated with a functional GOP.

## 6. ACPI

The ACPI package contains DSDT, DBG2, FADT, GTDT and MADT. The DSDT is still largely a Juno-derived template: active CPU description is a single CPU0; many other devices and power-management examples are disabled with `#if 0`. It does not provide a complete Redmi 9A device model for eMMC/MSDC, GPIO/EINT, PMIC, touch or SPI. The generic PCI-root SSDT is not included in the ACPI INF sources.

The existence of an ACPI table source does not establish that the emitted tables are correct for Windows on dandelion. Resource addresses, interrupt IDs, GIC model, timer PPIs and device descriptions require validation against the runtime DTB and platform hardware.

## 7. Build and CI

The local build script:
- builds BootShim;
- invokes EDK2 with `MT6765Pkg/Devices/roo.dsc`;
- concatenates BootShim and the generated FD;
- gzips the payload and packages it with `mkbootimg` and repository DTB/initramfs blobs.

The GitHub workflow is manual-dispatch only. It checks out EDK2 `edk2-stable202211`, installs a toolchain, modifies BaseTools configuration to relax `-Werror`, applies a Python compatibility substitution, runs `firstrun.sh || true`, then runs `build.sh` and uploads image/FD artifacts. The `|| true` means the workflow intentionally ignores the first-run script's failure; relaxing warnings also weakens compiler diagnostics. The workflow's existence is not proof of a successful current build, and no workflow run was executed as part of this audit.

## 8. Relevance to Redmi9A-Windows

Useful as a compact reference for:
1. BootShim and Android boot-image packaging structure.
2. The separation of framebuffer text console and GOP paths.
3. Basic EDK2 ACPI table integration and one-core baseline.
4. A minimal CI workflow that can be improved by pinning all dependencies and validating artifacts.

Do not reuse without redesign:
1. Static memory map (overlapping HLOS/ATF descriptors and incomplete coverage).
2. MMU error handling that suppresses failure.
3. GIC address/driver/MADT combination without proving the GICv3 interface.
4. Framebuffer geometry/address or GOP implementation as a working Redmi 9A display driver.
5. Juno-derived DSDT as Windows device support.
6. The 3 GiB `roo.dsc` profile for a dandelion target without runtime evidence.

No source was copied into the target project. No build, CI run or physical-device validation was performed for this audit.
