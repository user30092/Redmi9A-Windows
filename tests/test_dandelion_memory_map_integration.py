#!/usr/bin/env python3
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class DandelionMemoryMapIntegrationTests(unittest.TestCase):
    def test_active_platform_selects_fdt_validating_pei_library(self):
        dsc = (ROOT / "DandelionPkg/Devices/dandelion.dsc").read_text(encoding="utf-8")
        self.assertIn("-DDANDELION_FDT_MEMORY_MAP", dsc)
        self.assertIn(
            "MemoryInitPeiLib|DandelionPkg/Library/DandelionMemoryMapPeiLib/DandelionMemoryMapPeiLib.inf",
            dsc,
        )
        self.assertIn(
            "DandelionMemoryMapCoreLib|DandelionPkg/Library/DandelionMemoryMapCoreLib/DandelionMemoryMapCoreLib.inf",
            dsc,
        )

    def test_pei_validator_checks_fdt_and_fixed_reservations(self):
        source = (ROOT / "DandelionPkg/Library/DandelionMemoryMapPeiLib/DandelionMemoryMapPeiLib.c").read_text(encoding="utf-8")
        self.assertIn("FdtCheckHeader", source)
        self.assertIn("FdtNodeOffsetByPropValue", source)
        self.assertIn("FdtGetReserveMapEntry", source)
        self.assertIn("DandelionMemoryRangeIsReserved", source)
        self.assertIn("EFI_SECURITY_VIOLATION", source)

    def test_dynamic_reservations_are_reported_without_invented_addresses(self):
        source = (ROOT / "DandelionPkg/Library/DandelionMemoryMapPeiLib/DandelionMemoryMapPeiLib.c").read_text(encoding="utf-8")
        self.assertIn("dynamic reserved-memory requests have no fixed reg", source)
        self.assertNotIn("alloc-ranges", source)


if __name__ == "__main__":
    unittest.main()
