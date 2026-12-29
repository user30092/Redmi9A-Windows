#!/usr/bin/env python3
"""Resolve Android DTBO fragment fixups against the base DTB in boot.img.

Read-only utility. It maps fragment targets through __fixups__ and the base
FDT's __symbols__. It does not merge an overlay, patch firmware, or claim that
an overlay was selected by a device bootloader.
"""
from __future__ import annotations

import argparse
import json
import struct
import sys
from pathlib import Path
from typing import Any

BOOT_MAGIC = b"ANDROID!"
DT_TABLE_MAGIC = 0xD7B7AB1E
FDT_MAGIC = 0xD00DFEED
FDT_BEGIN_NODE, FDT_END_NODE, FDT_PROP, FDT_NOP, FDT_END = 1, 2, 3, 4, 9


class FormatError(ValueError):
    """Raised when an input is malformed or unsupported."""


def u32le(data: bytes, offset: int) -> int:
    if offset < 0 or offset + 4 > len(data):
        raise FormatError(f"little-endian field outside input at 0x{offset:x}")
    return struct.unpack_from("<I", data, offset)[0]


def u64le(data: bytes, offset: int) -> int:
    if offset < 0 or offset + 8 > len(data):
        raise FormatError(f"64-bit field outside input at 0x{offset:x}")
    return struct.unpack_from("<Q", data, offset)[0]


def u32be(data: bytes, offset: int) -> int:
    if offset < 0 or offset + 4 > len(data):
        raise FormatError(f"big-endian field outside input at 0x{offset:x}")
    return struct.unpack_from(">I", data, offset)[0]


def align(value: int, alignment: int) -> int:
    if alignment <= 0 or alignment & (alignment - 1):
        raise FormatError("page size is not a power of two")
    return (value + alignment - 1) & ~(alignment - 1)


def extract_boot_dtb(boot: bytes) -> bytes:
    """Extract the DTB component from a legacy Android boot header v2."""
    if len(boot) < 1660 or boot[:8] != BOOT_MAGIC:
        raise FormatError("input is not a supported legacy Android boot image")
    version = u32le(boot, 40)
    if version != 2:
        raise FormatError(f"expected Android boot header v2, got v{version}")
    page = u32le(boot, 36)
    if page < 512 or page > 65536 or page & (page - 1):
        raise FormatError("invalid Android boot page size")

    kernel_size = u32le(boot, 8)
    ramdisk_size = u32le(boot, 16)
    second_size = u32le(boot, 24)
    kernel_off = page
    ramdisk_off = kernel_off + align(kernel_size, page)
    second_off = ramdisk_off + align(ramdisk_size, page)
    recovery_size = u32le(boot, 1632)
    recovery_off_stored = u64le(boot, 1636)
    if recovery_size:
        recovery_off = recovery_off_stored
        if recovery_off == 0 or recovery_off % page:
            raise FormatError("invalid recovery_dtbo offset")
        dtb_off = recovery_off + align(recovery_size, page)
    else:
        dtb_off = second_off + align(second_size, page)

    dtb_size = u32le(boot, 1648)
    if not dtb_size:
        raise FormatError("boot image contains no embedded DTB")
    if dtb_off + dtb_size > len(boot):
        raise FormatError("embedded DTB exceeds boot image bounds")
    return boot[dtb_off:dtb_off + dtb_size]


