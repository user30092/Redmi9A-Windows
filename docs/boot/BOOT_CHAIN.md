# Boot-chain research

## Objective

Establish the actual boot sequence on this exact Redmi 9A before designing a UEFI handoff. The presence of an unlocked Android bootloader does not establish that the device implements UEFI or can directly launch Windows Boot Manager.

## Current evidence

A public PostmarketOS research attempt exists for Redmi 9A (dandelion): [SheatNoisette/postmarket_redmi_9a](https://github.com/SheatNoisette/postmarket_redmi_9a). Its README explicitly reports that its custom kernel does not boot because the bootloader does not load the kernel image correctly; the author could not obtain a kernel log. The README also explicitly warns not to flash that PostmarketOS build.

The associated kernel package uses a downstream Android Q kernel source revision, Linux 4.9.190, configured for AArch64 and CONFIG_MACH_MT6765. The inspected configuration has CONFIG_EFI disabled. This is not a UEFI implementation and is not evidence that the kernel can be launched by UEFI.

The reference researcher's device notes describe Android boot-image parameters with a 2048-byte page size. However, the package deviceinfo says header version 0 while the separate SPECS.md says header version 2 and describes a separate DTB. This inconsistency must be resolved from the target handset's own boot image; neither value is accepted as authoritative for this project.

The third-party reference device is identified as EU model M2006C3LG. The target handset's exact model number and board revision have not yet been confirmed, so its partition layout and boot parameters must not be copied.

The repository now includes a read-only [legacy Android boot image inspector](../../tools/bootimg_inspect.py). Its format scope and limitations are documented in [ANDROID_BOOT_IMAGE_AUDIT.md](../research/ANDROID_BOOT_IMAGE_AUDIT.md). It supports header versions 0–2 only and validates file structure; it does not establish that the vendor bootloader will accept an image.

See [POSTMARKET_RESEARCH.md](../research/POSTMARKET_RESEARCH.md) for the source revisions, findings and detailed caveats.

## Questions to resolve

1. Which Boot ROM, preloader and second-stage bootloader binaries are present in the target firmware?
2. Which second-stage bootloader is used by this exact firmware (LK or a vendor-modified variant)?
3. Which boot image format, header version, page size, DTB placement and boot arguments are used by the target's own boot image?
4. Is there an existing AArch64 UEFI implementation for this exact board?
5. What memory map, timer, interrupt controller, storage and console interfaces can be provided to a UEFI environment?
6. Can a diagnostic payload be launched without modifying irreversible or poorly recoverable boot stages?
7. Is there a tested recovery route for this exact model and firmware?

## Research sequence

1. Collect read-only firmware and bootloader metadata.
2. Back up the target's partition table and all accessible critical partitions.
3. Identify the exact board and firmware build.
4. Inspect the matching vendor kernel source and device tree.
5. Establish a reliable custom-kernel boot with observable logs before attempting UEFI.
6. Document a possible chain from vendor bootloader to UEFI to Windows Boot Manager.
7. Validate recovery before any write operation.

## Current status

Not established: target bootloader handoff details, a working custom-kernel boot, UEFI availability, a working EDK2 platform port, Windows Boot Manager launch, or Windows kernel startup.

Known blocker from prior public work: a device-specific Linux experiment built a 4.9.190 AArch64 kernel but did not achieve a successful kernel boot. Its kernel config has EFI disabled.

## Safety

Do not flash a generic MediaTek preloader, LK, GPT or boot image from a related device. Do not use the third-party PostmarketOS images as if they were boot-tested. Do not erase the stock firmware until a complete, verified recovery route exists.
