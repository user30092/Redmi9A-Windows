#!/usr/bin/env python3
"""Read-only inspection of Android ramdisk CPIO contents and fstab files.

The utility reads a legacy Android boot image (header v0-v2), decompresses its
ramdisk, parses the newc CPIO archive without extracting files to disk, and
summarizes embedded fstab entries. It never writes to the input image.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

from tools.bootimg_inspect import BootImageError, inspect_boot_image


class RamdiskError(ValueError):
    """Raised when a ramdisk or newc CPIO archive is malformed."""


def extract_ramdisk(boot: bytes) -> tuple[bytes, dict[str, Any]]:
    try:
        report = inspect_boot_image(boot)
    except BootImageError as exc:
        raise RamdiskError(str(exc)) from exc

    component = report["components"]["ramdisk"]
    if component["size"] == 0:
        raise RamdiskError("boot image contains no ramdisk component")
    payload = boot[component["offset"]:component["end"]]
    if payload.startswith(b"\x1f\x8b"):
        try:
            ramdisk = gzip.decompress(payload)
        except (OSError, EOFError) as exc:
            raise RamdiskError(f"ramdisk gzip stream is invalid: {exc}") from exc
        compression = "gzip"
    else:
        ramdisk = payload
        compression = "none"

    return ramdisk, {
        "boot_header_version": report["header_version"],
        "ramdisk_component_offset": component["offset"],
        "ramdisk_component_size": component["size"],
        "ramdisk_compression": compression,
        "uncompressed_ramdisk_size": len(ramdisk),
    }


def parse_newc(data: bytes) -> list[dict[str, Any]]:
    """Parse CPIO newc entries with strict bounds checks; no filesystem writes."""
    entries: list[dict[str, Any]] = []
    cursor = 0
    saw_trailer = False
    seen_names: set[str] = set()

    def parse_hex(field: bytes, field_name: str, offset: int) -> int:
        try:
            return int(field.decode("ascii"), 16)
        except (ValueError, UnicodeDecodeError) as exc:
            raise RamdiskError(
                f"invalid {field_name} hexadecimal field at 0x{offset:x}"
            ) from exc

    while cursor < len(data):
        if saw_trailer:
            if any(data[cursor:]):
                raise RamdiskError("nonzero bytes found after CPIO trailer")
            break
        if cursor + 110 > len(data):
            if not any(data[cursor:]):
                break
            raise RamdiskError("truncated newc CPIO header")

        header = data[cursor:cursor + 110]
        magic = header[:6]
        if magic not in (b"070701", b"070702"):
            raise RamdiskError(f"invalid newc CPIO magic at 0x{cursor:x}")

        mode = parse_hex(header[14:22], "mode", cursor + 14)
        uid = parse_hex(header[22:30], "uid", cursor + 22)
        gid = parse_hex(header[30:38], "gid", cursor + 30)
        filesize = parse_hex(header[54:62], "filesize", cursor + 54)
        namesize = parse_hex(header[94:102], "namesize", cursor + 94)
        check = parse_hex(header[102:110], "check", cursor + 102)

        if namesize < 1:
            raise RamdiskError("CPIO name size must include a NUL terminator")
        name_start = cursor + 110
        name_end = name_start + namesize
        if name_end > len(data):
            raise RamdiskError("CPIO filename exceeds archive bounds")
        raw_name = data[name_start:name_end]
        if raw_name[-1] != 0 or b"\0" in raw_name[:-1]:
            raise RamdiskError("CPIO filename has an invalid NUL terminator")
        name = raw_name[:-1].decode("utf-8", errors="replace")

        content_start = (name_end + 3) & ~3
        content_end = content_start + filesize
        if content_end > len(data):
            raise RamdiskError(f"CPIO data for {name!r} exceeds archive bounds")
        content = data[content_start:content_end]
        if magic == b"070702" and (sum(content) & 0xFFFFFFFF) != check:
            raise RamdiskError(f"CPIO CRC mismatch for {name!r}")
        next_cursor = (content_end + 3) & ~3
        if next_cursor > len(data):
            raise RamdiskError(f"CPIO padding for {name!r} exceeds archive bounds")
        cursor = next_cursor

        if name == "TRAILER!!!":
            if filesize != 0:
                raise RamdiskError("CPIO trailer unexpectedly contains data")
            saw_trailer = True
            continue
        if not name or name.startswith("/") or ".." in Path(name).parts:
            raise RamdiskError(f"unsafe or empty CPIO path {name!r}")
        if name in seen_names:
            raise RamdiskError(f"duplicate CPIO entry {name!r}")
        seen_names.add(name)

        entries.append({
            "name": name,
            "mode": mode,
            "uid": uid,
            "gid": gid,
            "size": filesize,
            "sha256": hashlib.sha256(content).hexdigest(),
            "content": content,
        })

    if not saw_trailer:
        raise RamdiskError("CPIO trailer is missing")
    return entries


def parse_fstab(content: bytes) -> list[dict[str, str]]:
    """Parse the six whitespace-separated fields used by Android fstab."""
    result = []
    for line_number, raw_line in enumerate(
        content.decode("utf-8", errors="replace").splitlines(), start=1
    ):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        columns = line.split()
        if len(columns) < 4:
            continue
        result.append({
            "source": columns[0],
            "mount_point": columns[1],
            "fs_type": columns[2],
            "mount_flags": columns[3],
            "fs_mgr_flags": columns[4] if len(columns) > 4 else "",
            "line": str(line_number),
        })
    return result


def inspect_ramdisk(boot: bytes) -> dict[str, Any]:
    ramdisk, source = extract_ramdisk(boot)
    entries = parse_newc(ramdisk)
    rendered = []
    fstabs = []
    for entry in entries:
        item = {key: value for key, value in entry.items() if key != "content"}
        rendered.append(item)
        if entry["name"].startswith("fstab."):
            parsed = parse_fstab(entry["content"])
            fstabs.append({
                "name": entry["name"],
                "size": entry["size"],
                "sha256": entry["sha256"],
                "entry_count": len(parsed),
                "entries": parsed,
            })

    fstab_hashes = {item["sha256"] for item in fstabs}
    fstab_comparison = {
        "count": len(fstabs),
        "all_byte_identical": len(fstab_hashes) <= 1,
        "sha256_values": sorted(fstab_hashes),
    }

    return {
        "format": "Android legacy boot ramdisk / CPIO newc",
        "source": source,
        "ramdisk_sha256": hashlib.sha256(ramdisk).hexdigest(),
        "archive_entry_count": len(entries),
        "entries": rendered,
        "fstabs": fstabs,
        "fstab_comparison": fstab_comparison,
        "notes": [
            "The archive is parsed in memory; no files are extracted to disk.",
            "Fstab entries document Android mount behavior, not a Windows partition plan.",
            "A declared by-name partition in an fstab is not proof that fastboot exposes it or that it exists on every device variant.",
        ],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("boot_image", type=Path, help="legacy Android boot.img")
    parser.add_argument("-o", "--output", type=Path, help="write JSON report")
    args = parser.parse_args(argv)
    try:
        report = inspect_ramdisk(args.boot_image.read_bytes())
    except (OSError, RamdiskError) as exc:
        print(f"ramdisk_inspect: error: {exc}", file=sys.stderr)
        return 2
    rendered = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if args.output:
        args.output.write_text(rendered, encoding="utf-8")
    else:
        sys.stdout.write(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