def parse_fdt(blob: bytes) -> dict[str, Any]:
    """Parse FDT nodes while retaining raw property bytes for fixup checks."""
    if len(blob) < 40 or u32be(blob, 0) != FDT_MAGIC:
        raise FormatError("DT table entry does not contain an FDT header")
    total = u32be(blob, 4)
    off_struct = u32be(blob, 8)
    off_strings = u32be(blob, 12)
    version = u32be(blob, 20)
    last_compatible = u32be(blob, 24)
    size_strings = u32be(blob, 32)
    size_struct = u32be(blob, 36)
    if total < 40 or total > len(blob):
        raise FormatError("FDT totalsize outside entry bounds")
    if off_struct < 40 or off_strings < 40:
        raise FormatError("FDT block overlaps header")
    if off_struct + size_struct > total or off_strings + size_strings > total:
        raise FormatError("FDT block exceeds totalsize")

    strings = blob[off_strings:off_strings + size_strings]
    structure = blob[off_struct:off_struct + size_struct]
    cursor = 0
    stack: list[dict[str, Any]] = []
    nodes: dict[str, dict[str, Any]] = {}
    root = None

    def cstring(data: bytes, start: int) -> tuple[str, int]:
        end = data.find(b"\0", start)
        if end < 0:
            raise FormatError("unterminated FDT string")
        return data[start:end].decode("utf-8", "replace"), end + 1

    ended = False
    while cursor + 4 <= len(structure):
        token = u32be(structure, cursor)
        cursor += 4
        if token == FDT_BEGIN_NODE:
            name, cursor = cstring(structure, cursor)
            cursor = (cursor + 3) & ~3
            path = (stack[-1]["path"].rstrip("/") + "/" + name) if stack else "/"
            node = {
                "name": name, "path": path, "properties": {},
                "raw_properties": {}, "children": [],
            }
            if stack:
                stack[-1]["children"].append(node)
            else:
                if root is not None:
                    raise FormatError("multiple FDT roots")
                root = node
            stack.append(node)
            nodes[path] = node
        elif token == FDT_END_NODE:
            if not stack:
                raise FormatError("unbalanced FDT end-node token")
            stack.pop()
        elif token == FDT_PROP:
            if not stack or cursor + 8 > len(structure):
                raise FormatError("FDT property outside node")
            length = u32be(structure, cursor)
            name_offset = u32be(structure, cursor + 4)
            cursor += 8
            if name_offset >= len(strings):
                raise FormatError("FDT property name offset outside strings block")
            prop_name, _ = cstring(strings, name_offset)
            end = cursor + length
            if end > len(structure):
                raise FormatError("FDT property exceeds structure block")
            raw = structure[cursor:end]
            cursor = (end + 3) & ~3
            stack[-1]["raw_properties"][prop_name] = raw
            if stack[-1]["path"] in ("/__symbols__", "/__fixups__"):
                value: Any = [
                    part.decode("utf-8", "replace")
                    for part in raw.split(b"\0") if part
                ]
            elif prop_name in {
                "compatible", "model", "device_type", "status",
                "bootargs", "target-path",
            }:
                value = [
                    part.decode("utf-8", "replace")
                    for part in raw.split(b"\0") if part
                ]
            elif len(raw) % 4 == 0:
                value = [f"0x{u32be(raw, i):x}" for i in range(0, len(raw), 4)]
            else:
                value = "0x" + raw.hex()
            stack[-1]["properties"][prop_name] = value
        elif token == FDT_NOP:
            continue
        elif token == FDT_END:
            if stack:
                raise FormatError("FDT ended with open nodes")
            ended = True
            break
        else:
            raise FormatError(f"unknown FDT token 0x{token:x}")

    if root is None or not ended:
        raise FormatError("FDT is incomplete")
    return {
        "total_size": total, "version": version,
        "last_compatible_version": last_compatible,
        "root": root, "nodes": nodes,
    }


def parse_dt_table(data: bytes) -> dict[str, Any]:
    if len(data) < 32 or u32be(data, 0) != DT_TABLE_MAGIC:
        raise FormatError("input is not an Android DT table")
    total = u32be(data, 4)
    header_size = u32be(data, 8)
    entry_size = u32be(data, 12)
    count = u32be(data, 16)
    entries_offset = u32be(data, 20)
    page_size = u32be(data, 24)
    version = u32be(data, 28)
    if total < header_size or total > len(data):
        raise FormatError("DT table totalsize outside file bounds")
    if header_size < 32 or entry_size < 32:
        raise FormatError("unsupported DT table header or entry size")
    if entries_offset + count * entry_size > total:
        raise FormatError("DT table entries exceed totalsize")

    entries = []
    for index in range(count):
        offset = entries_offset + index * entry_size
        size = u32be(data, offset)
        payload_offset = u32be(data, offset + 4)
        if payload_offset + size > total:
            raise FormatError(f"DT table entry {index} exceeds totalsize")
        entries.append({
            "index": index, "size": size, "offset": payload_offset,
            "id": u32be(data, offset + 8),
            "revision": u32be(data, offset + 12),
            "custom": [u32be(data, offset + 16 + 4 * i) for i in range(4)],
            "fdt": parse_fdt(data[payload_offset:payload_offset + size]),
        })
    return {
        "total_size": total, "header_size": header_size,
        "entry_size": entry_size, "entry_count": count,
        "entries_offset": entries_offset, "page_size": page_size,
        "version": version, "entries": entries,
    }


