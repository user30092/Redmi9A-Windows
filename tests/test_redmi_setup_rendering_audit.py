"""Evidence-contract tests for the pinned UiApp rendering audit."""

from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
AUDIT = ROOT / "docs" / "boot" / "REDMI_SETUP_RENDERING_AUDIT.md"
DESIGN = ROOT / "docs" / "boot" / "REDMI_SETUP_UI_DESIGN.md"


class RedmiSetupRenderingAuditTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.audit = " ".join(AUDIT.read_text(encoding="utf-8").split())
        cls.design = " ".join(DESIGN.read_text(encoding="utf-8").split())

    def test_pinned_uiapp_entry_and_package_registration_are_recorded(self):
        for token in (
            "InitializeUserInterface()",
            "UiEntry(FALSE)",
            "InitializeFrontPage()",
            "HiiAddPackages()",
            "CallFrontPage()",
            "SendForm()",
            "462CAA21-7614-4503-836E-8AB6F4662331",
        ):
            self.assertIn(token, self.audit)

    def test_front_page_vfr_structure_is_not_misrepresented(self):
        for token in (
            "FrontPageVfr.Vfr",
            "computer model",
            "CPU model",
            "BIOS version",
            "dynamically generated platform-information action opcodes",
        ):
            self.assertIn(token, self.audit)

    def test_rendering_limits_and_gop_mode_constraints_are_explicit(self):
        for token in (
            "not a general-purpose web-style UI toolkit",
            "Setup-specific GOP resolution",
            "reject an unsupported requested mode",
            "fully custom pixel renderer",
        ):
            self.assertIn(token, self.audit)

    def test_asus_visual_style_is_not_claimed_without_ifr_or_screenshots(self):
        self.assertIn("no exact ASUS palette", self.audit)
        self.assertIn("did not recover IFR, HII packages, Setup screenshots", self.audit)

    def test_design_links_to_source_audit(self):
        self.assertIn("REDMI_SETUP_RENDERING_AUDIT.md", self.design)


if __name__ == "__main__":
    unittest.main()
