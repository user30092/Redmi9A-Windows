# Android runtime memory snapshot

## Purpose

The stock boot image contains a static base DTB whose memory declaration is 512 MiB, while the device's Settings application reports 2 GB of RAM. These statements describe different evidence sources. A bootloader may modify the FDT before handing it to Linux, and Linux reservations mean that MemTotal is expected to be lower than installed physical RAM.

This tool records read-only runtime evidence from a normally booted Android system. It does not reboot the phone, request elevated ADB privileges, write to device storage, change partitions, or create firmware.

## Capture

Run from a host with Android Platform Tools installed and USB debugging already available:

    python3 tools/android_runtime_snapshot.py capture --output dandelion-runtime-snapshot.json

When more than one device is attached, select the intended device with the optional --serial argument. The identifier is used only to select the ADB target and is deliberately omitted from the resulting JSON.

The collector reads:

- /proc/meminfo — Linux memory counters such as MemTotal and MemAvailable;
- /proc/iomem — address ranges labelled System RAM and their nested reservations;
- /proc/cmdline — kernel boot arguments, with identity-like arguments redacted;
- /sys/firmware/fdt — the FDT exposed by the running kernel, when readable.

Unavailable or permission-restricted paths are recorded as unavailable rather than replaced with guessed values. The collector does not run adb root.

## Analysis

Analyze a saved snapshot without connecting the phone:

    python3 tools/android_runtime_snapshot.py analyze dandelion-runtime-snapshot.json --output dandelion-runtime-memory-report.json

The report compares the total memory described by the live FDT with the union of System RAM ranges in /proc/iomem. It reports MemTotal separately and explicitly does not treat it as physical RAM. It also lists both the FDT memory-reservation map (the header-level address/size pairs) and the separate /reserved-memory node descriptions. These are kept separate because they are distinct Device Tree reservation mechanisms; the report does not silently merge or subtract them.

Address masking, missing procfs entries, vendor-specific reserved ranges and kernel configuration may limit what the Android shell user can read. A missing FDT or /proc/iomem entry is an evidence gap, not proof that memory does not exist.

## Interpretation for DandelionPkg

Do not generate UEFI memory descriptors from the static 512 MiB base DTB, the Settings label, or MemTotal alone. Compare the live FDT, /proc/iomem and the memory counters; account for secure-world, modem, GPU, display and firmware reservations; then independently validate the physical map. The tool is an evidence collector, not a UEFI memory-map generator.

## Privacy and safety

The JSON contains hardware address ranges and kernel configuration details but does not intentionally include the ADB serial. Identity-like kernel boot arguments are redacted before storage. Review the report before sharing it publicly. All device-side operations are read-only.
