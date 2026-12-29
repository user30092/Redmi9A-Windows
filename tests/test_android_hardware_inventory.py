import unittest

from tools.android_hardware_inventory import COLLECT_SCRIPT, InventoryError, parse_inventory


class AndroidHardwareInventoryTests(unittest.TestCase):
    def test_parses_driver_and_of_compatible_for_platform_device(self):
        raw = (
            "@@DEVICE\tplatform\t11020000.uart\n"
            "DRIVER\tmtk-uart\n"
            "modalias\tplatform:mtk-uart\n"
            "UEVENT\tOF_COMPATIBLE_0=mediatek,mt6577-uart\n"
            "UEVENT\tOF_NAME=serial\n"
            "UEVENT\tDEVPATH=/devices/platform/serial\n"
        )
        result = parse_inventory(raw)
        self.assertEqual(result["device_count"], 1)
        device = result["devices"][0]
        self.assertEqual(device["driver"], "mtk-uart")
        self.assertEqual(device["of_compatible"], ["mediatek,mt6577-uart"])
        self.assertEqual(device["uevent"], {"of_name": "serial"})

    def test_parses_i2c_touch_controller_binding(self):
        raw = (
            "@@DEVICE\ti2c\t0-0038\n"
            "name\tfocaltech,fts\n"
            "UEVENT\tOF_COMPATIBLE_0=focaltech,fts\n"
        )
        device = parse_inventory(raw)["devices"][0]
        self.assertEqual(device["category"], "i2c")
        self.assertEqual(device["attributes"]["name"], "focaltech,fts")

    def test_collects_input_identity_without_unique_serial_line(self):
        raw = (
            "@@INPUT_DEVICES\n"
            "I: Bus=0018 Vendor=0000 Product=0000 Version=0000\n"
            "N: Name=\"mtk-tpd\"\n"
            "U: Uniq=do-not-copy-this-value\n"
            "H: Handlers=event4\n"
        )
        result = parse_inventory(raw)
        self.assertEqual(result["input_device_lines"], [
            "I: Bus=0018 Vendor=0000 Product=0000 Version=0000",
            "N: Name=\"mtk-tpd\"",
            "H: Handlers=event4",
        ])
        self.assertNotIn("do-not-copy-this-value", str(result))

    def test_ignores_unallowlisted_uevent_values(self):
        raw = (
            "@@DEVICE\tnet\twlan0\n"
            "UEVENT\tDRIVER=ssv6x5x\n"
            "UEVENT\tADDRESS=aa:bb:cc:dd:ee:ff\n"
            "UEVENT\tSERIAL=secret\n"
            "UEVENT\tMODALIAS=platform:ssv6x5x\n"
        )
        result = parse_inventory(raw)
        device = result["devices"][0]
        self.assertEqual(device["driver"], "ssv6x5x")
        self.assertEqual(device["modalias"], ["platform:ssv6x5x"])
        self.assertNotIn("aa:bb", str(result))
        self.assertNotIn("secret", str(result))

    def test_collector_checks_class_device_driver_symlinks(self):
        self.assertIn('readlink "$device/device/driver"', COLLECT_SCRIPT)
        self.assertNotIn('cat "$device/cid"', COLLECT_SCRIPT)
        self.assertNotIn('cat "$device/address"', COLLECT_SCRIPT)

    def test_collector_checks_class_device_driver_symlinks(self):
        self.assertIn('readlink "$device/device/driver"', COLLECT_SCRIPT)
        self.assertNotIn('cat "$device/cid"', COLLECT_SCRIPT)
        self.assertNotIn('cat "$device/address"', COLLECT_SCRIPT)

    def test_malformed_device_marker_is_rejected(self):
        with self.assertRaises(InventoryError):
            parse_inventory("@@DEVICE\tplatform\n")


if __name__ == "__main__":
    unittest.main()
