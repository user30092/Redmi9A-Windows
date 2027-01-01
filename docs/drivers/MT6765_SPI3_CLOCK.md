# MT6765 SPI3 clock controller audit and DXE service

## Evidence and source pin

The live OrangeFox FDT supplied for Redmi 9A reports the SPI3 clock tuple, in clock-name order:

| Name | Provider | Clock ID |
|---|---|---:|
| parent-clk | TOPCKGEN (topckgen@10000000) | 11 |
| sel-clk | TOPCKGEN (topckgen@10000000) | 107 |
| spi-clk | INFRACFG_AO (infracfg_ao@10001000) | 56 |

The corresponding provider IDs are defined in the pinned Linux source:

- Repository: plmzaq2112/dandelion-4.19-purity
- Commit: 3c5cea2ceb92b5044622649d846f36165679c479
- include/dt-bindings/clock/mt6765-clk.h
- drivers/clk/mediatek/clk-mt6765.c
- drivers/clk/mediatek/clk-mux.c
- drivers/clk/mediatek/clk-gate.c
- drivers/spi/spi-mt65xx.c

The IDs are clock-framework indices, not MMIO offsets.

## Clock graph

The pinned Linux clock provider defines:

- CLK_TOP_SYSPLL3_D2 = 11;
- CLK_TOP_SPI_SEL = 107;
- CLK_IFR_SPI3 = 56;
- spi_ck as a factor clock whose parent is spi_sel;
- ifr_spi3 as an INFRACFG gate whose parent is spi_ck.

The SPI selector's parent list is clk26m, syspll3_d2, syspll4_d2, syspll2_d4. Linux's SPI3 probe calls clk_set_parent(sel_clk, parent_clk), therefore the selected parent index is 1 (syspll3_d2).

## Register operations derived from Linux

All addresses below are derived from the provider DTS and the pinned clock-driver source.

### TOPCKGEN

Base: 0x10000000.

| Register | Offset | SPI3 use |
|---|---:|---|
| CLK_CFG_UPDATE | 0x004 | update pulse, bit 11 |
| CLK_CFG_2 | 0x060 | SPI selector |
| CLK_CFG_2_SET | 0x064 | set/disable operations |
| CLK_CFG_2_CLR | 0x068 | clear/enable operations |

CLK_TOP_SPI_SEL occupies bits 25:24. Its gate is bit 31 and is active-low: Linux enables it by writing bit 31 to the CLR register and disables it by writing bit 31 to the SET register.

To select syspll3_d2, Linux's mtk_clk_mux_set_parent_setclr_lock() clears the selector field through CLK_CFG_2_CLR, writes selector index 1 through CLK_CFG_2_SET, then writes bit 11 to CLK_CFG_UPDATE.

### INFRACFG_AO

Base: 0x10001000.

| Register | Offset | SPI3 use |
|---|---:|---|
| IFR4 SET | 0x0A4 | disable SPI3 gate |
| IFR4 CLR | 0x0A8 | enable SPI3 gate |
| IFR4 status | 0x0AC | read gate state |

ifr_spi3 uses bit 10 of IFR4. The pinned mtk_clk_gate_ops_setclr implementation enables the clock by writing bit 10 to CLR, disables it by writing bit 10 to SET, and considers the gate enabled when the status bit reads zero.

## Linux probe sequence

The pinned spi-mt65xx.c obtains all three named clocks, enables spi-clk, sets sel-clk's parent to parent-clk, and disables the clock again before runtime PM is enabled. During later transfers, runtime PM owns the gate transitions.

The EDK2 service follows the source-derived register semantics:

1. It is installed without changing any clock register.
2. ConfigureSpi3() temporarily enables only the required selector/gate path, selects parent index 1, verifies the selector readback, then restores the prior gate state.
3. EnableSpi3() enables the mux before the SPI3 infra gate.
4. DisableSpi3() restores the gate and mux states observed before the first enable call.
5. Nested enable calls are reference-counted; an unmatched disable is rejected.
6. Gate state transitions have bounded polling and report timeout/readback errors.

The core is separated from MMIO through read/write callbacks. Host tests use a fake register bank and cover parent selection, state preservation, enable/disable order, mixed initial states, invalid inputs and timeout handling.

## EDK2 integration

- DandelionPkg/Library/MtkSpi3ClockCoreLib/ contains the portable clock-control core.
- DandelionPkg/Drivers/DandelionClockDxe/ installs gDandelionClockProtocolGuid.
- DandelionPkg/Devices/dandelion.dsc declares the driver and library.
- tools/integrate_dandelion_drivers.py includes the driver in the active FV.FvMain.
- DandelionPkg/Tests/Spi3ClockBuildTest.dsc builds the actual DXE driver for AArch64 in CI.
- tests/c/test_mtk_spi3_clock_core.c exercises the register-level algorithm without hardware.

## Explicit limitations

This service does not yet configure SPI3 pinmux. The live SPI3 node has mediatek,pad-select = <0> but no pinctrl-0 property; the pin state at the LK-to-UEFI handoff remains unverified. GPIO/EINT support does not by itself prove SPI3 pinmux ownership.

The service is not called automatically by its entry point. The future SPI3 host driver must locate the protocol, call ConfigureSpi3() once, and bracket transfers with EnableSpi3() / DisableSpi3().

A fake-register test and an AArch64 compile are not hardware validation. No physical SPI3 clock or touchscreen transaction has been tested by this change.
