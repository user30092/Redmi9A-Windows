# Touch driver architecture

## Design goal

Keep controller-specific report formats and register protocols out of the controller-independent EFI input path. The Redmi 9A currently has an observed Novatek SPI binding, but the package should permit a separately evidenced FocalTech or Himax backend later without changing common contact handling.

## Layers

1. **Board description** — obtains the selected touch node, SPI chip-select/frequency, interrupt routing, GPIO references, coordinate bounds and any board-specific transform from the final DTB/DTBO. A list of compatible strings is not sufficient to choose a controller.
2. **Transport** — owns SPI transactions and their framing, timeout/error handling, and bus arbitration. It does not interpret touch slots.
3. **Controller backend** — owns controller identity checks, register/page protocol, reset/handshake sequence and report decoding. Each backend is independently selected and must fail closed if identity validation fails.
4. **Common touch model** — uses DandelionTouch.h contact IDs, down/move states and native coordinates. A contact absent from a subsequent frame is released. It does not assume pressure or area exists on every controller.
5. **EFI input publisher** — converts common frames to EFI input protocol semantics and owns contact lifetime, pointer state, coordinate transform and protocol publication. It does not know Novatek register addresses or FocalTech packet layouts.

## Current implementation status

- DandelionTouch.h: shared contact data types.
- NvtTouchCoreLib: host-tested parser for the report format used by the observed active Linux NVT-ts driver.
- FtsTouchCoreLib: isolated FocalTech parser from the earlier source audit; not selected for the observed Redmi 9A.
- Himax backend: not implemented.
- MT6765 SPI3 host transport: not implemented.
- EINT-to-GIC delivery for touch: not implemented as an EFI event path.
- Board power sequencing and controller reset: not implemented.
- EFI Absolute Pointer / Simple Pointer publication: not implemented.
- No touchscreen DXE driver is included in FV at this stage.

## Selection rules

The future driver must select exactly one backend using the resolved active DT node and a controller-specific identity check where the protocol supports one. It must not choose the first string in a multi-compatible property, infer controller identity from SPI modalias, or silently fall back to another vendor protocol after a failed probe. A backend whose identity check fails must leave the device unclaimed and report a diagnosable error.

The active Redmi evidence currently identifies Linux driver NVT-ts and input device NVTCapacitiveTouchScreen. This selects the Novatek family for implementation, but the exact NVT chip variant remains unresolved until the six trim-ID bytes read by Linux at internal address 0x1F64E are captured or otherwise proven.

## Test boundaries

Parser tests use synthetic reports and validate only decoding and bounds. Transport tests must later cover framing, dummy bytes, command direction, page selection, short transfers and timeouts with a fake SPI host. Controller tests must cover identity and state transitions. EFI integration tests must verify protocol installation and contact release. None of these substitutes for physical testing on the Redmi 9A.
