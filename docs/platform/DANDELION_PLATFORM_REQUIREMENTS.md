# Dandelion platform requirements derived from the uploaded boot DTB

**Evidence input:** base DTB extracted from the user-uploaded boot.img.  
**Scope:** static FDT inventory and implications for a future DandelionPkg. This is not a live-device memory map or a boot test.

## 1. CPU topology

The static base FDT contains eight Cortex-A53 CPU nodes:

| FDT path | reg / MPIDR affinity value | Aff1 cluster | Aff0 core |
|---|---:|---:|---:|
| /cpus/cpu@000 | 0x000 | 0 | 0 |
| /cpus/cpu@001 | 0x001 | 0 | 1 |
| /cpus/cpu@002 | 0x002 | 0 | 2 |
| /cpus/cpu@003 | 0x003 | 0 | 3 |
| /cpus/cpu@100 | 0x100 | 1 | 0 |
| /cpus/cpu@101 | 0x101 | 1 | 1 |
| /cpus/cpu@102 | 0x102 | 1 | 2 |
| /cpus/cpu@103 | 0x103 | 1 | 3 |

The parent /cpus declares one address cell; each reg value therefore encodes the affinity value. In the conventional MPIDR affinity interpretation, Aff1 is the cluster and Aff0 is the core within that cluster. All eight CPU nodes declare enable-method = psci. The static /chosen/bootargs includes maxcpus=8.

**DandelionPkg requirements:**
- PEI core information must describe all eight MPIDR values, not the one-core reference array.
- ACPI MADT must describe the eight CPUs with their actual MPIDRs and valid GIC CPU interfaces.
- Do not infer power-management support from topology alone; PSCI calls must be characterized separately.
- Reconcile the topology with runtime firmware/kernel evidence before marking it hardware-verified.

## 2. PSCI handoff

The FDT contains /psci with compatible arm,psci-1.0 and method smc. All eight CPU nodes select psci as their enable method. This gives a concrete firmware handoff contract to investigate for CPU_ON and other PSCI calls. It does not prove that every PSCI function is implemented or accessible from a new boot environment.

## 3. Interrupt controller

The base FDT contains /interrupt-controller@0c000000 with:
- compatible arm,gic-v3;
- #redistributor-regions = 1;
- #interrupt-cells = 3;
- first register range 0x0c000000, size 0x40000;
- second register range 0x0c100000, size 0x200000;
- a third register range 0x10200a80, size 0x50.

The same 0x10200a80/0x50 range is also described by a separate FDT node, /intpol-controller@10200a80, compatible mediatek,mt6577-sysirq. The public MT6765 downstream DTS comments this third range as intpol and declares the same standalone sysirq node. This is a MediaTek interrupt-polarity/sysirq block, not a GIC CPU-interface register bank. There is a binding ambiguity worth preserving: the generic arm,gic-v3 binding orders optional GICC after the GICD and GICR ranges, while this vendor DT puts the intpol range in that third position. Do not encode it as GICC in ACPI merely because it is the third reg tuple; represent it as a separate vendor block if firmware needs it, subject to independent register-level validation.

The FDT also has vendor-specific gic500@0c000000 and gic_cpu@0c400000 nodes. Their existence is not a reason to substitute a GICv2 CPU interface for the explicit GICv3 node.

**DandelionPkg requirements:**
- use a GICv3-aware implementation and construct matching ACPI GIC distributor/redistributor descriptions;
- verify redistributor stride/region coverage for all eight CPUs;
- keep the MediaTek intpol/sysirq block distinct from GICD/GICR and from ACPI GICC; do not map it as a CPU interface;
- do not copy the reference project's GIC/ACPI values blindly.

## 4. Generic timer

The FDT has /timer with compatible arm,armv8-timer, interrupt-parent pointing to the GICv3 node, and clock-frequency 0x00c65d40 (13,000,000 Hz).

Its four interrupt triplets, exactly as encoded, are:
- <1 13 8>;
- <1 14 8>;
- <1 11 8>;
- <1 10 8>.

These are four ARM architectural timer interrupt descriptions (secure, non-secure, virtual and hypervisor positions in the standard armv8 timer binding). The firmware/OS handoff needs to agree on timer interrupts and trigger/polarity flags. A timer node in the static FDT does not prove that routing survives a new EDK2 stage unchanged.

