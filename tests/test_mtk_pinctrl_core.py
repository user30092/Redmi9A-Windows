import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SOURCE = ROOT / "DandelionPkg/Library/MtkPinctrlCoreLib/MtkPinctrlCore.c"

class MtkPinctrlFieldMapTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = SOURCE.read_text(encoding="utf-8")

    def entries(self, name):
        match = re.search(
            rf"static const MTK_PINCTRL_REGISTER_FIELD {name}\[MTK_PINCTRL_PIN_COUNT\] = \{{(.*?)\n\}};",
            self.text, re.S)
        self.assertIsNotNone(match, name)
        rows = []
        for item in re.finditer(
            r"\bX\b|\{\s*(0x[0-9a-fA-F]+|\d+)U,\s*(0x[0-9a-fA-F]+)U,\s*(\d+)U,\s*(\d+)U\s*\}",
            match.group(1)):
            if item.group(0) == "X":
                rows.append("X")
            else:
                rows.append(item.groups())
        return rows

    def test_every_map_has_179_slots(self):
        for name in ("MtkPinIes", "MtkPinSmt", "MtkPinPu", "MtkPinPd",
                     "MtkPinDrive", "MtkPinPupd", "MtkPinR0", "MtkPinR1"):
            with self.subTest(name=name):
                self.assertEqual(len(self.entries(name)), 179)

    def test_required_mt6765_field_locations(self):
        expected = {
            ("MtkPinIes", 0): (5, 0x30, 6, 1),
            ("MtkPinPupd", 29): (3, 0x50, 0, 1),
            ("MtkPinPupd", 91): (5, 0x50, 3, 1),
            ("MtkPinPupd", 122): (1, 0x30, 1, 1),
            ("MtkPinIes", 174): (4, 0x40, 12, 1),
            ("MtkPinDrive", 31): (3, 0x00, 6, 3),
        }
        for (name, pin), value in expected.items():
            with self.subTest(name=name, pin=pin):
                row = self.entries(name)[pin]
                self.assertNotEqual(row, "X")
                parsed = (int(row[0], 0), int(row[1], 0), int(row[2]), int(row[3]))
                self.assertEqual(parsed, value)

    def test_bias_implementations_are_disjoint_and_complete(self):
        pu, pd = self.entries("MtkPinPu"), self.entries("MtkPinPd")
        pupd, r0, r1 = self.entries("MtkPinPupd"), self.entries("MtkPinR0"), self.entries("MtkPinR1")
        self.assertEqual(sum(x != "X" for x in pu), 151)
        self.assertEqual(sum(x != "X" for x in pd), 151)
        self.assertEqual(sum(x != "X" for x in pupd), 28)
        self.assertEqual(sum(x != "X" for x in r0), 28)
        self.assertEqual(sum(x != "X" for x in r1), 28)
        for pin in range(179):
            self.assertEqual(pu[pin] == "X", pupd[pin] != "X")

if __name__ == "__main__":
    unittest.main()
