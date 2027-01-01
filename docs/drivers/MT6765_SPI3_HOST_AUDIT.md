# MT6765 SPI3 host-controller source audit

## Pinned Linux source

Repository: plmzaq2112/dandelion-4.19-purity  
Commit: 3c5cea2ceb92b5044622649d846f36165679c479  
Driver: drivers/spi/spi-mt65xx.c  
DTS: arch/arm/boot/dts/mt6765.dts

The active touch SPI node observed on the Redmi 9A is spi@11013000 and reports compatible mediatek,mt6765-spi. The pinned SoC DTS describes the same controller at 0x11013000 with a 0x1000-byte window, GIC SPI 129 level-low, mediatek,pad-select = <0>, and clock names parent-clk, sel-clk, spi-clk.

## MT6765-specific controller flags

The Linux of_match entry for mediatek,mt6765-spi selects mt6765_compat:

- need_pad_sel = true;
- must_tx = true;
- enhance_timing = true;
- dma_ext = true.

Consequences in the reviewed driver:
- The controller requires a transmit buffer even for receive operations (SPI_MASTER_MUST_TX).
- The controller writes the selected pad value to SPI_PAD_SEL_REG for the device's chip-select.
- Enhanced timing uses SPI_CFG2_REG for SCK high/low timing and the adjusted SPI_CFG0_REG fields for CS hold/setup timing.
- The driver supports extended DMA address registers for this compatible.
- The probe requires the mediatek,pad-select array length to match the controller's chip-select count. The DTS value is one entry, zero.

## Register offsets from the Linux driver

These offsets are relative to the SPI3 base 0x11013000. They are source-derived register offsets, not guessed from the clock provider:

| Register | Offset |
|---|---:|
| SPI_CFG0_REG | 0x0000 |
| SPI_CFG1_REG | 0x0004 |
| SPI_TX_SRC_REG | 0x0008 |
| SPI_RX_DST_REG | 0x000C |
| SPI_TX_DATA_REG | 0x0010 |
| SPI_RX_DATA_REG | 0x0014 |
| SPI_CMD_REG | 0x0018 |
| SPI_STATUS0_REG | 0x001C |
| SPI_STATUS1_REG | 0x0020 |
| SPI_PAD_SEL_REG | 0x0024 |
| SPI_CFG2_REG | 0x0028 |
| SPI_TX_SRC_REG_64 | 0x002C |
| SPI_RX_DST_REG_64 | 0x0030 |

This table is a register-map transcription only. It is not yet an EDK2 MMIO implementation or proof that these registers are safe to access before Linux has initialized the controller.

## Transfer behavior

The Linux driver uses a FIFO of 32 bytes and a maximum packet size of 1024 bytes. The FIFO path splits a transfer into chunks no larger than 32 bytes and advances the transfer from its interrupt handler. DMA is selected only when the transfer is longer than 32 bytes and both TX and RX buffer addresses are 4-byte aligned.

For the Novatek touch path:
- CTP_SPI_WRITE sends short 2- or 3-byte command transactions.
- CTP_SPI_READ is called with len 66 for a 65-byte touch payload. The lower SPI helper adds one dummy byte to the bus transfer, so the wire transfer length is 67 bytes.
- The receive path copies 65 data bytes from the Linux RX buffer starting at offset 2 into the caller's buffer starting at offset 1.
- The NVT read has both TX and RX buffers, but whether the Linux controller takes its DMA or FIFO path depends on the actual alignment of both buffers. Do not assume one path without checking the runtime allocation/layout.

The Linux transfer path configures packet length/loop, mode bits, endian/bit order, timing, CS polarity and DMA flags before starting the controller. A correct UEFI transport must preserve the command/dummy byte semantics and chip-select continuity across each transaction.

## Clock and interrupt dependencies

The Linux probe obtains the three named clocks. It enables spi-clk and explicitly calls clk_set_parent(sel-clk, parent-clk), then disables the clocks before enabling runtime PM. This is the SPI controller behavior; do not confuse it with the separate MSDC1 host clock policy.

The controller interrupt is GIC SPI 129 level-low. This is separate from the touch panel's EINT 13 line. The future UEFI transport needs a controller completion/timeout path for SPI3, while the touch backend separately needs the panel interrupt path.

