# MT6765 SPI3 DMA audit

## Scope and pinned sources

This document records the DMA contract needed before implementing the SPI3 host controller. It does not enable DMA and does not claim that DMA works on the Redmi 9A.

- Linux controller driver: `plmzaq2112/dandelion-4.19-purity`, commit `3c5cea2ceb92b5044622649d846f36165679c479`, `drivers/spi/spi-mt65xx.c`.
- EDK2 SPI and DMA baseline: `tianocore/edk2`, commit `692b6e8231ce068766d5c1aa971fee617a74861f`.
- Controller: MT6765 SPI3 at `0x11013000`; DMA address extension registers are at offsets `0x2C` (TX) and `0x30` (RX), as recorded in [MT6765_SPI3_HOST_AUDIT.md](MT6765_SPI3_HOST_AUDIT.md).

## Linux controller address-width contract

The pinned Linux driver declares a 36-bit DMA address width for the MT6765 compatible (`DMA_ADDR_EXT_BITS = 36`, default width 32). With `CONFIG_ARCH_DMA_ADDR_T_64BIT`, it writes the upper 32 bits of the DMA TX and RX addresses to the extension registers:

- TX low address: `SPI_TX_SRC_REG` at `0x08`.
- RX low address: `SPI_RX_DST_REG` at `0x0C`.
- TX upper address: `SPI_TX_SRC_REG_64` at `0x2C`.
- RX upper address: `SPI_RX_DST_REG_64` at `0x30`.

This establishes the Linux driver's register programming convention and declared address width. It does **not** establish that a UEFI physical address equals the device-visible DMA address, that the platform DMA offset is zero, or that a given memory allocation is reachable by SPI3.

Before programming either DMA address, UEFI must validate the complete mapped interval, not just its first byte:

`DeviceAddress < 2^36` and `Length - 1 <= (2^36 - 1) - DeviceAddress`.

The subtraction form avoids overflow in the end-address check. Zero-length transfers must be rejected before this check. The extension registers must be written only from a validated mapping and as part of the corresponding controller transaction; stale upper bits must never be allowed to describe a later transfer.

## Linux NVT transfer shape

The audited Novatek driver embeds its 1025-byte RX buffer in the allocated touch state and allocates its TX buffer separately. Its SPI transfer is full duplex and includes the command/dummy byte. The Linux controller selects DMA only for transfers longer than the 32-byte FIFO and when both runtime TX and RX pointers are 4-byte aligned.

The NVT point-data read is 67 wire bytes. Static source inspection cannot establish the runtime alignment of both allocations or the DMA addresses returned by Linux's DMA API. Therefore it is not valid to claim that this read always uses DMA, nor to copy the Linux CPU-pointer alignment predicate into UEFI.

## EDK2 DMA mapping contract

At the pinned EDK2 revision, `NonCoherentDmaLib` computes a device address from the host address plus `PcdDmaDeviceOffset`; it does not discover an SPI-specific IOMMU translation. Its effective address ceiling is constrained by `PcdDmaDeviceLimit - PcdDmaDeviceOffset`. Generic DEC defaults are not a proof of the MT6765 SPI3 DMA aperture.

Important constraints from the implementation:

1. `DmaMap()` returns the device-visible address. The controller must use this returned address, not the CPU pointer.
2. `MapOperationBusMasterCommonBuffer` is supported only for memory allocated through the DMA library's DMA allocation functions. An arbitrary cached pool buffer is not automatically a valid common buffer.
3. Out-of-range BusMasterRead/Write mappings may use bounce buffers, and unaligned or non-cache-line-sized BusMasterWrite mappings may require a temporary double buffer and copy-back during unmap.
4. Mapping and unmapping can involve allocation, memory attributes and Boot Services. They must not be casually called from the synchronous SPI host-controller `Transaction()` callback, which EDK2 invokes at `TPL_NOTIFY`.
5. AArch64 `DmaBufferAlignment` is derived from the architecture's cache writeback granule. A Linux driver's 4-byte pointer test is not a sufficient EDK2 cache-coherency rule.

A viable future design may allocate persistent, correctly aligned common buffers during driver initialization, map them using the platform DMA library, and retain mappings until the controller is proven idle. This remains conditional on validating the actual MT6765 DMA translation and the platform PCD policy.

