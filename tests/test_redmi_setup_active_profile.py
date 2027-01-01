"""Checks the active Dandelion DSC overlay, not the upstream platform template."""

from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
PLATFORM_DSC = ROOT / "DandelionPkg" / "Devices" / "dandelion.dsc"
STACK_AUDIT = ROOT / "docs" / "boot" / "REDMI_SETUP_STACK_AUDIT.md"
DESIGN = ROOT / "docs" / "boot" / "REDMI_SETUP_UI_DESIGN.md"


class RedmiSetupActiveProfileTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dsc = PLATFORM_DSC.read_text(encoding="utf-8")
        cls.audit = STACK_AUDIT.read_text(encoding="utf-8")
        cls.design = DESIGN.read_text(encoding="utf-8")

    def test_active_profile_selects_pinned_mt6765_platform(self):
        self.assertRegex(self.dsc, r"(?m)^\\s*FLASH_DEFINITION\\s*=\\s*MT6765Pkg/MT6765Pkg\\.fdf\\s*$")
        self.assertIn("!include MT6765Pkg/MT6765Pkg.dsc", self.dsc)

    def test_dandelion_overlay_declares_only_existing_platform_drivers(self):
        components = self.dsc.split("[Components.common]", 1)[1].split(
            "[LibraryClasses.common.DXE_DRIVER]", 1
        )[0]
        self.assertIn("DandelionPkg/Drivers/MtkGpioDxe/MtkGpioDxe.inf", components)
        self.assertIn("DandelionPkg/Drivers/MtkEintDxe/MtkEintDxe.inf", components)
        self.assertIn("DandelionPkg/Drivers/DandelionSetupDxe/DandelionSetupDxe.inf", components)
        self.assertNotIn("Touchscreen", components)
        self.assertNotIn("Msdc1", components)

    def test_audit_distinguishes_upstream_stack_from_active_overlay(self):
        self.assertIn("Active Dandelion profile overlay", self.audit)
        self.assertIn("Dandelion-owned HII formset | Implemented; FV/runtime validation pending", self.audit)
        self.assertIn("external FormSet REF", self.audit)

    def test_design_tracks_implemented_read_only_formset(self):
        self.assertIn("DandelionSetupDxe", self.design)
        self.assertIn("Design specification plus first implementation milestone", self.design)


if __name__ == "__main__":
    unittest.main()
