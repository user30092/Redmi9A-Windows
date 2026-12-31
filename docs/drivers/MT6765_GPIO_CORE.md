# MT6765 GPIO and pinctrl DXE driver

**GPIO implementation:** `DandelionPkg/Drivers/MtkGpioDxe`  
**Field map core:** `DandelionPkg/Library/MtkPinctrlCoreLib`  
**Protocol:** `DandelionPkg/Include/Protocol/MtkGpio.h`  
**SoC reference:** dandelion Linux 4.19.325, `drivers/pinctrl/mediatek/pinctrl-mt6765.c`.

## GPIO operations

The DXE driver publishes the MTK GPIO protocol for GPIO indices 0–178:
- input sampling and output latch;
- direction get/set;
- four-bit mux get/set.

## IOCFG operations

The new field resolver translates the Linux MT6765 per-pin tables for all seven IOCFG regions and exposes:
- input-enable (IES);
- Schmitt trigger (SMT);
- pull-up / pull-down enable for pins with PU/PD fields;
- pull direction and R0/R1 resistance selection for combo-bias pins;
- raw drive-strength field get/set, preserving the per-pin 2-bit or 3-bit width.

Field maps cover 179 pins. Unsupported fields are explicitly reported as `EFI_UNSUPPORTED`; the driver does not invent a register mapping for pins lacking a field in the Linux table.

IOCFG base indices are GPIO, LT, LM, LB, BL, RR, RB and RT. The seven IOCFG base addresses are represented by fixed-at-build PCDs sourced from the Linux MT6765 pinctrl source. They are candidate SoC physical addresses, not yet validated against the final live dandelion DTB / UEFI memory map.

## EINT status

The EINT controller is a separate block. Its Linux reference reports 160 AP EINT lines, six ports and 13 debounce-capable lines, with status/ack/mask/sensitivity/polarity register banks. This project has not yet enabled an EINT DXE driver or verified its parent interrupt routing in UEFI. Do not treat IOCFG completion as EINT completion.

## microSD status

MSDC1 is the removable 4-bit microSD controller; MSDC0 is the non-removable 8-bit eMMC controller. The existing `Msdc0ProbeDxe` is not a microSD host driver. The current UEFI image has not demonstrated a Block I/O handle for MSDC1. A dedicated MSDC1 host-controller DXE implementation and verified clock/power/pinmux data are still required.

## Integration and validation

- The image build now overlays the maintained repository `DandelionPkg` rather than silently copying the stale package snapshot from the vendor submodule.
- Host-side field-map tests and an isolated AArch64 DXE build are required in CI.
- Successful compilation validates source integration only; it does not prove that MMIO addresses or electrical settings are correct on the handset.
- No pin is automatically reconfigured at driver entry. Callers must respect board pin ownership and must not change active storage, display, PMIC or power-control pins during bring-up.
- Hardware validation: **not performed**.
