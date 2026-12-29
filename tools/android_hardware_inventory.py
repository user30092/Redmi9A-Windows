#!/usr/bin/env python3
"""Collect a privacy-filtered, read-only Android hardware inventory over ADB.

This host-side collector reads sysfs and procfs identifiers useful for driver
research. It does not request root, read device-unique serials/MAC addresses,
write to the device, or change its boot state.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

SCHEMA_VERSION = 1

# Only public hardware metadata is emitted. In particular, do not collect
# MMC CID/serial, network address, IMEI, Android ID, or device serial.
COLLECT_SCRIPT = r"""
emit_device() {
    category="$1"
    device="$2"
    [ -e "$device" ] || [ -L "$device" ] || return
    name=$(basename "$device")
    printf '@@DEVICE\t%s\t%s\n' "$category" "$name"

    driver_link=$(readlink "$device/driver" 2>/dev/null)
    if [ -z "$driver_link" ]; then
        driver_link=$(readlink "$device/device/driver" 2>/dev/null)
    fi
    if [ -n "$driver_link" ]; then
        driver_name=$(basename "$driver_link")
        printf 'DRIVER\t%s\n' "$driver_name"
    fi

    for attr in name modalias virtual_size bits_per_pixel type max_brightness; do
        if [ -r "$device/$attr" ]; then
            value=$(cat "$device/$attr" 2>/dev/null)
            [ -n "$value" ] && printf '%s\t%s\n' "$attr" "$value"
        fi
    done

    if [ -r "$device/uevent" ]; then
        while IFS= read -r line; do
            case "$line" in
                DRIVER=*|MODALIAS=*|OF_NAME=*|OF_FULLNAME=*|OF_COMPATIBLE_[0-9]*=*)
                    printf 'UEVENT\t%s\n' "$line"
                    ;;
            esac
        done < "$device/uevent"
    fi
}

collect_root() {
    category="$1"
    root="$2"
    for device in "$root"/*; do
        [ -e "$device" ] || [ -L "$device" ] || continue
        emit_device "$category" "$device"
    done
}

collect_root platform /sys/bus/platform/devices
collect_root i2c /sys/bus/i2c/devices
collect_root spi /sys/bus/spi/devices
collect_root mmc /sys/bus/mmc/devices
collect_root net /sys/class/net
collect_root graphics /sys/class/graphics
collect_root backlight /sys/class/backlight

if [ -r /proc/bus/input/devices ]; then
    printf '@@INPUT_DEVICES\n'
    while IFS= read -r line; do
        case "$line" in
            I:*|N:*|P:*|H:*|B:*)
                printf '%s\n' "$line"
                ;;
        esac
    done < /proc/bus/input/devices
fi
"""


class InventoryError(ValueError):
    """Raised when a collected inventory is malformed."""


def parse_inventory(raw: str) -> dict[str, Any]:
    """Parse the collector's allowlisted, line-oriented output."""
    devices: list[dict[str, Any]] = []
    input_lines: list[str] = []
    current: dict[str, Any] | None = None
    in_inputs = False

    for line in raw.splitlines():
        if line.startswith("@@DEVICE\t"):
            parts = line.split("\t", 2)
            if len(parts) != 3 or not parts[1] or not parts[2]:
                raise InventoryError(f"malformed device marker: {line!r}")
            current = {
                "category": parts[1],
                "name": parts[2],
                "driver": None,
                "modalias": [],
                "of_compatible": [],
                "attributes": {},
                "uevent": {},
            }
            devices.append(current)
            in_inputs = False
            continue

        if line == "@@INPUT_DEVICES":
            current = None
            in_inputs = True
            continue

        if in_inputs:
            if line.startswith(("I:", "N:", "P:", "H:", "B:")):
                input_lines.append(line)
            continue

        if current is None or "\t" not in line:
            continue
        key, value = line.split("\t", 1)
        value = value.strip()
        if not value:
            continue
        if key == "DRIVER":
            current["driver"] = value
        elif key == "modalias":
            current["modalias"].append(value)
        elif key == "UEVENT":
            event_key, separator, event_value = value.partition("=")
            if not separator:
                continue
            if event_key == "DRIVER" and current["driver"] is None:
                current["driver"] = event_value
            elif event_key == "MODALIAS":
                current["modalias"].append(event_value)
            elif event_key.startswith("OF_COMPATIBLE_"):
                current["of_compatible"].append(event_value)
            elif event_key in {"OF_NAME", "OF_FULLNAME"}:
                current["uevent"][event_key.lower()] = event_value
        elif key in {
            "name", "virtual_size", "bits_per_pixel", "type", "max_brightness"
        }:
            current["attributes"][key] = value

    for device in devices:
        device["modalias"] = sorted(set(device["modalias"]))
        device["of_compatible"] = sorted(set(device["of_compatible"]))

    return {
        "devices": devices,
        "input_device_lines": input_lines,
        "device_count": len(devices),
    }


def _run_adb(adb: str, serial: str | None, timeout: int) -> tuple[str | None, str | None]:
    command = [adb]
    if serial:
        command.extend(["-s", serial])
    command.extend(["exec-out", "sh", "-c", COLLECT_SCRIPT])
    try:
        completed = subprocess.run(
            command, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            check=False, timeout=timeout,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return None, str(exc)

    if completed.returncode != 0:
        message = completed.stderr.decode("utf-8", errors="replace").strip()
        return None, message or f"adb exited with status {completed.returncode}"
    return completed.stdout.decode("utf-8", errors="replace"), None


def collect_inventory(
    adb: str = "adb", serial: str | None = None, timeout: int = 30
) -> dict[str, Any]:
    raw, error = _run_adb(adb, serial, timeout)
    if error:
        raise InventoryError(error)
    assert raw is not None
    parsed = parse_inventory(raw)
    if parsed["device_count"] == 0 and not parsed["input_device_lines"]:
        raise InventoryError(
            "no readable hardware inventory entries were returned; "
            "check ADB connectivity and Android sysfs permissions"
        )
    return {
        "schema_version": SCHEMA_VERSION,
        "captured_at_utc": datetime.now(timezone.utc).isoformat(),
        "capture_method": "ADB exec-out read-only sysfs/procfs inventory",
        "device_identifier_stored": False,
        "privacy": {
            "collects_mmc_cid_or_serial": False,
            "collects_network_addresses": False,
            "collects_imei_or_android_id": False,
            "input_unique_ids_included": False,
            "uevent_fields_allowlisted": True,
        },
        **parsed,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("-o", "--output", type=Path, default=Path("dandelion-hardware-inventory.json"))
    parser.add_argument("--adb", default="adb", help="ADB executable path")
    parser.add_argument("--serial", help="select one attached device; never stored in output")
    parser.add_argument("--timeout", type=int, default=30)
    args = parser.parse_args(argv)

    try:
        if args.timeout < 1:
            raise InventoryError("timeout must be positive")
        inventory = collect_inventory(args.adb, args.serial, args.timeout)
        rendered = json.dumps(inventory, indent=2, sort_keys=True) + "\n"
        args.output.write_text(rendered, encoding="utf-8")
    except (OSError, InventoryError) as exc:
        print(f"android_hardware_inventory: error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
