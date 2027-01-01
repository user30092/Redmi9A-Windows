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

The static descriptor map in the pinned MT6765Pkg fork was extended to reserve the TEE and upper DRAM log/ramdump/DRAMC regions. Fixed nodes carrying the FDT no-map property use HobOnlyNoCacheSetting: PEI publishes their reserved resource HOBs but deliberately omits them from the MMU descriptor table. The log_store node has no no-map property, so it remains mapped while still reserved from allocation. The RAM console/PStore/minirdump group is conservatively omitted from the MMU map.

At boot, the validator checks that the FDT RAM base and size exactly match PcdSystemMemoryBase/PcdSystemMemorySize, that the static descriptors cover the complete RAM range without gaps or overlaps, and that every fixed reserved-memory reg tuple and every overlapping FDT reserve-map entry is covered by EFI_RESOURCE_MEMORY_RESERVED descriptors. For reg nodes carrying no-map, it additionally verifies that the complete range is omitted from the MMU descriptor table. A mismatch fails closed before MMU setup and HOB publication.

## Dynamic reserved-memory requests

The live FDT also contains enabled reserved-memory children with size/alloc-ranges but no reg property. These are dynamic allocation requests, not fixed carveouts. The MT6765 Linux source confirms that the Linux reserved-memory subsystem resolves them during early boot: for example, the SSPM reserved-memory callback receives an already resolved `struct reserved_mem` and stores its physical base, while the ZMC callback works with memblock and may return unused portions to memblock. This proves Linux-side allocation semantics; it does not prove that LK/BootShim allocated the same addresses before entering UEFI.

The PEI validator now validates the request syntax before refusing to publish the memory HOBs: size must be present and nonzero, alignment (when present) must be a nonzero power of two, and every alloc-ranges tuple must be well-formed, non-overflowing, and large enough for the request. A node with alloc-ranges but no size is malformed. A valid but unresolved dynamic request still returns EFI_UNSUPPORTED. This remains deliberately conservative because the handoff ownership of the SSPM/SCP/consys/Wi-Fi/TEE shared-memory requests has not been established. We must not assume either that Linux-only requests are firmware-owned or that shared-memory requests are safe for Windows to reuse.

Next evidence required: classify each active compatible against its Linux driver and boot-firmware consumer, and obtain the resolved physical ranges (or proof that the service is not active) from the actual LK/BootShim handoff. Only then can the PEI map safely decide which ranges must be reserved.

The 13 System RAM intervals in OrangeFox /proc/iomem are a runtime Linux view. They are not copied as the UEFI map because they include Linux-time allocations and are not the LK-to-UEFI handoff map.

## Linux allocation evidence\n\nThe pinned MT6765 Linux source was reviewed at commit `8075309658817789e3ba8d73a3adedd42b3b99bf`: `arch/arm64/boot/dts/mediatek/mt6765.dts`, `drivers/misc/mediatek/sspm/sspm_reservedmem.c`, and `drivers/misc/mediatek/zone_movable_cma/single_cma.c`. The SSPM callback consumes the resolved `rmem->base`; ZMC uses `memblock_phys_mem_size()` and returns unused reserved memory with `memblock_free()`/`memblock_add()`. This is Linux allocator behavior, not an LK/UEFI allocation record.\n\n## Tests and verification

- DandelionMemoryMapCoreLib checks contiguous descriptor coverage, gap/overlap rejection, reservation coverage, and integer overflow.
- tests/c/test_dandelion_memory_map_core.c covers the portable range logic.
- The full Dandelion EDK2 workflow builds the PEI library through the active dandelion DSC and the pinned MT6765Pkg fork.

A successful build or CI run does not prove that LK passes a valid FDT pointer on the physical handset. The first hardware test must confirm the PrePi FDT pointer and the validation log on the target. No hardware validation is claimed by this implementation.


## Remaining protection limitation

The pinned ArmLib enum does not provide normal-memory write-back-XN attributes. In the current MT6765Pkg header, WRITE_BACK_XN is still an alias of WRITE_BACK, so ordinary RAM descriptors are not yet guaranteed execute-never. The no-map carveouts are omitted from the MMU map, but this does not solve XN protection for mapped RAM. Do not interpret the descriptor names as proof of XN until the upstream AArch64 MMU attribute support is extended and tested.


## Interpreting Live Linux memory observations

The addresses observed as occupied in OrangeFox/Live Linux must be interpreted according to when and by whom they were claimed. /proc/iomem, System RAM fragments, current page allocations, CMA state and driver allocations describe the running Linux instance. They are not a snapshot of the memory ownership at the earlier LK/BootShim-to-UEFI handoff.

The current evidence therefore uses three separate classes:

1. **Fixed firmware/platform reservations** — ranges explicitly present as reg entries in the handoff FDT's /reserved-memory, FDT reserve-map entries, or independently documented firmware carveouts. These remain reserved in PEI when the evidence confirms they are part of the boot-time contract.
2. **Dynamic reserved-memory requests** — enabled FDT children with size and optional alloc-ranges, but no reg. Their final addresses are selected by the allocator that processes the request. Linux's resolved address is evidence of Linux's allocation, not proof that LK or BootShim had already claimed that same range before UEFI.
3. **Linux-runtime occupancy** — memory that became busy after Linux started, including kernel data, page allocations, driver buffers, CMA allocations and temporary allocations. It must not be copied wholesale into the UEFI static reservation map.

A range seen occupied only in Live Linux must not be promoted to a permanent UEFI reservation without earlier-handoff evidence. Conversely, an address that appears free in /proc/iomem is not proof that it was free at UEFI entry: secure firmware or a boot stage may own it without exposing it as ordinary Linux System RAM.

The present PEI implementation intentionally still fails closed on unresolved active dynamic requests. This is a conservative validation gate, not a claim that every dynamic request is a permanent firmware carveout. The next safe refinement is per-node ownership classification using the exact live FDT node, its compatible, Linux consumer and LK/BootShim consumer, followed by evidence of the pre-UEFI allocation or proof that the request is Linux-only and has no earlier owner. Until that is established, no dynamic range is silently guessed or returned to Windows.

The 13 System RAM intervals from the Live /proc/iomem observation remain runtime evidence only. They are not treated as 13 independent physical RAM banks and are not used to reconstruct the UEFI memory map.
