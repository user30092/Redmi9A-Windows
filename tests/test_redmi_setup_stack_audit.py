"""Evidence-contract tests for the pinned Redmi Setup stack audit."""

from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
AUDIT = ROOT / "docs" / "boot" / "REDMI_SETUP_STACK_AUDIT.md"
DESIGN = ROOT / "docs" / "boot" / "REDMI_SETUP_UI_DESIGN.md"
README = ROOT / "README.md"


class RedmiSetupStackAuditTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.audit = AUDIT.read_text(encoding="utf-8")
        cls.design = DESIGN.read_text(encoding="utf-8")
        cls.readme = README.read_text(encoding="utf-8")

    def test_pinned_setup_modules_and_build_paths_are_recorded(self):
        for module in (
            "HiiDatabaseDxe.inf",
            "DisplayEngineDxe.inf",
            "SetupBrowserDxe.inf",
            "UiApp.inf",
            "MT6765Pkg/MT6765Pkg.dsc",
            "MT6765Pkg/MT6765Pkg.fdf",
        ):
            self.assertIn(module, self.audit)

    def test_boot_manager_menu_path_is_distinguished_from_custom_setup(self):
        self.assertIn("PcdBootManagerMenuFile", self.audit)
        self.assertIn("EfiBootManagerGetBootManagerMenu()", self.audit)
        self.assertIn("CHAR_CARRIAGE_RETURN", self.audit)
        self.assertIn("462caa21-7614-4503-836e-8ab6f4662331", self.audit)
        self.assertIn("FILE_GUID", self.audit)
        self.assertIn("not a custom", self.audit)

    def test_redmi_formset_status_is_evidence_bounded(self):
        self.assertIn("Dandelion-owned HII formset | Implemented; FV/runtime validation pending", self.audit)
        self.assertIn("Custom Redmi Main page | Read-only HII page implemented; runtime display pending", self.audit)
        self.assertIn("UiApp external REF navigation | Integrated by build-time patcher; runtime resolution pending", self.audit)

    def test_design_doc_and_readme_link_to_stack_audit(self):
        self.assertIn("REDMI_SETUP_STACK_AUDIT.md", self.design)
        self.assertIn("REDMI_SETUP_STACK_AUDIT.md", self.readme)


if __name__ == "__main__":
    unittest.main()
