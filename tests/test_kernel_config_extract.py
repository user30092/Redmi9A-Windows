import gzip
import unittest

from tools.kernel_config_extract import KernelConfigError, extract_ikconfig, parse_config


def make_kernel_with_config(config: bytes):
    return b"prefix" + b"IKCFG_ST" + gzip.compress(config) + b"IKCFG_ED" + b"suffix"


class KernelConfigExtractTests(unittest.TestCase):
    def test_extracts_compressed_embedded_config(self):
        config = b"# Linux config\nCONFIG_ARM64=y\n# CONFIG_EFI_VARS is not set\n"
        self.assertEqual(extract_ikconfig(make_kernel_with_config(config)), config)

    def test_parses_enabled_and_disabled_options(self):
        config = b'CONFIG_EFI_STUB=y\n# CONFIG_EFI_VARS is not set\nCONFIG_LCM_WIDTH="720"\n'
        parsed = parse_config(config)
        self.assertEqual(parsed["CONFIG_EFI_STUB"], "y")
        self.assertEqual(parsed["CONFIG_EFI_VARS"], "n")
        self.assertEqual(parsed["CONFIG_LCM_WIDTH"], '"720"')

    def test_missing_start_marker_is_rejected(self):
        with self.assertRaises(KernelConfigError):
            extract_ikconfig(b"no config here")

    def test_duplicate_start_markers_are_rejected(self):
        with self.assertRaises(KernelConfigError):
            extract_ikconfig(b"IKCFG_STxIKCFG_STyIKCFG_ED")

    def test_invalid_compressed_payload_is_rejected(self):
        with self.assertRaises(KernelConfigError):
            extract_ikconfig(b"IKCFG_STnot-gzipIKCFG_ED")


if __name__ == "__main__":
    unittest.main()
