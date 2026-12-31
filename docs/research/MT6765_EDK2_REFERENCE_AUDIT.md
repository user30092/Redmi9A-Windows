# MT6765 EDK2 reference-port compatibility audit

**Research snapshot:** 2026-12-29  
**Reference repository:** https://github.com/xiaomi-blossom-dev/edk2-mt6765  
**Target:** Redmi 9A / dandelion, 2 GiB reported RAM, 720x1600 display

## Executive result

The public MT6765 EDK2 repository is a useful implementation reference, and its BootShim packaging method is especially relevant to dandelion. Its README reports that it reaches the UEFI Shell. The implementation is **not a drop-in Redmi 9A port**.

The inspected target configuration is built around the roo platform descriptor, has a static 3 GiB memory size, uses a 720x1440 framebuffer, and exposes only one CPU core in its active PEI/ACPI CPU descriptions. Its memory map and board assumptions must not be copied into DandelionPkg.

The repository does, however, demonstrate a plausible architecture: use the vendor Android LK path to load a small ARM64 Image-compatible shim; let the shim copy an appended EDK2 firmware volume to a fixed address and branch to it. This is different from claiming that the stock LK bootloader itself implements UEFI.

## 1. BootShim mechanism and dandelion packaging match

The reference build performs these steps:

1. Build BootShim.bin with UEFI_BASE=0x50000000 and UEFI_SIZE=0x00200000.
2. Concatenate BootShim.bin and the EDK2 firmware volume.
3. Gzip the combined payload.
4. Package it as the Android boot image kernel, with the supplied ramdisk and DTB.

BootShim.S writes a small ARM64 Linux Image-compatible header:
- the MZ-compatible ARM64 first-instruction layout;
- text_offset field set to UEFI_BASE;
- image_size field set to UEFI_SIZE;
- ARM64 Image magic ARMd at offset 0x38.

At entry, the shim obtains the address of the appended payload, copies UEFI_SIZE bytes to UEFI_BASE in 16-byte chunks, then branches to UEFI_BASE. It does not initialize UEFI protocols itself; the copied EDK2 firmware volume is expected to do that.

The reference build script calls mkbootimg with:

| Parameter | Value |
|---|---:|
| base | 0x40078000 |
| kernel_offset | 0x00008000 |
| ramdisk_offset | 0x11a88000 |
| second_offset | 0x00e88000 |
| tags_offset | 0x07808000 |
| dtb_offset | 0x07808000 |
| header_version | 2 |
| cmdline | bootopt=64S3,32N2,64N2 |

These values match the dandelion Android BoardConfig values already recorded in the project. They also produce the same load-address arithmetic seen in the uploaded target boot image:
- kernel: 0x40078000 + 0x8000 = 0x40080000;
- ramdisk: 0x40078000 + 0x11a88000 = 0x51b00000;
- tags/DTB: 0x40078000 + 0x07808000 = 0x47880000.

This is strong packaging-layout evidence. It does **not** prove that a new BootShim/EDK2 image will execute on this exact dandelion LK, that the fixed memory area is safe at runtime, or that the resulting firmware will initialize this board.

## 2. Memory map is for a different RAM profile

The reference device descriptor MT6765Pkg/Devices/roo.dsc sets:

| PCD | Value |
|---|---:|
| PcdSystemMemoryBase | 0x40000000 |
| PcdSystemMemorySize | 0xC0000000 (3 GiB) |
| PcdUefiMemPoolBase | 0x40D00000 |
| PcdUefiMemPoolSize | 0x03300000 |
| PcdMipiFrameBufferAddress | 0x7C2D4800 |

The accompanying DeviceMemoryMap.h comments that DDR is 0x40000000 through a 0xC0000000-byte range. It reserves or describes several platform-specific regions, including:
- UEFI stack at 0x40C00000;
- CPU vectors at 0x40C40000;
- EDK2 firmware volume at 0x50000000, size 0x00200000;
- ATF, SPM, TEE, SSPM and SCP reservations;
- display reservation at 0x7BEE0000, size 0x00E20000.

MemoryInitPeiLib.c consumes the compile-time gDeviceMemoryDescriptorEx table to build memory HOBs and MMU descriptors. The inspected path does not derive this table from the live Android FDT.

The target handset is reported to have 2 GiB RAM, while the static FDT embedded in the uploaded boot image declares 512 MiB and the reference EDK2 roo descriptor declares 3 GiB. Those are three different figures. None should be silently substituted for the physical map that LK actually hands to the target boot environment.

**Dandelion requirement:** establish the runtime memory map and reserved ranges first; then author a target-specific memory descriptor. Do not copy roo's 3 GiB map or infer the map from the static 512 MiB FDT node.

## 3. CPU and ACPI descriptions are incomplete for dandelion

