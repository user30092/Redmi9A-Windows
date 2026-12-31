# Windows driver status

No Windows driver is currently claimed to work on this device. Each component below requires exact hardware identification and a driver strategy.

| Subsystem | Required work | Status |
|---|---|---|
| UEFI platform | CPU, memory map, timer, interrupts, console | In development (passive UART library candidate only) |
| GPIO / pinctrl | MT6765 pin register mapping and DXE protocol | In development (portable field resolver only; no MMIO) |
| eMMC | Boot-time storage and Windows storage driver | Unknown |
| microSD | MT6765 MSDC1 host controller and Block I/O | Research |
| Display | Panel initialization and display pipeline | Unknown |
| Touch | Touch controller and input driver | Unknown |
| GPU | PowerVR GE8320 Windows driver | Unknown |
| USB | Controller, PHY, host/device modes | Unknown |
| Power / charging | PMIC, battery, thermal and charging support | Unknown |
| Audio | Codec, routing and audio driver | Unknown |
| Wi-Fi | Exact chipset, firmware and NDIS driver | Unknown |
| Bluetooth | Controller, transport and Windows stack integration | Unknown |
| Cellular modem | Exact baseband, host transport, Windows driver and WWAN/network integration | Research; no driver or application implemented |
| Sensors / cameras | Exact devices and driver interfaces | Unknown |

## Status vocabulary

- **Unknown** — hardware or support not yet identified.
- **Research** — sources or implementation options are being investigated.
- **In development** — code exists but is not yet validated on hardware.
- **Build verified** — reproducible build succeeds; hardware operation is not implied.
- **Hardware verified** — tested on the exact Redmi 9A variant with recorded evidence.

A Linux driver is useful as a source of hardware documentation, but it is not a Windows driver and cannot be relabelled as one.

## Exact stock Linux kernel evidence (2026-12-29)

The uploaded Android 11 boot image contains an ARM64 Linux Image whose decompressed PE/COFF header reports machine 0xAA64 and subsystem 10 (EFI Application). The embedded kernel configuration also enables CONFIG_EFI_STUB, CONFIG_EFI, CONFIG_EFI_ARMSTUB and CONFIG_EFI_ARMSTUB_DTB_LOADER.

This means the stock Linux kernel is built to support EFI-stub entry. It does **not** show that the phone's LK bootloader implements UEFI Boot Services, and it does not provide any Windows driver. UEFI platform status therefore remains Research, not Build verified or Hardware verified.

The same embedded configuration confirms that Linux builds include MT6765 UART, eMMC, USB OTG, LCM/framebuffer and multiple touchscreen alternatives. Those are reverse-engineering leads only. The active touch controller and panel are unresolved; CONFIG_MTK_LCM_DEVICE_TREE_SUPPORT is disabled, and the build contains a list of alternative panel drivers. No Windows driver status changes as a result of these Linux findings.

See [Android 11 stock kernel EFI/config audit](../research/ANDROID11_STOCK_KERNEL_AUDIT.md).

## Passive UART library candidate (2026-12-29)

DandelionPkg/Library/MtkUartSerialPortLib now contains an EDK2 SerialPortLib adapter and a portable 16550 byte-transport core. The core is host-tested. It uses only RBR/THR/LSR and does not configure clocks, pinmux, baud rate, modem control or interrupt registers.

The default UART base and register shift are candidate values taken from the static base DTB and the upstream MediaTek 8250 driver. The adapter has not been built inside a complete EDK2 workspace and has not been exercised on the handset. It must remain In development, not Build verified or Hardware verified.

See [MT6765 UART porting note](../research/MT6765_UART_PORT.md).

## MT6765 GPIO core (2026-12-31)

Added `DandelionPkg/Library/MtkGpioCoreLib`, a portable C resolver for MT6765 GPIO direction, input, output and four-bit mode fields for pins 0–178. The field layout is transcribed from the dandelion Linux 4.19.325 `pinctrl-mt6765.c` source. Host-side tests and an isolated EDK2 smoke-test target are included.

This is not yet a GPIO DXE driver: it performs no MMIO, publishes no GPIO protocol, and does not configure pins. Pull/drive/input-enable IOCFG tables and EINT remain separate work. The core is not build-verified until CI passes and is not hardware-verified.

See [MT6765 GPIO core implementation note](MT6765_GPIO_CORE.md).

## Linux hardware-driver research (2026-12-31)

A source-level audit of the dandelion Linux 4.19.325 tree is available in [Dandelion Linux driver porting audit](../research/DANDELION_LINUX_DRIVER_PORT_AUDIT.md). It identifies MT6765 GPIO/pinctrl and EINT source, ARM GIC plus MediaTek sysirq layers, a multi-vendor SPI3 touchscreen description, and separate MSDC0 eMMC / MSDC1 microSD configurations. The active touchscreen IC remains unidentified. The existing EDK2 MSDC0 probe is not microSD support.

## Cellular modem research boundary

The modem investigation is tracked in [MediaTek modem support investigation](MTK_MODEM_SUPPORT.md). The public report of a MediaTek modem firmware string on a Redmi 9A is only a research lead; it does not identify the user's exact baseband revision or prove a Windows-compatible interface. Do not add a speculative UEFI modem driver or claim MBIM support until the transport has been established from target-device evidence.
