# MSDC0 eMMC reference-driver audit

**Target:** Redmi 9A / dandelion (MT6765 family)  
**Reference:** [ajejdsn/edk2-blossom](https://github.com/ajejdsn/edk2-blossom)  
**Inspected commit:** `22589253695b6edf607075151a96d2af1bddf924` (2026-12-25)  
**Driver source:** `MT6765Pkg/Drivers/Msdc0ProbeDxe/Msdc0ProbeDxe.c`  
**Inspected source blob:** `28053ba0a48adad0f4903365928a28c14cbc99cb`

## Result

The fork contains the most relevant eMMC implementation we have found so far: an EDK2 `EFI_MMC_HOST_PROTOCOL` DXE driver for MSDC0. Its README reports 8-bit SDR operation at up to 50 MHz, DMA transfers and FAT32 boot on the author's device. Those are upstream author reports, not validation on this Redmi 9A.

**Decision: reference only; do not wire it into DandelionPkg yet.** The source is useful for understanding the MT6765 controller and EDK2 MMC callback contract, but several assumptions are coupled to the author's board and firmware.

## What the source actually implements

- Fixed MSDC0 register base `0x11230000`.
- Controller initialization, reset, FIFO handling and clock setup.
- MMC command/response handling, including delayed data commands.
- Descriptor-mode DMA through a below-4-GiB bounce buffer.
- GPD/BD descriptor construction and cache maintenance.
- Read/write chunking, multi-block stop handling, read retries and tuning.
- A callback that disables the controller's interrupt enables and attempts to quiesce DMA at `ExitBootServices`.

The fork's board descriptor also uses a 2 GiB memory size beginning at `0x40000000`, but that is a static build-time map. It is not proof that the same usable/reserved ranges apply to the user's handset. Do not copy its memory map into the target configuration.

## Port-blocking findings

| Finding | Evidence in inspected source | Why it matters |
|---|---|---|
| Hard-coded MMIO base | `#define MSDC0_BASE 0x11230000U` | Must match the target's actual controller mapping and be supplied through target configuration, not assumed from a sibling board. |
| Synthetic R1 response | `MSDC_FAKE_R1_READY`, cached response path in `MsdcSendCommand` / `MsdcReceiveResponse` | Some commands are deferred until the block-data callback; a fabricated response masks that no hardware response was received at that point. This needs protocol-level review against the exact EDK2 `MmcDxe` revision. |
| Deferred data commands | `mPendingValid`, `mPendingOpcode`, `mPendingArg` | Correctness depends on callback ordering and the MMC driver's assumptions about when a command has really completed. |
| 32-bit DMA addresses | Descriptor fields are `UINT32`; `MSDC_DMA_SA_HIGH` is written as zero | The controller path assumes descriptors and data buffers are below 4 GiB. Allocation constraints, address truncation, cache coherency and the target's DMA reachability all need validation. |
| Length narrowing | `Length / 512` is cast to `UINT32` in `MsdcTransfer` | No visible upper-bound check precedes narrowing. A port should reject unrepresentable lengths before any arithmetic or controller operation. |
| LBA narrowing | `EFI_LBA` is cast to `UINT32` for the command argument | The driver must validate the address range and card capacity rather than silently truncating a 64-bit LBA. |
| Fixed source clock | `MSDC_SRC_CLK_HZ = 400000000` | Divider calculations are only valid if the actual MSDC parent clock is confirmed. |
| Card state is assumed | `IsCardPresent` always returns TRUE; `IsReadOnly` always returns FALSE | These protocol callbacks report assumptions rather than detected card state or write protection. |

These findings are not a claim that the author's driver fails on the author's phone. They identify board/protocol assumptions that must not silently cross into a different target.

## Required work before any port

1. Pin and inspect the exact EDK2 revision used by the fork, especially `EmbeddedPkg/Drivers/MmcDxe`, its command sequencing and the MMC host protocol definition.
2. Trace the driver's delayed-command flow for CMD17/18/24/25 and CMD12 against that exact caller. Confirm whether cached responses are contract-compliant or merely a workaround.
3. Replace fixed MMIO and clock assumptions with target-owned configuration backed by device-tree/runtime evidence.
4. Add checked arithmetic for `Length`, block count, LBA range, descriptor count and buffer address calculations.
5. Define DMA address-width and cache-coherency requirements explicitly. Do not assume that a 32-bit descriptor format alone proves the allocated memory is safe for DMA.
6. Confirm the target controller's reset, clock, pinmux, bus-width and timing state from read-only hardware evidence before attempting any controller initialization.
7. Keep UEFI boot-time storage and Windows kernel storage separate: an EDK2 MMC host driver exposing Block I/O does not provide a Windows native eMMC controller driver after `ExitBootServices`.

## Automated source audit

The repository includes a read-only source scanner:

```sh
python3 tools/msdc0_reference_audit.py path/to/Msdc0ProbeDxe.c --output msdc0-audit.json
python3 -m unittest discover -s tests -p 'test_msdc0_reference_audit.py' -v
```

The scanner reports source patterns and line numbers. It does not compile or execute the driver, prove runtime behavior, or decide that a driver is safe. Its findings are intended as a porting checklist.

## Other fork components: current disposition

- **BootShim:** reuse the general ARM64 handoff idea only. Keep our parameterized shim and independent bounds audit; do not copy the fork's fixed load addresses.
- **2 GiB memory descriptor:** useful as a comparison point, not target truth. Our live FDT/`/proc/iomem` capture remains the prerequisite.
- **ACPI/GIC:** the fork README reports broken interrupts and its MADT exposes CPU0 only. It is not a Windows-ready interrupt implementation.
- **NTFS DXE:** README describes partial NTFS support and the driver as unstable. FAT support should remain the first boot-filesystem target; NTFS is optional research.
- **Windows drivers:** none of these EDK2 DXE components becomes a Windows kernel driver automatically.

## Sources

- [Fork README and build notes](https://github.com/ajejdsn/edk2-blossom/blob/22589253695b6edf607075151a96d2af1bddf924/README.md)
- [MSDC0 DXE source at inspected commit](https://github.com/ajejdsn/edk2-blossom/blob/22589253695b6edf607075151a96d2af1bddf924/MT6765Pkg/Drivers/Msdc0ProbeDxe/Msdc0ProbeDxe.c)
- [MSDC0 INF at inspected commit](https://github.com/ajejdsn/edk2-blossom/blob/22589253695b6edf607075151a96d2af1bddf924/MT6765Pkg/Drivers/Msdc0ProbeDxe/Msdc0ProbeDxe.inf)
