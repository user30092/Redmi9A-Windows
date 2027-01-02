#!/usr/bin/env python3
"""Inspect Android DT table containers and embedded Flattened Device Trees.

This is a read-only host-side research utility. It does not apply DT overlays,
patch memory maps, or produce firmware images.
"""
from __future__ import annotations

import argparse
import json
import struct
import sys
from pathlib import Path
from typing import Any

DT_TABLE_MAGIC = 0xD7B7AB1E
FDT_MAGIC = 0xD00DFEED
FDT_BEGIN_NODE = 1
FDT_END_NODE = 2
FDT_PROP = 3
FDT_NOP = 4
FDT_END = 9

STRING_PROPERTIES = {
    "compatible", "model", "device_type", "status", "bootargs",
    "stdout-path", "target-path", "name", "enable-method", "method",
}
RELEVANT_PROPERTIES = {
    "compatible", "model", "device_type", "status", "reg", "size",
    "alignment", "alloc-ranges", "no-map", "reusable", "bootargs",
    "stdout-path", "target", "target-path", "atag,videolfb-fb_base_h",
    "atag,videolfb-fb_base_l", "atag,videolfb-vramSize",
    "atag,videolfb-lcmname", "tpd-resolution", "interrupts",
    "interrupt-parent", "clock-frequency", "#address-cells",
    "#size-cells", "ranges",
}


class FormatError(ValueError):
    """Raised when an input is not a valid supported DT container."""


def be32(data: bytes, offset: int) -> int:
    if offset < 0 or offset + 4 > len(data):
        raise FormatError(f"32-bit read outside input at 0x{offset:x}")
    return struct.unpack_from(">I", data, offset)[0]


def decode_property(name: str, raw: bytes) -> Any:
    if name in STRING_PROPERTIES:
        return [part.decode("utf-8", errors="replace")
                for part in raw.split(b"\0") if part]
    if not raw:
        return True
    if len(raw) % 4 == 0:
        return [f"0x{be32(raw, i):x}" for i in range(0, len(raw), 4)]
    return "0x" + raw.hex()


