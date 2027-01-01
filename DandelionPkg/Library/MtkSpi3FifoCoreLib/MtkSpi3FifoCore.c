#include <Library/MtkSpi3FifoCore.h>

MTK_SPI3_FIFO_STATUS
MtkSpi3FifoBegin(
  MTK_SPI3_FIFO_TRANSFER *Transfer,
  uint32_t TotalBytes
  )
{
  if ((Transfer == 0) || (TotalBytes == 0U)) {
    return MtkSpi3FifoStatusInvalidArgument;
  }
  if (Transfer->Active != 0U) {
    return MtkSpi3FifoStatusBusy;
  }

  Transfer->TotalBytes = TotalBytes;
  Transfer->CompletedBytes = 0U;
  Transfer->PendingBytes = 0U;
  Transfer->Active = 1U;
  return MtkSpi3FifoStatusOk;
}

MTK_SPI3_FIFO_STATUS
MtkSpi3FifoNextChunk(
  MTK_SPI3_FIFO_TRANSFER *Transfer,
  uint32_t *ChunkBytes
  )
{
  uint32_t Remaining;

  if ((Transfer == 0) || (ChunkBytes == 0)) {
    return MtkSpi3FifoStatusInvalidArgument;
  }
  if (Transfer->Active == 0U) {
    return MtkSpi3FifoStatusNotReady;
  }
  if (Transfer->PendingBytes != 0U) {
    return MtkSpi3FifoStatusBusy;
  }
  if (Transfer->CompletedBytes >= Transfer->TotalBytes) {
    return MtkSpi3FifoStatusIncomplete;
  }

  Remaining = Transfer->TotalBytes - Transfer->CompletedBytes;
  Transfer->PendingBytes = (Remaining > MTK_SPI3_FIFO_DEPTH_BYTES) ?
                           MTK_SPI3_FIFO_DEPTH_BYTES : Remaining;
  *ChunkBytes = Transfer->PendingBytes;
  return MtkSpi3FifoStatusOk;
}

MTK_SPI3_FIFO_STATUS
MtkSpi3FifoCompleteChunk(
  MTK_SPI3_FIFO_TRANSFER *Transfer,
  uint32_t CompletedBytes
  )
{
  if (Transfer == 0) {
    return MtkSpi3FifoStatusInvalidArgument;
  }
  if (Transfer->Active == 0U) {
    return MtkSpi3FifoStatusNotReady;
  }
  if ((Transfer->PendingBytes == 0U) ||
      (CompletedBytes != Transfer->PendingBytes)) {
    return MtkSpi3FifoStatusInvalidArgument;
  }

  Transfer->CompletedBytes += CompletedBytes;
  Transfer->PendingBytes = 0U;
  return MtkSpi3FifoStatusOk;
}

MTK_SPI3_FIFO_STATUS
MtkSpi3FifoFinish(
  MTK_SPI3_FIFO_TRANSFER *Transfer
  )
{
  if (Transfer == 0) {
    return MtkSpi3FifoStatusInvalidArgument;
  }
  if (Transfer->Active == 0U) {
    return MtkSpi3FifoStatusNotReady;
  }
  if ((Transfer->PendingBytes != 0U) ||
      (Transfer->CompletedBytes != Transfer->TotalBytes)) {
    return MtkSpi3FifoStatusIncomplete;
  }

  Transfer->Active = 0U;
  Transfer->TotalBytes = 0U;
  Transfer->CompletedBytes = 0U;
  return MtkSpi3FifoStatusOk;
}

void
MtkSpi3FifoAbort(
  MTK_SPI3_FIFO_TRANSFER *Transfer
  )
{
  if (Transfer != 0) {
    Transfer->TotalBytes = 0U;
    Transfer->CompletedBytes = 0U;
    Transfer->PendingBytes = 0U;
    Transfer->Active = 0U;
  }
}