The clock phandles/IDs in DT are clock-framework identifiers, not register offsets. Their exact provider IDs and Linux-derived TOPCKGEN/INFRACFG register operations are now audited in [MT6765_SPI3_CLOCK.md](MT6765_SPI3_CLOCK.md). The DandelionClockDxe service exposes explicit SPI3 clock operations and does not touch MMIO at driver entry. Its use still requires a SPI3 client and physical handoff validation.

## Porting boundary and remaining work

No SPI3 DXE host driver is implemented by this audit. Before coding it, the port must:
1. Inspect the complete Linux controller interrupt, FIFO and DMA state transitions and decide whether an interrupt-driven FIFO-only EDK2 implementation is sufficient for the 67-byte NVT read.
2. Confirm MMIO access ordering, reset state and ownership at the UEFI handoff; avoid racing a controller still owned by LK/firmware.
3. Connect the audited DandelionClockDxe protocol to the SPI3 host driver; the clock core and DXE service are now implemented and host-tested.
4. Configure SPI3 pinmux using the existing GPIO/pinctrl implementation and source-backed pin definitions.
5. Implement CS0, mode, frequency, dummy-byte, bounded timeout and error handling.
6. Add fake-register/transport tests and an AArch64 EDK2 build fixture before FV integration.

The Linux source audit does not establish that the UEFI environment has the required clock state, pinmux, DMA coherency, IRQ routing or hardware ownership. A compiled driver or a passing fake-transport test is not a physical SPI3 validation.


## Pinned EDK2 SPI stack contract (upstream 692b6e8231ce068766d5c1aa971fee617a74861f)

The repository's AArch64 CI pins upstream EDK2 at `692b6e8231ce068766d5c1aa971fee617a74861f`. That exact revision contains the PI 1.8A SPI stack:

- `MdePkg/Include/Protocol/SpiHc.h`: `EFI_SPI_HC_PROTOCOL`, GUID `C74E5DB2-FA96-4AE2-B399-15977FE3002D`, with `ChipSelect`, `Clock`, and synchronous `Transaction` callbacks.
- `MdePkg/Include/Protocol/SpiIo.h`: transaction types include full-duplex, write-only, read-only and write-then-read.
- `MdePkg/Include/Protocol/SpiConfiguration.h`: board-level bus/peripheral topology, chip-select polarity, clock phase/polarity and maximum frequency.
- `MdeModulePkg/Bus/Spi/SpiHc`: generic host-controller protocol installer, which delegates to `SpiHcPlatformLib`.
- `MdeModulePkg/Bus/Spi/SpiBus`: bus enumerator and `EFI_SPI_IO_PROTOCOL` producer.

The generic SPI bus driver locates `EFI_SPI_HC_PROTOCOL` and `EFI_SPI_CONFIGURATION_PROTOCOL`, then matches each configured bus to the host controller by an identical device path. Therefore a functional SPI3 integration needs both a controller instance and a board SPI configuration provider. Merely installing the host-controller protocol is not enough to create the Novatek SPI I/O handle.

The bus layer asserts CS before calling the host controller's transaction callback and deasserts it after a successful transaction. The SPI3 host callback must not toggle CS between its internal FIFO packets. For the NVT read, the controller receives one 67-byte full-duplex transaction; it must clock all bytes and preserve the single bus-layer CS assertion across the FIFO packet boundaries. The bus layer's write-then-read fallback can split unsupported transaction types into two transactions, so the NVT transport should use the supported full-duplex form with explicit dummy transmit bytes where required.

The controller callback is specified at TPL_NOTIFY and is synchronous to its caller. An interrupt-driven implementation must therefore use a completion mechanism valid at that TPL and must not wait on an event that cannot be signalled at the current TPL. The Linux IRQ handler is useful as a register-state reference, but it cannot be copied mechanically into UEFI. The first UEFI implementation should use a bounded, TPL-correct completion strategy after checking the platform's interrupt dispatch and timer facilities.

## Linux FIFO interrupt state confirmed from pinned source

In the pinned Linux driver, FIFO transfers initialise `xfer_len = min(32, transfer_len)`, prepare the packet and preload TX FIFO. On each controller interrupt the handler reads the RX FIFO for the completed chunk, advances `num_xfered`, configures the next packet and resumes the controller. It finalizes only when `num_xfered == transfer_len`. The interrupt handler determines paused versus idle from STATUS0's pause interrupt status. This confirms that the packet boundaries are internal to one Linux SPI transfer; they are not separate chip-select transactions.

