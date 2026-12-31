import tempfile
import unittest
from pathlib import Path

from tools.boot_kernel_payload_audit import audit


class BootKernelPayloadAuditTests(unittest.TestCase):
    def test_accepts_uncompressed_arm64_image_header(self):
        data = bytearray(128)
        data[0x38:0x3c] = b"ARM\x64"
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "kernel.bin"
            path.write_bytes(data)
            self.assertEqual(audit(path), [])

    def test_rejects_gzip_wrapped_payload(self):
        data = bytearray(128)
        data[:2] = b"\x1f\x8b"
        data[0x38:0x3c] = b"ARM\x64"
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "kernel.gz"
            path.write_bytes(data)
            self.assertTrue(any("GZIP" in item for item in audit(path)))

    def test_rejects_missing_magic(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bad.bin"
            path.write_bytes(bytes(128))
            self.assertTrue(any("magic missing" in item for item in audit(path)))


if __name__ == "__main__":
    unittest.main()
