# Dandelion device-tree binary audit

Research snapshot: 2026-12-29

## Executive result

The public Android device-tree repository provides real binary inputs, but they are **not a validated hardware description for the target handset**.

The files were downloaded as read-only research inputs from the public dandelion-dev device tree, branch lineage-18.1, and parsed in memory:

| Artifact | Size | Git blob SHA |
|---|---:|---|
| prebuilt/dtb | 97,249 bytes | ec1a6d1d7c85df139e5bea4565872bdaa994f585 |
| prebuilt/dtbo.img | 8,388,608 bytes | 9e6340591c69321b90115f8956cee71ece70b240 |

Both files begin with Android DT table magic 0xd7b7ab1e. They are containers, not raw FDT blobs.

## 1. Container layout

### prebuilt/dtb

- Android DT table total_size: 97,249 bytes.
- Header size: 32 bytes.
- Entry size: 32 bytes.
- Entry count: 1.
- Entry offset: 64.
- Embedded FDT size: 97,185 bytes.
- Embedded FDT magic: 0xd00dfeed.
- FDT version: 17.

The embedded tree identifies itself as model MT6765 and compatible mediatek,MT6765. This is a SoC-level description, not a board-specific model string for the exact Redmi 9A handset.

### prebuilt/dtbo.img

- File/partition image size: 8,388,608 bytes.
- Android DT table total_size: 143,065 bytes.
- Header size: 32 bytes.
- Entry size: 32 bytes.
- Entry count: 1.
- Entry offset: 64.
- Embedded overlay FDT size: 143,001 bytes.
- Embedded FDT magic: 0xd00dfeed.
- The overlay contains fragment nodes fragment@0 through fragment@61.

The large difference between file size and DT table total_size is padding / unused partition capacity, not evidence of multiple DTBO entries. The overlay has not been merged into the base tree by this audit. Its fragment targets and fixups must be resolved by a proper overlay application process before treating it as one effective tree.

## 2. Critical RAM discrepancy

The embedded base DTB's /memory node declares:

| Field | Value |
|---|---:|
| Base | 0x40000000 |
| Size | 0x20000000 |
| Size in MiB | 512 MiB |

The matching public kernel source arch/arm64/boot/dts/mediatek/mt6765.dts contains the same declaration:

    reg = <0 0x40000000 0 0x20000000>;

This conflicts with the target device's reported 2 GiB physical RAM. It is not safe to treat this DTB as the final memory map for dandelion.

The same DTS contains a zmc-default reserved-memory request with size 0xffc00000 and an alloc-ranges window beginning at 0xc0000000. That is a dynamic reservation/allocation description, not proof that the phone has that much RAM or that the range is usable by UEFI.

The downstream kernel's drivers/misc/mediatek/zone_movable_cma/single_cma.c calculates total_phys_size from memblock_phys_mem_size(). Its ZMC initialization works with memory already represented in memblock and returns unused reserved portions to memblock. This code does not establish that the static 512 MiB FDT entry is expanded to 2 GiB.

Possible explanations remain open:
1. The vendor bootloader patches the memory node before passing the final DTB to Linux.
2. The public prebuilt DTB is a generic / test artifact and not the final tree used on the target handset.
3. The public tree and the target handset differ in a way not yet identified.

No source inspected so far proves which explanation is correct. The exact final DTB handed to the target kernel and the actual bootloader memory map are required before any UEFI RAM map can be authored.

## 3. Reserved-memory nodes found

The base DTB contains these dynamic reserved-memory descriptions:

| Node | Compatible | Declared size |
|---|---|---:|
| reserve-memory-sspm_share | mediatek,reserve-memory-sspm_share | 0x510000 |
| reserve-memory-scp_share | mediatek,reserve-memory-scp_share | 0x300000 |
| consys-reserve-memory | mediatek,consys-reserve-memory | 0x400000 |
| wifi-reserve-memory | mediatek,wifi-reserve-memory | 0x300000 |
| soter-shared-mem | microtrust,shared_mem | 0x600000 |
| zmc-default | mediatek,zone_movable_cma | 0xffc00000 |

Several regions use size / alignment / alloc-ranges rather than a fixed reg address. Their actual placement depends on the kernel/bootloader memory state. Do not convert these allocation requests directly into fixed UEFI reservations.

## 4. CPU interrupt, timer and serial clues

The public base DTB exposes useful source-level candidates:

- GIC node compatible arm,gic-v3.
- GIC distributor register range begins at 0x0c000000, size 0x40000.
- GIC redistributor range begins at 0x0c100000, size 0x200000.
- A MediaTek system interrupt controller is described at 0x10200a80, size 0x50.
- ARMv8 architectural timer compatible arm,armv8-timer, with PPI interrupt descriptions.
- Two MediaTek UART-compatible serial nodes expose register ranges at 0x11002000 and 0x11003000.
- chosen.bootargs contains console=ttyS0,921600n1.

These are kernel device-tree declarations, not confirmation that UEFI can access these blocks in the same security/clock/power state. In particular, the exact UART instance, pinmux, clock and console route still need validation from the running target and bootloader handoff.

## 5. Display overlay is not a trustworthy target panel description

The public kernel source custom_common.dtsi explicitly labels its display information as an FPGA/no-LK case. It supplies:

- framebuffer base 0x5e605000;
- framebuffer VRAM size 0x017bb000;
- LCM name hx83012d_vdo_hdp_boe_tongxingda;
- touchscreen resolution 1080 x 1920.

However, the dandelion Android product device.mk sets the product screen dimensions to 720 x 1600. This internal mismatch, together with the FPGA/no-LK comment, means the overlay framebuffer and touchscreen values must **not** be copied into a Redmi 9A UEFI framebuffer driver.

The overlay may still reveal driver families and signal names worth researching, but it does not prove the actual panel timing, pixel format, framebuffer base or touch geometry of the target handset.

## 6. What this tells us about platform design

Safe conclusions:
- The public tree is useful for identifying MT6765 IP blocks and likely kernel driver families.
- The base tree provides source-level GIC, timer and UART candidates.
- The current public prebuilt DTB/DTBO pair is insufficient to construct the target's final memory or display map.
- The Nokia roo memory map and framebuffer remain non-transferable.

Not established:
- final DRAM banks and usable RAM boundaries;
- ATF / TEE / LK / preloader reservations at the UEFI handoff;
- final UART route and clock state;
- actual display timing and framebuffer;
- exact active overlay selection on the target firmware;
- UEFI access to eMMC, USB, power, PMIC or display.

## 7. Host-side inspection tool

The repository now includes a read-only parser:

    python3 tools/dtinspect.py path/to/dtb
    python3 tools/dtinspect.py path/to/dtbo.img --output dtbo-report.json

It accepts raw FDT and Android DT table containers, validates their bounds, reports embedded FDT metadata, decodes memory ranges, and lists reserved-memory / platform nodes and overlay fragments. It deliberately does not apply overlays or invent memory-map corrections.

Run its tests with:

    python3 -m unittest discover -s tests -v

## 8. Required evidence before dandelionPkg memory/display work

1. Obtain the exact target handset's final DTB and DTBO from read-only stock firmware / boot image evidence.
2. Compare the preboot DTB with the final DTB observed by the kernel, including /memory and reserved-memory.
3. Reconcile physical RAM with /proc/iomem, /proc/meminfo, kernel memblock logs if available, and bootloader-reserved regions.
4. Identify the selected display overlay and the exact panel/touch identifiers from the target.
5. Establish the UART pinmux, clock and boot-stage accessibility.
6. Only then author a dandelion-specific memory map and framebuffer description.

No firmware image was built or flashed during this audit.

## Sources

- Public dandelion Android device tree: https://github.com/dandelion-dev/android_device_xiaomi_dandelion-1
- Public MT6765 kernel source: https://github.com/redmi-mt6765-dev/android_kernel_xiaomi_dandelion
- MT6765 base DTS: https://github.com/redmi-mt6765-dev/android_kernel_xiaomi_dandelion/blob/dandelion-q-oss/arch/arm64/boot/dts/mediatek/mt6765.dts
- FPGA-oriented common overlay source: https://github.com/redmi-mt6765-dev/android_kernel_xiaomi_dandelion/blob/dandelion-q-oss/arch/arm64/boot/dts/mediatek/custom_common.dtsi
- Zone movable CMA implementation: https://github.com/redmi-mt6765-dev/android_kernel_xiaomi_dandelion/blob/dandelion-q-oss/drivers/misc/mediatek/zone_movable_cma/single_cma.c
- Android DTB image format documentation: https://source.android.com/docs/core/architecture/bootloader/dtb-images
- Dandelion product configuration (720 x 1600): https://github.com/dandelion-dev/android_device_xiaomi_dandelion-1/blob/lineage-18.1/device.mk