The reference MT6765Pkg.dsc sets PcdCoreCount to 1.

The platform library MT6765Pkg.c:
- defines only one active ARM_CORE_INFO entry;
- leaves the other example core entries commented out;
- reports the table length from that one-entry array in PrePeiCoreGetMpCoreInfo().

The active MADT source likewise contains one active GICC entry sized by PcdCoreCount. Its additional A53/A57 GICC examples are commented out. The DSDT also retains ARM-JUNO/A57/A53 template material with multiple CPU/cluster declarations disabled by #if 0.

This is not an eight-core dandelion ACPI/UEFI implementation. Even if a one-core UEFI shell can run, Windows would not be presented with a verified eight-core topology by this reference configuration.

**Dandelion requirement:** read the actual MPIDR topology and PSCI interface from target evidence; implement the appropriate PEI MP-core information and ACPI MADT records for all verified Cortex-A53 cores. Validate the interrupt-controller version and redistributor layout rather than assuming the reference PCDs are correct.

## 4. Display and console are not interchangeable

The roo platform descriptor uses:
- framebuffer width 720;
- framebuffer height 1440;
- 32 bits per pixel;
- framebuffer base 0x7C2D4800.

The uploaded dandelion stock kernel configuration reports 720x1600 and a compile-time candidate list of LCM drivers. It disables CONFIG_MTK_LCM_DEVICE_TREE_SUPPORT. The active dandelion panel remains unidentified.

The MT6765 EDK2 README itself reports:
- the UEFI Shell is reached in the reference setup;
- SimpleFbDxe is broken because of MediaTek framebuffer behavior;
- FrameBufferSerialPortLib works;
- hardware UART support requires disabling FrameBufferSerialPortLib in the platform DSC.

The platform's AcpiTables.inf includes DSDT, FADT, GTDT, MADT and DBG2, but the SPCR source is commented out. This is another sign that its debug/console configuration is still experimental.

**Dandelion requirement:** identify the exact panel and boot framebuffer from target runtime evidence. Keep serial and display console paths independently testable. Do not use the roo framebuffer dimensions or address.

## 5. What can be reused

Potentially useful after auditing each dependency:
- the BootShim concept and ARM64 entry mechanics;
- the Android boot-image packaging recipe and matching offsets;
- EDK2 package structure, build scripts and firmware-volume layout;
- generic MT6765 register/clock/GIC research, where independently confirmed;
- serial and framebuffer console driver architecture as experimental references.

Not reusable without dandelion-specific changes:
- roo's static 3 GiB memory map and reservation addresses;
- one-core PEI MP description and one-entry MADT;
- roo framebuffer address and 720x1440 mode;
- its device-specific ACPI tables;
- assumptions about which firmware services or reserved-memory regions LK leaves available.

## 6. Current feasibility decision

The stock dandelion kernel's own PE/COFF EFI stub and the reference BootShim together make an LK-to-EDK2 handoff a credible path to investigate. The reference package's boot-image offsets also match dandelion's layout exactly.

This still is not a demonstrated boot on the user's Redmi 9A. Before a DandelionPkg can be considered bootable, the project needs:
1. the exact target LK image/behavior characterized from read-only evidence;
2. a verified 2 GiB physical memory and reserved-memory map;
3. a target-specific MPIDR/PSCI/GIC/ACPI description;
4. correct UART and framebuffer initialization;
5. a reproducible build against a pinned EDK2 revision;
6. an observed boot on the exact hardware, with no claims based on compile success alone.

No firmware was built or flashed as part of this source audit.

## Source files and inspected revisions

The following are source paths in the reference repository. File blob SHAs pin the exact inspected revisions:

| File | Blob SHA |
|---|---|
| BootShim/BootShim.S | 76dcb4f92ead14e41110d3bd4a03d5659d346635 |
| BootShim/Makefile | a2caf9bf5faa86abf40df1b04c7d8312c5936856 |
| build_bootshim.sh | 087c8ededfb023981a13af810b8c7ad27b657cdd |
| build.sh | 0d0826d3aca40ebcc9d0c9e7e15e7b3b93f48548 |
| MT6765Pkg/MT6765Pkg.dsc | e1316c6942a2ec792bf826b9acb7f172c30df6d8 |
| MT6765Pkg/Devices/roo.dsc | f21301d89774b0f82a7727a5360b21983bee4102 |
| MT6765Pkg/Include/Configuration/DeviceMemoryMap.h | e1b412e5a7e9fc35c27b99c985bb12b4ebe69661 |
| MT6765Pkg/Library/MemoryInitPeiLib/MemoryInitPeiLib.c | d30fb5c4887a6e76203130b0cb76a8be23654280 |
| MT6765Pkg/Library/MT6765PkgLib/MT6765Pkg.c | 8921eb2d26ff6c3e74b2d599a24203ec0bb80be6 |
| MT6765Pkg/AcpiTables/Madt.aslc | efcc3ed3d1a66e09b81616f26179f5fc99112c8e |
| MT6765Pkg/AcpiTables/AcpiTables.inf | 3dd5ad433fff4cefac4c8586bb6759a7c1f4dd13 |
| MT6765Pkg/AcpiTables/Gtdt.aslc | 9d1296fdf29e9c233557cc8fb502fbbe932bc2db |
| MT6765Pkg/AcpiTables/Spcr.aslc | 8371669b7beb3a213b78379803f631ff17b21ce8 |

