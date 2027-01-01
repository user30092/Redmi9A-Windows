import pathlib
import re
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]
DSC = ROOT / "DandelionPkg/Devices/dandelion.dsc"


def fixed_pcds(text):
    values = {}
    for line in text.splitlines():
        match = re.match(r"\s*(gArmTokenSpaceGuid\.[A-Za-z0-9_]+)\|([^#\s]+)", line)
        if match:
            values[match.group(1)] = match.group(2)
    return values


class DandelionGicTimerIntegrationTests(unittest.TestCase):
    def test_gicv3_bases_match_target_dtb(self):
        pcds = fixed_pcds(DSC.read_text(encoding="utf-8"))
        self.assertEqual(pcds["gArmTokenSpaceGuid.PcdGicDistributorBase"], "0x0C000000")
        self.assertEqual(pcds["gArmTokenSpaceGuid.PcdGicRedistributorsBase"], "0x0C100000")
        self.assertEqual(pcds["gArmTokenSpaceGuid.PcdGicInterruptInterfaceBase"], "0x00000000")

    def test_timer_ppis_match_target_dtb(self):
        pcds = fixed_pcds(DSC.read_text(encoding="utf-8"))
        expected = {
            "gArmTokenSpaceGuid.PcdArmArchTimerSecIntrNum": "0x1D",
            "gArmTokenSpaceGuid.PcdArmArchTimerIntrNum": "0x1E",
            "gArmTokenSpaceGuid.PcdArmArchTimerVirtIntrNum": "0x1B",
            "gArmTokenSpaceGuid.PcdArmArchTimerHypIntrNum": "0x1A",
        }
        for name, value in expected.items():
            with self.subTest(pcd=name):
                self.assertEqual(pcds[name], value)

    def test_platform_keeps_reference_package_inheritance(self):
        text = DSC.read_text(encoding="utf-8")
        self.assertIn("!include MT6765Pkg/MT6765Pkg.dsc", text)
        self.assertIn("GICD = 0x0C000000", text)
        self.assertIn("GICR = 0x0C100000", text)
        self.assertIn("not a GIC CPU-interface range", text)


if __name__ == "__main__":
    unittest.main()
