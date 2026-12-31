from __future__ import annotations

import struct
import unittest

from tools.bootshim_audit import BootShimError, audit_blob


def make_blob(shim_size: int = 0x80, payload_size: int = 0x1000) -> bytes:
    header = bytearray(shim_size)
    struct.pack_into("<Q", header, 0x08, 0x50000000)
    struct.pack_into("<Q", header, 0x10, payload_size)
    header[0x38:0x3C] = b"ARM\x64"
    return bytes(header) + bytes(payload_size)


class BootShimAuditTests(unittest.TestCase):
    def test_accepts_well_formed_payload(self) -> None:
        report = audit_blob(make_blob(), 0x80)
        self.assertEqual(report["destination_address"], "0x50000000")
        self.assertEqual(report["payload_offset"], 0x80)
        self.assertEqual(report["payload_size"], 0x1000)
        self.assertTrue(all(report["checks"].values()))

    def test_rejects_bad_magic(self) -> None:
        blob = bytearray(make_blob())
        blob[0x38:0x3C] = b"NOPE"
        with self.assertRaisesRegex(BootShimError, "magic"):
            audit_blob(bytes(blob), 0x80)

    def test_rejects_unaligned_copy_size(self) -> None:
        blob = bytearray(make_blob(payload_size=0x1001))
        with self.assertRaisesRegex(BootShimError, "multiple of 16"):
            audit_blob(bytes(blob), 0x80)

    def test_rejects_truncated_payload(self) -> None:
        blob = make_blob(payload_size=0x1000)[:-1]
        with self.assertRaisesRegex(BootShimError, "truncated"):
            audit_blob(blob, 0x80)

    def test_rejects_invalid_shim_boundary(self) -> None:
        with self.assertRaisesRegex(BootShimError, "shim_size"):
            audit_blob(make_blob(), 0x2000)


if __name__ == "__main__":
    unittest.main()
