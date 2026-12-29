#!/usr/bin/env python3
"""Read-only capture of Android's live memory/FDT view over ADB.

Does not request root, change boot state, or collect device-unique identifiers.
The optional raw FDT is useful for independent offline parsing.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, Callable

from tools.dtbo_resolve import FormatError, memory_ranges, parse_fdt

SCHEMA_VERSION = 1
READ_PATHS = {
    "cmdline": "/proc/cmdline",
    "meminfo": "/proc/meminfo",
    "iomem": "/proc/iomem",
    "fdt": "/sys/firmware/fdt",
    "memory_reg": "/sys/firmware/devicetree/base/memory/reg",
    "chosen_bootargs": "/sys/firmware/devicetree/base/chosen/bootargs",
}


class RuntimeAuditError(ValueError):
    """Raised when ADB capture cannot produce a useful live report."""


def parse_meminfo(raw: str) -> dict[str, int]:
    result: dict[str, int] = {}
    for line in raw.splitlines():
        match = re.match(r"^([A-Za-z_()]+):\s+(\d+)\s+kB\b", line)
        if match:
            result[match.group(1)] = int(match.group(2))
    return result


def parse_iomem(raw: str) -> list[dict[str, str]]:
    ranges = []
    for line in raw.splitlines():
        match = re.match(r"^\s*([0-9a-fA-F]+)-([0-9a-fA-F]+)\s*:\s*(.*?)\s*$", line)
        if not match:
            continue
        start, end = int(match.group(1), 16), int(match.group(2), 16)
        if end < start:
            continue
        ranges.append({
            "start": f"0x{start:x}",
            "end_inclusive": f"0x{end:x}",
            "size": f"0x{end - start + 1:x}",
            "name": match.group(3),
        })
    return ranges


def parse_live_fdt(blob: bytes) -> dict[str, Any]:
    tree = parse_fdt(blob)
    memory = memory_ranges(tree)
    chosen = tree["nodes"].get("/chosen", {})
    bootargs_raw = chosen.get("raw_properties", {}).get("bootargs", b"")
    bootargs = bootargs_raw.rstrip(b"\0").decode("utf-8", "replace")
    return {
        "fdt_totalsize": tree["total_size"],
        "root_model": tree["root"]["properties"].get("model", []),
        "root_compatible": tree["root"]["properties"].get("compatible", []),
        "memory_ranges": memory,
        "chosen_bootargs": bootargs,
        "node_count": len(tree["nodes"]),
    }


def _adb_read(
    adb: str, serial: str | None, path: str, timeout: int
) -> tuple[bytes | None, str | None]:
    command = [adb]
    if serial:
        command.extend(["-s", serial])
    command.extend(["exec-out", "cat", path])
    try:
        completed = subprocess.run(
            command, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            check=False, timeout=timeout,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return None, str(exc)
    if completed.returncode != 0:
        error = completed.stderr.decode("utf-8", "replace").strip()
        return None, error or f"adb exited with status {completed.returncode}"
    return completed.stdout, None


def collect_runtime_audit(
    adb: str = "adb",
    serial: str | None = None,
    timeout: int = 20,
    reader: Callable[[str, str | None, str, int], tuple[bytes | None, str | None]] = _adb_read,
) -> tuple[dict[str, Any], bytes | None]:
    captured: dict[str, bytes] = {}
    errors: dict[str, str] = {}
    for key, path in READ_PATHS.items():
        data, error = reader(adb, serial, path, timeout)
        if error is not None or data is None:
            errors[key] = error or "no data"
        else:
            captured[key] = data

    if not any(key in captured for key in ("meminfo", "cmdline", "fdt", "memory_reg")):
        raise RuntimeAuditError(
            "no useful live memory/FDT data was readable; check ADB connection and sysfs permissions"
        )

    meminfo = parse_meminfo(captured.get("meminfo", b"").decode("utf-8", "replace"))
    iomem = parse_iomem(captured.get("iomem", b"").decode("utf-8", "replace"))
    cmdline = captured.get("cmdline", b"").decode("utf-8", "replace").strip()
    fdt_report = None
    fdt_blob = captured.get("fdt")
    if fdt_blob:
        try:
            fdt_report = parse_live_fdt(fdt_blob)
        except FormatError as exc:
            errors["fdt_parse"] = str(exc)

    memory_reg = captured.get("memory_reg")
    return {
        "schema_version": SCHEMA_VERSION,
        "captured_at_utc": datetime.now(timezone.utc).isoformat(),
        "capture_method": "ADB exec-out read-only procfs/sysfs reads",
        "device_identifier_stored": False,
        "privacy": {
            "collects_serial_or_imei": False,
            "collects_network_addresses": False,
            "collects_mmc_cid": False,
        },
        "cmdline": cmdline,
        "meminfo_kib": meminfo,
        "memtotal_mib": round(meminfo["MemTotal"] / 1024, 2) if "MemTotal" in meminfo else None,
        "iomem_ranges": iomem,
        "live_fdt": fdt_report,
        "memory_reg_property_hex": memory_reg.hex() if memory_reg else None,
        "chosen_bootargs_hex": captured.get("chosen_bootargs", b"").hex() or None,
        "read_errors": errors,
        "interpretation": [
            "MemTotal is Linux-managed usable memory, not necessarily installed physical RAM.",
            "The live FDT, when readable, is the tree exposed by the running kernel; it may already reflect bootloader fixups.",
            "A missing /proc/iomem or /sys/firmware/fdt entry is reported as a permission/availability limitation, not treated as an empty map.",
            "This report does not establish a safe UEFI memory map; secure-world and device reservations still require reconciliation.",
        ],
    }, fdt_blob


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("-o", "--output", type=Path, default=Path("dandelion-runtime-memory.json"))
    parser.add_argument("--fdt-output", type=Path, help="optionally save the raw live FDT when readable")
    parser.add_argument("--adb", default="adb")
    parser.add_argument("--serial", help="select one attached device; never stored in output")
    parser.add_argument("--timeout", type=int, default=20)
    args = parser.parse_args(argv)
    try:
        if args.timeout < 1:
            raise RuntimeAuditError("timeout must be positive")
        report, fdt_blob = collect_runtime_audit(args.adb, args.serial, args.timeout)
        args.output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        if args.fdt_output and fdt_blob:
            args.fdt_output.write_bytes(fdt_blob)
    except (OSError, RuntimeAuditError) as exc:
        print(f"android_runtime_memory_audit: error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
