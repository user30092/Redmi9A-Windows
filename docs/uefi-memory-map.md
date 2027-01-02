# UEFI memory map and FDT reservation policy

**Status:** source audit / design decision. This document does not claim that the
map has been validated on physical Redmi 9A hardware.

**Audited revisions**

- Main repository: `user30092/Redmi9A-Windows`
- Branch: `port/edk2-blossom-dandelion`
- Main HEAD at audit: `ce9053504c1693d90ba1ca2919e712cee06b4cd7`
- Submodule: `vendor/edk2-blossom`
- Submodule URL: `https://github.com/user30092/edk2-blossom.git`
- Submodule gitlink: `f180ba4f424787379ba38c95c65d43d2899db720`
- Map source: `MT6765Pkg/Include/Configuration/DeviceMemoryMap.h` at the
  submodule revision above.
- PEI validator: `DandelionPkg/Library/DandelionMemoryMapPeiLib/DandelionMemoryMapPeiLib.c`
- Interval helpers: `DandelionPkg/Library/DandelionMemoryMapCoreLib/DandelionMemoryMapCore.c`

## 1. Decision summary

1. Keep the platform's explicit, source-controlled memory map as the authority
   for HOB and MMU construction. Do not copy a different map from a reference
   repository without auditing the exact submodule revision used by this build.
2. Keep FDT validation fail-closed. A reservation not represented by a reserved
   descriptor is a real map-contract mismatch, not a reason to disable the check.
3. Do not infer the physical address of a dynamic `/reserved-memory` request
   from `size`, `alignment`, or `alloc-ranges`. These properties describe an
   allocation request, not the address chosen by LK/BootShim or secure firmware.
4. Do not silently convert an FDT reservation into conventional RAM. A future
   implementation may split a conventional descriptor and emit matching
   reserved HOB/MMU entries only after the reservation's ownership, mapping
   requirements, and lifetime are established.
5. The reported `0x7C000000 + 0x400000` range is inside the current HLOS High
   Upper conventional-memory descriptor. The source of that reservation is not
   identified by the log alone. The same generic diagnostic is used for
   `/reserved-memory/reg` entries and FDT `/memreserve/` entries.

## 2. Current submodule map

The following table is transcribed from the exact submodule gitlink revision
listed above. End addresses are exclusive.

| Region | Base | Length | End (exclusive) | Current treatment |
|---|---:|---:|---:|---|
| MMIO peripherals | `0x00000000` | `0x40000000` | `0x40000000` | MMIO, uncached |
| HLOS Low | `0x40000000` | `0x00C00000` | `0x40C00000` | Conventional |
| UEFI Stack | `0x40C00000` | `0x00040000` | `0x40C40000` | Boot-services data |
| CPU Vectors | `0x40C40000` | `0x00010000` | `0x40C50000` | Boot-services code |
| HLOS Mid | `0x40C50000` | `0x06B30000` | `0x47780000` | Conventional |
| MTK NoMap Reserved | `0x47780000` | `0x00600000` | `0x47D80000` | Reserved, omitted from MMU table |
| ATF NoMap Reserved | `0x47D80000` | `0x00050000` | `0x47DD0000` | Reserved, omitted from MMU table |
| HLOS Main | `0x47DD0000` | `0x08230000` | `0x50000000` | Conventional |
| UEFI FD | `0x50000000` | `0x01000000` | `0x51000000` | Boot-services code |
| HLOS High Lower | `0x51000000` | `0x1F000000` | `0x70000000` | Conventional |
| TEE NoMap Reserved | `0x70000000` | `0x02A00000` | `0x72A00000` | Reserved, omitted from MMU table |
| HLOS High Upper | `0x72A00000` | `0x0C250000` | `0x7EC50000` | Conventional |
| Framebuffer NoMap | `0x7EC50000` | `0x00FB0000` | `0x7FC00000` | Reserved, omitted from MMU table |
| TEE Secure NoMap | `0x7FC00000` | `0x00200000` | `0x7FE00000` | Reserved, omitted from MMU table |
| HLOS High Gap | `0x7FE00000` | `0x00100000` | `0x7FF00000` | Conventional |
| SSPM NoMap | `0x7FF00000` | `0x000C0000` | `0x7FFC0000` | Reserved, omitted from MMU table |
| log_store Reserved | `0x7FFC0000` | `0x00040000` | `0x80000000` | Reserved HOB, mapped |
| HLOS Extended Lower | `0x80000000` | `0x3FC00000` | `0xBFC00000` | Conventional |
| TEE Log NoMap | `0xBFC00000` | `0x00020000` | `0xBFC20000` | Reserved, omitted from MMU table |
| HLOS Extended Mid 1 | `0xBFC20000` | `0x001E0000` | `0xBFE00000` | Conventional |
| ATF Log NoMap | `0xBFE00000` | `0x00040000` | `0xBFE40000` | Reserved, omitted from MMU table |
| HLOS Extended Mid 2 | `0xBFE40000` | `0x00130000` | `0xBFF70000` | Conventional |
| ATF Ramdump NoMap | `0xBFF70000` | `0x00080000` | `0xBFFF0000` | Reserved, omitted from MMU table |
| HLOS Extended Upper | `0xBFFF0000` | `0x0000F000` | `0xBFFFF000` | Conventional |
| DRAMC NoMap | `0xBFFFF000` | `0x00001000` | `0xC0000000` | Reserved, omitted from MMU table |

