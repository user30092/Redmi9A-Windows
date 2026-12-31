# Dandelion Linux driver porting audit

**Target:** Xiaomi Redmi 9A (dandelion), MediaTek MT6762G / MT6765 family  
**Research date:** 2026-12-31  
**Status:** source-level audit; no driver in this document is claimed to work in EDK2 or Windows.

## Scope and evidence rules

This audit identifies Linux-side implementation references and board data that can guide native UEFI/EDK2 drivers. Linux drivers are not binary-compatible with EDK2 DXE drivers or Windows kernel drivers. Reuse the hardware description and independently translate the required register/protocol behaviour; do not copy Linux kernel objects or assume that a Linux driver can be loaded by UEFI.

Primary source examined:
- [plmzaq2112/dandelion-4.19-purity](https://github.com/plmzaq2112/dandelion-4.19-purity), branch `4.19.325-purity`.
- Device-tree files in that source: `arch/arm64/boot/dts/mediatek/dandelion.dts`, `mt6765.dts`, `dandelion/cust.dtsi`, `cust_mt6765_msdc.dtsi`, and `touchscreen.dtsi`.
- Driver files: `drivers/pinctrl/mediatek/pinctrl-mt6765.c`, `pinctrl-mtk-mt6765.h`, `mtk-eint.c`, `drivers/mmc/host/mtk-sd.c`, `drivers/irqchip/irq-gic.c`, `irq-mtk-sysirq.c`, `drivers/i2c/busses/i2c-mt65xx.c`, and touchscreen driver families under `drivers/input/touchscreen/`.

The source is a maintained downstream Linux 4.19.325 tree for dandelion/MT6765. It is a useful hardware reference, but it is not the exact stock Android 11 kernel version reported for the user's firmware. Device-tree entries can include alternative vendor configurations and must not be interpreted as proof that every listed controller is populated on the target board.

## Findings summary

| Subsystem | Linux reference | Board evidence | EDK2 direction | Confidence |
|---|---|---|---|---|
| GPIO / pinctrl | `pinctrl-mt6765.c`, `pinctrl-mtk-mt6765.h` | MT6765 pin descriptors, 179 GPIO indices (0–178) | `MtkGpioDxe` + `MtkPinctrlCoreLib` implemented; hardware-unverified | SoC-level source confirmed; board wiring partial |
| EINT | `mtk-eint.c` | `cust.dtsi` maps touch to PIO 0 and MSDC1 card detect to PIO 1 | `MtkEintDxe` controller-control protocol implemented; no GIC dispatch / EFI events | Source and DT configuration found |
| GIC | `irq-gic.c`, `irq-mtk-sysirq.c` | MT6765 DT uses ARM GIC binding and MediaTek sysirq hierarchy | Reuse/enable compatible EDK2 ARM GIC support; audit MTK polarity layer | Architecture known; runtime UEFI IRQ state unverified |
| Touch | `touchscreen.dtsi`, multiple vendor driver trees | SPI3 node; reset GPIO 174; IRQ GPIO 0; 720x1600 coordinate range in FocalTech block | SPI DXE + identified controller protocol + Absolute Pointer | Controller identity unresolved |
| microSD | `mtk-sd.c` | MSDC1 is 4-bit SD; MSDC0 is non-removable 8-bit eMMC | MediaTek MSDC1 DXE + Block I/O | Strong DT evidence; hardware operation unverified |
| I2C | `i2c-mt65xx.c` | I2C0–I2C9 declared; several buses configured at 400 kHz | Implement only buses needed by identified devices | SoC/DT source confirmed |

## 1. GPIO and pin control

### Linux sources

- `drivers/pinctrl/mediatek/pinctrl-mt6765.c`
- `drivers/pinctrl/mediatek/pinctrl-mtk-mt6765.h`
- Common implementation: `pinctrl-paris.c`, `pinctrl-mtk-common-v2.c` and related headers.

The MT6765 pinctrl source documents multiple register windows:
- GPIO register base: `0x10005000`
- IOCFG windows: `0x10002000`, `0x10002200`, `0x10002400`, `0x10002600`, `0x10002800`, `0x10002A00`, `0x10002C00`.

The pin descriptor table covers GPIO indices 0 through 178. The source maps pin mode, direction, input, output, input-enable, pull configuration and drive characteristics through several register banks. These addresses are Linux source constants for the MT6765 integration; before using them in UEFI, verify the physical address map against the exact target DTB and the SoC memory map. Do not write to these registers as an exploratory test.

### EDK2 design

The repository now has a DXE GPIO protocol and a per-pin IOCFG field resolver. It exposes explicit operations for:
- read input level;
- set output level;
- set direction;
- select pin mux;
- configure pull-up/down and drive strength;
- configure input-enable;
- expose only board-confirmed pins to higher-level drivers.

Keep pinctrl separate from GPIO interrupt delivery. Do not hard-code touchscreen or SD-card pins into the generic GPIO implementation.

## 2. External interrupts (EINT)

Linux source:
- `drivers/pinctrl/mediatek/mtk-eint.c`
- `drivers/pinctrl/mediatek/mtk-eint.h`
- MediaTek pinctrl integration.

The Linux EINT implementation handles edge/level sensitivity, polarity, masking, acknowledgement and debounce. The common register layout in this driver includes status, acknowledge, mask, sensitivity, polarity and debounce register groups. It is a separate controller layer from the ARM GIC.

Board DT configuration in `arch/arm64/boot/dts/mediatek/dandelion/cust.dtsi` includes:
- touch: PIO 0, falling-edge interrupt;
- MSDC1 card detect: PIO 1, falling-edge interrupt;
- additional EINT assignments for charger status, display TE, SIM hot-plug and PMIC.

These are Linux Device Tree interrupt declarations, not proof that the same IRQ configuration is already active in UEFI. The repository now has an EINT DXE controller-control protocol for trigger configuration, masking, acknowledgement, pending-state inspection and supported debounce. It deliberately does not claim CPU interrupt dispatch or EFI event delivery until GICv3 ownership and the MediaTek sysirq path are validated.

## 3. GIC and interrupt hierarchy

Linux sources:
- `drivers/irqchip/irq-gic.c` — ARM Generic Interrupt Controller implementation.
- `drivers/irqchip/irq-gic-common.c` — common GIC support.
- `drivers/irqchip/irq-mtk-sysirq.c` — MediaTek system interrupt polarity/hierarchy support.

The MT6765 device tree includes ARM GIC binding headers and sets the interrupt parent to the MediaTek sysirq domain. This means the path is not simply “peripheral → GIC”: MediaTek sysirq/polarity handling and GPIO EINT are also involved.

EDK2 direction:
1. Inspect the exact target DTB GIC compatible string, register ranges, interrupt cells and version.
2. Compare those values with the EDK2 ARM GIC driver already present in the selected EDK2 revision.
3. Establish CPU exception-vector and interrupt-controller ownership before enabling device interrupts.
4. Add MediaTek-specific interrupt polarity routing only if the target DTB and register documentation demonstrate it is needed.
5. Keep interrupt-driven drivers disabled until the dispatcher and acknowledgement path are validated.

Do not transplant Linux IRQ-domain code into DXE. Linux irqdomain, chained handlers, spinlocks and interrupt flow APIs have different execution and lifecycle assumptions.

## 4. Touchscreen: identity is not yet resolved

The dandelion top-level DTS includes `touchscreen.dtsi`. That file describes a touch device on SPI3 and contains several vendor-specific compatible strings and property blocks, including:
- FocalTech (`focaltech,fts`; FT8006s-related properties);
- Novatek (`novatek,NVT-ts-spi`; NT36xxx-related configuration);
- Chipone TDDI;
- ILITEK;
- Himax;
- OmniVision.

The shared node contains:
- SPI maximum frequency: 9.6 MHz;
- reset GPIO: PIO 174;
- IRQ GPIO: PIO 0;
- a FocalTech display coordinate range of 720 × 1600;
- an EINT declaration for PIO 0, falling edge in the dandelion custom DTSI.

This is a multi-vendor configuration template, not sufficient evidence to identify the actual controller fitted to the user's handset. Do not select GT1151, Chipone, FocalTech or Novatek as the target driver solely because its source exists in the kernel tree.

### Required identification evidence

Resolve the actual controller from the exact live DTB/DTBO and runtime driver binding, or from a board/vendor hardware inventory. Cross-check:
- SPI controller and chip-select;
- controller compatible string actually enabled;
- reset and interrupt GPIO;
- panel resolution and coordinate transforms;
- controller firmware/configuration requirements;
- required regulator and clock dependencies.

### EDK2 direction

After identity is proven, implement the minimal bus transport and controller protocol, then publish pointer input using `EFI_ABSOLUTE_POINTER_PROTOCOL`. Keep touch reset/IRQ pin control in the board layer. A polling mode may be useful for initial bring-up, but must not be treated as proof of working EINT.

## 5. microSD and eMMC: separate controllers

Linux source:
- `drivers/mmc/host/mtk-sd.c`
- Device-tree configuration: `arch/arm64/boot/dts/mediatek/cust_mt6765_msdc.dtsi`.

The DTS distinguishes the controllers:

### MSDC0 — eMMC
- index 0;
- 8-bit bus;
- non-removable;
- `no-sd`, `no-sdio`;
- eMMC-specific high-speed modes and dedicated pin groups.

### MSDC1 — microSD
- index 1;
- 4-bit bus;
- SD high-speed / UHS capability declarations;
- `no-mmc`, `no-sdio`;
- card-detect GPIO: PIO 1;
- separate pin groups and clock names;
- VMMC and VQMMC supplies;
- DT interrupt declaration through PIO 1, falling edge.

The Linux DT marks MSDC1 enabled. This is strong evidence that the platform configuration expects a separate SD-card controller. It does not prove that the current EDK2 image initializes it or that the SD card is visible in UEFI.

### EDK2 direction

A Dandelion-specific MSDC1 host driver must account for:
- controller register layout and SoC revision;
- clock source and host clock;
- pinmux and drive strength;
- voltage rails and voltage switching;
- card detect and debounce;
- DMA/cache coherency;
- command/data timeouts and error recovery.

The generic EDK2 SD/MMC stack can provide protocol layers above a functioning host controller. It cannot replace the MediaTek-specific host initialization. Do not enable UHS modes until voltage switching, signal integrity and timing are independently verified. Start with a conservative identification/read-only path in a controlled test environment.

The existing `Msdc0ProbeDxe` in the EDK2 fork is not an MSDC1 SD-card driver and must not be described as microSD support.

## 6. I2C and SPI dependencies

Linux I2C implementation includes `drivers/i2c/busses/i2c-mt65xx.c`. The dandelion custom DTSI declares I2C0–I2C9 and configures several buses for 400 kHz open-drain operation. This does not mean every controller is needed for UEFI. Touchscreen is described on SPI3 in the shared touchscreen DTSI, so do not assume that touch is I2C-based.

Implement only the transport actually required by the identified board devices. For touch, the immediate missing evidence is the active SPI3 device/controller binding and exact touch IC.

## 7. Recommended implementation order

1. **Read-only platform inventory:** extract exact GIC, GPIO, EINT, SPI, I2C and MSDC nodes from the final target DTB/DTBO. Record compatible strings, register ranges, interrupts, clocks, resets, regulators and pinctrl groups.
2. **Interrupt foundation:** verify the EDK2 ARM GIC implementation against the target GIC node; keep device IRQs disabled until the handler path is understood.
3. **GPIO/pinctrl:** the DXE implementation and per-pin IOCFG field maps now exist; verify the register windows against the exact final target DTB before enabling board-specific pin changes.
4. **MSDC1:** map controller resources and dependencies; only then implement a host-controller DXE driver and connect it to the generic SD/MMC stack.
5. **SPI3 and touch identification:** determine the active touch IC, then implement the minimum SPI and controller protocol needed for absolute pointer input.
6. **Board integration and CI:** GPIO and EINT INF entries are declared in the DSC and injected into the active FV by `tools/integrate_dandelion_drivers.py`; CI success must not be described as hardware validation. See [driver status](../drivers/MT6765_GPIO_EINT_MSDC1_STATUS.md).

## 8. Open questions / blockers

- The exact target Android 11 kernel reported for the handset is not the same revision as this downstream 4.19.325 research source.
- The active touchscreen controller and vendor configuration are unresolved; the DTS contains multiple alternatives.
- Exact final runtime DTB/DTBO selection and bootloader fixups remain to be captured.
- The target GIC version, final register ranges and interrupt routing must be taken from the exact final DTB, not inferred from a related board.
- EDK2 microSD support is not demonstrated by the existing MSDC0 probe.
- Clock, reset, PMIC regulator and voltage-switch dependencies must be understood before implementing MSDC1 or touch.

## References

- [Dandelion Linux 4.19.325 source](https://github.com/plmzaq2112/dandelion-4.19-purity/tree/4.19.325-purity)
- [MT6765 pinctrl implementation](https://github.com/plmzaq2112/dandelion-4.19-purity/blob/4.19.325-purity/drivers/pinctrl/mediatek/pinctrl-mt6765.c)
- [MT6765 pin descriptors](https://github.com/plmzaq2112/dandelion-4.19-purity/blob/4.19.325-purity/drivers/pinctrl/mediatek/pinctrl-mtk-mt6765.h)
- [MediaTek EINT implementation](https://github.com/plmzaq2112/dandelion-4.19-purity/blob/4.19.325-purity/drivers/pinctrl/mediatek/mtk-eint.c)
- [MediaTek MSDC host](https://github.com/plmzaq2112/dandelion-4.19-purity/blob/4.19.325-purity/drivers/mmc/host/mtk-sd.c)
- [Dandelion board DTS](https://github.com/plmzaq2112/dandelion-4.19-purity/blob/4.19.325-purity/arch/arm64/boot/dts/mediatek/dandelion.dts)
- [Dandelion custom DTSI](https://github.com/plmzaq2112/dandelion-4.19-purity/blob/4.19.325-purity/arch/arm64/boot/dts/mediatek/dandelion/cust.dtsi)
- [MT6765 MSDC configuration](https://github.com/plmzaq2112/dandelion-4.19-purity/blob/4.19.325-purity/arch/arm64/boot/dts/mediatek/cust_mt6765_msdc.dtsi)
- [Touchscreen DTSI](https://github.com/plmzaq2112/dandelion-4.19-purity/blob/4.19.325-purity/arch/arm64/boot/dts/mediatek/touchscreen.dtsi)
- [ARM GIC Linux driver](https://github.com/plmzaq2112/dandelion-4.19-purity/blob/4.19.325-purity/drivers/irqchip/irq-gic.c)
- [MediaTek sysirq Linux driver](https://github.com/plmzaq2112/dandelion-4.19-purity/blob/4.19.325-purity/drivers/irqchip/irq-mtk-sysirq.c)
- [MediaTek I2C Linux driver](https://github.com/plmzaq2112/dandelion-4.19-purity/blob/4.19.325-purity/drivers/i2c/busses/i2c-mt65xx.c)
- [TianoCore EDK II](https://github.com/tianocore/edk2)
