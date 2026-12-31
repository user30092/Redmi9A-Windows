# ARM64 BootShim implementation and validation

## Scope

The project now carries a small, parameterized AArch64 assembly BootShim based
on the inspected xiaomi-blossom-dev/edk2-mt6765 source snapshot. It implements
only the narrow handoff mechanism:

1. expose the ARM64 Linux Image-compatible header expected by the vendor boot
   path;
2. locate the firmware payload appended immediately after the shim;
3. copy the configured number of bytes to the explicitly configured
   destination, in 16-byte chunks;
4. branch to that destination.

It does not initialize DRAM, configure clocks, initialize GIC/PSCI, create UEFI
memory descriptors, generate ACPI, initialize the display, or provide Windows
drivers.

## Deliberate safety constraints

- UEFI_BASE and UEFI_SIZE are mandatory build inputs; there is no default.
- UEFI_SIZE must be nonzero and divisible by 16 because the copy loop uses
  fixed 16-byte transfers.
- The reference address 0x50000000 is not selected as a dandelion default.
  Its availability has not been proven against the target's final runtime
  memory map and reserved regions.
- The repository does not package this output into an Android boot image.
- A successful assembly build or host-side blob audit is not evidence that
  LK accepts the image or that it is safe to execute on the handset.

## Build the shim source for a synthetic host-side check

The CI build uses deliberately synthetic values, not a dandelion memory map:

    make -C BootShim UEFI_BASE=0x10000000 UEFI_SIZE=0x1000

Outputs are written under BootShim/build/:
- BootShim.bin — raw shim bytes;
- payload-offset.txt — _Payload symbol offset in the raw image.

The synthetic destination is only for compilation and header-layout testing.
Do not reuse it as a device configuration.

## Validate a concatenated uncompressed blob

Append an exactly sized test payload to the raw shim and run:

    python3 tools/bootshim_audit.py combined.bin --shim-size 0x<PAYLOAD_OFFSET>

The validator checks the ARM64 Image magic, destination and image-size fields,
16-byte copy-loop alignment, and payload bounds. It does not parse the appended
bytes as an EFI firmware volume and does not validate the target memory map.

## Required work before any device integration

- establish the exact final runtime FDT and physical/reserved memory map;
- prove the selected destination range is wholly usable and does not overlap
  firmware, secure-world, modem, framebuffer, kernel, ramdisk or other live
  allocations;
- establish the actual LK image acceptance and entry-state contract;
- build a real Dandelion EDK2 FV whose exact size matches the shim parameter;
- validate the complete boot-image container independently;
- establish a verified recovery route before considering any device test.

No device boot or flash test is claimed by this implementation.
