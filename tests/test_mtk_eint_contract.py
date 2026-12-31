#!/usr/bin/env python3
"""Contract tests for the MT6765 EINT register protocol."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
DRIVER = ROOT / "DandelionPkg/Drivers/MtkEintDxe/MtkEintDxe.c"
HEADER = ROOT / "DandelionPkg/Include/Protocol/MtkEint.h"
INF = ROOT / "DandelionPkg/Drivers/MtkEintDxe/MtkEintDxe.inf"


class EintContractTests(unittest.TestCase):
    def test_controller_register_map_matches_linux_reference(self):
        source = DRIVER.read_text(encoding="utf-8")
        for name, value in {
            "STAT": "0x000U", "ACK": "0x040U", "MASK": "0x080U",
            "MASK_SET": "0x0C0U", "MASK_CLR": "0x100U",
            "SENS": "0x140U", "SENS_SET": "0x180U", "SENS_CLR": "0x1C0U",
            "POL": "0x300U", "POL_SET": "0x340U", "POL_CLR": "0x380U",
            "DOM_EN": "0x400U", "DBNC_CTRL": "0x500U",
            "DBNC_SET": "0x600U", "DBNC_CLR": "0x700U",
        }.items():
            self.assertIn(f"#define EINT_REG_{name}", source)
            self.assertIn(value, source)

    def test_ap_line_limit_and_debounce_limit(self):
        header = HEADER.read_text(encoding="utf-8")
        self.assertIn("#define MTK_EINT_LINE_COUNT 160U", header)
        self.assertIn("#define MTK_EINT_DEBOUNCE_LINE_COUNT 13U", header)

    def test_no_unvalidated_interrupt_dispatch_is_claimed(self):
        source = DRIVER.read_text(encoding="utf-8")
        self.assertIn("dispatch disabled", source)
        self.assertIn("Interrupt delivery is deliberately not enabled", source)

    def test_driver_is_packagable(self):
        self.assertTrue(INF.is_file())
        self.assertIn("PcdMtkEintBaseAddress", INF.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
