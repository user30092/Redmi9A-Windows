# MT6765 MSDC1 microSD host-controller port plan

**Target:** Redmi 9A / dandelion  
**Updated:** 2026-12-31  
**Status:** source-level controller audit; no MSDC1 DXE driver is implemented yet.

## Confirmed source-level resources

The downstream MT6765 device tree has a dedicated MSDC1 node:

| Resource | Value | Evidence |
|---|---:|---|
| Controller MMIO | `0x11240000`, size `0x10000` | `mt6765.dts`, `msdc1: msdc@11240000` |
| Controller interrupt | GIC SPI 80, level-low | same node |
| Top/pad control | `0x11C90000`, size `0x1000` | `msdc1_top` node |
| Bus width | 4 bits | `cust_mt6765_msdc.dtsi` |
| Host function | SD | `host_function = MSDC_SD` |
| Card detect | GPIO/EINT 1, active level from `cd_level` | `cd-gpios = <&pio 1 0>` |
| Source/host clocks | `msdc1-clock`, `msdc1-hclock` | `clock-names` |
| Clock source profile | 200 MHz family | `MSDC1_CLKSRC_200MHZ` and `MSDC1_SRC_1 = 208 MHz` in Linux source |
| Card supply | VMCH / `vmmc` | 3.0 V default |
| I/O supply | VMC / `vqmmc` | 3.0 V default, 1.8 V for UHS switch |
| Pin group | GPIO 29–34, mux function 1 | MT6765 pin-function table |
| IOCFG bank | `0x10002400` (IOCFG_LB) | `MSDC1_IOCFG_NAME = mediatek,io_cfg_lb` |

Pin assignment from the MT6765 pin-function table:
- GPIO29: MSDC1_CLK
- GPIO30: MSDC1_CMD
- GPIO31: MSDC1_DAT3
- GPIO32: MSDC1_DAT0
- GPIO33: MSDC1_DAT2
- GPIO34: MSDC1_DAT1

The Linux custom pinctrl states set drive strength 4 for CMD/DAT and 7 for CLK. The exact pull configuration, voltage rail state, and final pinctrl state must be reconciled with the active DTB/DTBO and stock runtime before UEFI writes these registers.

## Correct Linux implementation reference

The relevant implementation is not the generic `drivers/mmc/host/mtk-sd.c` file alone. The dandelion tree's MT6765 ComboA driver is split across:

- `drivers/mmc/host/mediatek/ComboA/sd.c` — command/data engine, IRQ handling, DMA/PIO paths and MMC host operations;
- `drivers/mmc/host/mediatek/ComboA/mtk_sd.h` — host state, request and DMA descriptor definitions;
- `drivers/mmc/host/mediatek/ComboA/msdc_reg.h` — controller register offsets and bit fields;
- `drivers/mmc/host/mediatek/ComboA/mt6765/msdc_cust.c` — DT parsing, clock acquisition, regulator/power operations, IOCFG and pad setup;
- `drivers/mmc/host/mediatek/ComboA/mt6765/msdc_cust.h` — MT6765-specific clock, pin and power definitions;
- `drivers/mmc/host/mediatek/ComboA/mt6765/msdc_io.h` — platform interfaces for clocks, power and pinctrl.

The DT parser in `msdc_of_parse()` reads the controller node's `index`, MMIO, IRQ, clock source, `host_function`, `cd-gpios`, `cd_level`, register settings and pinctrl settings. For host ID 1 it also maps the `mediatek,msdc1_top` block. `msdc_dt_init()` maps the GPIO and IOCFG_LB windows. The Linux probe then acquires regulators and clocks, allocates coherent DMA descriptors, registers the controller IRQ, and finally adds the MMC host.

## Controller register interface

The register header defines the command/data block beginning with:
- `MSDC_CFG` 0x000, `MSDC_IOCON` 0x004, `MSDC_PS` 0x008;
- `MSDC_INT` 0x00C, `MSDC_INTEN` 0x010, `MSDC_FIFOCS` 0x014;
- `SDC_CFG` 0x030, `SDC_CMD` 0x034, `SDC_ARG` 0x038;
- `SDC_STS` 0x03C, `SDC_RESP0..3` 0x040..0x04C;
- `SDC_BLK_NUM` 0x050;
- DMA registers `0x08C..0x09C`;
- tuning / pad registers including `MSDC_PATCH_BIT*`, `MSDC_PAD_TUNE*`, `MSDC_DAT_RDDLY*`.

The Linux source uses both PIO and DMA. Its DMA setup supports a 36-bit DMA mask and coherent GPD/BD descriptor lists. A UEFI implementation must not copy Linux DMA assumptions: it needs an EDK2 DMA mapping/bounce-buffer strategy, explicit cache maintenance and address-width checks. A conservative initial driver should use bounded PIO for card identification and low-speed block transfers before enabling DMA or UHS timing.

## Why this is the current storage blocker

The firmware includes the generic EDK2 MMC stack, partition drivers and filesystem drivers, but no MSDC1 host driver that publishes `EFI_SD_MMC_PASS_THRU_PROTOCOL`. `MmcDxe` cannot discover a physical card without that host protocol. The existing `Msdc0ProbeDxe` is an MSDC0/eMMC probe, not the removable-card controller.

The expected protocol chain is:

`MtkMsdc1Dxe -> EFI_SD_MMC_PASS_THRU_PROTOCOL -> MmcDxe -> EFI_BLOCK_IO_PROTOCOL -> PartitionDxe -> FAT/NTFS -> EFI_SIMPLE_FILE_SYSTEM_PROTOCOL`.

This explains why the scanner can report no filesystem handles even though the same microSD is mounted by Android recovery. It does not implicate the GPIO driver by itself.

## Implementation gates

1. Capture the final target DTB/DTBO after bootloader fixups; verify MSDC1, clocks, IOCFG_LB, regulators and the EINT card-detect declaration.
2. Validate that the bootloader leaves the MSDC1 controller, topckgen/infracfg and PMIC power rails accessible at UEFI entry.
3. Add a read-only register inventory stage with strict timeout and no controller reset or clock writes.
4. Implement conservative clock and pinctrl setup for GPIO29–34 and configure card power with known VMMC/VQMMC states.
5. Implement reset, FIFO clear, command issue, response decode, CRC/timeout handling and card initialization in PIO mode.
6. Publish `EFI_SD_MMC_PASS_THRU_PROTOCOL`, then connect EDK2 `MmcDxe`.
7. Add block read/write tests on a disposable test card, then implement DMA and UHS only after the PIO path is stable.

No guessed clock mux values, regulator register writes, or DMA addresses should be added merely to make the driver compile. The source-level audit is not proof of hardware access or successful card I/O.