def memory_ranges(tree: dict[str, Any]) -> list[dict[str, int | str]]:
    root_props = tree["root"]["properties"]
    address_cells = int(root_props.get("#address-cells", ["0x2"])[0], 16)
    size_cells = int(root_props.get("#size-cells", ["0x1"])[0], 16)
    result = []
    for node in tree["nodes"].values():
        props = node["properties"]
        if node["path"] != "/memory" and props.get("device_type") != ["memory"]:
            continue
        raw = node["raw_properties"].get("reg", b"")
        cells = [u32be(raw, i) for i in range(0, len(raw), 4)]
        stride = address_cells + size_cells
        if not cells or len(cells) % stride:
            continue
        for i in range(0, len(cells), stride):
            address = 0
            size = 0
            for value in cells[i:i + address_cells]:
                address = (address << 32) | value
            for value in cells[i + address_cells:i + stride]:
                size = (size << 32) | value
            result.append({
                "base": f"0x{address:x}", "size": f"0x{size:x}",
                "size_mib": size // (1024 * 1024),
            })
    return result


def resolve_overlay(base: dict[str, Any], overlay: dict[str, Any]) -> dict[str, Any]:
    """Resolve external fixup sites; do not mutate either FDT."""
    base_nodes = base["nodes"]
    overlay_nodes = overlay["nodes"]
    symbol_node = base_nodes.get("/__symbols__")
    fixup_node = overlay_nodes.get("/__fixups__")
    symbols = symbol_node["properties"] if symbol_node else {}
    fixups = fixup_node["properties"] if fixup_node else {}
    fixup_sites = 0
    missing_symbols = []
    target_site_labels: dict[str, list[str]] = {}
    malformed_sites = []

    for label, sites in fixups.items():
        symbol_values = symbols.get(label)
        if not (isinstance(symbol_values, list) and len(symbol_values) == 1):
            missing_symbols.append(label)
        if not isinstance(sites, list):
            malformed_sites.append(f"{label}: malformed fixup list")
            continue
        for site in sites:
            fixup_sites += 1
            try:
                node_path, prop_name, byte_offset = site.rsplit(":", 2)
                offset = int(byte_offset, 10)
            except (ValueError, AttributeError):
                malformed_sites.append(str(site))
                continue
            target_node = overlay_nodes.get(node_path)
            if offset < 0 or offset % 4 or target_node is None:
                malformed_sites.append(str(site))
                continue
            raw_property = target_node["raw_properties"].get(prop_name)
            if raw_property is None or offset + 4 > len(raw_property):
                malformed_sites.append(str(site))
                continue
            if prop_name == "target":
                if u32be(raw_property, offset) != 0xFFFFFFFF:
                    malformed_sites.append(str(site))
                    continue
                target_site_labels.setdefault(node_path, []).append(label)

    resolved = []
    unresolved = []
    for node in overlay_nodes.values():
        if not node["name"].startswith("fragment@") or node["path"].count("/") != 1:
            continue
        props = node["properties"]
        labels = target_site_labels.get(node["path"], [])
        target_path = None
        if len(labels) == 1:
            symbol_values = symbols.get(labels[0])
            if isinstance(symbol_values, list) and len(symbol_values) == 1:
                target_path = symbol_values[0]
                if target_path not in base_nodes:
                    target_path = None
        elif isinstance(props.get("target-path"), list) and len(props["target-path"]) == 1:
            target_path = props["target-path"][0]
            if target_path not in base_nodes:
                target_path = None

        overlay_node = next(
            (child for child in node["children"] if child["name"] == "__overlay__"),
            None,
        )
        child_names = [
            child["name"] for child in overlay_node["children"]
        ] if overlay_node else []
        record = {
            "fragment": node["name"], "target_path": target_path,
            "target_fixup_labels": labels, "overlay_children": child_names,
        }
        (resolved if target_path is not None else unresolved).append(record)

    local_sites = sum(
        len(raw) // 4
        for path, node in overlay_nodes.items()
        if path.startswith("/__local_fixups__/")
        for raw in node["raw_properties"].values()
    )
    memory_targets = [
        item for item in resolved
        if item["target_path"] == "/memory"
        or item["target_path"].startswith("/memory/")
        or item["target_path"] == "/reserved-memory"
        or item["target_path"].startswith("/reserved-memory/")
    ]
    memory_added = [
        f"{item['fragment']}:{child}"
        for item in resolved for child in item["overlay_children"]
        if child == "memory" or child.startswith("memory@")
    ]
    return {
        "base_symbol_count": len(symbols),
        "external_fixup_label_count": len(fixups),
        "external_fixup_site_count": fixup_sites,
        "local_fixup_site_count": local_sites,
        "fragment_count": len(resolved) + len(unresolved),
        "resolved_fragment_count": len(resolved),
        "unresolved_fragment_count": len(unresolved),
        "all_external_fixup_labels_found": not missing_symbols,
        "missing_base_symbols": sorted(missing_symbols),
        "malformed_fixup_sites": malformed_sites,
        "resolved_fragments": resolved,
        "unresolved_fragments": unresolved,
        "memory_or_reserved_memory_targets": memory_targets,
        "memory_nodes_added_by_fragment": memory_added,
        "note": (
            "Fixups are resolved to base-tree symbol paths only. This utility "
            "does not merge the overlay or prove bootloader selection."
        ),
    }


