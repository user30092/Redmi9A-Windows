# Dandelion PEI memory map validation

## Why this is PEI, not DXE

The platform's memory descriptors are consumed by PrePi before DXE starts. MemoryInitPeiLib creates the resource and memory-allocation HOBs and supplies the MMU region table. A DXE driver cannot retroactively make the earlier PEI memory map safe. The implementation therefore overrides MemoryInitPeiLib for the dandelion SEC module.

## Loader FDT handoff

The ARM64 Linux boot protocol supplies the FDT pointer in x0. BootShim does not repurpose x0 while locating and branching to the appended FV. The dandelion PrePi entry assembly preserves x0 in x20 and passes it to CEntryPoint. The platform-specific build flag DANDELION_FDT_MEMORY_MAP enables the FDT-aware MemoryPeim signature; other users of the pinned fork retain the legacy two-argument path.

The FDT is validated before any platform memory HOBs are published. Invalid headers, a missing memory node, unexpected cell widths, multiple non-supported memory tuples, or a mismatch with the platform RAM PCDs stop initialization. There is no fallback to an assumed 2-GiB map.

## Fixed reservations represented in the static map

The OrangeFox live FDT declares one RAM range: 0x40000000 + 0x80000000. Its fixed reserved-memory nodes include:

- TEE: 0x70000000 + 0x02A00000;
- framebuffer: 0x7EC50000 + 0x00FB0000;
- TEE secure memory: 0x7FC00000 + 0x00200000;
- SSPM: 0x7FF00000 + 0x000C0000;
- log_store: 0x7FFC0000 + 0x00040000;
- RAM console, PStore and minirdump in 0x47C80000–0x47D80000;
- ATF: 0x47D80000 + 0x00050000;
- TEE log: 0xBFC00000 + 0x00020000;
- ATF log: 0xBFE00000 + 0x00040000;
- ATF ramdump: 0xBFF70000 + 0x00080000;
- DRAMC: 0xBFFFF000 + 0x00001000.

The static descriptor map in the pinned MT6765Pkg fork was extended to reserve the TEE and upper DRAM log/ramdump/DRAMC regions. Existing conservative reservations cover the framebuffer/TEE secure memory/SSPM/log_store group and the RAM console/PStore/minirdump group.

At boot, the validator checks that the FDT RAM base and size exactly match PcdSystemMemoryBase/PcdSystemMemorySize, that the static descriptors cover the complete RAM range without gaps or overlaps, and that every fixed reserved-memory reg tuple and every overlapping FDT reserve-map entry is covered by EFI_RESOURCE_MEMORY_RESERVED descriptors. A mismatch fails closed before MMU setup and HOB publication.

## Dynamic reserved-memory requests

The live FDT also contains enabled reserved-memory children with size/alloc-ranges but no reg property. Their addresses are not fixed in the supplied FDT. The validator does not invent addresses or label those ranges as fixed carveouts: it now returns EFI_UNSUPPORTED before publishing the platform memory HOBs. This is deliberately fail-closed. It prevents DXE/Windows from treating an incompletely described DRAM range as available while a firmware service may own a dynamic reservation. Support can be added only after the LK/BootShim handoff contract identifies who resolves each request and supplies verifiable physical ranges.

The 13 System RAM intervals in OrangeFox /proc/iomem are a runtime Linux view. They are not copied as the UEFI map because they include Linux-time allocations and are not the LK-to-UEFI handoff map.

## Tests and verification

- DandelionMemoryMapCoreLib checks contiguous descriptor coverage, gap/overlap rejection, reservation coverage, and integer overflow.
- tests/c/test_dandelion_memory_map_core.c covers the portable range logic.
- The full Dandelion EDK2 workflow builds the PEI library through the active dandelion DSC and the pinned MT6765Pkg fork.

A successful build or CI run does not prove that LK passes a valid FDT pointer on the physical handset. The first hardware test must confirm the PrePi FDT pointer and the validation log on the target. No hardware validation is claimed by this implementation.
