import unittest

from tools.android_runtime_memory_audit import (
    RuntimeAuditError,
    collect_runtime_audit,
    parse_iomem,
    parse_live_fdt,
    parse_meminfo,
)


def make_fdt():
    import struct

    strings = (
        b"#address-cells\0#size-cells\0device_type\0reg\0bootargs\0"
    )
    names = {
        name: strings.index(name.encode() + b"\0")
        for name in ("#address-cells", "#size-cells", "device_type", "reg", "bootargs")
    }

    def token(value):
        return struct.pack(">I", value)

    def cstring(value):
        raw = value.encode() + b"\0"
        return raw + b"\0" * ((-len(raw)) % 4)

    def prop(name, value):
        raw = token(3) + struct.pack(">II", len(value), names[name]) + value
        return raw + b"\0" * ((-len(raw)) % 4)

    structure = bytearray()
    structure += token(1) + cstring("")
    structure += prop("#address-cells", struct.pack(">I", 2))
    structure += prop("#size-cells", struct.pack(">I", 2))
    structure += token(1) + cstring("memory@40000000")
    structure += prop("device_type", b"memory\0")
    structure += prop("reg", struct.pack(">IIII", 0, 0x40000000, 0, 0x80000000))
    structure += token(2)
    structure += token(1) + cstring("chosen")
    structure += prop("bootargs", b"console=ttyS0,921600n1\0")
    structure += token(2) + token(2) + token(9)

    reserve = b"\0" * 16
    off_struct = 40 + len(reserve)
    off_strings = off_struct + len(structure)
    total = off_strings + len(strings)
    header = struct.pack(
        ">10I", 0xD00DFEED, total, off_struct, off_strings, 40,
        17, 16, 0, len(strings), len(structure)
    )
    return header + reserve + bytes(structure) + strings


class AndroidRuntimeMemoryAuditTests(unittest.TestCase):
    def test_meminfo_parses_memtotal_and_reserved_related_counters(self):
        result = parse_meminfo(
            "MemTotal:        2048000 kB\n"
            "MemFree:          123456 kB\n"
            "Buffers:            2048 kB\n"
            "Cached:            65536 kB\n"
        )
        self.assertEqual(result["MemTotal"], 2048000)
        self.assertEqual(result["MemFree"], 123456)

    def test_iomem_parses_inclusive_ranges(self):
        result = parse_iomem(
            "0000000040000000-000000007fffffff : System RAM\n"
            "  0000000041000000-0000000041ffffff : reserved\n"
        )
        self.assertEqual(len(result), 2)
        self.assertEqual(result[0]["size"], "0x40000000")
        self.assertEqual(result[1]["size"], "0x1000000")

    def test_live_fdt_reports_memory_and_chosen_bootargs(self):
        report = parse_live_fdt(make_fdt())
        self.assertEqual(report["memory_ranges"], [{
            "base": "0x40000000",
            "size": "0x80000000",
            "size_mib": 2048,
        }])
        self.assertEqual(report["chosen_bootargs"], "console=ttyS0,921600n1")
        self.assertEqual(report["node_count"], 3)

    def test_collector_records_unavailable_nodes_without_failing(self):
        values = {
            "/proc/cmdline": b"console=ttyS0,921600n1",
            "/proc/meminfo": b"MemTotal: 1800000 kB\n",
            "/proc/iomem": None,
            "/sys/firmware/fdt": None,
            "/sys/firmware/devicetree/base/memory/reg": None,
            "/sys/firmware/devicetree/base/chosen/bootargs": None,
        }

        def reader(adb, serial, path, timeout):
            data = values[path]
            return (data, None) if data is not None else (None, "permission denied")

        report, blob = collect_runtime_audit(reader=reader)
        self.assertIsNone(blob)
        self.assertEqual(report["meminfo_kib"]["MemTotal"], 1800000)
        self.assertEqual(report["memtotal_mib"], round(1800000 / 1024, 2))
        self.assertIn("iomem", report["read_errors"])

    def test_collector_fails_if_no_useful_data_is_readable(self):
        def reader(adb, serial, path, timeout):
            return None, "permission denied"

        with self.assertRaises(RuntimeAuditError):
            collect_runtime_audit(reader=reader)


if __name__ == "__main__":
    unittest.main()
