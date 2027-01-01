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

    def test_platform_pins_timer_audit_frequency(self):
        text = DSC.read_text(encoding="utf-8")
        self.assertIn("PcdMtkTimerExpectedFrequency|13000000", text)

    def test_gic_audit_is_read_only_and_precedes_arm_gic_dxe(self):
        inf = (ROOT / "DandelionPkg/Drivers/DandelionGicAuditDxe/DandelionGicAuditDxe.inf").read_text(encoding="utf-8")
        source = (ROOT / "DandelionPkg/Drivers/DandelionGicAuditDxe/DandelionGicAuditDxe.c").read_text(encoding="utf-8")
        self.assertIn("BEFORE DE371F7C-DEC4-4D21-ADF1-593ABCC15882", inf)
        self.assertIn("MmioRead32", source)
        self.assertNotIn("MmioWrite", source)

    def test_timer_audit_reads_architectural_state_before_timer_dxe(self):
        inf = (ROOT / "DandelionPkg/Drivers/DandelionTimerAuditDxe/DandelionTimerAuditDxe.inf").read_text(encoding="utf-8")
        source = (ROOT / "DandelionPkg/Drivers/DandelionTimerAuditDxe/DandelionTimerAuditDxe.c").read_text(encoding="utf-8")
        self.assertIn("BEFORE 49EA041E-6752-42CA-B0B1-7344FE2546B7", inf)
        self.assertIn("ArmGenericTimerGetTimerFreq", source)
        self.assertIn("ArmGenericTimerGetSystemCount", source)
        self.assertIn("ArmGenericTimerGetTimerCtrlReg", source)
        self.assertNotIn("ArmGenericTimerSetTimerVal", source)
        self.assertNotIn("MmioWrite", source)


if __name__ == "__main__":
    unittest.main()
