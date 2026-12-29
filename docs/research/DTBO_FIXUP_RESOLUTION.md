# DTBO fixup resolution against the uploaded boot DTB

**Status:** read-only target-resolution audit completed for the uploaded \`boot.img\` and \`dtbo.img\`. The external fixups are resolved against the base DTB's symbol table. The overlay has **not** been merged or applied, and bootloader selection is not proven.

## Inputs

| Input | Size | SHA-256 |
|---|---:|---|
| \`boot.img\` | 67,108,864 bytes | \`1bab98d700e49908f66c0efec4c6f1383716b2955ed4abae2d87cfa70b752962\` |
| \`dtbo.img\` | 148,704 bytes | \`a18c27f993c50820b99ab6c310d75ea096279f85fde754b6301a4b6cd81e0812\` |

The kernel decompressed from the boot image contains this banner:

\`\`\`text
Linux version 4.19.127-perf-ga0b9294047ee
(builder@m1-xm-ota-bd416.bj.idc.xiaomi.com)
(Android clang 11.0.1, LLD 11.0.1)
#1 SMP PREEMPT Mon Nov 7 22:20:05 CST 2022
\`\`\`

This matches the published kernel/build metadata for Redmi 9A Global V12.5.7.0.RCDMIXM (Android 11, built 2022-11-07). The kernel build string is strong evidence for the boot image's release family, but the bytes alone do not cryptographically establish the provenance of the separately uploaded DTBO file. See [the release metadata](https://xmfirmwareupdater.com/miui/dandelion/stable/V12.5.7.0.RCDMIXM/).

## Table structure

The base DTB embedded in the v2 boot image is an Android DT table with one entry. Its embedded FDT has model \`MT6765\`, compatible \`mediatek,MT6765\`, and 247 exported symbols.

The external DTBO is also an Android DT table:

| Field | Value |
|---|---:|
| Declared table size | 144,994 bytes |
| Header size / entry size | 32 / 32 bytes |
| Entry count | 1 |
| Entry 0 data offset | 64 bytes |
| Entry 0 FDT size | 144,930 bytes |
| Entry 0 ID / revision | 0 / 0 |
| Entry 0 custom cells | all zero |
| Overlay FDT version | 17 |

The sole overlay FDT contains 72 root fragments, named \`fragment@0\` through \`fragment@71\`.

## External fixup resolution

The resolver used the base FDT's \`/__symbols__\` and the overlay's \`/__fixups__\`:

| Measurement | Result |
|---|---:|
| Base symbols | 247 |
| External fixup labels | 56 |
| External fixup sites | 130 |
| Local phandle fixup offsets | 67 |
| Overlay fragments | 72 |
| Fragment targets resolved | 72 |
| Unresolved fragment targets | 0 |
| Missing base symbols | 0 |
| Malformed/out-of-range fixup sites | 0 |

All 72 fragment targets map to an existing path in the uploaded base FDT. Repeated targets include \`/pinctrl@1000b000\` (9 fragments), \`/i2c3@1100f000\` (3), \`/touch\` (3), \`/i2c6@1100d000\` (2), \`/i2c5@11016000\` (2), \`/kp@10010000\` (2), and \`/kd_camera_hw1@1a040000\` (2). The remaining 49 fragments target individual existing nodes.

This confirms structural compatibility of the overlay's external references with this base tree. It does **not** prove the bootloader selected the entry, that every fragment was applied, or that the resulting FDT is what Linux received.

## Memory discrepancy remains unresolved

The base FDT's only memory node declares:

- base: \`0x40000000\`;
- size: \`0x20000000\` (512 MiB).

The uploaded overlay:
- has no fragment targeting \`/memory\` or \`/reserved-memory\`;
- adds no child named \`memory\` or \`memory@...\`;
- therefore cannot explain or repair the difference between the static 512 MiB declaration and the handset's reported 2 GiB.

Some reserved-memory \`alloc-ranges\` also extend beyond the static 512 MiB range. For example, the ION carveout requests a candidate range beginning at \`0xc0000000\`; other MediaTek shared-memory requests describe ranges up to the 2 GiB boundary. These are allocation constraints, not proof of installed RAM or of the final memory map. The inconsistency makes it especially important not to use this static FDT as a Windows/UEFI memory map.

## Display and touch values are not a single confirmed profile

Fragment 0 adds boot framebuffer metadata to \`/chosen\`:

- LCM driver-name string: \`nt35695B_fhd_dsi_cmd_auo_rt5081_drv\`;
- framebuffer base low cell: \`0x5e605000\`;
- framebuffer VRAM-size cell: \`0x017bb000\`.

The touch-related fragments contain differing coordinate settings:
- \`/touch\` receives \`tpd-resolution = <1080 1920>\`;
- the alternative Chipone properties advertise \`x-res = 720\`, \`y-res = 1600\`;
- the alternative FocalTech property \`display-coords\` ends at \`720 1600\`.

The FDT also lists multiple alternative touch-controller compatible strings. This is a multi-variant configuration, not proof that every listed controller is present or active. The LCM name containing \`fhd\` is a driver identifier and must not be used by itself to overrule the handset's known 720×1600 product specification.

## Selection and handoff evidence still needed

The static \`/chosen/bootargs\` does not contain \`androidboot.dtbo_idx\`. Android's DTO documentation describes this parameter as the way to report which DTBO entry indices the bootloader applied, in application order. Its absence from this static input does not prove that the bootloader skipped the overlay: runtime bootloader fixups may change the final command line and final FDT. See [Android Device Tree Overlays](https://source.android.com/docs/core/architecture/dto).

The next evidence needed is a read-only snapshot from a normal Android boot:
- \`/proc/cmdline\`, to check for a reported DTBO index;
- \`/proc/meminfo\` and \`/proc/iomem\`, to compare Linux's actual memory inventory;
- the live \`/proc/device-tree/memory/reg\` property, where available, to compare the memory node passed to the kernel.

Do not construct a UEFI memory map from the static 512 MiB value or from \`alloc-ranges\`.

## Read-only resolver tool

The repository adds \`tools/dtbo_resolve.py\`. It accepts a legacy Android boot image v2 and a DTBO table, extracts the embedded base DTB, resolves external overlay fixups, validates fixup offsets, and emits JSON. It never writes to the input images or applies the overlay.

Example:

\`\`\`sh
python3 tools/dtbo_resolve.py boot.img dtbo.img --output dtbo-report.json
\`\`\`

The synthetic unit tests cover successful target resolution, memory-target reporting, missing symbols, and malformed fixup offsets. These tests validate parser/resolution logic; they are not hardware boot tests.

## Cross-check against the uploaded boot kernel

A later audit of the exact boot.img kernel extracted its embedded Kconfig and searched the decompressed Image for panel-name strings. The kernel's CONFIG_CUSTOM_KERNEL_LCM list does not include the DTBO fragment 0 string \`nt35695B_fhd_dsi_cmd_auo_rt5081_drv\`, and the exact string is absent from the kernel binary. The Kconfig also disables CONFIG_MTK_LCM_DEVICE_TREE_SUPPORT.

This is a display-metadata discrepancy, not proof of an invalid boot.img/dtbo.img pair. The DTBO string is under /chosen and may describe LK framebuffer state rather than the Linux panel-driver selection. The DTBO provenance has not been independently confirmed. Keep the active panel marked unknown until target runtime logs establish it. See [the exact stock kernel audit](ANDROID11_STOCK_KERNEL_AUDIT.md).
