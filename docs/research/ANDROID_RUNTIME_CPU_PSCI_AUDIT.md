# Redmi 9A runtime CPU and PSCI evidence

## Purpose

This note separates the static CPU/PSCI description in the uploaded Android
boot DTB from what the running handset and its Linux kernel can establish.
It does not authorize enabling SMP in EDK2.

## Static DTB evidence already audited

The base FDT extracted from the uploaded \`boot.img\` contains eight
Cortex-A53 CPU nodes with MPIDR affinity values:

- Cluster 0: \`0x000\`, \`0x001\`, \`0x002\`, \`0x003\`
- Cluster 1: \`0x100\`, \`0x101\`, \`0x102\`, \`0x103\`

All eight nodes declare \`enable-method = "psci"\`. The \`/psci\` node declares
\`compatible = "arm,psci-1.0"\` and \`method = "smc"\`. The static \`/chosen\`
boot arguments include \`maxcpus=8\`.

These are the contents of the uploaded boot DTB, not a live \`/sys/firmware/fdt\`
capture. The bootloader may patch the final FDT before entering Linux. The
values must not be silently promoted to verified firmware behavior.

## Linux source evidence and version mismatch

The public downstream source \`SheatNoisette/linux-xiaomi-dandelion\` at
\`8974b9164af90d94603900b229264ae879a83a83\` is an Android Q kernel tree
whose project metadata identifies it as Linux 4.9.190. In that source:

- \`arch/arm64/kernel/psci.c\` implements the PSCI CPU boot operation by
  calling \`psci_ops.cpu_on(cpu_logical_map(cpu), __pa_symbol(secondary_entry))\`.
- \`drivers/firmware/psci.c\` reads the DT \`/psci\` \`method\` property and
  selects the SMC or HVC invocation function. For a DT method of \`smc\`,
  PSCI calls are issued through the Arm SMCCC SMC wrapper.
- The PSCI v0.2+ initialization probes \`PSCI_VERSION\`, then installs the
  standard \`CPU_ON\` function ID in the Linux PSCI operations.

This proves that this *reference kernel source* has a conventional PSCI
CPU_ON path. It does not prove that the target handset's currently installed
kernel is built from this tree or that its firmware returns success.

The previously inspected target \`boot.img\` contains a Linux banner:
\`4.19.127-perf-ga0b9294047ee\`. That is not the 4.9.190 reference tree.
No matching 4.19.127 source revision has been established in this audit.
Therefore the 4.9.190 code is a mechanism reference only, not a source-level
match for the installed kernel.

## Read-only runtime collector

The project adds \`tools/android_cpu_runtime_snapshot.py\`. It uses only
\`adb exec-out cat\` to read:

- \`/sys/devices/system/cpu/online\`
- \`/sys/devices/system/cpu/present\`
- \`/sys/devices/system/cpu/possible\`
- \`/proc/cpuinfo\` (only non-identity CPU fields are retained)
- \`/sys/firmware/fdt\` (stored as base64 in the snapshot)

It does not request root, reboot the phone, change CPU state, write files to
the device, or store the ADB serial in the output.

Capture from a host with ADB already authorized:

    python3 tools/android_cpu_runtime_snapshot.py capture \
      --output dandelion-cpu-runtime-snapshot.json

Analyze the captured evidence:

    python3 tools/android_cpu_runtime_snapshot.py analyze \
      dandelion-cpu-runtime-snapshot.json \
      --output dandelion-cpu-runtime-report.json

The tool reports Linux online/present/possible CPU sets separately from
runtime FDT CPU nodes and PSCI properties. It warns on inconsistent counts
instead of guessing how to reconcile them. If Android denies access to
\`/sys/firmware/fdt\`, the report marks that evidence unavailable.

## Interpretation boundaries

A runtime \`online\` set of eight CPUs would establish that Linux currently
has eight online logical CPUs. Combined with a live FDT containing eight
PSCI-enabled CPU nodes, it would be strong runtime evidence that the Android
boot path supports those CPUs. It would still not identify which stage
powered each CPU or prove that a new EDK2 image can call PSCI safely.

A PSCI \`method = "smc"\` property identifies the advertised conduit for the
Linux handoff. It does not establish that PSCI calls are permitted from the
new UEFI execution context, that the call is routed to the same firmware
owner, or that \`PSCI_CPU_ON\` will accept an EDK2 secondary entry address.

The collector does not call PSCI functions. It deliberately avoids probing
unknown firmware functions from a new execution environment.

## SMP gate remains closed

Before changing the EDK2 single-core profile, the project still needs:

1. Runtime CPU topology and live FDT from the exact target firmware.
2. The exact installed-kernel source or equivalent build provenance for the
   \`4.19.127-perf-ga0b9294047ee\` kernel.
3. A documented firmware/ATF PSCI contract for \`CPU_ON\`, including the
   accepted entry-point execution state, context argument, return codes,
   and secondary release behavior.
4. A corrected fork-specific SEC/PrePi entry path with unique per-CPU
   stacks, correct VBAR setup, and a defined primary/secondary dispatch.
5. GICv3 Redistributor and Generic Timer validation per CPU.

Until these conditions are met, keep \`PcdCoreCount\` and \`PcdClusterCount\`
at one. A passing parser test or EDK2 build is not hardware validation.

## Sources

- Uploaded target boot DTB audit:
  \`docs/platform/DANDELION_PLATFORM_REQUIREMENTS.md\`
- Installed boot image kernel identity:
  \`docs/research/DTBO_FIXUP_RESOLUTION.md\`
- Downstream Linux 4.9.190 source:
  \`https://github.com/SheatNoisette/linux-xiaomi-dandelion/tree/8974b9164af90d94603900b229264ae879a83a83\`
- Linux PSCI CPU operations:
  \`https://github.com/SheatNoisette/linux-xiaomi-dandelion/blob/8974b9164af90d94603900b229264ae879a83a83/arch/arm64/kernel/psci.c\`
- Linux PSCI conduit and function initialization:
  \`https://github.com/SheatNoisette/linux-xiaomi-dandelion/blob/8974b9164af90d94603900b229264ae879a83a83/drivers/firmware/psci.c\`
