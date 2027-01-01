from pathlib import Path
import tempfile
import unittest

from tools.integrate_dandelion_setup import patch_fdf, patch_front_page

ROOT = Path(__file__).resolve().parents[1]
DRIVER = ROOT / "DandelionPkg" / "Drivers" / "DandelionSetupDxe"
DEC = ROOT / "DandelionPkg" / "DandelionPkg.dec"
DSC = ROOT / "DandelionPkg" / "Devices" / "dandelion.dsc"
INF = DRIVER / "DandelionSetupDxe.inf"
VFR = DRIVER / "DandelionSetupVfr.Vfr"
SOURCE = DRIVER / "DandelionSetupDxe.c"


class DandelionSetupIntegrationTest(unittest.TestCase):
    def test_formset_guid_is_unique_and_consistent(self):
        header = (ROOT / "DandelionPkg/Include/Guid/DandelionSetupFormset.h").read_text()
        dec = DEC.read_text()
        inf = INF.read_text()
        self.assertIn("8c1f3a72", header.lower())
        self.assertIn("gDandelionSetupFormsetGuid", dec)
        self.assertIn("gDandelionSetupFormsetGuid", inf)

    def test_read_only_vfr_contains_no_storage_or_write_questions(self):
        vfr = VFR.read_text()
        for forbidden in ("varstore", "numeric", "oneof", "checkbox", "string varid", "password"):
            self.assertNotIn(forbidden, vfr.lower())
        self.assertIn("formid = DANDELION_SETUP_FORM_ID", vfr)
        self.assertIn("STR_DANDELION_SETUP_DRIVER_STATUS", vfr)

    def test_driver_registers_and_removes_hii_package(self):
        source = SOURCE.read_text()
        self.assertIn("HiiAddPackages", source)
        self.assertIn("HiiRemovePackages", source)
        self.assertIn("DandelionSetupDxeStrings", source)
        self.assertIn("DandelionSetupVfrBin", source)

    def test_active_profile_includes_driver(self):
        profile = DSC.read_text()
        self.assertIn("DandelionSetupDxe.inf", profile)
        self.assertIn(
            "UefiHiiServicesLib|MdeModulePkg/Library/UefiHiiServicesLib/UefiHiiServicesLib.inf",
            profile,
        )

    def test_platform_integration_entrypoint_invokes_setup_patcher(self):
        entrypoint = (ROOT / "tools/integrate_efi_discovery.py").read_text()
        self.assertIn("integrate_dandelion_setup(edk2)", entrypoint)

    def test_uiapp_and_fv_patcher_is_idempotent(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            ui = root / "MdeModulePkg/Application/UiApp"
            ui.mkdir(parents=True)
            vfr = ui / "FrontPageVfr.Vfr"
            uni = ui / "FrontPageStrings.uni"
            fdf = root / "MT6765Pkg/MT6765Pkg.fdf"
            fdf.parent.mkdir(parents=True)
            vfr.write_text("label LABEL_FRONTPAGE_INFORMATION;\\n")
            uni.write_text("#langdef en-US \\"English\\"\\n")
            fdf.write_text(
                "[FV.FvMain]\\n  BlockSize = 0x40\\n"
                "  INF MdeModulePkg/Core/Dxe/DxeMain.inf\\n\\n"
                "[FV.FVMAIN_COMPACT]\\n"
                "  INF MT6765Pkg/PrePi/PeiUniCore.inf\\n"
            )
            patch_front_page(vfr, uni)
            patch_fdf(fdf)
            first_vfr = vfr.read_text()
            first_uni = uni.read_text()
            first_fdf = fdf.read_text()
            patch_front_page(vfr, uni)
            patch_fdf(fdf)
            self.assertEqual(first_vfr, vfr.read_text())
            self.assertEqual(first_uni, uni.read_text())
            self.assertEqual(first_fdf, fdf.read_text())
            self.assertIn("formsetguid", first_vfr)
            self.assertIn("STR_DANDELION_SETUP_GOTO", first_uni)
            self.assertIn("DandelionSetupDxe.inf", first_fdf)


if __name__ == "__main__":
    unittest.main()
