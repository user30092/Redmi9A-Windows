# Reference audit: ilapertsev-cmd/edk2-blossom

**Audit date:** 2027-01-02  
**Repository:** https://github.com/ilapertsev-cmd/edk2-blossom  
**Branch:** `master`  
**Audited commit:** `b7f2695010aad0f305bd4226ef7171709a01f7f4`  
**Purpose:** architecture and implementation reference for the Redmi 9A / MT6765 EDK2 port.

> This is a source audit, not a hardware validation report. Statements in the upstream README about successful boots and device tests are recorded as maintainer-reported status, not independently reproduced here.

## 1. Repository shape and provenance

The recursive Git tree at the audited commit contains 293 entries: 258 blobs and 35 tree entries. The main firmware code is under `MT6765Pkg/`; `BootShim/` provides an AArch64 pre-entry shim. The tree also contains generated or device-supplied binary artifacts (`blobs/dtb`, `blobs/initramfs`, `kernel`, `ramdisk.cpio`, `boot-uefi.old.img`) and a large NTFS implementation.

The README identifies the project as a fork of `xiaomi-blossom-dev/edk2-mt6765`, credits the NTFS driver to the `vector-edk` lineage, and describes the target as dandelion with 2 GiB RAM. It explicitly says the project is work in progress and that many things are broken. It also distinguishes a booted Windows installer from a working Windows storage driver.

Important source locations:
- Platform configuration: `MT6765Pkg/MT6765Pkg.dsc`, `MT6765Pkg/MT6765Pkg.fdf`, `MT6765Pkg/CommonDsc.dsc.inc`, `MT6765Pkg/Devices/*.dsc`.
- Memory and PEI: `MT6765Pkg/Include/Configuration/DeviceMemoryMap.h`, `MT6765Pkg/Library/MemoryInitPeiLib/MemoryInitPeiLib.c`, `MT6765Pkg/PrePi/PrePi.c`.
- Storage: `MT6765Pkg/Drivers/Msdc0ProbeDxe/Msdc0ProbeDxe.c`, with upstream `EmbeddedPkg/Universal/MmcDxe`.
- Display: `MT6765Pkg/Drivers/SimpleFbDxe`, `MT6765Pkg/Library/FrameBufferBltLib`, `MT6765Pkg/Library/FrameBufferSerialPortLib`.
- Boot manager: `MT6765Pkg/Library/PlatformBootManagerLib/PlatformBm.c`.
- ACPI: `MT6765Pkg/AcpiTables/*`.
- Early entry: `BootShim/BootShim.S`.

## 2. Memory map and PEI

The reference `DeviceMemoryMap.h` describes:
- MMIO: `0x00000000 + 0x40000000`.
- DRAM: `0x40000000 + 0x80000000` (2 GiB).
- UEFI stack: `0x40C00000 + 0x00040000`.
- CPU vectors: `0x40C40000 + 0x00010000`.
- UEFI FD: `0x50000000 + 0x01000000`.
- Display reservation: `0x7EC50000 + 0x013B0000`.
- Remaining DRAM is described as HLOS/conventional memory, with MTK and ATF reservations split out.

The map is a static descriptor array. `MemoryPeim()` iterates it, emits resource HOBs for descriptors marked `AddMem`, `AddDev` or `HobOnlyNoCacheSetting`, emits allocation HOBs for system memory (and runtime data), then constructs the ARM MMU descriptor table from the same array. The implementation does not parse a runtime FDT or reconcile the map against a bootloader-modified DTB.

**Important error-path weakness:** `InitMmu()` is `VOID`; it logs an `ArmConfigureMmu()` failure but does not propagate it. `MemoryPeim()` then returns `EFI_SUCCESS` regardless. This is not a pattern to copy into the current project, where MMU setup must fail closed and the failure must reach PEI's caller.

**Important integration distinction:** the reference map is not the same as the current `user30092/edk2-blossom` submodule map. The reference uses one broad display reservation and a broad HLOS high range; the connected submodule map splits additional TEE, SSPM, ATF, framebuffer and log-store regions. Do not transplant either map based only on the fact that both target MT6765. The live handoff FDT and confirmed ownership of each range remain decisive.

The device configuration `blossom.dsc` sets DRAM to 2 GiB and reserves the UEFI stack/vector/pool. `blossom2.dsc` instead sets a 3 GiB size and enables an 8-core/two-cluster configuration, but the README says the 2 GiB dandelion is the actual tested target and secondary-core startup remains unstable. The `roo.dsc` has a different framebuffer address and is not a dandelion memory-map source.

## 3. Storage: MSDC0

The custom `Msdc0ProbeDxe` installs `gEmbeddedMmcHostProtocolGuid` and uses the EDK2 `MmcDxe` above it. It is an actual controller-specific implementation, not a generic SDHCI binding.