def parse_fdt(blob: bytes) -> dict[str, Any]:
    if len(blob) < 40 or be32(blob, 0) != FDT_MAGIC:
        raise FormatError("entry does not contain an FDT header")

    total_size = be32(blob, 4)
    off_struct = be32(blob, 8)
    off_strings = be32(blob, 12)
    off_mem_rsvmap = be32(blob, 16)
    version = be32(blob, 20)
    last_compatible = be32(blob, 24)
    size_strings = be32(blob, 32)
    size_struct = be32(blob, 36)

    if total_size < 40 or total_size > len(blob):
        raise FormatError("FDT totalsize is outside the supplied entry")
    if off_struct + size_struct > total_size:
        raise FormatError("FDT structure block exceeds totalsize")
    if off_strings + size_strings > total_size:
        raise FormatError("FDT strings block exceeds totalsize")
    if off_struct < 40 or off_strings < 40 or off_mem_rsvmap < 40:
        raise FormatError("FDT block offset overlaps the header")
    if off_mem_rsvmap % 8:
        raise FormatError("FDT memory reservation map is not 8-byte aligned")

    # The reservation map is a sequence of big-endian uint64 address/size
    # pairs terminated by (0, 0). Keep it separate from /reserved-memory:
    # both sources can carry reservations and must not be conflated.
    memory_reservations = []
    reserve_cursor = off_mem_rsvmap
    reserve_map_end = None
    while reserve_cursor + 16 <= total_size:
        address, size = struct.unpack_from(">QQ", blob, reserve_cursor)
        reserve_cursor += 16
        if address == 0 and size == 0:
            reserve_map_end = reserve_cursor
            break
        memory_reservations.append({
            "base": f"0x{address:x}",
            "size": f"0x{size:x}",
        })
    if reserve_map_end is None:
        raise FormatError("FDT memory reservation map has no terminator")
    if reserve_map_end > min(off_struct, off_strings):
        raise FormatError("FDT memory reservation map overlaps another block")

    strings = blob[off_strings:off_strings + size_strings]
    struct_block = blob[off_struct:off_struct + size_struct]
    cursor = 0
    stack: list[dict[str, Any]] = []
    nodes: list[dict[str, Any]] = []
    root: dict[str, Any] | None = None

    def read_c_string(data: bytes, start: int) -> tuple[str, int]:
        end = data.find(b"\0", start)
        if end < 0:
            raise FormatError("unterminated FDT node/property name")
        return data[start:end].decode("utf-8", errors="replace"), end + 1

    while cursor + 4 <= len(struct_block):
        token = be32(struct_block, cursor)
        cursor += 4

        if token == FDT_BEGIN_NODE:
            name, cursor = read_c_string(struct_block, cursor)
            cursor = (cursor + 3) & ~3
            parent_path = stack[-1]["path"] if stack else ""
            path = (parent_path.rstrip("/") + "/" + name) if parent_path else "/"
            node = {"name": name, "path": path, "properties": {}, "children": []}
            if stack:
                stack[-1]["children"].append(node)
            else:
                if root is not None:
                    raise FormatError("multiple FDT root nodes")
                root = node
            stack.append(node)
            nodes.append(node)
            continue

        if token == FDT_END_NODE:
            if not stack:
                raise FormatError("unbalanced FDT_END_NODE")
            stack.pop()
            continue

        if token == FDT_PROP:
            if not stack or cursor + 8 > len(struct_block):
                raise FormatError("property token outside a node")
            length = be32(struct_block, cursor)
            name_offset = be32(struct_block, cursor + 4)
            cursor += 8
            if name_offset >= len(strings):
                raise FormatError("property name offset outside strings block")
            prop_name, _ = read_c_string(strings, name_offset)
            end = cursor + length
            if end > len(struct_block):
                raise FormatError("property value exceeds structure block")
            raw = struct_block[cursor:end]
            stack[-1]["properties"][prop_name] = decode_property(prop_name, raw)
            cursor = (end + 3) & ~3
            continue

        if token == FDT_NOP:
            continue
        if token == FDT_END:
            if stack:
                raise FormatError("FDT_END reached with unclosed nodes")
            break
        raise FormatError(f"unknown FDT token 0x{token:x}")

    if root is None:
        raise FormatError("FDT has no root node")

    root_props = root["properties"]
    address_cells = int(root_props.get("#address-cells", ["0x2"])[0], 16)
    size_cells = int(root_props.get("#size-cells", ["0x1"])[0], 16)

    def cells_to_int(values: list[str]) -> int:
        result = 0
        for value in values:
            result = (result << 32) | int(value, 16)
        return result

    memory_ranges = []
    reserved_nodes = []
    platform_nodes = []
    for node in nodes:
        props = node["properties"]
        selected = {key: value for key, value in props.items()
                    if key in RELEVANT_PROPERTIES}
        if node["path"] == "/memory" or props.get("device_type") == ["memory"]:
            reg = props.get("reg", [])
            if isinstance(reg, list) and reg and len(reg) % (address_cells + size_cells) == 0:
                stride = address_cells + size_cells
                for index in range(0, len(reg), stride):
                    address = cells_to_int(reg[index:index + address_cells])
                    size = cells_to_int(reg[index + address_cells:index + stride])
                    memory_ranges.append({
                        "base": f"0x{address:x}",
                        "size": f"0x{size:x}",
                        "size_mib": size // (1024 * 1024),
                    })
        if node["path"].startswith("/reserved-memory/"):
            reserved_nodes.append({"path": node["path"], "properties": selected})
        compatible = props.get("compatible", [])
        path_lower = node["path"].lower()
        compatible_text = " ".join(compatible) if isinstance(compatible, list) else str(compatible)
        if any(term in path_lower or term in compatible_text.lower()
               for term in ("interrupt-controller", "timer", "serial", "uart",
                            "framebuffer", "display", "mmc", "msdc")):
            platform_nodes.append({"path": node["path"], "properties": selected})

    fragments = [
        {"path": node["path"], "properties": {
            key: value for key, value in node["properties"].items()
            if key in {"target", "target-path", "compatible", "status"}
        }}
        for node in nodes if node["name"].startswith("fragment@")
    ]

    return {
        "fdt": {
            "totalsize": total_size,
            "version": version,
            "last_compatible_version": last_compatible,
        },
        "root": {
            "model": root_props.get("model", []),
            "compatible": root_props.get("compatible", []),
            "address_cells": address_cells,
            "size_cells": size_cells,
        },
        "memory_ranges": memory_ranges,
        "memory_reservations": memory_reservations,
        "reserved_memory": reserved_nodes,
        "platform_nodes": platform_nodes,
        "overlay_fragments": fragments,
        "cpu_nodes": [
            {
                "path": node["path"],
                "reg": node["properties"].get("reg", []),
                "compatible": node["properties"].get("compatible", []),
                "enable_method": node["properties"].get("enable-method", []),
                "status": node["properties"].get("status", ["okay"]),
            }
            for node in nodes
            if node["path"].startswith("/cpus/cpu@") and node["path"].count("/") == 2
        ],
        "psci": (
            {
                "compatible": next((node["properties"].get("compatible", []) for node in nodes if node["path"] == "/psci"), []),
                "method": next((node["properties"].get("method", []) for node in nodes if node["path"] == "/psci"), []),
            }
            if any(node["path"] == "/psci" for node in nodes) else None
        ),
        "node_count": len(nodes),
    }


