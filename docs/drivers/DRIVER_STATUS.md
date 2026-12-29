# Windows driver status

No Windows driver is currently claimed to work on this device. Each component below requires exact hardware identification and a driver strategy.

| Subsystem | Required work | Status |
|---|---|---|
| UEFI platform | CPU, memory map, timer, interrupts, console | Research |
| eMMC | Boot-time storage and Windows storage driver | Unknown |
| Display | Panel initialization and display pipeline | Unknown |
| Touch | Touch controller and input driver | Unknown |
| GPU | PowerVR GE8320 Windows driver | Unknown |
| USB | Controller, PHY, host/device modes | Unknown |
| Power / charging | PMIC, battery, thermal and charging support | Unknown |
| Audio | Codec, routing and audio driver | Unknown |
| Wi-Fi | Exact chipset, firmware and NDIS driver | Unknown |
| Bluetooth | Controller, transport and Windows stack integration | Unknown |
| Sensors / cameras | Exact devices and driver interfaces | Unknown |

## Status vocabulary

- **Unknown** — hardware or support not yet identified.
- **Research** — sources or implementation options are being investigated.
- **In development** — code exists but is not yet validated on hardware.
- **Build verified** — reproducible build succeeds; hardware operation is not implied.
- **Hardware verified** — tested on the exact Redmi 9A variant with recorded evidence.

A Linux driver is useful as a source of hardware documentation, but it is not a Windows driver and cannot be relabelled as one.
