#!/usr/bin/env python3
from pathlib import Path
import importlib.util
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "tools/integrate_dandelion_drivers.py"
SPEC = importlib.util.spec_from_file_location("integrate_dandelion_drivers", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class FdfIntegrationTests(unittest.TestCase):
    def test_inserts_gpio_eint_clock_gic_and_timer_audits_into_main_fv(self):
        with tempfile.TemporaryDirectory() as tmp:
            fdf = Path(tmp) / "test.fdf"
            fdf.write_text("[FV.FvMain]\n# GPIO\n# Virtual Keyboard\n[FV.FVMAIN_COMPACT]\n", encoding="utf-8")
            self.assertTrue(MODULE.integrate(fdf))
            text = fdf.read_text(encoding="utf-8")
            main = text.split("[FV.FVMAIN_COMPACT]", 1)[0]
            for entry in MODULE.REQUIRED:
                self.assertIn("INF " + entry, main)
            self.assertFalse(MODULE.integrate(fdf))

    def test_refuses_missing_main_fv(self):
        with tempfile.TemporaryDirectory() as tmp:
            fdf = Path(tmp) / "test.fdf"
            fdf.write_text("[FV.Other]\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                MODULE.integrate(fdf)


if __name__ == "__main__":
    unittest.main()
