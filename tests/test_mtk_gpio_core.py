#!/usr/bin/env python3
"""Source-level contract tests for the portable MT6765 GPIO field resolver."""
from pathlib import Path
import re
import unittest

SOURCE = Path(__file__).resolve().parents[1] / "DandelionPkg/Library/MtkGpioCoreLib/MtkGpioCore.c"
HEADER = Path(__file__).resolve().parents[1] / "DandelionPkg/Library/MtkGpioCoreLib/MtkGpioCore.h"


class GpioCoreContractTests(unittest.TestCase):
    def test_pin_range_and_field_validation_are_present(self):
        source = SOURCE.read_text(encoding="utf-8")
        self.assertIn("Pin >= MTK_GPIO_PIN_COUNT", source)
        self.assertIn("default:", source)
        self.assertIn("return -1;", source)

    def test_linux_register_windows_are_encoded(self):
        source = SOURCE.read_text(encoding="utf-8")
        for expression in (
            "0x0300U + (Pin / 8U) * MTK_GPIO_BANK_STRIDE",
            "0x0000U + Group * MTK_GPIO_BANK_STRIDE",
            "0x0100U + Group * MTK_GPIO_BANK_STRIDE",
            "0x0200U + Group * MTK_GPIO_BANK_STRIDE",
        ):
            self.assertIn(expression, source)

    def test_gpio_count_matches_linux_pin_table(self):
        header = HEADER.read_text(encoding="utf-8")
        self.assertRegex(header, r"#define\s+MTK_GPIO_PIN_COUNT\s+179U")


if __name__ == "__main__":
    unittest.main()
