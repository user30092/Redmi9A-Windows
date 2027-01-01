#!/usr/bin/env python3
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class MtkSpi3DmaAuditTests(unittest.TestCase):
    def test_dma_audit_is_required_by_ci(self):
        workflow = (ROOT / ".github/workflows/docs.yml").read_text(encoding="utf-8")
        self.assertIn("docs/drivers/MT6765_SPI3_DMA_AUDIT.md", workflow)

    def test_audit_covers_36_bit_interval_validation(self):
        audit = (ROOT / "docs/drivers/MT6765_SPI3_DMA_AUDIT.md").read_text(encoding="utf-8")
        self.assertIn("2^36", audit)
        self.assertIn("Length - 1", audit)
        self.assertIn("integer overflow", audit)

    def test_audit_preserves_edk2_mapping_and_tpl_constraints(self):
        audit = (ROOT / "docs/drivers/MT6765_SPI3_DMA_AUDIT.md").read_text(encoding="utf-8")
        self.assertIn("PcdDmaDeviceOffset", audit)
        self.assertIn("MapOperationBusMasterCommonBuffer", audit)
        self.assertIn("TPL_NOTIFY", audit)
        self.assertIn("device-visible address", audit)

    def test_audit_does_not_claim_hardware_dma_validation(self):
        audit = (ROOT / "docs/drivers/MT6765_SPI3_DMA_AUDIT.md").read_text(encoding="utf-8")
        self.assertIn("hardware DMA validation", audit)
        self.assertIn("do not establish", audit)


if __name__ == "__main__":
    unittest.main()