The map covers physical address space `0x40000000–0xC0000000` (2 GiB) as
described by the source table. It also describes the MMIO window below
`0x40000000`. The table's comments say this configuration is for dandelion;
they do not establish that every bootloader/FDT revision hands UEFI this exact
RAM topology.

### Stack, vectors and firmware volume

The three requested locations are present in the current submodule table:

- UEFI stack: `0x40C00000 + 0x40000`.
- CPU vectors: `0x40C40000 + 0x10000`.
- UEFI FD: `0x50000000 + 0x01000000`.

These are source-level map facts, not proof that the bootloader leaves those
ranges available at runtime. Before changing their ownership, check the exact
handoff FDT and the firmware image placement contract.

## 3. Analysis of the 0x7C000000 failure

Observed diagnostic:

```text
DandelionMemoryMap: FDT reservation not covered by reserved HOB:
  0x7C000000 + 0x400000
DandelionMemoryMap: FDT/map validation failed: Security Violation
Failed to configure MMU
```

The current map has:

```text
HLOS High Upper  0x72A00000 + 0x0C250000
                 [0x72A00000, 0x7EC50000)
```

Therefore the interval `[0x7C000000, 0x7C400000)` is currently classified as
conventional memory. It is not covered by any `EFI_RESOURCE_MEMORY_RESERVED`
descriptor in this map.

This is sufficient to explain the validation failure, but not sufficient to
identify who reserved the range or why. In particular, the PEI code calls
`ValidateReservedRange()` from two separate paths:

- Child nodes of `/reserved-memory` that contain a fixed `reg` property.
- Entries in the FDT `/memreserve/` table.

Both paths currently use the same diagnostic text. The log therefore does not
distinguish the origin. Do not label the range as framebuffer, TEE, modem,
SSPM, or any other owner without inspecting the actual FDT passed to
`MemoryPeim()`.

### Required diagnostic improvement

When debugging this failure, report at least:

- Reservation source: `/memreserve/` or `/reserved-memory`.
- Full node path for a `reg` reservation.
- Node `compatible`, if present.
- Whether `no-map` is present.
- Exact base, size and checked end address.
- The descriptor(s) that overlap the range and their resource/HOB attributes.

The diagnostic must not dump arbitrary FDT strings without checking property
lengths and termination. A malformed property remains a compromised-data
failure.

## 4. FDT validation behavior in the current PEI code

The current PEI validator performs these checks before emitting HOBs or
configuring the MMU:

1. Checks the FDT header.
2. Builds a validation view from the static descriptor table.
3. Requires one memory node and a single `reg` tuple.
4. Requires FDT RAM base and size to equal
   `PcdSystemMemoryBase` and `PcdSystemMemorySize`.
5. Requires the static descriptor ranges to cover that RAM interval without
   gaps or overlaps.
6. For fixed `/reserved-memory` children, requires every `reg` interval to
   be covered by reserved descriptors. If the child has `no-map`, the full
   interval must also be covered by descriptors marked NoMap.
7. For FDT `/memreserve/` entries, clips the interval to the platform RAM
   window and requires the in-RAM portion to be covered by reserved
   descriptors. `/memreserve/` does not itself imply `no-map`.
8. Validates dynamic reservation request syntax, then rejects enabled dynamic
   requests that have no fixed `reg` with `EFI_UNSUPPORTED`.

Important distinction: this code is a validator, not a reservation allocator.
It does not split conventional descriptors, synthesize new reserved HOBs, or
choose addresses for dynamic requests. HOBs and the MMU table are subsequently
built from the static descriptor array.

The current core helper `DandelionMemoryRangeIsReserved()` accepts coverage by
one or more adjacent reserved descriptors. The NoMap helper separately checks
that a range is fully covered by NoMap descriptors. Neither helper mutates the
map.

## 5. Linux DTS is not the UEFI handoff FDT

The Linux source tree previously audited for this project contains an MT6765
memory declaration of `0x40000000 + 0x20000000` (512 MiB), while the current
UEFI map is configured for `0x40000000 + 0x80000000` (2 GiB). The same DTS
contains dynamic reserved-memory requests, including shared-memory and
wireless/consys regions, expressed with `size`, `alignment`, and/or
`alloc-ranges`.

This difference is a warning that source DTS, built DTB, applied DTBO and
runtime FDT may not be identical. It is not proof that the UEFI map is wrong,
nor proof that the runtime FDT has 512 MiB. The exact FDT pointer passed to
`MemoryPeim()` is the authoritative input for this validation.

For every dynamic reservation, the Linux allocator's eventual physical
address must not be reverse-engineered from its permitted allocation range.
The UEFI handoff may have been produced by a different stage and allocator.

