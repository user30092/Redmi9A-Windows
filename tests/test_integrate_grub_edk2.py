import re
import struct
import tempfile
import unittest
from pathlib import Path

from tools.grub_fv_audit import audit as audit_grub_efi
from tools.integrate_grub_edk2 import patch_bds, remove_grub_fv_registration


class GrubStandaloneIntegrationTests(unittest.TestCase):
    def make_pe32_plus(self, path: Path) -> None:
        data = bytearray(0x200)
        data[:2] = b"MZ"
        struct.pack_into("<I", data, 0x3C, 0x40)
        data[0x40:0x44] = b"PE\0\0"
        struct.pack_into("<H", data, 0x44, 0xAA64)
        struct.pack_into("<H", data, 0x46, 1)
        struct.pack_into("<H", data, 0x54, 0xF0)
        optional = 0x58
        struct.pack_into("<H", data, optional, 0x20B)
        struct.pack_into("<H", data, optional + 68, 10)
        path.write_bytes(data)

    def test_audits_standalone_aarch64_efi_application(self):
        with tempfile.TemporaryDirectory() as temporary:
            efi = Path(temporary) / "BOOTAA64.EFI"
            self.make_pe32_plus(efi)
            result = audit_grub_efi(efi)
            self.assertEqual(result["result"], "pass")
            self.assertEqual(result["pe_machine"], "0xaa64")
            self.assertEqual(result["pe_subsystem"], 10)
            self.assertTrue(result["pe32_plus"])

    def test_rejects_non_aarch64_image(self):
        with tempfile.TemporaryDirectory() as temporary:
            efi = Path(temporary) / "wrong.efi"
            self.make_pe32_plus(efi)
            data = bytearray(efi.read_bytes())
            struct.pack_into("<H", data, 0x44, 0x8664)
            efi.write_bytes(data)
            with self.assertRaises(ValueError):
                audit_grub_efi(efi)

    def test_removes_legacy_grub_fv_registration(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            platform = root / "MT6765Pkg" / "Devices"
            platform.mkdir(parents=True)
            dsc = platform / "dandelion.dsc"
            fdf = root / "MT6765Pkg" / "MT6765Pkg.fdf"
            dsc.write_text("\n".join(["[Components.common]", "  DandelionPkg/Grub2App/Grub2App.inf", "  Other/Keep.inf", ""]))
            fdf.write_text("\n".join(["[FV.FVMAIN]", "  INF RuleOverride = BINARY DandelionPkg/Grub2App/Grub2App.inf", "  INF Other/Keep.inf", ""]))
            remove_grub_fv_registration(root)
            self.assertNotIn("Grub2App.inf", dsc.read_text())
            self.assertNotIn("Grub2App.inf", fdf.read_text())
            self.assertIn("Other/Keep.inf", dsc.read_text())
            self.assertIn("Other/Keep.inf", fdf.read_text())

    def test_bds_registers_grub_from_simple_filesystems_and_keeps_shell(self):
        with tempfile.TemporaryDirectory() as temporary:
            source = Path(temporary) / "PlatformBm.c"
            source.write_text(r'''#include <Protocol/LoadedImage.h>
STATIC
VOID
PlatformRegisterOptionsAndKeys (
  VOID
  )
{
  PlatformRegisterFvBootOption (&gUefiShellFileGuid, L"UEFI Shell", LOAD_OPTION_ACTIVE);
}
''')
            patch_bds(source)
            patch_bds(source)
            result = source.read_text()
            self.assertIn("#include <Protocol/SimpleFileSystem.h>", result)
            self.assertIn("gEfiSimpleFileSystemProtocolGuid", result)
            self.assertIn(r'L"\\EFI\\BOOT\\BOOTAA64.EFI"', result)
            self.assertIn('L"GRUB2 (SD)"', result)
            self.assertIn("PlatformRegisterFvBootOption", result)
            self.assertIn("PlatformRegisterGrubFromSimpleFileSystems ();", result)
            self.assertEqual(len(re.findall(r"(?m)^PlatformRegisterGrubFromSimpleFileSystems\s*\(\s*VOID\s*\)", result)), 1)


if __name__ == "__main__":
    unittest.main()
