import tempfile
import unittest
from pathlib import Path

from tools.integrate_grub_edk2 import (
    GRUB_INF,
    patch_fdf,
    resolve_active_fdf,
)


class GrubFirmwareIntegrationTests(unittest.TestCase):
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
            self.assertEqual(text.count(GRUB_INF), 1)
            self.assertIn("[FV.FVMAIN_COMPACT]", text)
            self.assertEqual(
                text.split("[FV.FVMAIN_COMPACT]")[1].count(GRUB_INF),
                0,
            )

    def test_refuses_missing_active_fv(self):
        with tempfile.TemporaryDirectory() as temporary:
            fdf = Path(temporary) / "empty.fdf"
            fdf.write_text("[FV.Other]\n")
            with self.assertRaises(SystemExit):
                patch_fdf(fdf)


if __name__ == "__main__":
    unittest.main()
