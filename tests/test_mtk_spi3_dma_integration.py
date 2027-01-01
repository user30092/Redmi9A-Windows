#!/usr/bin/env python3
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class MtkSpi3DmaIntegrationTests(unittest.TestCase):
    def test_dma_core_is_declared_and_mapped_for_dxe(self):
        dec = (ROOT / "DandelionPkg/DandelionPkg.dec").read_text(encoding="utf-8")
        dsc = (ROOT / "DandelionPkg/Devices/dandelion.dsc").read_text(encoding="utf-8")
        inf = (ROOT / "DandelionPkg/Library/MtkSpi3DmaCoreLib/MtkSpi3DmaCoreLib.inf").read_text(encoding="utf-8")
        self.assertIn("MtkSpi3DmaCoreLib|Include/Library/MtkSpi3DmaCore.h", dec)
        self.assertIn(
            "MtkSpi3DmaCoreLib|DandelionPkg/Library/MtkSpi3DmaCoreLib/MtkSpi3DmaCoreLib.inf",
            dsc,
        )
        self.assertIn("MtkSpi3DmaCore.c", inf)

    def test_core_validates_device_address_not_cpu_pointer(self):
        header = (ROOT / "DandelionPkg/Include/Library/MtkSpi3DmaCore.h").read_text(encoding="utf-8")
        source = (ROOT / "DandelionPkg/Library/MtkSpi3DmaCoreLib/MtkSpi3DmaCore.c").read_text(encoding="utf-8")
        self.assertIn("MTK_SPI3_DMA_ADDRESS_BITS 36U", header)
        self.assertIn("DeviceAddress", source)
        self.assertIn("MTK_SPI3_DMA_ADDRESS_MAX - DeviceAddress", source)
        self.assertIn("DeviceAddress >> 32", source)

    def test_core_is_not_misrepresented_as_host_controller(self):
        source = (ROOT / "DandelionPkg/Library/MtkSpi3DmaCoreLib/MtkSpi3DmaCore.c").read_text(encoding="utf-8")
        self.assertNotIn("MmioWrite32", source)
        self.assertNotIn("EFI_SPI_HC_PROTOCOL", source)


if __name__ == "__main__":
    unittest.main()
