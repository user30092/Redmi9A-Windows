#!/usr/bin/env python3
"""Read-only platform inventory from the base DTB embedded in Android boot.img.

Reports CPU affinity IDs, PSCI conduit, GIC/timer/UART nodes and the declared
memory range. It deliberately does not infer a live memory map from a static
DTB or from reserved-memory allocation hints.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

from tools.dtbo_resolve import (
    FormatError,
    extract_boot_dtb,
    parse_dt_table,
)


class PlatformAuditError(ValueError):
    """Raised when the supplied boot image has no usable base DTB."""


def cells(raw: bytes) -> list[int]:
    if len(raw) % 4:
        raise PlatformAuditError("FDT cell property size is not a multiple of four")
    return [int.from_bytes(raw[i:i + 4], "big") for i in range(0, len(raw), 4)]


def read_cell_count(node: dict[str, Any], prop: str, default: int) -> int:
    values = node.get("properties", {}).get(prop)
    if not isinstance(values, list) or len(values) != 1:
        return default
    try:
        return int(values[0], 16)
    except (TypeError, ValueError):
        return default


def decode_reg(raw: bytes, address_cells: int, size_cells: int) -> list[dict[str, str]]:
    if address_cells < 1 or size_cells < 1:
        raise PlatformAuditError("invalid address/size cell count")
    values = cells(raw)
    stride = address_cells + size_cells
    if len(values) % stride:
        raise PlatformAuditError("reg property does not contain complete address/size tuples")
    result = []
    for pos in range(0, len(values), stride):
        address = 0
        size = 0
        for value in values[pos:pos + address_cells]:
            address = (address << 32) | value
        for value in values[pos + address_cells:pos + stride]:
            size = (size << 32) | value
        result.append({"base": f"0x{address:x}", "size": f"0x{size:x}"})
    return result


def strings(node: dict[str, Any], prop: str) -> list[str]:
    value = node.get("properties", {}).get(prop, [])
    return value if isinstance(value, list) else []


def inspect_tree(tree: dict[str, Any]) -> dict[str, Any]:
    nodes = tree["nodes"]
    root = tree["root"]
    root_address_cells = read_cell_count(root, "#address-cells", 2)
    root_size_cells = read_cell_count(root, "#size-cells", 1)

    cpus_node = nodes.get("/cpus")
    cpu_address_cells = read_cell_count(cpus_node, "#address-cells", 1) if cpus_node else 1
    cpu_nodes = []
    for path, node in nodes.items():
        if not path.startswith("/cpus/cpu@") or path.count("/") != 2:
            continue
        compatible = strings(node, "compatible")
        if "arm,cortex-a53" not in compatible:
            continue
        raw_reg = node.get("raw_properties", {}).get("reg", b"")
        values = cells(raw_reg)
        if len(values) != cpu_address_cells:
            mpidr = None
        else:
            mpidr = 0
            for value in values:
                mpidr = (mpidr << 32) | value
        cpu_nodes.append({
            "path": path,
            "compatible": compatible,
            "mpidr_affinity_value": f"0x{mpidr:x}" if mpidr is not None else None,
            "aff0_core": (mpidr & 0xFF) if mpidr is not None else None,
            "aff1_cluster": ((mpidr >> 8) & 0xFF) if mpidr is not None else None,
            "enable_method": strings(node, "enable-method"),
        })
    cpu_nodes.sort(key=lambda item: (
        item["aff1_cluster"] if item["aff1_cluster"] is not None else 0xFFFF,
        item["aff0_core"] if item["aff0_core"] is not None else 0xFFFF,
    ))
    clusters = sorted({
        item["aff1_cluster"] for item in cpu_nodes
        if item["aff1_cluster"] is not None
    })

    chosen = nodes.get("/chosen", {})
    bootargs_list = strings(chosen, "bootargs")
    bootargs = " ".join(bootargs_list)
    maxcpus_match = re.search(r"(?:^|\s)maxcpus=(\d+)(?:\s|$)", bootargs)
    maxcpus = int(maxcpus_match.group(1)) if maxcpus_match else None

    psci = nodes.get("/psci", {})
    gic = next((
        node for node in nodes.values()
        if "arm,gic-v3" in strings(node, "compatible")
    ), None)
    timer = next((
        node for node in nodes.values()
        if "arm,armv8-timer" in strings(node, "compatible")
    ), None)
    sysirq = next((
        node for node in nodes.values()
        if "mediatek,mt6577-sysirq" in strings(node, "compatible")
    ), None)

    uart_nodes = []
    for path, node in nodes.items():
        if not path.startswith("/serial@") or path.count("/") != 1:
            continue
        compatible = strings(node, "compatible")
        if not any("uart" in item.lower() for item in compatible):
            continue
        raw_reg = node["raw_properties"].get("reg", b"")
        uart_nodes.append({
            "path": path,
            "compatible": compatible,
            "register_ranges": decode_reg(raw_reg, root_address_cells, root_size_cells) if raw_reg else [],
            "interrupt_cells": [f"0x{x:x}" for x in cells(node["raw_properties"].get("interrupts", b""))],
            "clock_names": strings(node, "clock-names"),
        })

    gic_regs = []
    if gic and gic.get("raw_properties", {}).get("reg"):
        gic_regs = decode_reg(
            gic.get("raw_properties", {})["reg"], root_address_cells, root_size_cells
        )
    sysirq_regs = []
    if sysirq and sysirq.get("raw_properties", {}).get("reg"):
        sysirq_regs = decode_reg(
            sysirq.get("raw_properties", {})["reg"],
            root_address_cells,
            root_size_cells,
        )
    timer_interrupts = []
    if timer and timer.get("raw_properties", {}).get("interrupts"):
        values = cells(timer.get("raw_properties", {})["interrupts"])
        if len(values) % 3 == 0:
            timer_interrupts = [
                [f"0x{x:x}" for x in values[i:i + 3]]
                for i in range(0, len(values), 3)
            ]

    memory_node = nodes.get("/memory")
    memory = []
    if memory_node and memory_node.get("raw_properties", {}).get("reg"):
        memory = decode_reg(
            memory_node.get("raw_properties", {})["reg"],
            root_address_cells,
            root_size_cells,
        )
    reserved_node = nodes.get("/reserved-memory")
    return {
        "root_model": strings(root, "model"),
        "root_compatible": strings(root, "compatible"),
        "chosen": {
            "bootargs": bootargs_list,
            "console": "ttyS0,921600n1" if "console=ttyS0,921600n1" in bootargs else None,
            "maxcpus": maxcpus,
        },
        "cpu_topology": {
            "cpu_node_count": len(cpu_nodes),
            "cluster_ids": clusters,
            "cluster_count": len(clusters),
            "cpu_nodes": cpu_nodes,
            "all_use_psci": bool(cpu_nodes) and all(
                item["enable_method"] == ["psci"] for item in cpu_nodes
            ),
        },
        "psci": {
            "compatible": strings(psci, "compatible"),
            "method": strings(psci, "method"),
        },
        "gic": {
            "path": gic["path"] if gic else None,
            "compatible": strings(gic, "compatible") if gic else [],
            "register_ranges": gic_regs,
            "redistributor_regions": strings(gic, "#redistributor-regions"),
            "interrupt_cells": strings(gic, "#interrupt-cells"),
            "third_register_matches_sysirq": (
                len(gic_regs) >= 3 and bool(sysirq_regs) and gic_regs[2] == sysirq_regs[0]
            ),
        } if gic else None,
        "mediatek_sysirq": {
            "path": sysirq["path"] if sysirq else None,
            "compatible": strings(sysirq, "compatible") if sysirq else [],
            "register_ranges": sysirq_regs,
        } if sysirq else None,
        "armv8_timer": {
            "path": timer["path"] if timer else None,
            "compatible": strings(timer, "compatible") if timer else [],
            "interrupts": timer_interrupts,
        } if timer else None,
        "uarts": sorted(uart_nodes, key=lambda item: item["path"]),
        "static_memory_ranges": memory,
        "reserved_memory_node_present": reserved_node is not None,
        "warnings": [
            "This is the static base DTB embedded in boot.img; the bootloader may patch the final FDT before Linux starts.",
            "A memory reg property is not sufficient to construct a UEFI memory map; secure-world, modem, GPU and firmware reservations must also be reconciled.",
            "PSCI, GIC and timer descriptions are software handoff data, not proof that the corresponding interfaces are usable from a new firmware stage.",
        ],
    }


def inspect_boot(data: bytes) -> dict[str, Any]:
    try:
        container = extract_boot_dtb(data)
        table = parse_dt_table(container)
    except FormatError as exc:
        raise PlatformAuditError(str(exc)) from exc
    entries = table["entries"]
    if len(entries) != 1:
        raise PlatformAuditError(
            f"base DT table contains {len(entries)} entries; refusing to guess the active entry"
        )
    return {
        "source": "base DTB embedded in Android boot.img",
        "dt_table_entry_count": len(entries),
        "dt_table_entry": {
            "index": entries[0]["index"],
            "id": entries[0]["id"],
            "revision": entries[0]["revision"],
        },
        "platform": inspect_tree(entries[0]["fdt"]),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("boot_image", type=Path, help="legacy Android boot.img with embedded base DTB")
    parser.add_argument("-o", "--output", type=Path, help="write JSON report")
    args = parser.parse_args(argv)
    try:
        report = inspect_boot(args.boot_image.read_bytes())
    except (OSError, PlatformAuditError) as exc:
        print(f"dandelion_platform_audit: error: {exc}", file=sys.stderr)
        return 2
    rendered = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if args.output:
        args.output.write_text(rendered, encoding="utf-8")
    else:
        sys.stdout.write(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
