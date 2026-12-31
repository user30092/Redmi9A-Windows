import pathlib
import re
import unittest


HEADER = pathlib.Path(__file__).resolve().parents[1] / "DandelionPkg/Include/Library/MtkMsdc1Regs.h"


def definitions():
    text = HEADER.read_text(encoding="utf-8")
    return {
        name: int(value.rstrip("Uu"), 0)
        for name, value in re.findall(r"^#define\\s+(MSDC1_[A-Z0-9_]+)\\s+\\(?((?:0x[0-9A-Fa-f]+|[0-9]+))U?\\)?", text, re.M)
    }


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


if __name__ == "__main__":
    unittest.main()
