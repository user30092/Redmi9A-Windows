/** @file
  MT6765 MSDC register offsets and selected bit definitions.

  Values are transcribed from the dandelion Linux ComboA implementation:
  plmzaq2112/dandelion-4.19-purity
  commit 3c5cea2ceb92b5044622649d846f36165679c479
  drivers/mmc/host/mediatek/ComboA/msdc_reg.h

  This header intentionally contains definitions only. It does not initialize
  clocks, power rails, pinmux, controller state, or DMA. Do not write registers
  until the live DTB and pre-UEFI resource state have been verified.
**/
#ifndef DANDELION_MSDC1_REGS_H
#define DANDELION_MSDC1_REGS_H

/* Controller register offsets. */
#define MSDC1_REG_CFG             0x000U
#define MSDC1_REG_IOCON           0x004U
#define MSDC1_REG_PS              0x008U
#define MSDC1_REG_INT             0x00CU
#define MSDC1_REG_INTEN           0x010U
#define MSDC1_REG_FIFOCS          0x014U
#define MSDC1_REG_TXDATA          0x018U
#define MSDC1_REG_RXDATA          0x01CU
#define MSDC1_REG_SDC_CFG         0x030U
#define MSDC1_REG_SDC_CMD         0x034U
#define MSDC1_REG_SDC_ARG         0x038U
#define MSDC1_REG_SDC_STS         0x03CU
#define MSDC1_REG_SDC_RESP0       0x040U
#define MSDC1_REG_SDC_RESP1       0x044U
#define MSDC1_REG_SDC_RESP2       0x048U
#define MSDC1_REG_SDC_RESP3       0x04CU
#define MSDC1_REG_SDC_BLK_NUM     0x050U
#define MSDC1_REG_DMA_SA_HIGH     0x08CU
#define MSDC1_REG_DMA_SA          0x090U
#define MSDC1_REG_DMA_CTRL        0x098U
#define MSDC1_REG_DMA_CFG         0x09CU
#define MSDC1_REG_PATCH_BIT0      0x0B0U
#define MSDC1_REG_PATCH_BIT1      0x0B4U
#define MSDC1_REG_PATCH_BIT2      0x0B8U
#define MSDC1_REG_PAD_TUNE0       0x0F0U
#define MSDC1_REG_DAT_RDDLY0      0x0F8U
#define MSDC1_REG_DAT_RDDLY1      0x0FCU
#define MSDC1_REG_DAT_RDDLY2      0x100U
#define MSDC1_REG_DAT_RDDLY3      0x104U
#define MSDC1_REG_VERSION         0x114U
#define MSDC1_REG_ECO_VERSION     0x118U
#define MSDC1_REG_PAD_DS_TUNE     0x188U
#define MSDC1_REG_PAD_CMD_TUNE    0x18CU
#define MSDC1_REG_EMMC50_CFG0     0x208U
#define MSDC1_REG_EMMC50_CFG3     0x220U
#define MSDC1_REG_SDC_FIFO_CFG    0x228U

/* MSDC_CFG. */
#define MSDC1_CFG_MODE            (1U << 0)
#define MSDC1_CFG_CKPDN           (1U << 1)
#define MSDC1_CFG_RESET           (1U << 2)
#define MSDC1_CFG_PIO             (1U << 3)
#define MSDC1_CFG_CKSTB           (1U << 7)
#define MSDC1_CFG_CKDIV_MASK      (0xFFU << 8)
#define MSDC1_CFG_CKMOD_MASK      (0x3U << 16)

/* MSDC_PS. */
#define MSDC1_PS_CD_ENABLE        (1U << 0)
#define MSDC1_PS_CD_STATUS        (1U << 1)
#define MSDC1_PS_DATA_MASK        (0xFFU << 16)
#define MSDC1_PS_CMD              (1U << 24)
#define MSDC1_PS_WRITE_PROTECT    (1U << 31)

/* Interrupt status bits are write-one-to-clear unless marked read-only. */
#define MSDC1_INT_CMD_READY       (1U << 8)
#define MSDC1_INT_CMD_TIMEOUT     (1U << 9)
#define MSDC1_INT_RESP_CRC_ERROR  (1U << 10)
#define MSDC1_INT_XFER_COMPLETE   (1U << 12)
#define MSDC1_INT_DATA_TIMEOUT    (1U << 14)
#define MSDC1_INT_DATA_CRC_ERROR  (1U << 15)
#define MSDC1_INT_DMA_BD_ERROR    (1U << 17)
#define MSDC1_INT_DMA_GPD_ERROR   (1U << 18)
#define MSDC1_INT_DMA_PROTECT     (1U << 19)

/* FIFO counters and clear control. */
#define MSDC1_FIFO_RX_COUNT_MASK  (0xFFU << 0)
#define MSDC1_FIFO_TX_COUNT_MASK  (0xFFU << 16)
#define MSDC1_FIFO_CLEAR          (1U << 31)

/* SDC_CFG and SDC_STS. */
#define MSDC1_SDC_BUS_WIDTH_MASK  (0x3U << 16)
#define MSDC1_SDC_BUSY            (1U << 0)
#define MSDC1_CMD_BUSY            (1U << 1)

/* DMA status/control. DMA is not enabled by this register header. */
#define MSDC1_DMA_ACTIVE          (1U << 0)
#define MSDC1_DMA_START           (1U << 0)
#define MSDC1_DMA_STOP            (1U << 1)

/* MSDC1 TOP block offsets (same ComboA register header). */
#define MSDC1_TOP_EMMC_CONTROL    0x00U
#define MSDC1_TOP_EMMC_CMD        0x04U
#define MSDC1_TOP_PAD_CTL0        0x08U
#define MSDC1_TOP_PAD_DS_TUNE     0x0CU

#endif /* DANDELION_MSDC1_REGS_H */
