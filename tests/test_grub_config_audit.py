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
chainloader /images/windows.img
menuentry "UEFI Shell - EFI/TOOLS/Shell.efi" {}
menuentry "No known EFI loader found" {}
menuentry "Restart phone" {}
set timeout=5
'''
        self.assertTrue(any("raw image files" in e for e in audit_config(config)))

    def test_rejects_efi_only_search(self):
        config = '''
if [ "$grub_platform" != "efi" ]; then
insmod chain
insmod search_fs_file
search --efidisk-only --file --set=windows_device /EFI/Microsoft/Boot/bootmgfw.efi
chainloader /EFI/Microsoft/Boot/bootmgfw.efi
menuentry "UEFI Shell - EFI/TOOLS/Shell.efi" {}
menuentry "No known EFI loader found" {}
menuentry "Restart phone" {}
set timeout=5
'''
        self.assertTrue(any("EFI-disk-only" in e for e in audit_config(config)))

    def test_rejects_recursive_removable_fallback(self):
        config = '''
if [ "$grub_platform" != "efi" ]; then
insmod chain
insmod search_fs_file
search --no-floppy --file --set=windows_device /EFI/Microsoft/Boot/bootmgfw.efi
chainloader /EFI/Microsoft/Boot/bootmgfw.efi
chainloader /EFI/BOOT/BOOTAA64.EFI
menuentry "UEFI Shell - EFI/TOOLS/Shell.efi" {}
menuentry "No known EFI loader found" {}
menuentry "Restart phone" {}
set timeout=5
'''
        self.assertTrue(any("recursive boot" in e for e in audit_config(config)))

if __name__ == "__main__":
    unittest.main()
