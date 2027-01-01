# Novatek touch report core

## Evidence and scope

The active Redmi 9A touch SPI client was observed bound to Linux driver NVT-ts; its input device is named NVTCapacitiveTouchScreen. The pinned Linux source is plmzaq2112/dandelion-4.19-purity at commit 3c5cea2ceb92b5044622649d846f36165679c479, primarily nt36xxx.c, nt36xxx.h and nt36xxx_mem_map.h.

This confirms the Novatek driver family is active. It does not yet identify the exact fitted NVT chip: Linux identifies it at runtime by reading six trim-ID bytes at internal address 0x1F64E and matching trim_id_table[]. The exact Redmi chip ID remains unconfirmed until those bytes or equivalent runtime evidence are captured.

## Report layout from nvt_ts_work_func

The Linux handler sets POINT_DATA_LEN to 65 and calls CTP_SPI_READ(..., POINT_DATA_LEN + 1). The helper removes SPI command/dummy framing and copies 65 data bytes to point_data[1..65]. The parser input is therefore the 65-byte payload beginning at point_data[1]:

| Offset in payload | Meaning |
|---:|---|
| 6*n + 0 | Contact ID in bits 7:3; event in bits 2:0 |
| 6*n + 1 | X bits 11:4 |
| 6*n + 2 | Y bits 11:4 |
| 6*n + 3 | X bits 3:0 in high nibble; Y bits 3:0 in low nibble |
| 6*n + 4..5 | Not used by the normal touch path reviewed |

There are ten slots. ID 0 and IDs greater than max_touch_num are ignored. Event 1 means down and event 2 means moving/contact; the Linux path treats other event values as not active. The Linux handler builds a pressed-ID set and releases every slot absent from that set. There is no active-contact count field used by this report loop.

The Linux driver configures input coordinate ranges 0..719 and 0..1599 from defaults 720 x 1600. These are source defaults, also corroborated by the user's read-only getevent -lp output; they are not derived from the firmware-info read routine in the reviewed probe path.

## SPI framing facts (not implemented here)

- CTP_SPI_READ masks the first command byte with 0x7F.
- spi_read_write clocks len + 1 bytes for reads (DUMMY_BYTES = 1) and copies receive bytes starting at rbuf + 2 into caller buf + 1.
- CTP_SPI_WRITE sets bit 7 of the first command byte.
- nvt_set_page(addr) writes { 0xFF, (addr >> 15) & 0xFF, (addr >> 7) & 0xFF } through the write path.
- Linux helpers retry a failed SPI operation up to five times with 20 ms sleeps. This retry policy is documented evidence, not automatically adopted by the UEFI transport.

The EDK2 parser does not perform SPI I/O, page selection, reset, firmware update, handshake, or interrupt acknowledgement. The MT6765 SPI3 host controller and its clock/pinmux dependencies must be implemented and verified separately before this parser can be used by a device driver.

## Additional probe and interrupt findings

- The reviewed Linux header defines the IRQ trigger as rising edge (IRQ_TYPE_EDGE_RISING); the probe copies this compile-time setting into its IRQ request. It is not inferred from the DT interrupt flags.
- NVT_TOUCH_SUPPORT_HW_RST is defined as 0. The optional novatek,reset-gpio parsing and external reset-pin control are compiled out in this configuration. The driver still calls its internal nvt_eng_reset() routine; this is not evidence that the external reset GPIO should be toggled by UEFI.
- The driver identifies a chip by reading six bytes after selecting internal address 0x1F64E and matching trim_id_table[]. Supported entries include NT36675, NT36672A, NT36772, NT36525 and NT36676F families. The live Redmi chip has not yet been mapped to one of these entries because its six bytes have not been captured.
- Although nvt_get_fw_info() can read firmware version and X/Y dimensions, the reviewed probe assigns input ranges from TOUCH_DEFAULT_MAX_WIDTH and TOUCH_DEFAULT_MAX_HEIGHT (720 x 1600). The observed Linux input ranges 0..719 and 0..1599 therefore match the driver's configured defaults.

## Watchdog recovery pattern

Before normal contact parsing, Linux checks the first six report bytes (payload offsets 0..5). Each byte must be either 0xFD or 0xFE. A non-matching report resets the consecutive counter; more than ten matching reports triggers firmware recovery. NvtTouchCheckWatchdogRecovery implements this bounded state machine separately from the stateless contact decoder. It does not perform firmware reload; a future controller backend must decide and implement a safe recovery policy.

## Implemented code

NvtTouchCoreLib is a portable parser with a shared controller-independent contact structure in DandelionTouch.h. It validates the full 65-byte payload, rejects duplicate active IDs and out-of-range coordinates, and emits only active contacts. The common frame contract defines contacts absent from the next frame as released. No pressure or contact-area values are fabricated because the reviewed Linux normal touch path does not decode them from this report.

The previous FtsTouchCoreLib remains an isolated FocalTech-specific parser and is not selected for this handset. Its existence is not evidence that FocalTech is active or supported by the Redmi driver.

## Tests and limits

Host tests cover single/multiple contacts, down/move states, empty/release frames, ignored IDs/events, coordinate bounds, truncated reports, duplicate IDs, output capacity and null arguments. An EDK2 fixture checks AArch64 library linkage.

These tests prove only parser behavior against synthetic reports and EDK2 build compatibility. They do not prove SPI3 operation, interrupt delivery, power sequencing, controller identity, touch input on the handset, or integration into FV. No complete touchscreen DXE driver is claimed.
