#!/usr/bin/env python3
"""Contract tests for the MT6765 AP EINT controller and GIC dispatch."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
DRIVER = ROOT / "DandelionPkg/Drivers/MtkEintDxe/MtkEintDxe.c"
HEADER = ROOT / "DandelionPkg/Include/Protocol/MtkEint.h"
INF = ROOT / "DandelionPkg/Drivers/MtkEintDxe/MtkEintDxe.inf"
DEC = ROOT / "DandelionPkg/DandelionPkg.dec"
DSC = ROOT / "DandelionPkg/Devices/dandelion.dsc"


class EintContractTests(unittest.TestCase):
    def test_controller_register_map_matches_linux_reference(self):
        source = DRIVER.read_text(encoding="utf-8")
        for name, value in {
            "STAT": "0x000U", "ACK": "0x040U", "MASK": "0x080U",
            "MASK_SET": "0x0C0U", "MASK_CLR": "0x100U",
            "SENS": "0x140U", "SENS_SET": "0x180U", "SENS_CLR": "0x1C0U",
            "SOFT_SET": "0x240U", "SOFT_CLR": "0x280U",
            "POL_SET": "0x340U", "POL_CLR": "0x380U",
            "DOM_EN": "0x400U", "DBNC_CTRL": "0x500U",
            "DBNC_SET": "0x600U", "DBNC_CLR": "0x700U",
        }.items():
            self.assertIn(f"#define EINT_REG_{name}", source)
            self.assertIn(value, source)

    def test_ap_line_limit_and_debounce_limit(self):
        header = HEADER.read_text(encoding="utf-8")
        self.assertIn("#define MTK_EINT_LINE_COUNT 160U", header)
        self.assertIn("#define MTK_EINT_DEBOUNCE_LINE_COUNT 13U", header)

    def test_pin_to_eint_mapping_matches_mt6765_table(self):
        source = DRIVER.read_text(encoding="utf-8")
        self.assertIn("if (Line <= 112U) return Line;", source)
        self.assertIn("case 144U: return 180U;", source)
        self.assertIn("case 145U: return 181U;", source)
        self.assertIn("case 147U: return 182U;", source)
        self.assertIn("case 151U: return 179U;", source)
        self.assertIn("return MAX_UINTN;", source)

    def test_gic_dispatch_and_dual_edge_are_wired(self):
        source = DRIVER.read_text(encoding="utf-8")
        header = HEADER.read_text(encoding="utf-8")
        inf = INF.read_text(encoding="utf-8")
        dec = DEC.read_text(encoding="utf-8")
        dsc = DSC.read_text(encoding="utf-8")
        self.assertIn("RegisterInterruptSource", source)
        self.assertIn("EnableInterruptSource", source)
        self.assertIn("MtkEintInterruptHandler", source)
        self.assertIn("MtkEintFlipEdge", source)
        self.assertIn("MtkEintEdgeBoth", header)
        self.assertIn("gHardwareInterruptProtocolGuid", inf)
        self.assertIn("gMtkGpioProtocolGuid", inf)
        self.assertIn("PcdMtkEintInterruptId", dec)
        self.assertIn("PcdMtkEintInterruptId|171", dsc)

    def test_driver_is_packagable(self):
        self.assertTrue(INF.is_file())
        self.assertIn("PcdMtkEintBaseAddress", INF.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
