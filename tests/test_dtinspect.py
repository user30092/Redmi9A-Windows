import struct
import unittest

from tools.dtinspect import DT_TABLE_MAGIC, FDT_MAGIC, FormatError, inspect


def make_fdt(reservations=(), terminate_reservations=True):
    strings = b"#address-cells\0#size-cells\0device_type\0reg\0"
    names = {
        "#address-cells": strings.index(b"#address-cells"),
        "#size-cells": strings.index(b"#size-cells"),
        "device_type": strings.index(b"device_type"),
        "reg": strings.index(b"reg"),
    }

    def token(value):
        return struct.pack(">I", value)

    def cstring(value):
        raw = value.encode() + b"\0"
        return raw + b"\0" * ((-len(raw)) % 4)

    def prop(name, raw):
        return token(3) + struct.pack(">II", len(raw), names[name]) + raw + b"\0" * ((-len(raw)) % 4)

    structure = bytearray()
    structure += token(1) + cstring("")
    structure += prop("#address-cells", struct.pack(">I", 2))
    structure += prop("#size-cells", struct.pack(">I", 2))
    structure += token(1) + cstring("memory")
    structure += prop("device_type", b"memory\0")
    structure += prop("reg", struct.pack(">IIII", 0, 0x40000000, 0, 0x80000000))
    structure += token(2) + token(2) + token(9)

    reserve_map = b"".join(
        struct.pack(">QQ", address, size) for address, size in reservations
    )
    if terminate_reservations:
        reserve_map += b"\0" * 16
    off_mem = 40
    off_struct = off_mem + len(reserve_map)
    off_strings = off_struct + len(structure)
    total = off_strings + len(strings)
    header = struct.pack(">10I", FDT_MAGIC, total, off_struct, off_strings,
                         off_mem, 17, 16, 0, len(strings), len(structure))
    return header + reserve_map + bytes(structure) + strings


def make_table(tree):
    header_size = 32
    entry_size = 32
    entries_offset = 32
    tree_offset = 64
    total_size = tree_offset + len(tree)
    header = struct.pack(">8I", DT_TABLE_MAGIC, total_size, header_size,
                         entry_size, 1, entries_offset, 2048, 0)
    entry = struct.pack(">8I", len(tree), tree_offset, 0, 0, 0, 0, 0, 0)
    return header + entry + tree


class DtInspectTests(unittest.TestCase):
    def test_android_dt_table_and_64_bit_memory(self):
        result = inspect(make_table(make_fdt()))
        self.assertEqual(result["container"]["type"], "android-dt-table")
        self.assertEqual(result["container"]["entry_count"], 1)
        tree = result["entries"][0]["tree"]
        self.assertEqual(tree["memory_ranges"], [{
            "base": "0x40000000",
            "size": "0x80000000",
            "size_mib": 2048,
        }])

    def test_parses_fdt_memory_reservation_map(self):
        blob = make_fdt(((0x40000000, 0x100000), (0x7F000000, 0x100000)))
        result = inspect(blob)
        tree = result["entries"][0]["tree"]
        self.assertEqual(tree["memory_reservations"], [
            {"base": "0x40000000", "size": "0x100000"},
            {"base": "0x7f000000", "size": "0x100000"},
        ])

    def test_missing_memory_reservation_terminator_is_rejected(self):
        with self.assertRaisesRegex(FormatError, "no terminator"):
            inspect(make_fdt(((0x40000000, 0x100000),), terminate_reservations=False))

    def test_raw_fdt_is_supported(self):
        result = inspect(make_fdt())
        self.assertEqual(result["container"]["type"], "raw-fdt")
        self.assertEqual(result["entries"][0]["tree"]["root"]["address_cells"], 2)

    def test_invalid_magic_is_rejected(self):
        with self.assertRaises(FormatError):
            inspect(b"not a device tree")

    def test_truncated_dt_table_is_rejected(self):
        broken = bytearray(make_table(make_fdt()))
        broken[4:8] = struct.pack(">I", len(broken) + 1)
        with self.assertRaises(FormatError):
            inspect(bytes(broken))


if __name__ == "__main__":
    unittest.main()
