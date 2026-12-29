# Android 11 ramdisk and fstab audit

**Status:** read-only parse of the ramdisk contained in the uploaded boot.img.

## Ramdisk identity

| Field | Value |
|---|---:|
| Compressed size in boot.img | 740,132 bytes |
| Compression | gzip |
| Decompressed size | 1,299,200 bytes |
| Format | CPIO newc |
| CPIO entries (excluding trailer) | 13 |
| Ramdisk SHA-256 | 997793a48db8d6bb031a55a0ae4cfa21962afe8cfaff9a07a64e940572b35f02 |

The CPIO contains init, fstab.mt6762, fstab.mt6765, the avb/ directory, three GSI AVB public-key files and verity_key.

## Fstab comparison

Both fstab files are exactly 4,565 bytes and have the same SHA-256:

65fd938f05c8baacf1f14304589894aeee0b5465012a28c294877bb5e43c692b

Their contents are byte-identical. Each has 43 non-comment lines. The two filenames therefore do not indicate two different storage layouts in this ramdisk.

## Android storage and mount model

The fstab entries describe:
- logical system, vendor and product volumes;
- AVB verification for the logical system and vendor partitions;
- /metadata from the md_udc by-name block partition;
- /data on F2FS with file-based encryption flags;
- /cache on ext4;
- separate block partitions for boot and recovery;
- separate vbmeta, vbmeta_vendor and vbmeta_system entries;
- MediaTek firmware partitions such as lk, lk2, tee1/2, scp1/2, sspm_1/2, spmfw, md1img and others.

The fstab explicitly mounts the AVB system metadata with avb=vbmeta, and system uses avb=vbmeta_system; system, vendor and product are marked logical. This is consistent with the separate super partition reported in the user's earlier fastboot output, but the fstab itself does not prove every partition exists on every board revision.

A fstab line also references /dev/block/platform/bootdevice/by-name/odmdtbo. The earlier fastboot getvar all output supplied in the project did not include a size for odmdtbo. This is a discrepancy to verify from a read-only Android by-name inventory; do not assume the partition exists solely because the generic fstab references it.

## First-stage init clues

The init executable's printable strings include references to:
- reading an Android fstab from device tree (/fstab, /fstab/compatible);
- loading a default or /odm/etc/fstab;
- handling first-stage mounts;
- AVB verification and chained vbmeta.

This shows the init binary contains code paths for multiple fstab discovery mechanisms. Static strings do not establish which path was selected on this device at runtime.

The ramdisk does not contain a separate EFI loader or an EDK2 image. It is an Android init environment and AVB/fstab setup payload.

## Implications for Redmi9A-Windows

1. The target's Android installation uses an A-only-style partition naming scheme consistent with the earlier slot-count=0 output; the fstab names boot and recovery separately and does not append _a/_b.
2. Android's system/vendor/product volumes are logical partitions, not ordinary fixed partitions to copy directly into a Windows disk layout.
3. The ramdisk provides storage and AVB chain information useful for documenting the existing boot path, but it does not supply UEFI protocols or Windows storage drivers.
4. The fstab is not a Windows partition plan. Keep all Windows partition layout work separate until the firmware and driver path is proven.

## Read-only tool

The project adds tools/ramdisk_inspect.py. It decompresses the ramdisk in memory, parses CPIO newc entries without extracting files, hashes the contents and summarizes fstab lines.

Example:

    python3 tools/ramdisk_inspect.py boot.img --output ramdisk-report.json

Tests use synthetic CPIO/boot-image fixtures; they are parser tests, not device boot tests.
