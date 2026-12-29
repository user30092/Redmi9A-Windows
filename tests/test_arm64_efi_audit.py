import gzip
import struct
import unittest

from tools.arm64_efi_audit import ImageAuditError, audit_arm64_image, inspect_input


def make_efi_arm64_image():
    image = bytearray(0x1000)
    image[:2] = b"MZ"
    struct.pack_into("<I", image, 0x3C, 0x40)
    image[0x38:0x3C] = b"ARM\x64"
    image[0x40:0x44] = b"PE\0\0"
    struct.pack_into("<HHIIIHH", image, 0x44,
                     0xAA64, 1, 0, 0, 0, 160, 0x0206)
    optional = 0x58
    struct.pack_into("<H", image, optional, 0x20B)
    struct.pack_into("<I", image, optional + 16, 0x1000)
    struct.pack_into("<Q", image, optional + 24, 0)
    struct.pack_into("<II", image, optional + 32, 0x1000, 0x200)
    struct.pack_into("<II", image, optional + 56, 0x2000, 0x200)
    struct.pack_into("<H", image, optional + 68, 10)
    section = optional + 160
    image[section:section + 8] = b".text\0\0\0"
    struct.pack_into("<IIII", image, section + 8, 0x100, 0x1000, 0x200, 0x200)
    struct.pack_into("<I", image, section + 36, 0x60000020)
    return bytes(image)


def make_boot_v2(kernel_payload):
    page = 2048
    padded = ((len(kernel_payload) + page - 1) // page) * page
    image = bytearray(page + padded)
    image[:8] = b"ANDROID!"
    struct.pack_into("<8I", image, 8,
                     len(kernel_payload), 0x40080000,
                     0, 0x51B00000,
                     0, 0,
                     0x47880000, page)
    struct.pack_into("<I", image, 40, 2)
    struct.pack_into("<I", image, 1644, 1660)
    image[page:page + len(kernel_payload)] = kernel_payload
    return bytes(image)


class Arm64EfiAuditTests(unittest.TestCase):
    def test_arm64_pe32_plus_efi_application(self):
        report = audit_arm64_image(make_efi_arm64_image())
        self.assertEqual(report["machine_name"], "ARM64")
        self.assertEqual(report["optional_header"], "PE32+")
        self.assertTrue(report["is_efi_application"])
        self.assertEqual(report["subsystem"], 10)
        self.assertEqual(report["sections"][0]["name"], ".text")

    def test_gzip_kernel_in_android_boot_v2(self):
        boot = make_boot_v2(gzip.compress(make_efi_arm64_image()))
        report = inspect_input(boot)
        self.assertEqual(report["source"]["kernel_compression"], "gzip")
        self.assertEqual(report["source"]["boot_header_version"], 2)
        self.assertTrue(report["is_efi_application"])

    def test_wrong_machine_is_rejected(self):
        image = bytearray(make_efi_arm64_image())
        struct.pack_into("<H", image, 0x44, 0x8664)
        with self.assertRaises(ImageAuditError):
            audit_arm64_image(bytes(image))

    def test_missing_arm64_image_magic_is_rejected(self):
        image = bytearray(make_efi_arm64_image())
        image[56:60] = b"NOPE"
        with self.assertRaises(ImageAuditError):
            audit_arm64_image(bytes(image))

    def test_invalid_pe_subsystem_is_not_efi_application(self):
        image = bytearray(make_efi_arm64_image())
        struct.pack_into("<H", image, 0x58 + 68, 3)
        report = audit_arm64_image(bytes(image))
        self.assertFalse(report["is_efi_application"])


if __name__ == "__main__":
    unittest.main()