Reference:
- https://github.com/xiaomi-blossom-dev/edk2-mt6765
- https://github.com/linux-mediatek/edk2-mtk
- https://github.com/tianocore/edk2

## 7. Direct comparison with the uploaded dandelion base DTB

The uploaded boot.img base DTB describes a materially different CPU topology from the reference port:
- eight ARM Cortex-A53 CPU nodes;
- two Aff1 cluster IDs (0 and 1), with Aff0 core IDs 0–3 in each cluster;
- MPIDR affinity values 0x000–0x003 and 0x100–0x103;
- all eight CPU nodes declare enable-method = psci;
- /chosen bootargs contains maxcpus=8;
- /psci declares arm,psci-1.0 with method smc;
- the interrupt controller is explicitly arm,gic-v3;
- the generic timer is arm,armv8-timer with 13 MHz clock-frequency;
- two MediaTek UART nodes expose register bases 0x11002000 and 0x11003000.

The reference port's PcdCoreCount=1, one-entry PEI MP information table and one active MADT GICC therefore do not describe the target static FDT. DandelionPkg will need an eight-core MP/ACPI description and a target-validated GICv3 path. The static FDT is not proof of PSCI call success or final runtime CPU availability.

See [Dandelion platform requirements](../platform/DANDELION_PLATFORM_REQUIREMENTS.md) for register ranges, raw timer interrupt triplets and remaining uncertainties.

## 8. MediaTek GIC node carries a vendor sysirq range

The uploaded dandelion DTB's third reg tuple under /interrupt-controller@0c000000 is 0x10200a80/0x50. The same range appears as a separate /intpol-controller@10200a80 node with compatible mediatek,mt6577-sysirq. The public MT6765 DTS explicitly comments that third tuple as intpol and declares the separate sysirq node.

The generic upstream arm,gic-v3 binding describes the reg tuple order as GICD, GICR region(s), then optional GICC/GICH/GICV. This vendor DT therefore places an intpol/sysirq block in the third position where a generic reader might assume GICC. DandelionPkg must not copy that third tuple into an ACPI GICC entry. Treat the sysirq/polarity block as a separate MediaTek-specific controller resource, and only program it after register behavior is validated.

The platform audit tool now reports whether the third tuple duplicates the standalone sysirq node, and a synthetic test covers this exact interpretation.

## 9. Upstream snapshot pin and build-path verification

The reference repository's current `master` was inspected at commit
`debee5b0ff6f504ff2264cee980f95c5293b4fa6` (2023-09-26,
"Add README"). This is an old, small reference tree rather than an actively
maintained complete MTK firmware stack. The commit is useful as a reproducible
source snapshot; the moving `master` branch should not be used as a build
dependency.

Its README specifies EDK2 branch `edk2-stable202302` with recursive
submodules, plus `edk2-platforms`. Its build script selects
`MT6765Pkg/Devices/roo.dsc`, creates the BootShim + firmware-volume payload,
compresses it, and passes it to `mkbootimg` with Android boot header v2 and
the bundled DTB/initramfs. The README reports UEFI Shell boot, while also
explicitly noting that SimpleFbDxe is broken on the reference MediaTek
framebuffer and that the framebuffer-backed serial console must be disabled
to use the hardware UART path.

**Integration decision:** keep this repository as a pinned, read-only
reference for source comparison. Do not add its entire platform package as a
submodule or copy its generated/bundled blobs into the dandelion firmware.
Instead, port individual components into DandelionPkg only after checking
their EDK2 API baseline, register assumptions, memory ownership, board
identity, and licensing. The first implementation targets should be the
BootShim packaging mechanics and generic platform scaffolding; target memory,
CPU topology, GICv3, UART, framebuffer and ACPI must remain dandelion-specific.

Pinned reference:
- Repository: https://github.com/xiaomi-blossom-dev/edk2-mt6765
- Commit: https://github.com/xiaomi-blossom-dev/edk2-mt6765/commit/debee5b0ff6f504ff2264cee980f95c5293b4fa6
- README build baseline: EDK2 `edk2-stable202302`
