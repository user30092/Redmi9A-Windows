# Android runtime memory and FDT capture

## Purpose

The static base DTB extracted from the target boot image declares 512 MiB, while the handset's Android Settings reports 2 GB installed RAM. The static DTB alone cannot resolve this discrepancy. Linux may receive a bootloader-patched FDT, and its MemTotal is expected to be lower than installed RAM because of reserved regions and kernel allocations.

This read-only collector gathers the live view exposed by the currently running Android kernel. It does not reboot, request root, alter partitions, or change device state.

## Usage

From a host with Android Platform Tools and Python 3:

```sh
python3 tools/android_runtime_memory_audit.py --output dandelion-runtime-memory.json --fdt-output dandelion-live.dtb
```

If multiple devices are connected, select the intended device with `--serial`; the selected serial is not written to the report.

The collector attempts to read:

- `/proc/cmdline`
- `/proc/meminfo`
- `/proc/iomem`
- `/sys/firmware/fdt`
- `/sys/firmware/devicetree/base/memory/reg`
- `/sys/firmware/devicetree/base/chosen/bootargs`

Some Android builds restrict access to one or more paths. The tool records each access error independently and still returns a report when useful memory/cmdline data is available. It does not try `su`, root, or permission workarounds.

## Interpretation

- `MemTotal` is the Linux-managed memory total, not the physical RAM capacity printed by Settings.
- The raw live FDT, if exposed, can be parsed offline and compared with the static boot.img DTB.
- `/proc/iomem` can expose the kernel's current resource ranges, but is not guaranteed to list every reserved region or secure-world allocation.
- A missing FDT or iomem file is an availability limitation, not evidence that the hardware resource does not exist.

Do not turn this report directly into a UEFI memory map. Reconcile all carveouts and reserved regions, including modem, secure world, GPU/display, firmware and DMA pools, before defining EDK2 memory descriptors.

## Privacy and safety

The collector does not read serial numbers, IMEI, Android ID, network addresses or MMC CID. It is read-only and does not request root or execute any write/flash operation.
