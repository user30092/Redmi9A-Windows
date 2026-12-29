import unittest

from tools.android_runtime_memory_audit import (
    RuntimeAuditError,
    collect_runtime_audit,
    parse_iomem,
    parse_meminfo,
)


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