Observed implementation features:
- MSDC0 base is `0x11230000`.
- Uses controller command/status, FIFO and DMA registers directly.
- Uses descriptor-mode GPD/BD DMA and a bounce buffer allocated below 4 GiB; descriptor and data addresses written to controller registers are 32-bit.
- Uses one GPD plus a bounded BD array, descriptor checksums, DMA start/stop and status polling.
- Transfers are split into bounded chunks; the code handles multi-block stop semantics and CMD23 predefined block counts.
- Clock is capped at 50 MHz. Comments state that the driver intentionally stays in supported SDR modes and rejects DDR/HS200/HS400 modes.
- Includes command/read sampling tuning and a lower-frequency retry path.
- The host protocol reports card present and writable unconditionally.

**Protocol adaptation to scrutinize:** `MsdcSendCommand()` defers data-bearing commands because the EDK2 host protocol supplies the data buffer later in `ReadBlockData()`/`WriteBlockData()`. For those commands it caches a synthetic R1 value (`0x00000900`) and returns success; the actual controller command is sent later when the buffer is available. It also supplies a cached R1 response when a real CMD12 has already been completed internally or a CMD23 path terminates the stream. This is an intentional protocol bridge, not evidence that the controller returned those responses. The README itself says “DO NOT fake RCA/Response/CMD (except fake r1)”.

This behavior is tightly coupled to the exact EDK2 `MmcDxe` call sequence. It must not be copied without tracing the version used by the target build and testing command ordering, response types, CMD12/CMD23 paths, error recovery, and state reset between transactions.

**DMA review items before reuse:**
- Verify the SoC-specific 32-bit DMA addressing assumption against the exact MSDC0 hardware and Linux driver.
- Confirm cache maintenance for descriptors and bounce data on all read/write/error paths.
- Confirm DMA is idle before buffers are reused or released, including stop-timeout paths.
- Check integer narrowing of `Length` to `UINT32`, LBA-to-command argument conversion, maximum chunk arithmetic, and cleanup if protocol installation fails.
- Validate controller reset, interrupt clearing, data timeout and command timeout behavior against Linux source/register definitions.
- Do not infer MSDC1 support: this driver is hard-coded to MSDC0 at `0x11230000`.

## 4. GIC, timer and SMP

The project DSC includes the standard EDK2 `ArmGicDxe` and `TimerDxe`. The base platform PCDs use GIC distributor `0x0C000000` and redistributor `0x0C100000`. The README explicitly says the DT describes `arm,gic-v3`, while the EDK2 side is still forced to GICv2 and lists GICv3 mode as TODO.

The default DSC fixes core count and cluster count to one. The platform MP information table contains only CPU 0; the additional CPU entries are commented out. The MADT emits one GICC entry and one GICR region. The README says 8-core SMP startup is unstable and recommends `maxcpus=1 nosmp`.

Do not interpret the presence of GICR PCDs or a GICR structure in MADT as proof of GICv3 operation. In particular, `blossom2.dsc` sets `PcdGicInterruptInterfaceBase` to `0x0C100000`, the same address it assigns to the redistributor base; this requires review rather than copying. The current platform should continue to use evidence from the runtime DTB and EDK2 GIC driver behavior, not the reference's labels.

## 5. Display and framebuffer

`SimpleFbDxe` exposes GOP over an already initialized display pipeline; it is not a DSI panel driver. It reports a logical mode of 720x1280 while retaining a 736-pixel pitch (2944 bytes) and a physical buffer height of 1600 lines. The source comments explain this as a compatibility workaround for Windows BasicDisplay mode selection and the OVL scanout pitch. It clears the physical framebuffer and performs cache maintenance.

The driver directly enables a constant-blend bit at `0x1400B044`. This is a platform-specific MMIO write that depends on the display block already being initialized by the Android boot chain. It does not initialize clocks, regulators, DSI, panel timing or the full display engine.

The framebuffer serial library draws text directly into the framebuffer. Its source contains an explicit TODO that scrolling does not account for stride. The README also reports broken ANSI coloring/escape sequences. The custom BLT library supports GOP pixel formats and pitch-aware BLT operations; it should be evaluated separately from the panel initialization path.

## 6. Boot chain and boot manager

`BootShim.S` is a small AArch64 shim prepended to the firmware image. It copies the UEFI payload to the configured UEFI base if needed, cleans the data cache for the copied region, invalidates the instruction cache, paints a small framebuffer area, waits briefly using the architectural counter, then branches to the UEFI base. Build-time values are supplied by `build_bootshim.sh`: UEFI base `0x50000000`, size `0x00200000`, framebuffer `0x7EC50000`.

