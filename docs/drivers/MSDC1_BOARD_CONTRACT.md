# MSDC1 board-resource contract (Linux DT evidence)

**Target:** Xiaomi Redmi 9A / dandelion, MediaTek MT6765 family  
**Evidence:** pinned Linux source tree `plmzaq2112/dandelion-4.19-purity`, commit `3c5cea2ceb92b5044622649d846f36165679c479`, file `arch/arm64/boot/dts/mediatek/cust_mt6765_msdc.dtsi`.

## Values declared by the Linux board include

The `&msdc1` node declares:

- controller index 1 and a 4-bit data bus;
- maximum frequency 200 MHz and SD high-speed plus SDR12/25/50/104 and DDR50 capabilities;
- `no-mmc` and `no-sdio` (this node is the removable SD host, not eMMC or SDIO);
- card-detect GPIO `<&pio 1 0>` and `cd_level = MSDC_CD_HIGH`;
- pinctrl states `msdc1_pins_default`, `msdc1_pins_sdr104`, `msdc1_pins_sdr50`, and `msdc1_pins_ddr50`;
- register sampling defaults with command, read-data, and write-data edges set to `MSDC_SMPL_RISING`;
- supplies `mt_pmic_vmch_ldo_reg` (VMMC) and `mt_pmic_vmc_ldo_reg` (VQMMC);
- PWRAP regmap reference `&pwrap`;
- clocks `CLK_IFR_MSDC1_SRC` and `CLK_IFR_MSDC1`, named `msdc1-clock` and `msdc1-hclock`.

The MT6765 vendor host configuration independently names those two clocks and uses the IOCFG name `mediatek,io_cfg_lb`. Its source lists MSDC1 clock candidates 260 kHz, 208 MHz, and 800 MHz / 4 (200 MHz). The board DTS selects `MSDC1_CLKSRC_200MHZ`; this is not sufficient by itself to infer the clock mux register encoding or the live bootloader clock state.

## Porting consequences

1. Keep MSDC1 as the removable SD host; do not model it as the internal eMMC controller.
2. Keep VMMC and VQMMC as distinct supplies. The Linux driver has a separate 1.8 V voltage-switch path; a UEFI implementation must not collapse these rails into one guessed operation.
3. Treat the PWRAP reference and MT6357 regulator controls as a separate PMIC integration dependency. The DTS phandles do not provide safe direct PMIC register writes.
4. Preserve the pinctrl state distinction. Drive strengths and timing values must be sourced from the selected board DT and validated against the existing EDK2 pinctrl implementation before changing pads.
5. The Linux DTSI is source evidence, not proof that the same properties are present in the handset's active DTB/DTBO at boot. No matching binary DTB/DTBO is currently tracked in this repository tree. Do not initialize the host until the active device tree and inherited state are available.

## Explicitly not claimed

This document does not establish actual rail voltages, clock mux state, pad electrical behavior, card-detect polarity at the pin, or working SD transfers on the phone. It is a source-derived board contract only.