def parse_dt_table(data: bytes) -> dict[str, Any]:
    if len(data) < 32 or be32(data, 0) != DT_TABLE_MAGIC:
        raise FormatError("not an Android DT table (magic 0xd7b7ab1e)")
    total_size = be32(data, 4)
    header_size = be32(data, 8)
    entry_size = be32(data, 12)
    entry_count = be32(data, 16)
    entries_offset = be32(data, 20)
    page_size = be32(data, 24)
    version = be32(data, 28)

    if total_size < header_size or total_size > len(data):
        raise FormatError("DT table totalsize is outside the supplied file")
    if header_size < 32 or entry_size < 32:
        raise FormatError("unsupported DT table header or entry size")
    if entries_offset + entry_count * entry_size > total_size:
        raise FormatError("DT table entry array exceeds totalsize")

    entries = []
    for index in range(entry_count):
        offset = entries_offset + index * entry_size
        dt_size = be32(data, offset)
        dt_offset = be32(data, offset + 4)
        entry = {
            "index": index,
            "size": dt_size,
            "offset": dt_offset,
            "id": be32(data, offset + 8),
            "revision": be32(data, offset + 12),
            "custom": [be32(data, offset + 16 + 4 * n) for n in range(4)],
        }
        if dt_offset + dt_size > total_size:
            raise FormatError(f"DT table entry {index} exceeds totalsize")
        entry["tree"] = parse_fdt(data[dt_offset:dt_offset + dt_size])
        entries.append(entry)

    return {
        "container": {
            "type": "android-dt-table",
            "total_size": total_size,
            "file_size": len(data),
            "header_size": header_size,
            "entry_size": entry_size,
            "entry_count": entry_count,
            "entries_offset": entries_offset,
            "page_size": page_size,
            "version": version,
        },
        "entries": entries,
    }


def inspect(data: bytes) -> dict[str, Any]:
    magic = be32(data, 0) if len(data) >= 4 else 0
    if magic == DT_TABLE_MAGIC:
        return parse_dt_table(data)
    if magic == FDT_MAGIC:
        return {
            "container": {"type": "raw-fdt", "file_size": len(data)},
            "entries": [{"index": 0, "offset": 0, "size": len(data),
                         "tree": parse_fdt(data)}],
        }
    raise FormatError(f"unsupported input magic 0x{magic:08x}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path, help="DTB or Android DT table/DTBO image")
    parser.add_argument("-o", "--output", type=Path, help="write JSON to this path")
    args = parser.parse_args()

    try:
        result = inspect(args.image.read_bytes())
    except (OSError, FormatError) as error:
        print(f"dtinspect: error: {error}", file=sys.stderr)
        return 2

    rendered = json.dumps(result, indent=2, sort_keys=True) + "\n"
    if args.output:
        args.output.write_text(rendered, encoding="utf-8")
    else:
        sys.stdout.write(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
