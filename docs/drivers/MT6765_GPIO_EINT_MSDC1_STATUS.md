# MT6765 GPIO, EINT and microSD implementation status

**Target:** Redmi 9A / dandelion, MT6762G / MT6765 family  
**Updated:** 2026-12-31  
**Evidence class:** source audit and CI integration; no new hardware test is claimed.

## GPIO and pin control

Existing implementation is in:
- `DandelionPkg/Drivers/MtkGpioDxe/MtkGpioDxe.c`
- `DandelionPkg/Library/MtkPinctrlCoreLib/MtkPinctrlCore.c`
- `DandelionPkg/Include/Protocol/MtkGpio.h`

Implemented protocol operations:
- GPIO input read and output write;
- direction read/write;
- mux mode read/write;
- input-enable (IES);
- Schmitt trigger (SMT);
- raw drive-strength field read/write;
- pull-up / pull-down using either PU/PD fields or the PUPD/R0/R1 combination.

The field tables are translated from the MT6765 Linux pinctrl source and cover the SoC's 179 GPIO indices. Unsupported per-pin fields return `EFI_UNSUPPORTED` instead of writing an invented register location. Drive strength is exposed as a raw hardware field; it is not translated to milliamps because the encoding is pin/group dependent.

**Important packaging correction:** the upstream fork's `MT6765Pkg.fdf` has an empty GPIO section. Declaring a module in the DSC does not place it in the firmware volume. The build now runs `tools/integrate_dandelion_drivers.py` to add both GPIO and EINT INF entries to `[FV.FvMain]`. This must be confirmed in the generated FDF/FV audit after CI.

## EINT

New implementation:
- `DandelionPkg/Drivers/MtkEintDxe/MtkEintDxe.c`
- `DandelionPkg/Include/Protocol/MtkEint.h`

The DXE driver provides bounded AP-domain operations for 160 EINT lines:
- configure falling/rising edge and low/high level;
- mask / unmask;
- acknowledge;
- inspect pending status;
- configure supported debounce intervals on the first 13 lines, and only when configured as level-sensitive.

Register offsets and AP-line limits follow the MT6765 Linux `mtk-eint.c` / `pinctrl-mt6765.c` implementation. On initialization the driver enables the AP EINT domain and masks all AP lines, leaving each line masked until a client explicitly configures and unmasks it.

**Not implemented:** CPU interrupt dispatch, GICv3 integration, EFI event delivery, dual-edge emulation and wake routing. The protocol is a controller-control interface, not proof that asynchronous interrupts reach DXE clients. This is intentional while GIC ownership and the platform's interrupt path remain unverified.

## microSD / MSDC1

Detailed source findings and the staged implementation plan are in [MSDC1_HOST_DRIVER_PORT.md](MSDC1_HOST_DRIVER_PORT.md).

There is still no MediaTek MSDC1 host-controller DXE driver in this repository. The generic EDK2 MMC stack cannot create a card device by itself: it needs a host driver that publishes the SD/MMC pass-through protocol. The existing upstream `Msdc0ProbeDxe` is an MSDC0/eMMC probe, not an MSDC1 microSD host.

Source-level MT6765 DTS findings:
- MSDC1 base: `0x11240000`, register window `0x10000`;
- GIC interrupt: SPI 80, level-low;
- 4-bit removable SD bus;
- card detect: PIO/EINT 1, falling edge;
- MSDC1 pins: GPIO 29–34, function 1;
- separate MSDC1 source/host clocks and VMMC/VQMMC supplies;
- MSDC1 top block: `0x11C90000`.

These are reference-tree values, not yet validated against the final live DTB/DTBO and the phone's pre-UEFI power/clock state. No controller register writes are made by this phase. A real MSDC1 driver must implement clock/power setup, pinctrl, card detect, command/data state machines, timeout/error recovery and DMA/cache coherency before publishing `EFI_SD_MMC_PASS_THRU_PROTOCOL`.

## Why EFI discovery currently reports no filesystems

`EFI scan: no filesystem handles` means no handle exposed `EFI_SIMPLE_FILE_SYSTEM_PROTOCOL`. It does not by itself identify GPIO as the cause. The expected chain is:

`MSDC1 host driver -> EFI_SD_MMC_PASS_THRU_PROTOCOL -> MmcDxe -> Block I/O -> PartitionDxe -> FAT/NTFS -> Simple File System`.

With no MSDC1 host driver in the image, the microSD path is not yet implemented. Therefore the next storage milestone is a real MSDC1 host controller, not changes to the EFI file scanner.

## Validation status

| Layer | Source present | Included in FV by build integration | Hardware verified |
|---|---:|---:|---:|
| GPIO / pinctrl | Yes | FDF integration added; CI FV audit pending | No |
| IOCFG / pinconf | Yes | Through GPIO DXE; CI FV audit pending | No |
| EINT register control | Yes | FDF integration added; CI FV audit pending | No |
| EINT CPU dispatch / EFI events | No | No | No |
| MSDC1 host controller | No | No | No |
| Generic MMC / partition / filesystem stack | Upstream EDK2 modules | Yes, subject to FV audit | No |

A successful compile or FV inclusion is not a hardware validation result.
