import tempfile
import unittest
from pathlib import Path

from tools.integrate_efi_discovery import (
    patch_bds,
    remove_legacy_grub_fv_registration,
    remove_uefi_shell_component,
)


class EfiDiscoveryIntegrationTests(unittest.TestCase):
    def make_platform(self, root: Path) -> tuple[Path, Path]:
        library = root / "MT6765Pkg" / "Library" / "PlatformBootManagerLib"
        library.mkdir(parents=True)
        source = library / "PlatformBm.c"
        source.write_text(
            "#include <Protocol/LoadedImage.h>\n"
            "#include <Protocol/DevicePath.h>\n"
            "STATIC\nINTN\nPlatformRegisterBootOption (\n"
            "  EFI_DEVICE_PATH_PROTOCOL *DevicePath,\n"
            "  CHAR16 *Description,\n"
            "  UINT32 Attributes\n) { return 0; }\n"
            "STATIC\nINTN\nPlatformRegisterFvBootOption (\n"
            "  CONST EFI_GUID *FileGuid, CHAR16 *Description, UINT32 Attributes\n"
            ") { return 0; }\n"
            "STATIC\nVOID\nPlatformRegisterOptionsAndKeys (\n"
            "  VOID\n"
            ") {\n"
            "  PlatformRegisterFvBootOption (&gUefiShellFileGuid, "
            "L\"UEFI Shell\", LOAD_OPTION_ACTIVE);\n"
            "}\n",
            encoding="utf-8",
        )
        inf = library / "PlatformBootManagerLib.inf"
        inf.write_text(
            "[Packages]\n"
            "  MdePkg/MdePkg.dec\n"
            "  ShellPkg/ShellPkg.dec\n"
            "[LibraryClasses]\n"
            "  BaseLib\n"
            "[Guids]\n"
            "  gUefiShellFileGuid\n"
            "[Protocols]\n"
            "  gEfiSimpleFileSystemProtocolGuid\n",
            encoding="utf-8",
        )
        return source, inf

    def test_patches_bds_for_all_simple_filesystem_handles(self):
        with tempfile.TemporaryDirectory() as temporary:
            source, inf = self.make_platform(Path(temporary))
            patch_bds(source)
            patch_bds(source)
            result = source.read_text(encoding="utf-8")
            metadata = inf.read_text(encoding="utf-8")

            self.assertIn("gEfiSimpleFileSystemProtocolGuid", result)
            self.assertIn("gEfiBlockIoProtocolGuid", result)
            self.assertIn("gEfiDiskIoProtocolGuid", result)
            self.assertIn("gEmbeddedMmcHostProtocolGuid", result)
            self.assertIn("EmbeddedPkg/EmbeddedPkg.dec", metadata)
            self.assertIn("gEfiDiskIoProtocolGuid", metadata)
            self.assertIn("gEmbeddedMmcHostProtocolGuid", metadata)
            self.assertIn("EFI devices: MmcHost=", result)
            self.assertIn("LocateHandleBuffer", result)
            self.assertIn("DiscoveryScanDirectory", result)
            self.assertIn("EFI_DISCOVERY_MAX_DEPTH", result)
            self.assertIn("0xAA64", result)
            self.assertIn("0x20B", result)
            self.assertIn("Windows Boot Manager", result)
            self.assertIn("GRUB2", result)
            self.assertIn("PlatformRegisterDiscoveredEfiApplications ();", result)
            self.assertIn('L"\\\\EFI\\\\BOOT"', result)
            self.assertIn('L"\\\\EFI\\\\Microsoft\\\\Boot"', result)
            self.assertIn("mEfiDiscoveryVolumeCount", result)
            self.assertIn("mEfiDiscoveryEfiFileCount", result)
            self.assertIn('Print (L"EFI scan:', result)
            self.assertNotIn("PlatformRegisterFvBootOption", result)
            self.assertNotIn("gUefiShellFileGuid", result)
            self.assertNotIn("Protocol/LoadedImage.h", result)
            self.assertEqual(result.count("PlatformRegisterDiscoveredEfiApplications ("), 2)
            self.assertIn("BaseMemoryLib", metadata)
            self.assertIn("MemoryAllocationLib", metadata)
            self.assertNotIn("ShellPkg/ShellPkg.dec", metadata)
            self.assertNotIn("gUefiShellFileGuid", metadata)

    def test_removes_legacy_grub_fv_registration(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            platform = root / "MT6765Pkg" / "Devices"
            platform.mkdir(parents=True)
            dsc = platform / "dandelion.dsc"
            fdf = root / "MT6765Pkg" / "MT6765Pkg.fdf"
            dsc.write_text(
                "[Components.common]\n"
                "  DandelionPkg/Grub2App/Grub2App.inf\n"
                "  Other/Keep.inf\n",
                encoding="utf-8",
            )
            fdf.write_text(
                "[FV.FVMAIN]\n"
                "  FILE APPLICATION = 6B4E2D9A-6D41-4F8E-9B72-4C8D2A9F6101 {\n"
                "    SECTION PE32 = Grub2App.efi\n"
                "  }\n"
                "  INF Other/Keep.inf\n",
                encoding="utf-8",
            )
            remove_legacy_grub_fv_registration(root)
            self.assertNotIn("Grub2App.inf", dsc.read_text(encoding="utf-8"))
            self.assertNotIn("Grub2App.efi", fdf.read_text(encoding="utf-8"))
            self.assertIn("Other/Keep.inf", dsc.read_text(encoding="utf-8"))
            self.assertIn("Other/Keep.inf", fdf.read_text(encoding="utf-8"))

    def test_removes_shell_from_dsc_and_fdf(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            platform = root / "MT6765Pkg" / "Devices"
            platform.mkdir(parents=True)
            dsc = platform / "dandelion.dsc"
            fdf = root / "MT6765Pkg" / "MT6765Pkg.fdf"
            dsc.write_text(
                "[Components.common]\n"
                "  ShellPkg/Application/Shell/Shell.inf\n"
                "  Other/Keep.inf\n",
                encoding="utf-8",
            )
            fdf.write_text(
                "[FV.FVMAIN]\n"
                "  INF ShellPkg/Application/Shell/Shell.inf\n"
                "  INF Other/Keep.inf\n",
                encoding="utf-8",
            )
            remove_uefi_shell_component(root)
            self.assertNotIn("Shell.inf", dsc.read_text(encoding="utf-8"))
            self.assertNotIn("Shell.inf", fdf.read_text(encoding="utf-8"))
            self.assertIn("Other/Keep.inf", dsc.read_text(encoding="utf-8"))
            self.assertIn("Other/Keep.inf", fdf.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
