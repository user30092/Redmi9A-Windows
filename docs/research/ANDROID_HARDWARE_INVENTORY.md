# Read-only Android hardware inventory

## Purpose

`tools/android_hardware_inventory.py` collects a privacy-filtered inventory from the running Android system over ADB. It is intended to identify the *active* platform devices and driver bindings rather than infer them from a static DTB or a list of kernel configuration options.

The collector is read-only. It does not request root, write to the phone, reboot it, change boot state, or access unique device identifiers. It intentionally excludes MMC CID/serial values, network addresses, IMEI, Android ID, and the input-device `Uniq` field.

## Capture

With Android running and USB debugging enabled, connect the handset to a trusted computer and verify that ADB sees it:

```sh
adb devices
```

Run the collector from the repository root:

```sh
python3 tools/android_hardware_inventory.py --output dandelion-hardware-inventory.json
```

If more than one device is attached, select the intended device with ADB's transport serial without putting it into the output file:

```sh
python3 tools/android_hardware_inventory.py --serial <adb-transport-serial> --output dandelion-hardware-inventory.json
```

The output file is created on the host computer. Review it before sharing; although the collector uses an allowlist and omits common unique identifiers, the result still describes the device's hardware configuration.

## Collected information

The collector inspects readable entries in:

- `/sys/bus/platform/devices`
- `/sys/bus/i2c/devices`
- `/sys/bus/spi/devices`
- `/sys/bus/mmc/devices` (never reads `cid`, `csd`, or serial attributes)
- `/sys/class/net` (never reads interface addresses)
- `/sys/class/graphics`
- `/sys/class/backlight`
- `/proc/bus/input/devices` (omits the `U:` unique-identity line)

For each visible device, it records a category, sysfs name, bound driver where exposed, allowlisted modalias and Device Tree compatible strings, and a small set of non-unique attributes. Access restrictions vary by Android build; an absent field means unavailable to the unprivileged collector, not that the hardware is absent.

## Interpretation

This is a live Linux runtime inventory, not a Windows driver inventory. A Linux driver name or Device Tree compatible string helps identify hardware and locate register/firmware documentation; it does not establish that a Windows ARM64 driver exists.

Priorities when reviewing a capture:

1. Identify the actual eMMC host controller and its bound Linux driver. A working Windows storage path is a boot-critical requirement.
2. Identify the active display/graphics and backlight devices, then correlate them with the panel and framebuffer information.
3. Identify the active touchscreen controller on I2C/SPI and its input-device name.
4. Identify USB controller/PHY, Wi-Fi, Bluetooth, audio, PMIC and sensor devices.
5. Compare the runtime device inventory with the static DTB/DTBO audit. Runtime bindings take precedence over unselected alternatives compiled into the kernel.

Do not infer missing controller register maps, interrupt assignments, clocks, or power sequences from a driver name alone. Those require matching source/DTS evidence and, where possible, runtime DT data.

## Validation and limitations

The parser is covered by host-side unit tests for platform UART identity, I2C touch identity, driver symlinks, allowlisted uevent parsing, and omission of unique input/network identifiers. GitHub Actions tests the parser; it does not connect to a phone.

No live inventory from the target handset is currently included in the repository. The next evidence step is a user-run capture from the normal Android installation. Until then, active controller identities remain unresolved.
