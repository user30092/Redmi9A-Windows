#!/usr/bin/env python3
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class DandelionClockIntegrationTests(unittest.TestCase):
    def test_driver_is_declared_in_active_dsc_and_library_is_mapped(self):
        dsc = (ROOT / "DandelionPkg/Devices/dandelion.dsc").read_text(encoding="utf-8")
        self.assertIn("DandelionPkg/Drivers/DandelionClockDxe/DandelionClockDxe.inf", dsc)
        self.assertIn(
            "MtkSpi3ClockCoreLib|DandelionPkg/Library/MtkSpi3ClockCoreLib/MtkSpi3ClockCoreLib.inf",
            dsc,
        )

    def test_clock_provider_addresses_and_protocol_are_declared(self):
        dec = (ROOT / "DandelionPkg/DandelionPkg.dec").read_text(encoding="utf-8")
        self.assertIn("PcdMtkTopckgenBaseAddress|0x10000000", dec)
        self.assertIn("PcdMtkInfraCfgAoBaseAddress|0x10001000", dec)
        self.assertIn("gDandelionClockProtocolGuid", dec)

    def test_driver_entrypoint_is_inert_until_protocol_client_calls_it(self):
        source = (ROOT / "DandelionPkg/Drivers/DandelionClockDxe/DandelionClockDxe.c").read_text(encoding="utf-8")
        entry = source.split("DandelionClockDxeEntryPoint", 1)[1]
        self.assertIn("InstallProtocolInterface", entry)
        self.assertIn("no MMIO changes yet", entry)
        self.assertNotIn("MmioWrite32", entry)


if __name__ == "__main__":
    unittest.main()
