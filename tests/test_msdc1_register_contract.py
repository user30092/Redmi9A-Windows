import pathlib
import re
import unittest


HEADER = pathlib.Path(__file__).resolve().parents[1] / "DandelionPkg/Include/Library/MtkMsdc1Regs.h"


def definitions():
    result = {}
    for line in HEADER.read_text(encoding="utf-8").splitlines():
        match = re.match(r"^#define\s+(MSDC1_[A-Z0-9_]+)\s+(.+?)\s*$", line)
        if not match:
            continue
        name, expression = match.groups()
        expression = expression.split("/*", 1)[0].strip()
        value = re.fullmatch(r"\(?\s*(0x[0-9A-Fa-f]+|[0-9]+)U?\s*(?:<<\s*([0-9]+))?\s*\)?", expression)
        if value:
            number = int(value.group(1), 0)
            shift = int(value.group(2) or 0)
            result[name] = number << shift
    return result


class Msdc1RegisterContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.regs = definitions()

    def test_command_and_response_registers(self):
        expected = {
            "MSDC1_REG_SDC_CFG": 0x30,
            "MSDC1_REG_SDC_CMD": 0x34,
            "MSDC1_REG_SDC_ARG": 0x38,
            "MSDC1_REG_SDC_STS": 0x3C,
            "MSDC1_REG_SDC_RESP0": 0x40,
            "MSDC1_REG_SDC_RESP3": 0x4C,
            "MSDC1_REG_SDC_BLK_NUM": 0x50,
        }
        for name, value in expected.items():
            with self.subTest(name=name):
                self.assertEqual(self.regs[name], value)

    def test_fifo_and_interrupt_contract(self):
        self.assertEqual(self.regs["MSDC1_REG_FIFOCS"], 0x14)
        self.assertEqual(self.regs["MSDC1_FIFO_CLEAR"], 1 << 31)
        self.assertEqual(self.regs["MSDC1_INT_CMD_READY"], 1 << 8)
        self.assertEqual(self.regs["MSDC1_INT_CMD_TIMEOUT"], 1 << 9)
        self.assertEqual(self.regs["MSDC1_INT_RESP_CRC_ERROR"], 1 << 10)
        self.assertEqual(self.regs["MSDC1_INT_XFER_COMPLETE"], 1 << 12)
        self.assertEqual(self.regs["MSDC1_INT_DATA_TIMEOUT"], 1 << 14)
        self.assertEqual(self.regs["MSDC1_INT_DATA_CRC_ERROR"], 1 << 15)

    def test_dma_registers_are_separate_and_not_implicitly_enabled(self):
        self.assertEqual(self.regs["MSDC1_REG_DMA_SA_HIGH"], 0x8C)
        self.assertEqual(self.regs["MSDC1_REG_DMA_SA"], 0x90)
        self.assertEqual(self.regs["MSDC1_REG_DMA_CTRL"], 0x98)
        self.assertEqual(self.regs["MSDC1_REG_DMA_CFG"], 0x9C)
        self.assertEqual(self.regs["MSDC1_DMA_ACTIVE"], 1)
        self.assertEqual(self.regs["MSDC1_DMA_START"], 1)
        self.assertEqual(self.regs["MSDC1_DMA_STOP"], 2)

    def test_controller_and_top_register_windows_are_distinct(self):
        self.assertEqual(self.regs["MSDC1_REG_CFG"], 0x00)
        self.assertEqual(self.regs["MSDC1_TOP_EMMC_CONTROL"], 0x00)
        self.assertEqual(self.regs["MSDC1_TOP_EMMC_CMD"], 0x04)
        self.assertEqual(self.regs["MSDC1_TOP_PAD_CTL0"], 0x08)

    def test_every_expected_register_definition_was_parsed(self):
        self.assertGreaterEqual(len(self.regs), 60)


class Msdc1BoardContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        board_doc = pathlib.Path(__file__).resolve().parents[1] / "docs/drivers/MSDC1_BOARD_CONTRACT.md"
        cls.text = board_doc.read_text(encoding="utf-8")

    def test_removable_sd_host_identity_and_bus(self):
        for token in ("4-bit data bus", "`no-mmc` and `no-sdio`", "removable SD host"):
            with self.subTest(token=token):
                self.assertIn(token, self.text)

    def test_independent_rails_and_clocks_are_preserved(self):
        for token in ("mt_pmic_vmch_ldo_reg", "mt_pmic_vmc_ldo_reg",
                      "msdc1-clock", "msdc1-hclock", "PWRAP"):
            with self.subTest(token=token):
                self.assertIn(token, self.text)

    def test_active_device_tree_is_not_assumed(self):
        self.assertIn("not proof that the same properties are present", self.text)
        self.assertIn("No matching binary DTB/DTBO is currently tracked", self.text)


class Msdc1ClockPowerContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        doc = pathlib.Path(__file__).resolve().parents[1] / "docs/drivers/MSDC1_CLOCK_POWER_CONTRACT.md"
        cls.text = doc.read_text(encoding="utf-8")

    def test_clock_provider_ids_are_not_register_offsets(self):
        for token in ("CLK_IFR_MSDC1_SRC = 77 (0x4d)", "CLK_IFR_MSDC1 = 29 (0x1d)",
                      "MSDC1_CLKSRC_200MHZ = 2", "not the numeric parent index"):
            with self.subTest(token=token):
                self.assertIn(token, self.text)

    def test_topckgen_mux_layout_and_parent_list_are_documented(self):
        for token in ("CLK_CFG_3", "`0x70`", "shift 16, width 3", "bit 23",
                      "CLK_CFG_UPDATE", "Update bit", "`univpll2_d2`"):
            with self.subTest(token=token):
                self.assertIn(token, self.text)

    def test_linux_msdс1_does_not_reprogram_parent(self):
        self.assertIn("does **not** call `clk_set_parent()` or `clk_set_rate()`", self.text)
        self.assertIn("refuses PLL-source switching", self.text)

    def test_vmch_and_vmc_are_separate_and_voltage_switch_is_explicit(self):
        for token in ("VMCH", "VMC", "2.9 V, 3.0 V, and 3.3 V",
                      "VQMMC/VMC", "1.8 V", "not interchangeable"):
            with self.subTest(token=token):
                self.assertIn(token, self.text)

    def test_pmic_registers_are_not_cpu_mmio(self):
        self.assertIn("PMIC register addresses are **not** CPU physical MMIO addresses", self.text)
        self.assertIn("PWRAP transport", self.text)


if __name__ == "__main__":
    unittest.main()