## 6. Safe implementation strategy

### Phase A — identify the failing reservation

- Capture the exact FDT handed to UEFI, before it is modified or freed.
- Decode its header, root cell widths, memory node, `/memreserve/` table and
  all active `/reserved-memory` children.
- Record the complete property set for the reservation covering
  `0x7C000000–0x7C400000`.
- Compare the FDT with the source DTS, compiled DTB and applied DTBO. Treat
  each artifact as a separate revisioned input.
- Establish the owner and lifetime of the region from the producing boot
  stage, not from its address alone.

### Phase B — select the correct map representation

For a fixed reservation whose ownership is confirmed:

- If firmware/secure software requires the region to be inaccessible to the
  normal world, represent it as a reserved NoMap descriptor.
- If the region is reserved but must remain mapped, represent it as a reserved
  descriptor with the required memory attributes; do not mark it NoMap merely
  because it appears in `/memreserve/`.
- Split the containing conventional descriptor at the exact reservation
  boundaries. Preserve all unaffected bytes and descriptor ordering.
- Ensure the resulting resource HOBs, memory allocation HOBs and MMU table
  agree. In particular, a NoMap reservation must not be inserted into the
  MMU table by the current `HobOnlyNoCacheSetting` path.
- Reject zero-length, overflowing, out-of-DRAM, overlapping or contradictory
  reservations.

For dynamic reservations:

- Keep the current fail-closed behavior until the firmware handoff contract
  proves whether the allocation has already occurred and supplies its actual
  base and size.
- Do not turn `alloc-ranges` into a guessed reservation.
- Do not silently ignore unsupported active dynamic nodes.

### Phase C — tests required before integration

Add host-side tests for a pure interval transformation/validation layer:

- Reservation wholly inside one conventional descriptor.
- Reservation spanning multiple adjacent descriptors.
- Reservation at the start/end of a descriptor.
- Multiple disjoint reservations in one conventional descriptor.
- Adjacent reservations and adjacent conventional fragments.
- Reservation outside DRAM.
- Zero size and integer overflow.
- Overlap with an existing reserved region.
- Conflicting NoMap requirements.
- Descriptor-capacity exhaustion.
- Preservation of the exact total RAM coverage (no gaps, no overlaps).
- Resulting reserved and NoMap coverage checks.
- MMU-table generation excludes NoMap regions and includes mapped reserved
  regions only where explicitly intended.

Add FDT parser tests separately for `/memreserve/`, fixed `reg`, dynamic
`size`/`alloc-ranges`, disabled nodes, malformed cell counts, malformed
tuple lengths and unterminated strings.

Do not integrate a transformation into PEI until the pure helper tests pass
and the HOB/MMU output can be validated against the same transformed map.

## 7. Acceptance criteria

A change is ready for firmware integration only when all of the following hold:

- The exact source FDT reservation is identified.
- Its owner and mapping requirement are documented.
- The resulting descriptor map is sorted, contiguous across the declared RAM
  interval, and free of overlap or arithmetic overflow.
- Every active fixed FDT reservation is represented with correct resource and
  NoMap semantics.
- Every active dynamic reservation is either resolved using verified
  handoff data or rejected explicitly.
- HOB and MMU outputs are tested against the transformed descriptor map.
- Host tests and the platform build/CI pass.
- Hardware testing is reported separately from build and CI results.

## 8. Current unresolved items

- The exact runtime FDT that produced the `0x7C000000 + 0x400000` diagnostic
  has not yet been captured in this audit.
- The log does not reveal whether the entry came from `/memreserve/` or a
  fixed `/reserved-memory/reg` node.
- The physical owner and lifetime of the 4 MiB range are not established.
- The 512 MiB Linux source-DTS declaration and 2 GiB UEFI map need to be
  reconciled against the runtime handoff FDT and board memory configuration.
- No new PEI transformation, firmware build, CI run or hardware test is claimed
  by this document.

## References

- [Main repository, audited branch](https://github.com/user30092/Redmi9A-Windows/tree/port/edk2-blossom-dandelion)
- [Exact submodule revision](https://github.com/user30092/edk2-blossom/tree/f180ba4f424787379ba38c95c65d43d2899db720)
- [DeviceMemoryMap.h at the exact submodule revision](https://github.com/user30092/edk2-blossom/blob/f180ba4f424787379ba38c95c65d43d2899db720/MT6765Pkg/Include/Configuration/DeviceMemoryMap.h)
- [DandelionMemoryMapPeiLib.c](https://github.com/user30092/Redmi9A-Windows/blob/ce9053504c1693d90ba1ca2919e712cee06b4cd7/DandelionPkg/Library/DandelionMemoryMapPeiLib/DandelionMemoryMapPeiLib.c)
- [DandelionMemoryMapCore.c](https://github.com/user30092/Redmi9A-Windows/blob/ce9053504c1693d90ba1ca2919e712cee06b4cd7/DandelionPkg/Library/DandelionMemoryMapCoreLib/DandelionMemoryMapCore.c)
