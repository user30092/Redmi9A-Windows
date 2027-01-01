# Windows driver status

No Windows driver is currently claimed to work on this device. Each component below requires exact hardware identification and a driver strategy.

| Subsystem | Required work | Status |
|---|---|---|
| UEFI platform | CPU, memory map, timer, interrupts, console | In development (FDT-validated PEI map, GIC/Timer audits, SPI3 clock service and UART candidate; no hardware validation) |
| GPIO | MT6765 GPIO input/output, direction and mux DXE protocol | In development (DXE module and FV integration implemented; no device validation) |
| eMMC | Boot-time storage and Windows storage driver | Unknown |
| microSD | MT6765 MSDC1 host controller and Block I/O | Research |\n| SPI3 clocking | TOPCKGEN mux and INFRACFG_AO gate control for SPI3 | In development (DXE clock service; no SPI3 host driver yet) |
| Display | Panel initialization and display pipeline | Unknown |
| Touch | Active Novatek NVT report core implemented; SPI3 host transport, reset/power, EINT hookup and EFI input protocol missing | In development / transport research |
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

## MT6765 GPIO DXE driver (2026-12-31)

Added `DandelionPkg/Drivers/MtkGpioDxe` and the Dandelion MT6765 GPIO protocol. It implements MMIO input sampling, output-latch updates, direction control and four-bit mux selection for pins 0–178. The DXE driver is included in the dandelion platform DSC and firmware FDF. Register updates are serialized and validate pin/mode/direction arguments.

Pull-up/down, Schmitt trigger, input-enable, drive strength and EINT are not GPIO data/direction operations; they remain separate pinconf/interrupt blocks and are not falsely advertised as supported. CI now compiles the DXE module; status remains In development until that build passes. No handset hardware validation has been performed.

See [MT6765 GPIO DXE implementation note](MT6765_GPIO_CORE.md).

## Linux hardware-driver research (2026-12-31)

A source-level audit of the dandelion Linux 4.19.325 tree is available in [Dandelion Linux driver porting audit](../research/DANDELION_LINUX_DRIVER_PORT_AUDIT.md). It identifies MT6765 GPIO/pinctrl and EINT source, ARM GIC plus MediaTek sysirq layers, a multi-vendor SPI3 touchscreen description, and separate MSDC0 eMMC / MSDC1 microSD configurations. The active touchscreen IC remains unidentified. The existing EDK2 MSDC0 probe is not microSD support.


## FDT-validated PEI memory map (2027-01-01)

The PrePi handoff now carries the ARM64 x0 FDT pointer through BootShim into
MemoryInitPeiLib. The dandelion PEI library validates the FDT header, the single
2-GiB RAM range against platform PCDs, fixed reserved-memory reg entries, and
the FDT reserve map before publishing memory HOBs. Fixed FDT no-map regions are
represented by reserved HOBs and omitted from the MMU descriptor table.
Dynamic reserved-memory requests without reg addresses are logged but remain
unresolved; no addresses are invented. The pinned ArmLib still lacks normal
write-back-XN attributes, which is documented as a remaining protection issue.

This is source/build work only. The actual LK-to-BootShim FDT pointer and
memory map have not been verified on the handset.

## GICv3 and Generic Timer audit (2027-01-01)

The standard ArmGicDxe and TimerDxe remain the protocol owners. Their PCDs are
pinned to the DTB-derived GICD/GICR addresses and timer PPIs. Read-only
pre-dispatch audit drivers log GICD_TYPER/GICR_TYPER and CNTFRQ_EL0/CNTPCT_EL0/
CNTP_CTL_EL0 before the inherited drivers run. They do not configure GIC or
timer registers. Register access and interrupt delivery still require a
physical boot test.

See [Dandelion GICv3 and Generic Timer integration audit](DANDELION_GIC_TIMER.md)
and [Dandelion PEI memory map validation](DANDELION_MEMORY_MAP.md).

## Active Novatek touchscreen report core (2027-01-01)

OrangeFox runtime evidence binds the SPI3 device to the Linux NVT-ts driver and
reports NVTCapacitiveTouchScreen with ten multitouch slots and 720x1600
coordinates. The portable NVT report parser and watchdog-pattern detector are
implemented and host-tested. SPI3 host-controller transport, power/reset,
EINT delivery and EFI absolute-pointer input protocol are still missing.
The FocalTech parser below remains isolated and is not the active runtime
backend on the observed handset.

See [Novatek touch core note](NVT_TOUCH_CORE.md), [SPI3 host audit](MT6765_SPI3_HOST_AUDIT.md)
and [touch driver architecture](TOUCH_DRIVER_ARCHITECTURE.md).

## Cellular modem research boundary

The modem investigation is tracked in [MediaTek modem support investigation](MTK_MODEM_SUPPORT.md). The public report of a MediaTek modem firmware string on a Redmi 9A is only a research lead; it does not identify the user's exact baseband revision or prove a Windows-compatible interface. Do not add a speculative UEFI modem driver or claim MBIM support until the transport has been established from target-device evidence.


## FocalTech touchscreen report core (2027-01-01)

Added a portable parser library for the FocalTech report format described by the pinned dandelion Linux source. The dandelion DTS source includes an SPI3 touch node whose compatible list contains `focaltech,fts`; the same node describes ten contacts and 720×1600 coordinates. These are source-tree declarations and do not yet prove the selected runtime controller on the exact handset.

The parser and its synthetic tests are in [FTS touch core note](FTS_TOUCH_CORE.md). No complete DXE touchscreen driver is claimed: SPI3 host transport, power/reset sequence, interrupt delivery and EFI input protocol are still missing. The parser is not yet included in the platform FV.
