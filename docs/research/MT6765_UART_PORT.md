# Dandelion MediaTek UART SerialPortLib

## Evidence and scope

The uploaded static base DTB describes the first UART at register base 0x11002000 (node /serial@11020000), with a 0x1000-byte range and compatible strings mediatek,mt6758-uart and mediatek,mt6577-uart. The static chosen.bootargs contains console=ttyS0,921600n1. These are static boot-image declarations, not proof that LK leaves the block powered and routed for a UEFI stage.

The upstream Linux 8250 MediaTek driver matches mediatek,mt6577-uart and configures the port as UPIO_MEM32 with regshift=2. Its early-console setup uses the same access width and shift. The driver obtains the UART clock through the clock framework (with a fallback value), and it has MediaTek-specific high-speed/sample/fractional-divisor handling for baud rates at or above 115200. See:

- https://github.com/torvalds/linux/blob/master/drivers/tty/serial/8250/8250_mtk.c
- https://github.com/tianocore/edk2/blob/master/MdePkg/Include/Library/SerialPortLib.h

The EDK2 SerialPortLib API requires initialization, read, write and poll entry points; it also exposes control and line-attribute operations. The new library implements the byte transport and deliberately reports unsupported for operations that would require unverified modem-control or baud programming.

## Implementation

DandelionPkg/Library/MtkUartSerialPortLib contains:

- MtkUart16550Core.c — platform-independent byte transport using injected 32-bit MMIO callbacks;
- MtkUartSerialPortLib.c — EDK2 adapter using IoLib and PCD values;
- MtkUartSerialPortLib.inf — EDK2 library instance for SerialPortLib.

The library defaults are candidates, not hardware-verified settings:

| PCD | Default | Evidence / reason |
|---|---:|---|
| PcdMtkUartBaseAddress | 0x11002000 | Static target base DTB |
| PcdMtkUartRegisterShift | 2 | Upstream mediatek,mt6577-uart 8250 driver |
| PcdMtkUartPollLimit | 100000 reads | Bounded software wait; not a hardware timing value |

The core uses only the standard 16550 RBR/THR register at index 0 and LSR at index 5. Register offsets are shifted by the configured value before the MMIO callback is invoked. It does not write IER, FCR, LCR, MCR, the divisor latches, or MediaTek high-speed/fractional registers.

SerialPortInitialize does not touch MMIO. SerialPortSetAttributes, SerialPortSetControl and SerialPortGetControl return RETURN_UNSUPPORTED. In particular, the library does not claim it can change or even independently verify the existing 921600 baud configuration. Transmit polling is bounded; a non-ready UART causes a partial byte count rather than an infinite wait.

## Validation

The portable C core has host-side tests for:

1. shifted LSR/THR addresses and byte transmission;
2. bounded transmit timeout;
3. nonblocking receive and poll;
4. null inputs and address-overflow rejection.

GitHub Actions compiles the core with -std=c11 -Wall -Wextra -Werror -pedantic and executes the synthetic MMIO tests. This validates the transport logic only. It does not compile the EDK2 adapter against a full edk2 workspace, initialize clocks or pins, access the physical UART, or prove that the selected UART remains usable after LK handoff.

## Blockers before enabling it in a firmware build

- Confirm the exact runtime-selected UART node and that the actual compatible includes mediatek,mt6577-uart.
- Confirm the bootloader leaves the UART clock and pinmux enabled across the intended handoff.
- Confirm the target can transmit and receive using the existing line format without reprogramming it.
- Add a DandelionPkg DSC/FDF only after the actual boot architecture, memory map and platform integration are established.
- Do not use this library as a Windows serial driver; it is an early UEFI debug transport.

## EDK2 build smoke test

The repository includes DandelionPkg/Tests/UartLibraryBuildTest.dsc and a minimal DXE test module. The module calls SerialPortInitialize only; this checks static PCD configuration and does not access the UART MMIO region.

The GitHub Actions workflow fetches the pinned upstream EDK2 commit `692b6e8231ce068766d5c1aa971fee617a74861f`, initializes the BrotliCompress and MipiSysT dependencies declared by that revision, builds BaseTools, installs the AArch64 GNU cross compiler and builds only this DXE module. Pinning prevents an unrelated upstream `master` change from silently changing the CI build. The build is an API/INF/DEC/linkage check. It does not create a platform firmware image, configure a boot chain, or execute the driver on hardware.

The upstream AArch64 EDK2 build documentation describes the BaseTools, edksetup and cross-toolchain workflow:
https://www.tianocore.org/tianocore-wiki.github.io/platforms-packages/core-packages/armplatformpkg_aarch64.html