def inspect_pair(boot_data: bytes, dtbo_data: bytes) -> dict[str, Any]:
    base_table = parse_dt_table(extract_boot_dtb(boot_data))
    overlay_table = parse_dt_table(dtbo_data)
    if len(base_table["entries"]) != 1:
        raise FormatError(
            "base DT table has multiple entries; this tool will not guess "
            "which base tree the bootloader selected"
        )
    base = base_table["entries"][0]["fdt"]
    overlays = []
    for entry in overlay_table["entries"]:
        overlays.append({
            "index": entry["index"], "id": entry["id"],
            "revision": entry["revision"], "custom": entry["custom"],
            "analysis": resolve_overlay(base, entry["fdt"]),
        })
    return {
        "base_table_entry_count": len(base_table["entries"]),
        "base": {
            "root_model": base["root"]["properties"].get("model", []),
            "root_compatible": base["root"]["properties"].get("compatible", []),
            "memory_ranges": memory_ranges(base),
            "chosen_bootargs": base["nodes"].get(
                "/chosen", {}
            ).get("properties", {}).get("bootargs", []),
        },
        "dtbo_table": {
            key: overlay_table[key] for key in (
                "total_size", "header_size", "entry_size", "entry_count",
                "entries_offset", "page_size", "version",
            )
        },
        "overlays": overlays,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("boot_image", type=Path, help="Android boot.img containing base DTB")
    parser.add_argument("dtbo_image", type=Path, help="Android dtbo.img")
    parser.add_argument("-o", "--output", type=Path, help="write JSON output")
    args = parser.parse_args(argv)
    try:
        report = inspect_pair(args.boot_image.read_bytes(), args.dtbo_image.read_bytes())
    except (OSError, FormatError) as exc:
        print(f"dtbo_resolve: error: {exc}", file=sys.stderr)
        return 2
    rendered = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if args.output:
        args.output.write_text(rendered, encoding="utf-8")
    else:
        sys.stdout.write(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
