# MT6765 MSDC1 clock and power contract

**Target:** Redmi 9A / dandelion, removable SD host (MSDC1)  
**Linux evidence:** `plmzaq2112/dandelion-4.19-purity`, commit `3c5cea2ceb92b5044622649d846f36165679c479`.

This document separates clock-provider IDs, controller clock-rate profiles, topckgen mux fields, and PMIC regulator controls. They are different interfaces and must not be conflated.

## Clock provider contract

The board DTSI `cust_mt6765_msdc.dtsi` declares:

- `clocks = <&infracfg_ao CLK_IFR_MSDC1_SRC>, <&infracfg_ao CLK_IFR_MSDC1>`;
- `clock-names = "msdc1-clock", "msdc1-hclock"`;
- `clk_src = MSDC1_CLKSRC_200MHZ`.

The pinned binding headers define `CLK_IFR_MSDC1_SRC = 77 (0x4d)`, `CLK_IFR_MSDC1 = 29 (0x1d)`, and `MSDC1_CLKSRC_200MHZ = 2`. The first two values are clock-provider IDs, not register offsets.

The MT6765 ComboA custom code defines:

- `MSDCPLL_FREQ = 800000000`;
- `MSDC1_SRC_0 = 260000`;
- `MSDC1_SRC_1 = 208000000`;
- `MSDC1_SRC_2 = MSDCPLL_FREQ / 4 = 200000000`;
- `hclks_msdc1[] = { MSDC1_SRC_0, MSDC1_SRC_1, MSDC1_SRC_2 }`.

Thus the board's `clk_src = 2` selects the third entry in the host driver's rate-reference array, 200 MHz. It must not be treated as the numeric parent index of the TOPCKGEN mux: these values belong to different namespaces.

## TOPCKGEN mux evidence

The MT6765 TOPCKGEN driver describes `CLK_TOP_MSDC30_1_SEL` in `CLK_CFG_3`:

| Field | Source definition |
|---|---|
| Register offset | `0x70` |
| Parent-select field | shift 16, width 3 |
| Gate field | bit 23 |
| Update register | `CLK_CFG_UPDATE` |
| Update bit | 14 |

Its parent list, in selector order, is:

0. `clk26m`
1. `msdcpll_d2`
2. `univpll2_d2`
3. `syspll2_d2`
4. `syspll1_d4`
5. `univpll1_d4`
6. `usb20_192m_d4`
7. `syspll2_d4`

The Linux MSDC1 custom driver does **not** call `clk_set_parent()` or `clk_set_rate()` for host ID 1. Its `msdc_select_clksrc()` explicitly refuses PLL-source switching for any host other than ID 0. For MSDC1, `msdc_get_ccf_clk_pointer()` obtains the two named clocks and enables them through the clock framework. Consequently, the DTS clock profile and TOPCKGEN mux parent must not be assumed to have a one-to-one numeric mapping. Do not write a guessed parent selector or gate bit in UEFI.

The provider's physical base, the live mux value, PLL lock state, and bootloader ownership at UEFI entry still require confirmation from the exact boot DTB and runtime register inventory. The relative mux description above is not a permission to reprogram TOPCKGEN.

## MT6357 regulator contract

The same board DTSI assigns separate supplies:

- `vmmc-supply = <&mt_pmic_vmch_ldo_reg>` — MT6357 VMCH;
- `vqmmc-supply = <&mt_pmic_vmc_ldo_reg>` — MT6357 VMC;
- `mediatek,pwrap-regmap = <&pwrap>` — PMIC register access through the PWRAP/regmap path.

The pinned MT6357 regulator driver defines VMCH voltage choices as 2.9 V, 3.0 V, and 3.3 V. VMC uses a separate linear-range table with supported points including 1.8 V and 3.0 V (plus the documented calibration ranges). The ComboA SD host sets its default SD voltage from `SD_VOL_ACTUAL = VOL_3000`.

For UHS voltage switching, `msdc_sd_power_switch()` changes the **VQMMC/VMC** regulator to 1.8 V and verifies the returned voltage. It then applies the VMC analog calibration path and updates the MSDC1 pad TDSEL/RDSEL and drive profile. VMCH is not interchangeable with VMC; changing the I/O rail is not the same operation as switching the card supply.

The Linux code uses the regulator framework and the PWRAP-backed regmap. The MT6357 register header exposes distinct VMC and VMCH control blocks (for example VMC CON0 at `0x1ab0`, VMCH CON0 at `0x1ac4` in the PMIC register address space), while the PWRAP driver has its own WACS transaction state machine. These PMIC register addresses are **not** CPU physical MMIO addresses. A UEFI implementation must not map them as ordinary MMIO or issue direct writes without a proven PWRAP transport, initialization, arbitration and timeout implementation.

## Porting decisions

1. Preserve two independently modelled regulators (VMCH and VMC); do not merge them.
2. Keep the 3.0 V default and 1.8 V UHS switch as separate, explicit states, with readback and failure handling.
3. Do not implement the UHS switch until the PMIC transport is available and the board's active DTB confirms MT6357 and the relevant regulator phandles.
4. Do not write TOPCKGEN or infracfg registers until the provider base, active clock state and handoff ownership are verified.
5. The first host-driver milestone should use the inherited bootloader clock and rail state where safely possible, with read-only checks and bounded timeouts. PIO command bring-up must not depend on unverified UHS or DMA setup.

## Source files inspected

- `arch/arm64/boot/dts/mediatek/cust_mt6765_msdc.dtsi`
- `include/dt-bindings/mmc/mt6765-msdc.h`
- `include/dt-bindings/clock/mt6765-clk.h`
- `drivers/mmc/host/mediatek/ComboA/mt6765/msdc_cust.c`
- `drivers/mmc/host/mediatek/ComboA/mt6765/msdc_cust.h`
- `drivers/mmc/host/mediatek/ComboA/mt6765/msdc_io.h`
- `drivers/clk/mediatek/clk-mt6765.c`
- `drivers/regulator/mt6357-regulator.c`
- `include/linux/mfd/mt6357/registers.h`
- `drivers/soc/mediatek/mtk-pmic-wrap.c`

No UEFI clock or PMIC programming is implemented by this research document. It records source contracts and explicitly unresolved hardware handoff state; it is not hardware validation.
