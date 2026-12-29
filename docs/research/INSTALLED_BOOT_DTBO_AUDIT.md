# Installed boot.img / dtbo.img audit

**Status:** read-only binary inspection completed on the two files uploaded in this conversation. This report describes the uploaded bytes; it does not prove that the images were accepted by the phone's bootloader or that every DTBO fragment is selected at boot.

## Input identity

| File | Size | SHA-256 |
|---|---:|---|
| boot.img | 67,108,864 bytes (64 MiB) | 1bab98d700e49908f66c0efec4c6f1383716b2955ed4abae2d87cfa70b752962 |
| dtbo.img | 148,704 bytes | a18c27f993c50820b99ab6c310d75ea096279f85fde754b6301a4b6cd81e0812 |

The file contents themselves do not establish the MIUI package version from which they were extracted. The project currently records V12.5.7.0.RCDMIXM as the user's target firmware, but that provenance should be cross-checked against the source archive or its checksums before these binaries are labelled conclusively as that release.

## boot.img

The image begins with Android boot magic ANDROID! and declares legacy Android boot header version 2.

| Field | Parsed value |
|---|---:|
| Header size | 1,660 bytes |
| Page size | 2,048 bytes |
| Kernel size (compressed) | 13,075,583 bytes |
| Kernel load address | 0x40080000 |
| Ramdisk size (compressed) | 740,132 bytes |
| Ramdisk load address | 0x51b00000 |
| Second-stage component | absent (size 0) |
| Tags address | 0x47880000 |
| DTB address field | 0x47880000 |
| DTB container size | 133,668 bytes |
| Kernel component offset | 0x800 |
| Ramdisk component offset | 0x00c79000 |
| DTB container offset | 0x00d2e000 |

The kernel and ramdisk payloads both use gzip framing. Decompressing the kernel yields 36,102,656 bytes; the ARM64 Linux Image magic ARMd is present at the expected Image header offset (56). This is consistent with a 64-bit ARM Linux kernel image, not a Windows kernel.

The ramdisk decompresses to 1,299,200 bytes and is a newc CPIO archive. Its 13 entries include init, fstab.mt6762, fstab.mt6765, AVB public-key files and verity_key. The two fstab files are present in the archive; this report does not infer which one init actually selects.

The command line in the header is:

    bootopt=64S3,32N2,64N2 buildvariant=user

The header also contains the legacy OS-version field 0x1600016b. No board name is populated in the 16-byte board-name field.

### Embedded DTB table

The boot image's DTB field is not a raw FDT. It is an Android DT table containing one entry. The entry points to an FDT with:

- FDT magic 0xd00dfeed;
- FDT total size 133,604 bytes;
- FDT version 17;
- root model MT6765;
- root compatible mediatek,MT6765;
- chosen bootargs including console=ttyS0,921600n1 and androidboot.hardware=mt6765.

The embedded /memory node declares:

- base: 0x40000000;
- size: 0x20000000 (512 MiB).

This does **not** establish that the handset has only 512 MiB of physical RAM. It conflicts with the target device's reported 2 GiB and may be a generic/static tree, an incomplete memory description, or a tree that the bootloader patches before kernel entry. The exact final FDT passed to the kernel remains unknown.

The FDT also contains a /reserved-memory subtree with MediaTek shared-memory and carveout requests. Those declarations are not a substitute for a verified physical memory map.

## dtbo.img

The external file is an Android DT table:

| Field | Value |
|---|---:|
| Table magic | 0xd7b7ab1e |
| Declared table size | 144,994 bytes |
| Header size | 32 bytes |
| Entry size | 32 bytes |
| Entry count | 1 |
| Entry data offset | 64 bytes |
| Entry FDT size | 144,930 bytes |
| Embedded FDT version | 17 |

The table declares one overlay FDT with 72 nodes named fragment@0 through fragment@71. The overlay contains configuration fragments for display/framebuffer, LEDs, vibrator, touch controllers, charging, camera, audio and other MediaTek peripherals.

Examples of values in the overlay include:

