import gzip
import tempfile
import unittest
from pathlib import Path

from tools.boot_kernel_payload_audit import audit


def arm64_payload():
    data = bytearray(256)
    data[0x38:0x3c] = b"ARM\\x64"
    return bytes(data)


class BootKernelPayloadAuditTests(unittest.TestCase):
    def test_accepts_uncompressed_arm64_image_header(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "kernel.bin"
            path.write_bytes(arm64_payload())
            self.assertEqual(audit(path), [])

    def test_accepts_v07_style_gzip_wrapped_payload(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "kernel.gz"
            path.write_bytes(gzip.compress(arm64_payload(), mtime=0))
            self.assertEqual(audit(path), [])

    def test_rejects_corrupt_gzip_payload(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "kernel.gz"
            path.write_bytes(b"\\x1f\\x8bcorrupt")
            self.assertTrue(any("invalid GZIP" in item for item in audit(path)))

    def test_rejects_missing_magic(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bad.bin"
            path.write_bytes(bytes(128))
            self.assertTrue(any("magic missing" in item for item in audit(path)))


if __name__ == "__main__":
    unittest.main()
