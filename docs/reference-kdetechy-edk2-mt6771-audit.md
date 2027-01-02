# Reference audit: kdetechy-mp4/edk2-mt6771

**Audit date:** 2027-01-02  
**Repository:** https://github.com/kdetechy-mp4/edk2-mt6771  
**Branch:** `master`  
**Audited HEAD:** `c4008c55c66b48598f2cfbe8be65c1a87a6fc85b`  
**Build profile:** `MT6771Pkg/Devices/cph1989.dsc`  
**Purpose:** assess whether this MT6771 port contains reusable architecture or implementation details for the Redmi 9A (MT6765) EDK2 project.

> Source/configuration audit only. The README says the firmware boots to UEFI Shell; this is maintainer-reported and was not independently reproduced. No build, CI run or physical-device test was performed.

## 1. Repository identity and scope

The repository contains 111 Git tree entries: 85 blobs and 26 directories. It is an MT6771 platform package, not an MT6765/Redmi 9A device port. The active build profile is named `cph1989.dsc`; the build script selects it explicitly.

The README describes:
- boot to UEFI Shell;
- SimpleFbDxe not working due to the MediaTek framebuffer behavior;
- FrameBufferSerialLib working;
- UART working if FrameBufferSerialLib is disabled.

The README credits `edk2-exynos7885` as the base. Several source names and comments still refer to MT6765, HiKey960, Juno and other inherited platforms. Treat names/comments as provenance clues, not hardware evidence.

No MSDC/eMMC host driver, MediaTek GPIO/EINT driver, SPI controller driver, or Windows storage miniport appears in the repository. Generic USB mass-storage support in the FDF/DSC is not eMMC support.

## 2. Memory map: concrete inconsistencies

`MT6771Pkg/Include/Configuration/DeviceMemoryMap.h` defines a static descriptor table. Important entries include:
- Peripherals: `0x00000000 + 0x1B000000`.
- DDR Memory 1: `0x40000000 + 0x00C00000`.
- UEFI Stack: `0x40C00000 + 0x00040000`.
- CPU Vectors: `0x40C40000 + 0x00010000`.
- DXE Heap: `0x40C50000 + 0x075B0000`.
- DDR Memory 2: `0x48200000 + 0x0C200000`.
- SCP Mem: `0x54080000 + 0x00380000`.
- DDR Memory 4: `0x54650000 + 0x21FC0000`.
- RamDisk: `0x55000000 + 0x01000000`.
- Framebuffer: `0x76610000 + 0x02CF0000`.
- TEE Reserved: `0x79300000 + 0x06900000`.
- TrustZone Secure: `0x7FC00000 + 0x00200000`.
- SSPM: `0x7FF00000 + 0x000C0000`.
- DDR Memory 6: `0x80000000 + 0x3FE00000`.
- DDR Memory 7: `0xBFE40000 + 0x101C0000`.
- DDR Memory High: `0x100000000 + 0x100000000`.

**Two overlaps are directly present in the descriptor table:**
1. DDR Memory 2 spans `0x48200000..0x54400000`, while SCP Mem spans `0x54080000..0x54400000`. The overlap is `0x54080000..0x54400000` (3.5 MiB).
2. DDR Memory 4 spans `0x54650000..0x76410000`, while RamDisk spans `0x55000000..0x56000000`. The overlap is `0x55000000..0x56000000` (16 MiB).

These are not merely undocumented gaps: the table emits both descriptors as HOBs and also uses the entries to construct the MMU map. Overlapping descriptors can therefore create conflicting resource/allocation and memory-attribute descriptions.

There is also a configuration mismatch. `cph1989.dsc` sets `PcdSystemMemoryBase=0x40000000` and `PcdSystemMemorySize=0x20000000` (512 MiB), although its comment says 8GB. The static descriptor table describes additional ranges up through 8 GiB, including a high region at `0x100000000`. The PCD size, its comment, and the descriptor table do not agree. The map also does not describe a continuous interval between the end of DDR Memory 7 and the high region.

**Conclusion:** do not reuse this memory map or its PCD values. The overlap findings are static-source facts; the actual DRAM layout and ownership on the target device would still need confirmation from the bootloader handoff and runtime FDT.

## 3. PEI and MMU behavior

`MemoryInitPeiLib.c` iterates the static descriptor array, emits resource HOBs and allocation HOBs, then passes a converted descriptor list to `ArmConfigureMmu()`.

