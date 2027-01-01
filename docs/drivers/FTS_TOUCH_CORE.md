# FocalTech touch report core (isolated, not active on the observed handset)

## Status

A portable, host-testable report parser and EDK2 library instance have been added. This is **not yet a complete touchscreen DXE driver**: SPI3 controller transport, controller reset/power sequencing, interrupt hookup, and publication of an EFI input protocol remain unimplemented and unverified.

## Evidence from the pinned Linux source

Source tree: `plmzaq2112/dandelion-4.19-purity`  
Pinned commit: `3c5cea2ceb92b5044622649d846f36165679c479`

The dandelion board DTS includes `touchscreen.dtsi`. That file describes `touch@0` under `&spi3` with:

- SPI maximum frequency: 9.6 MHz;
- compatible list containing `focaltech,fts`, alongside alternative Novatek, Himax, Ilitek, ChipOne and OmniVision identifiers;
- FocalTech reset GPIO 174;
- FocalTech IRQ GPIO 0;
- interrupt-parent `pio`, interrupt specifier `<13 0x02>`;
- maximum contact count 10;
- display coordinates `<0 0 720 1600>`.

The FocalTech source is under `drivers/input/touchscreen/ft8006s_spi/`. Its core identifies FT8006S in the vendor/panel-selection path and its SPI transport implements a controller-specific framed read/write protocol with three dummy bytes and CRC-16/Kermit on reads.

This is evidence that the vendor source tree contains an FT8006S implementation path. Subsequent read-only runtime inspection on the Redmi 9A showed the SPI client bound to Linux driver `NVT-ts` and registered input device `NVTCapacitiveTouchScreen`. Therefore this FocalTech parser is **not the active controller path for the observed handset** and must not be selected by the Redmi touch driver. It remains isolated as a separately researched parser; the Novatek implementation is documented in `NVT_TOUCH_CORE.md`.

## Implemented portable core

`FtsTouchCoreLib` parses the Linux driver's point-report payload after its SPI transport layer has returned the data bytes:

- validates the ready status nibble (`0x9`);
- bounds the contact count to 10;
- checks payload length before reading records;
- decodes 6-byte contact records, 12-bit X/Y, event, ID, pressure and area;
- rejects invalid event/ID values, duplicate IDs and coordinates outside caller-provided inclusive bounds;
- handles an empty report as a valid all-contacts-released frame.

The parser does not perform SPI I/O, CRC verification, GPIO access, interrupt acknowledgement, reset, power sequencing, firmware update, or coordinate rotation/scaling. The caller must pass the report payload beginning at the Linux driver's `buf[1]` status byte, not the SPI transaction header.

## Tests and build coverage

Host-side C tests cover empty, single-contact, multi-contact, contact-up, maximum inclusive coordinates, invalid status, excessive contact count, truncated payload, invalid event, invalid ID, duplicate ID and output-capacity mismatch.

A small DXE build fixture links the library against the pinned EDK2 baseline in CI. The fixture is a build/link test only; it is not included in the platform FV and does not run on the handset.

## Current applicability\n\nThe active Redmi 9A controller is Novatek, not FocalTech, based on the observed SPI driver symlink and input-device name. Keep this library out of the active platform driver selection until another device's final DT and runtime binding prove FocalTech is fitted.\n\n## Remaining work before any FocalTech FV integration

1. Confirm the active controller from a read-only runtime Android inventory and final bootloader-patched FDT, or from a board-specific firmware/DTB source that uniquely identifies the fitted panel assembly.
2. Port and test the MT6765 SPI3 host controller and pinmux path; the current platform package does not provide an SPI master protocol.
3. Reconcile reset GPIO 174 and interrupt routing with the already implemented GPIO/EINT protocols and verify polarity/trigger semantics from the selected DTB and controller source.
4. Establish power rails and startup/reset timing from the exact board source; do not infer them from the compatible string.
5. Implement the FT8006S SPI framing and CRC path with bounded buffers, status checking, and retry policy based on the vendor protocol.
6. Publish `EFI_ABSOLUTE_POINTER_PROTOCOL` (and/or the appropriate input interface) with validated coordinate range and orientation.
7. Add transport/parser tests and only then add the complete DXE driver to the active DSC/FDF and FV.

## Validation boundary

Passing host tests or compiling the library proves only parser behavior against synthetic byte vectors and build compatibility. It does not prove SPI communication, touch detection, interrupt delivery, coordinate accuracy, or operation on Redmi 9A hardware.

## SPI3 host-controller dependency

The pinned MT6765 SoC DTS describes SPI3 as:

| Property | Source value |
|---|---|
| Compatible | `mediatek,mt6765-spi` |
| Register base | `0x11013000` |
| Register window | `0x1000` |
| SPI controller interrupt | GIC SPI 129, level-low |
| Parent clock | `CLK_TOP_SYSPLL3_D2` |
| Mux clock | `CLK_TOP_SPI_SEL` |
| Interface gate | `CLK_IFR_SPI3` |

The clock binding assigns provider IDs 107 to `CLK_TOP_SPI_SEL` and 56 to `CLK_IFR_SPI3`; these are clock-framework IDs, not MMIO offsets. The Linux clock driver describes the SPI mux/gate implementation. No clock register writes or rates are inferred here.

The touch device itself is separately described with EINT pin 13 under the PIO interrupt controller. Do not confuse the SPI3 controller's GIC SPI 129 with the touch panel's EINT line. The EDK2 package still needs a real SPI host implementation and a correctly connected EINT-to-GIC delivery path before the FocalTech transport can be used.
