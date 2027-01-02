import base64
import struct
import unittest

from tools.android_cpu_runtime_snapshot import (
    SnapshotError,
    inspect_snapshot,
    parse_cpu_list,
    parse_cpuinfo,
)
from tools.dtinspect import FDT_MAGIC


def make_cpu_fdt(cpu_ids=(0, 1, 2, 3, 0x100, 0x101, 0x102, 0x103)):
    property_names = [
        "#address-cells", "#size-cells", "compatible", "reg",
        "enable-method", "method",
    ]
    strings = b"".join(name.encode() + b"\0" for name in property_names)
    offsets = {}
    cursor = 0
    for name in property_names:
        offsets[name] = cursor
        cursor += len(name) + 1

    def token(value):
        return struct.pack(">I", value)

    def cstring(value):
        raw = value.encode() + b"\0"
        return raw + b"\0" * ((-len(raw)) % 4)

    def prop(name, raw):
        return token(3) + struct.pack(">II", len(raw), offsets[name]) + raw + b"\0" * ((-len(raw)) % 4)

    structure = bytearray()
    structure += token(1) + cstring("")
    structure += prop("#address-cells", struct.pack(">I", 2))
    structure += prop("#size-cells", struct.pack(">I", 2))
    structure += token(1) + cstring("cpus")
    structure += prop("#address-cells", struct.pack(">I", 1))
    for mpidr in cpu_ids:
        structure += token(1) + cstring(f"cpu@{mpidr:x}")
        structure += prop("compatible", b"arm,cortex-a53\0")
        structure += prop("reg", struct.pack(">I", mpidr))
        structure += prop("enable-method", b"psci\0")
        structure += token(2)
    structure += token(2)
    structure += token(1) + cstring("psci")
    structure += prop("compatible", b"arm,psci-1.0\0")
    structure += prop("method", b"smc\0")
    structure += token(2) + token(2) + token(9)

    reserve_map = b"\0" * 16
    off_mem = 40
    off_struct = off_mem + len(reserve_map)
    off_strings = off_struct + len(structure)
    total = off_strings + len(strings)
    header = struct.pack(">10I", FDT_MAGIC, total, off_struct, off_strings,
                         off_mem, 17, 16, 0, len(strings), len(structure))
    return header + reserve_map + bytes(structure) + strings


class AndroidCpuRuntimeSnapshotTests(unittest.TestCase):
    def test_parse_linux_cpu_list_ranges_and_sparse_ids(self):
        self.assertEqual(parse_cpu_list("0-3,6,8-9"), [0, 1, 2, 3, 6, 8, 9])

    def test_parse_linux_cpu_list_rejects_bad_ranges(self):
        for value in ("3-1", "0,,2", "cpu0", "1-99999"):
            with self.subTest(value=value), self.assertRaises(SnapshotError):
                parse_cpu_list(value)

    def test_cpuinfo_drops_identity_serial_field(self):
        records = parse_cpuinfo(
            "processor : 0\nCPU implementer : 0x41\nSerial : abcdef\n\n"
            "processor : 1\nCPU part : 0xd03\n"
        )
        self.assertEqual(len(records), 2)
        self.assertNotIn("Serial", records[0])
        self.assertEqual(records[1]["processor"], "1")

    def test_inspect_snapshot_reports_runtime_psci_and_cpu_topology(self):
        fdt = make_cpu_fdt()
        snapshot = {
            "schema_version": 1,
            "captured_at_utc": "2027-01-02T00:00:00+00:00",
            "sources": {
                "/sys/devices/system/cpu/online": {"available": True, "text": "0-7"},
                "/sys/devices/system/cpu/present": {"available": True, "text": "0-7"},
                "/sys/devices/system/cpu/possible": {"available": True, "text": "0-7"},
                "/proc/cpuinfo": {
                    "available": True,
                    "text": "\n\n".join(f"processor : {i}\nCPU implementer : 0x41" for i in range(8)),
                },
                "/sys/firmware/fdt": {
                    "available": True,
                    "data_base64": base64.b64encode(fdt).decode("ascii"),
                },
            },
        }
        report = inspect_snapshot(snapshot)
        self.assertEqual(report["linux_cpu_sets"]["online_count"], 8)
        self.assertEqual(report["linux_cpu_sets"]["present_count"], 8)
        self.assertEqual(report["runtime_fdt"]["cpu_node_count"], 8)
        self.assertEqual(
            [int(node["reg"][0], 16) for node in report["runtime_fdt"]["cpu_nodes"]],
            [0, 1, 2, 3, 0x100, 0x101, 0x102, 0x103],
        )
        self.assertTrue(report["runtime_fdt"]["all_cpu_nodes_use_psci"])
        self.assertEqual(report["runtime_fdt"]["psci"]["method"], ["smc"])
        self.assertEqual(report["cpuinfo"]["processor_ids"], list(range(8)))
        self.assertEqual(report["warnings"], [])

    def test_missing_live_fdt_is_reported_not_guessed(self):
        snapshot = {
            "schema_version": 1,
            "sources": {
                "/sys/devices/system/cpu/online": {"available": True, "text": "0"},
                "/sys/devices/system/cpu/present": {"available": True, "text": "0"},
                "/sys/devices/system/cpu/possible": {"available": True, "text": "0"},
                "/proc/cpuinfo": {"available": True, "text": "processor : 0"},
                "/sys/firmware/fdt": {"available": False, "error": "permission denied"},
            },
        }
        report = inspect_snapshot(snapshot)
        self.assertIsNone(report["runtime_fdt"])
        self.assertTrue(any("live FDT unavailable" in item for item in report["warnings"]))


if __name__ == "__main__":
    unittest.main()
