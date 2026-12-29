#!/usr/bin/env python3
"""Capture and compare read-only Android runtime memory evidence over ADB.

The collector only reads procfs/sysfs files. It never requests adb root, writes
to the device, changes boot state, or stores the device serial in its output.
"""
from __future__ import annotations

import argparse
import base64
from datetime import datetime, timezone
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

from tools.dtinspect import FormatError, parse_fdt

SCHEMA_VERSION = 1
TEXT_PATHS = ("/proc/meminfo", "/proc/iomem", "/proc/cmdline")
FDT_PATH = "/sys/firmware/fdt"
RANGE_RE = re.compile(r"^\s*([0-9a-fA-F]+)-([0-9a-fA-F]+)\s*:\s*(.*?)\s*$")
MEMINFO_RE = re.compile(r"^([A-Za-z0-9_()]+):\s+(\d+)(?:\s+([A-Za-z]+))?\s*$")
SENSITIVE_CMDLINE_KEY = re.compile(
    r"(?:serial|device.?id|imei|meid|mac)", re.IGNORECASE
)


class SnapshotError(ValueError):
    """Raised when a runtime snapshot is malformed."""


def sanitize_cmdline(value: str) -> str:
    """Redact identity-like boot arguments before they enter the snapshot."""
    safe_tokens = []
    for token in value.split():
        key, separator, argument = token.partition("=")
        if separator and SENSITIVE_CMDLINE_KEY.search(key):
            safe_tokens.append(f"{key}=<redacted>")
        else:
            safe_tokens.append(token)
    return " ".join(safe_tokens)


def parse_meminfo(value: str) -> dict[str, dict[str, Any]]:
    """Parse Linux meminfo values while preserving their reported units."""
    result: dict[str, dict[str, Any]] = {}
    for line in value.splitlines():
        match = MEMINFO_RE.match(line.strip())
        if not match:
            continue
        name, raw_value, unit = match.groups()
        amount = int(raw_value)
        normalized_unit = unit or "count"
        item: dict[str, Any] = {"value": amount, "unit": normalized_unit}
        if normalized_unit.lower() == "kb":
            item["bytes"] = amount * 1024
        elif normalized_unit.lower() == "mb":
            item["bytes"] = amount * 1024 * 1024
        result[name] = item
    return result


def parse_iomem(value: str) -> list[dict[str, Any]]:
    """Parse /proc/iomem ranges; end addresses in this file are inclusive."""
    regions: list[dict[str, Any]] = []
    for line in value.splitlines():
        match = RANGE_RE.match(line)
        if not match:
            continue
        start = int(match.group(1), 16)
        end = int(match.group(2), 16)
        if end < start:
            continue
        prefix = line[:len(line) - len(line.lstrip())]
        regions.append({
            "start": f"0x{start:x}",
            "end_inclusive": f"0x{end:x}",
            "size_bytes": end - start + 1,
            "name": match.group(3).strip(),
            "indent": len(prefix),
        })
    return regions


def interval_union_size(regions: list[dict[str, Any]]) -> int:
    """Return union size for half-open intervals encoded by start and size."""
    intervals = []
    for region in regions:
        start = int(str(region["start"]), 16)
        size = int(region["size_bytes"])
        if size > 0:
            intervals.append((start, start + size))
    if not intervals:
        return 0
    intervals.sort()
    total = 0
    current_start, current_end = intervals[0]
    for start, end in intervals[1:]:
        if start > current_end:
            total += current_end - current_start
            current_start, current_end = start, end
        else:
            current_end = max(current_end, end)
    return total + current_end - current_start


def _source_text(snapshot: dict[str, Any], path: str) -> str | None:
    source = snapshot.get("sources", {}).get(path)
    if not isinstance(source, dict) or not source.get("available"):
        return None
    value = source.get("text")
    return value if isinstance(value, str) else None


