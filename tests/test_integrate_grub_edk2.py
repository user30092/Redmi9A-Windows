import struct
import tempfile
import unittest
import uuid
from pathlib import Path

from tools.grub_fv_audit import audit as audit_grub_fv
from tools.integrate_grub_edk2 import (
    GRUB_GUID,
    GRUB_INF,
    patch_bds,
    patch_fdf,
    remove_dsc_registration,
    resolve_active_fdf,
)


class GrubFirmwareIntegrationTests(unittest.TestCase):
    def test_grub_binary_inf_declares_pe32_and_package_exports_include(self):
        root = Path(__file__).resolve().parents[1]
        inf = (root / GRUB_INF).read_text()
        dec = (root / "DandelionPkg/DandelionPkg.dec").read_text()
        self.assertIn("[Binaries.AARCH64]", inf)
        self.assertIn("PE32|Grub2.efi", inf)
        self.assertNotIn("UEFI_APP|Grub2.efi", inf)
        self.assertRegex(dec, r"(?m)^\[Includes\]\s*\n\s*Include\s*$")

    def test_resolves_flash_definition_from_platform_dsc(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "MT6765Pkg/Devices").mkdir(parents=True)
            active_fdf = root / "MT6765Pkg/Devices/dandelion.fdf"
            active_fdf.write_text("[FV.FvMain]\n  INF ShellPkg/Application/Shell/Shell.inf\n")
            dsc = root / "MT6765Pkg/Devices/dandelion.dsc"
            dsc.write_text(
                "[Defines]\n"
                "  FLASH_DEFINITION = MT6765Pkg/Devices/dandelion.fdf\n"
            )
            self.assertEqual(resolve_active_fdf(root), active_fdf)

    def test_patches_only_active_fv_and_is_idempotent(self):
        with tempfile.TemporaryDirectory() as temporary:
            fdf = Path(temporary) / "dandelion.fdf"
            fdf.write_text(
                "[FV.FvMain]\n"
                "  INF ShellPkg/Application/Shell/Shell.inf\n"
                "[FV.FVMAIN_COMPACT]\n"
                "  INF MT6765Pkg/PrePi/PeiUniCore.inf\n"
            )
            patch_fdf(fdf)
            patch_fdf(fdf)
            text = fdf.read_text()
            self.assertEqual(text.count(f"INF RuleOverride = BINARY {GRUB_INF}"), 1)
            self.assertNotIn(f"FILE APPLICATION = {GRUB_GUID}", text)
            self.assertIn("RuleOverride = BINARY", text)
            self.assertIn("[FV.FVMAIN_COMPACT]", text)
            self.assertEqual(
                text.split("[FV.FVMAIN_COMPACT]")[1].count(GRUB_GUID),
                0,
            )



    def test_removes_binary_inf_from_dsc_components(self):
        with tempfile.TemporaryDirectory() as temporary:
            dsc = Path(temporary) / "dandelion.dsc"
            dsc.write_text(
                "[Components.common]\n"
                f"  {GRUB_INF}\n"
                "  ShellPkg/Application/Shell/Shell.inf\n"
            )
            remove_dsc_registration(dsc)
            result = dsc.read_text()
            self.assertNotIn(GRUB_INF, result)
            self.assertIn("ShellPkg/Application/Shell/Shell.inf", result)
            remove_dsc_registration(dsc)
            self.assertNotIn(GRUB_INF, dsc.read_text())

    def test_bds_sort_places_grub_before_shell_and_is_idempotent(self):
        with tempfile.TemporaryDirectory() as temporary:
            source = Path(temporary) / "PlatformBm.c"
            source.write_text("""#include <Library/BootLogoLib.h>
STATIC INTN PlatformRegisterBootOption (VOID) {
  EfiBootManagerAddLoadOptionVariable (&NewOption, MAX_UINTN);
}
STATIC VOID PlatformRegisterOptionsAndKeys (VOID) {
  INTN ShellOption;
}
""")
            patch_bds(source)
            patch_bds(source)
            result = source.read_text()
            self.assertIn("CompareDandelionBootOptions", result)
            self.assertEqual(result.count("CompareDandelionBootOptions ("), 1)
            self.assertIn("EfiBootManagerSortLoadOptionVariable", result)
            self.assertIn('L"GRUB2 Boot Menu"', result)
            self.assertIn('L"UEFI Shell (recovery)"', result)
            self.assertIn("EfiBootManagerAddLoadOptionVariable (&NewOption, MAX_UINTN);", result)

    def test_fv_audit_requires_grub_file_guid_and_aarch64_pe(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            fv = root / "FVMAIN.Fv"
            efi = root / "Grub2.efi"
            guid = uuid.UUID("6B4E2D9A-6D41-4F8E-9B72-4C8D2A9F6101").bytes_le
            pe = bytearray(0x80)
            pe[:2] = b"MZ"
            struct.pack_into("<I", pe, 0x3C, 0x40)
            pe[0x40:0x44] = bytes((0x50, 0x45, 0, 0))
            struct.pack_into("<H", pe, 0x44, 0xAA64)
            efi.write_bytes(pe)
            section = (len(pe) + 4).to_bytes(3, "little") + b"\x10" + pe
            ffs_size = 24 + len(section)
            ffs_header = (
                guid + b"\x00\x00" + b"\x09\x00"
                + ffs_size.to_bytes(3, "little") + b"\xf8"
            )
            fv.write_bytes(b"FVHDR_FVH" + ffs_header + section)
            result = audit_grub_fv(fv, efi)
            self.assertEqual(result["result"], "pass")
            self.assertEqual(result["grub_pe_machine"], "0xaa64")
            self.assertEqual(result["grub_ffs_file_type"], "0x09")
            self.assertEqual(result["grub_pe32_section_type"], "0x10")

    def test_refuses_missing_active_fv(self):
        with tempfile.TemporaryDirectory() as temporary:
            fdf = Path(temporary) / "empty.fdf"
            fdf.write_text("[FV.Other]\n")
            with self.assertRaises(SystemExit):
                patch_fdf(fdf)


if __name__ == "__main__":
    unittest.main()
