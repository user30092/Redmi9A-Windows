import struct
import unittest

from tools.bootimg_inspect import BootImageError, inspect_boot_image


PAGE = 2048


def align(value, page=PAGE):
    return (value + page - 1) & ~(page - 1)


def make_v2_image():
    kernel_size = 13
    ramdisk_size = 9
    second_size = 0
    recovery_size = 7
    dtb_size = 11
    kernel_offset = PAGE
    ramdisk_offset = kernel_offset + align(kernel_size)
    second_offset = ramdisk_offset + align(ramdisk_size)
    recovery_offset = second_offset + align(second_size)
    dtb_offset = recovery_offset + align(recovery_size)
    total = dtb_offset + dtb_size

    image = bytearray(total)
    image[:8] = b"ANDROID!"
    struct.pack_into("<8I", image, 8,
                     kernel_size, 0x40008000,
                     ramdisk_size, 0x44000000,
                     second_size, 0,
                     0x40000100, PAGE)
    struct.pack_into("<I", image, 40, 2)
    struct.pack_into("<I", image, 44, 0x01000000)
    image[48:64] = b"dandelion\0".ljust(16, b"\0")
    command_line = b"console=ttyS0"
    image[64:64 + len(command_line)] = command_line
    struct.pack_into("<I", image, 1632, recovery_size)
    struct.pack_into("<Q", image, 1636, recovery_offset)
    struct.pack_into("<I", image, 1644, 1660)
    struct.pack_into("<I", image, 1648, dtb_size)
    struct.pack_into("<Q", image, 1652, 0x45000000)
    return bytes(image)


class BootImageInspectTests(unittest.TestCase):
    def test_v2_components_and_offsets(self):
        report = inspect_boot_image(make_v2_image())
        self.assertEqual(report["header_version"], 2)
        self.assertEqual(report["page_size"], PAGE)
        self.assertEqual(report["board_name"], "dandelion")
        self.assertEqual(report["components"]["kernel"]["offset"], PAGE)
        self.assertEqual(report["components"]["dtb"]["size"], 11)
        self.assertEqual(report["load_addresses"]["dtb"], "0x45000000")
        self.assertEqual(report["components"]["recovery_dtbo"]["size"], 7)
        self.assertEqual(report["cmdline"], "console=ttyS0")

    def test_bad_magic_is_rejected(self):
        with self.assertRaises(BootImageError):
            inspect_boot_image(b"X" * 2048)

    def test_truncated_component_is_rejected(self):
        image = bytearray(make_v2_image())
        image[8:12] = struct.pack("<I", 0x100000)
        with self.assertRaises(BootImageError):
            inspect_boot_image(bytes(image))

    def test_unsupported_header_version_is_rejected(self):
        image = bytearray(make_v2_image())
        struct.pack_into("<I", image, 40, 3)
        with self.assertRaises(BootImageError):
            inspect_boot_image(bytes(image))

    def test_invalid_page_size_is_rejected(self):
        image = bytearray(make_v2_image())
        struct.pack_into("<I", image, 36, 3000)
        with self.assertRaises(BootImageError):
            inspect_boot_image(bytes(image))


if __name__ == "__main__":
    unittest.main()