## Portable 36-bit range core

A small hardware-independent validator is now present:

- `DandelionPkg/Include/Library/MtkSpi3DmaCore.h`
- `DandelionPkg/Library/MtkSpi3DmaCoreLib/MtkSpi3DmaCore.c`
- `DandelionPkg/Library/MtkSpi3DmaCoreLib/MtkSpi3DmaCoreLib.inf`
- `tests/c/test_mtk_spi3_dma_core.c`

`MtkSpi3DmaValidateAddress()` accepts a device-visible address and nonzero byte length, rejects intervals outside the 36-bit aperture using subtraction-based bounds checking, and returns the low 32-bit and upper address fields for the controller registers. Tests cover the 32-bit boundary, a nonzero upper field, the final legal 36-bit byte, an interval crossing the aperture, zero length, null output and out-of-range values.

The library class is declared in the package DEC and mapped in the active dandelion DSC. This is only an address-range utility: it does not allocate or map DMA buffers, perform cache maintenance, access MMIO, start DMA, or prove that SPI3 can reach the returned address. No SPI3 host controller consumes it yet.

## Safe implementation gates

DMA must remain disabled until all of the following are true:

- The actual UEFI DMA offset and limit are established from the platform configuration and runtime evidence, not copied from generic EDK2 defaults.
- The allocation API and cache attributes satisfy the pinned EDK2 DMA library contract.
- Both TX and RX mapped intervals are checked against the controller's 36-bit limit without integer overflow.
- The implementation documents ordering for low and upper address registers, DMA enable, controller start, completion, and cleanup from the pinned Linux source.
- Timeout and error paths stop the controller and establish idle before unmapping or reusing buffers.
- Host tests cover 32-bit and 36-bit boundary cases, overflow, zero length, and mapping failures.
- AArch64 EDK2 build and FV integration pass; hardware DMA validation is then performed separately on the device.

Until those gates are met, neither the FIFO path nor DMA should be represented as a working SPI3 transport. The existing portable FIFO core only tests chunk bookkeeping; it does not validate the hardware FIFO preload anomaly documented in the SPI3 host audit.

## Evidence boundary

The source audits establish register offsets, Linux address-width intent, Linux buffer-selection predicates, and EDK2 API behavior. They do not establish the Redmi 9A's live UEFI DMA translation, cache state, controller ownership, FIFO overflow behavior, or physical SPI transactions. A passing host test or CI build is software validation only.


## Scatter-gather progression audit

The pinned Linux driver does not assume that one DMA mapping is a single contiguous transfer. mtk_spi_dma_transfer() starts from the first TX and RX scatterlist entries and loads each entry's DMA address and DMA length. mtk_spi_update_mdata_len() chooses the shorter active TX/RX segment when both directions are present; with one direction it uses that direction's current segment length.

For a current segment length greater than 1024 bytes, Linux rounds the iteration length down to a whole multiple of the 1024-byte hardware packet size. For lengths at or below 1024 bytes, it uses the full remaining segment. After an interrupt, Linux advances the active DMA address by the completed iteration length, subtracts that length from each active segment remainder, and advances to sg_next() when a segment remainder reaches zero. It then recalculates the next common iteration, rewrites DMA address registers and restarts the controller. DMA is disabled and the SPI transfer finalized only after both active scatterlist cursors are exhausted.

The portable DMA core now models the arithmetic part of that selection in MtkSpi3DmaSelectSegment() and tests full-duplex segments with unequal lengths, equal segments larger than one packet, a one-direction transfer, short segments that do not need packet rounding, and invalid zero/zero or null-output cases.

This helper deliberately does not own SG pointers, map buffers, advance physical/device addresses, program MMIO, acknowledge interrupts, or prove that the controller interrupt corresponds to a completed DMA iteration. Those operations remain outside the portable core. A future host controller must preserve each mapping's lifetime, validate every device-address interval after each segment transition, and stop/reset the engine before releasing mappings on every error path.

A single first-entry address/length check is insufficient for a multi-entry SG transfer. Every entry and every derived iteration must be checked independently against the 36-bit device aperture. The source audit does not establish how many SG entries the Linux SPI core will produce for the NVT buffers at runtime.
