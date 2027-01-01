from pathlib import Path
import tempfile
import unittest
import uuid

from tools.verify_dandelion_setup_fv import DRIVER_GUID, FORMSET_GUID, verify


def make_fv(payload: bytes) -> bytes:
    fv_header_length = 0x48
    ffs_size = 24 + len(payload)
    ffs_size = (ffs_size + 7) & ~7
    fv_length = fv_header_length + ffs_size
    data = bytearray(b"\xff" * fv_length)
    data[0x20:0x28] = fv_length.to_bytes(8, "little")
    data[0x28:0x2c] = b"_FVH"
    data[0x30:0x32] = fv_header_length.to_bytes(2, "little")
    offset = fv_header_length
    data[offset:offset + 16] = DRIVER_GUID.bytes_le
    data[offset + 18] = 0x07
    data[offset + 19] = 0
    data[offset + 20:offset + 23] = (24 + len(payload)).to_bytes(3, "little")
    data[offset + 23] = 0x07
    data[offset + 24:offset + 24 + len(payload)] = payload
    return bytes(data)


class DandelionSetupFvTest(unittest.TestCase):
    def test_accepts_driver_and_formset_guid(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "FVMAIN.Fv"
            path.write_bytes(make_fv(FORMSET_GUID.bytes_le))
            verify(path)

    def test_rejects_missing_formset_guid(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "FVMAIN.Fv"
            path.write_bytes(make_fv(b"not-a-formset"))
            with self.assertRaisesRegex(ValueError, "FormSet GUID"):
                verify(path)


if __name__ == "__main__":
    unittest.main()
