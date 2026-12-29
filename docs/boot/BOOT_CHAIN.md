# Boot-chain research

## Objective

Establish the actual boot sequence on this exact Redmi 9A before designing a UEFI handoff. The presence of an unlocked Android bootloader does **not** establish that the device implements UEFI or can directly launch Windows Boot Manager.

## Questions to resolve

1. Which Boot ROM and MediaTek preloader stages are present?
2. Which second-stage bootloader is used by this firmware (for example, LK or a vendor-modified variant)?
3. Which boot image format, header version, page size and boot arguments are used?
4. Is there an existing AArch64 UEFI implementation for this exact board?
5. What memory map, timer, interrupt controller, storage and console interfaces can be provided to a UEFI environment?
6. Can a UEFI payload be launched without modifying irreversible or poorly recoverable boot stages?

## Research sequence

1. Collect read-only firmware and bootloader metadata.
2. Back up the partition table and all accessible critical partitions.
3. Identify the exact board and firmware build.
4. Inspect existing open-source device support for the exact codename and SoC.
5. Document a possible chain from vendor bootloader to UEFI to Windows Boot Manager.
6. Validate recovery before any write operation.

## Current status

**Not established:** UEFI availability, a working EDK2 platform port, Windows Boot Manager launch, or Windows kernel startup.

## Safety

Do not flash a generic MediaTek preloader, LK, GPT or boot image from a related device. Do not erase the stock firmware until a complete, verified recovery route exists.
