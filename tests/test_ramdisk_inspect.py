import gzip
import struct
import unittest

from tools.ramdisk_inspect import RamdiskError, inspect_ramdisk, parse_fstab, parse_newc


def align4(value):
    return (value + 3) & ~3


def cpio_entry(name, content=b"", mode=0o100644, uid=0, gid=0, crc=False):
    raw_name = name.encode() + b"\0"
    fields = [
        1, mode, uid, gid, 1, 0, len(content), 0, 0, 0, 0,
        len(raw_name), (sum(content) & 0xFFFFFFFF) if crc else 0,
    ]
    header = (b"070702" if crc else b"070701") + b"".join(f"{value:08x}".encode() for value in fields)
    data = header + raw_name
    data += b"\0" * (align4(len(data)) - len(data))
    data += content
    data += b"\0" * (align4(len(data)) - len(data))
    return data


def make_newc(entries):
    archive = b"".join(cpio_entry(name, content) for name, content in entries)
    archive += cpio_entry("TRAILER!!!")
    return archive


def make_boot_v2(ramdisk):
    page = 2048
    kernel = b"K"
    kernel_page = ((len(kernel) + page - 1) // page) * page
    ramdisk_page = ((len(ramdisk) + page - 1) // page) * page
    image = bytearray(page + kernel_page + ramdisk_page)
    image[:8] = b"ANDROID!"
    struct.pack_into("<8I", image, 8,
                     len(kernel), 0x40080000,
                     len(ramdisk), 0x51B00000,
                     0, 0, 0x47880000, page)
    struct.pack_into("<I", image, 40, 2)
    struct.pack_into("<I", image, 1644, 1660)
    image[page:page + len(kernel)] = kernel
    ramdisk_offset = page + kernel_page
    image[ramdisk_offset:ramdisk_offset + len(ramdisk)] = ramdisk
    return bytes(image)


class RamdiskInspectTests(unittest.TestCase):
    def test_parse_newc_entries(self):
        entries = parse_newc(make_newc([
            ("init", b"binary"),
            ("fstab.mt6765", b"/dev/test /test ext4 ro wait"),
        ]))
        self.assertEqual([entry["name"] for entry in entries], [
            "init", "fstab.mt6765",
        ])
        self.assertEqual(entries[0]["size"], 6)

    def test_parse_fstab_skips_comments_and_preprocessor_lines(self):
        parsed = parse_fstab(
            b"# comment\n"
            b"# 1 \"fstab.in\"\n"
            b"/dev/block/system /system ext4 ro wait,avb=vbmeta_system,logical\n"
            b"too few columns\n"
        )
        self.assertEqual(len(parsed), 1)
        self.assertEqual(parsed[0]["mount_point"], "/system")
        self.assertEqual(parsed[0]["fs_mgr_flags"], "wait,avb=vbmeta_system,logical")

    def test_inspect_ramdisk_from_gzip_boot_image(self):
        fstab = b"/dev/block/system /system ext4 ro wait,avb=vbmeta_system,logical\n"
        archive = make_newc([("init", b"init-bin"), ("fstab.mt6765", fstab)])
        report = inspect_ramdisk(make_boot_v2(gzip.compress(archive)))
        self.assertEqual(report["source"]["ramdisk_compression"], "gzip")
        self.assertEqual(report["archive_entry_count"], 2)
        self.assertEqual(report["fstabs"][0]["entry_count"], 1)
        self.assertTrue(report["fstab_comparison"]["all_byte_identical"])

    def test_cpio_crc_archive_is_validated(self):
        entry = cpio_entry("crc-file", b"crc payload", crc=True)
        self.assertEqual(len(parse_newc(entry + cpio_entry("TRAILER!!!"))), 1)

    def test_cpio_crc_mismatch_is_rejected(self):
        entry = bytearray(cpio_entry("crc-file", b"crc payload", crc=True))
        entry[102:110] = b"00000000"
        with self.assertRaises(RamdiskError):
            parse_newc(bytes(entry) + cpio_entry("TRAILER!!!"))

    def test_truncated_cpio_is_rejected(self):
        with self.assertRaises(RamdiskError):
            parse_newc(b"070701")

    def test_missing_trailer_is_rejected(self):
        archive = cpio_entry("init", b"payload")
        with self.assertRaises(RamdiskError):
            parse_newc(archive)

    def test_path_traversal_entry_is_rejected(self):
        with self.assertRaises(RamdiskError):
            parse_newc(make_newc([("../escape", b"x")]))

    def test_bad_ramdisk_gzip_is_rejected(self):
        boot = make_boot_v2(b"not gzip")
        with self.assertRaises(RamdiskError):
            inspect_ramdisk(boot)


if __name__ == "__main__":
    unittest.main()
