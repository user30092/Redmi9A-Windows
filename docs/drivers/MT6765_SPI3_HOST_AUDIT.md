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
