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


    def test_reservation_failure_reports_source_and_overlapping_hobs(self):
        source = (ROOT / "DandelionPkg/Library/DandelionMemoryMapPeiLib/DandelionMemoryMapPeiLib.c").read_text(encoding="utf-8")
        self.assertIn('reservation source=%a node=%a range=', source)
        self.assertIn('"reserved-memory/reg"', source)
        self.assertIn('"fdt-memreserve"', source)
        self.assertIn('overlap descriptor[%u]', source)
        self.assertIn('Regions[Index].Reserved, Regions[Index].NoMap', source)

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

    def test_pinned_prepi_preserves_and_forwards_loader_fdt_when_submodule_is_present(self):
        vendor = ROOT / "vendor/edk2-blossom/MT6765Pkg/PrePi"
        if not vendor.exists():
            self.skipTest("vendor EDK2 submodule is not checked out in this workflow")
        assembly = (vendor / "AArch64/ModuleEntryPoint.S").read_text(encoding="utf-8")
        prepi = (vendor / "PrePi.c").read_text(encoding="utf-8")
        memory_lib = (vendor.parent / "Library/MemoryInitPeiLib/MemoryInitPeiLib.c").read_text(encoding="utf-8")
        self.assertIn("mov x20, x0", assembly)
        self.assertIn("mov x0, x20", assembly)
        self.assertIn("MemoryPeim(UefiMemoryBase, UefiMemorySize, FdtBlob)", prepi)
        self.assertIn("IN CONST VOID *FdtBlob", memory_lib)


if __name__ == "__main__":
    unittest.main()
