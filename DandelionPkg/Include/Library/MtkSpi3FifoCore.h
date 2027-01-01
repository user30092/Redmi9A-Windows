#ifndef MTK_SPI3_FIFO_CORE_H_
#define MTK_SPI3_FIFO_CORE_H_

#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define MTK_SPI3_FIFO_DEPTH_BYTES 32U

typedef enum {
  MtkSpi3FifoStatusOk = 0,
  MtkSpi3FifoStatusInvalidArgument,
  MtkSpi3FifoStatusBusy,
  MtkSpi3FifoStatusNotReady,
  MtkSpi3FifoStatusIncomplete
} MTK_SPI3_FIFO_STATUS;

typedef struct {
  uint32_t TotalBytes;
  uint32_t CompletedBytes;
  uint32_t PendingBytes;
  uint8_t Active;
} MTK_SPI3_FIFO_TRANSFER;

/*
 * Pure transfer bookkeeping. Hardware packet programming, FIFO access,
 * interrupt acknowledgement and chip-select are deliberately outside this
 * core. The caller owns CS for the complete transaction.
 */
MTK_SPI3_FIFO_STATUS
MtkSpi3FifoBegin(
  MTK_SPI3_FIFO_TRANSFER *Transfer,
  uint32_t TotalBytes
  );

MTK_SPI3_FIFO_STATUS
MtkSpi3FifoNextChunk(
  MTK_SPI3_FIFO_TRANSFER *Transfer,
  uint32_t *ChunkBytes
  );

MTK_SPI3_FIFO_STATUS
MtkSpi3FifoCompleteChunk(
  MTK_SPI3_FIFO_TRANSFER *Transfer,
  uint32_t CompletedBytes
  );

MTK_SPI3_FIFO_STATUS
MtkSpi3FifoFinish(
  MTK_SPI3_FIFO_TRANSFER *Transfer
  );

void
MtkSpi3FifoAbort(
  MTK_SPI3_FIFO_TRANSFER *Transfer
  );

#ifdef __cplusplus
}
#endif
#endif