`InitMmu()` returns `VOID`. If `ArmConfigureMmu()` fails, it prints an error but does not propagate the failure. `MemoryPeim()` subsequently returns `EFI_SUCCESS`. This is a fail-open path and is not suitable for our current PEI memory-map implementation.

The PEI code does not parse the runtime FDT or validate that the static descriptors agree with the actual bootloader memory handoff.

`PrePi.c` constructs the HOB list from PCD values, invokes `MemoryPeim()`, and only enters its `CpuDeadLoop()` path if `MemoryPeim()` returns an error. Because the inner MMU failure is swallowed, that guard cannot catch the MMU error.

## 4. CPU, GIC and timer

The platform library's active MP core information table contains only one CPU entry; additional cores are commented out. The DSC sets core count and cluster count to four, but this does not establish four-core bring-up. The MADT has one active GICC entry and the remaining entries are under `#if 0`.

GIC configuration:
- Distributor base: `0x0C000000`.
- Redistributor base: `0x0C100000`.
- The DSC leaves `PcdGicInterruptInterfaceBase` commented out.
- MADT uses GIC version 3 and emits a GICR structure.
- The active GICC initializer still receives `PcdGicInterruptInterfaceBase`.

This combination needs validation against the exact EDK2 ArmGicDxe implementation and the target's DTB. A GICR base is not interchangeable with a CPU interface base, and the ACPI GIC version field alone does not prove that the DXE driver is operating in GICv3 mode.

Timer PCDs in the DSC include `PcdArmArchTimerIntrNum=0x30` and `PcdArmArchTimerVirtIntrNum=0x27`. They are MT6771 profile values, not verified Redmi 9A values.

## 5. Display and console

The README reports SimpleFbDxe broken on the target and framebuffer serial output working. The GOP driver:
- reads framebuffer base, width and height from PCDs;
- assumes 32 bpp;
- computes pitch as width × 4;
- exposes one GOP mode;
- clears the framebuffer and performs cache writeback/invalidation;
- does not initialize the MediaTek display pipeline, DSI, panel or clocks.

The active CPH1989 profile uses framebuffer address `0x76610000`, width 1088 and height 2340, with visible width 1080. This geometry is specific to that profile and must not be transplanted to Redmi 9A.

The early `PrePi.c` also contains a direct UART write path at `0x11002000` / `0x11002014`, while the normal serial library is configured separately. Those register assumptions are not a substitute for checking the Redmi 9A UART node and clock/reset state.

## 6. ACPI and Windows

The ACPI package contains DSDT, DBG2, FADT, GTDT and MADT. The DSDT is largely inherited Juno material, with a single active CPU device and many unrelated sample devices disabled under `#if 0`. It does not describe the Redmi 9A's eMMC/MSDC, GPIO/EINT, PMIC, touchscreen or SPI controller.

The ACPI INF comments out SPCR and the generic PCI-root SSDT. DBG2 defines zero active debug ports. These details matter if considering the tree as a Windows platform reference: table source presence does not mean the corresponding table is included or that Windows receives usable device descriptions.

## 7. Build and packaging

`build.sh` selects `MT6771Pkg/Devices/cph1989.dsc`, builds BootShim, concatenates it with a 2 MiB FD, and packages the result with `mkbootimg` using repository DTB and ramdisk blobs. The output is an Android boot image for the MT6771 device profile.

The repository does not include a GitHub Actions workflow in the audited tree. The scripts expect external EDK2 and edk2-platforms checkouts. No reproducible CI evidence was established.

## 8. Relevance to Redmi9A-Windows

Potentially useful only as general reference:
1. BootShim structure and Android boot-image packaging flow.
2. Framebuffer serial console as a separate path from GOP.
3. ACPI source organization and FDF/DSC integration patterns.
4. An example of why memory HOB and MMU descriptor generation must be validated together.

Do not copy:
1. The memory descriptor table: it contains two explicit overlaps and conflicts with the configured system-memory size.
2. PEI MMU error handling: it suppresses failure.
3. CPH1989 framebuffer, UART, timer, memory and device assumptions.
4. The MT6771 CPU/GIC/MADT topology.
5. The inherited Juno DSDT as a Windows device model.
6. The boot image or DTB blobs as evidence for Redmi 9A hardware.

**Audit status:** platform structure and key memory, PEI, CPU/GIC, display, ACPI and build paths reviewed. No source was copied into the target project. No build, CI run or physical-device validation was performed.