## 5. UART and early debug

The base FDT describes two MediaTek UART nodes:

| Node | Compatible strings | Register base | Range size | Interrupt cells |
|---|---|---:|---:|---|
| /serial@11020000 | mediatek,mt6758-uart; mediatek,mt6577-uart | 0x11002000 | 0x1000 | <0 0x5b 8> |
| /serial@11030000 | mediatek,mt6758-uart; mediatek,mt6577-uart | 0x11003000 | 0x1000 | <0 0x5c 8> |

The first UART is consistent with the bootargs console console=ttyS0,921600n1. Exact UART clock source, reset state, pinmux and whether LK leaves it usable after handoff still need to be established.

A UEFI serial driver should be target-specific, not generic PL011. The reference MT6765 EDK2 SPCR source describes PL011 and is not suitable evidence for these MediaTek UARTs.

## 6. Memory remains a hard blocker

The base FDT /memory property declares start 0x40000000 and size 0x20000000 (512 MiB). This does not match the target's reported 2 GiB and is not repaired by the uploaded DTBO. Other reserved-memory allocation ranges exceed this static /memory region. The static tree may be a template or may be patched by LK before the kernel starts; neither explanation is proven from the uploaded files.

**Do not use the 512 MiB node, a 2 GiB product specification, or roo's 3 GiB map as a final EDK2 memory map.** DandelionPkg needs a complete, runtime-confirmed map of usable RAM and every secure/modem/firmware/GPU/display carveout. The reference implementation builds HOBs from a fixed compile-time descriptor table; that table must be replaced with a dandelion-specific, evidence-based design.

## 7. Display, touch and storage boundaries

- Stock kernel Kconfig gives 720x1600 and a list of alternative LCM drivers; active panel remains unknown.
- The DTBO atag,videolfb-lcmname does not match any panel name in the extracted kernel image/config; its role and input provenance remain unresolved.
- Multiple touchscreen alternatives are compiled into the kernel; active controller remains unknown.
- The ramdisk fstabs describe Android logical system/vendor/product, AVB metadata, F2FS userdata, ext4 cache, and distinct boot/recovery partitions. This is not a Windows partition layout.
- The stock kernel includes MediaTek eMMC and USB support, but there are no Windows drivers established for those devices.

## 8. Required evidence before DandelionPkg implementation can be hardware-validated

| Subsystem | Static evidence available | Still required |
|---|---|---|
| CPU | 8 A53, MPIDR affinities 0–3 and 0x100–0x103 | Runtime CPU topology and PSCI function behavior |
| PSCI | v1.0, SMC conduit | Firmware call availability and CPU_ON result |
| Interrupts | GICv3, GICD/GICR bases, separate intpol/sysirq block | redistributor stride, per-core routing, whether/how UEFI needs sysirq polarity programming |
| Timer | ARMv8 generic timer, 13 MHz, four interrupt descriptions | Timer behavior after new firmware handoff |
| UART | MTK UART register bases and console args | Pinmux, clock/reset, actual readable debug stream |
| RAM | Static base FDT says 512 MiB | Live final FDT, /proc/iomem, reserved regions and physical inventory |
| Display | 720x1600 kernel Kconfig | Exact LCM variant, DSI init sequence, framebuffer handoff |
| Touch | Several compiled candidates | Active controller and wiring/interrupts |
| eMMC | Kernel support and Android fstab | Host controller state and Windows driver path |
| USB | MTK controller support in kernel | Controller role/state and Windows driver path |

## 9. Read-only platform inventory tool

The project adds tools/dandelion_platform_audit.py, which extracts the base DTB from a legacy Android boot image and reports CPU affinities, PSCI, GIC, timer, UART and static memory ranges. It does not merge DTBO or generate firmware configuration.

Example:

    python3 tools/dandelion_platform_audit.py boot.img --output dandelion-platform.json

Synthetic tests validate address decoding, CPU-cluster reporting, static memory warnings, UART register decoding and matching the vendor sysirq range against the repeated third GIC-node range. They are not hardware tests.


