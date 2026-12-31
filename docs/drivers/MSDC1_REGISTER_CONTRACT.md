# MSDC1 register contract: first EDK2 translation

**Target:** Redmi 9A / dandelion, MT6765 family  
**Status:** register definitions and host-side consistency tests only. No controller initialization, register writes, card detection, or hardware validation is claimed.

## Pinned Linux source

The register offsets in `DandelionPkg/Include/Library/MtkMsdc1Regs.h` are transcribed from:

- Repository: [plmzaq2112/dandelion-4.19-purity](https://github.com/plmzaq2112/dandelion-4.19-purity)
- Branch: `4.19.325-purity`
- Inspected commit: `3c5cea2ceb92b5044622649d846f36165679c479`
- File: [ComboA/msdc_reg.h](https://github.com/plmzaq2112/dandelion-4.19-purity/blob/3c5cea2ceb92b5044622649d846f36165679c479/drivers/mmc/host/mediatek/ComboA/msdc_reg.h)

The MT6765-specific board layer is [ComboA/mt6765/msdc_cust.h](https://github.com/plmzaq2112/dandelion-4.19-purity/blob/3c5cea2ceb92b5044622649d846f36165679c479/drivers/mmc/host/mediatek/ComboA/mt6765/msdc_cust.h), and the board's SD/eMMC split is [cust_mt6765_msdc.dtsi](https://github.com/plmzaq2112/dandelion-4.19-purity/blob/3c5cea2ceb92b5044622649d846f36165679c479/arch/arm64/boot/dts/mediatek/cust_mt6765_msdc.dtsi).

## Important source distinction

The generic upstream-style `drivers/mmc/host/mtk-sd.c` in this tree has no MT6765 compatible entry in its `msdc_of_ids` table. The dandelion implementation is the MediaTek vendor ComboA driver at `drivers/mmc/host/mediatek/ComboA/sd.c`, with MT6765-specific setup in `ComboA/mt6765/msdc_cust.c`. The latter is the correct source family for this port.

The ComboA source confirms:
- the MSDC1 clock candidates are 260 kHz, 208 MHz, and 200 MHz (the latter derived from the 800 MHz MSDCPLL / 4);
- the source uses separate `msdc1-clock` and `msdc1-hclock` clock names;
- MSDC1 IOCFG is `mediatek,io_cfg_lb`, with base `0x10002400`;
- the SD power path controls VMMC and VQMMC separately and includes an explicit 1.8 V voltage-switch path;
- the driver uses both PIO and DMA paths, with descriptor and address-width details that must not be copied without an EDK2 DMA/cache design.

These facts do not authorize UEFI to program a guessed clock mux, PMIC register, regulator state, or pad delay.

## Scope of the EDK2 header

The new header contains the controller register offsets, core status/interrupt/FIFO masks, and MSDC1 TOP register offsets needed for later implementation. It intentionally excludes:
- clock mux/gate register values;
- PMIC PWRAP register writes;
- pad tuning values;
- DMA descriptor structures and cache policy;
- reset/clock/power sequencing.

Those items require separate, exact source tracing and target-state evidence.

## Tests

Run:

```sh
python3 -m unittest discover -s tests -p 'test_msdc1_register_contract.py' -v
```

The tests verify selected offsets and bit definitions against the reviewed source transcription. They do not execute MMIO, compile a DXE driver, or demonstrate that the controller works on the handset.
