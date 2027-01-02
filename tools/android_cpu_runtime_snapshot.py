#!/usr/bin/env python3
"""Capture read-only Android CPU/PSCI runtime evidence over ADB.

No root access or device writes are used. The output excludes device serials
and reports the live kernel-visible CPU sets separately from static FDT data.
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
BASE_PATHS = (
    "/sys/devices/system/cpu/online",
    "/sys/devices/system/cpu/present",
    "/sys/devices/system/cpu/possible",
    "/proc/cpuinfo",
)
FDT_PATH = "/sys/firmware/fdt"
CPUINFO_KEYS = {
    "processor", "model name", "CPU implementer", "CPU architecture",
    "CPU variant", "CPU part", "CPU revision",
}
CPU_LIST_RE = re.compile(r"^(?:\d+(?:-\d+)?)(?:,\d+(?:-\d+)?)*$")


class SnapshotError(ValueError):
    """Raised when a CPU snapshot is malformed."""


def parse_cpu_list(value: str) -> list[int]:
    """Parse Linux cpulist syntax such as '0-3,6,8-9'."""
    value = value.strip()
    if not value:
        return []
    if not CPU_LIST_RE.fullmatch(value):
        raise SnapshotError(f"invalid Linux CPU list: {value!r}")
    cpus: set[int] = set()
    for part in value.split(","):
        if "-" in part:
            first_text, last_text = part.split("-", 1)
            first, last = int(first_text), int(last_text)
            if last < first:
                raise SnapshotError(f"descending CPU range: {part!r}")
            if last - first > 4096:
                raise SnapshotError(f"CPU range is unreasonably large: {part!r}")
            cpus.update(range(first, last + 1))
        else:
            cpus.add(int(part))
    return sorted(cpus)


def parse_cpuinfo(value: str) -> list[dict[str, str]]:
    """Keep only non-identity CPU fields; deliberately drop Serial and BogoMIPS."""
    records: list[dict[str, str]] = []
    current: dict[str, str] = {}
    for line in value.splitlines() + [""]:
        if not line.strip():
            if current:
                records.append(current)
                current = {}
            continue
        key, separator, raw = line.partition(":")
        if separator and key.strip() in CPUINFO_KEYS:
            current[key.strip()] = raw.strip()
    return records


def _source(snapshot: dict[str, Any], path: str) -> dict[str, Any]:
    value = snapshot.get("sources", {}).get(path)
    return value if isinstance(value, dict) else {"available": False, "error": "missing source record"}


def inspect_snapshot(snapshot: dict[str, Any]) -> dict[str, Any]:
    if snapshot.get("schema_version") != SCHEMA_VERSION:
        raise SnapshotError(f"unsupported snapshot schema version: {snapshot.get('schema_version')!r}")

    warnings: list[str] = []
    cpu_sets: dict[str, list[int] | None] = {}
    source_status: dict[str, dict[str, Any]] = {}
    for path in BASE_PATHS:
        item = _source(snapshot, path)
        source_status[path] = {"available": bool(item.get("available")), "error": item.get("error")}
        if item.get("available") and isinstance(item.get("text"), str):
            if path.endswith(("/online", "/present", "/possible")):
                cpu_sets[path.rsplit("/", 1)[-1]] = parse_cpu_list(item["text"])
        elif path.endswith(("/online", "/present", "/possible")):
            cpu_sets[path.rsplit("/", 1)[-1]] = None

    cpuinfo_source = _source(snapshot, "/proc/cpuinfo")
    cpuinfo = parse_cpuinfo(cpuinfo_source.get("text", "")) if cpuinfo_source.get("available") else []
    cpuinfo_ids = []
    for record in cpuinfo:
        value = record.get("processor")
        if value is not None and value.isdigit():
            cpuinfo_ids.append(int(value))

    fdt_source = _source(snapshot, FDT_PATH)
    fdt_summary: dict[str, Any] | None = None
    if fdt_source.get("available"):
        encoded = fdt_source.get("data_base64")
        if not isinstance(encoded, str):
            warnings.append("runtime FDT source has no base64 payload")
        else:
            try:
                fdt = parse_fdt(base64.b64decode(encoded, validate=True))
                cpu_nodes = fdt.get("cpu_nodes", [])
                psci = fdt.get("psci")
                fdt_summary = {
                    "header": fdt.get("fdt"),
                    "cpu_nodes": cpu_nodes,
                    "cpu_node_count": len(cpu_nodes),
                    "psci": psci,
                    "all_cpu_nodes_use_psci": bool(cpu_nodes) and all(
                        node.get("enable_method") == ["psci"] for node in cpu_nodes
                    ),
                }
            except (ValueError, FormatError) as exc:
                warnings.append(f"runtime FDT could not be parsed: {exc}")
    else:
        warnings.append("live FDT unavailable; CPU enable-method and PSCI cannot be checked from runtime data")

    online = cpu_sets.get("online")
    present = cpu_sets.get("present")
    possible = cpu_sets.get("possible")
    if online is None:
        warnings.append("Linux online CPU set unavailable")
    if present is None:
        warnings.append("Linux present CPU set unavailable")
    if possible is None:
        warnings.append("Linux possible CPU set unavailable")
    if online is not None and present is not None and not set(online).issubset(present):
        warnings.append("online CPU IDs are not a subset of present CPU IDs")
    if present is not None and possible is not None and not set(present).issubset(possible):
        warnings.append("present CPU IDs are not a subset of possible CPU IDs")
    if fdt_summary and present is not None and len(present) != fdt_summary["cpu_node_count"]:
        warnings.append("runtime FDT CPU-node count differs from Linux present CPU count; investigate disabled/status nodes and topology")
    if cpuinfo_ids and online is not None and sorted(cpuinfo_ids) != online:
        warnings.append("/proc/cpuinfo processor IDs differ from sysfs online CPU IDs")

    return {
        "schema_version": SCHEMA_VERSION,
        "captured_at_utc": snapshot.get("captured_at_utc"),
        "source_status": source_status,
        "linux_cpu_sets": {
            "online": online,
            "present": present,
            "possible": possible,
            "online_count": len(online) if online is not None else None,
            "present_count": len(present) if present is not None else None,
            "possible_count": len(possible) if possible is not None else None,
        },
        "cpuinfo": {
            "processor_ids": sorted(cpuinfo_ids),
            "records": cpuinfo,
        },
        "runtime_fdt": fdt_summary,
        "warnings": warnings,
        "interpretation_limits": [
            "Linux online CPU state does not identify which firmware stage originally powered each CPU.",
            "A PSCI node and enable-method describe the kernel handoff contract; they do not prove PSCI CPU_ON availability to a new UEFI stage.",
            "The installed kernel source revision must match the target kernel before its PSCI call path is treated as implementation evidence.",
        ],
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


def capture_snapshot(adb: str = "adb", serial: str | None = None, timeout: int = 15) -> dict[str, Any]:
    sources: dict[str, Any] = {}
    for path in BASE_PATHS:
        raw, error = _run_adb(adb, serial, path, timeout)
        if error:
            sources[path] = {"available": False, "error": error}
        else:
            sources[path] = {"available": True, "text": raw.decode("utf-8", errors="replace").strip()}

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
        "capture_method": "ADB exec-out cat; read-only procfs/sysfs access",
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
    capture = commands.add_parser("capture", help="collect a read-only CPU snapshot")
    capture.add_argument("-o", "--output", type=Path, default=Path("dandelion-cpu-runtime-snapshot.json"))
    capture.add_argument("--adb", default="adb")
    capture.add_argument("--serial", help="select one attached device; never stored in output")
    capture.add_argument("--timeout", type=int, default=15)
    analyze = commands.add_parser("analyze", help="analyze a previously captured snapshot")
    analyze.add_argument("snapshot", type=Path)
    analyze.add_argument("-o", "--output", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == "capture":
            if args.timeout < 1:
                raise SnapshotError("timeout must be positive")
            snapshot = capture_snapshot(args.adb, args.serial, args.timeout)
            _write_json(snapshot, args.output)
            return 0 if any(item.get("available") for item in snapshot["sources"].values()) else 2
        snapshot = json.loads(args.snapshot.read_text(encoding="utf-8"))
        if not isinstance(snapshot, dict):
            raise SnapshotError("snapshot root must be a JSON object")
        _write_json(inspect_snapshot(snapshot), args.output)
        return 0
    except (OSError, json.JSONDecodeError, SnapshotError) as exc:
        print(f"android_cpu_runtime_snapshot: error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
