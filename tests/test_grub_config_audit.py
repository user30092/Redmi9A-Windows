import unittest
from pathlib import Path

from tools.grub_config_audit import audit_config


class GrubConfigAuditTests(unittest.TestCase):
    def test_project_config_passes(self):
        config = Path("boot/grub/grub.cfg").read_text(encoding="utf-8")
        self.assertEqual(audit_config(config), [])

    def test_rejects_raw_image_chainloading(self):
        config = '''
if [ "$grub_platform" != "efi" ]; then
insmod chain
insmod search_fs_file
search --no-floppy --file --set=windows_device /EFI/Microsoft/Boot/bootmgfw.efi
search --no-floppy --file --set=fallback_device /EFI/BOOT/BOOTAA64.EFI
chainloader /images/windows.img
chainloader /EFI/Microsoft/Boot/bootmgfw.efi
chainloader /EFI/BOOT/BOOTAA64.EFI
menuentry "No known EFI loader found" {}
menuentry "Restart phone" {}
set timeout=5
'''
        errors = audit_config(config)
        self.assertTrue(any("raw image files" in error for error in errors))

    def test_rejects_efi_only_search(self):
        config = '''
if [ "$grub_platform" != "efi" ]; then
insmod chain
insmod search_fs_file
search --efidisk-only --file --set=windows_device /EFI/Microsoft/Boot/bootmgfw.efi
search --no-floppy --file --set=fallback_device /EFI/BOOT/BOOTAA64.EFI
chainloader /EFI/Microsoft/Boot/bootmgfw.efi
chainloader /EFI/BOOT/BOOTAA64.EFI
menuentry "No known EFI loader found" {}
menuentry "Restart phone" {}
set timeout=5
'''
        errors = audit_config(config)
        self.assertTrue(any("EFI-disk-only" in error for error in errors))


if __name__ == "__main__":
    unittest.main()
