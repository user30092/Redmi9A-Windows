# Android runtime hardware inventory

## Purpose

This tool gathers read-only runtime device bindings that help identify the exact platform, I2C/SPI peripherals, display class devices, network drivers and MMC devices exposed by the running Android kernel. It complements static DTB and Kconfig research. A loaded Linux driver is evidence of a Linux binding only; it is not a Windows driver.

## Capture

With the phone normally booted and ADB debugging already enabled, run:

    python3 tools/android_hardware_inventory.py --output dandelion-hardware-inventory.json

The tool uses one fixed read-only shell script through ADB. It inspects device names, bound driver names, modalias values, allowlisted OF compatible strings, selected display attributes and non-unique input device fields. It intentionally excludes MMC CID/serial, network addresses, IMEI, Android ID, device serial and input Unique values. It does not request root or modify the device.

When multiple devices are attached, an optional --serial selects the ADB target. The value is not written into the inventory.

## Data sources

- /sys/bus/platform/devices
- /sys/bus/i2c/devices
- /sys/bus/spi/devices
- /sys/bus/mmc/devices
- /sys/class/net
- /sys/class/graphics
- /sys/class/backlight
- /proc/bus/input/devices (identity-like Unique lines are excluded)

Unavailable paths are naturally omitted by the Android shell glob expansion. Some vendor kernels restrict sysfs visibility, so an absent device is not proof that the hardware is physically absent.

## Interpretation

Use the output to correlate active driver bindings with the static DTB and kernel configuration. Prioritize identifying the actual touchscreen controller, panel/display driver, Wi-Fi chipset and eMMC host. Do not copy a related device's driver binding without confirming the target-compatible strings and board revision.

A Linux driver name or modalias is a hardware-research lead, not a Windows driver implementation. Windows driver status must remain Unknown until a real ARM64 Windows driver is implemented and validated on this handset.