## 10. Runtime memory evidence collection

The 512 MiB range in the uploaded boot image is a static base-DTB value. The device Settings application reports 2 GB installed RAM; neither value should be substituted for a live firmware memory map.

The project now provides tools/android_runtime_snapshot.py. It collects read-only copies of /proc/meminfo, /proc/iomem, /proc/cmdline and /sys/firmware/fdt through ADB. Identity-like boot arguments are redacted, the device serial is not stored, and the collector does not request adb root.

Capture and analyze:

    python3 tools/android_runtime_snapshot.py capture --output dandelion-runtime-snapshot.json
    python3 tools/android_runtime_snapshot.py analyze dandelion-runtime-snapshot.json --output dandelion-runtime-memory-report.json

The report keeps three measurements separate:

- runtime FDT memory ranges, if the running kernel exposes /sys/firmware/fdt;
- the union of /proc/iomem ranges named System RAM;
- MemTotal and other Linux memory counters from /proc/meminfo.

MemTotal is not physical RAM: reserved memory and kernel/platform allocations make it smaller. The FDT and iomem totals are compared only as a consistency check; a mismatch is a blocker for further investigation, not a value to resolve by guessing. If either interface is unavailable or address-redacted, the report marks that evidence as missing. Synthetic host tests validate parsing and comparison logic; they do not prove the device's live map or UEFI bootability.

See docs/research/ANDROID_RUNTIME_MEMORY_AUDIT.md for collection details and interpretation limits.


## 11. UART register-access candidate

The uploaded base DTB's first UART is at 0x11002000 and advertises mediatek,mt6577-uart as a compatible fallback. The upstream Linux MediaTek 8250 driver matching that compatible configures 32-bit MMIO (UPIO_MEM32) and register shift 2, including in its early-console setup. This provides a concrete candidate access model for the first UEFI debug transport, but it does not prove that the target's LK handoff preserves clocks, pinmux or UART state.

The project adds a passive DandelionPkg/Library/MtkUartSerialPortLib candidate. It only uses standard RBR/THR/LSR accesses and does not configure the baud divider or MediaTek-specific high-speed registers. The static bootargs say console=ttyS0,921600n1; the library does not assume that it can reprogram or independently verify this speed.

The upstream MediaTek driver obtains the actual baud clock through the clock framework and contains a special high-speed/sample/fractional-divisor path at 115200 baud and above. A UEFI clock driver and any line-format changes remain out of scope until the exact clock and LK state are measured. Host tests prove the portable read/write algorithm only; the EDK2 adapter and physical UART are not hardware-verified.

See the [MT6765 UART porting note](../research/MT6765_UART_PORT.md).


## 11. Runtime CPU and PSCI evidence collection

The project now includes `tools/android_cpu_runtime_snapshot.py` to collect
Linux `online`, `present`, and `possible` CPU sets, sanitized CPU identity
fields from `/proc/cpuinfo`, and the live FDT through read-only ADB access.
It reports the runtime CPU nodes, their `enable-method` values, and the
`/psci` compatible/method properties without calling PSCI or changing CPU
state. The collector does not request root or retain the ADB serial.

Use it alongside the memory snapshot:

    python3 tools/android_cpu_runtime_snapshot.py capture --output dandelion-cpu-runtime-snapshot.json
    python3 tools/android_cpu_runtime_snapshot.py analyze dandelion-cpu-runtime-snapshot.json --output dandelion-cpu-runtime-report.json

Static boot-DTB evidence advertises eight Cortex-A53 CPUs across two clusters
and PSCI v1.0 via SMC. The public downstream Linux 4.9.190 reference source
contains a PSCI CPU_ON path, but the inspected installed boot image reports a
4.19.127-perf kernel. That source-version mismatch prevents treating the
4.9.190 implementation as the exact installed kernel. See
[`ANDROID_RUNTIME_CPU_PSCI_AUDIT.md`](../research/ANDROID_RUNTIME_CPU_PSCI_AUDIT.md).

Runtime online CPU counts still do not identify which firmware stage powered
the CPUs and do not prove that EDK2 can safely call PSCI CPU_ON. Keep the
single-core EDK2 profile until the exact target runtime and firmware contract
are established.
