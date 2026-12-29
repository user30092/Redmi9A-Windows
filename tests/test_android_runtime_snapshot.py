import struct
import unittest

from tools.android_runtime_snapshot import (
    FDT_PATH,
    inspect_snapshot,
    interval_union_size,
    parse_iomem,
    parse_meminfo,
    sanitize_cmdline,
)


def make_memory_fdt(base=0x40000000, size=0x80000000):
    names_blob = b"#address-cells\0#size-cells\0device_type\0reg\0"
    names = {
        " #address-cells": names_blob.index(b"#address-cells"),
        " #size-cells": names_blob.index(b"#size-cells"),
        " device_type": names_blob.index(b"device_type"),
        " reg": names_blob.index(b"reg"),
    }

    def token(value):
        return struct.pack(">I", value)

    def cstring(value):
        raw = value.encode() + b"\0"
        return raw + b"\0" * ((-len(raw)) % 4)

    def prop(name, raw):
        offset = names[name]
        return token(3) + struct.pack(">II", len(raw), offset) + raw + b"\0" * ((-len(raw)) % 4)

    structure = bytearray()
    structure += token(1) + cstring("")
    structure += prop(" #address-cells", struct.pack(">I", 2))
    structure += prop(" #size-cells", struct.pack(">I", 2))
    structure += token(1) + cstring("memory")
    structure += prop(" device_type", b"memory\0")
    structure += prop(" reg", struct.pack(">IIII", base >> 32, base & 0xFFFFFFFF,
                                          size >> 32, size & 0xFFFFFFFF))
    structure += token(2) + token(2) + token(9)

    reserve_map = b"\0" * 16
    off_struct = 40 + len(reserve_map)
    off_strings = off_struct + len(structure)
    total = off_strings + len(names_blob)
    header = struct.pack(">10I", 0xD00DFEED, total, off_struct, off_strings,
                         40, 17, 16, 0, len(names_blob), len(structure))
    return header + reserve_map + bytes(structure) + names_blob


def snapshot_with_sources(meminfo, iomem, fdt=None):
    import base64

    sources = {
        "/proc/meminfo": {"available": True, "text": meminfo},
        "/proc/iomem": {"available": True, "text": iomem},
        "/proc/cmdline": {
            "available": True,
            "text": "console=ttyS0 androidboot.serialno=<redacted> quiet",
        },
        FDT_PATH: {"available": bool(fdt)},
    }
    if fdt:
        sources[FDT_PATH].update({
            "encoding": "base64",
            "data_base64": base64.b64encode(fdt).decode("ascii"),
        })
    return {"schema_version": 1, "captured_at_utc": "2026-12-29T00:00:00+00:00",
            "sources": sources}


class AndroidRuntimeSnapshotTests(unittest.TestCase):
    def test_meminfo_keeps_units_and_converts_kib_to_bytes(self):
        parsed = parse_meminfo("MemTotal:       1800000 kB\nHugePages_Total: 0\n")
        self.assertEqual(parsed["MemTotal"]["bytes"], 1800000 * 1024)
        self.assertEqual(parsed["HugePages_Total"]["unit"], "count")

    def test_iomem_uses_inclusive_end_and_records_indent(self):
        parsed = parse_iomem(
            "40000000-bfffffff : System RAM\n"
            "  41000000-41ffffff : Kernel code\n"
        )
        self.assertEqual(parsed[0]["size_bytes"], 0x80000000)
        self.assertEqual(parsed[1]["indent"], 2)

    def test_interval_union_does_not_double_count_overlapping_regions(self):
        regions = [
            {"start": "0x1000", "size_bytes": 0x1000},
            {"start": "0x1800", "size_bytes": 0x1000},
            {"start": "0x3000", "size_bytes": 0x1000},
        ]
        self.assertEqual(interval_union_size(regions), 0x2800)

    def test_cmdline_identity_arguments_are_redacted(self):
        result = sanitize_cmdline(
            "console=ttyS0 androidboot.serialno=secret123 foo=bar wifi_mac=aa:bb"
        )
        self.assertEqual(
            result,
            "console=ttyS0 androidboot.serialno=<redacted> foo=bar wifi_mac=<redacted>",
        )

    def test_runtime_fdt_is_compared_to_iomem_not_memtotal(self):
        snapshot = snapshot_with_sources(
            "MemTotal: 1800000 kB\nMemAvailable: 300000 kB\n",
            "40000000-bfffffff : System RAM\n"
            "  41000000-41ffffff : Kernel code\n",
            make_memory_fdt(),
        )
        report = inspect_snapshot(snapshot)
        self.assertEqual(report["runtime_fdt"]["memory_total_bytes"], 0x80000000)
        self.assertEqual(report["runtime_fdt"]["memory_reservation_map"], [])
        self.assertEqual(report["iomem"]["system_ram_total_bytes"], 0x80000000)
        self.assertEqual(report["comparison"]["fdt_minus_iomem_bytes"], 0)
        self.assertTrue(report["comparison"]["within_one_mib"])
        self.assertEqual(report["kernel_memory"]["memtotal_bytes"], 1800000 * 1024)
        self.assertTrue(report["comparison"]["memtotal_is_not_physical_ram"])

    def test_missing_live_fdt_is_reported_as_unknown_not_zero(self):
        snapshot = snapshot_with_sources(
            "MemTotal: 1700000 kB\n",
            "40000000-7fffffff : System RAM\n",
            None,
        )
        report = inspect_snapshot(snapshot)
        self.assertFalse(report["runtime_fdt"]["available"])
        self.assertIsNone(report["runtime_fdt"]["memory_total_bytes"])
        self.assertIsNone(report["comparison"]["within_one_mib"])
        self.assertTrue(any("live FDT was not available" in item for item in report["warnings"]))

    def test_mismatching_live_fdt_and_iomem_produces_warning(self):
        snapshot = snapshot_with_sources(
            "MemTotal: 1700000 kB\n",
            "40000000-7fffffff : System RAM\n",
            make_memory_fdt(size=0x80000000),
        )
        report = inspect_snapshot(snapshot)
        self.assertFalse(report["comparison"]["within_one_mib"])
        self.assertTrue(any("differ by more than 1 MiB" in item for item in report["warnings"]))


if __name__ == "__main__":
    unittest.main()
