"""Evidence-contract checks for the ASUS UEFI Shell menu audit."""

from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
AUDIT = ROOT / "docs" / "research" / "ASUS_UEFI_SHELL_MENU_AUDIT.md"
README = ROOT / "README.md"


class AsusUefiShellMenuAuditTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.audit = AUDIT.read_text(encoding="utf-8")
        cls.readme = README.read_text(encoding="utf-8")

    def test_separates_setup_label_boot_option_and_payload(self):
        for phrase in (
            "Setup presentation (HII/IFR or vendor Setup code)",
            "Boot option state (Boot#### / BootOrder)",
            "Executable payload",
        ):
            self.assertIn(phrase, self.audit)

    def test_asus_claims_remain_properly_qualified(self):
        self.assertIn("Owner-reported observation; screenshot pending", self.audit)
        self.assertIn("ASUS HII/IFR form defining the item | Not extracted", self.audit)
        self.assertIn("ASUS FV contains a Shell executable | Not established", self.audit)

    def test_edk2_reference_evidence_is_separate_from_asus(self):
        self.assertIn("ajejdsn/edk2-blossom", self.audit)
        self.assertIn("MT6765Pkg/MT6765Pkg.dsc", self.audit)
        self.assertIn("MT6765Pkg/MT6765Pkg.fdf", self.audit)
        self.assertIn("not** evidence about the ASUS firmware's implementation.", self.audit)

    def test_redmi_ui_must_not_advertise_an_unimplemented_shell(self):
        self.assertIn("do not draw a functional-looking", self.audit)
        self.assertIn("ship a dead menu action that imitates the ASUS observation.", self.audit)
        self.assertIn("ASUS UEFI Shell menu audit", self.readme)


if __name__ == "__main__":
    unittest.main()