For a 67-byte transfer the FIFO chunks are 32, 32 and 3 bytes. This arithmetic alone does not establish a correct UEFI implementation: packet setup, pause/resume command sequencing, interrupt acknowledgement, status/error handling, RX drain order, and timeout recovery must all be ported and tested from the exact register definitions and controller behavior.

## Current EDK2 integration gap

The current Redmi9A-Windows branch contains the SPI3 clock core and clock DXE service, but its source tree has no SPI3 host-controller DXE, no `EFI_SPI_CONFIGURATION_PROTOCOL` provider, and no SPI bus/host-controller FV integration. The generic upstream SPI modules exist in the pinned EDK2 baseline, not in this platform overlay. These missing pieces are explicit implementation work, not assumed to be supplied by the existing clock driver.

No controller implementation is claimed by this audit. Before enabling the SPI bus stack in the FV, the platform configuration provider must define a verified controller device path and NVT peripheral descriptor (including CS polarity and clock mode); the SPI3 driver must then implement the exact host-controller protocol and pass host tests plus an AArch64 build. Hardware validation remains separate.


## Portable FIFO transfer core added

A hardware-independent transfer bookkeeping core now exists in:

- `DandelionPkg/Include/Library/MtkSpi3FifoCore.h`
- `DandelionPkg/Library/MtkSpi3FifoCoreLib/MtkSpi3FifoCore.c`
- `DandelionPkg/Library/MtkSpi3FifoCoreLib/MtkSpi3FifoCoreLib.inf`
- `tests/c/test_mtk_spi3_fifo_core.c`

It tracks a single transaction, issues chunks of at most the documented 32-byte FIFO depth, rejects overlapping pending chunks and short/oversized completion reports, and requires exact completion before finishing. The 1, 32, 33, 64, 67 and 1024-byte cases are covered, including the NVT 67-byte split (32 + 32 + 3), busy-state handling, incomplete finish and abort.

This is deliberately only a portable bookkeeping core. It does not configure SPI registers, move FIFO data, acknowledge interrupts, implement pause/resume, generate clocks, or manipulate CS. It therefore is not an SPI host controller and does not establish that the NVT device can communicate. CI now compiles and runs this core with strict C11 warnings; that test result is software-only.


## Source anomaly requiring an explicit porting decision

The pinned Linux FIFO function has a nontrivial discrepancy: it sets `mdata->xfer_len = min(32, xfer->len)`, but its initial TX preload computes the word count and remainder from `xfer->len`, not `mdata->xfer_len`. The interrupt continuation path, in contrast, loads only `mdata->xfer_len` bytes for each subsequent packet. For a transfer longer than 32 bytes this means the initial preload attempts to write more than one FIFO window before the first completion interrupt.

Do not silently “correct” this in the UEFI port or assume the Linux code is safe for an unaligned 67-byte FIFO transfer. Before selecting a FIFO preload policy, establish the actual hardware TX FIFO capacity/overflow behavior from the MT6765 controller documentation or a trustworthy register-level implementation, and inspect the target kernel's runtime DMA alignment/path. The portable core currently models only the intended 32-byte packet bookkeeping; it does not validate this Linux preload behavior.

This finding also means the earlier statement that a 67-byte transfer is safely supported by three FIFO packets is only a packet-sequencing observation, not proof that the Linux initial preload or a future UEFI implementation is correct.


## EDK2 SPI stack call-path details (pinned upstream revision)

A direct source read of the pinned EDK2 revision refines the integration contract:

- `MdeModulePkg/Bus/Spi/SpiHc/SpiHcDxe.c` allocates `EFI_SPI_HC_PROTOCOL`, obtains controller attributes/frame mask/maximum transfer size from `GetPlatformSpiHcDetails()`, and installs the host protocol plus the controller device path.
- `MdeModulePkg/Bus/Spi/SpiHc/SpiHc.c` is a platform shim: `ChipSelect()`, `Clock()` and `Transaction()` forward to `PlatformSpiHcChipSelect()`, `PlatformSpiHcClock()` and `PlatformSpiHcTransaction()`. The generic module does not implement MediaTek MMIO/FIFO behavior.
- `MdeModulePkg/Bus/Spi/SpiBus/SpiBusDxe.c` locates both protocols and creates each SPI-I/O child only when the controller path exactly matches a configured `EFI_SPI_BUS.ControllerPath`.
- `SpiBus.c` performs clock setup, asserts CS, calls the HC transaction callback, and deasserts CS only after the callback returns success.

