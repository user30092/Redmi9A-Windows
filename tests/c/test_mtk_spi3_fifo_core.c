#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <Library/MtkSpi3FifoCore.h>

static void
TestChunkSequence(uint32_t Total, const uint32_t *Expected, uint32_t Count)
{
  MTK_SPI3_FIFO_TRANSFER Transfer;
  uint32_t Index;
  uint32_t Chunk;
  uint32_t Sum;

  memset(&Transfer, 0, sizeof(Transfer));
  assert(MtkSpi3FifoBegin(&Transfer, Total) == MtkSpi3FifoStatusOk);
  assert(MtkSpi3FifoBegin(&Transfer, Total) == MtkSpi3FifoStatusBusy);
  assert(MtkSpi3FifoFinish(&Transfer) == MtkSpi3FifoStatusIncomplete);

  Sum = 0U;
  for (Index = 0U; Index < Count; ++Index) {
    Chunk = 0U;
    assert(MtkSpi3FifoNextChunk(&Transfer, &Chunk) == MtkSpi3FifoStatusOk);
    assert(Chunk == Expected[Index]);
    assert(MtkSpi3FifoNextChunk(&Transfer, &Chunk) == MtkSpi3FifoStatusBusy);
    assert(MtkSpi3FifoCompleteChunk(&Transfer, Chunk - 1U) ==
           MtkSpi3FifoStatusInvalidArgument);
    assert(MtkSpi3FifoCompleteChunk(&Transfer, Chunk) == MtkSpi3FifoStatusOk);
    Sum += Chunk;
  }
  assert(Sum == Total);
  assert(MtkSpi3FifoFinish(&Transfer) == MtkSpi3FifoStatusOk);
  assert(Transfer.Active == 0U);
}

static void
TestLengths(void)
{
  static const uint32_t One[] = { 1U };
  static const uint32_t ThirtyTwo[] = { 32U };
  static const uint32_t ThirtyThree[] = { 32U, 1U };
  static const uint32_t SixtyFour[] = { 32U, 32U };
  static const uint32_t SixtySeven[] = { 32U, 32U, 3U };
  static const uint32_t OneK[] = {
    32U, 32U, 32U, 32U, 32U, 32U, 32U, 32U,
    32U, 32U, 32U, 32U, 32U, 32U, 32U, 32U,
    32U, 32U, 32U, 32U, 32U, 32U, 32U, 32U,
    32U, 32U, 32U, 32U, 32U, 32U, 32U, 32U
  };

  TestChunkSequence(1U, One, 1U);
  TestChunkSequence(32U, ThirtyTwo, 1U);
  TestChunkSequence(33U, ThirtyThree, 2U);
  TestChunkSequence(64U, SixtyFour, 2U);
  TestChunkSequence(67U, SixtySeven, 3U);
  TestChunkSequence(1024U, OneK, 32U);
}

static void
TestInvalidAndAbort(void)
{
  MTK_SPI3_FIFO_TRANSFER Transfer;
  uint32_t Chunk;

  memset(&Transfer, 0, sizeof(Transfer));
  assert(MtkSpi3FifoBegin(0, 1U) == MtkSpi3FifoStatusInvalidArgument);
  assert(MtkSpi3FifoBegin(&Transfer, 0U) == MtkSpi3FifoStatusInvalidArgument);
  assert(MtkSpi3FifoNextChunk(&Transfer, &Chunk) == MtkSpi3FifoStatusNotReady);
  assert(MtkSpi3FifoCompleteChunk(&Transfer, 1U) == MtkSpi3FifoStatusNotReady);
  assert(MtkSpi3FifoFinish(&Transfer) == MtkSpi3FifoStatusNotReady);

  assert(MtkSpi3FifoBegin(&Transfer, 67U) == MtkSpi3FifoStatusOk);
  assert(MtkSpi3FifoNextChunk(&Transfer, &Chunk) == MtkSpi3FifoStatusOk);
  MtkSpi3FifoAbort(&Transfer);
  assert(Transfer.Active == 0U);
  assert(Transfer.TotalBytes == 0U);
  assert(Transfer.PendingBytes == 0U);
  assert(MtkSpi3FifoFinish(&Transfer) == MtkSpi3FifoStatusNotReady);
}

int
main(void)
{
  TestLengths();
  TestInvalidAndAbort();
  puts("MT6765 SPI3 FIFO core tests passed");
  return 0;
}