The main build script concatenates the shim and the 16 MiB FD, gzips the result, and wraps it with `mkbootimg` using the repository's DTB and initramfs. This packaging is specific to the Android boot-image chain and its offsets. It is not a generic UEFI FV integration method.

The boot manager:
- Adds GOP handles to ConOut/ErrOut.
- Adds a hard-coded USB keyboard short-form device path.
- Registers a Power/Enter key to open the Boot Manager menu.
- Registers a serial console device path and UEFI Shell boot option.
- Calls `EfiBootManagerConnectAll()` after console setup and refreshes boot options.

It does not create an advanced device-discovery or touch-input path. The README says USB OTG host support and keyboard support remain TODO.

## 7. ACPI and Windows readiness

The DSDT is intentionally minimal: it contains an _OSC method and only `CPU0`. It has no MSDC/eMMC, GPIO, PMIC, touch, or SYSIRQ device descriptions. The README explicitly lists DSDT nodes for `mmc0`/GPIO/PMIC and a Windows MSDC StorPort miniport as TODO, and notes that the in-box SDHCI driver does not understand the MediaTek MSDC register interface.

The ACPI package includes FADT, GTDT and MADT. The SPCR source exists but is commented out in the INF. The PCI-root SSDT is also excluded and is a generic Juno-style sample, not a Redmi 9A device description.

The README reports that Windows 10 and tiny11 ARM64 installers boot, but explicitly says the MSDC StorPort miniport is missing and Windows therefore fails with `INACCESSIBLE_BOOT_DEVICE`. This is an important separation: reaching the Windows installer is not equivalent to having a usable Windows boot-storage stack.

## 8. Build and CI

The reference build uses EDK2 `edk2-stable202302`, `edk2-platforms`, GCC5/AArch64 cross tools and ACPI tools. `.github/workflows/build.yml` runs on Ubuntu 22.04, installs Python 3.11 and dependencies, builds BaseTools, invokes `build.sh`, checks that `boot-uefi.img` exists and uploads it as an artifact.

The workflow validates compilation and packaging. It does not run device tests, boot tests, MMU validation on hardware, or Windows driver tests. No CI result or hardware test from this reference repository was independently run as part of this audit.

## 9. What is reusable as design guidance

Potentially useful after independent verification:
1. The separation between a controller-specific `EFI_MMC_HOST_PROTOCOL` driver and the generic EDK2 `MmcDxe`.
2. Descriptor-based DMA with a bounce buffer, bounded transfer chunks and explicit DMA-stop handling.
3. Treating framebuffer GOP geometry and physical scanout pitch as separate values.
4. Keeping ACPI generation in dedicated ASL/ASLC modules and integrating them explicitly through the INF/FDF.
5. The simple boot-manager pattern for console discovery and registering a firmware-volume Shell option.
6. CI that pins the EDK2 branch, toolchain environment and Python version, then checks the final image artifact.

## 10. What must not be copied as-is

- The static memory map or its broad reservations without reconciling the exact runtime FDT, DTB/DTBO and bootloader handoff.
- The swallowed MMU configuration failure in `MemoryInitPeiLib.c`.
- GICv2 assumptions or the unverified `blossom2.dsc` interrupt-interface PCD.
- Synthetic/cached MMC response behavior without matching the exact MmcDxe protocol sequence.
- MSDC0 register programming as an MSDC1 driver.
- The framebuffer's display-controller write or its physical dimensions without matching the target panel and bootloader state.
- Minimal DSDT as evidence of Windows device support.
- SMBIOS identity strings and hard-coded board/serial fields without review.
- Binary blobs or old boot images as source of truth for current device configuration.

## 11. Next comparison work for Redmi9A-Windows

1. Diff the reference's `DeviceMemoryMap.h` and PEI path against the connected `user30092/edk2-blossom` submodule at the exact gitlink SHA used by the target branch.
2. Trace the reference MSDC0 host protocol against the exact EDK2 `MmcDxe` version in both trees; map each MMC command to the controller transaction and response lifecycle.
3. Compare DMA/cache handling and register definitions with the Linux MT6765 MSDC driver before considering any reuse.
4. Compare GIC PCDs, GIC driver mode, MADT and the runtime DTB rather than trusting README claims.
5. Keep the Windows storage miniport/ACPI work separate from UEFI Block I/O.
6. Add tests for any extracted pure logic and integrate only verified modules into the current FV.

**Audit status:** broad source/configuration review completed for platform architecture and key device paths. The vendored NTFS implementation is third-party code and was inventoried through its INF/source layout, not line-by-line re-audited as an independent filesystem project. No code was copied, no target repository source was changed, and no build, CI run or hardware test was performed for this reference audit.