def _decode_runtime_fdt(snapshot: dict[str, Any]) -> tuple[dict[str, Any] | None, str | None]:
    source = snapshot.get("sources", {}).get(FDT_PATH)
    if not isinstance(source, dict) or not source.get("available"):
        return None, None
    encoded = source.get("data_base64")
    if not isinstance(encoded, str):
        return None, "runtime FDT source has no base64 payload"
    try:
        blob = base64.b64decode(encoded, validate=True)
        return parse_fdt(blob), None
    except (ValueError, FormatError) as exc:
        return None, f"runtime FDT could not be parsed: {exc}"


def inspect_snapshot(snapshot: dict[str, Any]) -> dict[str, Any]:
    """Build an evidence report without treating MemTotal as physical RAM."""
    if snapshot.get("schema_version") != SCHEMA_VERSION:
        raise SnapshotError(
            f"unsupported snapshot schema version: {snapshot.get('schema_version')!r}"
        )

    warnings: list[str] = []
    meminfo_text = _source_text(snapshot, "/proc/meminfo")
    iomem_text = _source_text(snapshot, "/proc/iomem")
    cmdline_text = _source_text(snapshot, "/proc/cmdline")

    meminfo = parse_meminfo(meminfo_text or "")
    iomem_regions = parse_iomem(iomem_text or "")
    system_ram = [
        region for region in iomem_regions
        if region["name"].strip().lower() == "system ram"
    ]
    system_ram_total = interval_union_size(system_ram)

    fdt_tree, fdt_error = _decode_runtime_fdt(snapshot)
    if fdt_error:
        warnings.append(fdt_error)
    if fdt_tree is None:
        warnings.append(
            "The live FDT was not available; /proc/meminfo and /proc/iomem "
            "must be interpreted without it."
        )
    if not system_ram:
        warnings.append(
            "/proc/iomem did not expose a parseable System RAM range; "
            "this may be due to kernel permissions or address redaction."
        )
    if "MemTotal" not in meminfo:
        warnings.append("/proc/meminfo did not contain a parseable MemTotal value.")

    fdt_ranges = fdt_tree["memory_ranges"] if fdt_tree else []
    fdt_total = sum(int(item["size"], 16) for item in fdt_ranges)
    delta = None
    if fdt_tree and system_ram:
        delta = system_ram_total - fdt_total
        if abs(delta) > 1024 * 1024:
            warnings.append(
                "The live FDT memory total and /proc/iomem System RAM total "
                "differ by more than 1 MiB; investigate the final handoff map "
                "and nested reservations before defining UEFI memory."
            )

    mem_total = meminfo.get("MemTotal", {}).get("bytes")
    if mem_total is not None and fdt_total and mem_total > fdt_total:
        warnings.append(
            "MemTotal exceeds the memory described by the captured FDT. "
            "Do not derive a UEFI map from this snapshot until the evidence "
            "sources and address visibility have been checked."
        )

    status = {}
    for path in (*TEXT_PATHS, FDT_PATH):
        source = snapshot.get("sources", {}).get(path, {})
        status[path] = {
            "available": bool(source.get("available")) if isinstance(source, dict) else False,
            "error": source.get("error") if isinstance(source, dict) else "missing source record",
        }

    return {
        "schema_version": SCHEMA_VERSION,
        "captured_at_utc": snapshot.get("captured_at_utc"),
        "source_status": status,
        "kernel_memory": {
            "meminfo": meminfo,
            "memtotal_bytes": mem_total,
        },
        "iomem": {
            "system_ram_ranges": system_ram,
            "system_ram_total_bytes": system_ram_total,
            "all_parsed_regions": len(iomem_regions),
        },
        "runtime_fdt": {
            "available": fdt_tree is not None,
            "header": fdt_tree["fdt"] if fdt_tree else None,
            "memory_ranges": fdt_ranges,
            "memory_total_bytes": fdt_total if fdt_tree else None,
            "memory_reservation_map": fdt_tree["memory_reservations"] if fdt_tree else [],
            "reserved_memory_nodes": fdt_tree["reserved_memory"] if fdt_tree else [],
            "node_count": fdt_tree["node_count"] if fdt_tree else None,
        },
        "comparison": {
            "fdt_minus_iomem_bytes": delta,
            "within_one_mib": abs(delta) <= 1024 * 1024 if delta is not None else None,
            "memtotal_is_not_physical_ram": True,
        },
        "sanitized_kernel_cmdline": sanitize_cmdline(cmdline_text) if cmdline_text else None,
        "warnings": warnings,
    }


