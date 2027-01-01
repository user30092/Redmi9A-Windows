"""Contract checks for the Redmi Setup UI design specification."""

from pathlib import Path
import re
import unittest


ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "docs" / "boot" / "REDMI_SETUP_UI_DESIGN.md"


class RedmiSetupDesignContractTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = SPEC.read_text(encoding="utf-8")

    def test_portrait_layout_is_explicit(self):
        self.assertIn("720x1600", self.text)
        self.assertIn("Layout zones", self.text)
        self.assertIn("interactive row height at least 64 px", self.text)

    def test_palette_has_all_required_roles(self):
        for role in (
            "Canvas", "Surface", "Primary text", "Secondary text",
            "Accent", "Divider", "Warning", "Error",
        ):
            self.assertRegex(self.text, rf"(?m)^\| {re.escape(role)} \| #[0-9A-Fa-f]{{6}} \|")

    def test_wireframe_is_not_misrepresented_as_runtime_data(self):
        self.assertIn("field slots, not literal defaults", self.text)
        self.assertIn("not a claim that those runtime fields are currently implemented", self.text)

    def test_first_milestone_is_read_only_and_requires_real_invocation(self):
        self.assertIn("read-only Main page", self.text)
        self.assertIn("verified browser invocation path", self.text)
        self.assertIn("absence of unsupported writable questions", self.text)

    def test_touch_and_keyboard_have_explicit_boundaries(self):
        self.assertIn("keyboard-accessible focus path", self.text)
        self.assertIn("Touch hit targets must use the same focus/action model", self.text)


if __name__ == "__main__":
    unittest.main()