Important error-path consequence: the generic bus code returns immediately when `EFI_SPI_HC_PROTOCOL.Transaction()` reports an error. It does not execute its normal CS-deassert call on that path. The future MTK SPI3 transaction implementation must therefore guarantee controller/CS cleanup on every failure path before returning an error; otherwise a timeout or FIFO fault can leave the NVT peripheral selected.

The SPI HC protocol header explicitly documents `ChipSelect`, `Clock` and `Transaction` as TPL_NOTIFY callbacks. The transaction callback is synchronous from the caller's perspective, even though its documentation describes waiting for hardware completion. Do not call `WaitForEvent()` from this callback: that service requires TPL_APPLICATION. A bounded polling implementation is a candidate only after selecting and validating a monotonic timer source usable at TPL_NOTIFY. This is a design constraint, not yet an implemented completion mechanism.

These findings are based on the exact pinned EDK2 source paths above, not on assumptions about how a generic host controller should behave.


## Target Novatek driver buffer and bus-mode audit

The pinned Linux touch driver `drivers/input/touchscreen/nt36xxx_spi/nt36xxx.c` and its `nt36xxx.h` provide additional concrete details:

- The device is configured for `SPI_MODE_0` and 8 bits per word.
- For the `CONFIG_SPI_MT65XX` path, its `mtk_chip_config` sets `cs_setuptime = 35`; the legacy `CONFIG_MTK_SPI` structure instead contains 10 MHz timing fields and DMA mode. Do not mix the legacy structure with the MT65xx controller's actual configuration path.
- `CTP_SPI_READ(client, buf, 66)` copies the request to `ts->xbuf`, submits a full-duplex transfer with `tx_buf = ts->xbuf`, `rx_buf = ts->rbuf`, and `len = 66 + DUMMY_BYTES = 67), then copies 65 bytes from `rbuf + 2` into `buf + 1`.
- `xbuf` is separately allocated with `kzalloc(NVT_TRANSFER_LEN + 1)`; `rbuf[1025]` is embedded in `struct nvt_ts_data`, and the structure itself is allocated with `kzalloc`.

The SPI3 Linux driver's `can_dma()` requires a transfer longer than 32 bytes and both TX and RX addresses 4-byte aligned. The NVT source therefore shows why the DMA/FIFO choice cannot be inferred merely from the 67-byte length: TX is a kmalloc allocation, while RX is a member array whose exact alignment depends on the compiled structure layout and target ABI/configuration. The checked source does not print either address or prove the member offset is 4-byte aligned. Record the runtime addresses (or derive the exact target build's `offsetof(struct nvt_ts_data, rbuf)`) before deciding whether the 67-byte NVT read exercises DMA or the questionable FIFO preload path.

For the UEFI peripheral descriptor, mode 0 and 8-bit frames are now source-confirmed. A maximum SCK frequency is not established by the MT65xx-specific `cs_setuptime = 35` initializer alone; obtain it from the active device-tree `spi-max-frequency` / controller configuration and retain the distinction between the legacy MTK and MT65xx paths.


## TPL_NOTIFY-safe timebase audit (pinned EDK2)

The pinned upstream implementation provides a concrete candidate for bounded SPI polling:

- `ArmPkg/Library/ArmArchTimerLib/ArmArchTimerLib.c`: `GetPerformanceCounter()` directly returns `ArmGenericTimerGetSystemCount()`; `GetPerformanceCounterProperties()` returns the architectural timer frequency.
- `ArmPkg/Library/ArmGenericTimerPhyCounterLib/ArmGenericTimerPhyCounterLib.c`: `ArmGenericTimerGetSystemCount()` calls `ArmReadCntPct()`, i.e. reads the architectural physical system counter. `ArmGenericTimerGetTimerFreq()` reads `CNTFRQ_EL0` through `ArmReadCntFrq()`.
- The performance-counter read path does not allocate, signal/wait on events, invoke Boot Services, or depend on the per-CPU physical timer interrupt being enabled. It is therefore a source-backed candidate for elapsed-time measurement inside the synchronous SPI HC callback at TPL_NOTIFY, unlike `WaitForEvent()`.

A future host driver can take a start sample from `GetPerformanceCounter()`, obtain the frequency from `GetPerformanceCounterProperties()`, and enforce a bounded elapsed-tick limit while polling the controller. It must still validate at runtime that CNTFRQ is nonzero and the counter advances after handoff. Convert timeout units with overflow-safe arithmetic; do not assume the DTB's 13 MHz value overrides the live CNTFRQ register.

Important distinction: `CNTP_CTL_EL0` (which the current TimerAudit DXE logs) controls/statuses the per-CPU physical timer interrupt. Its ENABLE/IMASK/ISTATUS bits do not indicate whether the free-running physical system counter `CNTPCT_EL0` is advancing. A successful counter audit must compare successive `CNTPCT_EL0` samples, not infer counter health from CNTP_CTL.

This establishes a viable EDK2 timebase API from source, not a completed SPI timeout implementation. No SPI3 register polling or physical timing test is claimed.


## FIFO/IRQ source re-audit: exact state transitions and unresolved status semantics

A second pass over the complete pinned `spi-mt65xx.c` confirms the following control flow:

1. FIFO start sets `xfer_len = min(32, transfer_len)`, sets `num_xfered = 0`, prepares the transfer, and programs the first packet from that 32-byte `xfer_len`.
2. The initial TX preload is the exception: its word count and remainder are calculated from the entire `xfer->len`. The transfer is only started after this preload.
3. On interrupt, Linux reads STATUS0 and classifies the state as PAUSED only when bit `0x2` is set; otherwise it classifies it as IDLE.
4. RX data is drained for the current `xfer_len`, then `num_xfered` is advanced. If bytes remain, the next `xfer_len` is limited to 32, the next packet is programmed, only that chunk is preloaded into TX FIFO, and the controller is started with ACT (IDLE) or RESUME (PAUSED).
5. Completion is signalled to the SPI framework only when `num_xfered == transfer_len`.

The driver defines `MTK_SPI_MAX_FIFO_SIZE = 32` and `MTK_SPI_PACKET_SIZE = 1024`. Its packet setup for a 32-byte FIFO chunk produces a single 32-byte packet. For a 67-byte FIFO transfer, however, the initial preload attempts 16 32-bit writes plus a final 3-byte write (67 bytes total) before the controller is started, whereas the first programmed packet is only 32 bytes. This is a concrete source-level inconsistency. It strongly warrants treating the FIFO path as untrusted for a 67-byte full-duplex read until hardware behavior or a corrected, independently validated sequence is established; it is not proof of the silicon's overflow response.

STATUS1 is only read by the optional debug register dump in this driver; the transfer state machine does not inspect it. The reviewed source does not establish FIFO occupancy, overflow detection, interrupt acknowledgement semantics, or a recoverable FIFO overflow procedure. Do not invent STATUS1 field meanings or assume STATUS0 is write-one-to-clear / read-to-clear without a register specification.

The current UEFI design should therefore not ship an unqualified FIFO path for NVT reads. DMA could avoid this exact preload path, but only after confirming the actual UEFI buffer alignment, DMA address width/address extension, cache coherency and mapping requirements. The Linux driver's DMA eligibility condition alone does not establish that these conditions hold in UEFI.


## EDK2 host-controller contract: additional source-level constraints

Re-read against the exact upstream EDK2 commit `692b6e8231ce068766d5c1aa971fee617a74861f` (repository `tianocore/edk2`), including `SpiHc.h`, `SpiIo.h`, `SpiConfiguration.h`, `SpiHcPlatformLib.h`, `SpiHcDxe.c` and `SpiBus.c`:

- `EFI_SPI_HC_PROTOCOL` requires the host controller to support full-duplex transfers and an 8-bit frame size. Its `FrameSizeSupportMask` uses bit N-1 for an N-bit frame; the SPI3 instance must advertise bit 7 for the NVT 8-bit mode. `MaximumTransferBytes` must be a real controller limit, not an arbitrary placeholder.
- The host-controller attributes separately advertise write-only, read-only and write-then-read support. If an operation is not advertised, the generic bus layer may emulate it using full-duplex transactions and temporary buffers. The NVT read itself is already full-duplex, so its correctness must not depend on these optional attributes.
- `EFI_SPI_BUS_TRANSACTION` carries both byte counts and both buffer pointers. For full-duplex, the bus layer validates equal read/write byte counts. The controller must clock the complete transaction while receiving the simultaneous input; for the NVT request this is the one 67-byte full-duplex operation described above.
- The SPI bus layer calls the bus clock callback (or HC `Clock`) before asserting CS. It then asserts CS, calls HC `Transaction`, and deasserts CS only after a successful return. If the HC transaction returns an error, the bus layer returns immediately and skips its normal deassert call. Therefore the controller must leave the peripheral deselected and the controller in a known idle state on every error/timeout path; it cannot rely on the bus layer to clean up a failed transaction.
- `SpiHcDxe` obtains `Attributes`, `FrameSizeSupportMask` and `MaximumTransferBytes` through `GetPlatformSpiHcDetails()`, installs `EFI_SPI_HC_PROTOCOL`, and installs the controller device path returned by `GetSpiHcDevicePath()`. The platform library contract is declared in `MdeModulePkg/Include/Library/SpiHcPlatformLib.h` (not MdePkg).
- `SpiBusDxe` matches the host controller and board configuration using equality of the complete controller device paths. The board must expose `EFI_SPI_CONFIGURATION_PROTOCOL` with an `EFI_SPI_BUS` entry referencing that exact path. A controller protocol without a matching board bus entry will not produce the NVT `EFI_SPI_IO_PROTOCOL` child.

These constraints refine the integration design but do not resolve the MT6765 FIFO preload anomaly, DMA mapping/coherency requirements, chip-select electrical polarity, clock rate, or UEFI handoff ownership. No SPI3 host driver or board configuration provider is implemented by this documentation update.


## NVT buffer layout and DMA eligibility: source-backed limits

Re-audited the pinned NVT source `drivers/input/touchscreen/nt36xxx_spi/nt36xxx.c` and `nt36xxx.h` at Linux commit `3c5cea2ceb92b5044622649d846f36165679c479`:

- The active NVT driver sets 8 bits per word and `SPI_MODE_0`. Under `CONFIG_SPI_MT65XX`, its `mtk_chip_config` sets `cs_setuptime = 35`; this is the MT65xx configuration structure, not the legacy `mt_chip_conf` timing structure.
- `ts->xbuf` is a separately allocated `kzalloc(NVT_TRANSFER_LEN + 1)` buffer, with `NVT_TRANSFER_LEN = 63 * 1024`. Its base is allocator-provided; the source does not explicitly request a 4-byte alignment contract.
- RX storage is `rbuf[1025]`, an inline byte array inside `struct nvt_ts_data`. The source does not declare this member with an explicit alignment attribute. Its actual address alignment depends on the compiled structure layout and allocation base; it cannot be inferred from the member declaration alone.
- `spi_read_write()` uses `xbuf` as TX and `rbuf` as RX for reads, and sends `len + 1` bytes to account for the one dummy byte. `CTP_SPI_READ()` then copies `len - 1` bytes from `rbuf + 2` into the caller's buffer.
- The MT6765 SPI driver's `can_dma()` predicate is strictly: transfer length greater than 32 bytes, TX pointer 4-byte aligned, and RX pointer 4-byte aligned. Consequently a 67-byte NVT read takes DMA only if both actual addresses satisfy that test; otherwise it takes the FIFO path with the previously documented oversized initial TX preload. The pinned source does not prove which branch a particular target kernel build takes because the compiled `offsetof(struct nvt_ts_data, rbuf)` and runtime address are not supplied here.
- The MT6765 compatibility data enables `dma_ext`; the driver programs upper address bits through `SPI_TX_SRC_REG_64` and `SPI_RX_DST_REG_64`, and requests a 36-bit DMA mask. A failed `dma_set_mask()` is logged but does not abort probe. The transfer path uses `sg_dma_address()` / `sg_dma_len()` from Linux scatterlists, i.e. DMA-mapped addresses and lengths supplied by the Linux SPI/DMA mapping layer—not raw CPU virtual pointers.
- This is not portable to UEFI by copying the buffer pointers into TX_SRC/RX_DST. A UEFI implementation still needs a proven physical/DMA address translation contract, a 36-bit reachability check, cache maintenance for the actual memory attributes, and alignment handling. No generic DMA mapping contract for this non-PCI MT6765 SPI device has yet been established in the platform.

**Implementation consequence:** do not advertise or use DMA in the UEFI host controller yet. Also do not route NVT reads through the current Linux FIFO preload sequence. The unresolved address mapping and RX alignment are concrete blockers, not details to paper over with assumptions.


## EDK2 DMA mapping facilities: viable integration candidate, not yet enabled

The pinned EDK2 tree contains an embedded DMA abstraction that is more appropriate than treating CPU pointers as device addresses:

- `EmbeddedPkg/Include/Library/DmaLib.h` defines `DmaMap()`, `DmaUnmap()`, `DmaAllocateBuffer()` and `DmaAllocateAlignedBuffer()`. Its documented contract explicitly converts a host buffer to a device address, tracks a mapping token, and completes cache/bounce-buffer handling on unmap.
- `EmbeddedPkg/Library/NonCoherentDmaLib` implements this class using `PcdDmaDeviceOffset`, `PcdDmaDeviceLimit` and `EFI_CPU_ARCH_PROTOCOL`. It obtains `DmaBufferAlignment` from the CPU protocol and performs cache maintenance. For a cached, misaligned device-write (RX) buffer it can use an aligned double buffer; for host addresses outside the device limit it can allocate a bounce buffer.
- `ArmPkg/Drivers/CpuDxe/CpuDxe.c` initializes the CPU protocol's `DmaBufferAlignment` from `ArmCacheWritebackGranule()`. The required alignment is therefore a runtime CPU/cache property, not safely hard-coded as the SPI driver's 4-byte Linux predicate.
- The generic DMA library does not establish this board's device-address translation. Its default `PcdDmaDeviceOffset` is zero and `PcdDmaDeviceLimit` is a generic default; the MT6765 SPI controller's Linux driver requests a 36-bit DMA mask. A platform binding would need an explicit, reviewed 36-bit device limit and confirmation that the SPI DMA master sees the expected system physical addresses (or a documented offset/translation).
- The current Dandelion device DSC has no `DmaLib` mapping. The generic library is not automatically available to a new SPI driver merely because its header exists in the EDK2 tree.

A future DMA implementation can use persistent, aligned common buffers allocated during DXE initialization, map them with `MapOperationBusMasterCommonBuffer`, and retain their mapping tokens for the controller lifetime. This avoids allocating/mapping buffers inside the SPI `Transaction()` callback, which runs at `TPL_NOTIFY`. The NVT TX bytes would be copied into the TX common buffer and the received bytes copied out of the RX common buffer after completion. This remains a design candidate: it still requires confirming the platform DMA address window/offset, common-buffer memory attributes, controller completion/interrupt semantics, and safe controller reset/CS cleanup.

No DmaLib binding, PCD change, DMA register programming, or SPI3 driver code was added by this audit.



## Exact NonCoherentDmaLib contract at the pinned EDK2 revision

Re-audited the implementation, not just the DmaLib declarations, at upstream commit `692b6e8231ce068766d5c1aa971fee617a74861f`:

- `DmaMap()` computes the device address as `(UINTN)HostAddress + PcdDmaDeviceOffset`. It does not discover a device-specific IOMMU mapping or translate through a bus protocol.
- The effective highest host address is `PcdDmaDeviceLimit - PcdDmaDeviceOffset`; the constructor asserts that the device limit is strictly greater than the offset. The generic DEC default is offset zero and limit `0xFFFFFFFFFFFFFFFF`, which is not an MT6765 36-bit DMA policy.
- For host ranges outside that limit, ordinary BusMasterRead/Write operations use an aligned bounce allocation; CommonBuffer mapping is rejected. The bounce path cannot be treated as an in-place common buffer.
- For an unaligned or non-cache-line-sized BusMasterWrite into cached memory, the implementation creates an aligned double buffer and copies received bytes back during `DmaUnmap()`. This can allocate memory and use Boot Services; it is not suitable to call casually from the SPI HC `Transaction()` callback at TPL_NOTIFY.
- `MapOperationBusMasterCommonBuffer` is supported only for memory allocated through `DmaAllocateBuffer()` / `DmaAllocateAlignedBuffer()`. Those functions remap the allocated pages to WC or UC, depending on GCD capabilities, and restore the original attributes when freed. Cached ordinary pool memory is not a valid common buffer.
- On AArch64, CpuDxe sets `EFI_CPU_ARCH_PROTOCOL.DmaBufferAlignment` from `ArmCacheWritebackGranule()`. This is the cache writeback granule, not a Linux hard-coded 4-byte alignment rule.
- The NonCoherentDmaLib constructor requires the CPU Arch Protocol and reads the DMA offset/limit PCDs. A driver binding must therefore select this library explicitly and provide a platform-reviewed PCD policy; the existence of the API header alone does not provide either.

**SPI3 consequence:** persistent common buffers allocated during driver initialization remain a possible design, but only after the actual SPI DMA address width and translation are proven. The driver must validate the mapped device address and end address against the controller's implemented address bits before programming TX_SRC/RX_DST and the extension registers. It must keep the mapping alive for the complete DMA operation and unmap only after the controller is confirmed idle. If this platform cannot prove the address window, DMA must remain disabled and the FIFO path must not be enabled until its preload/overflow behavior is resolved.

No PCD value, DmaLib binding, DMA register write, or hardware capability was inferred from the generic EDK2 defaults. This section is a source audit, not a DMA implementation or hardware validation.


## Target Linux NVT buffer allocation and DMA selection re-check

At the pinned kernel commit, the exact NVT allocation path is:

- `nvt_ts_probe()` allocates the whole `struct nvt_ts_data` with `kzalloc(sizeof(struct nvt_ts_data), GFP_KERNEL)`.
- `struct nvt_ts_data` embeds `uint8_t rbuf[1025]`; the RX address is therefore `(uint8_t *)ts + offsetof(struct nvt_ts_data, rbuf)`, not a separately allocated DMA buffer.
- The same probe allocates `ts->xbuf` separately with `kzalloc(NVT_TRANSFER_LEN + 1, GFP_KERNEL)`, where `NVT_TRANSFER_LEN = 63 * 1024`. It is not allocated with `GFP_DMA`.
- `spi_read_write()` copies the command/request into `ts->xbuf`; for reads it submits one `spi_transfer` with both `tx_buf = ts->xbuf` and `rx_buf = ts->rbuf`, and `len = requested_len + 1`.
- `mtk_spi_can_dma()` chooses DMA only when the transfer length is greater than 32 and both actual buffer pointers are 4-byte aligned. The 67-byte point-data read is therefore DMA only if both runtime addresses satisfy this predicate.
- The controller probe calls `dma_set_mask(DMA_BIT_MASK(addr_bits))`; MT6765's `dma_ext` compatible selects `DMA_ADDR_EXT_BITS`. This is a Linux DMA API mask, not proof that CPU virtual addresses can be written directly into the controller registers.

The source does not establish the numeric runtime alignment of `ts->rbuf`: it depends on the compiled structure layout and allocation address. The source also does not establish the DMA address returned by the Linux DMA API for either buffer. No deterministic claim that NVT uses FIFO or DMA for the 67-byte read is justified without target-runtime evidence (for example, instrumented kernel logging of the chosen path and mapped DMA addresses).

**Porting consequence:** a UEFI implementation must not reproduce the Linux pointer-alignment predicate as its DMA eligibility test. It must use the EDK2 mapping result, validate the device address width, and satisfy the controller/cache requirements. The Linux source gives us the logical full-duplex transfer shape and its DMA-selection predicate only; it does not supply a UEFI DMA mapping contract.


## MT6765 extended DMA address registers

The pinned Linux controller source defines `DMA_ADDR_EXT_BITS = 36` and `DMA_ADDR_DEF_BITS = 32`. The MT6765 compatible selects the 36-bit mask and, when the kernel is built with `CONFIG_ARCH_DMA_ADDR_T_64BIT`, writes the upper 32 bits of the mapped TX/RX DMA addresses to `SPI_TX_SRC_REG_64` (0x2C) and `SPI_RX_DST_REG_64` (0x30). The lower address words are programmed through the normal TX_SRC/RX_DST registers.

This proves the Linux driver's declared DMA address width and register programming path. It does not prove that the UEFI firmware's system physical addresses are identical to the Linux DMA addresses, that the EDK2 platform should use offset zero, or that the upper registers are safe to touch before controller ownership is established. The UEFI driver must validate both mapped address ranges against the 36-bit limit and program upper registers only as part of a separately validated DMA transaction.