def _run_adb(adb: str, serial: str | None, path: str, timeout: int) -> tuple[bytes, str | None]:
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
        return b"", str(exc)
    if completed.returncode != 0:
        message = completed.stderr.decode("utf-8", errors="replace").strip()
        return b"", message or f"adb exited with status {completed.returncode}"
    if not completed.stdout:
        return b"", "source returned an empty payload"
    return completed.stdout, None


def capture_snapshot(
    adb: str = "adb", serial: str | None = None, timeout: int = 15
) -> dict[str, Any]:
    """Read procfs and the kernel's live FDT through adb exec-out."""
    sources: dict[str, Any] = {}
    for path in TEXT_PATHS:
        raw, error = _run_adb(adb, serial, path, timeout)
        if error:
            sources[path] = {"available": False, "error": error}
            continue
        text_value = raw.decode("utf-8", errors="replace").strip()
        if path == "/proc/cmdline":
            text_value = sanitize_cmdline(text_value)
        sources[path] = {"available": True, "text": text_value}

    fdt_raw, fdt_error = _run_adb(adb, serial, FDT_PATH, timeout)
    if fdt_error:
        sources[FDT_PATH] = {"available": False, "error": fdt_error}
    else:
        sources[FDT_PATH] = {
            "available": True,
            "encoding": "base64",
            "data_base64": base64.b64encode(fdt_raw).decode("ascii"),
        }

    return {
        "schema_version": SCHEMA_VERSION,
        "captured_at_utc": datetime.now(timezone.utc).isoformat(),
        "capture_method": "adb exec-out cat; read-only procfs/sysfs access",
        "device_identifier_stored": False,
        "sources": sources,
    }


def _write_json(value: dict[str, Any], output: Path | None) -> None:
    rendered = json.dumps(value, indent=2, sort_keys=True) + "\n"
    if output:
        output.write_text(rendered, encoding="utf-8")
    else:
        sys.stdout.write(rendered)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)

    capture_parser = commands.add_parser("capture", help="collect a read-only runtime snapshot")
    capture_parser.add_argument("-o", "--output", type=Path, default=Path("dandelion-runtime-snapshot.json"))
    capture_parser.add_argument("--adb", default="adb", help="ADB executable path")
    capture_parser.add_argument("--serial", help="select one attached device; never stored in output")
    capture_parser.add_argument("--timeout", type=int, default=15)

    analyze_parser = commands.add_parser("analyze", help="analyze a previously captured JSON snapshot")
    analyze_parser.add_argument("snapshot", type=Path)
    analyze_parser.add_argument("-o", "--output", type=Path, help="write the analysis report")

    args = parser.parse_args(argv)
    try:
        if args.command == "capture":
            if args.timeout < 1:
                raise SnapshotError("timeout must be positive")
            snapshot = capture_snapshot(args.adb, args.serial, args.timeout)
            _write_json(snapshot, args.output)
            if not any(item.get("available") for item in snapshot["sources"].values()):
                return 2
            return 0

        snapshot = json.loads(args.snapshot.read_text(encoding="utf-8"))
        if not isinstance(snapshot, dict):
            raise SnapshotError("snapshot root must be a JSON object")
        report = inspect_snapshot(snapshot)
        _write_json(report, args.output)
        return 0
    except (OSError, json.JSONDecodeError, SnapshotError) as exc:
        print(f"android_runtime_snapshot: error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