- atag,videolfb-lcmname: nt35695B_fhd_dsi_cmd_auo_rt5081_drv;
- framebuffer low address cell: 0x5e605000;
- framebuffer VRAM-size cell: 0x017bb000;
- tpd-resolution: 1080 × 1920;
- one touch-controller configuration advertises 720 × 1600.

These values are not accepted as the target phone's active panel/touch configuration. The overlay contains multiple alternative touch-controller compatible strings and must be applied to its matching base tree, with the bootloader's selection process understood, before any fragment can be treated as active. The presence of a fragment in DTBO does not prove that the device selected it.

## Reconciliation and implications

1. The uploaded boot image is structurally compatible with the legacy Android boot-image v2 layout previously found in the dandelion board configuration: 2 KiB pages and the same general kernel/ramdisk/DTB packaging scheme. This is a format/layout observation, not proof of BootShim or UEFI handoff compatibility.
2. The embedded base tree's 512 MiB memory declaration is a critical unresolved discrepancy against the reported 2 GiB device RAM. Do not copy it into a Windows memory map.
3. The DTBO's display and touch values are not sufficient to select a panel driver or establish a correct framebuffer map. In particular, the presence of 1080×1920 and 720×1600 values in the same overlay is a warning against treating it as one definitive display profile.
4. The overlay has not been merged with the embedded base DTB in this audit. No final, post-bootloader device tree has been reconstructed.
5. The boot image's Linux kernel and Android ramdisk are evidence about the Android boot path only. They are not UEFI firmware and do not provide Windows drivers.

## Next read-only investigations

- Verify the firmware archive filename, package metadata and checksums to bind these two files to an exact MIUI release.
- Compare the embedded DTB and external DTBO against the exact device-tree source revision used to build the package.
- Resolve DTBO fragment targets and overlay fixups against the matching base FDT using a standards-compliant FDT library.
- Obtain a read-only dump of the final FDT as passed by the bootloader, if available through a safe diagnostic route; compare its memory node with the physical RAM inventory.
- Identify the actual panel, touch controller, PMIC, storage and wireless variants from corroborating device evidence before writing any Windows platform description.

## Safety boundary

This utility and report are read-only. They do not modify, repack, flash, erase or boot firmware. No experimental image should be written to the phone on the basis of this static inspection.

## Addendum — external fixups resolved

A follow-up read-only pass resolved the uploaded DTBO's external references against the uploaded boot DTB:
- 72 of 72 fragment targets resolve to existing base-tree paths;
- 56 external fixup labels contain 130 sites;
- 67 local phandle fixup offsets are present;
- no missing symbols or malformed/out-of-range sites were found.

No fragment targets `/memory` or `/reserved-memory`, and none adds a `memory` or `memory@...` child. Therefore this DTBO does not reconcile the base FDT's 512 MiB memory declaration with the handset's reported 2 GiB. See [DTBO fixup resolution](DTBO_FIXUP_RESOLUTION.md) for the full result and the new read-only resolver.

The overlay remains unapplied in this analysis. Successful symbol/fixup resolution establishes structural compatibility only; it does not prove that the bootloader selected the entry or passed the merged tree to Linux.

## Addendum — ramdisk and fstab

The uploaded v2 boot image's 740,132-byte gzip ramdisk decompresses to a 1,299,200-byte CPIO newc archive (SHA-256: 997793a48db8d6bb031a55a0ae4cfa21962afe8cfaff9a07a64e940572b35f02). It contains 13 entries excluding the CPIO trailer.

The ramdisk includes fstab.mt6762 and fstab.mt6765. Both are exactly 4,565 bytes, byte-identical, and share SHA-256 65fd938f05c8baacf1f14304589894aeee0b5465012a28c294877bb5e43c692b. Each contains 43 non-comment entries. They describe logical system/vendor/product volumes, AVB metadata, userdata on F2FS, cache on ext4, separate boot/recovery partitions and MediaTek firmware partitions.

The fstab refers to an odmdtbo by-name partition, which was not listed with a partition size in the earlier fastboot getvar all output supplied for the target. This remains a read-only inventory question, not proof that the partition is absent. See [Android 11 ramdisk/fstab audit](ANDROID11_RAMDISK_FSTAB_AUDIT.md) and [the ramdisk inspector](../../tools/ramdisk_inspect.py).
