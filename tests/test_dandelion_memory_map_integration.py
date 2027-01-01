#!/usr/bin/env python3
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class DandelionMemoryMapIntegrationTests(unittest.TestCase):
    def test_active_platform_selects_fdt_validating_pei_library(self):
        dsc = (ROOT / "DandelionPkg/Devices/dandelion.dsc").read_text(encoding="utf-8")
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
        self.assertIn("fdt_check_header", source)
        self.assertIn("fdt_node_offset_by_prop_value", source)
        self.assertIn("fdt_get_mem_rsv", source)
        self.assertIn("DandelionMemoryRangeIsReserved", source)
        self.assertIn("DandelionMemoryRangeIsNoMap", source)
        self.assertIn('"no-map"', source)
        self.assertIn("EFI_SECURITY_VIOLATION", source)


    def test_dynamic_reservation_request_is_validated_before_fail_closed(self):
        source = (ROOT / "DandelionPkg/Library/DandelionMemoryMapPeiLib/DandelionMemoryMapPeiLib.c").read_text(encoding="utf-8")
        self.assertIn("ValidateDynamicReservationRequest", source)
        self.assertIn('"alloc-ranges"', source)
        self.assertIn('"alignment"', source)
        self.assertIn("RequestedSize > RangeSize", source)
        self.assertIn("malformed dynamic reserved-memory request", source)
        self.assertIn("not prove that LK/BootShim allocated the same physical address", source)

    def test_unresolved_dynamic_reservations_fail_closed(self):
        source = (ROOT / "DandelionPkg/Library/DandelionMemoryMapPeiLib/DandelionMemoryMapPeiLib.c").read_text(encoding="utf-8")
        self.assertIn("refusing to publish an incomplete RAM map", source)
        self.assertIn("return EFI_UNSUPPORTED;", source)
        self.assertIn("alloc-ranges", source)


if __name__ == "__main__":
    unittest.main()
